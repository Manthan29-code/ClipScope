import React from 'react';
import {AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';

export type Block =
  | {type: 'badge'; text: string; delaySec?: number}
  | {type: 'heading'; text: string; delaySec?: number}
  | {type: 'subtitle'; text: string; delaySec?: number}
  | {type: 'bullets'; items: string[]; delaySec?: number}
  | {type: 'stat'; value: string | number; label: string; suffix?: string; delaySec?: number}
  | {type: 'code'; code: string; language?: string; highlightLine?: number; delaySec?: number}
  | {type: 'cta'; text: string; url?: string; delaySec?: number}
  | {type: 'image'; src: string; width?: number; height?: number; delaySec?: number}
  | {type: 'split'; leftTitle: string; leftItems: string[]; rightTitle: string; rightItems: string[]; delaySec?: number};

export type MotionSceneProps = {
  bgColor?: string;
  accentColor?: string;
  layout?: 'center' | 'left';
  blocks?: Block[];
  durationSec: number;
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
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const align = layout === 'left' ? 'flex-start' : 'center';
  const textAlign = layout === 'left' ? 'left' : 'center';

  return (
    <AbsoluteFill style={{
      background: bgColor, color: 'white', fontFamily: 'sans-serif',
      justifyContent: 'center', alignItems: align, textAlign, padding: '90px 130px', gap: 26,
    }}>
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
          return (
            <Anim key={idx} delaySec={delay}>
              <Img
                src={staticFile(b.src)}
                style={{
                  maxWidth: b.width ?? 900,
                  maxHeight: b.height ?? 520,
                  objectFit: 'contain',
                  borderRadius: 16,
                }}
              />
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
