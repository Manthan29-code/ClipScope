import React, {useEffect, useState} from 'react';
import {AbsoluteFill, continueRender, delayRender, interpolate, spring, staticFile,
  useCurrentFrame, useVideoConfig} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import * as THREE from 'three';

export type ShowcaseProps = {screenshot: string; durationSec: number};

const useShot = (name: string) => {
  const [texture, setTexture] = useState<THREE.Texture | null>(null);
  const [handle] = useState(() => delayRender('Loading screenshot'));
  useEffect(() => {
    if (!name) {
      continueRender(handle);
      return;
    }
    new THREE.TextureLoader().load(staticFile(name), (t) => {
      t.colorSpace = THREE.SRGBColorSpace;
      setTexture(t);
      continueRender(handle);
    });
  }, [name, handle]);
  return texture;
};

const Scene3D: React.FC<ShowcaseProps & {phone: boolean}> = ({screenshot, phone}) => {
  const frame = useCurrentFrame();
  const {width, height, fps, durationInFrames} = useVideoConfig();
  const texture = useShot(screenshot);
  const enter = spring({frame, fps, config: {damping: 16}});
  const turn = interpolate(frame, [0, durationInFrames - 1], [-0.6, 0.6]);
  const image = texture?.image as {width: number; height: number} | undefined;
  const aspect = image ? image.width / image.height : phone ? 9 / 19.5 : 16 / 9;
  // fit the screenshot without stretching it
  const maxW = phone ? 2.2 : 6.4;
  const maxH = phone ? 4.6 : 3.6;
  const w = Math.min(maxW, maxH * aspect);
  const h = w / aspect;
  const bob = phone ? 0 : Math.sin((frame / fps) * 2) * 0.12;
  return (
    <AbsoluteFill style={{background: 'linear-gradient(135deg, #0f121c, #2b2660)'}}>
      <ThreeCanvas width={width} height={height} camera={{position: [0, 0, 8], fov: 40}}>
        <ambientLight intensity={1.2} />
        <directionalLight position={[3, 4, 5]} intensity={2} />
        <group rotation={[phone ? 0 : 0.08, turn, 0]} position={[0, (enter - 1) * 3 + bob, 0]}>
          <mesh>
            <boxGeometry args={[w + 0.18, h + 0.18, phone ? 0.22 : 0.06]} />
            <meshStandardMaterial color="#1b1e27" metalness={0.6} roughness={0.35} />
          </mesh>
          {texture ? (
            <mesh position={[0, 0, (phone ? 0.11 : 0.03) + 0.002]}>
              <planeGeometry args={[w, h]} />
              <meshBasicMaterial map={texture} toneMapped={false} />
            </mesh>
          ) : null}
        </group>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};

export const PhoneRotate: React.FC<ShowcaseProps> = (p) => <Scene3D {...p} phone />;
export const FloatingScreen: React.FC<ShowcaseProps> = (p) => <Scene3D {...p} phone={false} />;
