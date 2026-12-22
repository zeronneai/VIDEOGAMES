import * as THREE from 'three';
import { Wind, Time, Wet } from './character.js';
export const Night = { value: 0 };
const V = `varying vec3 vD;void main(){vD=position;vec4 p=projectionMatrix*mat4(mat3(modelViewMatrix))*vec4(position,1.);gl_Position=p.xyww;}`;
const F = /* glsl */`varying vec3 vD;uniform vec3 uSun,uZen,uHor,uSunC;uniform float uTime,uCloud,uNight,uEnv;
float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*n(p);p=p*2.03+vec2(1.7,9.2);a*=.5;}return s;}
void main(){vec3 d=normalize(vD);float y=max(d.y,0.);float s=max(dot(d,uSun),0.);vec3 c=mix(uHor,uZen,pow(y,.42));c+=uSunC*(pow(s,6.)*.16*(1.-y)+pow(s,60.)*.25);
 if(d.y>0.){vec2 p=d.xz/(d.y+.12)*1.15+uTime*vec2(.004,.0016);float q=fb(p+fb(p*1.7)*.5);float m=smoothstep(.62-uCloud*.42,.92-uCloud*.40,q);float l=fb(p*1.02+uSun.xz*.10);vec3 cc=mix(uHor*1.05+uSunC*.32,mix(uZen,uHor,.6)*.62,clamp(m*.75+(q-l)*1.6,0.,1.));cc=mix(cc,cc*.62,uCloud*uCloud);c=mix(c,cc,m*smoothstep(.0,.16,d.y)*.94);
  if(uNight>.05){vec2 g=floor(d.xz/(d.y+.3)*170.);float st=step(.9972,h(g));c+=st*uNight*(1.-m)*(.4+.6*sin(uTime*3.+g.x))*.7;}}
 c+=uSunC*smoothstep(.99955,.9998,s)*18.*(1.-uCloud*.9)*(1.-uEnv);if(d.y<0.)c=mix(c,vec3(.23,.19,.14)*(uHor+.05),smoothstep(0.,-.12,d.y));gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
}`;
const K = [ // hora, cenit, horizonte, sol, intensidad
  [0, '#0a1226', '#1a2540', '#9db4e4', .95], [5.2, '#0a1430', '#2b2c44', '#9db4e4', .95], [6.3, '#2b4a80', '#e08a55', '#ff9a50', 1.5], [8, '#2f68b4', '#c3d2de', '#ffdfb0', 3.4], [12.5, '#2262b8', '#bcd4e8', '#fff4e2', 4.4], [17, '#2a63b0', '#d8d0bc', '#ffe0ac', 3.8], [18.7, '#33508c', '#f0944e', '#ff8a3c', 2.6], [19.6, '#17234a', '#8a4a50', '#ff6a40', .8], [20.6, '#0b142b', '#1e2844', '#9db4e4', .95], [24, '#0a1226', '#1a2540', '#9db4e4', .95]];
