"use client";

import { GuestbookBoard } from "@/components/guestbook/GuestbookBoard";
import { useEffect, useRef, useState } from "react";
import type { Flower, Goal, Village } from "@/lib/api/types";
import { FoldText } from "@/components/ui/FoldText";
import { shortDate } from "@/lib/format";
import { ClipText } from "@/components/ui/ClipText";
import { ISLAND_FILTER, type LandTheme } from "@/lib/customize";
import { ART, ArtSprite, PaintedCharacter } from "./ArtSprite";
import { PaintedBuilding, buildingHeight, labelOffset } from "./PaintedBuilding";
import { VillageNameplate } from "./VillageNameplate";
import { MAX_RINGS, RingCover, ringBandY } from "./RingCover";

/** island-rings.webp 원본 크기 1536×1024 (나이테 간격을 고르게 맞추고 뿌리를 합성한 섬) */
const ISLAND_SRC_HEIGHT = 1024;
const ISLAND_WIDTH = 1240;
const SCENE_WIDTH = 1320;
const ISLAND_X = 600 - ISLAND_WIDTH / 2;
const ISLAND_X_SCALE = ISLAND_WIDTH / 1536;
const ISLAND_BOTTOM = 931 / ISLAND_SRC_HEIGHT; // 뿌리 끝(불투명 영역 하단)
const MEADOW_PROPS_Y = 500 / ISLAND_SRC_HEIGHT; // 잔디 안쪽의 소품 밑동 위치

interface Props {
  village: Village; /** 하늘 배경은 바깥(LandBackdrop)이 그린다. 섬 그림은 땅과 상관없이 같다 */ theme?: LandTheme;
  me?: { userId?: number; personId?: string | null; characterId: string | null; outfitId: string | null } | null;
  villageName?: string; transparentSky?: boolean;
  onSelectGoal?: (id: number) => void;
  onSelectRing?: (id: number) => void;
  onOpenMailbox?: () => void;
  onOpenGuestbook?: () => void;
  guestbookUnreadCount?: number;
  onEditAvatar?: () => void;
  visiting?: boolean;
  /** 꾸미기 미리보기: 목표 이름표·툴팁을 숨긴다 */
  preview?: boolean;
  /** 부모 상자(높이가 정해진 곳) 안에 가로·세로 모두 들어가도록 줄인다 */
  fit?: boolean;
  /** 캐릭터 머리 위 말풍선. 처음 한 번 잠깐 보였다가 사라진다 (이웃 마을 방명록 안내 등) */
  greeting?: string;
}

const GREETING_MS = 1800;

/**
 * 건물 이름표(글씨)의 세로 위치. 기본은 그 건물 지붕(크레인) 바로 위다.
 * 둘째 줄부터는 뒷줄 이름표와 맞닿을 수 있어, 겹치면 자기 건물 쪽(아래)으로 조금씩 내리고
 * 그래도 겹치면 위로 올린다. 글씨 크기는 globals.css의 .goal-label 크기로 어림한다.
 */
function labelPositions(positions: { goal: Goal; x: number; y: number; row: number }[], stagePx: number) {
  const unit = SCENE_WIDTH / Math.max(1, stagePx); // 화면 1px = 장면 몇 단위
  const titlePx = Math.max(9, stagePx * 0.0175);
  const metaPx = Math.max(7, stagePx * 0.009);
  const lineH = titlePx * 1.15;
  const placed: { x0: number; x1: number; y0: number; y1: number }[] = [];
  const out = new Map<number, number>();
  // 이미 놓은 이름표와 겹치는 넓이 (0이면 안 겹침)
  const overlap = (x0: number, x1: number, bottom: number, h: number) => placed.reduce((sum, r) =>
    sum + Math.max(0, Math.min(x1, r.x1) - Math.max(x0, r.x0)) * Math.max(0, Math.min(bottom, r.y1) - Math.max(bottom - h, r.y0)), 0);
  for (const p of [...positions].sort((a, b) => a.row - b.row || a.y - b.y)) {
    // 이름은 10글자 폭에서 두 줄까지 감긴다 (globals.css .goal-label-title)
    const w = (Math.min(p.goal.title.length, 10) * titlePx + titlePx) * unit;
    const h = ((p.goal.title.length > 10 ? 2 : 1) * lineH + metaPx * 1.4) * unit;
    const x0 = p.x - w / 2, x1 = p.x + w / 2;
    const top = p.y - labelOffset(p.goal); // 이름표 아래끝(기준점)
    const step = h / 3;
    const tries = [top];
    for (let k = 1; top + k * step < p.y - 10; k++) tries.push(top + k * step); // 자기 건물 쪽으로
    for (let k = 1; k <= 12; k++) tries.push(top - k * step); // 그래도 겹치면 위로
    // 안 겹치는 첫 자리. 없으면 가장 덜 겹치는 자리
    const bottom = tries.find((b) => overlap(x0, x1, b, h) === 0) ?? tries.reduce((a, b) => (overlap(x0, x1, b, h) < overlap(x0, x1, a, h) ? b : a));
    placed.push({ x0, x1, y0: bottom - h, y1: bottom });
    out.set(p.goal.id, bottom);
  }
  return out;
}

