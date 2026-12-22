import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export const Assets = { variants: {}, tex: {}, clips: {}, bones: [], skin: null };
const BASE = import.meta.env.BASE_URL + 'assets/';
const gltf = new GLTFLoader();

export async function loadCharacters() {
  const TL = new THREE.TextureLoader(), T = (n, srgb = true, rep) => TL.loadAsync(BASE + 'tex/' + n + '.webp').then(t => { t.flipY = false; t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; if (rep) t.wrapS = t.wrapT = THREE.RepeatWrapping; return Assets.tex[n] = t; });
  const texP = Promise.all([...['skin_claro', 'skin_asia', 'skin_oscuro', 'skin_mujer', 'suit_tee', 'suit_jacket', 'suit_fem', 'shoe', 'eye', 'brow', ...['short', 'quiff', 'side', 'afro', 'tail', 'bob'].map(k => 'hair_' + k)].map(n => T(n)), ...['suit_tee_n', 'suit_jacket_n', 'suit_fem_n'].map(n => T(n, false)), T('jersey_n', false, true)]);
  const [meta, bin, ...vs] = await Promise.all([
    fetch(BASE + 'anims.json').then(r => r.json()), fetch(BASE + 'anims.bin').then(r => r.arrayBuffer()), ...['a', 'b', 'c', 'd', 'f'].map(k => gltf.loadAsync(BASE + `char_${k}.glb`))]);
  Assets.bones = meta.bones;
  for (const [k, c] of Object.entries(meta.clips)) Assets.clips[k] = { ...c, q: new Int16Array(bin, c.q, c.n * meta.bones.length * 4), h: new Float32Array(bin, c.h, c.n * 3), dur: (c.loop ? c.n : c.n - 1) / 30, name: k };
  await texP;
  vs.forEach((g, i) => {
    const v = { geo: {}, hair: {} };
    g.scene.updateMatrixWorld(true);
    g.scene.traverse(o => {
      if (o.isMesh && o.name.startsWith('hair_')) v.hair[o.name.slice(5)] = o.geometry;
      if (!o.isSkinnedMesh) return;
      v.geo[o.name] = o.geometry; o.geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, .9, 0), 1.6);
      if (!v.skel) { v.order = o.skeleton.bones.map(b => b.name); v.inv = o.skeleton.boneInverses; v.pos = {}; o.skeleton.bones.forEach(b => { v.pos[b.name] = b.position.clone(); v.pos[b.name].parent = b.parent?.isBone ? b.parent.name : null; }); v.skel = true; }
    });
    Assets.variants['abcdf'[i]] = v;
  });
}

