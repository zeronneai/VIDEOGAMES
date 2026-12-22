"""RETA - animaciones. Retarget de captura de movimiento CMU (BVH) al esqueleto del juego + poses hechas a mano.
Uso: CMU=/ruta/cmu-mocap/data python3 build_anims.py"""
import os,json,struct,math,numpy as np
D=os.environ['CMU'];OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets')
b=open(OUT+'/char_a.glb','rb').read();n=struct.unpack('<I',b[12:16])[0];js=json.loads(b[20:20+n]);nd=js['nodes']
sk=js['skins'][0]['joints'];BONES=[nd[i]['name'] for i in sk]
for i in sk: assert np.allclose(np.abs(nd[i].get('rotation',[0,0,0,1])),[0,0,0,1],atol=1e-3),nd[i]
par={}
for i,x in enumerate(nd):
    for c in x.get('children',[]):par[c]=i
PAR={nd[i]['name']:(nd[par[i]]['name'] if par.get(i) in sk else None) for i in sk}
T={nd[i]['name']:np.array(nd[i].get('translation',[0,0,0])) for i in sk};JP={}
for x in BONES: JP[x]=T[x]+(JP[PAR[x]] if PAR[x] else 0)
SRC=dict(hips='Hips',spine='LowerBack',chest='Spine1',neck='Neck1',head='Head')
for s,S in(('L','Left'),('R','Right')): SRC.update({'shoulder'+s:S+'Shoulder','uparm'+s:S+'Arm','forearm'+s:S+'ForeArm','hand'+s:S+'Hand','thigh'+s:S+'UpLeg','shin'+s:S+'Leg','foot'+s:S+'Foot','toe'+s:S+'ToeBase'})
CH=dict();[CH.update({'uparm'+s:'forearm'+s,'forearm'+s:'hand'+s,'thigh'+s:'shin'+s,'shin'+s:'foot'+s,'foot'+s:'toe'+s}) for s in 'LR']
def rot(ax,a):
    a=np.asarray(a);c,s=np.cos(a),np.sin(a);o,z=np.ones_like(c),np.zeros_like(c)
    M={'X':[[o,z,z],[z,c,-s],[z,s,c]],'Y':[[c,z,s],[z,o,z],[-s,z,c]],'Z':[[c,-s,z],[s,c,z],[z,z,o]]}[ax]
    return np.moveaxis(np.array(M),(0,1),(-2,-1))
def bvh(f):
    L=open(f'{D}/{f}.bvh',errors='ignore').read().split('\n');st=[];J={};order=[];i=0;name=None
    for i,l in enumerate(L):
        t=l.split()
        if not t: continue
        if t[0] in('ROOT','JOINT'):name=t[1];J[name]=dict(p=st[-1] if st else None,ch=[]);order.append(name)
        elif t[0]=='End':name=None
        elif t[0]=='{':st.append(name)
        elif t[0]=='}':st.pop()
        elif t[0]=='OFFSET' and name:J[name]['o']=np.array(t[1:4],float)
        elif t[0]=='CHANNELS':J[name]['ch']=t[2:]
        elif t[0]=='MOTION':break
    X=np.array([l.split() for l in L[i+3:] if l.strip()],float);k=0;R={};Pp={}
    for x in order:
        j=J[x];r=np.broadcast_to(np.eye(3),(len(X),3,3));p=np.broadcast_to(j['o'],(len(X),3))
        for c in j['ch']:
            if c.endswith('position'):
                p=p.copy();p[:,'XYZ'.index(c[0])]=X[:,k]
            else:r=r@rot(c[0],np.radians(X[:,k]))
            k+=1
        if j['p']:Pp[x]=Pp[j['p']]+(R[j['p']]@p[...,None])[...,0];R[x]=R[j['p']]@r
        else:Pp[x]=p;R[x]=r
    return J,R,Pp
def align(a,b):
    a=a/np.linalg.norm(a);b=b/np.linalg.norm(b);v=np.cross(a,b);c=a@b;K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]);return np.eye(3)+K+K@K/(1+c)
def retarget(f):
    J,R,Pp=bvh(f);W={}
    for x in BONES:
        A=np.eye(3)
        if x in CH:A=align(JP[CH[x]]-JP[x],J[SRC[CH[x]]]['o'])
        W[x]=R[SRC[x]]@A
        if x.startswith('toe') or x.startswith('hand'):W[x]=W[PAR[x]]  # datos ruidosos: seguir al padre
    leg=lambda P,a,b,c:np.linalg.norm(P[a]-P[b])+np.linalg.norm(P[b]-P[c])
    sc=leg(JP,'thighL','shinL','footL')/(np.linalg.norm(J['LeftLeg']['o'])+np.linalg.norm(J['LeftFoot']['o']))
    s=4;return {k:v[1::s] for k,v in W.items()},Pp['Hips'][1::s]*sc   # 120 -> 30 fps