const CHARACTER_SIZE = 200;
const AVATAR_BAND = 563 / ISLAND_SRC_HEIGHT; // 잔디 앞쪽, 나이테 시작 전
/** 둘째 줄 건물은 첫 줄보다 이만큼 앞에 선다 */
const BUILDING_ROW_GAP = 70;
/** 둘째 줄부터는 가운데(아바타 자리)를 비우고 첫 줄 건물 사이사이에 엇갈려 선다. 건물 수별 x */
const FRONT_ROW_X: Record<number, number[]> = { 1: [737.5], 2: [462.5, 737.5], 3: [325, 875, 600] };
/** 건물 사이 간격: 크레인 팔(오른쪽 약 180)이 옆 건물에 닿지 않도록 */
const BUILDING_GAP = 275;
/**
 * 섬 위 하늘 높이의 최솟값. 사람마다 건물 수·층수가 달라도 나이테 섬이 같은 크기로 보이도록,
 * 이예린 마을(5층 공사 중 건물 + 크레인 한 줄)에 맞춘 값이다. 이보다 높은 건물만 하늘을 더 쓴다.
 */
const MIN_PLATFORM_Y = 228;

export function VillageScene({ village, me, villageName, onSelectGoal, onSelectRing, onOpenMailbox, onOpenGuestbook, guestbookUnreadCount = 0, onEditAvatar, visiting = false, preview = false, fit = false, greeting }: Props) {
  const [greetingShown, setGreetingShown] = useState(Boolean(greeting));
  useEffect(() => {
    if (!greeting) return;
    const t = window.setTimeout(() => setGreetingShown(false), GREETING_MS);
    return () => window.clearTimeout(t);
  }, [greeting]);
  // 이름표 겹침 계산용: 장면이 화면에서 몇 px로 그려지는지 (글씨는 최소 px가 있어 좁은 화면에서 상대적으로 커진다)
  const stageRef = useRef<HTMLDivElement>(null);
  const [stagePx, setStagePx] = useState(SCENE_WIDTH);
  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => setStagePx(entry.contentRect.width || SCENE_WIDTH));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const [tooltip, setTooltip] = useState<{ name: string; x: number; y: number } | null>(null);
  const [openFlower, setOpenFlower] = useState<{ flower: Flower; x: number; y: number } | null>(null);
  const [ringPlays, setRingPlays] = useState<Record<number, number>>({});
  const replayRing = (id: number) => setRingPlays((p) => ({ ...p, [id]: (p[id] ?? 0) + 1 }));
  useEffect(() => {
    if (!openFlower) return;
    const close = (e: KeyboardEvent) => { if (e.key === "Escape") setOpenFlower(null); };
    // 마을 그림 밖(하늘, 화면 다른 곳)을 눌러도 닫는다. 꽃과 창 안을 누른 것만 빼고.
    const closeOutside = (e: PointerEvent) => {
      if (!(e.target as Element | null)?.closest?.(".painted-flower-hit, .flower-card")) setOpenFlower(null);
    };
    window.addEventListener("keydown", close);
    document.addEventListener("pointerdown", closeOutside);
    return () => {
      window.removeEventListener("keydown", close);
      document.removeEventListener("pointerdown", closeOutside);
    };
  }, [openFlower]);
  const hover = (name: string | null, x: number, y: number) => setTooltip(name && !preview ? { name, x, y } : null);
  // 건물 밑동을 잔디 뒤쪽 호에 놓는다. 비율로 계산하면 섬 높이를 늘려도 같은 자리에 남는다.
  const backArcRatio = (x: number) => {
    const grassCenterX = ISLAND_X + 757 * ISLAND_X_SCALE;
    const grassRadiusX = 552 * ISLAND_X_SCALE;
    const u = Math.min(1, Math.abs(x - grassCenterX) / (grassRadiusX * .72));
    return (365 - 211 * .7 * Math.sqrt(1 - u * u)) / ISLAND_SRC_HEIGHT;
  };
  const slotSpecs = village.goals.map((goal, i) => {
    const row = Math.floor(i / 3);
    const columns = Math.min(3, village.goals.length - row * 3);
    const x = row === 0
      ? 600 + ((i % 3) - (columns - 1) / 2) * BUILDING_GAP
      : FRONT_ROW_X[columns][i % 3];
    return { goal, x, row, arc: backArcRatio(x) };
  });
  // 섬 크기는 사람마다 같게 둔다 (건물 한 줄 기준). 둘째 줄 건물은 같은 섬 안에서 앞쪽에 선다.
  const platformHeight = Math.max(
    747,
    ...slotSpecs.map(({ arc }) => (CHARACTER_SIZE + 12) / (AVATAR_BAND - arc)),
  );
  const slots = slotSpecs.map(({ goal, x, row, arc }) => ({ goal, x, row, base: arc * platformHeight + row * BUILDING_ROW_GAP }));
  // 건물(층이 있거나 공사 중)이 하나도 없으면 하늘을 비워 둘 필요가 없어 섬을 위로 올린다
  const hasBuilding = village.goals.some((g) => g.floors > 0 || g.stage === "frame" || g.stage === "building");
  const platformY = Math.max(hasBuilding ? MIN_PLATFORM_Y : 90, ...slots.map(({ goal, base }) => Math.max(buildingHeight(goal), labelOffset(goal)) + 75 - base));
  const positions = slots.map(({ goal, x, row, base }) => ({ goal, x, row, y: platformY + base }));
  const height = platformY + platformHeight * ISLAND_BOTTOM + 12;
  const labelY = labelPositions(positions, stagePx);
  // 섬 그림은 행이 늘 때 세로로 확대된다. 소품도 같은 비율로 움직여야 나이테 밖으로 밀리지 않는다.
  const gardenY = platformY + platformHeight * MEADOW_PROPS_Y;
  const avatarY = platformY + platformHeight * AVATAR_BAND;
  // 올해 지난 분기만 나이테가 된다 (최대 3개, Q4가 끝나면 새해 마을). 혹시 더 오면 최근 것만.
  const rings = [...village.rings].sort((a, b) => a.label.localeCompare(b.label)).slice(-MAX_RINGS);
  const ringCount = rings.length;

  const pct = (x: number, y: number) => ({ left: `${((x + 60) / SCENE_WIDTH) * 100}%`, top: `${(y / height) * 100}%` });
  const toggleFlower = (flower: Flower, x: number, y: number) =>
    setOpenFlower((cur) => (cur?.flower.id === flower.id ? null : { flower, x, y }));

  const stage = <div ref={stageRef} className="village-stage select-none" style={{ aspectRatio: `${SCENE_WIDTH} / ${height}`, width: fit ? `min(100cqw, calc(100cqh * ${SCENE_WIDTH / height}))` : "100%" }} onClick={(e) => { if (!(e.target as Element).closest?.(".painted-flower-hit, .flower-card")) setOpenFlower(null); }}>
  <svg viewBox={`-60 0 ${SCENE_WIDTH} ${height}`} className="painted-village block h-full w-full" role="group" aria-label={`${villageName ?? "내 마을"}, 건물 ${village.goals.length}채, 나이테 ${ringCount}개`}>
    {/* 배경과 같은 뭉게구름 그림 (public/art/ringlog-v1/bg-cloud-*.webp) */}
    <g aria-hidden="true" className="painted-clouds" opacity={0.9}>
      <image href={`${ART}/bg-cloud-3.webp`} x={20} y={14} width={270} height={99} />
      <image href={`${ART}/bg-cloud-1.webp`} x={985} y={66} width={140} height={38} />
      <image href={`${ART}/bg-cloud-1.webp`} x={440} y={4} width={96} height={26} opacity={0.75} />
      <image href={`${ART}/bg-cloud-3.webp`} x={0} y={0} width={210} height={77} opacity={0.85} transform="translate(1265 0) scale(-1 1)" />
    </g>
    {/* Meadow, growth rings and roots share one continuous painted surface. */}
    <image href={`${ART}/island-rings.webp`} x={ISLAND_X} y={platformY} width={ISLAND_WIDTH} height={platformHeight} preserveAspectRatio="none" style={{ filter: ISLAND_FILTER }} aria-hidden="true" />
    <RingCover count={ringCount} x={ISLAND_X} y={platformY} width={ISLAND_WIDTH} height={platformHeight} filter={ISLAND_FILTER} />
    {positions.map(({ goal, x, y }) => <PaintedBuilding key={goal.id} goal={goal} x={x} y={y} meId={me?.userId} onSelect={onSelectGoal ? () => onSelectGoal(goal.id) : undefined} onHover={hover} />)}
    {!visiting && <g className="painted-garden" transform={`translate(800 ${gardenY})`}>
      <image href={`${ART}/garden-bed.webp`} x={-115} y={-140} width={230} height={154} aria-hidden="true" />
      {village.flowers.map((flower, i) => {
        const columns = Math.min(5, village.flowers.length);
        const x = ((i % 5) - (columns - 1) / 2) * 33 - 16;
        const y = -52 + Math.floor(i / 5) * 14;
        const fx = 800 + x + 19, fy = gardenY + y - 52;
        const open = openFlower?.flower.id === flower.id;
        return <g key={flower.id} tabIndex={0} role="button" aria-expanded={open} aria-label={`내 해결 경험이 도움이 된 일: ${flower.topic}`} className="painted-flower-hit"
          onClick={() => { hover(null, 0, 0); toggleFlower(flower, fx, fy); }}
          onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggleFlower(flower, fx, fy); } }}
          onMouseEnter={() => { if (!open) hover(flower.topic, fx - 4, fy + 4); }} onMouseLeave={() => hover(null, 0, 0)}>
          <rect x={x} y={y - 55} width={38} height={58} fill="transparent" />
          <g transform={`translate(${x} ${y})`}><g className="flower-hop" style={{ transformOrigin: "19px 0px" }}>
            <ArtSprite rect={[627, 1090, 313.5, 164]} x={0} y={-27} width={38} height={28} />
            <g className="painted-flower" style={{ animationDelay: `${i * -.6}s` }}><ArtSprite rect={[627, 940.5, 313.5, 149.5]} x={0} y={-53} width={38} height={26} /></g>
          </g></g>
        </g>;
      })}
      <text y={8} textAnchor="middle" fontSize={15} fontWeight={600} fill="#59633f">정원</text>
    </g>}
    {!visiting && <g transform={`translate(270 ${gardenY - 35})`} role="link" tabIndex={0} aria-label={`우체통 새 소식 ${village.mailboxCount}개`} onClick={onOpenMailbox} onKeyDown={(e) => { if (e.key === "Enter") onOpenMailbox?.(); }} className="painted-mailbox">
      {/* 마우스를 올리면 흔들, 새 소식이 있을 때만 가끔 저절로 흔들 */}
      <g className="mailbox-hover" style={{ transformOrigin: "0px 0px" }}><g className={village.mailboxCount ? "mailbox-unread" : undefined} style={{ transformOrigin: "0px 0px" }}><ArtSprite cell={11} x={-56} y={-132} width={112} height={136} /></g></g>
      {village.mailboxCount > 0 && <g transform="translate(32 -112)"><circle cx={6} cy={-8} r={14} fill="#fff8e9" /><text x={6} y={-3} textAnchor="middle" fill="#8a544a" fontSize={13}>{village.mailboxCount}</text></g>}
      <text y={17} textAnchor="middle" fontSize={15} fontWeight={600} fill="#725748">우체통</text>
    </g>}
    {onOpenGuestbook && <GuestbookBoard x={420} y={gardenY - 20} onOpen={onOpenGuestbook} unreadCount={visiting ? 0 : guestbookUnreadCount} />}
    {me && <g role={onEditAvatar ? "button" : undefined} tabIndex={onEditAvatar ? 0 : undefined} aria-label="아바타 수정" onClick={onEditAvatar} onKeyDown={(e) => { if (onEditAvatar && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); onEditAvatar(); } }} style={{ cursor: onEditAvatar ? "pointer" : undefined }}>
      {/* 그림 상자(200×200)는 대부분 투명이라, 상자 전체가 눌리면 아바타 뒤의 건물·부지를 누를 수 없다.
          그림은 클릭을 받지 않고, 모자 끝부터 발끝까지 사람 크기의 투명한 판만 클릭을 받는다.
          안내 투어도 이 판을 비추므로 판이 아바타 그림과 가운데가 맞아야 한다 */}
      <g pointerEvents="none"><PaintedCharacter person={me.personId} kind={me.characterId} outfitId={me.outfitId} x={600} y={avatarY} size={CHARACTER_SIZE} active /></g>
      <rect className="painted-me-hit" x={600 - CHARACTER_SIZE * .25} y={avatarY - CHARACTER_SIZE * .96} width={CHARACTER_SIZE * .5} height={CHARACTER_SIZE * .94} rx={CHARACTER_SIZE * .12} fill="transparent" pointerEvents={onEditAvatar ? "all" : "none"} />
    </g>}
    {tooltip && <g transform={`translate(${tooltip.x} ${tooltip.y})`} pointerEvents="none" aria-hidden="true"><g className="map-tooltip">
      <rect x={-Math.max(66, tooltip.name.length * 14 + 22) / 2} y={-36} width={Math.max(66, tooltip.name.length * 14 + 22)} height={28} rx={10} fill="#fffaf0" stroke="#c3ac87" />
      <path d="M-5 -8L0 -2L5 -8" fill="#fffaf0" />
      <text textAnchor="middle" y={-17} fill="#4b5141" fontSize={13} fontWeight={600}>{tooltip.name}</text>
    </g></g>}
  </svg>
  {greeting && greetingShown && me && (
    <div className="speech-bubble" role="status" style={{ ...pct(600, avatarY - CHARACTER_SIZE + 8), animationDuration: `${GREETING_MS}ms` }}>
      {greeting}
    </div>
  )}
  <div className="village-nameplate-anchor" style={pct(600, platformY + platformHeight * .82)}>
    <VillageNameplate name={villageName || "내 마을"} />
  </div>
  {/* 건물 이름(글씨만)은 지붕 위에. 이름끼리 겹치면 labelPositions가 위아래로 비켜 놓는다. 이웃 마을은 이름만 */}
  {visiting && !preview && positions.map(({ goal, x }) => (
    <span key={goal.id} className="goal-label goal-label-static" style={pct(x, labelY.get(goal.id)!)}>
      <ClipText text={goal.title} className="goal-label-title" axis="y" />
    </span>
  ))}
  {!visiting && !preview && positions.map(({ goal, x }) => {
    const status = goal.stage === "completed" ? "완공" : goal.stage === "lot" ? "착공 전" : null;
    const meta = `${goal.floors}층 · ${goal.workDays}일${status ? ` · ${status}` : ""}`;
    return <button key={goal.id} type="button" className="goal-label" style={pct(x, labelY.get(goal.id)!)}
      onClick={onSelectGoal ? () => onSelectGoal(goal.id) : undefined}
      aria-label={`${goal.title}, ${goal.floors}층, ${goal.workDays}작업일${status ? `, ${status}` : ""}`} tabIndex={-1}>
      <ClipText text={goal.title} className="goal-label-title" axis="y" />
      <span className="goal-label-meta" aria-hidden="true">{meta}</span>
    </button>;
  })}
  {!visiting && rings.map((ring, i) => {
    const labelX = 600;
    const labelY = platformY + platformHeight * ringBandY(i, ringCount);
    return <button key={ring.quarterId} type="button" className="ring-label" style={pct(labelX, labelY)}
      aria-label={`${ring.label}, 지난 분기 앨범`} onMouseEnter={() => replayRing(ring.quarterId)} onFocus={() => replayRing(ring.quarterId)}
      onClick={() => onSelectRing?.(ring.quarterId)}>
      <FoldText text={ring.label} playKey={ringPlays[ring.quarterId] ?? 0} />
    </button>;
  })}
  {openFlower && <div className="flower-card" role="dialog" aria-label="도움이 된 내 해결 방법" style={pct(openFlower.x, openFlower.y)}>
    <p className="font-bold text-[14px]">🌸 내 해결 방법이 도움이 됐어요</p>
    <p className="mt-1 text-[12px] text-ink-soft leading-snug">누군가의 막힌 일 · {openFlower.flower.topic}</p>
    <p className="mt-1.5 leading-snug"><span className="font-semibold">[문제]</span> {openFlower.flower.problem}</p>
    <p className="mt-0.5 leading-snug"><span className="font-semibold">[해결]</span> {openFlower.flower.solution}</p>
    <p className="mt-1 text-[11px] text-ink-soft">{shortDate(openFlower.flower.date)}</p>
  </div>}
  </div>;

  return fit ? <div className="village-fit h-full w-full">{stage}</div> : stage;
}
