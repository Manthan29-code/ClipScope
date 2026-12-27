import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {
  AbsoluteFill, Img, continueRender, delayRender,
  interpolate, spring, staticFile, useCurrentFrame, useVideoConfig,
} from 'remotion';

export type Block =
  | {type: 'badge'; text: string; delaySec?: number}
  | {type: 'heading'; text: string; delaySec?: number}
  | {type: 'subtitle'; text: string; delaySec?: number}
  | {type: 'bullets'; items: string[]; delaySec?: number}
  | {type: 'stat'; value: string | number; label: string; suffix?: string; delaySec?: number}
  | {type: 'code'; code: string; language?: string; highlightLine?: number; delaySec?: number}
  | {type: 'cta'; text: string; url?: string; delaySec?: number}
  | {type: 'image'; src: string; width?: number; height?: number; maxHeight?: number; fullBleed?: boolean; delaySec?: number}
  | {type: 'split'; leftTitle: string; leftItems: string[]; rightTitle: string; rightItems: string[]; delaySec?: number};

export type Keyframe = {
  t: number;
  x?: number;
  y?: number;
  rot?: number;
  scale?: number;
  opacity?: number;
  easing?: 'linear' | 'easeInOut';
};

export type Shape =
  | {type: 'polygon'; points: [number, number][]; fill?: string; stroke?: string; strokeWidth?: number; x?: number; y?: number; rot?: number; scale?: number; opacity?: number; animate?: Keyframe[]}
  | {type: 'rect'; w: number; h: number; rx?: number; fill?: string; stroke?: string; strokeWidth?: number; x?: number; y?: number; rot?: number; scale?: number; opacity?: number; animate?: Keyframe[]}
  | {type: 'circle'; r: number; fill?: string; stroke?: string; strokeWidth?: number; x?: number; y?: number; rot?: number; scale?: number; opacity?: number; animate?: Keyframe[]}
  | {type: 'line'; x1?: number; y1?: number; x2: number; y2: number; stroke?: string; strokeWidth?: number; x?: number; y?: number; rot?: number; scale?: number; opacity?: number; animate?: Keyframe[]}
  | {type: 'text'; text: string; fontSize?: number; fontWeight?: number | string; textAnchor?: 'start' | 'middle' | 'end'; fill?: string; x?: number; y?: number; rot?: number; scale?: number; opacity?: number; animate?: Keyframe[]};

export type MotionSceneProps = {
  bgColor?: string;
  accentColor?: string;
  layout?: 'center' | 'left';
  blocks?: Block[];
  shapes?: Shape[];
  durationSec: number;
};

function evalKeyframes(s: Shape, tSec: number) {
  const base = {x: s.x ?? 0, y: s.y ?? 0, rot: s.rot ?? 0, scale: s.scale ?? 1, opacity: s.opacity ?? 1};
  const kfs = s.animate;
  if (!kfs || kfs.length === 0) return base;
  const sorted = [...kfs].sort((a, b) => a.t - b.t);
  const resolved = sorted.reduce<Array<typeof base & {t: number; easing?: 'linear' | 'easeInOut'}>>((acc, kf) => {
    const prev = acc.length ? acc[acc.length - 1] : base;
    acc.push({
      t: kf.t,
      x: kf.x ?? prev.x,
      y: kf.y ?? prev.y,
      rot: kf.rot ?? prev.rot,
      scale: kf.scale ?? prev.scale,
      opacity: kf.opacity ?? prev.opacity,
      easing: kf.easing,
    });
    return acc;
  }, []);
  if (tSec <= resolved[0].t) return resolved[0];
  const last = resolved[resolved.length - 1];
  if (tSec >= last.t) return last;
  for (let i = 0; i < resolved.length - 1; i++) {
    const a = resolved[i];
    const b = resolved[i + 1];
    if (tSec >= a.t && tSec <= b.t) {
      const raw = (tSec - a.t) / Math.max(1e-6, b.t - a.t);
      const u = b.easing === 'linear' ? raw : raw * raw * (3 - 2 * raw);
      const lerp = (p: number, q: number) => p + (q - p) * u;
      return {
        x: lerp(a.x, b.x),
        y: lerp(a.y, b.y),
        rot: lerp(a.rot, b.rot),
        scale: lerp(a.scale, b.scale),
        opacity: lerp(a.opacity, b.opacity),
      };
    }
  }
  return last;
}

