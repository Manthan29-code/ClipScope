import React from 'react';
import {Composition} from 'remotion';
import {Card, Props} from './Card';
import {FloatingScreen, PhoneRotate, ShowcaseProps} from './Showcase';
import {MotionScene, MotionSceneProps} from './MotionScene';
import {BulletList, CallToAction, CodeBlock, SplitCompare, StatCounter} from './Presets';
import {
  Custom3D,
  Custom3DProps,
  FloatingCards3D,
  FloatingCardsProps,
  GlbProps,
  GlbShowcase,
  LaptopProps,
  LaptopShowcase,
  ServerRack3D,
  ServerRackProps,
} from './Scenes3D';

const PRESETS = [
  ['BulletList', BulletList, {title: 'Key Features', items: ['Fast', 'Local', 'Secure'], durationSec: 4}],
  ['StatCounter', StatCounter, {value: 100, suffix: '%', label: 'Local Processing', durationSec: 3}],
  ['SplitCompare', SplitCompare, {title: 'Before vs After', leftTitle: 'Before', leftItems: ['Manual'], rightTitle: 'After', rightItems: ['Automated'], durationSec: 4}],
  ['CodeBlock', CodeBlock, {title: 'Quick Start', code: 'uv run python server.py', language: 'powershell', durationSec: 4}],
  ['CallToAction', CallToAction, {title: 'Try ClipScope', buttonText: 'Get Started', durationSec: 3}],
] as const;

export const Root: React.FC = () => (
  <>
    {['Intro', 'Outro', 'FeatureCard'].map((id) => (
      <Composition
        key={id} id={id} component={Card}
        width={1920} height={1080} fps={30} durationInFrames={90}
        defaultProps={{title: 'Title', subtitle: '', durationSec: 3} as Props}
        calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
      />
    ))}
    {([['PhoneRotate', PhoneRotate], ['FloatingScreen', FloatingScreen]] as const).map(([id, Component]) => (
      <Composition
        key={id} id={id} component={Component}
        width={1920} height={1080} fps={30} durationInFrames={150}
        defaultProps={{screenshot: '', durationSec: 5} as ShowcaseProps}
        calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
      />
    ))}
    {PRESETS.map(([id, Component, defaults]) => (
      <Composition
        key={id} id={id} component={Component as React.FC<any>}
        width={1920} height={1080} fps={30} durationInFrames={120}
        defaultProps={defaults as any}
        calculateMetadata={({props}) => ({durationInFrames: Math.round(Number(props.durationSec ?? 4) * 30)})}
      />
    ))}
    <Composition
      id="MotionScene" component={MotionScene}
      width={1920} height={1080} fps={30} durationInFrames={120}
      defaultProps={{blocks: [{type: 'heading', text: 'Motion Scene'}], durationSec: 4} as MotionSceneProps}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
    />
    <Composition
      id="GlbShowcase" component={GlbShowcase}
      width={1920} height={1080} fps={30} durationInFrames={150}
      defaultProps={{model: '', title: '', durationSec: 5} as GlbProps}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
    />
    <Composition
      id="LaptopShowcase" component={LaptopShowcase}
      width={1920} height={1080} fps={30} durationInFrames={150}
      defaultProps={{screenshot: '', title: '', durationSec: 5} as LaptopProps}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
    />
    <Composition
      id="ServerRack3D" component={ServerRack3D}
      width={1920} height={1080} fps={30} durationInFrames={150}
      defaultProps={{nodes: 4, title: '', durationSec: 5} as ServerRackProps}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
    />
    <Composition
      id="FloatingCards3D" component={FloatingCards3D}
      width={1920} height={1080} fps={30} durationInFrames={150}
      defaultProps={{screenshots: [], title: '', durationSec: 5} as FloatingCardsProps}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
    />
    <Composition
      id="Custom3D" component={Custom3D}
      width={1920} height={1080} fps={30} durationInFrames={150}
      defaultProps={{objects: [], packets: [], title: '', durationSec: 5} as Custom3DProps}
      calculateMetadata={({props}) => ({durationInFrames: Math.round(props.durationSec * 30)})}
    />
  </>
);
