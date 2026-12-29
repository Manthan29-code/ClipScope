import React, {Suspense, useEffect, useMemo, useState} from 'react';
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

const DRACO_PATH = staticFile('draco/');

const _origWarn = console.warn;
console.warn = (...args: any[]) => {
  if (typeof args[0] === 'string' && args[0].includes('THREE.Clock: This module has been deprecated')) return;
  _origWarn(...args);
};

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
      position: 'absolute', top: 44, left: 80, right: 80, textAlign: 'center',
      color: '#f8fafc', fontFamily: 'sans-serif', fontSize: 48, fontWeight: 700,
      textShadow: '0 4px 24px rgba(0,0,0,0.85)', pointerEvents: 'none',
    }}>
      {title}
    </div>
  ) : null;

export type RoadProps = {
  enabled?: boolean;
  speed?: number;
  y?: number;
  axis?: 'x' | 'z';
  color?: string;
  dashColor?: string;
};

const ScrollingRoad: React.FC<{road?: RoadProps; t: number}> = ({road, t}) => {
  if (!road?.enabled) return null;
  const speed = road.speed ?? 6;
  const y = road.y ?? -0.6;
  const axis = road.axis ?? 'z';
  const color = road.color ?? '#1e293b';
  const dashColor = road.dashColor ?? '#f8fafc';
  const spacing = 2.5;
  const offset = (((t * speed) % spacing) + spacing) % spacing;

  return (
    <group position={[0, y, 0]} rotation={[0, axis === 'x' ? Math.PI / 2 : 0, 0]}>
      <mesh position={[0, -0.05, 0]}>
        <boxGeometry args={[4.8, 0.1, 44]} />
        <meshStandardMaterial color={color} roughness={0.85} metalness={0.1} />
      </mesh>
      {Array.from({length: 18}).map((_, i) => {
        const z = -22 + i * spacing - offset;
        return (
          <mesh key={i} position={[0, 0.01, z]}>
            <boxGeometry args={[0.18, 0.02, 1.1]} />
            <meshBasicMaterial color={dashColor} />
          </mesh>
        );
      })}
    </group>
  );
};

export type AnimateMeshSpec = {axis: 'x' | 'y' | 'z'; speed: number};
export type ExplodeSpec = {amount?: number; startSec?: number; endSec?: number};

export type GlbProps = {
  model: string;
  title?: string;
  bg?: string;
  rotation?: boolean;
  animateMeshes?: Record<string, AnimateMeshSpec>;
  playAnimation?: string | number | boolean;
  explode?: boolean | ExplodeSpec;
  road?: RoadProps;
  durationSec: number;
};

