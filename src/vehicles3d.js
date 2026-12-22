import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
export const CarInfo = {}, CarGeo = {};
const BASE = import.meta.env.BASE_URL + 'assets/', shared = {};
export async function loadCars() {
  const [g, info] = await Promise.all([new GLTFLoader().loadAsync(BASE + 'cars.glb'), fetch(BASE + 'cars.json').then(r => r.json())]); Object.assign(CarInfo, info);
  for (const n of g.scene.children) { const parts = []; n.traverse(o => { if (o.isMesh) parts.push([o.material.name, o.geometry]); }); CarGeo[n.name] = parts; }
  const S = (k, o) => shared[k] = new THREE.MeshStandardMaterial(o);
  S('black', { color: '#0b0c0d', roughness: .55, metalness: .2 }); S('chrome', { color: '#d5d8dc', roughness: .12, metalness: 1 }); S('tire', { color: '#101010', roughness: .92 }); S('interior', { color: '#17181b', roughness: .8 });
  S('disc', { color: '#8d8f92', roughness: .35, metalness: 1 }); S('caliper', { color: '#c81414', roughness: .4 }); S('plate', { color: '#e8e6da', roughness: .5 });
  shared.glass = new THREE.MeshPhysicalMaterial({ color: '#0a1216', roughness: .03, metalness: .1, transparent: true, opacity: .62, envMapIntensity: 1.6, side: THREE.DoubleSide });
  for (const k of ['black', 'interior']) shared[k].side = THREE.DoubleSide; for (const k of ['black', 'plate']) { shared[k].polygonOffset = true; shared[k].polygonOffsetFactor = shared[k].polygonOffsetUnits = k === 'plate' ? -4 : -2; }
}
function paint(info, color, metal) {
  const m = new THREE.MeshPhysicalMaterial({ color, metalness: metal ? .55 : .1, roughness: metal ? .38 : .5, clearcoat: 1, clearcoatRoughness: .04, envMapIntensity: 1.15, side: THREE.DoubleSide });
  const u = m.userData.u = { uW: { value: new THREE.Vector4(info.zf, info.zr, info.R, info.RA) }, uDoors: { value: new THREE.Vector3(...[...info.doors, 99].slice(0, 3)) }, uDirt: { value: 0 }, uSill: { value: info.sill }, uStripe: { value: 0 }, uStripeC: { value: new THREE.Color('#fff') } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vL;varying vec3 vNL;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvL=position;vNL=normal;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 vL;varying vec3 vNL;uniform vec4 uW;uniform vec3 uDoors,uStripeC;uniform float uDirt,uSill,uStripe;float hh(vec3 p){return fract(sin(dot(floor(p),vec3(12.9,78.2,37.7)))*43758.5);}
      float ln(float d){float w=fwidth(d);return 1.-smoothstep(.0022,.0022+w*1.2,abs(d));}`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>
      if(abs(vL.x)>.45){ if(length(vL.yz-vec2(uW.z,uW.x))<uW.w||length(vL.yz-vec2(uW.z,uW.y))<uW.w) discard; }`)
      .replace('#include <color_fragment>', `#include <color_fragment>
      if(uStripe>.5&&abs(vNL.x)<.75&&abs(abs(vL.x)-.16)<.085&&vL.y>.4) diffuseColor.rgb=uStripeC;
      float l=0.; float sd=step(.6,abs(vL.x)); float up=step(uSill+.12,vL.y); l=max(l,sd*up*max(ln(vL.z-uDoors.x+ (vL.y-.6)*.12),max(ln(vL.z-uDoors.y),ln(vL.z-uDoors.z)))); l=max(l,sd*ln(vL.y-uSill-.12)*step(vL.z,uDoors.x)*step(min(uDoors.y,uDoors.z),vL.z));
      l=max(l,step(.4,vNL.y)*step(uDoors.x+.25,vL.z)*ln(abs(vL.x)-.70+ (vL.z-uDoors.x)*.06));
      if(gl_FrontFacing==false) diffuseColor.rgb*=.08; diffuseColor.rgb*=1.-l*.88;
      float dr=uDirt*smoothstep(.95,.2,vL.y); diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.27,.21,.14),dr*.8);`)
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.9,dr);')
      .replace('#include <clearcoat_normal_fragment_begin>', '#include <clearcoat_normal_fragment_begin>');
  };
  m.customProgramCacheKey = () => 'paint2'; return m;
}
export class CarModel {
  constructor(type, color, opt = {}) {
    const i = this.info = CarInfo[type]; this.type = type; const g = this.group = new THREE.Group(); this.body = new THREE.Group(); g.add(this.body);
    this.paint = paint(i, color, opt.metal ?? true); if (opt.stripe) { this.paint.userData.u.uStripe.value = 1; this.paint.userData.u.uStripeC.value.set(opt.stripe); }
    this.lf = new THREE.MeshStandardMaterial({ color: '#dfe6ee', roughness: .1, metalness: .4, emissive: '#fff3dc', emissiveIntensity: .25 }); this.lr = new THREE.MeshStandardMaterial({ color: '#5c0506', roughness: .15, emissive: '#ff1408', emissiveIntensity: .3 });
    for (const l of [this.lf, this.lr]) { l.polygonOffset = true; l.polygonOffsetFactor = l.polygonOffsetUnits = -3; }
    this.rim = new THREE.MeshStandardMaterial({ color: opt.rim || '#b9bdc2', roughness: .25, metalness: .95, side: THREE.DoubleSide });
    const mat = n => n === 'paint' ? this.paint : n === 'light_f' ? this.lf : n === 'light_r' ? this.lr : n === 'rim' ? this.rim : shared[n];
    for (const [n, geo] of CarGeo[type]) { const m = new THREE.Mesh(geo, mat(n)); m.castShadow = n !== 'glass'; m.receiveShadow = n !== 'glass'; this.body.add(m); }
    this.wheels = []; for (const [sx, z, f] of [[1, i.zf, 1], [-1, i.zf, 1], [1, i.zr, 0], [-1, i.zr, 0]]) {
      const st = new THREE.Group(), sp = new THREE.Group(); st.position.set(sx * i.track, i.R, z); st.add(sp); if (sx < 0) sp.scale.x = -1;
      for (const [n, geo] of CarGeo['wheel_' + type]) { const m = new THREE.Mesh(geo, mat(n)); m.castShadow = n === 'tire'; sp.add(m); }
      if (!opt.simple) for (const [n, geo] of CarGeo['caliper_' + type]) { const m = new THREE.Mesh(geo, shared.caliper); m.scale.x = sx; m.rotation.x = Math.PI * .5; st.add(m); }
      g.add(st); this.wheels.push({ st, sp, front: f, sx });
    }
  }
  setLights(on, brake) { this.lf.emissiveIntensity = on ? 7 : .25; this.lr.emissiveIntensity = brake ? 6 : on ? 1.6 : .25; }
  setColor(c) { this.paint.color.set(c); }
}
