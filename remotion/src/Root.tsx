import React from 'react';
import {Composition} from 'remotion';
import {Card, Props} from './Card';
import {FloatingScreen, PhoneRotate, ShowcaseProps} from './Showcase';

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
  </>
);
