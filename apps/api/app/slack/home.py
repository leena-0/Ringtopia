"""Ringtopia Slack 앱 홈에 사용자별 마을과 목표 진행 상황, 업무일지 양식을 보여준다."""

import logging
import time
from collections.abc import Callable
from urllib.parse import urlencode, urljoin

import httpx
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.models import (
    Company,
    Goal,
    GoalMember,
    Quarter,
    User,
)
from app.reports.periods import local_now
from app.services.village import goal_views
from app.services.workdays import WORK_DAYS_PER_FLOOR
from app.slack.ingest import SlackProfile, get_or_create_user
from app.slack.village_image import image_url

logger = logging.getLogger(__name__)

# 홈 탭은 블록 100개까지. 목표가 많아도 넘지 않도록
MAX_GOALS = 8


def _text(value: str) -> dict[str, str]:
    return {"type": "plain_text", "text": value}


def journal_template(goals: list[Goal]) -> str:
    """내 목표 이름을 묶음 제목으로 넣은 업무일지 양식. 이름이 같으면 LLM 없이 바로 연결된다."""
    lines = ["- 오늘 한 일"]
    for n, goal in enumerate(goals, 1):
        lines += [f"  {n}. {goal.title}", "     - "]
    lines += [
        "- 잘된 점",
        "  1. ",
        "- 어려웠던 점 · 해결",
        "  1. [문제] ",
        "     [해결] ",
        "- 내일 계획",
        "  1. ",
    ]
    return "\n".join(lines)


# 목표 아이콘은 단계와 상관없이 통나무(나이테) 하나로 통일한다.
# 단계는 글(착공 전·공사 중·완공)로 보여 준다.
GOAL_ICON = "🪵"


def _mrkdwn(value: str) -> str:
    """Slack mrkdwn에서 특별한 뜻이 있는 글자를 이스케이프한다."""
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def goal_progress(goal: dict) -> str:
    """목표 하나의 진행 상황 (mrkdwn). goal은 GoalView.as_dict()."""
    stage, work_days = goal["stage"], goal["work_days"]
    if stage == "completed":
        status = "완공"
    elif stage == "lot":
        status = "착공 전 · 첫 작업일을 기다려요"
    else:
        status = f"다음 층까지 {goal['next_floor_in']}일 · " + (
            "공사 중" if goal["crane_active"] else "최근 7일 작업 없음"
        )
    return f"*{GOAL_ICON} {_mrkdwn(goal['title'])}*\n작업일 {work_days}일 · {status}"


def open_url(base: str, team: str | None, path: str = "/") -> str:
    """앱 홈 버튼 주소. 웹 화면을 바로 열지 않고 /auth/slack/open을 거친다.

    로그인이 살아 있으면 곧장 그 화면, 아니면 로그인 화면 대신 이 워크스페이스의 Slack 로그인으로
    바로 가서 끝나면 그 화면으로 돌아온다. (운영에서는 웹과 API가 같은 주소, deploy/Caddyfile)
    """
    query = {"next": path} | ({"team": team} if team else {})
    return urljoin(base, "auth/slack/open") + "?" + urlencode(query)