def fk(W):
    P={}
    for x in BONES:P[x]=(P[PAR[x]]+(W[PAR[x]]@T[x][:,None])[...,0]) if PAR[x] else np.zeros((len(W[x]),3))
    return P
def yaw(W,H,a):
    r=rot('Y',a);return {k:r@v for k,v in W.items()},H@r.T
def q_of(M):
    w=np.sqrt(np.maximum(0,1+M[...,0,0]+M[...,1,1]+M[...,2,2]))/2;x=np.sqrt(np.maximum(0,1+M[...,0,0]-M[...,1,1]-M[...,2,2]))/2;y=np.sqrt(np.maximum(0,1-M[...,0,0]+M[...,1,1]-M[...,2,2]))/2;z=np.sqrt(np.maximum(0,1-M[...,0,0]-M[...,1,1]+M[...,2,2]))/2
    return np.stack([np.copysign(x,M[...,2,1]-M[...,1,2]),np.copysign(y,M[...,0,2]-M[...,2,0]),np.copysign(z,M[...,1,0]-M[...,0,1]),w],-1)
def locq(W):
    Q=np.stack([q_of(np.swapaxes(W[PAR[x]],-1,-2)@W[x] if PAR[x] else W[x]) for x in BONES],1)
    for i in range(1,len(Q)):Q[i]*=np.where((Q[i]*Q[i-1]).sum(-1)<0,-1,1)[:,None]
    return Q
CL={}
def ground(W,Hy=None):
    P=fk(W);return -np.minimum(np.minimum(P['footL'][:,1]-JP['footL'][1],P['footR'][:,1]-JP['footR'][1]),np.minimum(P['toeL'][:,1]-JP['toeL'][1],P['toeR'][:,1]-JP['toeR'][1]))
def put(name,Q,H,**k):CL[name]=dict(q=Q,h=H,**k);print(name,len(Q),{a:(round(b,3) if isinstance(b,float) else b) for a,b in k.items()},'cadera',H[:,1].min().round(3),H[:,1].max().round(3))
def cycle(name,f,lo,hi):
    W,H=retarget(f);d=H[-3]-H[2];W,H=yaw(W,H,-math.atan2(d[0],d[2]))
    P=fk(W);feat=np.concatenate([P[x] for x in('footL','footR','handL','handR','shinL','shinR','head')],1);vel=np.gradient(feat,axis=0)*4;feat=np.concatenate([feat,vel],1)
    best=min(((np.linalg.norm(feat[s]-feat[s+L]),s,L) for L in range(int(lo*30),int(hi*30)+1) for s in range(2,len(feat)-L-2)));e,s,L=best
    dz=P['footL'][s:s+L,2]-P['footR'][s:s+L,2];sh=int(np.argmax(dz));Q=locq(W);qs=Q[s:s+L+1].copy();hy=H[s:s+L+1,1].copy();hx=H[s:s+L+1,0]-np.linspace(H[s,0],H[s+L,0],L+1)
    for i in range(L+1): # repartir el error del ciclo
        a=i/L;q=Q[s+L]*np.where((Q[s+L]*Q[s]).sum(-1)<0,-1,1)[:,None];qs[i]=qs[i]-(q-Q[s])*a
        hy[i]-=(H[s+L,1]-H[s,1])*a
    qs/=np.linalg.norm(qs,axis=-1,keepdims=True);sp=float((H[s+L,2]-H[s,2])/(L/30))
    qs=np.concatenate([qs[sh:L],qs[:sh]]);hy=np.concatenate([hy[sh:L],hy[:sh]]);hx=np.concatenate([hx[sh:L],hx[:sh]])
    for i in range(1,len(qs)):qs[i]*=np.where((qs[i]*qs[i-1]).sum(-1)<0,-1,1)[:,None]
    g=ground({k:v[s:s+L] for k,v in W.items()});off=np.percentile(g-(H[s:s+L,1]),60)
    put(name,qs,np.stack([hx-hx.mean(),hy+off,0*hy],1),loop=True,speed=abs(sp),err=float(e))
