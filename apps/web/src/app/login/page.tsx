"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import Image from "next/image";
import { Jua } from "next/font/google";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { Avatar } from "@/components/ui/Avatar";
import { ART, ArtSprite, FloorArt, PaintedCharacter } from "@/components/village/ArtSprite";
import { GuestbookBoard } from "@/components/guestbook/GuestbookBoard";
import { LandBackdrop } from "@/components/village/LandBackdrop";
import { FLOOR_HEIGHT, GROUND_HEIGHT, PaintedCrane } from "@/components/village/PaintedBuilding";
import { landOf } from "@/lib/customize";
import { api, API_MODE } from "@/lib/api";
import { useMe } from "@/lib/hooks/queries";

/** 백엔드 Slack 로그인·봇 설치 콜백이 /login?error=<code>로 보낸다 (app/routers/auth.py, workspaces.py) */
const SLACK_ERRORS: Record<string, string> = {
  slack_cancelled: "Slack 로그인을 취소했어요.",
  state_mismatch: "로그인 요청이 만료됐어요. 다시 시도해 주세요.",
  slack_failed: "Slack 로그인에 실패했어요. 잠시 후 다시 시도해 주세요.",
  other_workspace: "Ringtopia 봇이 설치된 워크스페이스의 Slack 계정으로 로그인해 주세요. 우리 회사에서 처음 쓰면 아래에서 봇을 먼저 설치해 주세요.",
  not_allowed: "게스트나 비활성 Slack 계정은 쓸 수 없어요.",
  inactive: "사용할 수 없는 계정이에요. 관리자에게 문의해 주세요.",
  install_cancelled: "봇 설치를 취소했어요.",
  install_failed: "봇 설치에 실패했어요. 잠시 후 다시 시도해 주세요.",
  enterprise_install: "조직(Enterprise Grid) 전체 설치는 아직 지원하지 않아요. 워크스페이스 하나에 설치해 주세요.",
};

/** 로고 밑 소개 글씨 글꼴 (주아) */
const jua = Jua({ weight: "400", subsets: ["latin"], variable: "--font-login", display: "swap" });

/** Slack 워크스페이스 ID (T...) */
const TEAM_ID = /^[TE][A-Z0-9]{2,30}$/;

export default function LoginPage() {
  return (
    <main className={`login-stage ${jua.variable} relative isolate min-h-dvh overflow-hidden`}>
      <LandBackdrop land={landOf("forest")} dense />
      <span className="login-cloud login-drift left-[6%] top-[8%] w-[160px]" aria-hidden="true" />
      <span className="login-cloud login-drift right-[8%] top-[14%] w-[120px] [animation-delay:-5s]" aria-hidden="true" />
      <span className="login-cloud login-drift left-[40%] top-[3%] w-[90px] [animation-delay:-2s]" aria-hidden="true" />
      <LoginScene />
      {/* 앞쪽 큰 캐릭터: 왼쪽 여자, 오른쪽 남자, 가운데 아래 링링이 */}
      <Hero person="girl2" kind="blossom" outfit="mint" className="login-wave bottom-[-3%] left-[-4%] w-[min(46vw,calc(460*var(--u)))]" />
      <Hero person="boy1" kind="acorn" outfit="lemon" className="login-hop bottom-[-3%] right-[-4%] w-[min(46vw,calc(460*var(--u)))]" />
      <Image src="/art/agent/agent-ringring.webp" alt="" width={360} height={404} unoptimized priority
        className="login-bounce pointer-events-none absolute bottom-[19%] left-[calc(50%-min(30vw,calc(330*var(--u))))] z-[5] hidden w-[min(20vw,calc(170*var(--u)))] md:block" />
      <div className="relative z-10 flex min-h-dvh flex-col items-center justify-between px-6 pb-safe pt-safe">
        <div className="mt-[4vh] text-center">
          <h1 className="login-pop mx-auto w-fit drop-shadow-[0_6px_0_rgb(255_255_255_/_.75)]">
            <Image src="/ringtopia-logo-brown.webp" alt="Ringtopia" width={1520} height={507} className="h-auto w-[min(92vw,calc(760*var(--u)))]" priority unoptimized />
          </h1>
          <p className="login-ribbon mt-3">오늘의 업무가 <b>나의 역사</b>로 쌓이는 마을</p>
          <p className="login-sub mt-1.5">업무일지를 목표와 이어 건물과 나이테로 키우고,<br className="sm:hidden" /> 내 성장과 기여를 한눈에 돌아봐요</p>
        </div>
        <div className="mb-[4vh] flex w-full max-w-[calc(384*var(--u))] flex-col gap-3">
          {/* 좁은 화면에서는 링링이가 버튼에 가리지 않게 버튼 바로 위에 선다 */}
          <Image src="/art/agent/agent-ringring.webp" alt="" width={360} height={404} unoptimized className="login-bounce pointer-events-none -mb-2 ml-3 w-[92px] self-start md:hidden" />
          <Suspense fallback={null}>{API_MODE === "live" ? <LiveLogin /> : <DemoLogin />}</Suspense>
        </div>
      </div>
    </main>
  );
}