def home_view(session: Session, user_id: int, name: str) -> dict:
    """Slack Home 탭의 내용. 숫자는 현재 DB의 사용자 데이터만 집계한다."""
    today = local_now().date()
    user = session.get(User, user_id)
    quarter = session.scalar(
        select(Quarter)
        .where(
            Quarter.company_id == (user.company_id if user else None),
            Quarter.start_date <= today,
            Quarter.end_date >= today,
        )
        .order_by(Quarter.id.desc())
    )
    goals = (
        list(
            session.scalars(
                select(Goal)
                .join(GoalMember, GoalMember.goal_id == Goal.id)
                .where(GoalMember.user_id == user_id, Goal.quarter_id == quarter.id)
                .order_by(Goal.id)
            )
        )
        if quarter
        else []
    )
    web_url = settings.ringlog_web_url.strip()
    base = web_url.rstrip("/") + "/" if web_url else ""
    company = session.get(Company, user.company_id) if user and user.company_id else None
    team = company.slack_team_id if company else None
    village_name = (user.village_name if user else None) or f"{name}의 마을"

    blocks: list[dict] = [
        {"type": "header", "text": _text(village_name)},
        {
            "type": "context",
            "elements": [
                _text(
                    f"{quarter.year}년 {quarter.quarter}분기 · 건물 {len(goals)}개"
                    if quarter
                    else "현재 진행 중인 분기가 없습니다."
                )
            ],
        },
    ]
    if base:
        picture = image_url(session, user, base) if user and quarter else None
        if picture:
            blocks.append(
                {"type": "image", "image_url": picture, "alt_text": f"{village_name} 그림"}
            )
        blocks.append(
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": _text("Ringtopia로 가기"),
                        "url": open_url(base, team),
                        "style": "primary",
                    }
                ],
            }
        )

    if goals:
        blocks += [{"type": "divider"}, {"type": "header", "text": _text("목표별 진행 상황")}]
        for view in goal_views(session, goals[:MAX_GOALS], on=today):
            goal = view.as_dict()
            block: dict = {
                "type": "section",
                "text": {"type": "mrkdwn", "text": goal_progress(goal)},
            }
            if base:
                block["accessory"] = {
                    "type": "button",
                    "text": _text("자세히"),
                    "url": open_url(base, team, f"/goals/{goal['id']}"),
                }
            blocks.append(block)
        if len(goals) > MAX_GOALS:
            blocks.append(
                {"type": "context", "elements": [_text(f"외 {len(goals) - MAX_GOALS}개 목표")]}
            )
        blocks.append(
            {
                "type": "context",
                "elements": [_text(f"작업일 {WORK_DAYS_PER_FLOOR}일마다 건물이 한 층씩 올라가요.")],
            }
        )
        blocks += [
            {"type": "divider"},
            {"type": "header", "text": _text("업무일지 양식")},
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"```{journal_template(goals)}```"},
            },
            {
                "type": "context",
                "elements": [
                    _text(
                        "'오늘 한 일'의 번호 줄에 목표 이름을 그대로 쓰면 바로 연결돼요. "
                        "줄여 쓰거나 다르게 쓰면 우체통에서 한 번 골라 주세요. "
                        "다음 일지부터는 그 이름도 자동으로 연결돼요."
                    )
                ],
            },
        ]
    return {"type": "home", "blocks": blocks}


def without_images(view: dict) -> dict:
    return {**view, "blocks": [b for b in view["blocks"] if b["type"] != "image"]}


# 마을 그림을 미리 그려 둘 때 기다리는 최대 시간(초). 처음 그리는 데 몇 초 걸린다.
WARM_TIMEOUT = 25.0


def warm_images(view: dict) -> None:
    """게시하기 전에 마을 그림 주소를 먼저 한 번 불러 웹이 그림을 그려 캐시해 두게 한다.

    views.publish 때 Slack이 그림을 바로 가져가는데, 처음 그리는 데 몇 초 걸리면
    Slack이 기다리지 않고 뷰 전체를 거절해서 그림 없는 홈이 게시됐다.
    미리 그려 두면 Slack은 캐시된 그림을 바로 받는다.
    """
    for block in view["blocks"]:
        url = block.get("image_url") if block.get("type") == "image" else None
        if not url:
            continue
        started = time.monotonic()
        try:
            res = httpx.get(url, timeout=WARM_TIMEOUT, follow_redirects=True)
            logger.info(
                "마을 그림 미리 그림 status=%s %.1fs", res.status_code, time.monotonic() - started
            )
        except httpx.HTTPError:
            logger.warning(
                "마을 그림을 미리 그리지 못함 %.1fs", time.monotonic() - started, exc_info=True
            )


def publish_home(
    slack_user_id: str,
    client: WebClient,
    fetch_profile: Callable[[str], SlackProfile],
    session_factory: Callable[[], Session] = SessionLocal,
    company_id: int | None = None,
) -> None:
    """앱 홈을 연 Slack 사용자를 연결하고, 그 사람에게만 홈 뷰를 게시한다."""
    with session_factory() as session:
        user = get_or_create_user(session, slack_user_id, fetch_profile, company_id)
        session.commit()
        view = home_view(session, user.id, user.name)
    warm_images(view)
    try:
        client.views_publish(user_id=slack_user_id, view=view)
    except SlackApiError:
        # Slack이 마을 그림을 못 가져오면 뷰 전체가 거절된다. 그림 없이라도 보여 준다.
        if view == without_images(view):
            raise
        logger.warning("Slack 홈 마을 그림을 못 넣어 그림 없이 게시합니다", exc_info=True)
        client.views_publish(user_id=slack_user_id, view=without_images(view))
