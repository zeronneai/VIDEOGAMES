import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
export const CarInfo = {}, CarGeo = {}, CarTypes = ['sedan', 'suv', 'pickup', 'electric', 'coupe', 'super'];
const BASE = import.meta.env.BASE_URL + 'assets/', shared = {};
// reflejo local: la ciudad capturada alrededor del jugador (lo actualiza main.js)
export const Reflect = { mats: new Set(), set(tex) { this.tex = tex; for (const m of this.mats) if (m.envMap !== tex) { const n = !m.envMap; m.envMap = tex; if (n) m.needsUpdate = true; } } };
const reg = m => { Reflect.mats.add(m); if (Reflect.tex) m.envMap = Reflect.tex; return m; };
// oclusion horneada en los vertices: apaga luz ambiente y reflejos en rincones
function withAO(m, extra) {
  m.vertexColors = false; m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 color;varying float vAO;varying vec3 vL;varying vec3 vNL;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvAO=color.r;vL=position;vNL=normal;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vAO;varying vec3 vL;varying vec3 vNL;').replace('#include <aomap_fragment>', 'float ao_=vAO*vAO*.35+vAO*.65;reflectedLight.indirectDiffuse*=ao_;reflectedLight.indirectSpecular*=mix(.12,1.,vAO*vAO);reflectedLight.directDiffuse*=.55+.45*vAO;\n#if defined(USE_CLEARCOAT)\nclearcoatSpecularIndirect*=mix(.08,1.,smoothstep(.15,.75,vAO));\n#endif\n'); extra && extra(s);
  }; const k = 'ao' + (extra ? extra.key : ''); m.customProgramCacheKey = () => k; return m;
}
export async function loadCars() {
  const L = new GLTFLoader(); L.setMeshoptDecoder(MeshoptDecoder); const [info, ...gs] = await Promise.all([fetch(BASE + 'cars.json').then(r => r.json()), ...CarTypes.map(t => L.loadAsync(BASE + `car_${t}.glb`))]); Object.assign(CarInfo, info);
  const S = (k, o) => shared[k] = reg(withAO(new THREE.MeshStandardMaterial(o)));
  S('black', { color: '#0c0d0e', roughness: .62, side: THREE.DoubleSide }); S('gloss', { color: '#050506', roughness: .06, metalness: .1, side: THREE.DoubleSide }); S('chrome', { color: '#dfe2e6', roughness: .08, metalness: 1 }); S('tire', { color: '#0d0d0e', roughness: .88 }); S('interior', { color: '#1b1c1f', roughness: .8, side: THREE.DoubleSide }); S('disc', { color: '#a3a5a8', roughness: .28, metalness: 1 }); S('caliper', { color: '#c41010', roughness: .3 });
  shared.glass = reg(new THREE.MeshPhysicalMaterial({ color: '#0b1512', roughness: .02, metalness: 0, transparent: true, opacity: .46, envMapIntensity: 1.7, side: THREE.DoubleSide, depthWrite: false })); shared.glassd = reg(new THREE.MeshPhysicalMaterial({ color: '#050708', roughness: .02, transparent: true, opacity: .84, envMapIntensity: 1.5, side: THREE.DoubleSide }));
  shared.lens = reg(new THREE.MeshPhysicalMaterial({ color: '#0a0c0e', roughness: .02, transparent: true, opacity: .30, envMapIntensity: 1.4, depthWrite: false })); shared.lens_r = reg(new THREE.MeshPhysicalMaterial({ color: '#a00008', roughness: .04, transparent: true, opacity: .5, depthWrite: false }));
  gs.forEach((g, i) => { const t = CarTypes[i], tx = {}; g.scene.updateMatrixWorld(true); g.scene.traverse(o => { if (!o.isMesh) return; const n = o.material.name.replace(/^M_/, '').replace(/\.\d+$/, ''), geo = o.geometry; if (!o.matrixWorld.equals(new THREE.Matrix4())) { for (const a of ['position', 'normal']) { const s = geo.attributes[a]; if (s && s.normalized && a === 'position') { const f = new Float32Array(s.count * 3); for (let k = 0; k < s.count; k++) { f[k * 3] = s.getX(k); f[k * 3 + 1] = s.getY(k); f[k * 3 + 2] = s.getZ(k); } geo.setAttribute(a, new THREE.BufferAttribute(f, 3)); } } geo.applyMatrix4(o.matrixWorld); }
    if (n.startsWith('tx') && !shared[t + n]) { const map = o.material.map; if (map) map.anisotropy = 8; shared[t + n] = reg(withAO(new THREE.MeshStandardMaterial({ map, color: n === 'txb' && t !== 'pickup' ? '#8b9096' : '#ffffff', roughness: n === 'txl' ? .1 : n === 'txw' ? .55 : .34, metalness: n === 'txl' ? .25 : n === 'txb' ? .55 : 0, side: THREE.DoubleSide }))); }
    let r = o; while (r.parent && !/^(car|wheel|caliper)_/.test(r.name)) r = r.parent; const key = r.name.replace(/_\d+$/, ''); (CarGeo[key] = CarGeo[key] || []).push([n.startsWith('tx') ? t + n : n, geo]); }); });
}
function paint(color, metal) {
  const m = reg(new THREE.MeshPhysicalMaterial({ color, metalness: metal ? .62 : .0, roughness: metal ? .34 : .42, clearcoat: 1, clearcoatRoughness: .025, envMapIntensity: 1.1, side: THREE.DoubleSide })), u = m.userData.u = { uDirt: { value: 0 }, uStripe: { value: 0 }, uFl: { value: metal ? 1 : 0 }, uStripeC: { value: new THREE.Color('#fff') } };
  const ex = s => { Object.assign(s.uniforms, u); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uStripeC;uniform float uDirt,uStripe,uFl;float hh(vec3 p){return fract(sin(dot(p,vec3(12.9,78.2,37.7)))*43758.5);}')
    .replace('#include <color_fragment>', `#include <color_fragment>
    if(uStripe>.5&&vNL.y>.25&&abs(abs(vL.x)-.17)<.095) diffuseColor.rgb=uStripeC; float dr=uDirt*smoothstep(.95,.2,vL.y);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.27,.21,.14),dr*.8);`)
    .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.9,dr);')
    .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
    { float dd=length(vViewPosition); if(uFl>.5&&dd<9.){ vec3 c=floor(vL*900.); vec3 f=vec3(hh(c),hh(c+3.1),hh(c+7.7))-.5; normal=normalize(normal+f*.10*smoothstep(9.,2.,dd)); } }`); }; ex.key = 'paint3'; return withAO(m, ex);
}
const shadowTex = (() => { const c = document.createElement('canvas'); c.width = 64; c.height = 128; const g = c.getContext('2d'), im = g.createImageData(64, 128); for (let y = 0; y < 128; y++) for (let x = 0; x < 64; x++) { const dx = Math.max(0, Math.abs(x - 31.5) - 17) / 14, dy = Math.max(0, Math.abs(y - 63.5) - 48) / 15, d = Math.min(1, Math.hypot(dx, dy)); im.data[(y * 64 + x) * 4 + 3] = 235 * Math.pow(1 - d, 1.7); } g.putImageData(im, 0, 0); return new THREE.CanvasTexture(c); })();
const shMat = new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, opacity: .8 }), shGeo = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
export class CarModel {
  constructor(type, color, opt = {}) {
    const i = this.info = CarInfo[type]; this.type = type; const g = this.group = new THREE.Group(); this.body = new THREE.Group(); g.add(this.body); this.paint = paint(color, opt.metal ?? true); if (opt.stripe) { this.paint.userData.u.uStripe.value = 1; this.paint.userData.u.uStripeC.value.set(opt.stripe); }
    this.lf = reg(withAO(new THREE.MeshStandardMaterial({ color: '#dfe6ee', roughness: .1, metalness: .5, emissive: '#fff3dc', emissiveIntensity: .3 }))); this.lr = reg(withAO(new THREE.MeshStandardMaterial({ color: '#7a0508', roughness: .12, emissive: '#ff1408', emissiveIntensity: .35 }))); this.rim = reg(withAO(new THREE.MeshStandardMaterial({ color: opt.rim || (type === 'super' ? '#26282b' : '#c3c7cc'), roughness: .24, metalness: 1, side: THREE.DoubleSide })));
    const tl = shared[type + 'txl']; if (tl) { this.lt = tl.clone(); reg(withAO(this.lt, Object.assign(s => { s.uniforms.uF = this.uF; s.uniforms.uRr = this.uRr; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uF,uRr;').replace('#include <emissivemap_fragment>', '{vec3 t=diffuseColor.rgb;float l=dot(t,vec3(.33));bool red=t.r>t.g*1.8;totalEmissiveRadiance+=vL.z>0.?(red?vec3(0.):vec3(1.,.93,.8)*l*l*uF):t*(red?uRr:uRr*.06);}'); }, { key: 'txl' }))); this.uF = { value: .2 }; this.uRr = { value: .3 }; }
    const mat = n => n === 'paint' ? this.paint : n === 'light_f' ? this.lf : n === 'light_r' ? this.lr : n === 'rim' ? this.rim : n === type + 'txl' ? this.lt : shared[n] || shared.black, add = (p, n, geo, cast) => { const m = new THREE.Mesh(geo, mat(n)); m.castShadow = cast; m.receiveShadow = !/glass|lens/.test(n); if (/glass|lens/.test(n)) m.renderOrder = 2; p.add(m); return m; };
    for (const [n, geo] of CarGeo['car_' + type]) add(this.body, n, geo, /paint|glass|gloss|black|txb/.test(n)); this.opaque = !CarGeo['car_' + type].some(p => p[0] === 'glass');
    const sh = new THREE.Mesh(shGeo, shMat); sh.scale.set(i.W * 2 + .75, 1, i.L + .75); sh.position.y = .018; sh.renderOrder = 1; g.add(sh);
    this.wheels = []; for (const [sx, z, f] of [[1, i.zf, 1], [-1, i.zf, 1], [1, i.zr, 0], [-1, i.zr, 0]]) { const st = new THREE.Group(), sp = new THREE.Group(); st.position.set(sx * (f ? i.track : i.trackr), i.R, z); st.scale.x = sx; st.add(sp); for (const [n, geo] of CarGeo['wheel_' + type]) add(sp, n, geo, true); for (const [n, geo] of CarGeo['caliper_' + type] || []) add(st, n, geo, false); g.add(st); this.wheels.push({ st, sp, front: f, sx }); }
  }
  setLights(on, brake) { this.lf.emissiveIntensity = on ? 9 : .3; this.lr.emissiveIntensity = brake ? 7 : on ? 2.2 : .35; if (this.uF) { this.uF.value = on ? 7 : .15; this.uRr.value = brake ? 9 : on ? 3 : .25; } }
  setColor(c) { this.paint.color.set(c); }
}