/** 앞쪽에 크게 서는 마을 캐릭터 (마을과 같은 그림·모자·옷 색) */
function Hero({ person, kind, outfit, className }: { person: string; kind: string; outfit: string; className: string }) {
  return (
    <svg viewBox="-50 -100 100 100" aria-hidden="true" className={`pointer-events-none absolute z-[5] h-auto drop-shadow-[0_10px_14px_rgb(80_60_30_/_.25)] ${className}`}>
      <PaintedCharacter person={person} kind={kind} outfitId={outfit} x={0} y={0} size={100} />
    </svg>
  );
}

/** 목표를 세우면 짓는 건물 (마을과 같은 층 그림). building이면 꼭대기에 뼈대와 크레인이 서고 공사 중 */
function GoalBuilding({ x, y, variant, floors, building = false, scale = 2 }: { x: number; y: number; variant: number; floors: number; building?: boolean; scale?: number }) {
  const top = -GROUND_HEIGHT - (floors - 1) * FLOOR_HEIGHT;
  return (
    <g transform={`translate(${x} ${y}) scale(${scale})`}>
      <ellipse cx={0} cy={2} rx={58} ry={12} fill="#4d5535" opacity={0.16} />
      <FloorArt variant={variant} part={0} x={-49} y={-GROUND_HEIGHT} width={98} height={GROUND_HEIGHT} />
      {Array.from({ length: floors - 1 }, (_, i) => <FloorArt key={i} variant={variant} part={1} x={-49} y={-GROUND_HEIGHT - (i + 1) * FLOOR_HEIGHT} width={98} height={FLOOR_HEIGHT + 1} />)}
      {building
        ? <><ArtSprite cell={4} x={-54} y={top - 48} width={108} height={51} /><PaintedCrane x={67} baseY={0} topY={top - 70} active /></>
        : <FloorArt variant={variant} part={2} x={-55} y={top - 34} width={110} height={36} />}
    </g>
  );
}

/** 반짝이는 별 [x, y, 크기, 지연 초] */
const SPARKLES = [[240, 260, 34, 0], [1680, 300, 30, 0.6], [420, 820, 26, 1.1], [1500, 800, 32, 0.3], [960, 360, 22, 0.9], [1780, 600, 24, 1.4], [140, 560, 24, 1.7], [700, 330, 20, 2], [1250, 340, 22, 0.4]] as const;
/** 멀리 떠 있는 작은 섬 [x, y, 너비, 지연 초]. 왼쪽엔 방명록, 오른쪽엔 우체통 */
const ISLETS = [[30, 230, 360, 0], [1520, 170, 340, -2]] as const;

