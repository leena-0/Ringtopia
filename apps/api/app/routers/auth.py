"""회원가입·로그인 API. 규칙은 app/services/accounts.py에 있다.

- 가입·로그인: GET /auth/slack/login → Slack → GET /auth/slack/callback → 웹 / 로 리다이렉트
- Slack 앱 홈 버튼: GET /auth/slack/open → 이미 로그인돼 있으면 곧장 그 화면, 아니면 Slack 로그인을
  거쳐 그 화면으로 (로그인 화면을 거치지 않는다)
  실패하면 웹 /login?error=<code> 로 보낸다. 가입은 Slack으로만 한다.
- 가입 정보(부서·직무·동의)는 로그인한 뒤 PUT /api/me/signup (app/routers/me.py)
"""

import logging
import re
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Cookie, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core import auth
from app.core.config import settings
from app.core.db import get_db
from app.services import accounts
from app.services.accounts import AccountError
from app.slack import workspaces
from app.slack.oidc import SlackAuth, SlackLoginError, get_slack_auth

logger = logging.getLogger("ringlog.auth")

router = APIRouter(prefix="/auth", tags=["auth"])

DB = Annotated[Session, Depends(get_db)]
Slack = Annotated[SlackAuth, Depends(get_slack_auth)]


def _web(path: str, **query: str) -> str:
    return f"{settings.web_base_url}{path}" + (f"?{urlencode(query)}" if query else "")


# ---------- Slack ----------


_TEAM = re.compile(r"^[TE][A-Z0-9]{2,30}$")
# 로그인한 뒤 돌아갈 웹 경로. 다른 사이트로 새지 않게 /로 시작하는 짧은 경로만 받는다 (//host 금지)
_NEXT = re.compile(r"^/(?![/\\])[A-Za-z0-9/_-]{0,200}$")
NEXT_COOKIE = "ringlog_next"


def _safe_next(next_: str | None) -> str:
    return next_ if next_ and _NEXT.match(next_) else "/"


@router.get("/slack/login")
def slack_login(
    slack: Slack,
    team: Annotated[str | None, Query(description="이 워크스페이스로 바로 안내 (T...)")] = None,
    next_: Annotated[str | None, Query(alias="next", description="로그인한 뒤 갈 웹 경로")] = None,
) -> RedirectResponse:
    """team이 없으면 .env의 기본 워크스페이스(SLACK_TEAM_ID)로 안내한다."""
    if not (settings.slack_client_id and settings.slack_client_secret.get_secret_value()):
        return RedirectResponse(_web("/login", error="slack_not_configured"), status_code=302)
    team = team if team and _TEAM.match(team) else (settings.slack_team_id or None)
    state, nonce, cookie = auth.new_oauth_state()
    response = RedirectResponse(slack.authorize_url(state, nonce, team), status_code=302)
    response.set_cookie(
        auth.OAUTH_COOKIE,
        cookie,
        max_age=auth.OAUTH_TTL,
        path="/auth/slack",
        httponly=True,
        samesite="lax",
        secure=settings.environment != "local",
    )
    path = _safe_next(next_)
    if path != "/":
        response.set_cookie(
            NEXT_COOKIE, path, max_age=auth.OAUTH_TTL, path="/auth/slack", httponly=True,
            samesite="lax", secure=settings.environment != "local",
        )  # fmt: skip
    return response


@router.get("/slack/open")
def slack_open(
    db: DB,
    slack: Slack,
    team: Annotated[str | None, Query(description="Slack 워크스페이스 (T...)")] = None,
    next_: Annotated[str | None, Query(alias="next", description="열 웹 경로")] = None,
    ringlog_session: Annotated[str | None, Cookie(alias=settings.session_cookie)] = None,
) -> RedirectResponse:
    """Slack 앱 홈의 'Ringtopia로 가기'·'자세히' 버튼.

    이 브라우저에 로그인이 살아 있으면 곧장 그 화면으로 보낸다. 없거나 끊겼으면 로그인 화면 대신
    그 워크스페이스의 Slack 로그인으로 바로 보내고, 끝나면 그 화면으로 돌아온다.
    """
    if auth.session_user(db, ringlog_session) is not None:
        return RedirectResponse(_web(_safe_next(next_)), status_code=302)
    return slack_login(slack, team, next_)


@router.get("/slack/callback")
def slack_callback(
    db: DB,
    slack: Slack,
    code: str | None = Query(None),
    state: str = Query(""),
    error: str | None = Query(None),
    oauth_cookie: Annotated[str | None, Cookie(alias=auth.OAUTH_COOKIE)] = None,
    next_cookie: Annotated[str | None, Cookie(alias=NEXT_COOKIE)] = None,
) -> RedirectResponse:
    def fail(code_: str) -> RedirectResponse:
        r = RedirectResponse(_web("/login", error=code_), status_code=302)
        r.delete_cookie(auth.OAUTH_COOKIE, path="/auth/slack")
        r.delete_cookie(NEXT_COOKIE, path="/auth/slack")
        return r

    if error or not code:
        return fail("slack_cancelled")
    nonce = auth.read_oauth_state(oauth_cookie, state)
    if nonce is None:
        return fail("state_mismatch")
    try:
        identity = slack.identify(code, nonce)
        token = workspaces.token_for_team(db, identity.team_id)
        user = accounts.slack_user(db, identity, slack.member(identity.user_id, token))
        # 가입 전이면 웹이 가입 화면으로 다시 보낸다 ((main)/layout.tsx)
        response = RedirectResponse(_web(_safe_next(next_cookie)), status_code=302)
        accounts.sign_in(db, response, user)
    except SlackLoginError as e:
        logger.warning("Slack 로그인 실패: %s", e)
        db.rollback()
        return fail(e.code)
    except AccountError as e:
        db.rollback()
        return fail(e.code)
    response.delete_cookie(auth.OAUTH_COOKIE, path="/auth/slack")
    response.delete_cookie(NEXT_COOKIE, path="/auth/slack")
    return response