const InlineSvg: React.FC<{src: string; style: React.CSSProperties}> = ({src, style}) => {
  const [markup, setMarkup] = useState<string | null>(null);
  const [handle] = useState(() => delayRender('Loading SVG'));
  const ref = useRef<HTMLDivElement>(null);
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();

  useEffect(() => {
    let cancelled = false;
    fetch(src)
      .then((r) => r.text())
      .then((txt) => {
        if (!cancelled) {
          setMarkup(txt);
          continueRender(handle);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setMarkup('');
          continueRender(handle);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [src, handle]);

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const svgEl = el.querySelector('svg');
    if (svgEl) {
      svgEl.style.width = '100%';
      svgEl.style.height = '100%';
      svgEl.style.maxWidth = '100%';
      svgEl.style.maxHeight = '100%';
    }
    const ms = (frame / fps) * 1000;
    el.getAnimations({subtree: true}).forEach((a) => {
      a.pause();
      a.currentTime = ms;
    });
    void el.getBoundingClientRect();
  }, [frame, fps, markup]);

  return (
    <div
      ref={ref}
      style={{...style, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden'}}
      dangerouslySetInnerHTML={markup ? {__html: markup} : undefined}
    />
  );
};

const Anim: React.FC<{delaySec?: number; children: React.ReactNode}> = ({delaySec = 0, children}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const f = Math.max(0, frame - Math.round(delaySec * fps));
  const p = spring({frame: f, fps, config: {damping: 14}});
  return (
    <div style={{opacity: p, transform: `translateY(${(1 - p) * 32}px)`}}>
      {children}
    </div>
  );
};

export const MotionScene: React.FC<MotionSceneProps> = ({
  bgColor = '#0f121c',
  accentColor = '#6366f1',
  layout = 'center',
  blocks = [],
  shapes = [],
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const tSec = frame / fps;
  const align = layout === 'left' ? 'flex-start' : 'center';
  const textAlign = layout === 'left' ? 'left' : 'center';
  const hasShapes = shapes.length > 0;
  const isSoloImage = blocks.length === 1 && blocks[0]?.type === 'image' && !hasShapes;

  return (
    <AbsoluteFill style={{
      background: bgColor, color: 'white', fontFamily: 'sans-serif',
      justifyContent: hasShapes ? 'flex-start' : 'center',
      alignItems: align, textAlign,
      padding: hasShapes ? '56px 90px' : isSoloImage ? '40px 60px' : '90px 130px',
      gap: hasShapes ? 14 : 26,
    }}>
      {hasShapes ? (
        <svg
          viewBox="0 0 1920 1080"
          style={{position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none'}}
        >
          {shapes.map((s, si) => {
            const st = evalKeyframes(s, tSec);
            const tf = `translate(${st.x}, ${st.y}) rotate(${st.rot}) scale(${st.scale})`;
            if (s.type === 'polygon') {
              const pts = s.points.map(([px, py]) => `${px},${py}`).join(' ');
              return (
                <g key={si} transform={tf} opacity={st.opacity}>
                  <polygon points={pts} fill={s.fill ?? '#38bdf8'} stroke={s.stroke} strokeWidth={s.strokeWidth ?? 0} />
                </g>
              );
            }
            if (s.type === 'rect') {
              return (
                <g key={si} transform={tf} opacity={st.opacity}>
                  <rect x={0} y={0} width={s.w} height={s.h} rx={s.rx ?? 0} fill={s.fill ?? '#38bdf8'} stroke={s.stroke} strokeWidth={s.strokeWidth ?? 0} />
                </g>
              );
            }
            if (s.type === 'circle') {
              return (
                <g key={si} transform={tf} opacity={st.opacity}>
                  <circle cx={0} cy={0} r={s.r} fill={s.fill ?? '#38bdf8'} stroke={s.stroke} strokeWidth={s.strokeWidth ?? 0} />
                </g>
              );
            }
            if (s.type === 'line') {
              return (
                <g key={si} transform={tf} opacity={st.opacity}>
                  <line x1={s.x1 ?? 0} y1={s.y1 ?? 0} x2={s.x2} y2={s.y2} stroke={s.stroke ?? '#e2e8f0'} strokeWidth={s.strokeWidth ?? 4} />
                </g>
              );
            }
            if (s.type === 'text') {
              return (
                <g key={si} transform={tf} opacity={st.opacity}>
                  <text
                    x={0} y={0}
                    fill={s.fill ?? '#ffffff'}
                    fontSize={s.fontSize ?? 44}
                    fontWeight={s.fontWeight ?? 700}
                    textAnchor={s.textAnchor ?? 'middle'}
                    dominantBaseline="central"
                    fontFamily="sans-serif"
                  >{s.text}</text>
                </g>
              );
            }
            return null;
          })}
        </svg>
      ) : null}
      {blocks.map((b, idx) => {
        const delay = b.delaySec ?? idx * 0.25;
        if (b.type === 'badge') {
          return (
            <Anim key={idx} delaySec={delay}>
              <span style={{
                background: accentColor, padding: '10px 24px', borderRadius: 999,
                fontSize: 28, fontWeight: 700, letterSpacing: 1, display: 'inline-block',
              }}>{b.text}</span>
            </Anim>
          );
        }
        if (b.type === 'heading') {
          return (
            <Anim key={idx} delaySec={delay}>
              <div style={{fontSize: 84, fontWeight: 800, lineHeight: 1.1}}>{b.text}</div>
            </Anim>
          );
        }
        if (b.type === 'subtitle') {
          return (
            <Anim key={idx} delaySec={delay}>
              <div style={{fontSize: 40, color: '#b4bed2', maxWidth: 1300}}>{b.text}</div>
            </Anim>
          );
        }
        if (b.type === 'bullets') {
          return (
            <div key={idx} style={{display: 'flex', flexDirection: 'column', gap: 18, marginTop: 10}}>
              {b.items.slice(0, 6).map((item, j) => (
                <Anim key={j} delaySec={delay + j * 0.25}>
                  <div style={{fontSize: 42, display: 'flex', alignItems: 'center', gap: 18}}>
                    <span style={{color: accentColor, fontWeight: 900}}>•</span>
                    <span>{item}</span>
                  </div>
                </Anim>
              ))}
            </div>
          );
        }
        if (b.type === 'stat') {
          const num = typeof b.value === 'number' ? b.value : parseFloat(String(b.value));
          const f = Math.max(0, frame - Math.round(delay * fps));
          const val = !Number.isNaN(num)
            ? Math.round(interpolate(f, [0, fps * 1.2], [0, num], {extrapolateRight: 'clamp'}))
            : b.value;
          return (
            <Anim key={idx} delaySec={delay}>
              <div style={{fontSize: 140, fontWeight: 900, color: accentColor, lineHeight: 1}}>
                {val}{b.suffix || ''}
              </div>
              <div style={{fontSize: 42, color: '#cbd5e1', marginTop: 12}}>{b.label}</div>
            </Anim>
          );
        }
        if (b.type === 'code') {
          const lines = b.code.split('\n').slice(0, 12);
          return (
            <Anim key={idx} delaySec={delay}>
              <div style={{
                background: '#161b2a', border: `2px solid ${accentColor}55`, borderRadius: 20,
                padding: '28px 36px', fontFamily: 'monospace', fontSize: 30, textAlign: 'left', minWidth: 1100,
              }}>
                {b.language ? <div style={{color: accentColor, fontSize: 22, marginBottom: 14}}>{b.language}</div> : null}
                {lines.map((ln, li) => (
                  <div key={li} style={{
                    padding: '4px 12px', borderRadius: 8,
                    background: b.highlightLine === li + 1 ? `${accentColor}33` : 'transparent',
                    color: '#e2e8f0', whiteSpace: 'pre',
                  }}>{ln}</div>
                ))}
              </div>
            </Anim>
          );
        }
        if (b.type === 'split') {
          return (
            <Anim key={idx} delaySec={delay}>
              <div style={{display: 'flex', gap: 48, width: 1560}}>
                {[{t: b.leftTitle, items: b.leftItems, c: '#64748b'}, {t: b.rightTitle, items: b.rightItems, c: accentColor}].map((col, ci) => (
                  <div key={ci} style={{
                    flex: 1, background: '#161b2a', borderRadius: 24, padding: 36,
                    borderTop: `6px solid ${col.c}`, textAlign: 'left',
                  }}>
                    <div style={{fontSize: 42, fontWeight: 700, marginBottom: 20}}>{col.t}</div>
                    {col.items.slice(0, 5).map((it, k) => (
                      <div key={k} style={{fontSize: 32, color: '#cbd5e1', marginBottom: 12}}>• {it}</div>
                    ))}
                  </div>
                ))}
              </div>
            </Anim>
          );
        }
        if (b.type === 'image' && b.src) {
          const big = isSoloImage || b.fullBleed;
          const imgStyle: React.CSSProperties = {
            width: big ? (b.width ?? 1760) : undefined,
            height: big ? (b.maxHeight ?? b.height ?? 940) : undefined,
            maxWidth: b.width ?? (big ? 1760 : 900),
            maxHeight: b.maxHeight ?? b.height ?? (big ? 940 : 520),
            objectFit: 'contain',
            borderRadius: 16,
          };
          return (
            <Anim key={idx} delaySec={delay}>
              {b.src.toLowerCase().endsWith('.svg') ? (
                <InlineSvg src={staticFile(b.src)} style={imgStyle} />
              ) : (
                <Img src={staticFile(b.src)} style={imgStyle} />
              )}
            </Anim>
          );
        }
        if (b.type === 'cta') {
          return (
            <Anim key={idx} delaySec={delay}>
              <div style={{
                background: accentColor, padding: '22px 48px', borderRadius: 18,
                fontSize: 42, fontWeight: 700, display: 'inline-block', marginTop: 12,
              }}>
                {b.text}{b.url ? ` — ${b.url}` : ''}
              </div>
            </Anim>
          );
        }
        return null;
      })}
    </AbsoluteFill>
  );
};
