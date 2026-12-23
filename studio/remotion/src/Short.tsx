// Jarvis studio compositor: the scenes (Manim clips or still pictures) with a slow push-in, short
// crossfades, a punch-in on the hook, animated word-by-word captions and a seamless loop back into the
// first frame. Everything is driven by the props Jarvis writes (remotion_props.json); nothing here is
// downloaded or random, so the same props always give the same video.
import React from 'react';
import {
  AbsoluteFill, Audio, Freeze, Img, OffthreadVideo, Sequence, interpolate, spring, staticFile,
  useCurrentFrame, useVideoConfig,
} from 'remotion';

type Hud = {label: string; value: string; sub?: string; num?: number; from?: number; dec?: number; unit?: string; answer?: boolean;
  holdFor?: number};
type EndCard = {text: string; sub?: string; start: number; seconds: number; bg?: string; top?: number};
type Bar = {label: string; v: number; frac: number; text: string; top: boolean; hit?: boolean};
type Mark = {frac: number; text: string; label: string};
type GasState = {press: number; spread: number; heat: number};
type Overlay = {kind: 'bars' | 'equation' | 'steps' | 'wave' | 'measure' | 'thermo' | 'orbit' | 'level' | 'gas' | 'count' | 'forces'
  | 'crowd' | 'shape' | 'inside';
  volume?: string; held?: boolean; fall?: string; valueAt?: number;
  n?: number; each?: string; shape?: 'cube' | 'sphere'; side?: string; pull?: string; push?: string; icon?: string; x: number; y: number; w: number; h: number;
  a0?: number; a1?: number; marker?: 'far' | 'near' | 'none'; split?: boolean;
  labels?: {lamp?: string; you?: string; ball?: string; marker?: string}; litText?: string; darkText?: string;
  items?: (Bar | string)[]; rows?: [string, string][]; terms?: string[]; right?: string; note?: string; log?: boolean;
  span?: 'gap' | 'wavelength'; value?: string; spot?: string; label?: string; from?: string; to?: string;
  geo?: {peaks: number[]; nodes: number[]; a: number; b: number}; frac?: number; low?: string; high?: string;
  cold?: boolean; answer?: boolean; tease?: boolean; start?: GasState; stages?: (GasState & {label: string})[]; fromFrac?: number; fromText?: string; marks?: Mark[]; down?: boolean};
type Cue = {t: number; kind: 'cut' | 'count' | 'pop' | 'rehook' | 'payoff' | 'jump'; scene: number; until?: number;
  sfx?: string; transition?: string};
type Scene = {start: number; end: number; image: string; video?: string; videoSeconds?: number; hold?: string;
  bg?: string; hud?: Hud | null; title?: string; titleTop?: number; motion?: string; overlay?: Overlay;
  shots?: {at: number; video: string}[]; transition?: 'fade' | 'zoom'; textAt?: number};
type Word = {w: string; s: number; e: number};
type Page = {s: number; e: number; words: number[]; text?: string; hi?: number[]; reveal?: boolean};

// the crowd diagram's things (Short 116): one glyph each, drawn in the card's amber
const CROWD_GLYPH: Record<string, string> = {elephant: '\u{1F418}', person: '\u{1F9CD}', car: '\u{1F697}',
  bus: '\u{1F68C}', house: '\u{1F3E0}', whale: '\u{1F40B}', plane: '\u2708', ball: '\u26BD', cup: '\u2615'};

export type ShortProps = {
  fps: number; width: number; height: number; duration: number; audio: string;
  scenes: Scene[]; words: Word[]; pages: Page[]; keywords: number[];
  palette: {cyan: string; amber: string; text: string; background: string};
  caption: {y: number; left: number; width: number; size: number; maxLines: number; lineHeight?: number};
  fade: number; punch: number; loopBlend: number;
  camera?: 'calm' | 'lively' | 'brisk';
  look?: 'diagram' | 'hud';
  type?: 'serif' | 'bold';
  fx?: Cue[];
  endCard?: EndCard | null;
};

export const defaults: ShortProps = {
  fps: 30, width: 1080, height: 1920, duration: 10, audio: '', scenes: [], words: [], pages: [], keywords: [],
  palette: {cyan: '#36D1FF', amber: '#FFB020', text: '#F2F5FF', background: '#0B1020'},
  caption: {y: 0.7, left: 80, width: 850, size: 74, maxLines: 2},
  fade: 0.25, punch: 0.06, loopBlend: 0.35,
};

const SceneLayer: React.FC<{scene: Scene; index: number; p: ShortProps}> = ({scene, index, p}) => {
  const frame = useCurrentFrame();               // frames since this scene's sequence began
  const t = frame / p.fps;
  const span = Math.max(0.5, scene.end - scene.start);
  let zoom = 1 + 0.035 * Math.min(1, Math.max(0, t / span));
  if (index === 0) zoom += p.punch * Math.max(0, 1 - t / 0.4);
  const opacity = index === 0 ? 1 : interpolate(t, [0, p.fade], [0, 1], {extrapolateRight: 'clamp'});
  const inVideo = scene.video && t < (scene.videoSeconds || 0) - 1 / p.fps;
  const still = scene.video ? (inVideo ? null : scene.hold || scene.image) : scene.image;
  return (
    <AbsoluteFill style={{opacity, transform: `scale(${zoom})`, transformOrigin: '50% 40%'}}>
      {inVideo ? <OffthreadVideo src={staticFile(scene.video!)} muted /> : null}
      {still ? <Img src={staticFile(still)} /> : null}
    </AbsoluteFill>
  );
};

const Captions: React.FC<{p: ShortProps}> = ({p}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const t = frame / fps;
  const page = p.pages.find((pg) => pg.s <= t && t < pg.e);
  if (!page) return null;
  const keys = new Set(p.keywords);
  const pageIn = spring({frame: frame - Math.round(page.s * fps), fps, config: {damping: 200}, durationInFrames: 6});
  return (
    <div style={{
      position: 'absolute', left: p.caption.left, width: p.caption.width,
      top: p.caption.y * p.height, transform: `translateY(-50%) scale(${0.92 + 0.08 * pageIn})`,
      display: 'flex', flexWrap: 'wrap', justifyContent: 'center', alignItems: 'center', rowGap: 6,
      fontFamily: 'Arial Black, Arial, Helvetica, sans-serif', fontWeight: 900, fontSize: p.caption.size,
      lineHeight: 1.12, textAlign: 'center', opacity: pageIn,
    }}>
      {page.words.map((i) => {
        const w = p.words[i];
        const on = w.s <= t;
        const current = on && t < w.e + 0.05;
        const pop = spring({frame: frame - Math.round(w.s * fps), fps, config: {damping: 12, stiffness: 220}, durationInFrames: 8});
        const color = current || keys.has(i) ? p.palette.amber : on ? p.palette.text : 'rgba(242,245,255,0.55)';
        return (
          <span key={i} style={{
            color, display: 'inline-block', margin: '0 0.17em', transformOrigin: '50% 60%', transform: `scale(${current ? 1 + 0.1 * pop : 1})`,
            WebkitTextStroke: '10px rgba(5,8,20,0.92)', paintOrder: 'stroke fill',
            textShadow: '0 6px 18px rgba(0,0,0,0.55)',
          }}>{w.w}</span>
        );
      })}
    </div>
  );
};

// ---------- the cinematic look: full-screen picture, a counter top left, one serif sentence at a time ----------
const SERIF = 'Georgia, "Times New Roman", Times, serif';
// the bold type system (props.type "bold"): a heavy sans-serif with a dark outline, readable on any picture
const BLACK = '"Arial Black", "Arial Bold", Arial, Helvetica, sans-serif';
const OUTLINE = '0 0 2px #000, 0 3px 0 rgba(0,0,0,0.85), 0 0 18px rgba(0,0,0,0.6)';
const big = (bold?: boolean): React.CSSProperties => (bold ? {fontFamily: BLACK, fontWeight: 900, textShadow: OUTLINE}
  : {fontFamily: SERIF});
const TITLE_TOP = 650;                                        // same place as Jarvis's still (video.TITLE_TOP)
const SHADOW = '0 2px 4px rgba(0,0,0,0.75), 0 0 24px rgba(0,0,0,0.55)';

const fmt = (x: number, dec: number) =>
  x.toLocaleString('en-US', {minimumFractionDigits: dec, maximumFractionDigits: dec});

