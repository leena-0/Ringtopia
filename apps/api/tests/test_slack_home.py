from datetime import date, datetime
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import MailboxItem, Quarter, ReportKind, User
from app.slack import home, village_image
from app.slack.ingest import SlackProfile
from tests.report_helpers import WEEK_END, WEEK_START, build_world, done, write


class FakeClient:
    def __init__(self) -> None:
        self.published: list[dict] = []

    def views_publish(self, **kwargs) -> None:
        self.published.append(kwargs)


@pytest.fixture(autouse=True)
def no_warm(monkeypatch) -> list[str]:
    """테스트에서는 마을 그림을 미리 그리러 웹에 실제로 요청하지 않는다. 부른 주소만 모은다."""
    called: list[str] = []

    def fake_get(url: str, **kw) -> httpx.Response:
        called.append(url)
        return httpx.Response(200)

    monkeypatch.setattr(home.httpx, "get", fake_get)
    return called


def test_warm_images_fetches_village_picture_first(no_warm: list[str]) -> None:
    view = {"blocks": [{"type": "header"}, {"type": "image", "image_url": "https://web/x.jpg"}]}
    home.warm_images(view)
    assert no_warm == ["https://web/x.jpg"]


def texts(view: dict) -> list[str]:
    return [b["text"]["text"] for b in view["blocks"] if b["type"] in {"header", "section"}]


def blocks_of(view: dict, kind: str) -> list[dict]:
    return [b for b in view["blocks"] if b["type"] == kind]


def test_home_shows_only_owners_city(session: Session, monkeypatch) -> None:
    world = build_world(session)
    me, mate = world["me"], world["mate"]
    write(session, me, WEEK_START, done("가이드 작성", world["guide"]))
    session.add(
        MailboxItem(
            user_id=me.id,
            kind=ReportKind.WEEKLY,
            period_start=WEEK_START,
            period_end=WEEK_END,
            title="주간 리포트",
            filename="report.pdf",
            pdf=b"%PDF",
            pending_link_count=0,
            llm_used=False,
            created_at=datetime(2026, 12, 7, 9),
            slack_attempts=0,
        )
    )
    session.commit()
    monkeypatch.setattr(home, "local_now", lambda: datetime(2026, 12, 7, 12))
    monkeypatch.setattr(home.settings, "ringlog_web_url", "")

    mine = home.home_view(session, me.id, me.name)
    colleague = home.home_view(session, mate.id, mate.name)
    assert texts(mine)[0] == "나의 마을"
    progress = next(t for t in texts(mine) if "온보딩 가이드" in t and "작업일" in t)
    assert progress == (  # 마지막 작업일(11/30)이 7일 전이라 공사가 멈춰 있다
        "*🪵 온보딩 가이드*\n작업일 1일 · 다음 층까지 4일 · 최근 7일 작업 없음"
    )
    assert "우체통" not in texts(mine)  # 우체통 요약은 홈 탭에 두지 않는다 (웹 우체통에서 본다)
    assert not any("온보딩 가이드" in t for t in texts(colleague))
    assert not blocks_of(mine, "actions") and not blocks_of(mine, "image")
    # 내 목표 이름을 묶음 제목으로 넣은 업무일지 양식
    template = next(t for t in texts(mine) if t.startswith("```"))
    assert "- 오늘 한 일\n  1. 온보딩 가이드\n     - " in template
    assert "[문제]" in template and "- 내일 계획" in template


def test_opening_home_links_existing_user_and_adds_web_links(engine, monkeypatch) -> None:
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        session.add(User(name="이나영", email="nayoung@example.com"))  # 이메일로 잇는다
        session.commit()
    monkeypatch.setattr(home, "local_now", lambda: datetime(2026, 12, 7, 12))
    monkeypatch.setattr(home.settings, "ringlog_web_url", "https://ringlog.example/")
    client = FakeClient()
    home.publish_home(
        "U_NAYOUNG",
        client,
        lambda _: SlackProfile(name="이나영", email="nayoung@example.com"),
        factory,
    )

    with factory() as session:
        users = list(session.scalars(select(User)))
    assert len(users) == 1 and users[0].slack_user_id == "U_NAYOUNG"
    assert client.published[0]["user_id"] == "U_NAYOUNG"
    view = client.published[0]["view"]
    [actions] = blocks_of(view, "actions")
    # 로그인 화면을 거치지 않고, 로그인이 살아 있으면 곧장 마을로 (/auth/slack/open)
    assert [b["url"] for b in actions["elements"]] == [
        "https://ringlog.example/auth/slack/open?next=%2F"
    ]
    assert [b["text"]["text"] for b in actions["elements"]] == ["Ringtopia로 가기"]
    assert "우체통" not in [b["text"]["text"] for b in blocks_of(view, "header")]