cycle('walk','035/35_01',.9,1.3);cycle('jog','035/35_17',.6,.9);cycle('sprint','009/09_01',.5,.8)
def oneshot(name,f,foot,pre,post,win=None):
    W,H=retarget(f);P=fk(W);fp=P[foot]+H;v=np.gradient(fp,axis=0)*30;sp=np.linalg.norm(v[:,[0,2]],axis=1)
    if win:sp[:win[0]]=0;sp[win[1]:]=0
    k=int(sp.argmax());W,H=yaw(W,H,-math.atan2(v[k,0],v[k,2]));a,b=max(0,k-int(pre*30)),min(len(H),k+int(post*30));w={x:M[a:b] for x,M in W.items()}
    g=ground(w);hy=H[a:b,1]-H[a:b,1].mean()+g.mean();print('   vel pie',sp.max().round(1),'yaw cadera',np.degrees(np.arctan2(w['hips'][:,0,2],w['hips'][:,2,2]))[[0,k-a,-1]].round())
    put(name,locq(w),np.stack([0*g,np.minimum(hy,g+.05),0*g],1),hit=(k-a)/30,foot=foot[-1])
for f in('10_01','10_02','10_03','10_05','10_06'):
    W,H=retarget('010/'+f);P=fk(W);print(f,[ (x,np.linalg.norm(np.gradient(P[x]+H,axis=0)*30,axis=1).max().round(1)) for x in('footL','footR')])
oneshot('shoot','010/10_02','footR',.42,.6);oneshot('pass','010/10_05','footR',.27,.35)
def jump(name,f):
    W,H=retarget(f);k=int(H[:,1].argmax());a,b=k-14,k+15;w={x:M[a:b] for x,M in W.items()};fw=w['hips'][14]@np.array([0,0,1]);w,_=yaw(w,H[a:b],-math.atan2(fw[0],fw[2]));g=ground(w)
    put(name,locq(w),np.stack([0*g,g,0*g],1),hit=14/30)
jump('jump','016/16_01')
# ---------- poses a mano (angulos locales en grados, ejes del mundo en reposo; +x = inclinar adelante) ----------
def E(x=0,y=0,z=0):return rot('Y',math.radians(y))@rot('X',math.radians(x))@rot('Z',math.radians(z))
def m2q(M):return q_of(np.array(M))
def pose(**k):return np.stack([m2q(E(*k.get(x,(0,0,0)))) for x in BONES])
def keys(name,ks,loop=False,**kw):
    Q=[];H=[]
    for (t0,p0,h0),(t1,p1,h1) in zip(ks,ks[1:]):
        N=max(1,round((t1-t0)*30))
        for i in range(N):
            a=i/N;a=a*a*(3-2*a);q=p1*np.where((p0*p1).sum(-1)<0,-1,1)[:,None];Q.append(p0*(1-a)+q*a);H.append(np.array(h0)*(1-a)+np.array(h1)*a)
    if not loop:Q.append(ks[-1][1]);H.append(np.array(ks[-1][2]))
    Q=np.array(Q);Q/=np.linalg.norm(Q,axis=-1,keepdims=True)
    for i in range(1,len(Q)):Q[i]*=np.where((Q[i]*Q[i-1]).sum(-1)<0,-1,1)[:,None]
    put(name,Q,np.array(H,float),loop=loop,**kw)
