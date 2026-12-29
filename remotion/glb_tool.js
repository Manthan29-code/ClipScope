const fs = require('fs');
const {NodeIO} = require('@gltf-transform/core');
const {KHRONOS_EXTENSIONS} = require('@gltf-transform/extensions');
const draco3d = require('draco3dgltf');

function hexToRgba(hex) {
  const clean = String(hex).replace('#', '');
  const n = parseInt(clean, 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255, 1];
}

function rgbaToHex(rgba) {
  const toHex = (v) => Math.round(Math.min(1, Math.max(0, v)) * 255).toString(16).padStart(2, '0');
  return '#' + toHex(rgba[0]) + toHex(rgba[1]) + toHex(rgba[2]);
}

function computeBounds(doc) {
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (const mesh of doc.getRoot().listMeshes()) {
    for (const prim of mesh.listPrimitives()) {
      const pos = prim.getAttribute('POSITION');
      if (!pos) continue;
      for (let i = 0; i < pos.getCount(); i++) {
        const v = pos.getElement(i, [0, 0, 0]);
        for (let a = 0; a < 3; a++) {
          if (v[a] < min[a]) min[a] = v[a];
          if (v[a] > max[a]) max[a] = v[a];
        }
      }
    }
  }
  if (!Number.isFinite(min[0])) return {min: [0, 0, 0], max: [0, 0, 0], size: [0, 0, 0]};
  return {
    min: min.map((v) => Number(v.toFixed(3))),
    max: max.map((v) => Number(v.toFixed(3))),
    size: max.map((v, i) => Number((v - min[i]).toFixed(3))),
  };
}

async function main() {
  const [cmd, inPath, arg3, arg4] = process.argv.slice(2);
  const io = new NodeIO()
    .registerExtensions(KHRONOS_EXTENSIONS)
    .registerDependencies({
      'draco3d.decoder': await draco3d.createDecoderModule(),
      'draco3d.encoder': await draco3d.createEncoderModule(),
    });
  const doc = await io.read(inPath);
  const root = doc.getRoot();

  if (cmd === 'inspect') {
    const meshes = root.listMeshes().map((m) => m.getName() || '(unnamed)');
    const nodes = root.listNodes().map((n) => n.getName()).filter(Boolean);
    const animations = root.listAnimations().map((a) => a.getName() || '(unnamed)');
    const materials = root.listMaterials().map((m) => ({
      name: m.getName() || '(unnamed)',
      color: rgbaToHex(m.getBaseColorFactor()),
    }));
    const bounds = computeBounds(doc);
    const center = [0, 1, 2].map((i) => (bounds.min[i] + bounds.max[i]) / 2);
    const centered = Math.max(...center.map((v) => Math.abs(v))) < 0.25;
    console.log(JSON.stringify({
      meshes, nodes, animations, materials, bounds,
      explodable: meshes.length > 1,
      centered,
    }));
    return;
  }

  if (cmd === 'edit') {
    const opts = JSON.parse(fs.readFileSync(arg4, 'utf-8'));
    if (opts.materialColors) {
      for (const mat of root.listMaterials()) {
        const name = mat.getName() || '';
        const hex = opts.materialColors[name] ?? opts.materialColors['*'];
        if (hex) {
          mat.setBaseColorFactor(hexToRgba(hex));
          mat.setBaseColorTexture(null);
        }
      }
    }
    const s = opts.scale ?? 1;
    const scaleVec = Array.isArray(s) ? s : [s, s, s];
    const rotDeg = opts.rotation || [0, 0, 0];
    const toQuat = ([rx, ry, rz]) => {
      const [hx, hy, hz] = [rx, ry, rz].map((d) => (d * Math.PI) / 360);
      const [cx, sx] = [Math.cos(hx), Math.sin(hx)];
      const [cy, sy] = [Math.cos(hy), Math.sin(hy)];
      const [cz, sz] = [Math.cos(hz), Math.sin(hz)];
      return [
        sx * cy * cz - cx * sy * sz,
        cx * sy * cz + sx * cy * sz,
        cx * cy * sz - sx * sy * cz,
        cx * cy * cz + sx * sy * sz,
      ];
    };
    const bounds = computeBounds(doc);
    const offset = opts.center
      ? [
          -((bounds.min[0] + bounds.max[0]) / 2) * scaleVec[0],
          -((bounds.min[1] + bounds.max[1]) / 2) * scaleVec[1],
          -((bounds.min[2] + bounds.max[2]) / 2) * scaleVec[2],
        ]
      : [0, 0, 0];

    const wrapper = doc.createNode('ClipScopeTransform')
      .setScale(scaleVec)
      .setRotation(toQuat(rotDeg))
      .setTranslation(offset);

    for (const scene of root.listScenes()) {
      for (const child of scene.listChildren()) {
        scene.removeChild(child);
        wrapper.addChild(child);
      }
      scene.addChild(wrapper);
    }
    await io.write(arg3, doc);
    return;
  }

  throw new Error('Usage: node glb_tool.js <inspect|edit> ...');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
