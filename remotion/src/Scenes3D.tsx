import React, {Suspense, useEffect, useState} from 'react';
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {ThreeCanvas} from '@remotion/three';
import {useGLTF} from '@react-three/drei';
import * as THREE from 'three';

const useTexture = (name?: string) => {
  const [tex, setTex] = useState<THREE.Texture | null>(null);
  const [handle] = useState(() => delayRender('Loading 3D texture'));
  useEffect(() => {
    if (!name) {
      continueRender(handle);
      return;
    }
    new THREE.TextureLoader().load(
      staticFile(name),
      (t) => {
        t.colorSpace = THREE.SRGBColorSpace;
        setTex(t);
        continueRender(handle);
      },
      undefined,
      () => continueRender(handle),
    );
  }, [name, handle]);
  return tex;
};

const TitleOverlay: React.FC<{title?: string}> = ({title}) =>
  title ? (
    <div style={{
      position: 'absolute', bottom: 56, left: 80, right: 80, textAlign: 'center',
      color: 'white', fontFamily: 'sans-serif', fontSize: 48, fontWeight: 700,
      textShadow: '0 4px 24px rgba(0,0,0,0.7)', pointerEvents: 'none',
    }}>
      {title}
    </div>
  ) : null;

export type GlbProps = {model: string; title?: string; bg?: string; rotation?: boolean; durationSec: number};

const GlbModel: React.FC<{file: string; rotY: number}> = ({file, rotY}) => {
  const gltf = useGLTF(staticFile(file));
  return <primitive object={gltf.scene} rotation={[0, rotY, 0]} />;
};

export const GlbShowcase: React.FC<GlbProps> = ({model, title, bg = '#0b1020', rotation = true}) => {
  const frame = useCurrentFrame();
  const {width, height, durationInFrames} = useVideoConfig();
  const rotY = rotation ? interpolate(frame, [0, durationInFrames - 1], [-0.8, 0.8]) : 0;
  return (
    <AbsoluteFill style={{background: bg}}>
      <ThreeCanvas width={width} height={height} camera={{position: [0, 1.2, 5.5], fov: 40}}>
        <ambientLight intensity={1.1} />
        <directionalLight position={[4, 6, 5]} intensity={2.2} />
        <directionalLight position={[-4, 2, -3]} intensity={1.0} color="#6366f1" />
        <Suspense fallback={null}>
          {model ? <GlbModel file={model} rotY={rotY} /> : null}
        </Suspense>
      </ThreeCanvas>
      <TitleOverlay title={title} />
    </AbsoluteFill>
  );
};

export type LaptopProps = {screenshot?: string; title?: string; bg?: string; durationSec: number};

export const LaptopShowcase: React.FC<LaptopProps> = ({screenshot, title, bg = '#0b1020'}) => {
  const frame = useCurrentFrame();
  const {width, height, fps, durationInFrames} = useVideoConfig();
  const tex = useTexture(screenshot);
  const enter = spring({frame, fps, config: {damping: 16}});
  const rotY = interpolate(frame, [0, durationInFrames - 1], [-0.38, 0.38]);
  const zoom = interpolate(frame, [0, durationInFrames - 1], [8.2, 6.8]);
  return (
    <AbsoluteFill style={{background: `radial-gradient(circle at 50% 40%, #1e1b4b, ${bg})`}}>
      <ThreeCanvas width={width} height={height} camera={{position: [0, 1.1, zoom], fov: 38}}>
        <ambientLight intensity={1.2} />
        <directionalLight position={[4, 6, 5]} intensity={2.1} />
        <group rotation={[0.18, rotY, 0]} position={[0, (enter - 1) * 2.5 - 0.3, 0]}>
          <mesh position={[0, -0.05, 0.7]}>
            <boxGeometry args={[4.4, 0.14, 2.9]} />
            <meshStandardMaterial color="#1f2937" metalness={0.7} roughness={0.3} />
          </mesh>
          <mesh position={[0, 0.03, 0.45]}>
            <boxGeometry args={[3.7, 0.02, 1.4]} />
            <meshStandardMaterial color="#0f172a" roughness={0.6} />
          </mesh>
          <group position={[0, 1.25, -0.72]} rotation={[-0.22, 0, 0]}>
            <mesh>
              <boxGeometry args={[4.4, 2.75, 0.12]} />
              <meshStandardMaterial color="#111827" metalness={0.7} roughness={0.25} />
            </mesh>
            {tex ? (
              <mesh position={[0, 0, 0.065]}>
                <planeGeometry args={[4.15, 2.5]} />
                <meshBasicMaterial map={tex} toneMapped={false} />
              </mesh>
            ) : (
              <mesh position={[0, 0, 0.065]}>
                <planeGeometry args={[4.15, 2.5]} />
                <meshStandardMaterial color="#312e81" emissive="#4f46e5" emissiveIntensity={0.4} />
              </mesh>
            )}
          </group>
        </group>
      </ThreeCanvas>
      <TitleOverlay title={title} />
    </AbsoluteFill>
  );
};

export type ServerRackProps = {nodes?: number; title?: string; bg?: string; durationSec: number};