const HudBox: React.FC<{hud: Hud; span: number; fps: number; bold?: boolean}> = ({hud, span, fps, bold}) => {
  const frame = useCurrentFrame();
  const t = frame / fps;
  let value = hud.value;
  // Connor's Video 35 audit: a number lands as itself with its unit and holds. It only counts on from an earlier
  // number the viewer already saw (Jarvis sets "from"), quickly (edit.count_seconds), dimmed while it moves, so an
  // in-between value never reads as a result.
  const countFor = Math.min(0.8, span * 0.3);
  let moving = false;
  if (hud.num !== undefined && hud.from !== undefined && hud.from !== hud.num && span - countFor >= 1.5) {
    const k = interpolate(t, [0, countFor], [0, 1], {extrapolateRight: 'clamp'});
    const eased = 1 - Math.pow(1 - k, 3);
    const x = hud.from + (hud.num - hud.from) * eased;
    moving = k < 1;
    value = k >= 1 ? hud.value : `${fmt(x, hud.dec || 0)}${hud.unit ? ' ' + hud.unit : ''}`;
  }
  const land = spring({frame, fps, config: {damping: 16, stiffness: 200}, durationInFrames: 8});
  // Connor's core rules: a big number is held 2-2.5 seconds, then steps aside (holdFor after it lands)
  const counts = hud.num !== undefined && hud.from !== undefined && hud.from !== hud.num && span - countFor >= 1.5;
  const shownFor = hud.holdFor ? hud.holdFor + (counts ? countFor : 0) : 0;
  const gone = shownFor && span > shownFor + 0.4
    ? interpolate(t, [shownFor, shownFor + 0.3], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 1;
  return (
    <div style={{position: 'absolute', left: 90, top: 270, maxWidth: 900, color: 'white', textShadow: SHADOW,
      overflowWrap: 'break-word', opacity: gone}}>
      {hud.label ? <div style={{fontFamily: 'Arial, Helvetica, sans-serif', fontWeight: 700, fontSize: 44,
        letterSpacing: '0.08em', opacity: 0.95}}>{hud.label}</div> : null}
      {/* the payoff's answer (Iteration 2 upgrade): the biggest, clearest thing in the Short, in the accent colour */}
      <div style={{...big(bold), fontSize: hud.answer ? (value.length <= 8 ? 150 : value.length <= 12 ? 120 : 96)
        : bold ? 84 : 88, lineHeight: 1.05, marginTop: 8, color: hud.answer ? '#ffd640' : undefined,
        fontVariantNumeric: 'tabular-nums', opacity: moving ? 0.55 : 1,
        transform: `scale(${0.9 + 0.1 * land})`, transformOrigin: '0% 50%'}}>{value}</div>
      {hud.sub ? <div style={{fontFamily: 'Arial, Helvetica, sans-serif', fontWeight: 700, fontSize: 40,
        letterSpacing: '0.08em', opacity: 0.9, marginTop: 10}}>{hud.sub}</div> : null}
    </div>
  );
};

// ---------- the hands-on demonstration, drawn from above (Video 35 audit) ----------
// The lamp is far off on the left and lights the left half of everything. You stand in the middle. The ball goes
// round you and turns once per circle, so its marked spot ("far": facing away from you) always points outward;
// the spot glows only while it faces the lamp. Angles: 180 = the ball between you and the lamp (New Moon).
const Orbit: React.FC<{ov: Overlay; span: number; p: ShortProps}> = ({ov, span, p}) => {
  const frame = useCurrentFrame();
  const fps = p.fps;
  const t = frame / fps;
  const appear = spring({frame: frame - Math.round(0.1 * fps), fps, config: {damping: 200}, durationInFrames: 10});
  const move = interpolate(t, [0.35, Math.max(0.6, span * 0.8)], [0, 1], {extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp'});
  const eased = move < 0.5 ? 2 * move * move : 1 - Math.pow(-2 * move + 2, 2) / 2;
  const a0 = ov.a0 ?? 90;
  const a1 = ov.a1 ?? a0;
  const ang = ((a0 + (a1 - a0) * eased) * Math.PI) / 180;
  const W = ov.w;
  const TOP = 96;                         // the key (lamp = Sun, ball = Moon, you = Earth) sits in a row up here
  const H = ov.h - TOP - 150;
  const cx = W * 0.56;
  const cy = H * 0.5;
  const br = 54;
  const R = Math.min(W * 0.3, H * 0.5 - br - 90);   // room for the spot's name above and beside the ball
  const bx = cx + R * Math.cos(ang);
  const by = cy - R * Math.sin(ang);
  const out = ov.marker === 'near' ? -1 : 1;
  const mx = bx + out * br * 0.78 * Math.cos(ang);
  const my = by - out * br * 0.78 * Math.sin(ang);
  const lit = ov.marker !== 'none' && -out * Math.cos(ang) > 1e-6;
  const L = ov.labels || {};
  const amber = p.palette.amber;
  const FS = 46;                          // test 36: 32 px labels read as tiny on a phone
  const txt = (x: number, y: number, s: string, anchor: 'start' | 'middle' | 'end' = 'middle', col = 'white') => (
    <text x={x} y={y} textAnchor={anchor} fill={col} style={{fontFamily: SANS, fontWeight: 800, fontSize: FS,
      paintOrder: 'stroke', stroke: 'rgba(4,7,16,0.9)', strokeWidth: 8}}>{s}</text>);
  // the spot's name sits just outside it; when the spot points at the lamp, above it, so it never covers the lamp
  const ux = Math.cos(ang) * out;
  const uy = -Math.sin(ang) * out;
  const towardLamp = ux < -0.5;
  const sx = towardLamp ? mx : mx + ux * 70;
  const sy = towardLamp ? Math.min(my, by - br) - 22 : my + uy * 70 + FS * 0.35;
  const spot = (L.marker || '').split('=')[0].trim() || 'spot';
  const key: [string, string | undefined][] = [[amber, L.lamp], ['#e9ecf2', L.ball], [p.palette.cyan, L.you]];
  return (
    <div style={{position: 'absolute', left: ov.x, top: ov.y, width: ov.w, height: ov.h, borderRadius: 28,
      background: 'rgba(6,10,24,0.78)', border: '1px solid rgba(255,255,255,0.14)', opacity: appear,
      overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: 0, right: 0, top: 26, display: 'flex', justifyContent: 'center',
        gap: 26, fontFamily: SANS, fontWeight: 800, fontSize: 36, color: 'white'}}>
        {key.filter(([, s]) => s).map(([c, s]) => (
          <div key={s} style={{display: 'flex', alignItems: 'center', gap: 10}}>
            <div style={{width: 24, height: 24, borderRadius: 12, background: c}} />{s}</div>
        ))}
      </div>
      <svg width={W} height={H} style={{position: 'absolute', left: 0, top: TOP}}>
        {[0.3, 0.5, 0.7].map((f) => (
          <line key={f} x1={130} y1={H * f} x2={W - 20} y2={H * f} stroke={amber} strokeOpacity={0.16} strokeWidth={4}
            strokeDasharray="14 18" />
        ))}
        <circle cx={70} cy={cy} r={42} fill={amber} />
        <circle cx={70} cy={cy} r={62} fill={amber} fillOpacity={0.25} />
        {ov.split ? (
          <>
            <path d={`M ${cx} ${cy - R} A ${R} ${R} 0 0 0 ${cx} ${cy + R}`} stroke={amber} strokeWidth={14}
              fill="none" strokeOpacity={0.85} />
            <path d={`M ${cx} ${cy + R} A ${R} ${R} 0 0 0 ${cx} ${cy - R}`} stroke="#5b6478" strokeWidth={14}
              fill="none" />
          </>
        ) : (
          <circle cx={cx} cy={cy} r={R} stroke="white" strokeOpacity={0.45} strokeWidth={5} fill="none"
            strokeDasharray="12 14" />
        )}
        <circle cx={cx} cy={cy} r={28} fill={p.palette.cyan} />
        <circle cx={bx} cy={by} r={br} fill="#2b3142" />
        <path d={`M ${bx} ${by - br} A ${br} ${br} 0 0 0 ${bx} ${by + br} Z`} fill="#e9ecf2" />
        {ov.marker !== 'none' ? (
          <>
            {lit ? <circle cx={mx} cy={my} r={34} fill={amber} fillOpacity={0.35} /> : null}
            <circle cx={mx} cy={my} r={19} fill={lit ? amber : '#8a93a8'} stroke="white" strokeWidth={4} />
            {txt(sx, sy, spot, 'middle', lit ? amber : '#c7cede')}
          </>
        ) : null}
      </svg>
      <div style={{position: 'absolute', left: 24, right: 24, bottom: 22, textAlign: 'center', fontFamily: SANS}}>
        {ov.marker !== 'none' ? (
          <div style={{fontWeight: 800, fontSize: 56, color: lit ? amber : '#c7cede'}}>
            {lit ? ov.litText : ov.darkText}</div>
        ) : null}
        {L.marker ? <div style={{fontSize: 36, opacity: 0.9, marginTop: 6, color: 'white'}}>{L.marker}</div> : null}
      </div>
    </div>
  );
};

// ---------- animated diagrams over the picture (edit "lively") ----------
const SANS = 'Arial, Helvetica, sans-serif';

const OverlayBox: React.FC<{ov: Overlay; span: number; p: ShortProps}> = ({ov, span, p}) => {
  if (ov.kind === 'orbit') {
    return <Orbit ov={ov} span={span} p={p} />;
  }
  if (ov.kind === 'gas') {
    return <Gas ov={ov} span={span} p={p} />;
  }
  return <Diagram ov={ov} span={span} p={p} />;
};

// Short 109: air (or any gas) doing what the line says. Arrows press on a soft outline, the outline grows or shrinks,
// the particles turn blue and slow down as they cool (amber and faster as they warm); one big label at a time.
const GAS_DOTS = Array.from({length: 26}, (_, i) => {
  const a = i * 2.39996;                                  // a sunflower spread: even, and the same on every render
  const r = Math.sqrt((i + 0.5) / 26) * 0.86;
  return {x: Math.cos(a) * r, y: Math.sin(a) * r, u: i * 1.7, v: i * 2.9};
});

const Gas: React.FC<{ov: Overlay; span: number; p: ShortProps}> = ({ov, span, p}) => {
  const frame = useCurrentFrame();
  const t = frame / p.fps;
  const appear = interpolate(t, [0.1, 0.4], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const stages = ov.stages || [];
  const start = ov.start || {press: 0.6, spread: 0.4, heat: 0.6};
  const gap = span / (stages.length + 0.4);
  const at = (time: number): GasState => {
    let s = {...start};
    stages.forEach((g, i) => {
      const k = interpolate(time, [0.25 + gap * i, 0.25 + gap * i + Math.min(0.9, gap * 0.8)], [0, 1],
        {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: (q) => q * q * (3 - 2 * q)});
      s = {press: s.press + (g.press - s.press) * k, spread: s.spread + (g.spread - s.spread) * k,
        heat: s.heat + (g.heat - s.heat) * k};
    });
    return s;
  };
  const s = at(t);
  let phase = 0;                                          // the jiggle's speed follows the heat, with no jumps
  for (let f = 0; f < frame; f++) phase += (2 + 12 * at(f / p.fps).heat) / p.fps;
  const lit = Math.max(0, Math.min(stages.length - 1, Math.floor((t - 0.25) / gap)));
  const svgH = ov.h - 130;
  const cx = ov.w / 2;
  const cy = svgH / 2;
  const ry = (svgH / 2 - 14) * (0.42 + 0.58 * s.spread);
  const rx = ry * 1.35;
  const mix = (a: number, b: number) => Math.round(a + (b - a) * s.heat);
  const col = `rgb(${mix(54, 255)},${mix(209, 176)},${mix(255, 32)})`;      // the palette's cyan (cold) to amber (warm)
  const label = stages[lit] ? stages[lit].label : '';
  return (
    <div style={{position: 'absolute', left: ov.x, top: ov.y, width: ov.w, height: ov.h, borderRadius: 28,
      background: 'rgba(6,10,24,0.82)', border: '1px solid rgba(255,255,255,0.12)', color: 'white', opacity: appear,
      overflow: 'hidden'}}>
      <svg width={ov.w} height={svgH} style={{position: 'absolute', left: 0, top: 8}}>
        <ellipse cx={cx} cy={cy} rx={rx} ry={ry} fill={col} fillOpacity={0.14} stroke={col} strokeWidth={5}
          strokeDasharray="16 12" />
        {GAS_DOTS.map((d, i) => (
          <circle key={i} cx={cx + d.x * rx * 0.9 + (3 + 9 * s.heat) * Math.sin(phase + d.u)}
            cy={cy + d.y * ry * 0.9 + (3 + 9 * s.heat) * Math.cos(phase * 1.13 + d.v)} r={11} fill={col} />
        ))}
        {[-1, 1].map((side) => [-0.5, 0, 0.5].map((q) => {
          const tip = cx + side * (rx * Math.sqrt(1 - q * q * 0.8) + 18);
          const len = 24 + 130 * s.press;
          const y = cy + q * ry;
          return (
            <g key={`${side}${q}`} opacity={0.3 + 0.7 * s.press}>
              <line x1={tip + side * len} x2={tip + side * 20} y1={y} y2={y} stroke="white" strokeWidth={6 + 8 * s.press} />
              <polygon points={`${tip},${y} ${tip + side * 26},${y - 18} ${tip + side * 26},${y + 18}`} fill="white" />
            </g>
          );
        }))}
      </svg>
      <div style={{position: 'absolute', left: 20, right: 20, bottom: 26, textAlign: 'center', ...big(true),
        fontSize: Math.min(72, (ov.w - 60) / Math.max(1, label.length * 0.66)), whiteSpace: 'nowrap',
        color: 'white', textShadow: SHADOW}}>{label}</div>
    </div>
  );
};

const Diagram: React.FC<{ov: Overlay; span: number; p: ShortProps}> = ({ov, span, p}) => {
  const frame = useCurrentFrame();
  const fps = p.fps;
  const t = frame / fps;
  const appear = spring({frame: frame - Math.round(0.15 * fps), fps, config: {damping: 200}, durationInFrames: 10});
  const panel: React.CSSProperties = {position: 'absolute', left: ov.x, top: ov.y, width: ov.w, height: ov.h,
    boxSizing: 'border-box', padding: '26px 34px', borderRadius: 28,
    background: ov.answer || ov.tease ? 'rgba(6,10,24,0.88)' : 'rgba(6,10,24,0.58)',       // the answer never has the picture showing through
    border: '1px solid rgba(255,255,255,0.12)', color: 'white', opacity: ov.tease ? 1 : appear,
    transform: ov.tease ? undefined : `translateY(${(1 - appear) * 30}px)`, display: 'flex', flexDirection: 'column',
    justifyContent: 'center', textShadow: SHADOW};
  // the payoff's value: as big as fits the room beside (or above) its drawing
  const answerSize = (text: string | undefined, room: number, plain: number) =>
    ov.answer ? Math.max(plain, Math.min(170, room / Math.max(1, String(text || '').length * 0.68))) : plain;
  // Short 117: the drawings that are the picture (shape, forces, crowd) get a tall card (edit.BIG_BOX) and draw
  // everything in it bigger, so they read on a phone
  const tall = ov.h >= 600;
  // Short 118: a diagram's number pops when the voice says it (valueAt, from the word timings), never earlier
  const popAt = (sec: number) => (ov.valueAt !== undefined ? Math.max(sec, ov.valueAt) : sec);
  const labelSize = tall ? 56 : ov.h >= 450 ? 48 : 40;
  if (ov.kind === 'bars') {
    const bars = (ov.items || []) as Bar[];
    const row = (ov.h - 52 - (ov.note ? 30 : 0)) / Math.max(1, bars.length);
    // Short 114: the answer bar's number gets the room it needs; every bar then shares the same length scale
    const hitBar = ov.answer ? bars.find((b) => b.hit) : undefined;
    const hitRoom = hitBar ? Math.min(ov.w * 0.55, Math.max(420, String(hitBar.text).length * 64 * 0.62 + 16)) : 0;
    return (
      <div style={panel}>
        {bars.map((b, i) => {
          const grow = spring({frame: frame - Math.round((0.3 + i * 0.14) * fps), fps,
            config: {damping: 18, stiffness: 90}, durationInFrames: 22});
          // the value text gets the room it needs (up to 55% of the card), shrinking only if still too long
          const size0 = Math.min(46, row * 0.4);          // Short 133: too small to read on a phone
          const room0 = Math.min(ov.w * 0.55, Math.max(210, String(b.text).length * size0 * 0.6 + 16));
          // Short 114: on the answer card the bar the payoff says gets the biggest number on screen
          const hit = ov.answer && b.hit;
          const room = hitBar ? Math.max(hitRoom, room0) : room0;
          const vSize = hit ? Math.min(row * 0.62, answerSize(b.text, room - 16, 64)) : Math.min(size0, (room - 16) / Math.max(1, String(b.text).length * 0.6));
          const full = ov.w - 68 - (hitBar ? hitRoom : room);
          return (
            <div key={i} style={{height: row, display: 'flex', flexDirection: 'column', justifyContent: 'center'}}>
              <div style={{fontFamily: SANS, fontWeight: 700, fontSize: Math.min(38, row * 0.32), letterSpacing: '0.04em',
                opacity: 0.92}}>{b.label}</div>
              <div style={{display: 'flex', alignItems: 'center', marginTop: 6}}>
                <div style={{height: Math.min(34, row * 0.34), width: Math.max(6, full * b.frac * grow), borderRadius: 10,
                  background: hit || (b.top && !ov.answer) ? p.palette.amber : p.palette.cyan, boxShadow: '0 4px 14px rgba(0,0,0,0.4)'}} />
                <div style={{...big(p.type === 'bold'), fontSize: vSize, marginLeft: 16, opacity: grow,
                  whiteSpace: 'nowrap', color: hit ? p.palette.amber : undefined}}>{b.text}</div>
              </div>
            </div>
          );
        })}
        {ov.note ? <div style={{fontFamily: SANS, fontSize: 34, opacity: 0.8, marginTop: 6}}>{ov.note}</div> : null}
      </div>
    );
  }
  if (ov.kind === 'equation') {
    const terms = ov.terms || [];
    // the whole sum is up within about a second, so a short shot never shows a half-empty card (the LEGO
    // sample's "crush load ÷" box, 2026-12-08): every term by 0.9 s, the answer right after
    const step = Math.min(0.12, Math.max(0.05, Math.min(span * 0.3, 0.6) / Math.max(1, terms.length)));
    const rightAt = popAt(0.3 + step * terms.length);
    const pop = spring({frame: frame - Math.round(popAt(rightAt) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    return (
      <div style={{...panel, alignItems: 'center', textAlign: 'center'}}>
        <div style={{...big(p.type === 'bold'), fontSize: p.type === 'bold' ? 54 : 58, lineHeight: 1.2, display: 'flex', flexWrap: 'wrap',
          justifyContent: 'center', columnGap: 16}}>
          {terms.map((x, i) => {
            const a = interpolate(t, [0.3 + step * i, 0.3 + step * i + 0.15], [0, 1],
              {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
            return <span key={i} style={{opacity: a, transform: `translateY(${(1 - a) * 14}px)`,
              display: 'inline-block'}}>{x}</span>;
          })}
        </div>
        <div style={{...big(p.type === 'bold'), fontSize: answerSize(`= ${ov.right}`, ov.w - 68, 96), marginTop: 14, color: p.palette.amber, opacity: Math.min(1, pop * 1.4),
          transform: `scale(${0.6 + 0.4 * pop})`}}>{/^[=≈~<>≤≥]/.test(String(ov.right).trim()) ? '' : '= '}{ov.right}</div>
      </div>
    );
  }
  if (ov.kind === 'wave' && ov.geo) {
    // a standing wave: it swings in place, the peaks (e.g. hot spots) glow, then an arrow spans the gap
    const g = ov.geo;
    const inner = ov.w - 68;
    const svgH = ov.h - 44 - (ov.label ? 44 : 0);       // everything stays inside the panel
    const amp = Math.max(30, (svgH - 130) / 2);
    const mid = 40 + amp;
    const half = inner / Math.max(1, g.peaks.length);
    const swing = Math.cos(t * 2 * Math.PI * 1.1);
    const draw = interpolate(t, [0.15, 0.7], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const pts: string[] = [];
    for (let x = 0; x <= inner * draw; x += 6) {
      pts.push(`${x.toFixed(1)},${(mid - amp * swing * Math.sin(Math.PI * x / half)).toFixed(1)}`);
    }
    const ghost: string[] = [];
    for (let x = 0; x <= inner; x += 8) {
      ghost.push(`${x},${(mid + amp * Math.sin(Math.PI * x / half)).toFixed(1)}`);
    }
    const arrow = interpolate(t, [0.9, 1.4], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const ya = mid + amp + 30;
    return (
      <div style={{...panel, justifyContent: 'flex-start', padding: '22px 34px'}}>
        {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 40, letterSpacing: '0.04em'}}>{ov.label}</div> : null}
        <svg width={inner} height={svgH} style={{overflow: 'visible'}}>
          <polyline points={ghost.join(' ')} fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth={3}
            strokeDasharray="8 10" opacity={draw} />
          <polyline points={pts.join(' ')} fill="none" stroke={p.palette.cyan} strokeWidth={7} strokeLinecap="round" />
          {g.nodes.map((x, i) => <circle key={`n${i}`} cx={x} cy={mid} r={6} fill="rgba(255,255,255,0.5)" opacity={draw} />)}
          {g.peaks.map((x, i) => {
            const on = interpolate(t, [0.6 + i * 0.08, 0.8 + i * 0.08], [0, 1],
              {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
            return <circle key={`p${i}`} cx={x} cy={mid} r={14 + 22 * on * (0.75 + 0.25 * Math.abs(swing))}
              fill={p.palette.amber} opacity={0.35 + 0.55 * on} />;
          })}
          <line x1={g.a} x2={g.a + (g.b - g.a) * arrow} y1={ya} y2={ya} stroke={p.palette.amber} strokeWidth={5} />
          {[g.a, g.b].map((x, i) => <line key={`t${i}`} x1={x} x2={x} y1={ya - 16} y2={ya + 16}
            stroke={p.palette.amber} strokeWidth={5} opacity={i === 0 ? arrow > 0 ? 1 : 0 : arrow >= 1 ? 1 : 0} />)}
          <text x={(g.a + g.b) / 2} y={ya + 48} textAnchor="middle" fill="white" opacity={arrow}
            style={{fontFamily: SANS, fontWeight: 800, fontSize: 40}}>{ov.value || (ov.span === 'wavelength' ? 'one wavelength' : 'half a wavelength')}</text>
          <text x={g.peaks[g.peaks.length - 1]} y={mid - amp - 18} textAnchor="middle" fill={p.palette.amber}
            opacity={draw} style={{fontFamily: SANS, fontWeight: 700, fontSize: 32}}>{ov.spot}</text>
        </svg>
      </div>
    );
  }
  if (ov.kind === 'thermo') {
    // a thermometer that fills (or drains) to the temperature, its scale marked, the value popping in beside it
    const fill = spring({frame: frame - Math.round(0.25 * fps), fps, config: {damping: 22, stiffness: 70},
      durationInFrames: 26});
    const pop = spring({frame: frame - Math.round(popAt(0.9) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    const tubeH = ov.h - 120;
    // Iteration 2 upgrade: with a start ("from", e.g. 59°F at sea level) the liquid starts there and visibly
    // drops (or rises) to the answer, passing its milestones, instead of filling up from empty
    const f0 = ov.fromFrac ?? 0;
    // the opening's teaser is already moving in the first frames and keeps going, its value still a question
    const move = ov.tease ? interpolate(t, [0, 2.6], [0, 1], {extrapolateRight: 'clamp'})
      : ov.fromFrac !== undefined ? interpolate(t, [0.35, 1.9], [0, 1], {extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp', easing: (x) => 1 - Math.pow(1 - x, 3)}) : fill;
    const level = tubeH * (f0 + ((ov.frac || 0) - f0) * move);
    const col = ov.cold ? p.palette.cyan : p.palette.amber;
    return (
      <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 40}}>
        <svg width={ov.answer ? 215 : 190} height={ov.h - 52} style={{flexShrink: 0}}>
          <rect x={44} y={10} width={32} height={tubeH} rx={16} fill="rgba(255,255,255,0.12)" stroke="white" strokeWidth={3} />
          <rect x={50} y={10 + tubeH - level} width={20} height={level} rx={10} fill={col} />
          <circle cx={60} cy={tubeH + 34} r={30} fill={col} stroke="white" strokeWidth={3} />
          {[0, 0.25, 0.5, 0.75, 1].map((f) => <line key={f} x1={78} x2={94} y1={10 + tubeH * (1 - f)} y2={10 + tubeH * (1 - f)}
            stroke="white" strokeWidth={2} opacity={0.7} />)}
          <text x={100} y={ov.answer ? 36 : 22} fill="white" opacity={0.9} style={{fontFamily: SANS, fontSize: ov.answer ? 42 : 32}}>{ov.high}</text>
          <text x={100} y={tubeH + 8} fill="white" opacity={0.9} style={{fontFamily: SANS, fontSize: ov.answer ? 42 : 32}}>{ov.low}</text>
          {(ov.marks || []).map((m, i) => {
            const y = 10 + tubeH * (1 - m.frac);
            const passed = Math.abs(level - tubeH * m.frac) < 6 || (f0 > m.frac ? level <= tubeH * m.frac : level >= tubeH * m.frac);
            return <g key={i} opacity={passed ? 1 : 0.45}>
              <line x1={30} x2={94} y1={y} y2={y} stroke={p.palette.amber} strokeWidth={4} />
            </g>;
          })}
        </svg>
        <div style={{display: 'flex', flexDirection: 'column'}}>
          {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 40, letterSpacing: '0.03em',
            maxWidth: ov.w - 260}}>{ov.label}</div> : null}
          {ov.fromText && !ov.tease ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 40, opacity: 0.85, marginTop: 6}}>
            from {ov.fromText}</div> : null}
          {(ov.marks || []).map((m, i) => <div key={i} style={{fontFamily: SANS, fontWeight: 700, fontSize: 36,
            color: p.palette.amber, marginTop: 4}}>{m.text} {m.label}</div>)}
          <div style={{...big(true), fontSize: ov.tease ? 130 : answerSize(ov.value, ov.w - 68 - 215 - 40, 96), whiteSpace: 'nowrap', color: col,
            opacity: ov.tease ? 1 : Math.min(1, pop * 1.4), transform: `scale(${ov.tease ? 1 : 0.6 + 0.4 * pop})`, transformOrigin: 'left center', marginTop: 8}}>{ov.value}</div>
        </div>
      </div>
    );
  }
  if (ov.kind === 'count') {
    // ChatGPT directive 3, pick 5 (Short 112): "about five sunrises" counted out. A dot runs round a loop; each
    // time it passes a mark the mark lights up (a little sun for sunrises), then the total pops in beside it.
    const n = Math.max(2, Math.min(24, ov.n || 2));
    const size = Math.min(ov.h - 60, ov.h >= 450 ? 440 : 330);   // Short 113: the ring was a third of the card
    const r = size / 2 - 30;
    const c = size / 2;
    // Short 113: the total popped in about 3 s after "five" was said; now the marks run round in about a second
    const run = Math.max(0.8, Math.min(span - 0.8, 0.15 * n + 0.45));
    const k = interpolate(t, [0.3, 0.3 + run], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const at = (i: number) => -Math.PI / 2 + (2 * Math.PI * (i + 1)) / n;
    const ang = -Math.PI / 2 + 2 * Math.PI * k;
    const lit = Math.floor(k * n + 1e-6);
    const pop = spring({frame: frame - Math.round(popAt(0.3 + run) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    const mark = (i: number) => {
      const on = i < lit;
      const x = c + r * Math.cos(at(i));
      const y = c + r * Math.sin(at(i));
      const col = on ? p.palette.amber : 'rgba(255,255,255,0.35)';
      const rays = ov.icon === 'sun' && on ? Array.from({length: 8}, (_, j) => {
        const a = (j * Math.PI) / 4;
        return <line key={j} x1={x + 17 * Math.cos(a)} y1={y + 17 * Math.sin(a)} x2={x + 26 * Math.cos(a)}
          y2={y + 26 * Math.sin(a)} stroke={col} strokeWidth={4} strokeLinecap="round" />;
      }) : null;
      return <g key={i}>{rays}<circle cx={x} cy={y} r={on ? 13 : 9} fill={col} /></g>;
    };
    return (
      <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 30}}>
        <svg width={size} height={size} style={{flexShrink: 0}}>
          <circle cx={c} cy={c} r={r} fill="none" stroke="rgba(255,255,255,0.25)" strokeWidth={4} strokeDasharray="10 10" />
          {Array.from({length: n}, (_, i) => mark(i))}
          <circle cx={c + r * Math.cos(ang)} cy={c + r * Math.sin(ang)} r={11} fill="white" />
        </svg>
        <div style={{display: 'flex', flexDirection: 'column'}}>
          {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: ov.h >= 450 ? 48 : 40, letterSpacing: '0.03em',
            maxWidth: ov.w - size - 100}}>{ov.label}</div> : null}
          <div style={{...big(true), fontSize: answerSize(ov.value, ov.w - 68 - size - 30, 130), color: p.palette.amber,
            marginTop: 8, opacity: Math.min(1, pop * 1.4), transform: `scale(${0.6 + 0.4 * pop})`,
            transformOrigin: 'left center'}}>{ov.value}</div>
        </div>
      </div>
    );
  }
  if (ov.kind === 'crowd') {
    // Shorts 115/116 (Connor's pick, 2026-12-20): "as heavy as 100 elephants" was only said. The things fill a grid
    // one by one (fast, about a second and a half whatever the count), then the total pops in beside them.
    const n = Math.max(2, Math.min(100, ov.n || 2));
    const gridW = tall ? ov.w - 330 : Math.min(ov.w - 300, 520);
    const gridH = ov.h - 70;
    let cols = Math.max(2, Math.ceil(Math.sqrt((n * gridW) / gridH)));
    for (const c of [cols, cols - 1, cols + 1, cols - 2, cols + 2]) {   // full rows when the count allows (100 -> 10 x 10)
      if (c >= 2 && n % c === 0) { cols = c; break; }
    }
    const rows = Math.ceil(n / cols);
    const cell = Math.min(gridW / cols, gridH / rows);
    const run = Math.max(0.8, Math.min(span - 0.8, 1.5));
    const k = interpolate(t, [0.2, 0.2 + run], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const shown = Math.ceil(k * n - 1e-6);
    const pop = spring({frame: frame - Math.round(popAt(0.2 + run) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    const glyph = CROWD_GLYPH[ov.icon || ''] || '\u25CF';
    return (
      <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 26}}>
        <div style={{position: 'relative', width: cols * cell, height: rows * cell, flexShrink: 0}}>
          {Array.from({length: n}, (_, i) => <div key={i} style={{position: 'absolute', left: (i % cols) * cell,
            top: Math.floor(i / cols) * cell, width: cell, height: cell, display: 'flex', alignItems: 'center',
            justifyContent: 'center', fontSize: cell * 0.82, lineHeight: 1, opacity: i < shown ? 1 : 0.12,
            color: p.palette.amber}}>{glyph}</div>)}
        </div>
        <div style={{display: 'flex', flexDirection: 'column'}}>
          <div style={{...big(true), fontSize: answerSize(ov.value, ov.w - 68 - cols * cell - 26, 130),
            color: p.palette.amber, opacity: Math.min(1, pop * 1.4), transform: `scale(${0.6 + 0.4 * pop})`,
            transformOrigin: 'left center'}}>{ov.value}</div>
          {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: labelSize, letterSpacing: '0.03em',
            maxWidth: ov.w - cols * cell - 100, marginTop: 4}}>{ov.label}</div> : null}
          {ov.each ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: tall ? 40 : 32, color: p.palette.cyan,
            marginTop: 10, opacity: k}}>each <span style={{color: p.palette.amber}}>{glyph}</span> = {ov.each}</div> : null}
        </div>
      </div>
    );
  }
  if (ov.kind === 'shape') {
    // Short 116: "picture a cube of cloud a kilometer across" drawn as it is said: the cube's edges draw in, its size
    // runs along the bottom edge, then the number about it (the weight) pops in beside it. A sphere: circle + equator.
    const size = Math.round((tall ? Math.min(ov.h - 120, Math.round(ov.w * 0.55)) : Math.min(ov.h - 70, 340)) *
      (ov.volume ? 0.84 : 1));                 // room for the volume line under it
    const stroke = tall ? 8 : 6;
    const k = interpolate(t, [0.2, 1.4], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
      easing: (x) => 1 - Math.pow(1 - x, 2)});
    const pop = spring({frame: frame - Math.round(popAt(1.5) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    const a = size * 0.62;
    const d = size * 0.3;
    const x0 = 10;
    const y0 = d + 10;
    const edges: [number, number, number, number][] = [
      [x0, y0, x0 + a, y0], [x0 + a, y0, x0 + a, y0 + a], [x0 + a, y0 + a, x0, y0 + a], [x0, y0 + a, x0, y0],
      [x0, y0, x0 + d, y0 - d], [x0 + a, y0, x0 + a + d, y0 - d], [x0 + a, y0 + a, x0 + a + d, y0 + a - d],
      [x0 + d, y0 - d, x0 + a + d, y0 - d], [x0 + a + d, y0 - d, x0 + a + d, y0 + a - d]];
    const len = (e: [number, number, number, number]) => Math.hypot(e[2] - e[0], e[3] - e[1]);
    const cube = edges.map((e, i) => {
      const part = Math.max(0, Math.min(1, k * edges.length - i));
      return <line key={i} x1={e[0]} y1={e[1]} x2={e[0] + (e[2] - e[0]) * part} y2={e[1] + (e[3] - e[1]) * part}
        stroke="white" strokeWidth={stroke} strokeLinecap="round" opacity={len(e) > 0 ? 1 : 0} />;
    });
    const r = size * 0.42;
    const sphere = <g>
      <circle cx={size / 2} cy={size / 2} r={r} fill="rgba(255,255,255,0.08)" stroke="white" strokeWidth={stroke}
        strokeDasharray={2 * Math.PI * r} strokeDashoffset={2 * Math.PI * r * (1 - k)} />
      <ellipse cx={size / 2} cy={size / 2} rx={r} ry={r * 0.28} fill="none" stroke="rgba(255,255,255,0.6)"
        strokeWidth={4} opacity={k} />
    </g>;
    const sideY = ov.shape === 'sphere' ? size / 2 + r + 6 : y0 + a + 14;
    const volume = ov.volume ? <div style={{position: 'absolute', left: 0, right: 0, bottom: tall ? 30 : 14,
      textAlign: 'center', fontFamily: SANS, fontWeight: 700, fontSize: tall ? 50 : 38, color: p.palette.cyan,
      opacity: interpolate(t, [1.5, 2.3], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'})}}>
      {ov.side} × {ov.side} × {ov.side} = {ov.volume}</div> : null;
    // upgrade 4 (Short 117): a cube is a volume, so its height and depth are labelled too, and once drawn its front
    // face splits into smaller cubes (a 10 x 10 grid) while the volume ("= 1 billion m³") comes in
    const sideFont = tall ? 46 : 34;
    const split = interpolate(t, [1.5, 2.3], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const grid = ov.shape === 'cube' ? Array.from({length: 9}, (_, i) => {
      const f = (i + 1) / 10;
      return <g key={`g${i}`} opacity={0.45 * split}>
        <line x1={x0 + a * f} y1={y0} x2={x0 + a * f} y2={y0 + a} stroke="white" strokeWidth={2} />
        <line x1={x0} y1={y0 + a * f} x2={x0 + a} y2={y0 + a * f} stroke="white" strokeWidth={2} />
      </g>;
    }) : null;
    const cubeSides = ov.shape === 'cube' ? <>
      <div style={{position: 'absolute', left: -sideFont * 0.2, top: y0 + a / 2, transform: 'translate(-100%, -50%)',
        fontFamily: SANS, fontWeight: 700, fontSize: sideFont, color: p.palette.cyan, opacity: k, whiteSpace: 'nowrap'}}>
        {ov.side}</div>
      <div style={{position: 'absolute', left: x0 + a + d + 10, top: y0 - d - sideFont * 0.55,
        fontFamily: SANS, fontWeight: 700, fontSize: sideFont, color: p.palette.cyan, opacity: k, whiteSpace: 'nowrap'}}>
        {ov.side}</div>
    </> : null;
    return (
      <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 26}}>
        <div style={{position: 'relative', width: size, height: size + 50, flexShrink: 0,
          marginLeft: ov.shape === 'cube' ? sideFont * 2.1 : 0}}>
          <svg width={size} height={size + 10} style={{position: 'absolute', left: 0, top: 0}}>
            {ov.shape === 'sphere' ? sphere : <g>{ov.shape === 'cube' ? <polygon points={`${x0},${y0} ${x0 + a},${y0} ${x0 + a},${y0 + a} ${x0},${y0 + a}`}
              fill="rgba(255,255,255,0.08)" opacity={k} /> : null}{grid}{cube}</g>}
          </svg>
          {cubeSides}
          <div style={{position: 'absolute', left: 0, top: sideY, width: ov.shape === 'sphere' ? size : a + 20,
            textAlign: 'center', fontFamily: SANS, fontWeight: 700, fontSize: tall ? 58 : 40, color: p.palette.cyan,
            opacity: k}}>{ov.side}</div>
        </div>
        <div style={{display: 'flex', flexDirection: 'column', opacity: Math.min(1, pop * 1.4),
          transform: `scale(${0.6 + 0.4 * pop})`, transformOrigin: 'left center'}}>
          {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: labelSize,
            letterSpacing: '0.03em', maxWidth: ov.w - size - 100}}>{ov.label}</div> : null}
          {ov.value ? <div style={{...big(true), fontSize: Math.min(tall ? 110 : 96, answerSize(ov.value, 2 * (ov.w - 68 - size - 26), tall ? 84 : 96)),
            color: p.palette.amber, marginTop: 8, maxWidth: ov.w - 68 - size - 26, lineHeight: 1.05}}>{ov.value}</div> : null}

        </div>
        {volume}
      </div>
    );
  }
  if (ov.kind === 'inside') {
    // upgrade 4 (Short 117): "each cubic meter of cloud holds half a gram of water" showed another cloud. A see-through
    // cube of the size said draws in, fills with tiny drifting dots (droplets, grains, molecules), then the amount pops in.
    const size = tall ? Math.min(ov.h - 140, Math.round(ov.w * 0.52)) : Math.min(ov.h - 70, 330);
    const a = size * 0.66;
    const d = size * 0.26;
    const sideFont = tall ? 44 : 32;
    const x0 = Math.round(sideFont * 2.2);
    const y0 = d + 10;
    const k = interpolate(t, [0.1, 0.9], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const fill = interpolate(t, [0.7, 2.0], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const pop = spring({frame: frame - Math.round(popAt(2.0) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    const N = 140;
    const dots = Array.from({length: N}, (_, i) => {
      const rx = ((i * 73) % 97) / 97;
      const ry = ((i * 41) % 89) / 89;
      const rz = ((i * 29) % 83) / 83;
      const drift = Math.sin(t * 1.3 + i) * 3;
      const x = x0 + rx * a + rz * d;
      const y = y0 + ry * a - rz * d + drift;
      return <circle key={i} cx={x} cy={y} r={(tall ? 4.5 : 3.5) * (0.7 + 0.6 * rz)} fill={p.palette.cyan}
        opacity={i < fill * N ? 0.55 + 0.45 * rz : 0} />;
    });
    const edges: [number, number, number, number][] = [
      [x0, y0, x0 + a, y0], [x0 + a, y0, x0 + a, y0 + a], [x0 + a, y0 + a, x0, y0 + a], [x0, y0 + a, x0, y0],
      [x0, y0, x0 + d, y0 - d], [x0 + a, y0, x0 + a + d, y0 - d], [x0 + a, y0 + a, x0 + a + d, y0 + a - d],
      [x0 + d, y0 - d, x0 + a + d, y0 - d], [x0 + a + d, y0 - d, x0 + a + d, y0 + a - d]];
    return (
      <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 26}}>
        <div style={{position: 'relative', width: x0 + a + d + 10, height: size + 50, flexShrink: 0}}>
          <svg width={x0 + a + d + 10} height={size + 10} style={{position: 'absolute', left: 0, top: 0}}>
            <polygon points={`${x0},${y0} ${x0 + a},${y0} ${x0 + a},${y0 + a} ${x0},${y0 + a}`}
              fill="rgba(255,255,255,0.06)" opacity={k} />
            {dots}
            {edges.map((e, i) => <line key={i} x1={e[0]} y1={e[1]} x2={e[2]} y2={e[3]} stroke="white"
              strokeWidth={tall ? 6 : 5} strokeLinecap="round" opacity={k} strokeDasharray={i >= 4 ? '1 0' : undefined} />)}
          </svg>
          <div style={{position: 'absolute', left: x0, top: y0 + a + 12, width: a, textAlign: 'center', fontFamily: SANS,
            fontWeight: 700, fontSize: sideFont, color: p.palette.cyan, opacity: k}}>{ov.side}</div>
          <div style={{position: 'absolute', left: x0 - 8, top: y0 + a / 2, transform: 'translate(-100%, -50%)',
            fontFamily: SANS, fontWeight: 700, fontSize: sideFont, color: p.palette.cyan, opacity: k,
            whiteSpace: 'nowrap'}}>{ov.side}</div>
        </div>
        <div style={{display: 'flex', flexDirection: 'column'}}>
          <div style={{fontFamily: SANS, fontWeight: 700, fontSize: labelSize, letterSpacing: '0.03em', opacity: fill,
            maxWidth: ov.w - size - 120}}>{ov.label}</div>
          {ov.value ? <div style={{...big(true), fontSize: Math.min(tall ? 110 : 90, answerSize(ov.value, ov.w - 68 - size - 56, 96)),
            color: p.palette.amber, marginTop: 8, maxWidth: ov.w - 68 - size - 56, lineHeight: 1.05,
            opacity: Math.min(1, pop * 1.4), transform: `scale(${0.6 + 0.4 * pop})`, transformOrigin: 'left center'}}>
            {ov.value}</div> : null}
        </div>
      </div>
    );
  }
  if (ov.kind === 'forces') {
    // Short 114 (raindrop, Connor's pick 2): push vs pull. The thing sits in the middle; the pull arrow (amber,
    // e.g. "gravity") points down at full length, the push arrow (cyan, e.g. "air pushing back") grows up until it
    // matches; then they're balanced and the label/value pops in beside them.
    if (ov.held) {
      // upgrade 4 (Short 117): the mechanism, not one dot between two arrows. Many tiny drops drift in the card while
      // rising air (cyan arrows, from below) holds them up against gravity (amber arrow); then two drops merge into a
      // bigger one that rising air can't hold, and it falls out of the bottom ("fall": e.g. "big drops fall as rain")
      const W2 = tall ? 470 : 360;
      const H2 = ov.h - 60;
      const drops = Array.from({length: 46}, (_, i) => {
        const rx = ((i * 61) % 97) / 97;
        const ry = ((i * 37) % 89) / 89;
        return <circle key={i} cx={30 + rx * (W2 - 60)} cy={40 + ry * (H2 * 0.55) + Math.sin(t * 2 + i) * 6}
          r={tall ? 6 : 5} fill="white" opacity={0.85} />;
      });
      const upK = interpolate(t, [0.2, 1.0], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
      const grow = interpolate(t, [1.2, 2.0], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
      const fallT = interpolate(t, [2.0, Math.max(2.6, Math.min(span - 0.2, 3.2))], [0, 1],
        {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: (x) => x * x});
      const bx = W2 * 0.55;
      const by = 40 + H2 * 0.3 + fallT * (H2 * 0.62);
      const br = (tall ? 8 : 6) + grow * (tall ? 16 : 12);
      const upArrow = (x: number, i: number) => <g key={`u${i}`} opacity={upK}>
        <line x1={x} y1={H2 - 10} x2={x} y2={H2 - 10 - (H2 * 0.3) * upK} stroke={p.palette.cyan} strokeWidth={tall ? 12 : 9}
          strokeLinecap="round" />
        <polygon points={`${x - 20},${H2 - 4 - (H2 * 0.3) * upK} ${x + 20},${H2 - 4 - (H2 * 0.3) * upK} ${x},${H2 - 34 - (H2 * 0.3) * upK}`}
          fill={p.palette.cyan} />
      </g>;
      const pop = spring({frame: frame - Math.round(popAt(2.4) * fps), fps, config: {damping: 10, stiffness: 160},
        durationInFrames: 14});
      return (
        <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 20}}>
          <div style={{position: 'relative', width: W2, height: H2, flexShrink: 0, overflow: 'hidden'}}>
            <svg width={W2} height={H2} style={{position: 'absolute', left: 0, top: 0}}>
              {drops}
              {[0.18, 0.82].map((f, i) => upArrow(W2 * f, i))}
              <line x1={bx} y1={by + br + 6} x2={bx} y2={by + br + 6 + 70 * (0.4 + 0.6 * grow)} stroke={p.palette.amber}
                strokeWidth={tall ? 10 : 8} strokeLinecap="round" opacity={0.3 + 0.7 * grow} />
              <polygon points={`${bx - 16},${by + br + 70 * (0.4 + 0.6 * grow)} ${bx + 16},${by + br + 70 * (0.4 + 0.6 * grow)} ${bx},${by + br + 26 + 70 * (0.4 + 0.6 * grow)}`}
                fill={p.palette.amber} opacity={0.3 + 0.7 * grow} />
              <circle cx={bx} cy={by} r={br} fill={p.palette.amber} />
            </svg>
          </div>
          <div style={{display: 'flex', flexDirection: 'column', gap: 10}}>
            <div style={{fontFamily: SANS, fontWeight: 700, fontSize: tall ? 44 : 34, color: p.palette.cyan,
              opacity: upK}}>↑ {ov.push}</div>
            <div style={{fontFamily: SANS, fontWeight: 700, fontSize: tall ? 44 : 34, color: p.palette.amber,
              opacity: 0.3 + 0.7 * grow}}>↓ {ov.pull}</div>
            {ov.fall ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: labelSize, maxWidth: ov.w - W2 - 90,
              opacity: Math.min(1, pop * 1.4)}}>{ov.fall}</div> : null}
            {ov.label && !ov.fall ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: labelSize,
              maxWidth: ov.w - W2 - 90, opacity: Math.min(1, pop * 1.4)}}>{ov.label}</div> : null}
          </div>
        </div>
      );
    }
    const svgH = ov.h - 60;
    const boxW = tall ? 450 : 340;
    const cx = tall ? 90 : 70;
    const thick = tall ? 22 : 16;
    const head = tall ? 34 : 26;
    const cy = svgH / 2;
    const full = svgH / 2 - 44;
    const run = Math.max(0.8, Math.min(span - 0.8, 1.6));
    const k = interpolate(t, [0.3, 0.3 + run], [0.15, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
      easing: (x) => 1 - Math.pow(1 - x, 2)});
    const pullIn = interpolate(t, [0, 0.3], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const pop = spring({frame: frame - Math.round(popAt(0.3 + run) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    const arrow = (dir: 1 | -1, len: number, col: string) => {
      const y0 = cy + dir * (tall ? 44 : 34);
      const y1 = y0 + dir * Math.max(0, len);
      return <g>
        <line x1={cx} y1={y0} x2={cx} y2={y1 - dir * 18} stroke={col} strokeWidth={thick} strokeLinecap="round" />
        <polygon points={`${cx - head},${y1 - dir * 22} ${cx + head},${y1 - dir * 22} ${cx},${y1 + dir * 8}`} fill={col} />
      </g>;
    };
    const side = (text: string | undefined, col: string, y: number) => text ? <div style={{position: 'absolute',
      left: cx + 60, top: y, width: boxW - cx - 60, fontFamily: SANS, fontWeight: 700, fontSize: tall ? 48 : 32, color: col,
      lineHeight: 1.1}}>{text}</div> : null;
    return (
      <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 20}}>
        <div style={{position: 'relative', width: boxW, height: svgH, flexShrink: 0}}>
          <svg width={boxW} height={svgH} style={{position: 'absolute', left: 0, top: 0}}>
            {arrow(1, full * pullIn, p.palette.amber)}
            {arrow(-1, full * k, p.palette.cyan)}
            <circle cx={cx} cy={cy} r={tall ? 40 : 30} fill="white" />
          </svg>
          {side(ov.push, p.palette.cyan, 18)}
          {side(ov.pull, p.palette.amber, svgH - (tall ? 120 : 80))}
        </div>
        <div style={{display: 'flex', flexDirection: 'column', opacity: Math.min(1, pop * 1.4),
          transform: `scale(${0.6 + 0.4 * pop})`, transformOrigin: 'left center'}}>
          {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: labelSize,
            letterSpacing: '0.03em', maxWidth: ov.w - boxW - 90}}>{ov.label}</div> : null}
          {ov.value ? <div style={{...big(true), fontSize: answerSize(ov.value, ov.w - 68 - boxW - 20, 96),
            color: p.palette.amber, marginTop: 8, whiteSpace: 'nowrap'}}>{ov.value}</div> : null}
        </div>
      </div>
    );
  }
  if (ov.kind === 'level') {
    // Iteration 2 upgrade (2026-12-17): a climb or a drop shown happening. A marker rides a vertical gauge from where
    // it starts to where it ends, its reading running beside it, the milestones it passes lighting up.
    const gaugeH = ov.h - 70;
    const f0 = ov.fromFrac || 0;
    const k = interpolate(t, [0.3, 1.9], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
      easing: (x) => 1 - Math.pow(1 - x, 3)});
    const f = f0 + ((ov.frac || 0) - f0) * k;
    const y = 10 + gaugeH * (1 - f);
    const pop = spring({frame: frame - Math.round(popAt(1.9) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    return (
      <div style={{...panel, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-start', gap: 36}}>
        <svg width={230} height={ov.h - 52} style={{flexShrink: 0}}>
          <rect x={40} y={10} width={14} height={gaugeH} rx={7} fill="rgba(255,255,255,0.18)" />
          <rect x={40} y={Math.min(y, 10 + gaugeH * (1 - f0))} width={14} height={Math.abs(gaugeH * (f - f0))} rx={7}
            fill={p.palette.cyan} />
          {[0, 0.25, 0.5, 0.75, 1].map((q) => <line key={q} x1={58} x2={72} y1={10 + gaugeH * (1 - q)}
            y2={10 + gaugeH * (1 - q)} stroke="white" strokeWidth={2} opacity={0.6} />)}
          {(ov.marks || []).map((m, i) => {
            const my = 10 + gaugeH * (1 - m.frac);
            const passed = ov.down ? f <= m.frac + 0.005 : f >= m.frac - 0.005;
            return <g key={i} opacity={passed ? 1 : 0.4}>
              <line x1={30} x2={80} y1={my} y2={my} stroke={p.palette.amber} strokeWidth={4} />
              <text x={88} y={my + 12} fill={p.palette.amber} style={{fontFamily: SANS, fontWeight: 700, fontSize: 32}}>
                {m.label}</text>
            </g>;
          })}
          <polygon points={`20,${y - 18} 20,${y + 18} 44,${y}`} fill="white" />
        </svg>
        <div style={{display: 'flex', flexDirection: 'column'}}>
          {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 40, letterSpacing: '0.03em',
            maxWidth: ov.w - 300}}>{ov.label}</div> : null}
          <div style={{...big(true), fontSize: answerSize(ov.value, ov.w - 68 - 230 - 36, 92), color: p.palette.cyan, marginTop: 8,
            transform: `scale(${1 + 0.08 * pop * (1 - pop)})`, transformOrigin: 'left center'}}>
            {k >= 1 ? ov.value : ov.fromText}</div>
        </div>
      </div>
    );
  }
  // small labels at least 32-40 px: "sound: 761 miles an hour" was too small to read on a phone (sun-yell
  // sample, 2026-12-12)
  if (ov.kind === 'measure') {
    // a ruler that grows from one thing to the other, then the distance pops in
    const inner = ov.w - 68;
    const grow = spring({frame: frame - Math.round(0.3 * fps), fps, config: {damping: 20, stiffness: 80},
      durationInFrames: 24});
    const pop = spring({frame: frame - Math.round(popAt(1.0) * fps), fps, config: {damping: 10, stiffness: 160},
      durationInFrames: 14});
    const ticks = Array.from({length: 11}, (_, i) => i);
    // the distance fills in from one end to the other and is full when its number lands: an outline alone read as an
    // empty ruler (Short 136)
    const fill = interpolate(t, [0.3, Math.max(0.8, popAt(1.0))], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
    const head = inner * Math.min(grow, fill);
    return (
      <div style={{...panel, alignItems: 'center', textAlign: 'center'}}>
        {ov.label ? <div style={{fontFamily: SANS, fontWeight: 700, fontSize: 40, letterSpacing: '0.04em'}}>{ov.label}</div> : null}
        <div style={{fontFamily: SANS, fontWeight: 900, fontSize: answerSize(ov.value, ov.w - 68, 92), color: p.palette.amber, opacity: Math.min(1, pop * 1.4),
          transform: `scale(${0.6 + 0.4 * pop})`, margin: '6px 0 10px'}}>{ov.value}</div>
        <svg width={inner} height={90}>
          <rect x={0} y={30} width={inner * grow} height={34} rx={8} fill="rgba(255,255,255,0.16)"
            stroke={p.palette.amber} strokeWidth={3} />
          <rect x={0} y={30} width={Math.max(0, head)} height={34} rx={8} fill={p.palette.amber} opacity={0.55} />
          <circle cx={Math.max(14, Math.min(inner - 14, head))} cy={47} r={14} fill="white" opacity={grow} />
          {ticks.map((i) => <line key={i} x1={inner * grow * i / 10} x2={inner * grow * i / 10} y1={30}
            y2={i % 5 === 0 ? 64 : 48} stroke={p.palette.amber} strokeWidth={3} />)}
        </svg>
        <div style={{display: 'flex', justifyContent: 'space-between', width: inner, fontFamily: SANS, fontSize: 40, lineHeight: 1.1,
          opacity: 0.9}}><span style={{maxWidth: '48%', textAlign: 'left'}}>{ov.from}</span>
          <span style={{maxWidth: '48%', textAlign: 'right', opacity: grow}}>{ov.to}</span></div>
      </div>
    );
  }
  const items = (ov.items || []) as string[];
  const gap = span / (items.length + 0.6);
  const lit = Math.min(items.length - 1, Math.floor(Math.max(0, t - 0.2) / gap));
  const longest = Math.max(...items.map((x) => x.length));
  const row = (ov.h - 52) / items.length;
  if (ov.rows) {
    // moments in time: a line down the side, each moment above what happens then, the last one the answer
    const what = Math.min(66, row * 0.45, (ov.w - 68 - 64) / Math.max(1, ...ov.rows.map((r) => r[1].length * 0.68)));
    return (
      <div style={panel}>
        {ov.rows.map(([when, then], i) => {
          const at = 0.2 + gap * i;
          const a = interpolate(t, [at, at + 0.2], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          const down = interpolate(t, [at + 0.2, at + gap], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          const on = i === lit;
          return (
            <div key={i} style={{position: 'relative', height: row, display: 'flex', flexDirection: 'column',
              justifyContent: 'center', paddingLeft: 64, fontFamily: BLACK, fontWeight: 900, whiteSpace: 'nowrap'}}>
              {i < items.length - 1 ? <div style={{position: 'absolute', left: 14, top: row / 2, width: 8, height: row * down,
                background: p.palette.amber}} /> : null}
              <div style={{position: 'absolute', left: 0, top: row / 2 - 18, width: 36, height: 36, borderRadius: 18,
                background: p.palette.amber, transform: `scale(${a * (on ? 1.2 : 0.9)})`}} />
              <div style={{opacity: a, fontSize: what * 0.7, lineHeight: 1.1,
                color: on ? '#ffd640' : 'rgba(255,255,255,0.8)'}}>{when}</div>
              <div style={{opacity: a, fontSize: what, lineHeight: 1.12, color: on ? '#ffd640' : 'white'}}>{then}</div>
            </div>
          );
        })}
      </div>
    );
  }
  // as big as fits one line of the card, so it reads on a phone
  const stepSize = Math.max(34, Math.min(60, (row - 20) / 1.15, (ov.w - 68 - 74) / Math.max(1, longest * 0.57)));
  return (
    <div style={panel}>
      {items.map((x, i) => {
        const a = interpolate(t, [0.2 + gap * i, 0.2 + gap * i + 0.2], [0, 1],
          {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
        const on = i === lit;
        return (
          <div key={i} style={{display: 'flex', alignItems: 'center', margin: '10px 0', opacity: a * (on ? 1 : 0.78),
            transform: `translateX(${(1 - a) * -24}px)`}}>
            <div style={{width: 54, height: 54, borderRadius: 27, flex: '0 0 54px', display: 'flex', alignItems: 'center',
              justifyContent: 'center', fontFamily: SANS, fontWeight: 800, fontSize: 30,
              background: on ? p.palette.amber : 'rgba(255,255,255,0.14)', color: on ? '#101420' : 'white'}}>{i + 1}</div>
            <div style={{fontFamily: SANS, fontWeight: on ? 700 : 500, fontSize: stepSize, marginLeft: 20,
              lineHeight: 1.15}}>{x}</div>
          </div>
        );
      })}
    </div>
  );
};

// the edit's cues as a camera wobble: punch-ins, a shake on the payoff, a jump zoom in long scenes, a flash
const cueLook = (fx: Cue[], scenes: Scene[], t: number) => {
  let scale = 1;
  let x = 0;
  let y = 0;
  let flash = 0;
  for (const c of fx) {
    const d = t - c.t;
    if (c.kind === 'jump') {
      const end = scenes[c.scene] ? scenes[c.scene].end : c.t;
      if (t >= c.t && t < end) {
        scale *= 1.07;
      }
      continue;
    }
    if (d < 0 || d > 0.6) {
      continue;
    }
    if (c.kind === 'pop') {
      scale *= 1 + 0.035 * Math.pow(Math.max(0, 1 - d / 0.22), 2);
    } else if (c.kind === 'payoff') {
      scale *= 1 + 0.07 * Math.pow(Math.max(0, 1 - d / 0.35), 2);
      const k = Math.max(0, 1 - d / 0.42);
      x += 14 * k * Math.sin(d * 70);
      y += 9 * k * Math.sin(d * 53 + 1.3);
    } else if (c.kind === 'rehook') {
      flash = Math.max(flash, 0.5 * Math.max(0, 1 - d / 0.18));
      scale *= 1 + 0.04 * Math.pow(Math.max(0, 1 - d / 0.3), 2);
    }
  }
  return {scale, x, y, flash};
};

const ShotLayer: React.FC<{video: string; fps: number}> = ({video, fps}) => {
  const frame = useCurrentFrame();
  const a = interpolate(frame, [0, Math.max(1, Math.round(0.12 * fps))], [0, 1], {extrapolateRight: 'clamp'});
  return <AbsoluteFill style={{opacity: a}}><OffthreadVideo src={staticFile(video)} muted /></AbsoluteFill>;
};

// the lively camera (config "camera"; same sums as studio/motion.py flat_lively): a new framing of the picture every
// 2.5 s, each moving at 8% zoom and 45 px a second, so a long scene never crawls
const SEGMENT = 2.5, SEGMENT_MIN = 1.0, LIVELY_ZOOM = 0.08, LIVELY_DRIFT = 45;
const REFRAME: [number, number, number][] = [[1.0, 0, 0], [1.08, -35, 30], [1.04, 20, -30], [1.10, 0, -60]];
const MOVE_DIR: [number, number][] = [[0, 0], [1, 0], [0, -1], [-1, 0]];
// the brisk camera (config "camera": "brisk"): twice the speed, and the push-in-only pieces drift right and up too
const BRISK_SPEED = 2.0, BRISK_PUSH: [number, number] = [0.6, -0.6];
const flatLively = (t: number, span: number, index: number, brisk = false) => {
  let j = Math.floor(Math.max(0, t) / SEGMENT);
  if (j > 0 && span - j * SEGMENT < SEGMENT_MIN) j -= 1;
  const u = Math.max(0, t) - j * SEGMENT;
  const [base, ox, oy] = REFRAME[j % REFRAME.length];
  let [sx, sy] = MOVE_DIR[(index + j) % MOVE_DIR.length];
  const sp = brisk ? BRISK_SPEED : 1;
  if (brisk && sx === 0 && sy === 0) [sx, sy] = BRISK_PUSH;
  const x = ox + sx * LIVELY_DRIFT * sp * u, y = oy + sy * LIVELY_DRIFT * sp * u;
  // zoomed in at least enough that the shifted picture still covers the frame (no edge ever shows)
  const scale = Math.max(base * (1 + LIVELY_ZOOM * sp * u), 1 + 2 * Math.abs(x) / 1080, 1 + 2 * Math.abs(y) / 1920);
  return {scale, x, y};
};

const CinemaScene: React.FC<{scene: Scene; index: number; p: ShortProps}> = ({scene, index, p}) => {
  const frame = useCurrentFrame();
  const t = frame / p.fps;
  const span = Math.max(0.5, scene.end - scene.start);
  const k = Math.min(1, Math.max(0, t / span));
  const lv = p.camera === 'lively' || p.camera === 'brisk' ? flatLively(t, span, index, p.camera === 'brisk') : null;
  const zoom = lv ? lv.scale : 1 + 0.08 * k;                 // a slow, steady push-in, like a moving camera
  const drift = lv ? lv.x : (index % 2 === 0 ? -1 : 1) * 18 * k;
  const rise = lv ? lv.y : 0;
  // the storyboard's transition into this scene: a longer dissolve ("fade"), a quick zoom-in ("zoom") or a cut
  const fadeIn = scene.transition === 'fade' ? Math.max(p.fade, 0.5) : p.fade;
  const opacity = index === 0 ? 1 : interpolate(t, [0, fadeIn], [0, 1], {extrapolateRight: 'clamp'});
  const zoomIn = scene.transition === 'zoom' ? interpolate(t, [0, 0.35], [1.12, 1], {extrapolateRight: 'clamp'}) : 1;
  // text never crossfades with text: the outgoing scene's counter, card and title leave the moment the next scene
  // starts (only the pictures dissolve), and the last scene's text is gone before the loop blends back to frame 1
  // and the incoming scene's text waits until that is gone, so the two never show at once
  const textA = Math.min(
    interpolate(t, [span, span + 0.06], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
    // and (the lightning sample, video 91) waits while the last line's caption is still up after the cut
    index === 0 ? 1 : interpolate(t, [(scene.textAt || 0) + 0.07, (scene.textAt || 0) + 0.17], [0, 1],
      {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}),
    textLeft(p, scene.start + t));
  return (
    <AbsoluteFill style={{opacity, transform: zoomIn !== 1 ? `scale(${zoomIn})` : undefined}}>
      {scene.motion ? (
        // a camera move through the picture (depth) or a real clip, already cut to this scene by Jarvis; the
        // storyboard's later shots of the same moment come in on top, each with its own move
        <AbsoluteFill>
          <OffthreadVideo src={staticFile(scene.motion)} muted />
          {(scene.shots || []).map((sh, j) => {
            const from = Math.round(sh.at * p.fps);
            return (
              <Sequence key={j} from={from} layout="none">
                <ShotLayer video={sh.video} fps={p.fps} />
              </Sequence>
            );
          })}
        </AbsoluteFill>
      ) : (
        <AbsoluteFill style={{transform: `translate(${drift}px, ${rise}px) scale(${zoom})`,
          transformOrigin: '50% 45%'}}>
          <Img src={staticFile(scene.bg || scene.image)} />
        </AbsoluteFill>
      )}
      <AbsoluteFill style={{opacity: textA}}>
      {/* the card and counter run on their own clock from the moment they appear (textAt), so a number that waits
          for the last caption still lands, counts and holds its full time (Short 103: "6.5 °C" waited 2.4 s for the
          hook caption, then its 2.5 s hold, timed from the cut, faded it out after 0.3 s) */}
      <Sequence from={index === 0 ? 0 : Math.round((scene.textAt || 0) * p.fps)} layout="none">
      {scene.overlay ? <OverlayBox ov={scene.overlay} span={Math.max(0.5, span - (index === 0 ? 0 : scene.textAt || 0))} p={p} /> : null}
      {scene.hud ? <HudBox hud={scene.hud} span={Math.max(0.5, span - (index === 0 ? 0 : scene.textAt || 0))} fps={p.fps} bold={p.type === 'bold'} /> : null}
      </Sequence>
      {scene.title ? (
        // the hook question sits on its own soft dark backing (Video 35: it was lost over a busy photo)
        <div style={{position: 'absolute', left: 70, width: 870, top: scene.titleTop ?? TITLE_TOP - 24, padding: '24px 10px',
          boxSizing: 'border-box', borderRadius: 30, background: 'rgba(4,7,16,0.5)', textAlign: 'center',
          color: 'white', textShadow: SHADOW, ...big(p.type === 'bold'), fontSize: p.type === 'bold' ? 68 : 66,
          lineHeight: p.type === 'bold' ? 1.12 : 1.2}}>{scene.title}</div>
      ) : null}
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

// Connor's core rules: the final frame is clean and readable on pause. After the last word, the answer's number
// and the call to action sit on their own dark backing, nothing else on top.
const EndCardBox: React.FC<{card: EndCard; p: ShortProps}> = ({card, p}) => {
  const frame = useCurrentFrame();
  const t = frame / p.fps;
  const a = interpolate(t, [0, 0.25], [0, 1], {extrapolateRight: 'clamp'});
  const pop = spring({frame, fps: p.fps, config: {damping: 15, stiffness: 180}, durationInFrames: 10});
  return (
    <AbsoluteFill style={{opacity: a}}>
      {/* the fifth directive (Rhode Island sample, 2026-12-10): no fade to near black. The peak's picture stays
          on screen behind the answer, still moving a little, under a light see-through backing. */}
      {card.bg ? <AbsoluteFill style={{transform: `scale(${1.06 + 0.04 * Math.min(1, t / Math.max(0.5, card.seconds))})`}}>
        <Img src={staticFile(card.bg)} /></AbsoluteFill> : null}
      {/* Grok's eighth directive (2026-12-10): the whole-frame wash made the last frame look faded. The picture keeps
          its full contrast; only a soft dark band sits behind the answer and the CTA. */}
      <div style={{position: 'absolute', left: 0, right: 0, top: (card.top ?? 560) - 130, height: 800,
        background: 'linear-gradient(180deg, rgba(4,7,16,0), rgba(4,7,16,0.62) 22%, rgba(4,7,16,0.62) 78%, rgba(4,7,16,0))'}} />
      <div style={{position: 'absolute', left: 90, width: 900, top: card.top ?? 560, textAlign: 'center', color: 'white',
        textShadow: SHADOW, transform: `scale(${0.9 + 0.1 * pop})`}}>
        {card.sub ? <div style={{...big(true), fontSize: String(card.sub).length > 9 ? 104 : 150, lineHeight: 1,
          color: p.palette.amber, fontVariantNumeric: 'tabular-nums'}}>{card.sub}</div> : null}
        <div style={{...big(p.type === 'bold'), fontSize: 66, lineHeight: 1.18, marginTop: card.sub ? 50 : 0,
          textWrap: 'balance'} as React.CSSProperties}>{card.text}</div>
      </div>
    </AbsoluteFill>
  );
};

// 1 until just before the loop blend, then 0: the last scene's words are gone before frame 1 (with its own
// question and counter) blends back in, so two sets of text are never on screen at once
const textLeft = (p: ShortProps, gt: number) => p.scenes.length > 1 && p.loopBlend > 0
  ? interpolate(gt, [p.duration - p.loopBlend - 0.15, p.duration - p.loopBlend], [1, 0],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 1;

const LineCaption: React.FC<{p: ShortProps}> = ({p}) => {
  const frame = useCurrentFrame();
  const t = frame / p.fps;
  const page = p.pages.find((pg) => pg.s <= t && t < pg.e);
  if (!page || !page.text) return null;
  const a = textLeft(p, t) *
    interpolate(t, [page.s, page.s + 0.18], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  if (p.type === 'bold') {
    // 1-2 short lines that pop in; numbers and key words in the accent colour; the word being said lifts a
    // little; the payoff line comes in bigger, as a reveal
    const pop = spring({frame: frame - Math.round(page.s * p.fps), fps: p.fps, config: {damping: 14, stiffness: 220},
      durationInFrames: 8});
    const hi = new Set(page.hi || []);
    const toks = page.text.split(/\s+/);
    const size = p.caption.size * (page.reveal ? 1.12 : 1);
    return (
      <div style={{position: 'absolute', left: p.caption.left, width: p.caption.width, top: p.caption.y * p.height,
        transform: `translateY(-50%) scale(${0.86 + 0.14 * pop})`, textAlign: 'center', color: 'white',
        fontFamily: BLACK, fontWeight: 900, fontSize: size, lineHeight: p.caption.lineHeight || 1.15,
        textShadow: OUTLINE, opacity: a, textWrap: 'balance', wordSpacing: '0.08em'} as React.CSSProperties}>
        {toks.map((w, i) => {
          const wd = page.words[i] !== undefined ? p.words[page.words[i]] : undefined;
          const now = wd ? wd.s <= t && t < Math.max(wd.e, wd.s + 0.12) : false;
          return (
            <React.Fragment key={i}>
              <span style={{color: hi.has(i) ? p.palette.amber : 'white', display: 'inline-block',
                transform: `translateY(${now ? -4 : 0}px)`}}>{w}</span>{i < toks.length - 1 ? ' ' : null}
            </React.Fragment>
          );
        })}
      </div>
    );
  }
  return (
    <div style={{position: 'absolute', left: p.caption.left, width: p.caption.width, top: p.caption.y * p.height,
      transform: 'translateY(-50%)', textAlign: 'center', color: 'white', fontFamily: SERIF, fontStyle: 'italic',
      fontSize: p.caption.size, lineHeight: p.caption.lineHeight || 1.25, textShadow: SHADOW, opacity: a}}>
      {page.text}
    </div>
  );
};

const Cinematic: React.FC<ShortProps> = (p) => {
  const frame = useCurrentFrame();
  const t = frame / p.fps;
  const fadeFrames = Math.round(p.fade * p.fps);
  const loopA = p.scenes.length > 1 && p.loopBlend > 2 / p.fps ? interpolate(t, [p.duration - p.loopBlend, p.duration - 1.5 / p.fps], [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 0;
  const cam = cueLook(p.fx || [], p.scenes, t);
  const cam0 = cueLook(p.fx || [], p.scenes, 0);
  return (
    <AbsoluteFill style={{backgroundColor: p.palette.background}}>
      <AbsoluteFill style={{transform: `translate(${cam.x}px, ${cam.y}px) scale(${cam.scale})`,
        transformOrigin: '50% 45%'}}>
        {p.scenes.map((s, k) => {
          const from = Math.round(s.start * p.fps);
          const until = k + 1 < p.scenes.length ? Math.round(p.scenes[k + 1].start * p.fps) + fadeFrames
            : Math.ceil(p.duration * p.fps);
          return (
            <Sequence key={k} from={from} durationInFrames={Math.max(1, until - from)} layout="none">
              <CinemaScene scene={s} index={k} p={p} />
            </Sequence>
          );
        })}
      </AbsoluteFill>
      {cam.flash > 0 ? <AbsoluteFill style={{backgroundColor: 'white', opacity: cam.flash}} /> : null}
      {loopA > 0 ? (
        // the loop blends into exactly what frame 1 shows (the first scene's own move, text and camera at t=0),
        // not its still picture: a star field moved by a few pixels differed by 14.8 (test 39)
        <AbsoluteFill style={{opacity: loopA}}>
          <Freeze frame={0}>
            <AbsoluteFill style={{transform: `translate(${cam0.x}px, ${cam0.y}px) scale(${cam0.scale})`,
              transformOrigin: '50% 45%'}}>
              <CinemaScene scene={p.scenes[0]} index={0} p={p} />
            </AbsoluteFill>
          </Freeze>
        </AbsoluteFill>
      ) : null}
      <LineCaption p={p} />
      {p.endCard ? (
        <Sequence from={Math.round(p.endCard.start * p.fps)} layout="none">
          <EndCardBox card={p.endCard} p={p} />
        </Sequence>
      ) : null}
      {p.audio ? <Audio src={staticFile(p.audio)} /> : null}
    </AbsoluteFill>
  );
};

export const Short: React.FC<ShortProps> = (p) => {
  if (p.look === 'hud') {
    return <Cinematic {...p} />;
  }
  const frame = useCurrentFrame();
  const t = frame / p.fps;
  const fadeFrames = Math.round(p.fade * p.fps);
  const loopA = p.scenes.length > 1 && p.loopBlend > 2 / p.fps ? interpolate(t, [p.duration - p.loopBlend, p.duration - 1.5 / p.fps], [0, 1],
    {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}) : 0;
  return (
    <AbsoluteFill style={{backgroundColor: p.palette.background}}>
      {p.scenes.map((s, k) => {
        const from = Math.round(s.start * p.fps);
        const until = k + 1 < p.scenes.length ? Math.round(p.scenes[k + 1].start * p.fps) + fadeFrames
          : Math.ceil(p.duration * p.fps);
        return (
          <Sequence key={k} from={from} durationInFrames={Math.max(1, until - from)} layout="none">
            <SceneLayer scene={s} index={k} p={p} />
          </Sequence>
        );
      })}
      {loopA > 0 ? (
        <AbsoluteFill style={{opacity: loopA, transform: `scale(${1 + p.punch})`, transformOrigin: '50% 40%'}}>
          <Img src={staticFile(p.scenes[0].image)} />
        </AbsoluteFill>
      ) : null}
      <Captions p={p} />
      {p.endCard ? (
        <Sequence from={Math.round(p.endCard.start * p.fps)} layout="none">
          <EndCardBox card={p.endCard} p={p} />
        </Sequence>
      ) : null}
      {p.audio ? <Audio src={staticFile(p.audio)} /> : null}
    </AbsoluteFill>
  );
};