const ca = new THREE.Color(), cb = new THREE.Color();
export class Sky {
  constructor(scene, renderer, q) {
    this.scene = scene; this.r = renderer; this.hour = 17.6; this.rain = 0; this.rainT = 0; this.next = 150; this.envT = -99;
    this.u = { uSun: { value: new THREE.Vector3() }, uZen: { value: new THREE.Color() }, uHor: { value: new THREE.Color() }, uSunC: { value: new THREE.Color() }, uTime: Time, uCloud: { value: .3 }, uNight: Night, uEnv: { value: 0 } };
    const m = new THREE.ShaderMaterial({ vertexShader: V, fragmentShader: F, uniforms: this.u, side: THREE.BackSide, depthWrite: false }); this.dome = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 24), m); this.dome.frustumCulled = false; this.dome.renderOrder = -10; scene.add(this.dome);
    this.es = new THREE.Scene(); this.es.add(new THREE.Mesh(this.dome.geometry, m)); this.pm = new THREE.PMREMGenerator(renderer);
    const l = this.sun = new THREE.DirectionalLight('#fff', 3); l.castShadow = true; const S = q.shadow; l.shadow.mapSize.set(S, S); this.ext = 48; Object.assign(l.shadow.camera, { near: 10, far: 420 }); l.shadow.bias = -.00025; l.shadow.normalBias = .035; this.setExt(48); scene.add(l, l.target);
    this.hemi = new THREE.HemisphereLight('#bcd', '#765', .25); scene.add(this.hemi); scene.fog = new THREE.FogExp2('#aabbcc', .0011);
    // lluvia: lineas que siguen a la camara
    const N = q.rain, g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-.5, 0, 0, .5, 0, 0, .5, 1, 0, -.5, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); const o = new Float32Array(N * 3).map(() => Math.random()); g.setAttribute('o', new THREE.InstancedBufferAttribute(o, 3)); g.instanceCount = N;
    this.rm = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, uniforms: { uTime: Time, uWind: Wind, uA: { value: 0 }, uC: { value: new THREE.Color() } }, vertexShader: `attribute vec3 o;uniform float uTime;uniform vec3 uWind;varying float a;void main(){vec3 b=vec3(26.,18.,26.);vec3 v=vec3(uWind.x*.5,-13.-o.x*3.,uWind.z*.5);vec3 p=o*b+v*uTime;p=mod(p-cameraPosition,b)-b*.5+cameraPosition;vec3 e=normalize(p-cameraPosition),dn=normalize(v),r=normalize(cross(dn,e));p+=r*position.x*.012-dn*position.y*.55;a=smoothstep(1.,3.,length(p-cameraPosition));gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);}`, fragmentShader: `uniform float uA;uniform vec3 uC;varying float a;void main(){gl_FragColor=vec4(uC,uA*a*.34);}` });
    this.rmesh = new THREE.Mesh(g, this.rm); this.rmesh.frustumCulled = false; this.rmesh.visible = false; scene.add(this.rmesh);
  }
  setExt(e) { const c = this.sun.shadow.camera; this.ext = e; c.left = c.bottom = -e; c.right = c.top = e; c.updateProjectionMatrix(); }
  setRain(on) { this.rainT = on ? 1 : 0; this.next = on ? 90 : 200; }
  update(dt, focus, frozen) {
    if (!frozen) this.hour = (this.hour + dt / 60) % 24; Time.value += dt; this.next -= dt; if (this.next < 0) { this.setRain(!this.rainT && Math.random() < .5); }
    this.rain += (this.rainT - this.rain) * Math.min(1, dt * .25); Wet.value += (this.rain - Wet.value) * Math.min(1, dt * (this.rain > Wet.value ? .2 : .03));
    const t = Time.value, g = 1.6 + this.rain * 6 + 1.6 * Math.sin(t * .13) + (Math.sin(t * .7) + Math.sin(t * 1.63)) * (.6 + this.rain * 1.3); const wa = .6 + Math.sin(t * .021) * 1.2; Wind.value.set(Math.cos(wa) * g, 0, Math.sin(wa) * g);
    const h = this.hour; let i = 0; while (i < K.length - 2 && h > K[i + 1][0]) i++; const a = K[i], b = K[i + 1], f = (h - a[0]) / (b[0] - a[0]); const u = this.u, mix = (k, o) => o.copy(ca.set(a[k])).lerp(cb.set(b[k]), f);
    mix(1, u.uZen.value); mix(2, u.uHor.value); mix(3, u.uSunC.value); let I = a[4] + (b[4] - a[4]) * f; const gl = u.uHor.value.r * .3 + u.uHor.value.g * .5 + u.uHor.value.b * .2, gray = ca.setRGB(gl * .72, gl * .76, gl * .82); u.uZen.value.lerp(gray, this.rain * .85); u.uHor.value.lerp(gray, this.rain * .7); I *= 1 - this.rain * .72; u.uCloud.value = .28 + .12 * Math.sin(t * .01) + this.rain * .62;
    const day = h > 5.8 && h < 20.1, ang = day ? (h - 5.8) / 14.3 * Math.PI : ((h + 24 - 20.1) % 24) / 9.7 * Math.PI; u.uSun.value.set(Math.cos(ang), Math.sin(ang) * .95 + .06, .48).normalize(); Night.value = THREE.MathUtils.smoothstep(h > 12 ? h : 24 - h - .0, 19, 20.4); if (h < 12) Night.value = 1 - THREE.MathUtils.smoothstep(h, 5.6, 7);
    const s = this.sun; s.color.copy(u.uSunC.value); s.intensity = I; const tx = this.ext * 2 / s.shadow.mapSize.x; s.target.position.set(Math.round(focus.x / tx) * tx, 0, Math.round(focus.z / tx) * tx); s.position.copy(s.target.position).addScaledVector(u.uSun.value, 220);
    this.hemi.color.copy(u.uZen.value).lerp(u.uHor.value, .72); this.hemi.intensity = 1.15 + Night.value * 2.4; this.scene.fog.color.copy(u.uHor.value).lerp(u.uZen.value, .25); this.scene.fog.density = .0009 + this.rain * .0035;
    this.rmesh.visible = this.rain > .03; this.rm.uniforms.uA.value = this.rain; this.rm.uniforms.uC.value.copy(u.uHor.value).addScalar(.12);
    if (Math.abs(t - this.envT) > 9) { this.envT = t; u.uEnv.value = 1; const old = this.rt; this.rt = this.pm.fromScene(this.es, 0, .1, 10); u.uEnv.value = 0; this.scene.environment = this.rt.texture; old && old.dispose(); } this.scene.environmentIntensity = 1.12;
  }
}
