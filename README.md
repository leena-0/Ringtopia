<div align="center">

<img src="apps/web/public/ringtopia-logo-brown.png" alt="Ringtopia" width="360" />

### 매일 쓴 업무일지가 내 마을의 목표 건물이 되고, 지나간 분기는 나이테로 남아요 🌱

**[서비스 바로가기](https://ringtopia.duckdns.org)** · **[시연 영상](https://drive.google.com/file/d/1k5IJHWB_cgVqICAHQiu2gT3tIF1Foo5S/view?usp=drive_link)** · **[소개 자료](https://drive.google.com/file/d/124AMdg0s6mCFMq3q2xTjcX_AmbjVjDz4/view?usp=drive_link)**


</div>

---

## 📌 한눈에 보기

> **개발 트랙 ② 서비스 운영을 돕는 AI 에이전트 만들기** <br />
> 반복되는 **업무 기록 정리와 목표 진행 확인**을 AI 에이전트 링링이가 돕고, 판단의 마지막은 담당자가 해요.

<table>
  <tr>
    <th width="120">문제 정의</th>
    <td><b>누가</b> 매일 Slack에 업무일지를 쓰는 IT 서비스 회사 직원과 팀 리더.<br /><b>어떤 장면</b> ① 일지는 쌓이는데 어느 목표의 일인지 따로 정리하지 않아, 목표가 얼마나 진행됐는지 알 수 없어요. ② 분기 말 셀프리뷰 때 "내가 뭘 했더라?" 하며 몇 달 치 일지를 다시 뒤져요. ③ 막힌 일을 먼저 풀어 본 동료가 있어도, 그 경험은 지난 일지 속에 묻혀 찾을 수 없어요.</td>
  </tr>
  <tr>
    <th>직접 써 보기</th>
    <td>Slack 워크스페이스에 봇을 설치하고 로그인하면 일지 수집 → 목표 연결 → 마을 → 해결 노트 → 평가 근거 PDF까지 전부 실제로 동작해요. 다른 회사도 봇 설치만으로 따로 쓸 수 있어요.</td>
  </tr>
  <tr>
    <th>AI 활용도</th>
    <td><b>어디에</b> 일지-목표 연결, 해결 노트 대화와 동료 경험 검색, 평가 근거 리뷰 초안.<br /><b>왜</b> 매일 반복되는 정리와 검색이라 사람이 하기엔 시간이 들고, 규칙만으로는 문장의 뜻을 알 수 없어서.<br /><b>무엇이 달라졌나</b> 일지만 쓰면 목표 진척이 저절로 쌓이고, 평가 때는 근거가 묶인 PDF가 우체통으로 와요. 막히면 동료에게 묻기 전에 익명으로 비슷한 경험을 찾아요.</td>
  </tr>
  <tr>
    <th>사람의 확인</th>
    <td>애매한 일지-목표 연결은 사람이 정하고, 도움 될 해결 경험도 사람이 골라요. 숫자는 DB에서 계산하고, LLM이 찾은 문장은 원문에 있을 때만 받아요.</td>
  </tr>
  <tr>
    <th>사용 방법</th>
    <td>평소처럼 Slack에 일지를 쓰면 끝. 나머지는 내 마을에서 보여요.</td>
  </tr>
</table>

---

## 🌳 Ringtopia는 이런 곳이에요

일한 시간이 사라지지 않고, 나의 성장과 기여를 확인할 수 있는 **역사**로 남는 아바타 소셜 서비스

- 🧑‍🌾 **아바타에 나를 담아요**: 얼굴, 모자, 옷 색, 나이테 땅, 마을 이름을 직접 골라요. 마을에 서 있는 아바타가 곧 일하는 나예요. 고른 모자를 안전모 삼아 내 목표 건물을 직접 지어요.
- 🏗️ **일한 만큼 마을이 자라요**: Slack에 평소처럼 쓰는 업무일지가 **목표**와 이어지고, 쌓인 일이 나의 마을 위의 건물로 올라가요.
- 🏘️ **동료의 마을에 놀러 가요**: 이웃 마을을 구경하고 방명록에 응원을 남겨요. 함께 짓는 목표는 동료 아바타가 인부가 되어 같이 일하고, 내 해결 경험이 누군가를 도우면 내 정원에 꽃이 피어요.

| 마을에서 | 실제로는 |
|---|---|
| 🏠 **건물** 한 채 | 목표 하나. 일한 날이 5일 쌓일 때마다 한 층씩 올라가요 |
| 🏗️ **크레인** | 최근 7일 안에 손댄 목표. 오래 멈추면 크레인도 쉬어요 |
| 🪵 **나이테** | 지나간 분기. 한 분기가 끝날 때마다 섬에 한 겹씩 늘어요 |
| 🌸 **정원의 꽃** | 내 해결 경험이 동료에게 도움이 된 순간 |
| 📮 **우체통** | 주간 리포트, 분기·반기 평가 근거 PDF, 확인이 필요한 일지 |
| 📝 **방명록** | 이웃 마을에 놀러 온 동료의 응원 한마디 |

---

## ✨ 링링이가 하는 일 (AI 에이전트)

<div align="center">
<img src="apps/web/public/art/agent/agent-ringring.webp" alt="링링이" width="130" />

**링링이** · 그루터기 단면에 새싹이 난 Ringtopia의 AI 도우미예요
</div>

링링이는 일을 대신 해 주거나 평가 글을 대신 써 주지 않아요.
Slack에 매일 쓰는 업무일지를 모으고 목표와 연결해서, **내가 한 일을 스스로 돌아보고 설명할 수 있도록 도와요.**

<table>
<tr>
<td width="1000">

### 1. 흩어진 일지를 목표와 연결해요 · 목표와 업무 연결

Slack 일지 채널에 평소처럼 쓰면 링링이가 업무일지에서 **실제로 수행한 업무**를 찾아 알맞은 목표와 연결해요.

- LLM은 업무를 **찾기만** 해요. 찾은 문장이 원문에 그대로 있는지는 서버가 다시 확인해서, 지어내거나 바꿔 쓴 문장은 버려요.
- 어느 목표인지 확신이 없으면 마음대로 붙이지 않고 **우체통으로 "어느 목표인가요?"를 물어봐요.** 결정은 늘 내가 해요.
- 한 번 골라 주면 기억해 뒀다가, 다음부터는 같은 일을 알아서 모아 둬요.

<br />
</td>
</tr>
</table>

<table>
<tr>
<td width="1000">

### 2. 막힌 일을 스스로 풀 수 있게 도와요 · 해결 노트

업무가 막히면 해결 노트를 열어 링링이와 이야기해요.

1. **상황 정리를 도와요**: 막힌 점, 배경, 내가 맡은 일처럼 꼭 필요한 것만 골라 물어봐요. 답하다 보면 내 상황이 정리돼요.
2. **동료의 경험을 찾아 줘요**: 동료들이 일지의 `[문제]`·`[해결]`에 남긴 경험 중 비슷한 것을 최대 3개 **익명으로** 보여 줘요.
3. **해결 방향을 함께 잡아요**: 내가 고른 경험을 바탕으로 내 상황에 맞춘 해결 가이드를 정리해 줘요. 그 경험을 남긴 동료의 정원에는 꽃이 피어요.

누가 묻고 누가 도왔는지는 서로 알 수 없어요. 해결 끝에 `(비공개)`를 붙이면 그 경험은 찾기에 쓰이지 않아요.

<br />
</td>
</tr>
</table>

<table>
<tr>
<td width="1000">

### 3. 평가 때 근거를 꺼내 쓸 수 있게 도와요 · 우체통

분기·반기 평가 때 "내가 뭘 했더라?" 하며 기록을 뒤지지 않도록, 흩어진 기록을 근거로 묶어 보내 줘요.

- **주간 리포트**: 지난주 내가 한 일과 올라간 층수를 정리해 우체통과 Slack DM으로 보내요.
- **분기·반기 평가 근거 PDF**: 분기와 반기가 끝날 때마다, 목표마다 '목표와 내 역할 · 수행한 일 · 결과 · 대표 일지'를 묶어 줘요. 셀프리뷰를 대신 쓰는 문서가 아니라, **내가 쓸 때 옆에 펼쳐 두는 근거 자료**예요.
- 숫자(작업일, 층수, KPI)는 모두 DB에서 계산해요. **LLM은 숫자를 만들지 않고**, 일지에 없는 성과는 지어내지 않아요.

<br />
</td>
</tr>
</table>

---

## 🏝️ 마을 둘러보기

<table align="center">
  <tr>
    <td align="center" width="50%">
      <img src="https://github.com/user-attachments/assets/c8e1a8b3-9673-4b85-b474-f6378c543ac6" alt="Ringtopia 예시 마을: 완공된 건물, 공사 중인 건물과 크레인, 우체통, 방명록, 정원, 나이테가 있는 섬" width="100%" />
      <br /><sub>웹 · 내 마을</sub>
    </td>
    <td align="center" width="50%">
      <img src="https://github.com/user-attachments/assets/092fc594-5612-43a3-8e24-d202ddd94b22" alt="Slack 앱 홈: 링링이의 마을 그림, Ringtopia로 가기 버튼, 목표별 진행 상황" width="100%" />
      <br /><sub>Slack 앱 홈 · 내 마을 그림과 목표별 진행 상황</sub>
    </td>
  </tr>
</table>

<table align="center">
  <tr><th>화면</th><th>하는 일</th></tr>
  <tr><td>🏝️ <b>내 마을</b></td><td>목표 건물, 크레인, 나이테, 정원, 우체통, 방명록을 한 섬에서 봐요</td></tr>
  <tr><td>🎯 <b>목표</b></td><td>회사 상위 목표 아래 내 목표·팀 목표·전체 목표를 표로 보고, 새 목표를 만들어요</td></tr>
  <tr><td>💡 <b>해결 노트</b></td><td>링링이와 대화하며 막힌 일을 정리하고 동료 경험을 찾아요</td></tr>
  <tr><td>🏘️ <b>이웃 마을</b></td><td>동료 마을에 놀러 가 방명록을 남겨요</td></tr>
  <tr><td>🏛️ <b>역사 박물관</b></td><td>1년이 지나면 그해 마을과 나이테를 보관해요 (준비 중)</td></tr>
  <tr><td>🛠️ <b>관리자</b></td><td>이번 분기 회사 상위 목표와 KPI, 부서, 업무일지 채널을 정해요</td></tr>
  <tr><td>💬 <b>Slack 앱 홈</b></td><td>Slack에서도 지금 내 마을 그림과 바로가기를 봐요</td></tr>
</table>

---

## 🏢 우리 회사에서 시작하기

1. **봇 설치**: 로그인 화면의 "처음이라면 · 우리 회사 Slack에 설치하기"로 워크스페이스에 Ringtopia 봇을 설치해요.
2. **관리자 지정**: 설치한 Slack 계정으로 로그인하면 그 사람이 관리자가 돼요.
3. **회사 설정**: 관리자가 내 계정 → 회사 설정에서 업무일지 채널을 고르고, 관리자 화면에서 이번 분기 상위 목표를 등록해요.
4. **사원 가입**: 사원은 Slack으로 로그인해 부서·직무를 고르고 아바타와 마을을 꾸며요.
5. **일지 쓰기**: 업무일지 채널에 평소처럼 일지를 쓰면 마을이 자라요.

<details>
<summary><b>📝 업무일지 양식</b></summary>

```
- 오늘 한 일
  1. Ringtopia 이해하기
     - 
  2. 링링이와 친해지기
     - 
  3. 나의 아바타와 성장하기
     - 
  4. 첫 해결노트 쓰기
     - 
- 잘된 점
  1. 
- 어려웠던 점 · 해결
  1. [문제] 
     [해결] 
- 내일 계획
  1. 
```

- 목표 연결에는 **오늘 한 일**만 써요. 번호 항목이 큰 일, 그 아래 항목이 세부 작업이에요.
</details>

---

## 🏗️ 아키텍처

```mermaid
%%{init: {"theme": "base", "themeVariables": {
  "fontFamily": "Pretendard, Apple SD Gothic Neo, Malgun Gothic, sans-serif",
  "primaryColor": "#fff8ef", "primaryBorderColor": "#9a6a40", "primaryTextColor": "#4a3651",
  "lineColor": "#9a6a40", "edgeLabelBackground": "#fff8ef",
  "clusterBkg": "#fffdf8", "clusterBorder": "#edcf9f"
}}}%%
flowchart LR
    subgraph SL["💬 Slack"]
        CH["업무일지 채널"]
        HOME["앱 홈 · DM"]
    end

    subgraph SV["🏝️ Ringtopia"]
        BOT["Slack 봇<br/>Bolt"]
        API["FastAPI"]
        WEB["웹<br/>Next.js"]
        SC["리포트 스케줄러"]
        DB[("SQLite")]
    end

    subgraph AI["🌱 링링이"]
        LLM["Claude Code haiku<br/>claude -p"]
        EMB["Ollama bge-m3<br/>임베딩"]
    end

    CH -->|일지 이벤트| BOT --> API
    WEB <-->|REST| API
    API <--> DB
    API <-->|목표 연결 · 해결 노트 · 리포트 문장| LLM
    API <-->|해결 경험 검색| EMB
    SC --> DB
    SC -->|평가 근거 PDF| HOME
    API -->|마을 그림| HOME

    classDef slack fill:#fff6d6,stroke:#e2ad37,color:#4a3651
    classDef ai fill:#eef3e6,stroke:#6f8f5e,color:#4e6644
    classDef store fill:#edcf9f,stroke:#9a6a40,color:#4a3651
    class CH,HOME slack
    class LLM,EMB ai
    class DB store
```

| 영역 | 사용한 것 |
|---|---|
| 프론트엔드 | Next.js 16, React 19, TypeScript, Tailwind CSS v4, TanStack Query |
| 백엔드 | FastAPI, SQLAlchemy 2, Alembic, SQLite |
| Slack | Slack Bolt (이벤트 수집, OAuth 로그인·설치, 앱 홈, DM) |
| AI | Claude Code `haiku` (`claude -p`, 목표 연결 · 해결 노트 · 리포트 문장), Ollama `bge-m3` (해결 경험 검색), Langfuse (추적·비교) · 로컬에서는 `LLM_PROVIDER=ollama`로 `gemma3:4b` 사용 가능 |
| 리포트 | WeasyPrint (평가 근거 PDF) |
| 배포 | Docker Compose, Caddy, GitHub Actions (main 푸시 시 자동 배포) |

---

## 🚀 로컬에서 실행하기

### 프론트만 (백엔드 없이 mock 모드)
```bash
cd apps/web
npm install
cp .env.example .env.local   # NEXT_PUBLIC_API_MODE=mock
npm run dev                  # http://localhost:3000
```
로그인 화면에서 시연용 사용자를 고르면 바로 마을이 열려요. 데이터는 브라우저 localStorage에 저장돼요.

### 백엔드까지
```bash
cd apps/api
cp .env.example .env         # Slack·LLM 설정. 로컬에서는 DEV_LOGIN=true로 시연용 로그인
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```
LLM을 쓰려면 `ollama pull gemma3:4b && ollama pull bge-m3`을 먼저 해 주세요. 프론트 `.env.local`을 `NEXT_PUBLIC_API_MODE=live`로 바꾸면 API에 붙어요. 자세한 내용은 [apps/web/README.md](apps/web/README.md)에 있어요.

### 테스트
```bash
cd apps/api && uv run pytest
cd apps/web && npm run lint
```

---

## 📁 폴더 구조

```
Ringtopia/
├── apps/
│   ├── web/                   # Next.js 프론트엔드
│   │   ├── public/art/        # 마을·캐릭터·링링이 그림
│   │   └── src/
│   │       ├── app/           # 화면 (폴더 = 주소)
│   │       ├── components/    # village, goal, help, mailbox, guestbook, admin …
│   │       └── lib/           # API 클라이언트, mock, 마을 규칙, Slack 마을 그림
│   └── api/                   # FastAPI 백엔드
│       ├── app/
│       │   ├── routers/       # API 엔드포인트
│       │   ├── services/      # 일지 연결, 해결 노트 에이전트, 임베딩, 마을 계산
│       │   ├── reports/       # 주간 리포트·평가 근거 PDF, 스케줄러
│       │   ├── prompts/       # LLM 프롬프트 (.md)
│       │   ├── evals/         # 목표 연결 품질 평가
│       │   └── slack/         # Slack 봇, 로그인·설치, 앱 홈
│       ├── experiments/       # 해결 노트 모델 비교 실험
│       ├── scripts/           # 시연 데이터, 시연 리포트
│       └── tests/
├── deploy/                    # 운영 배포 (compose, Caddy, .env.example)
└── docker-compose.yml         # 로컬에서 이미지로 띄워 보기
```

---

## 👩‍💻 팀

<p align="center">기획부터 프론트엔드, 백엔드, AI까지 모든 과정을 함께 만들었어요.</p>

<table align="center">
  <tr>
    <td align="center" width="160">
      <a href="https://github.com/leena-0"><img src="https://github.com/leena-0.png" width="88" /><br /><b>이나영</b></a>
    </td>
    <td align="center" width="160">
      <a href="https://github.com/lynnnnii"><img src="https://github.com/lynnnnii.png" width="88" /><br /><b>이예린</b></a>
    </td>
  </tr>
</table>

---

<div align="center">
<sub>업무 툴에 접속만 하는 곳이 아니라, 내 아바타와 내 마을이 있는 곳 🌱</sub>
<br /><br />
<img src="apps/web/public/ringtopia-logo-brown.png" alt="Ringtopia" width="120" />
</div>