function matchPattern(name: string, pattern: string): boolean {
  if (pattern === name) return true;
  if (!pattern.includes('*')) return false;
  const re = new RegExp('^' + pattern.split('*').map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*') + '$');
  return re.test(name);
}

const GlbModel: React.FC<{
  file: string;
  rotY: number;
  t: number;
  animateMeshes?: Record<string, AnimateMeshSpec>;
  playAnimation?: string | number | boolean;
  explode?: boolean | ExplodeSpec;
  durationSec: number;
}> = ({file, rotY, t, animateMeshes, playAnimation = true, explode, durationSec}) => {
  const gltf = useGLTF(staticFile(file), DRACO_PATH);
  const cloned = useMemo(() => gltf.scene.clone(true), [gltf.scene]);

  const explodeEntries = useMemo(() => {
    if (!explode) return [];
    cloned.updateMatrixWorld(true);
    const modelBox = new THREE.Box3().setFromObject(cloned);
    const modelCenter = modelBox.getCenter(new THREE.Vector3());
    const entries: Array<{obj: THREE.Object3D; basePos: THREE.Vector3; dir: THREE.Vector3}> = [];
    cloned.traverse((obj: any) => {
      if (!obj.isMesh) return;
      const meshBox = new THREE.Box3().setFromObject(obj);
      const meshCenter = meshBox.getCenter(new THREE.Vector3());
      const worldDir = meshCenter.sub(modelCenter);
      if (worldDir.lengthSq() < 1e-6) worldDir.set(0, 1, 0);
      else worldDir.normalize();
      if (obj.parent) {
        const invRot = new THREE.Quaternion();
        obj.parent.getWorldQuaternion(invRot).invert();
        worldDir.applyQuaternion(invRot);
      }
      entries.push({obj, basePos: obj.position.clone(), dir: worldDir});
    });
    return entries;
  }, [cloned, explode]);

  if (explode && explodeEntries.length > 0) {
    const spec = typeof explode === 'object' ? explode : {};
    const amount = spec.amount ?? 1.2;
    const startSec = spec.startSec ?? 0.5;
    const endSec = spec.endSec ?? Math.max(startSec + 0.5, durationSec * 0.75);
    const raw = Math.min(1, Math.max(0, (t - startSec) / Math.max(1e-6, endSec - startSec)));
    const u = raw * raw * (3 - 2 * raw);
    for (const e of explodeEntries) {
      e.obj.position.copy(e.basePos).addScaledVector(e.dir, amount * u);
    }
  }

  const mixerInfo = useMemo(() => {
    const anims = gltf.animations || [];
    if (playAnimation === false || anims.length === 0) return null;
    let clip = anims[0];
    if (typeof playAnimation === 'string') {
      clip = anims.find((a) => a.name === playAnimation) ?? anims[0];
    } else if (typeof playAnimation === 'number') {
      clip = anims[playAnimation] ?? anims[0];
    }
    const mixer = new THREE.AnimationMixer(cloned);
    mixer.clipAction(clip).play();
    return {mixer, duration: clip.duration || 1};
  }, [cloned, gltf.animations, playAnimation]);

  if (mixerInfo) {
    mixerInfo.mixer.setTime(t % mixerInfo.duration);
  }

  if (animateMeshes) {
    const entries = Object.entries(animateMeshes);
    cloned.traverse((obj: any) => {
      if (!obj.name) return;
      for (const [pattern, spec] of entries) {
        if (matchPattern(obj.name, pattern)) {
          obj.rotation[spec.axis || 'x'] = t * (spec.speed ?? 0);
        }
      }
    });
  }

  return <primitive object={cloned} rotation={[0, rotY, 0]} />;
};

export const GlbShowcase: React.FC<GlbProps> = ({
  model,
  title,
  bg = '#0b1020',
  rotation = true,
  animateMeshes,
  playAnimation = true,
  explode,
  road,
  durationSec,
}) => {
  const frame = useCurrentFrame();
  const {width, height, fps, durationInFrames} = useVideoConfig();
  const t = frame / fps;
  const rotY = rotation ? interpolate(frame, [0, durationInFrames - 1], [-0.8, 0.8]) : 0;
  return (
    <AbsoluteFill style={{background: bg}}>
      <ThreeCanvas width={width} height={height} camera={{position: [0, 1.2, 5.5], fov: 40}}>
        <ambientLight intensity={1.1} />
        <directionalLight position={[4, 6, 5]} intensity={2.2} />
        <directionalLight position={[-4, 2, -3]} intensity={1.0} color="#6366f1" />
        <ScrollingRoad road={road} t={t} />
        <Suspense fallback={null}>
          {model ? (
            <GlbModel
              file={model}
              rotY={rotY}
              t={t}
              animateMeshes={animateMeshes}
              playAnimation={playAnimation}
              explode={explode}
              durationSec={durationSec || durationInFrames / fps}
            />
          ) : null}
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

export type BobSpec = number | {axis?: 'x' | 'y' | 'z'; amp?: number; freq?: number};

export type Keyframe3D = {
  t: number;
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: number | [number, number, number];
  opacity?: number;
  easing?: 'linear' | 'easeInOut';
};

export type CustomObj = {
  type: 'box' | 'sphere' | 'cylinder' | 'torus' | 'cone' | 'plane' | 'glb' | 'label';
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: number | [number, number, number];
  opacity?: number;
  color?: string;
  emissive?: string;
  metalness?: number;
  roughness?: number;
  spin?: number | [number, number, number];
  move?: [number, number, number];
  bob?: BobSpec;
  animate?: Keyframe3D[];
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
  autoFit?: boolean;
  road?: RoadProps;
  objects?: CustomObj[];
  packets?: CustomPacket[];
  durationSec: number;
};

const CustomGlbNode: React.FC<{model: string; color?: string}> = ({model, color}) => {
  const gltf = useGLTF(staticFile(model), DRACO_PATH);
  const cloned = useMemo(() => gltf.scene.clone(true), [gltf.scene]);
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

const toVec3 = (v?: number | [number, number, number], def = 1): [number, number, number] =>
  Array.isArray(v) ? v : [v ?? def, v ?? def, v ?? def];

function evalKeyframes3D(obj: CustomObj, tSec: number) {
  const base = {
    position: obj.position ?? ([0, 0, 0] as [number, number, number]),
    rotation: obj.rotation ?? ([0, 0, 0] as [number, number, number]),
    scale: toVec3(obj.scale, 1),
    opacity: obj.opacity ?? 1,
  };
  const kfs = obj.animate;
  if (!Array.isArray(kfs) || kfs.length === 0) return base;
  const sorted = [...kfs].sort((a, b) => a.t - b.t);
  const resolved = sorted.reduce<Array<typeof base & {t: number; easing?: 'linear' | 'easeInOut'}>>((acc, kf) => {
    const prev = acc.length ? acc[acc.length - 1] : base;
    acc.push({
      t: kf.t,
      position: kf.position ?? prev.position,
      rotation: kf.rotation ?? prev.rotation,
      scale: kf.scale !== undefined ? toVec3(kf.scale, 1) : prev.scale,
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
      const lerp3 = (p: [number, number, number], q: [number, number, number]): [number, number, number] => [
        lerp(p[0], q[0]), lerp(p[1], q[1]), lerp(p[2], q[2]),
      ];
      return {
        position: lerp3(a.position, b.position),
        rotation: lerp3(a.rotation, b.rotation),
        scale: lerp3(a.scale, b.scale),
        opacity: lerp(a.opacity, b.opacity),
      };
    }
  }
  return last;
}

const Label3D: React.FC<{text: string; color?: string; size?: number; pos: [number, number, number]; opacity?: number}> = ({
  text, color = '#ffffff', size = 0.36, pos, opacity = 1,
}) => {
  const tex = useMemo(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 1024;
    canvas.height = 256;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.font = 'bold 80px sans-serif';
      const tw = Math.min(canvas.width - 80, ctx.measureText(text).width);
      const pw = Math.max(220, tw + 96);
      const ph = 140;
      const px = (canvas.width - pw) / 2;
      const py = (canvas.height - ph) / 2;
      ctx.fillStyle = 'rgba(15, 23, 42, 0.80)';
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.38)';
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.roundRect(px, py, pw, ph, 36);
      ctx.fill();
      ctx.stroke();
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillStyle = color;
      ctx.fillText(text, canvas.width / 2, canvas.height / 2, canvas.width - 96);
    }
    const t = new THREE.CanvasTexture(canvas);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }, [text, color]);
  return (
    <sprite position={pos} scale={[size * 8, size * 2, 1]}>
      <spriteMaterial map={tex} transparent opacity={opacity} toneMapped={false} depthTest={false} />
    </sprite>
  );
};

const CustomItem: React.FC<{obj: CustomObj; t: number}> = ({obj, t}) => {
  const tex = useTexture(obj.screenshot);
  const kf = evalKeyframes3D(obj, t);
  const basePos = kf.position;
  const move = obj.move ?? [0, 0, 0];
  const rot = kf.rotation;
  const sc = kf.scale;
  const opacity = kf.opacity;

  const bobVec: [number, number, number] = [0, 0, 0];
  if (typeof obj.bob === 'number') {
    bobVec[1] = Math.sin(t * 2) * obj.bob;
  } else if (obj.bob) {
    const idx = obj.bob.axis === 'x' ? 0 : obj.bob.axis === 'z' ? 2 : 1;
    bobVec[idx] = Math.sin(t * (obj.bob.freq ?? 4)) * (obj.bob.amp ?? 0.08);
  }

  const pos: [number, number, number] = [
    basePos[0] + move[0] * t + bobVec[0],
    basePos[1] + move[1] * t + bobVec[1],
    basePos[2] + move[2] * t + bobVec[2],
  ];

  const spinVec: [number, number, number] = Array.isArray(obj.spin)
    ? [obj.spin[0] * t, obj.spin[1] * t, obj.spin[2] * t]
    : [0, (obj.spin ?? 0) * t, 0];

  if (opacity <= 0.001) return null;
  if (obj.type === 'label') {
    return <Label3D text={obj.text ?? ''} color={obj.color} size={obj.size} pos={pos} opacity={opacity} />;
  }
  if (obj.type === 'glb' && obj.model) {
    return (
      <group position={pos} rotation={rot} scale={sc}>
        <group rotation={spinVec}>
          <Suspense fallback={null}>
            <CustomGlbNode model={obj.model} color={obj.color} />
          </Suspense>
        </group>
      </group>
    );
  }
  return (
    <group position={pos} rotation={rot} scale={sc}>
      <mesh rotation={spinVec}>
        {obj.type === 'sphere' ? <sphereGeometry args={[0.7, 24, 24]} /> : null}
        {obj.type === 'cylinder' ? <cylinderGeometry args={[0.6, 0.6, 1.2, 24]} /> : null}
        {obj.type === 'torus' ? <torusGeometry args={[0.7, 0.22, 16, 48]} /> : null}
        {obj.type === 'cone' ? <coneGeometry args={[0.7, 1.3, 24]} /> : null}
        {obj.type === 'plane' ? <planeGeometry args={[1.8, 1.1]} /> : null}
        {obj.type === 'box' ? <boxGeometry args={[1.2, 1.2, 1.2]} /> : null}
        {tex ? (
          <meshBasicMaterial map={tex} transparent={opacity < 1} opacity={opacity} toneMapped={false} />
        ) : (
          <meshStandardMaterial
            color={obj.color ?? '#6366f1'}
            emissive={obj.emissive ?? '#000000'}
            emissiveIntensity={obj.emissive ? 1.2 : 0}
            metalness={obj.metalness ?? 0.45}
            roughness={obj.roughness ?? 0.35}
            transparent={opacity < 1}
            opacity={opacity}
          />
        )}
      </mesh>
    </group>
  );
};

function computeAutoFitCamera(
  objects: CustomObj[],
  packets: CustomPacket[],
  durationSec: number,
  camera?: {from?: [number, number, number]; to?: [number, number, number]},
  autoFit?: boolean,
): {from: [number, number, number]; to: [number, number, number]} {
  const shouldFit = autoFit ?? !camera;
  const defFrom: [number, number, number] = camera?.from ?? [0, 1.5, 7.5];
  const defTo: [number, number, number] = camera?.to ?? defFrom;
  if (!shouldFit || (objects.length === 0 && packets.length === 0)) {
    return {from: defFrom, to: defTo};
  }
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity, maxZ = -Infinity;
  const expand = (x: number, y: number, z: number, rx: number, ry: number, rz: number) => {
    minX = Math.min(minX, x - rx); maxX = Math.max(maxX, x + rx);
    minY = Math.min(minY, y - ry); maxY = Math.max(maxY, y + ry);
    maxZ = Math.max(maxZ, z + rz);
  };
  const halfExtent = (o: CustomObj): [number, number, number] => {
    const sc = toVec3(o.scale, 1);
    if (o.type === 'label') {
      const sz = o.size ?? 0.36;
      return [sz * 4 * sc[0], sz * 1 * sc[1], 0.1 * sc[2]];
    }
    return [0.9 * sc[0], 0.9 * sc[1], 0.9 * sc[2]];
  };
  const times = [0, durationSec * 0.5, durationSec];
  for (const o of objects.slice(0, 24)) {
    const [rx, ry, rz] = halfExtent(o);
    const kfs = Array.isArray(o.animate) && o.animate.length ? o.animate : [{}];
    for (const t of times) {
      const kf = evalKeyframes3D(o, t);
      const mv = o.move ?? [0, 0, 0];
      expand(kf.position[0] + mv[0] * t, kf.position[1] + mv[1] * t, kf.position[2] + mv[2] * t, rx, ry, rz);
    }
    for (const k of kfs) {
      if ((k as Keyframe3D).position) {
        const p = (k as Keyframe3D).position!;
        expand(p[0], p[1], p[2], rx, ry, rz);
      }
    }
  }
  for (const p of packets.slice(0, 12)) {
    expand(p.from[0], p.from[1], p.from[2], 0.2, 0.2, 0.2);
    expand(p.to[0], p.to[1], p.to[2], 0.2, 0.2, 0.2);
  }
  if (!Number.isFinite(minX)) return {from: defFrom, to: defTo};
  const tanY = Math.tan((42 * Math.PI) / 360);
  const tanX = tanY * (16 / 9);
  const cx = camera?.from ? defFrom[0] : (minX + maxX) / 2;
  const cy = camera?.from ? defFrom[1] : (minY + maxY) / 2;
  const halfW = Math.max(Math.abs(maxX - cx), Math.abs(cx - minX));
  const halfH = Math.max(Math.abs(maxY - cy), Math.abs(cy - minY));
  const reqZ = Math.max(7.5, maxZ + Math.max(halfW / (tanX * 0.88), halfH / (tanY * 0.68)));
  return {
    from: camera?.from ? [defFrom[0], defFrom[1], Math.max(defFrom[2], reqZ)] : [cx, cy, reqZ],
    to: camera?.to ? [defTo[0], defTo[1], Math.max(defTo[2], reqZ)] : [cx, cy, reqZ],
  };
}

export const Custom3D: React.FC<Custom3DProps> = ({
  bg = '#0b1020',
  title,
  camera,
  autoFit,
  road,
  objects = [],
  packets = [],
  durationSec,
}) => {
  const frame = useCurrentFrame();
  const {width, height, fps, durationInFrames} = useVideoConfig();
  const t = frame / fps;
  const progress = durationInFrames > 1 ? frame / (durationInFrames - 1) : 0;
  const fitted = useMemo(
    () => computeAutoFitCamera(objects, packets, durationSec || durationInFrames / fps, camera, autoFit),
    [objects, packets, durationSec, durationInFrames, fps, camera, autoFit],
  );
  const camFrom = fitted.from;
  const camTo = fitted.to;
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
        <ScrollingRoad road={road} t={t} />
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
