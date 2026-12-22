import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { Time, Wind } from './character.js';
const BASE = import.meta.env.BASE_URL + 'assets/';
export const Surf = {}, Props = {};
async function arr(pre, suf, n, S, srgb) {
  const c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d', { willReadFrequently: true }), d = new Uint8Array(S * S * 4 * n);
  const im = await Promise.all([...Array(n).keys()].map(async i => { const im = new Image(); im.src = `${BASE}tex/${pre}${i}_${suf}.webp`; await im.decode(); return im; }));
  im.forEach((m, i) => { g.drawImage(m, 0, 0, S, S); d.set(g.getImageData(0, 0, S, S).data, i * S * S * 4); });
  const t = new THREE.DataArrayTexture(d, S, S, n); t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}
export async function loadSurfaces(S) { [Surf.wc, Surf.wn, Surf.gc, Surf.gn] = await Promise.all([arr('w', 'c', 8, S, true), arr('w', 'n', 8, S, false), arr('g', 'c', 8, S, true), arr('g', 'n', 8, S, false)]); }
// posiciones cuantizadas por meshopt -> flotantes en metros
export function bake(o) { const g = o.geometry.clone(); for (const a of ['position', 'normal', 'uv']) { const s = g.attributes[a]; if (!s) continue; const n = s.itemSize, f = new Float32Array(s.count * n); for (let i = 0; i < s.count; i++) for (let k = 0; k < n; k++) f[i * n + k] = s.getComponent(i, k); g.setAttribute(a, new THREE.BufferAttribute(f, n)); } g.deleteAttribute('tangent'); g.applyMatrix4(o.matrixWorld); return g; }
export async function loadProps() {
  const L = new GLTFLoader(); L.setMeshoptDecoder(MeshoptDecoder); const g = await L.loadAsync(BASE + 'props.glb'); g.scene.updateMatrixWorld(true);
  g.scene.traverse(o => { if (!o.isMesh) return; let r = o; while (r.parent && r.parent !== g.scene) r = r.parent; const k = r.name.startsWith('tree') ? r.name : r.name; const m = o.material; m.envMapIntensity = .8; for (const t of ['map', 'normalMap', 'roughnessMap']) if (m[t]) m[t].anisotropy = 4; if (/leaves/.test(m.name)) { m.alphaTest = .38; m.transparent = false; m.depthWrite = true; m.side = THREE.DoubleSide; } else { m.transparent = false; } if (/esc|poles|chair/.test(m.name)) m.side = THREE.DoubleSide; (Props[k] = Props[k] || []).push([bake(o), m]); });
}
// instancias acumuladas por zona de 120 m para que el recorte de camara funcione
export class Placer {
  constructor(scene) { this.s = scene; this.m = new Map(); this.q = new THREE.Quaternion(); this.e = new THREE.Euler(); }
  put(k, x, y, z, ry = 0, sc = 1, sy) { const id = k + '|' + Math.floor((x + 240) / 120) + '|' + Math.floor((z + 240) / 120); if (!this.m.has(id)) this.m.set(id, []); this.m.get(id).push(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), this.q.setFromEuler(this.e.set(0, ry, 0)), new THREE.Vector3(sc, sy ?? sc, sc))); }
  flush(cast = true) { this.list = []; for (const [id, M] of this.m) { const k = id.split('|')[0]; for (const [geo, mat] of Props[k] || []) { const I = new THREE.InstancedMesh(geo, mat, M.length); M.forEach((m, i) => I.setMatrixAt(i, m)); I.castShadow = cast; I.receiveShadow = true; I.computeBoundingSphere(); this.s.add(I); this.list.push(I); } } this.m.clear(); return this.list; }
}
