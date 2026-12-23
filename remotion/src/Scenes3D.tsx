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

export type CustomObj = {
  type: 'box' | 'sphere' | 'cylinder' | 'torus' | 'cone' | 'plane' | 'glb' | 'label';
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: number | [number, number, number];
  color?: string;
  emissive?: string;
  metalness?: number;
  roughness?: number;
  spin?: number;
  bob?: number;
  model?: string;
  screenshot?: string;
  text?: string;
  size?: number;
};

export type CustomPacket = {
  from: [number, number, number];
  to: [number, number, number];
  color?: string;
  speed?: number;
};

export type Custom3DProps = {
  bg?: string;
  title?: string;
  camera?: {from?: [number, number, number]; to?: [number, number, number]};
  objects?: CustomObj[];
  packets?: CustomPacket[];
  durationSec: number;
};

const CustomGlbNode: React.FC<{model: string; color?: string}> = ({model, color}) => {
  const gltf = useGLTF(staticFile(model));
  const cloned = React.useMemo(() => gltf.scene.clone(true), [gltf.scene]);
  useEffect(() => {
    if (!color) return;
    cloned.traverse((obj: any) => {
      if (obj.isMesh && obj.material) {
        obj.material = obj.material.clone();
        obj.material.color = new THREE.Color(color);
      }
    });
  }, [cloned, color]);
  return <primitive object={cloned} />;
};

const Label3D: React.FC<{text: string; color?: string; size?: number; pos: [number, number, number]}> = ({
  text, color = '#ffffff', size = 0.36, pos,
}) => {
  const tex = React.useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 1024;
    canvas.height = 256;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.font = 'bold 84px sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = color;
      ctx.fillText(text, canvas.width / 2, canvas.height / 2);
    }
    const t = new THREE.CanvasTexture(canvas);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }, [text, color]);
  const w = size * 8;
  const h = size * 2;
  return (
    <mesh position={pos}>
      <planeGeometry args={[w, h]} />
      <meshBasicMaterial map={tex} transparent toneMapped={false} />
    </mesh>
  );
};

const CustomItem: React.FC<{obj: CustomObj; t: number}> = ({obj, t}) => {
  const tex = useTexture(obj.screenshot);
  const pos = obj.position ?? [0, 0, 0];
  const rot = obj.rotation ?? [0, 0, 0];
  const sc: [number, number, number] = Array.isArray(obj.scale)
    ? obj.scale
    : [obj.scale ?? 1, obj.scale ?? 1, obj.scale ?? 1];
  const bobY = obj.bob ? Math.sin(t * 2) * obj.bob : 0;
  const spinY = obj.spin ? t * obj.spin : 0;

  if (obj.type === 'label') {
    return <Label3D text={obj.text ?? ''} color={obj.color} size={obj.size} pos={[pos[0], pos[1] + bobY, pos[2]]} />;
  }
  if (obj.type === 'glb' && obj.model) {
    return (
      <group position={[pos[0], pos[1] + bobY, pos[2]]} rotation={[rot[0], rot[1] + spinY, rot[2]]} scale={sc}>
        <Suspense fallback={null}>
          <CustomGlbNode model={obj.model} color={obj.color} />
        </Suspense>
      </group>
    );
  }
  return (
    <mesh position={[pos[0], pos[1] + bobY, pos[2]]} rotation={[rot[0], rot[1] + spinY, rot[2]]} scale={sc}>
      {obj.type === 'sphere' ? <sphereGeometry args={[0.7, 24, 24]} /> : null}
      {obj.type === 'cylinder' ? <cylinderGeometry args={[0.6, 0.6, 1.2, 24]} /> : null}
      {obj.type === 'torus' ? <torusGeometry args={[0.7, 0.22, 16, 48]} /> : null}
      {obj.type === 'cone' ? <coneGeometry args={[0.7, 1.3, 24]} /> : null}
      {obj.type === 'plane' ? <planeGeometry args={[1.8, 1.1]} /> : null}
      {obj.type === 'box' ? <boxGeometry args={[1.2, 1.2, 1.2]} /> : null}
      {tex ? (
        <meshBasicMaterial map={tex} toneMapped={false} />
      ) : (
        <meshStandardMaterial
          color={obj.color ?? '#6366f1'}
          emissive={obj.emissive ?? '#000000'}
          emissiveIntensity={obj.emissive ? 1.2 : 0}
          metalness={obj.metalness ?? 0.45}
          roughness={obj.roughness ?? 0.35}
        />
      )}
    </mesh>
  );
};

export const Custom3D: React.FC<Custom3DProps> = ({
  bg = '#0b1020',
  title,
  camera,
  objects = [],
  packets = [],
}) => {
  const frame = useCurrentFrame();
  const {width, height, fps, durationInFrames} = useVideoConfig();
  const t = frame / fps;
  const progress = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;
  const camFrom = camera?.from ?? [0, 1.5, 7.5];
  const camTo = camera?.to ?? camFrom;
  const camPos: [number, number, number] = [
    interpolate(progress, [0, 1], [camFrom[0], camTo[0]]),
    interpolate(progress, [0, 1], [camFrom[1], camTo[1]]),
    interpolate(progress, [0, 1], [camFrom[2], camTo[2]]),
  ];
  return (
    <AbsoluteFill style={{background: bg}}>
      <ThreeCanvas width={width} height={height} camera={{position: camPos, fov: 42}}>
        <ambientLight intensity={1.1} />
        <directionalLight position={[4, 6, 5]} intensity={2.0} />
        <pointLight position={[-4, 2, 3]} intensity={1.2} color="#38bdf8" />
        {objects.slice(0, 24).map((obj, i) => (
          <CustomItem key={i} obj={obj} t={t} />
        ))}
        {packets.slice(0, 12).map((p, i) => {
          const k = (t * (p.speed ?? 0.7) + i * 0.25) % 1;
          const x = p.from[0] + (p.to[0] - p.from[0]) * k;
          const y = p.from[1] + (p.to[1] - p.from[1]) * k;
          const z = p.from[2] + (p.to[2] - p.from[2]) * k;
          return (
            <mesh key={i} position={[x, y, z]}>
              <sphereGeometry args={[0.14, 16, 16]} />
              <meshStandardMaterial color={p.color ?? '#38bdf8'} emissive={p.color ?? '#38bdf8'} emissiveIntensity={2.4} />
            </mesh>
          );
        })}
      </ThreeCanvas>
      <TitleOverlay title={title} />
    </AbsoluteFill>
  );
};