/** 작은 섬 위 물건. (cx, base)는 섬 잔디 가운데 바닥, w는 섬 너비 */
function IsletProp({ i, cx, base, w }: { i: number; cx: number; base: number; w: number }) {
  const k = w / 360;
  if (i === 0) return <g transform={`translate(${cx} ${base}) scale(${1.2 * k})`}><g className="login-guestbook"><GuestbookBoard x={0} y={0} label={false} /></g></g>;
  return <g className="login-mailbox"><ArtSprite cell={11} x={cx - 62 * k} y={base - 160 * k} width={124 * k} height={152 * k} /></g>;
}

/** 화면 전체 그림: 하늘에 뜬 큰 나이테 섬 위에 목표 건물이 빼곡하고, 나이테 물결이 퍼지고, 작은 섬들이 둥실 뜬다 */
function LoginScene() {
  return (
    <svg viewBox="0 0 1920 1080" preserveAspectRatio="xMidYMid slice" className="absolute inset-0 -z-0 h-full w-full" aria-hidden="true">
      <defs>
        <radialGradient id="login-glow"><stop offset="0" stopColor="#fff6c9" stopOpacity=".95" /><stop offset=".55" stopColor="#ffe9a8" stopOpacity=".35" /><stop offset="1" stopColor="#ffe9a8" stopOpacity="0" /></radialGradient>
      </defs>
      <ellipse className="login-glow" cx={960} cy={640} rx={900} ry={520} fill="url(#login-glow)" />
      {/* 멀리 뜬 작은 섬들 */}
      {ISLETS.map(([x, y, w, delay], i) => (
        <g key={`${x}-${y}`} className="login-float" style={{ animationDelay: `${delay}s`, animationDuration: "7s" }}>
          <image href={`${ART}/island-rings.webp`} x={x} y={y} width={w} height={w * 2 / 3} />
          <IsletProp i={i} cx={x + w * 0.5} base={y + w * 0.27} w={w} />
        </g>
      ))}
      {/* 로고 자리를 비우려고 큰 섬은 조금 아래에 둔다 */}
      <g transform="translate(0 120)"><g className="login-float">
        {/* 나이테 물결: 섬의 나이테가 바깥으로 퍼져 나간다 */}
        {[0, 1, 2].map((i) => <ellipse key={i} className="login-ripple" style={{ animationDelay: `${i * 1.3}s` }} cx={960} cy={650} rx={560} ry={210} fill="none" stroke="#e9c48a" strokeWidth={6} />)}
        <image href={`${ART}/island-rings.webp`} x={300} y={330} width={1320} height={880} />
        {/* 뒷줄 */}
        <ArtSprite cell={15} x={430} y={380} width={190} height={190} />
        <ArtSprite cell={15} x={1300} y={390} width={180} height={180} />
        <GoalBuilding x={640} y={600} variant={0} floors={4} />
        <GoalBuilding x={860} y={570} variant={1} floors={6} building />
        <GoalBuilding x={1110} y={585} variant={2} floors={3} />
        <GoalBuilding x={1310} y={620} variant={0} floors={2} building />
        {/* 앞줄 */}
        <GoalBuilding x={560} y={740} variant={2} floors={2} scale={1.9} />
        <ArtSprite cell={10} x={890} y={650} width={170} height={170} />
        <GoalBuilding x={1300} y={760} variant={1} floors={3} scale={1.9} />
        <g className="login-mailbox"><ArtSprite cell={11} x={1080} y={640} width={90} height={110} /></g>
        {[[700, 760], [1000, 780], [1180, 770], [760, 690], [1220, 690]].map(([x, y], i) => (
          <g key={i} className="painted-flower" style={{ animationDelay: `${-i * 0.7}s` }}><ArtSprite cell={14} x={x} y={y} width={56} height={56} /></g>
        ))}
        <PaintedCharacter person="girl1" kind="sprout" outfitId="pink" worker x={770} y={790} size={90} active />
        <PaintedCharacter person="boy2" kind="mushroom" outfitId="sky" worker x={1180} y={640} size={84} active />
      </g></g>
      {SPARKLES.map(([x, y, r, delay]) => (
        <g key={`${x}-${y}`} transform={`translate(${x} ${y})`}><path className="login-sparkle" style={{ animationDelay: `${delay}s` }}
          d={`M0 ${-r} C${r * 0.18} ${-r * 0.18} ${r * 0.18} ${-r * 0.18} ${r} 0 C${r * 0.18} ${r * 0.18} ${r * 0.18} ${r * 0.18} 0 ${r} C${-r * 0.18} ${r * 0.18} ${-r * 0.18} ${r * 0.18} ${-r} 0 C${-r * 0.18} ${-r * 0.18} ${-r * 0.18} ${-r * 0.18} 0 ${-r} Z`} fill="#ffd34d" /></g>
      ))}
    </svg>
  );
}