// ---------- material unico: piel, ojos, tela, tachones, todo en un draw call ----------
const NOISE = /* glsl */`
float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){return vn(p)*.5+vn(p*2.03+7.)*.25+vn(p*4.1+3.)*.125;}`;
export const Wind = { value: new THREE.Vector3(1, 0, .4) }, Time = { value: 0 }, Wet = { value: 0 };
export function bodyMaterial(look) {
  const m = new THREE.MeshStandardMaterial({ roughness: .8, envMapIntensity: .9 });
  const c = x => ({ value: new THREE.Color(x) });
  const u = m.userData.u = {
    uSkinMap: { value: Assets.tex.skin_claro }, uSuit: { value: Assets.tex.suit_tee }, uSuitN: { value: Assets.tex.suit_tee_n }, uShoeMap: { value: Assets.tex.shoe }, uEyeMap: { value: Assets.tex.eye }, uBrow: { value: Assets.tex.brow }, uJer: { value: Assets.tex.jersey_n }, uHairC: c('#1a1210'), uUp: c('#ffffff'), uLow: c('#ffffff'), uLowRaw: { value: 1 }, uSkin: c(look.skin || '#d9a27e'), uIris: c(look.iris || '#4a2f1b'), uShirt: c('#fff'), uShirt2: c('#111'), uShorts: c('#111'), uSocks: c('#fff'), uTrim: c('#222'), uShoe: c('#fff'), uShoe2: c('#f03'), uSole: c('#ddd'),
    uPat: { value: 0 }, uNum: { value: null }, uHasNum: { value: 0 }, uDrag: { value: new THREE.Vector3() }, uTime: Time, uWet: Wet, uSweat: { value: 0 }, uDirt: { value: 0 }
  };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
      attribute vec4 color; attribute vec2 uv; varying float vPart; varying float vLoose; varying float vTrim; varying float vAO; varying vec2 vU; varying vec3 vRest; varying vec3 vRN; uniform vec3 uDrag; uniform float uTime;`.replace('attribute vec2 uv; ', ''))
      .replace('#include <skinning_vertex>', `#include <skinning_vertex>
      vPart=color.r*16.; vLoose=color.g; vTrim=color.b; vAO=color.a; vRN=normal; vU=uv; vRest=position;
      { // tela: el arrastre pega la prenda al cuerpo de un lado y la infla del otro
        vec3 nn=objectNormal/max(length(objectNormal),1e-4); vec3 d=uDrag; float k=dot(d,nn); d-=nn*min(k,0.)*.92;
        float sp=length(uDrag); float t=uTime*(7.+sp*30.);
        float fl=sin(t+position.y*26.+position.x*18.)*.6+sin(t*1.7+position.y*41.-position.z*30.)*.4;
        transformed+=color.g*(d*(1.+.25*fl)+nn*(fl*(.0022+sp*.11)+.002));
      }`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying float vPart; varying float vLoose; varying float vTrim; varying float vAO; varying vec2 vU; varying vec3 vRest; varying vec3 vRN; uniform sampler2D uSkinMap,uNum,uSuit,uSuitN,uShoeMap,uEyeMap,uBrow,uJer; uniform vec3 uHairC,uUp,uLow; uniform float uLowRaw; float lum(vec3 c){return dot(c,vec3(.3,.59,.11));}
 uniform vec3 uSkin,uIris,uShirt,uShirt2,uShorts,uSocks,uTrim,uShoe,uShoe2,uSole,uDrag; uniform float uPat,uHasNum,uTime,uWet,uSweat,uDirt; ${NOISE}
      float gRough; vec3 gN; float clothH(vec2 p){return fb(p*vec2(6.,2.6)+vec2(fb(p*3.)*2.6,0.));}`)
      .replace('#include <map_fragment>', `
      int P=int(vPart+.5); vec3 col; gRough=.85; bool cloth=(P==2||P==3||P==4||P==7); bool suit=(P==2||P==9||P==10); vec2 cu=vec2(vU.x,1.-vU.y);
      if(P==0){ vec3 t=texture2D(uSkinMap,vU).rgb; col=uSkin*t; float pore=vn(vU*900.); float oil=smoothstep(1.52,1.6,vRest.y)*.08; gRough=mix(.60-oil,.3,max(uSweat*.7,uWet*.8))+.16*(pore-.5); }
      else if(P==1){ col=texture2D(uEyeMap,vU).rgb; gRough=.05; } else if(P==99){ vec2 e=vec2(vU.x,1.-vU.y)-.5; float r=length(e)*2.; col=mix(vec3(.86,.83,.8),uIris*(.6+.9*vn(vec2(atan(e.y,e.x)*9.,r*6.))),smoothstep(.47,.43,r)); col*=mix(.25,1.,smoothstep(.0,.06,abs(r-.45))*.7+.3); col=mix(vec3(.01),col,smoothstep(.17,.21,r)); gRough=.06; }
      else if(P==2){ float x=vRest.x,y=clamp((vRest.y-.75)/.85,0.,1.); float k=0.;
        if(uPat>.5&&uPat<1.5) k=smoothstep(-.12,.12,sin(x*62.8)); else if(uPat<2.5&&uPat>1.5) k=smoothstep(-.12,.12,sin(y*52.)); else if(uPat<3.5&&uPat>2.5) k=smoothstep(.052,.045,abs(x*.75+y*.62-.42)); else if(uPat<4.5&&uPat>3.5) k=smoothstep(-.004,.004,x); else if(uPat>4.5) k=smoothstep(.85,.1,y)+.35*(vn(vec2(x*40.,y*30.))-.5);
        col=mix(uShirt,uShirt2,clamp(k,0.,1.));
        if(uHasNum>.5&&abs(vRest.x)<.2){ bool back=vRN.z<0.; vec2 n=back?vec2(.5-x/.34,1.-(y-.36)/.42):vec2(.5+(x-.075)/.10,1.-(y-.60)/.115); if(n.x>0.&&n.x<1.&&n.y>0.&&n.y<1.){ vec4 nt=texture2D(uNum,vec2(back?n.x*.5:n.x*.5+.5,1.-n.y)); col=mix(col,nt.rgb,nt.a);} } }
      else if(P==3) col=uShorts; else if(P==4) {col=uSocks; col*=.9+.1*step(.5,fract(cu.y*160.));} else if(P==7) col=uTrim;
      else if(P==5){ float w=smoothstep(.03,.0,abs(vU.y-.45-.35*sin(vU.x*5.+.6))-.035)*step(.18,vU.x)*step(vU.x,.68); col=mix(uShoe,uShoe2,w); float lace=step(.45,fract(vU.x*22.))*smoothstep(.62,.7,1.-vU.y)*step(.5,vU.x)*step(vU.x,.74); col=mix(col,vec3(.92),lace*.8); gRough=.34; }
      else if(P==6){ col=uSole; gRough=.45; } else if(P==9){ vec3 t=texture2D(uSuit,vU).rgb; col=t; float w=min(1.,lum(t)*1.25); col=uUp.r<0.?t:uUp*w; gRough=.9; } else if(P==10){ vec3 t=texture2D(uSuit,vU).rgb; col=mix(uLow*min(1.,lum(t)*2.6),t,uLowRaw); gRough=.92; }
      else if(P==11){ vec3 t=texture2D(uShoeMap,vU).rgb; float l=lum(t); bool sk=vRest.y>.088&&l>.0; float acc=smoothstep(.34,.5,l); col=mix(uShoe*clamp(.35+l*3.4,0.,1.1),uShoe2*min(1.,l*1.4),acc); if(vRest.y<.016) col=uSole*(.7+.3*l); if(vRest.y>.105) col=vec3(.75)*l*1.4; gRough=mix(.38,.6,vn(vU*300.)); }
      else if(P==12||P==13){ vec4 t=texture2D(uBrow,vU); if(t.a<(P==12?.16:.4)) discard; col=P==12?uHairC*1.3+.004:vec3(.012); gRough=.7; } else { col=vec3(.03); if(fract(vU.x)<0.) discard; }
      if(cloth){ gRough=.88; if(P==2) col=mix(uTrim,col,smoothstep(.30,.33,vTrim)); else col=mix(uTrim,col,smoothstep(.36,.39,vTrim)); col*=.72+.28*smoothstep(.0,.05,abs(vTrim-.34)); float w=clothH(vec2(vRest.x+vRest.z*.7,vRest.y)*2.2+uDrag.xz*vLoose*3.); col*=P==2?.93+.12*w:.84+.28*w; if(P==2){ float sh=lum(texture2D(uSuit,vU).rgb); col*=.55+.52*clamp(sh*1.18,0.,1.); } col*=.965+.07*step(.5,fract((vRest.x+vRest.y)*420.)); col=mix(col,col*.62,uWet*.8); gRough=mix(gRough,.55,uWet); }
      if(P==9||P==10){col*=1.-.38*uWet;gRough=mix(gRough,.5,uWet);}
      col*=mix(vec3(1.),P==0?vec3(.72,.50,.44)+vAO*vec3(.28,.50,.56):vec3(.38+.62*vAO),1.);
      float dirt=uDirt*smoothstep(.75,.0,vRest.y)*smoothstep(.35,.7,fb(vRest.xy*14.+vRest.z*9.)); col=mix(col,vec3(.22,.15,.08),dirt*.7);
      diffuseColor.rgb=col;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=gRough;')
      .replace('#include <normal_fragment_maps>', `
      { vec3 q0=dFdx(-vViewPosition),q1=dFdy(-vViewPosition); vec2 s0=dFdx(vU),s1=dFdy(vU); vec3 N=normal; vec3 q1p=cross(q1,N),q0p=cross(N,q0); vec3 T=q1p*s0.x+q0p*s1.x,B=q1p*s0.y+q0p*s1.y; float dt=max(dot(T,T),dot(B,B)); float iv=dt==0.?0.:inversesqrt(dt);
        if(suit&&dt>0.){ vec3 m=texture2D(uSuitN,vU).xyz*2.-1.; m.xy*=1.35; m.y=-m.y; normal=normalize(T*iv*m.x+B*iv*m.y+N*m.z); }
        if((cloth||P==9)&&length(vViewPosition)<7.){ vec2 cu2=vec2(vRest.x+vRest.z,vRest.y)*26.; vec3 m=texture2D(uJer,cu2).xyz*2.-1.; vec3 vx=normalize(cross(vec3(0.,1.,0.),normal)+1e-4),vy=cross(normal,vx); normal=normalize(normal+(vx*m.x+vy*m.y)*.55*smoothstep(7.,2.,length(vViewPosition))); } }
      if(cloth&&P!=2){ // arrugas por derivadas de un campo de altura que se mueve con la tela
        float h=clothH(vec2(vRest.x+vRest.z*.7,vRest.y)*2.2+uDrag.xz*vLoose*3.)*.013*(.4+vLoose);
        vec3 dx=dFdx(vViewPosition),dy=dFdy(vViewPosition); vec3 r1=cross(dy,normal),r2=cross(normal,dx); float det=dot(dx,r1); vec3 g=sign(det)*(dFdx(h)*r1+dFdy(h)*r2); normal=normalize(abs(det)*normal+g); }`)
      .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
      if(P==0){ float fr=pow(1.-clamp(dot(normal,normalize(vViewPosition)),0.,1.),3.); reflectedLight.directDiffuse+=uSkin*vec3(.35,.08,.04)*fr*.22*reflectedLight.directDiffuse; reflectedLight.indirectDiffuse*=vec3(1.07,1.,.97);} `);
  };
  m.customProgramCacheKey = () => 'body2';
  return m;
}
const numCache = {};
export function numberTex(n, name, color, edge) {
  const k = [n, name, color, edge].join(); if (numCache[k]) return numCache[k];
  const c = document.createElement('canvas'); c.width = 512; c.height = 256; const g = c.getContext('2d'); g.textAlign = 'center'; g.fillStyle = color; g.strokeStyle = edge; g.lineJoin = 'round';
  g.font = '700 30px Oswald, Impact, sans-serif'; g.fillText((name || '').toUpperCase().slice(0, 11), 128, 42, 220);
  g.font = '700 190px Oswald, Impact, sans-serif'; g.lineWidth = 12; g.strokeText(n, 128, 222); g.fillText(n, 128, 222);
  g.font = '700 200px Oswald, Impact, sans-serif'; g.fillText(n, 384, 205);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return numCache[k] = t;
}
const hairMat = {};
function hairMaterial(col, kind) {
  const cap = kind === 'cap', k = col + kind; if (hairMat[k]) return hairMat[k];
  const m = new THREE.MeshStandardMaterial(cap ? { color: col, roughness: .85, side: THREE.DoubleSide } : { color: col, map: Assets.tex['hair_' + kind], roughness: .6, side: THREE.DoubleSide, alphaTest: .32 });
  m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vR;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvR=position;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vR;' + NOISE).replace('#include <color_fragment>', cap ? 'diffuseColor.rgb*=.86+.2*step(.5,fract((vR.x+vR.y)*260.))-.25*(1.-smoothstep(.0,.002,abs(vR.x)))-.2*(1.-smoothstep(.0,.0015,abs(abs(atan(vR.x,vR.z-.02))-1.05)*.07));' : 'diffuseColor.rgb=diffuse*(.12+9.*pow(texture2D(map,vMapUv).r,1.55))*(.5+.5*smoothstep(-.02,.16,vR.y));'); };
  m.customProgramCacheKey = () => 'hair2' + cap; return hairMat[k] = m;
}

