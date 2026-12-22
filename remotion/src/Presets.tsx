import React from 'react';
import {MotionScene} from './MotionScene';

type Base = {bgColor?: string; accentColor?: string; durationSec: number};

export const BulletList: React.FC<Base & {title: string; items: string[]; badge?: string}> = ({
  title, items, badge, ...rest
}) => (
  <MotionScene {...rest} layout="left" blocks={[
    ...(badge ? [{type: 'badge' as const, text: badge}] : []),
    {type: 'heading', text: title},
    {type: 'bullets', items},
  ]} />
);

export const StatCounter: React.FC<Base & {value: string | number; label: string; suffix?: string}> = ({
  value, label, suffix, ...rest
}) => (
  <MotionScene {...rest} layout="center" blocks={[{type: 'stat', value, label, suffix}]} />
);

export const SplitCompare: React.FC<Base & {
  title: string; leftTitle: string; leftItems: string[]; rightTitle: string; rightItems: string[];
}> = ({title, leftTitle, leftItems, rightTitle, rightItems, ...rest}) => (
  <MotionScene {...rest} layout="center" blocks={[
    {type: 'heading', text: title},
    {type: 'split', leftTitle, leftItems, rightTitle, rightItems},
  ]} />
);

export const CodeBlock: React.FC<Base & {
  title: string; code: string; language?: string; highlightLine?: number;
}> = ({title, code, language, highlightLine, ...rest}) => (
  <MotionScene {...rest} layout="left" blocks={[
    {type: 'heading', text: title},
    {type: 'code', code, language, highlightLine},
  ]} />
);

export const CallToAction: React.FC<Base & {
  title: string; subtitle?: string; badge?: string; buttonText: string; url?: string;
}> = ({title, subtitle, badge, buttonText, url, ...rest}) => (
  <MotionScene {...rest} layout="center" blocks={[
    ...(badge ? [{type: 'badge' as const, text: badge}] : []),
    {type: 'heading', text: title},
    ...(subtitle ? [{type: 'subtitle' as const, text: subtitle}] : []),
    {type: 'cta', text: buttonText, url},
  ]} />
);