function LiveLogin() {
  const params = useSearchParams() ?? new URLSearchParams();
  const slackError = params.get("error");
  // 서버에 Slack 로그인 설정이 없을 때(slack_not_configured)는 사용자에게 보여 주지 않는다
  const errorMessage = slackError && slackError !== "slack_not_configured" ? (SLACK_ERRORS[slackError] ?? SLACK_ERRORS.slack_failed) : null;
  const installed = params.get("installed") === "1";
  const team = params.get("team");
  const loginTeam = team && TEAM_ID.test(team) ? team : null;
  const router = useRouter();
  const me = useMe();
  // 이미 로그인돼 있으면 로그인 화면을 건너뛰고 내 마을로. 설치 안내나 오류를 보여 줄 때는 머문다
  const stay = installed || Boolean(slackError);
  useEffect(() => {
    if (!stay && me.data) router.replace("/");
  }, [stay, me.data, router]);

  return (
    <>
      {installed && (
        <div role="status" className="login-installed">
          <span className="login-installed-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
          </span>
          <div className="min-w-0">
            <p className="login-installed-title">Ringtopia 봇을 설치했어요</p>
            <p className="login-installed-text"><span className="block">설치한 Slack 계정으로 로그인하면 관리자가 돼요.</span><span className="block">업무일지 채널은 내 계정 → 회사 설정에서 정해요.</span></p>
          </div>
        </div>
      )}
      {errorMessage && <p role="alert" className="login-alert">{errorMessage}</p>}
      <a href={api.slackLoginUrl(loginTeam)} className="slack-login">
        <SlackMark />
        Slack으로 로그인
      </a>
      <a href={api.slackInstallUrl()} className="login-link">처음이라면 · 우리 회사 Slack에 설치하기</a>
    </>
  );
}

function DemoLogin() {
  const router = useRouter();
  const qc = useQueryClient();
  const users = useQuery({ queryKey: ["demoUsers"], queryFn: api.listDemoUsers });

  const pick = async (id: number) => {
    await api.loginAs(id);
    qc.clear();
    router.replace("/");
  };

  return (
    <>
      <p className="text-center text-[14px] text-ink-soft">시연용 사용자를 골라 주세요</p>
      {users.data?.map((u) => (
        <button key={u.id} type="button" onClick={() => pick(u.id)} className="candy candy-white w-full !justify-start">
          <Avatar name={u.name} id={u.id} color={u.color} size={34} />
          <span className="flex-1 text-left">{u.name}</span>
          <span className="text-[12px] text-ink-soft font-[family-name:var(--font-body)]">{u.slackUserId ? "Slack 연결됨" : "Slack 미연결"}</span>
        </button>
      ))}
      <Link href="/demo" className="text-center text-[14px] underline text-ink-soft mt-1">시연 도구: Slack 일지 올려 보기</Link>
    </>
  );
}

/**
 * Slack 로고 (public/brand/slack-mark.png). 파일을 못 불러오면 자리를 비운다.
 */
const SLACK_MARK = "/brand/slack-mark.png";
function SlackMark() {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const img = new window.Image();
    img.onload = () => setReady(true);
    img.src = SLACK_MARK;
  }, []);
  // eslint-disable-next-line @next/next/no-img-element
  return ready ? <img src={SLACK_MARK} alt="" width={24} height={24} className="size-[calc(24*var(--u,1px))]" /> : null;
}