def test_journal_template_lists_goals_in_order() -> None:
    from types import SimpleNamespace

    goals = [SimpleNamespace(title="AI 면접 프로젝트"), SimpleNamespace(title="GA Insight")]
    text = home.journal_template(goals)  # type: ignore[arg-type]
    assert text.startswith("- 오늘 한 일\n  1. AI 면접 프로젝트\n     - \n  2. GA Insight\n")


def test_home_shows_village_picture_and_goal_links(session: Session, monkeypatch) -> None:
    world = build_world(session)
    me = world["me"]
    write(session, me, WEEK_START, done("가이드 작성", world["guide"]))
    monkeypatch.setattr(home, "local_now", lambda: datetime(2026, 12, 7, 12))
    monkeypatch.setattr(home.settings, "ringlog_web_url", "https://ringlog.example")

    view = home.home_view(session, me.id, me.name)
    [image] = blocks_of(view, "image")
    url = urlparse(image["image_url"])
    assert url.netloc == "ringlog.example" and url.path == "/api/village-image"
    query = parse_qs(url.query)
    assert village_image.read_token(query["token"][0]) == me.id
    assert len(query["v"][0]) == 12
    goal_buttons = [b["accessory"]["url"] for b in blocks_of(view, "section") if "accessory" in b]
    gid = world["guide"].id
    assert f"https://ringlog.example/auth/slack/open?next=%2Fgoals%2F{gid}" in goal_buttons

    # 마을이 바뀌면(작업일이 늘면) 그림 주소도 바뀌어 Slack이 새 그림을 받는다
    write(session, me, WEEK_END, done("가이드 보완", world["guide"]))
    again = blocks_of(home.home_view(session, me.id, me.name), "image")[0]["image_url"]
    assert again != image["image_url"]


def test_goal_progress_by_stage() -> None:
    base = {"title": "결제 <모듈>", "next_floor_in": 3, "crane_active": True}
    assert home.goal_progress({**base, "stage": "building", "work_days": 27, "floors": 5}) == (
        "*🪵 결제 &lt;모듈&gt;*\n작업일 27일 · 다음 층까지 3일 · 공사 중"
    )
    assert home.goal_progress(
        {**base, "stage": "completed", "work_days": 12, "floors": 2}
    ).endswith("\n작업일 12일 · 완공")
    assert home.goal_progress({**base, "stage": "lot", "work_days": 0, "floors": 0}) == (
        "*🪵 결제 &lt;모듈&gt;*\n작업일 0일 · 착공 전 · 첫 작업일을 기다려요"
    )


def test_image_token_rejects_tampering() -> None:
    token = village_image.make_token(7)
    assert village_image.read_token(token) == 7
    assert village_image.read_token(token.replace("7.", "8.", 1)) is None
    assert village_image.read_token("7.") is None
    assert village_image.read_token("garbage") is None


def test_publish_retries_without_picture_when_slack_rejects_it(engine, monkeypatch) -> None:
    from slack_sdk.errors import SlackApiError

    class RejectsImages(FakeClient):
        rejected = 0

        def views_publish(self, **kwargs) -> None:
            if any(b["type"] == "image" for b in kwargs["view"]["blocks"]):
                self.rejected += 1
                raise SlackApiError("downloading image failed", {"ok": False})
            super().views_publish(**kwargs)

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        session.add(
            Quarter(year=2026, quarter=4, start_date=date(2026, 10, 1), end_date=date(2026, 12, 31))
        )
        session.commit()
    monkeypatch.setattr(home, "local_now", lambda: datetime(2026, 12, 7, 12))
    monkeypatch.setattr(home.settings, "ringlog_web_url", "https://ringlog.example/")
    monkeypatch.setattr(
        home, "image_url", lambda *_: "https://ringlog.example/api/village-image?v=1"
    )
    client = RejectsImages()
    home.publish_home(
        "U_NAYOUNG", client, lambda _: SlackProfile(name="이나영", email=None), factory
    )
    [published] = client.published
    assert client.rejected == 1
    assert not blocks_of(published["view"], "image")
