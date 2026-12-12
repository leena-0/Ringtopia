"""회원가입·로그인 (#44): Slack, 가입 정보, 역할, 기존 일지 작성자 연결."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core import auth
from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models import Company, Department, Journal, User, UserRole
from app.reports.periods import local_now, week_of
from app.reports.scheduler import users_for
from app.routers.me import get_backlog_runner
from app.services.linker import process_journal, process_pending
from app.services.llm import LLMError
from app.slack import ingest
from app.slack.oidc import (
    SlackIdentity,
    SlackLoginError,
    SlackMember,
    get_slack_auth,
    identity_from_claims,
)
from tests.factories import member as make_member

TEAM = "T_HEROES"
WEB = "http://web.test"


class FakeSlack:
    def __init__(self) -> None:
        self.identity = SlackIdentity(
            user_id="U_NA", team_id=TEAM, name="이나영", email="na@heroes.com",
            email_verified=True, picture="https://img/na.png", team_name="10M_Heroes",
        )  # fmt: skip
        self.member_info: SlackMember | None = SlackMember(deleted=False, guest=False, title="HR")
        self.nonces: list[str] = []
        self.teams: list[str | None] = []
        self.tokens: list[str | None] = []

    def authorize_url(self, state: str, nonce: str, team: str | None = None) -> str:
        self.teams.append(team)
        return f"https://slack.test/authorize?state={state}"

    def identify(self, code: str, nonce: str) -> SlackIdentity:
        if code == "bad":
            raise SlackLoginError("slack_failed")
        self.nonces.append(nonce)
        return self.identity

    def member(self, slack_user_id: str, bot_token: str | None) -> SlackMember | None:
        self.tokens.append(bot_token)
        return self.member_info


@pytest.fixture(autouse=True)
def configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "slack_client_id", "cid")
    monkeypatch.setattr(settings, "slack_client_secret", SecretStr("secret"))
    monkeypatch.setattr(settings, "slack_team_id", TEAM)
    monkeypatch.setattr(settings, "ringlog_web_url", WEB)
    monkeypatch.setattr(settings, "admin_emails", "")


@pytest.fixture
def slack() -> FakeSlack:
    return FakeSlack()


@pytest.fixture
def backlog() -> list[int]:
    """동의 직후 밀린 일지 분석을 요청받은 사용자 id"""
    return []


@pytest.fixture
def client(engine: Engine, slack: FakeSlack, backlog: list[int]) -> Iterator[TestClient]:
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def _db() -> Iterator[Session]:
        with factory() as s:
            yield s

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_slack_auth] = lambda: slack
    app.dependency_overrides[get_backlog_runner] = lambda: backlog.append
    yield TestClient(app, follow_redirects=False)
    app.dependency_overrides.clear()


@pytest.fixture
def company(session: Session) -> Company:
    """시드·마이그레이션이 만든, 워크스페이스가 아직 정해지지 않은 회사"""
    c = Company(name="우리 회사")
    session.add(c)
    session.commit()
    return c


@pytest.fixture
def dept(session: Session, company: Company) -> Department:
    d = Department(name="경영관리", code="mgmt", company_id=company.id)
    session.add(d)
    session.commit()
    return d


def slack_login(client: TestClient, code: str = "ok"):
    start = client.get("/auth/slack/login")
    assert start.status_code == 302
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    return client.get("/auth/slack/callback", params={"code": code, "state": state})


def error_of(res) -> str | None:
    assert res.status_code == 302
    return parse_qs(urlparse(res.headers["location"]).query).get("error", [None])[0]


def users(session: Session) -> list[User]:
    session.expire_all()
    return list(session.scalars(select(User).order_by(User.id)))


def journal(session: Session, user: User) -> None:
    session.add(Journal(user_id=user.id, raw_text="오늘 한 일", work_date=date(2026, 12, 1)))
    session.commit()


# ---------- Slack ----------


class TestSlackLogin:
    def test_new_user(self, client: TestClient, session: Session) -> None:
        res = slack_login(client)
        assert res.headers["location"] == f"{WEB}/"
        me = client.get("/api/me").json()  # 세션 쿠키로 로그인됨
        assert me["slack_user_id"] == "U_NA" and me["email"] == "na@heroes.com"
        assert me["job_title"] == "HR" and me["avatar_url"] == "https://img/na.png"
        assert me["signed_up"] is False and me["role"] == "member"
        assert users(session)[0].email_verified_at is not None

    def test_slack_button_opens_village_when_signed_in(self, client: TestClient) -> None:
        """Slack 앱 홈 버튼: 로그인이 살아 있으면 로그인 화면 없이 곧장 그 화면으로."""
        slack_login(client)
        res = client.get("/auth/slack/open", params={"team": TEAM, "next": "/goals/3"})
        assert res.status_code == 302 and res.headers["location"] == f"{WEB}/goals/3"

    def test_slack_button_signs_in_then_returns(self, client: TestClient, slack: FakeSlack) -> None:
        """로그인이 없으면 로그인 화면 대신 그 워크스페이스 Slack 로그인으로, 끝나면 그 화면으로."""
        start = client.get("/auth/slack/open", params={"team": "T0HEROES", "next": "/goals/3"})
        assert start.headers["location"].startswith("https://slack.test/authorize")
        assert slack.teams[-1] == "T0HEROES"
        state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
        done = client.get("/auth/slack/callback", params={"code": "ok", "state": state})
        assert done.headers["location"] == f"{WEB}/goals/3"
        assert client.get("/api/me").status_code == 200

    @pytest.mark.parametrize("bad", ["//evil.com", "https://evil.com", "/\\evil.com", "/a?b=1"])
    def test_slack_button_stays_on_site(self, client: TestClient, bad: str) -> None:
        slack_login(client)
        res = client.get("/auth/slack/open", params={"next": bad})
        assert res.headers["location"] == f"{WEB}/"

    def test_links_journal_author(self, client: TestClient, session: Session) -> None:
        """Slack 봇이 먼저 만든 사용자에 그대로 로그인한다. 지난 일지가 이어진다."""
        author = User(name="나영(표시 이름)", slack_user_id="U_NA")
        session.add(author)
        session.commit()
        journal(session, author)
        slack_login(client)
        me = client.get("/api/me").json()
        assert me["id"] == author.id and me["journal_count"] == 1
        assert me["name"] == "이나영"  # Slack 이름으로 갱신
        assert len(users(session)) == 1

    def test_links_preregistered_by_verified_email(
        self, client: TestClient, session: Session
    ) -> None:
        pre = User(name="이나영", email="NA@heroes.com")
        session.add(pre)
        session.commit()
        slack_login(client)
        assert client.get("/api/me").json()["id"] == pre.id
        assert users(session)[0].slack_user_id == "U_NA"

    def test_unverified_email_is_not_linked(
        self, client: TestClient, session: Session, slack: FakeSlack
    ) -> None:
        pre = User(name="이나영", email="na@heroes.com")
        session.add(pre)
        session.commit()
        slack.identity = SlackIdentity("U_NA", TEAM, "이나영", "na@heroes.com", False, None)
        slack_login(client)
        rows = users(session)
        assert len(rows) == 2 and rows[1].email is None and rows[0].slack_user_id is None

    def test_same_name_is_not_linked(self, client: TestClient, session: Session) -> None:
        session.add(User(name="이나영"))
        session.commit()
        slack_login(client)
        assert len(users(session)) == 2

    @pytest.mark.parametrize(
        ("change", "code"),
        [
            ({"team_id": "T_OTHER"}, "other_workspace"),
            ({"member": SlackMember(deleted=False, guest=True, title=None)}, "not_allowed"),
            ({"member": SlackMember(deleted=True, guest=False, title=None)}, "not_allowed"),
        ],
    )
    def test_rejected(
        self, client: TestClient, session: Session, slack: FakeSlack, change: dict, code: str
    ) -> None:
        if "team_id" in change:
            i = slack.identity
            slack.identity = SlackIdentity(
                i.user_id, change["team_id"], i.name, i.email, True, None
            )
        else:
            slack.member_info = change["member"]
        assert error_of(slack_login(client)) == code
        assert users(session) == [] and client.get("/api/me").status_code == 401

    def test_inactive(self, client: TestClient, session: Session) -> None:
        session.add(User(name="이나영", slack_user_id="U_NA", is_active=False))
        session.commit()
        assert error_of(slack_login(client)) == "inactive"

    def test_state_mismatch_and_cancel(self, client: TestClient) -> None:
        client.get("/auth/slack/login")
        res = client.get("/auth/slack/callback", params={"code": "ok", "state": "forged"})
        assert error_of(res) == "state_mismatch"
        res = client.get("/auth/slack/callback", params={"error": "access_denied"})
        assert error_of(res) == "slack_cancelled"
        assert error_of(slack_login(client, code="bad")) == "slack_failed"

    def test_not_configured(self, client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(settings, "slack_client_id", "")
        assert error_of(client.get("/auth/slack/login")) == "slack_not_configured"

    def test_nonce_is_passed(self, client: TestClient, slack: FakeSlack) -> None:
        slack_login(client)
        assert len(slack.nonces) == 1 and slack.nonces[0]


class TestIdToken:
    def claims(self, **kw) -> dict:
        return {
            "iss": "https://slack.com", "aud": "cid", "nonce": "n", "exp": 2_000,
            "sub": "U1", "https://slack.com/user_id": "U1", "https://slack.com/team_id": TEAM,
            "email": "A@B.com", "email_verified": True, "name": "에이",
        } | kw  # fmt: skip

    def test_valid(self) -> None:
        i = identity_from_claims(self.claims(), "n", now=1_000)
        assert (i.user_id, i.team_id, i.email, i.email_verified) == ("U1", TEAM, "a@b.com", True)

    @pytest.mark.parametrize(
        "bad", [{"nonce": "x"}, {"aud": "other"}, {"iss": "https://evil"}, {"exp": 999}]
    )
    def test_invalid(self, bad: dict) -> None:
        with pytest.raises(SlackLoginError):
            identity_from_claims(self.claims(**bad), "n", now=1_000)


# ---------- 역할 ----------


class TestAdminRole:
    def test_granted_and_revoked_at_login(
        self, client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(settings, "admin_emails", " Boss@x.com , na@heroes.com")
        slack_login(client)
        assert client.get("/api/me").json()["role"] == "admin"
        monkeypatch.setattr(settings, "admin_emails", "boss@x.com")
        slack_login(client)
        assert client.get("/api/me").json()["role"] == "member"

    def test_department_admin_only(
        self, client: TestClient, session: Session, company: Company
    ) -> None:
        co = {"company_id": company.id}
        member = make_member("사원", email="m@heroes.com", **co)
        admin = make_member("관리자", email="a@heroes.com", role=UserRole.ADMIN, **co)
        session.add_all([member, admin])
        session.commit()
        body = {"name": "R&D", "code": "rnd"}
        h = lambda u: {"X-User-Id": str(u.id)}  # noqa: E731
        assert client.post("/departments", json=body).status_code == 401
        assert client.post("/departments", json=body, headers=h(member)).status_code == 403
        created = client.post("/departments", json=body, headers=h(admin))
        assert created.status_code == 201
        assert client.post("/departments", json=body, headers=h(admin)).status_code == 409
        dept_id = created.json()["id"]
        res = client.patch(f"/departments/{dept_id}", json={"name": "연구개발"}, headers=h(admin))
        assert res.json()["name"] == "연구개발"
        assert [d["name"] for d in client.get("/departments", headers=h(member)).json()] == [
            "연구개발"
        ]

    def test_first_admin_creates_department_before_signup(
        self, client: TestClient, session: Session, company: Company
    ) -> None:
        """새 회사: 부서가 없어 가입을 못 마친 첫 관리자도 부서를 만들고 가입할 수 있다."""
        admin = User(name="첫 관리자", email="boss@heroes.com", role=UserRole.ADMIN,
                     company_id=company.id)  # fmt: skip
        newbie = User(name="가입 전 사원", email="new@heroes.com", company_id=company.id)
        session.add_all([admin, newbie])
        session.commit()
        h = lambda u: {"X-User-Id": str(u.id)}  # noqa: E731
        # 화면은 이름만 보낸다. 코드는 서버가 만든다
        res = client.post("/departments", json={"name": "운영팀"}, headers=h(admin))
        assert res.status_code == 201 and res.json()["code"].startswith("dept-")
        assert (
            client.post("/departments", json={"name": "몰래"}, headers=h(newbie)).status_code == 403
        )
        res = client.put(
            "/api/me/signup",
            json={"department_id": res.json()["id"], "consent": True},
            headers=h(admin),
        )
        assert res.status_code == 200 and res.json()["signed_up"]


# ---------- 이메일 가입·로그인 ----------


def join(client: TestClient, dept: Department) -> dict:
    """Slack으로 로그인하고 가입 정보까지 마친다."""
    slack_login(client)
    body = {"department_id": dept.id, "consent": True}
    return client.put("/api/me/signup", json=body).json()


def test_email_login_is_gone(client: TestClient) -> None:
    """로그인은 Slack으로만 한다."""
    body = {"email": "ye@heroes.com", "password": "correct-horse"}
    for path in ("/auth/signup", "/auth/login", "/auth/password/forgot", "/auth/password/reset"):
        assert client.post(path, json=body).status_code in (404, 405)
    assert client.put("/api/me/password", json={"new_password": "x" * 8}).status_code in (404, 405)


# ---------- 가입 정보 ----------


class TestSignupDetails:
    def test_complete(
        self, client: TestClient, session: Session, dept: Department, backlog: list[int]
    ) -> None:
        slack_login(client)
        # 가입 전: 내 정보·부서 목록·가입 정보 입력만 되고, 나머지 API는 403
        assert client.get("/api/me").status_code == 200
        assert client.get("/departments").status_code == 200
        for path in ["/api/village", "/api/users", "/api/mailbox/pending-links"]:
            assert client.get(path).status_code == 403, path
        body = {"department_id": dept.id, "job_title": "  인사  운영 ", "consent": True}
        assert client.put("/api/me/signup", json=body | {"consent": False}).status_code == 400
        assert client.put("/api/me/signup", json=body | {"department_id": 999}).status_code == 400
        assert client.put("/api/me/signup", json={"consent": True}).status_code == 422
        me = client.put("/api/me/signup", json=body).json()
        assert me["signed_up"] and me["department_id"] == dept.id and me["job_title"] == "인사 운영"
        user = users(session)[0]
        assert user.consented_at is not None and user.signed_up_at is not None
        assert backlog == [user.id]  # 동의하자마자 밀린 일지 분석
        assert client.get("/api/users").status_code == 200
        # 부서를 고쳐도 밀린 일지 분석을 다시 요청하지 않는다
        client.put("/api/me/signup", json=body | {"job_title": None})
        assert backlog == [user.id]


# ---------- 회사 = Slack 워크스페이스 ----------


class TestCompany:
    def test_first_login_adopts_existing_company(
        self, client: TestClient, session: Session, company: Company
    ) -> None:
        """시드·마이그레이션의 '우리 회사'를 첫 워크스페이스로 삼고 이름을 워크스페이스 이름으로."""
        slack_login(client)
        me = client.get("/api/me").json()
        assert me["company"] == {"id": company.id, "name": "10M_Heroes"}
        session.refresh(company)
        assert company.slack_team_id == TEAM

    def test_creates_company_and_follows_rename(
        self, client: TestClient, session: Session, slack: FakeSlack
    ) -> None:
        slack_login(client)
        slack.identity = replace(slack.identity, team_name="10M Heroes 팀")
        slack_login(client)
        rows = session.scalars(select(Company)).all()
        assert [(c.name, c.slack_team_id) for c in rows] == [("10M Heroes 팀", TEAM)]

    def test_account_of_other_company_is_rejected(
        self, client: TestClient, session: Session
    ) -> None:
        other = Company(name="남의 회사", slack_team_id="T_OTHER")
        session.add(other)
        session.flush()
        session.add(User(name="이나영", slack_user_id="U_NA", company_id=other.id))
        session.commit()
        assert error_of(slack_login(client)) == "other_workspace"

    def test_everything_stays_inside_my_company(
        self, client: TestClient, session: Session, company: Company, dept: Department
    ) -> None:
        company.slack_team_id = TEAM  # 이미 이 워크스페이스로 정해진 회사
        other = Company(name="남의 회사", slack_team_id="T_OTHER")
        session.add(other)
        session.flush()
        their_dept = Department(name="남의 부서", code="x", company_id=other.id)
        mate = make_member("동료", company_id=company.id)
        stranger = make_member("남", company_id=other.id)
        session.add_all([their_dept, mate, stranger])
        session.commit()

        slack_login(client)
        assert [d["name"] for d in client.get("/departments").json()] == ["경영관리"]
        body = {"department_id": their_dept.id, "consent": True}
        assert client.put("/api/me/signup", json=body).status_code == 400
        client.put("/api/me/signup", json=body | {"department_id": dept.id})
        assert [u["name"] for u in client.get("/api/users").json()] == ["동료"]


# ---------- 세션 ----------


class TestSession:
    def test_user_id_header_only_when_allowed(
        self, client: TestClient, session: Session, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        u = User(name="나영")
        session.add(u)
        session.commit()
        assert client.get("/api/me", headers={"X-User-Id": str(u.id)}).status_code == 200
        monkeypatch.setattr(settings, "allow_user_id_header", False)
        assert client.get("/api/me", headers={"X-User-Id": str(u.id)}).status_code == 401

    def test_deactivated_user_loses_session(self, client: TestClient, session: Session) -> None:
        slack_login(client)
        assert client.get("/api/me").status_code == 200
        user = users(session)[0]
        user.is_active = False
        session.commit()
        assert client.get("/api/me").status_code == 401

    def test_oauth_state_cookie(self) -> None:
        state, nonce, cookie = auth.new_oauth_state(now=1_000)
        assert auth.read_oauth_state(cookie, state, now=1_001) == nonce
        assert auth.read_oauth_state(cookie, "other", now=1_001) is None
        assert auth.read_oauth_state(cookie, state, now=1_000 + auth.OAUTH_TTL + 1) is None
        assert (
            auth.read_oauth_state(cookie.replace(state, "x" * len(state)), "x" * len(state)) is None
        )


# ---------- 업무일지 AI 분석 동의 ----------


class NoLLM:
    def __init__(self) -> None:
        self.calls = 0

    def complete_json(self, system: str, user: str, schema: dict) -> dict:
        self.calls += 1
        raise LLMError("테스트: LLM을 부르면 안 되는 곳")


class TestConsent:
    def test_journals_of_unconsented_users_are_kept_but_not_analyzed(
        self, session: Session
    ) -> None:
        stranger, agreed = User(name="미가입"), make_member("동의함")
        session.add_all([stranger, agreed])
        session.commit()
        for u in (stranger, agreed):
            journal(session, u)
        llm = NoLLM()
        j = session.scalar(select(Journal).where(Journal.user_id == stranger.id))
        assert process_journal(session, j, llm) is False and j.processed_at is None
        ok, failed = process_pending(session, llm)
        assert (ok, failed) == (1, 0)  # 동의한 사람 일지만 처리한다
        assert j.processed_at is None
        # 동의하면 남아 있던 일지가 처리 대상이 된다
        stranger.consented_at = local_now()
        session.commit()
        assert process_pending(session, NoLLM(), user_id=stranger.id) == (1, 0)
        assert j.processed_at is not None

    def test_reports_only_for_consented(self, session: Session) -> None:
        stranger, agreed = User(name="미가입"), make_member("동의함")
        session.add_all([stranger, agreed])
        session.commit()
        for u in (stranger, agreed):
            journal(session, u)
        assert users_for(session, week_of(date(2026, 12, 1)), None) == [agreed.id]

    def test_no_report_for_week_before_joining(self, session: Session) -> None:
        """오늘 가입한 사람에게 가입 전 주의 주간 리포트를 만들지 않는다."""
        old, new = make_member("예전부터"), make_member("오늘 가입")
        new.consented_at = datetime(2026, 12, 11, 3, 10)
        session.add_all([old, new])
        session.commit()
        for u in (old, new):
            journal(session, u)
        assert users_for(session, week_of(date(2026, 12, 1)), None) == [old.id]


# ---------- Slack 일지 수집과의 관계 ----------


class TestIngestLinking:
    def fetch(self, name: str, email: str | None = None):
        return lambda _uid: ingest.SlackProfile(name=name, email=email)

    def test_name_match_skips_accounts_with_email(self, session: Session) -> None:
        """이메일이 있는 '김민수'에 Slack의 다른 '김민수' 일지가 붙지 않는다."""
        signed = User(name="김민수", email="ms@heroes.com")
        session.add(signed)
        session.commit()
        user = ingest.get_or_create_user(session, "U_MS2", self.fetch("김민수"))
        assert user.id != signed.id

    def test_email_match_links_preregistered_account(self, session: Session) -> None:
        signed = User(name="김민수", email="ms@heroes.com")
        session.add(signed)
        session.commit()
        user = ingest.get_or_create_user(session, "U_MS", self.fetch("민수", "MS@heroes.com"))
        assert user.id == signed.id and user.slack_user_id == "U_MS"
