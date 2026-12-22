import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

export type Props = {title: string; subtitle: string; durationSec: number};

export const Card: React.FC<Props> = ({title, subtitle}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const rise = spring({frame, fps, config: {damping: 14}});
  const fade = interpolate(frame, [10, 25], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{background: '#0f121c', color: 'white', fontFamily: 'sans-serif',
      justifyContent: 'center', alignItems: 'center', textAlign: 'center', padding: 120}}>
      <div style={{fontSize: 100, fontWeight: 700, transform: `translateY(${(1 - rise) * 80}px)`, opacity: rise}}>
        {title}
      </div>
      <div style={{fontSize: 44, marginTop: 30, color: '#b4bed2', opacity: fade}}>{subtitle}</div>
    </AbsoluteFill>
  );
};