// tono: textura fotografica + tinte
const TONES = [['claro', '#ffffff'], ['claro', '#f0d3bb'], ['claro', '#cfa585'], ['claro', '#a57c60'], ['oscuro', '#fff6ee'], ['oscuro', '#b9a79c']];
const HAIRMAP = { short: 'short', curly: 'quiff', side: 'side', afro: 'afro', long: 'tail', bob: 'bob' };
export const SKINS = ['#f0c3a2', '#dca680', '#c68a62', '#a56a45', '#7d4c30', '#55331f'];
const qa = new THREE.Quaternion(), v3 = new THREE.Vector3(), v4 = new THREE.Vector3(), E = new THREE.Euler();
const smooth = x => x * x * (3 - 2 * x);

export class Character {
  constructor(look = {}) {
    this.look = look; this.group = new THREE.Group(); this.variant = Assets.variants[look.variant || 'a'];
    this.mat = bodyMaterial(look); this.u = this.mat.userData.u;
    const v = this.variant; this.boneMap = {}; const bones = v.order.map(n => { const b = new THREE.Bone(); b.name = n; b.position.copy(v.pos[n]); this.boneMap[n] = b; return b; });
    v.order.forEach(n => { const p = v.pos[n].parent; if (p) this.boneMap[p].add(this.boneMap[n]); });
    this.bones = Assets.bones.map(n => this.boneMap[n]); this.root = this.boneMap.hips; this.skeleton = new THREE.Skeleton(bones, v.inv);
    this.group.add(this.root); this.hipY = v.pos.hips.y; this.hipRef = Assets.variants.a.pos.hips.y;
    this.mesh = new THREE.SkinnedMesh(v.geo.kit_lo, this.mat); this.mesh.frustumCulled = true; this.mesh.castShadow = this.mesh.receiveShadow = true; this.mesh.bind(this.skeleton, new THREE.Matrix4()); this.group.add(this.mesh);
    const N = this.bones.length * 4; this.pose = new Float32Array(N); this.tmp = new Float32Array(N); this.hip = new Float32Array(3);
    this.phase = Math.random(); this.speed = 0; this.shot = null; this.base = 'idle'; this.baseT = Math.random() * 3; this.baseW = {}; this.drag = new THREE.Vector3(); this.dragV = new THREE.Vector3(); this.prev = null; this.vel = new THREE.Vector3(); this.lean = new THREE.Vector2(); this.lookYaw = 0; this.outfit = 'kit'; this.hi = false; this.wear(look);
  }
  wear(l) {
    Object.assign(this.look, l); l = this.look; const u = this.u, s = (k, c) => c && u[k].value.set(c);
    const ti = Math.max(0, SKINS.indexOf(l.skin)), tn = TONES[ti], fem = l.variant === 'f', vk = l.variant === 'c' && tn[0] === 'claro' ? 'asia' : fem && tn[0] === 'claro' ? 'mujer' : tn[0]; u.uSkinMap.value = Assets.tex['skin_' + vk]; u.uSkin.value.set(tn[1]); const sk = fem ? 'fem' : l.outfit === 'hoodie' ? 'jacket' : 'tee'; u.uSuit.value = Assets.tex['suit_' + sk]; u.uSuitN.value = Assets.tex['suit_' + sk + '_n']; s('uUp', l.shirt); if (fem) u.uUp.value.multiplyScalar(1.12); else if (sk === 'jacket') u.uUp.value.multiplyScalar(3.2); u.uLowRaw.value = !l.shorts || /^#(34466b|26303f|33415c)$/.test(l.shorts) ? 1 : 0; s('uLow', l.shorts); s('uHairC', l.hairColor || '#15100d'); s('uShirt', l.shirt); s('uShirt2', l.shirt2); s('uShorts', l.shorts); s('uSocks', l.socks); s('uTrim', l.trim); s('uShoe', l.shoe); s('uShoe2', l.shoe2); s('uSole', l.sole); u.uPat.value = l.pattern || 0;
    if (l.number != null) { u.uNum.value = numberTex(l.number, l.name, l.numColor || '#fff', l.numEdge || 'rgba(0,0,0,.35)'); u.uHasNum.value = 1; } else u.uHasNum.value = 0;
    this.outfit = l.outfit || 'kit'; this.setHi(this.hi);
    if (this.hair) this.hair.removeFromParent(); const H = this.variant.hair; let h = l.cap ? 'cap' : HAIRMAP[l.hair]; if (h && h !== 'cap' && !H[h]) h = Object.keys(H).filter(k => k !== 'cap')[(l.number || 0) % 2]; const hg = h === 'cap' ? Assets.variants.a.hair.cap : H[h]; if (hg) { this.hair = new THREE.Mesh(hg, hairMaterial(l.cap || l.hairColor || '#15100d', h)); this.hair.castShadow = true; this.boneMap.head.add(this.hair); }
  }
  setHi(b) { this.hi = b; const g = this.variant.geo; this.mesh.geometry = (b && g[this.outfit + '_hi']) || g[this.outfit + '_lo'] || g.tee_lo; }
  play(name, o = {}) { const c = Assets.clips[name]; this.shot = { c, t: o.from || 0, rate: o.rate || 1, fin: o.fin ?? .1, fout: o.fout ?? .18, hold: o.hold, mirror: o.mirror, onHit: o.onHit, hitDone: false }; return this.shot; }
  sample(c, t, out, hip, w) { // suma ponderada (nlerp)
    const f = c.loop ? ((t * 30) % c.n + c.n) % c.n : Math.min(Math.max(t * 30, 0), c.n - 1.001), i = Math.floor(f), j = c.loop ? (i + 1) % c.n : i + 1, a = f - i, N = this.bones.length * 4, q = c.q, A = i * N, B = j * N;
    for (let k = 0; k < N; k += 4) {
      const s = (q[A + k] * q[B + k] + q[A + k + 1] * q[B + k + 1] + q[A + k + 2] * q[B + k + 2] + q[A + k + 3] * q[B + k + 3]) < 0 ? -1 : 1, x = w * (1 - a) / 32767, y = w * a * s / 32767;
      const X = q[A + k] * x + q[B + k] * y, Y = q[A + k + 1] * x + q[B + k + 1] * y, Z = q[A + k + 2] * x + q[B + k + 2] * y, W = q[A + k + 3] * x + q[B + k + 3] * y;
      const d = out[k] * X + out[k + 1] * Y + out[k + 2] * Z + out[k + 3] * W < 0 ? -1 : 1; out[k] += X * d; out[k + 1] += Y * d; out[k + 2] += Z * d; out[k + 3] += W * d;
    }
    for (let k = 0; k < 3; k++) hip[k] += w * (c.h[i * 3 + k] * (1 - a) + c.h[j * 3 + k] * a);
  }
  update(dt, speed, back = false) {
    const C = Assets.clips, p = this.pose, hip = this.hip; p.fill(0); hip.fill(0); this.speed += (speed - this.speed) * Math.min(1, dt * 12); const s = this.speed; this.baseT += dt;
    // locomocion: idle > caminar > trotar > correr con fase compartida (los pies no se desincronizan)
    const pts = [[0, null], [1.35, C.walk], [3.4, C.jog], [6.6, C.sprint]]; let i = 0; while (i < 2 && s > pts[i + 1][0]) i++;
    const a = Math.min(1, Math.max(0, (s - pts[i][0]) / (pts[i + 1][0] - pts[i][0]))), A = pts[i][1], B = pts[i + 1][1], idle = C[this.base] || C.idle;
    const dA = A ? A.dur : B.dur * 1.25, stride = A ? (A.speed * A.dur) * (1 - a) + (B.speed * B.dur * (B === C.sprint ? 1.42 : 1)) * a : B.speed * B.dur * Math.max(.45, a);
    this.phase += (back ? -1 : 1) * dt * Math.min(s / Math.max(.2, stride), 2.3); const ph = ((this.phase % 1) + 1) % 1;
    if (this.base === 'drive') this.sample(C.drive, 0, p, hip, 1);
    else { if (A) this.sample(A, ph * A.dur, p, hip, 1 - a); else this.sample(idle, this.baseT, p, hip, 1 - a); if (a > 0) this.sample(B, ph * B.dur, p, hip, a); }
    this.contact = Math.sin(ph * 12.566);
    const S = this.shot; if (S) {
      S.t += dt * S.rate; const d = S.c.dur; let w = Math.min(1, S.t / S.rate / S.fin); if (!S.hold && !S.c.loop) w = Math.min(w, (d - S.t) / S.rate / S.fout); w = smooth(Math.max(0, Math.min(1, w)));
      if (!S.hitDone && S.t >= (S.c.hit || 0)) { S.hitDone = true; S.onHit && S.onHit(); }
      const n = p.length; for (let k = 0; k < n; k++) p[k] *= 1 - w; hip[0] *= 1 - w; hip[1] *= 1 - w; hip[2] *= 1 - w; this.sample(S.c, S.t, p, hip, w); if (S.t >= d && !S.hold && !S.c.loop) this.shot = null;
    }
    for (let b = 0, k = 0; b < this.bones.length; b++, k += 4) { const l = 1 / (Math.hypot(p[k], p[k + 1], p[k + 2], p[k + 3]) || 1); this.bones[b].quaternion.set(p[k] * l, p[k + 1] * l, p[k + 2] * l, p[k + 3] * l); }
    const r = this.hipY / this.hipRef; this.root.position.set(hip[0], hip[1] * r, hip[2]);
    // inercia: inclinacion al girar / acelerar y arrastre de la ropa
    const g = this.group; if (!this.prev) this.prev = g.position.clone(); const id = 1 / Math.max(dt, .001); v3.copy(g.position).sub(this.prev).multiplyScalar(id); this.prev.copy(g.position); if (v3.length() > 40) v3.set(0, 0, 0);
    v4.copy(v3).sub(this.vel).multiplyScalar(id); v4.clampLength(0, 14); this.vel.lerp(v3, Math.min(1, dt * 14)); const cy = Math.cos(g.rotation.y), sy = Math.sin(g.rotation.y);
    const ax = v4.x * cy - v4.z * sy, az = v4.x * sy + v4.z * cy; this.lean.x += (az * .013 - this.lean.x) * Math.min(1, dt * 6); this.lean.y += (-ax * .022 - this.lean.y) * Math.min(1, dt * 6);
    if (this.base !== 'drive' && !this.shot) { E.set(this.lean.x + (s > 4 ? .06 : 0), 0, this.lean.y); qa.setFromEuler(E); this.root.quaternion.premultiply(qa); }
    if (this.lookYaw) { E.set(0, this.lookYaw * .6, 0); qa.setFromEuler(E); this.boneMap.head.quaternion.premultiply(qa); E.set(0, this.lookYaw * .3, 0); this.boneMap.neck.quaternion.premultiply(qa.setFromEuler(E)); }
    // resorte amortiguado de la tela (viento - velocidad)
    v3.copy(Wind.value).sub(this.vel).multiplyScalar(.0062).clampLength(0, .062); v3.y = -this.vel.y * .012; v4.copy(v3).sub(this.drag).multiplyScalar(150).addScaledVector(this.dragV, -13); this.dragV.addScaledVector(v4, Math.min(dt, .033)); this.drag.addScaledVector(this.dragV, Math.min(dt, .033)); this.drag.clampLength(0, .085);
    this.u.uDrag.value.set(this.drag.x * cy - this.drag.z * sy, this.drag.y, this.drag.x * sy + this.drag.z * cy);
  }
  dispose() { this.group.removeFromParent(); this.mat.dispose(); this.skeleton.dispose(); }
}
