"""로그인한 사용자.

세션은 서명한 쿠키(`user_id.세션버전.만료시각.서명`)다. Slack 로그인, 이메일 로그인, 시연용 로그인이
모두 같은 쿠키를 만든다. (app/services/accounts.sign_in)
세션 버전은 users.session_version이다. 비밀번호를 바꾸면 올라가서 그 전에 발급한 쿠키가 모두 끊긴다.

라우터가 쓰는 의존성
- CurrentUser: 가입(부서·AI 분석 동의)까지 마친 사용자. 거의 모든 API가 이것을 쓴다.
- CurrentAccount: 로그인만 한 사용자. 내 정보, 가입 정보 입력, 부서 목록처럼 가입 전에 필요한 곳만.
- AdminUser: 가입을 마친 admin.
- AdminAccount: 로그인만 한 admin. 가입 화면에서 첫 부서를 만들 때만.
ALLOW_USER_ID_HEADER=true일 때(테스트, 로컬 Swagger)만 X-User-Id 헤더로도 받는다.
"""

import hashlib
import hmac
import secrets
import time
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.models import User


def _sign(payload: str) -> str:
    return hmac.new(
        settings.session_secret.get_secret_value().encode(), payload.encode(), hashlib.sha256
    ).hexdigest()


def make_session(user_id: int, version: int = 0, now: float | None = None) -> str:
    expires = int((now or time.time()) + settings.session_days * 86400)
    payload = f"{user_id}.{version}.{expires}"
    return f"{payload}.{_sign(payload)}"


def read_session(value: str | None, now: float | None = None) -> tuple[int, int] | None:
    """쿠키 → (user_id, 세션 버전). 모양이 틀리거나, 서명이 다르거나, 만료됐으면 None."""
    try:
        user_id, version, expires, sig = (value or "").split(".")
        payload = f"{user_id}.{version}.{expires}"
        if not hmac.compare_digest(sig, _sign(payload)) or int(expires) < (now or time.time()):
            return None
        return int(user_id), int(version)
    except ValueError:
        return None


def login(response: Response, user: User) -> None:
    response.set_cookie(
        settings.session_cookie,
        make_session(user.id, user.session_version or 0),
        max_age=settings.session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=settings.environment != "local",
    )


def logout(response: Response) -> None:
    response.delete_cookie(settings.session_cookie)


# ---------- Slack 로그인 state·nonce ----------
# 로그인 시작 때 쿠키에 넣고, 콜백에서 Slack이 돌려준 state와 비교한다. (CSRF 방지)

OAUTH_COOKIE = "ringlog_oauth"
OAUTH_TTL = 10 * 60


def new_oauth_state(now: float | None = None) -> tuple[str, str, str]:
    """(state, nonce, 쿠키 값)"""
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    payload = f"{state}.{nonce}.{int((now or time.time()) + OAUTH_TTL)}"
    return state, nonce, f"{payload}.{_sign(payload)}"


def read_oauth_state(value: str | None, state: str, now: float | None = None) -> str | None:
    """쿠키가 state와 맞으면 nonce, 아니면 None."""
    try:
        saved, nonce, expires, sig = (value or "").split(".")
        payload = f"{saved}.{nonce}.{expires}"
        if not hmac.compare_digest(sig, _sign(payload)) or int(expires) < (now or time.time()):
            return None
        return nonce if hmac.compare_digest(saved, state) else None
    except ValueError:
        return None


def session_user(db: Session, value: str | None) -> User | None:
    """세션 쿠키의 주인. 쿠키가 없거나 끊긴 세션이면 None."""
    session = read_session(value)
    if session is None:
        return None
    user = db.get(User, session[0])
    # 비밀번호를 바꾸기 전에 발급한 세션은 끊는다. 비활성화된 계정도 끊는다.
    if user is None or session[1] != (user.session_version or 0) or not user.is_active:
        return None
    return user


def current_account(
    db: Annotated[Session, Depends(get_db)],
    ringlog_session: Annotated[str | None, Cookie(alias=settings.session_cookie)] = None,
    x_user_id: Annotated[int | None, Header()] = None,
) -> User:
    """로그인한 사용자. 가입 정보를 아직 안 넣었어도 통과한다."""
    user: User | None = None
    if read_session(ringlog_session) is not None:
        user = session_user(db, ringlog_session)
    elif settings.allow_user_id_header and x_user_id is not None:
        user = db.get(User, x_user_id)
    # 비활성화된 계정은 남아 있는 세션도 끊는다.
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="로그인이 필요해요")
    return user


CurrentAccount = Annotated[User, Depends(current_account)]


def current_user(me: CurrentAccount, request: Request) -> User:
    """가입(부서·AI 분석 동의)을 마친 사용자. 웹 화면을 건너뛰고 API를 바로 불러도 막는다."""
    if me.signed_up_at is None or me.consented_at is None:
        raise HTTPException(status_code=403, detail="가입 정보를 먼저 입력해 주세요")
    # 이 요청이 마을을 바꾸면 끝난 뒤 Slack 앱 홈도 다시 게시한다 (main.py의 미들웨어)
    request.state.slack_user_id = me.slack_user_id
    return me


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(me: CurrentUser) -> User:
    """회사 설정(부서·분기·회사 목표·KPI) 관리용. 다른 사람 데이터를 보는 권한은 아니다."""
    if not me.is_admin:
        raise HTTPException(status_code=403, detail="관리자만 할 수 있어요")
    return me


AdminUser = Annotated[User, Depends(require_admin)]


def require_admin_account(me: CurrentAccount) -> User:
    """가입(부서 고르기) 전에도 되는 관리자 일. 새 회사의 첫 관리자가 부서부터 만들 수 있게 한다."""
    if not me.is_admin:
        raise HTTPException(status_code=403, detail="관리자만 할 수 있어요")
    return me


AdminAccount = Annotated[User, Depends(require_admin_account)]