hy=JP['hips'][1]
AD=dict(uparmL=(5,-4,-43),uparmR=(5,4,43),forearmL=(-11,6,2),forearmR=(-11,-6,-2))
i0=pose(**AD,thighL=(-3,6,-5),thighR=(-1,-8,4),shinL=(5,0,0),shinR=(3,0,0),footL=(-2,0,0),spine=(1,0,0),head=(-2,4,0))
i1=pose(**{**AD,'uparmL':(3,-4,-41),'uparmR':(7,4,41)},thighL=(-3,6,-4),thighR=(-2,-8,5),shinL=(6,0,0),shinR=(5,0,0),footL=(-2,0,0),chest=(-2.5,0,0),spine=(1,2,1),head=(1,-6,0))
keys('idle',[(0,i0,(0,hy-.004,0)),(1.7,i1,(.006,hy-.009,0)),(3.4,i0,(0,hy-.004,0))],True)
r0=pose(uparmL=(-12,0,-22),uparmR=(-12,0,22),forearmL=(-62,18,0),forearmR=(-62,-18,0),hips=(10,0,0),spine=(10,0,0),chest=(6,0,0),neck=(-10,0,0),head=(-12,0,0),thighL=(-46,10,11),thighR=(-46,-10,-11),shinL=(66,0,0),shinR=(66,0,0),footL=(-30,0,0),footR=(-30,0,0))
r1=pose(uparmL=(-6,0,-18),uparmR=(-18,0,18),forearmL=(-56,18,0),forearmR=(-66,-18,0),hips=(11,3,1),spine=(11,0,0),chest=(6,0,0),neck=(-10,0,0),head=(-13,0,0),thighL=(-49,10,11),thighR=(-46,-10,-11),shinL=(71,0,0),shinR=(66,0,0),footL=(-33,0,0),footR=(-30,0,0))
keys('ready',[(0,r0,(0,hy-.125,0)),(.45,r1,(.02,hy-.14,0)),(.9,r0,(0,hy-.125,0))],True)
dr=pose(hips=(-20,0,0),spine=(4,0,0),chest=(6,0,0),neck=(6,0,0),head=(4,0,0),thighL=(-68,6,6),thighR=(-68,-4,-3),shinL=(58,0,0),shinR=(48,0,0),footL=(6,0,0),footR=(10,0,0),uparmL=(-46,0,-44),uparmR=(-46,0,44),forearmL=(-38,-16,0),forearmR=(-38,16,0))
keys('drive',[(0,dr,(0,0,0)),(.5,dr,(0,0,0))],True)
sl=pose(hips=(-52,0,14),spine=(12,0,0),chest=(14,0,0),neck=(14,0,0),head=(12,0,0),thighR=(-36,0,-4),shinR=(6,0,0),footR=(-12,0,0),thighL=(-52,18,12),shinL=(98,0,0),footL=(20,0,0),uparmL=(34,0,18),uparmR=(-20,0,-30),forearmL=(-20,0,0),forearmR=(-40,0,0))
keys('slide',[(0,r0,(0,hy-.12,0)),(.2,sl,(0,.20,0)),(.75,sl,(0,.17,0)),(1.15,r0,(0,hy-.13,0))],hit=.3)
c0=pose(uparmL=(-30,0,60),uparmR=(-30,0,-60),forearmL=(-30,0,20),forearmR=(-30,0,-20),chest=(-12,0,0),spine=(-6,0,0),head=(-14,0,0),thighL=(-14,0,3),shinL=(20,0,0),thighR=(6,0,-3),shinR=(18,0,0))
c1=pose(uparmL=(-60,0,75),uparmR=(-60,0,-75),forearmL=(-60,0,10),forearmR=(-60,0,-10),chest=(-6,0,0),head=(-16,0,0),thighL=(-60,0,4),shinL=(90,0,0),thighR=(10,0,-3),shinR=(30,0,0),footR=(30,0,0))
keys('celebrate',[(0,c0,(0,hy-.03,0)),(.35,c1,(0,hy+.22,0)),(.7,c0,(0,hy-.03,0)),(1.05,c1,(0,hy+.22,0)),(1.4,c0,(0,hy-.03,0))],True)
def dive(s):
    L,R=('L','R') if s>0 else('R','L')
    d=pose(**{'hips':(4,0,-78*s),'spine':(0,0,8*s),'uparm'+L:(-10,0,118*s),'uparm'+R:(-70,0,-60*s),'forearm'+R:(-30,0,0),'thigh'+L:(-22,0,0),'shin'+L:(40,0,0),'thigh'+R:(-8,0,-10*s),'shin'+R:(12,0,0),'head':(0,0,20*s)})
    keys('dive'+L,[(0,r0,(0,hy-.13,0)),(.14,pose(**{'hips':(8,0,-22*s),'uparm'+L:(-20,0,60*s),'uparm'+R:(-50,0,-30*s),'thigh'+R:(-60,0,0),'shin'+R:(95,0,0),'thigh'+L:(-30,0,0),'shin'+L:(60,0,0)}),(.1*s,hy-.22,0)),(.42,d,(.25*s,.95,0)),(.72,d,(.35*s,.2,0)),(1.05,d,(.35*s,.17,0)),(1.6,r0,(0,hy-.13,0))],hit=.4)
dive(1);dive(-1)
ge=pose(hips=(20,0,0),spine=(18,0,0),uparmL=(-60,0,-30),forearmL=(-30,0,0),uparmR=(-20,0,20),thighR=(-80,0,-6),shinR=(80,0,0),thighL=(-10,0,4),shinL=(24,0,0))
keys('enter',[(0,i0,(0,hy,0)),(.35,ge,(0,hy-.12,0)),(.7,dr,(0,.62,0))])
buf=b'';meta=dict(bones=BONES,fps=30,rest=[T[x].tolist() for x in BONES],clips={})
for k,c in CL.items():
    q=np.round(c.pop('q')*32767).astype('<i2').tobytes();h=c.pop('h').astype('<f4').tobytes();N=len(h)//12;pad=b'\0'*(-len(q)%4);meta['clips'][k]=dict(n=N,q=len(buf),h=len(buf)+len(q)+len(pad),**c);buf+=q+pad+h
open(OUT+'/anims.bin','wb').write(buf);json.dump(meta,open(OUT+'/anims.json','w'));print(len(buf))