export const ServerRack3D: React.FC<ServerRackProps> = ({nodes = 4, title, bg = '#070b18'}) => {
  const frame = useCurrentFrame();
  const {width, height, fps, durationInFrames} = useVideoConfig();
  const count = Math.min(6, Math.max(2, nodes));
  const rotY = interpolate(frame, [0, durationInFrames - 1], [-0.45, 0.45]);
  const t = frame / fps;
  const packets = [0, 0.33, 0.66];
  return (
    <AbsoluteFill style={{background: `radial-gradient(circle at 50% 45%, #172554, ${bg})`}}>
      <ThreeCanvas width={width} height={height} camera={{position: [0, 0.5, 8.2], fov: 40}}>
        <ambientLight intensity={1.0} />
        <directionalLight position={[4, 5, 6]} intensity={2.2} />
        <pointLight position={[-3, 2, 4]} intensity={1.5} color="#38bdf8" />
        <group rotation={[0.14, rotY, 0]}>
          {Array.from({length: count}).map((_, i) => {
            const y = (i - (count - 1) / 2) * 0.95;
            const pulse = 0.5 + 0.5 * Math.sin(t * 4 + i);
            return (
              <group key={i} position={[0, y, 0]}>
                <mesh>
                  <boxGeometry args={[3.4, 0.62, 2.2]} />
                  <meshStandardMaterial color="#111827" metalness={0.65} roughness={0.3} />
                </mesh>
                <mesh position={[-1.2, 0, 1.12]}>
                  <boxGeometry args={[0.35, 0.14, 0.04]} />
                  <meshStandardMaterial color="#22d3ee" emissive="#22d3ee" emissiveIntensity={1.2 + pulse} />
                </mesh>
                <mesh position={[0.4, 0, 1.12]}>
                  <boxGeometry args={[1.8, 0.1, 0.04]} />
                  <meshStandardMaterial color="#6366f1" emissive="#6366f1" emissiveIntensity={0.6 + pulse * 0.8} />
                </mesh>
              </group>
            );
          })}
          {packets.map((offset, idx) => {
            const progress = ((t * 0.7 + offset) % 1) * 2 - 1;
            const y = progress * ((count - 1) * 0.55);
            return (
              <mesh key={idx} position={[idx === 1 ? -2.1 : 2.1, y, 0.4]}>
                <sphereGeometry args={[0.16, 16, 16]} />
                <meshStandardMaterial color="#38bdf8" emissive="#38bdf8" emissiveIntensity={2.5} />
              </mesh>
            );
          })}
        </group>
      </ThreeCanvas>
      <TitleOverlay title={title} />
    </AbsoluteFill>
  );
};

export type FloatingCardsProps = {screenshots?: string[]; title?: string; bg?: string; durationSec: number};

const CardPlane: React.FC<{shot: string; x: number; z: number; ry: number}> = ({shot, x, z, ry}) => {
  const tex = useTexture(shot);
  return (
    <group position={[x, 0, z]} rotation={[0, ry, 0]}>
      <mesh>
        <boxGeometry args={[3.35, 2.05, 0.06]} />
        <meshStandardMaterial color="#1e293b" metalness={0.5} roughness={0.3} />
      </mesh>
      {tex ? (
        <mesh position={[0, 0, 0.04]}>
          <planeGeometry args={[3.15, 1.85]} />
          <meshBasicMaterial map={tex} toneMapped={false} />
        </mesh>
      ) : null}
    </group>
  );
};

export const FloatingCards3D: React.FC<FloatingCardsProps> = ({screenshots = [], title, bg = '#090d1a'}) => {
  const frame = useCurrentFrame();
  const {width, height, durationInFrames} = useVideoConfig();
  const items = screenshots.slice(0, 4);
  const count = Math.max(2, items.length);
  const span = (count - 1) * 3.8;
  const camX = interpolate(frame, [0, durationInFrames - 1], [-span / 2, span / 2]);
  return (
    <AbsoluteFill style={{background: `linear-gradient(135deg, ${bg}, #1e1b4b)`}}>
      <ThreeCanvas width={width} height={height} camera={{position: [camX, 0.3, 6.2], fov: 42}}>
        <ambientLight intensity={1.2} />
        <directionalLight position={[4, 5, 5]} intensity={1.8} />
        {items.length > 0
          ? items.map((s, i) => {
              const x = (i - (items.length - 1) / 2) * 3.8;
              const z = i % 2 === 0 ? 0 : -0.6;
              return <CardPlane key={i} shot={s} x={x} z={z} ry={i % 2 === 0 ? 0.12 : -0.12} />;
            })
          : [0, 1, 2].map((i) => (
              <mesh key={i} position={[(i - 1) * 3.6, 0, i === 1 ? 0.3 : -0.4]}>
                <boxGeometry args={[3.1, 1.9, 0.08]} />
                <meshStandardMaterial color="#312e81" emissive="#4f46e5" emissiveIntensity={0.35} />
              </mesh>
            ))}
      </ThreeCanvas>
      <TitleOverlay title={title} />
    </AbsoluteFill>
  );
};
