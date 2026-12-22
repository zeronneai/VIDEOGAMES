"""RETA - personajes. Blender (bpy) + numpy.
Cuerpo base: MakeHuman (CC0). Encima se genera la ropa, tachones, pelo y textura de piel.
Uso: MH=/ruta/makehuman/makehuman/data python3 build_characters.py
"""
import bpy, json, os, sys, math, numpy as np, cv2
from mathutils import Vector
MH=os.environ['MH']; OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets')
P=dict(skin=0,eye=1,shirt=2,shorts=3,socks=4,shoe=5,sole=6,trim=7,lash=8)   # ids de parte (atributo color.r*16)
# ---------- cargar base ----------
V=[];UV=[];F=[];FU=[];G=[];g=None
for l in open(MH+'/3dobjs/base.obj'):
    t=l.split()
    if not t: continue
    if t[0]=='v': V.append([float(x) for x in t[1:4]])
    elif t[0]=='vt': UV.append([float(x) for x in t[1:3]])
    elif t[0]=='g': g=t[1]
    elif t[0]=='f':
        a=[x.split('/') for x in t[1:]]
        F.append([int(x[0])-1 for x in a]); FU.append([int(x[1])-1 for x in a]); G.append(g)
V=np.array(V);UV=np.array(UV);G=np.array(G)
F=np.array([f if len(f)==4 else f+[f[-1]] for f in F]);FU=np.array([f if len(f)==4 else f+[f[-1]] for f in FU])
def target(n):
    d=np.zeros_like(V)
    for l in open(f'{MH}/targets/macrodetails/{n}.target'):
        t=l.split()
        if len(t)==4 and t[0][0]!='#': d[int(t[0])]=[float(x) for x in t[1:]]
    return d
skel=json.load(open(MH+'/rigs/default.mhskel'));wts=json.load(open(MH+'/rigs/default_weights.mhw'))['weights']
MAP={'root':'hips','spine05':'hips','spine04':'spine','spine03':'spine','spine02':'chest','spine01':'chest','neck01':'neck','neck02':'neck','head':'head'}
for s in 'LR':
    MAP.update({f'pelvis.{s}':'hips',f'breast.{s}':'chest',f'clavicle.{s}':f'shoulder{s}',f'shoulder01.{s}':f'shoulder{s}',f'upperarm01.{s}':f'uparm{s}',f'lowerarm01.{s}':f'forearm{s}',
     f'wrist.{s}':f'hand{s}',f'upperleg01.{s}':f'thigh{s}',f'lowerleg01.{s}':f'shin{s}',f'foot.{s}':f'foot{s}'})
def mapped(b):
    if b.startswith('toe'): return 'toe'+b[-1]
    while b not in MAP: b=skel['bones'][b]['parent']
    return MAP[b]
HEADB=dict(hips='spine05',spine='spine04',chest='spine02',neck='neck01',head='head')
for s in 'LR': HEADB.update({f'shoulder{s}':f'clavicle.{s}',f'uparm{s}':f'upperarm01.{s}',f'forearm{s}':f'lowerarm01.{s}',f'hand{s}':f'wrist.{s}',f'thigh{s}':f'upperleg01.{s}',f'shin{s}':f'lowerleg01.{s}',f'foot{s}':f'foot.{s}',f'toe{s}':f'toe2-1.{s}'})
PAR=dict(hips=None,spine='hips',chest='spine',neck='chest',head='neck')
for s in 'LR': PAR.update({f'shoulder{s}':'chest',f'uparm{s}':f'shoulder{s}',f'forearm{s}':f'uparm{s}',f'hand{s}':f'forearm{s}',f'thigh{s}':'hips',f'shin{s}':f'thigh{s}',f'foot{s}':f'shin{s}',f'toe{s}':f'foot{s}'})
BONES=list(PAR)
W=np.zeros((len(V),len(BONES)))
raw={}
for b,l in wts.items():
    raw[b]=l; bi=BONES.index(mapped(b))
    for i,w in l: W[int(i),bi]+=w
W[W.sum(1)==0,BONES.index('head')]=1; W/=W.sum(1,keepdims=True)
def rawmask(keys):
    m=np.zeros(len(V))
    for b,l in raw.items():
        if any(b.startswith(k) for k in keys):
            for i,w in l: m[int(i)]+=w
    return m
TRI=lambda q:np.concatenate([q[:,[0,1,2]],q[:,[0,2,3]]])
def normals(v,q):
    t=TRI(q);n=np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]]);N=np.zeros_like(v)
    for k in range(3): np.add.at(N,t[:,k],n)
    return N/np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12)
def edges(q):
    e=np.concatenate([q[:,[0,1]],q[:,[1,2]],q[:,[2,3]],q[:,[3,0]]]);e=e[e[:,0]!=e[:,1]];return np.unique(np.sort(e,1),axis=0)
def smooth(v,q,it,lam=.5,mask=None):
    e=edges(q);v=v.copy();c=np.zeros(len(v));np.add.at(c,e[:,0],1);np.add.at(c,e[:,1],1);c=np.maximum(c,1)
    for _ in range(it):
        s=np.zeros_like(v);np.add.at(s,e[:,0],v[e[:,1]]);np.add.at(s,e[:,1],v[e[:,0]])
        d=(s/c[:,None]-v)*lam
        if mask is not None:d*=mask[:,None]
        v+=d
    return v
def smoothstep(a,b,x): t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def noise3(p,s):
    p=p*s;return (np.sin(p[...,0]*1.7+np.sin(p[...,1]*2.3))+np.sin(p[...,1]*1.9+np.sin(p[...,2]*2.1)+1)+np.sin(p[...,2]*2.2+np.sin(p[...,0]*1.8)+2))/3

class Piece:
    def __init__(s,v,q,uv,w,part,loose,trim=None): s.v,s.q,s.uv,s.w,s.part,s.loose=v,q,uv,w,part,loose;s.trim=np.ones(len(v)) if trim is None else trim
def compact(v,q,w,part,loose,uvq=None,uvv=None,trim=None):
    """uvq: uv por esquina; uvv: uv por vertice"""
    ids,inv=np.unique(q,return_inverse=True);inv=inv.reshape(q.shape)
    return Piece(v[ids],inv,(uvq if uvq is not None else uvv[ids][inv]),w[ids],(np.full(len(q),part) if np.isscalar(part) else part),loose[ids] if not np.isscalar(loose) else np.full(len(ids),float(loose)),None if trim is None else trim[ids])

def shape(mix,gender,muscle,weight):
    v=V.copy()
    for k,a in mix.items(): v+=a*target(f'{k}-{gender}-young')
    m={'maxmuscle':max(0,muscle),'averagemuscle':1-abs(muscle),'minmuscle':max(0,-muscle)}
    w={'maxweight':max(0,weight),'averageweight':1-abs(weight),'minweight':max(0,-weight)}
    for mk,ma in m.items():
        for wk,wa in w.items():
            if ma*wa>0: v+=ma*wa*target(f'universal-{gender}-young-{mk}-{wk}')
    v*=.1; b=np.unique(F[G=='body']); v[:,1]-=v[b,1].min(); 
    s=(1.80 if gender=='male' else 1.68)/v[b,1].max(); v*=s
    return v

def joints(v):
    J={}
    for b in BONES:
        J[b]=v[np.array(skel['joints'][skel['bones'][HEADB[b]]['head']])].mean(0)
    return J

def uvplanar(v,n):  # frente 0..0.5, espalda 0.5..1
    u=np.clip((v[:,0]+.45)/.9,0,1)*.5; back=n[:,2]<0
    u=np.where(back,1-u,u); return np.stack([u,np.clip((v[:,1]-.75)/.85,0,1)],1)
def planar_corner(v,q):
    c=v[q]; fn=np.cross(c[:,1]-c[:,0],c[:,2]-c[:,0]); u=np.clip((c[...,0]+.45)/.9,0,1)*.5
    u=np.where((fn[:,2]<0)[:,None],1-u,u); return np.stack([u,np.clip((c[...,1]-.75)/.85,0,1)],-1)

def boundary(q):
    e=np.concatenate([q[:,[0,1]],q[:,[1,2]],q[:,[2,3]],q[:,[3,0]]]);e=e[e[:,0]!=e[:,1]];u,c=np.unique(np.sort(e,1),axis=0,return_counts=True);m=np.zeros(len(V),bool);m[u[c==1]]=True;return m
def smooth_boundary(v,q,bd,it):
    e=edges(q);e=e[bd[e[:,0]]&bd[e[:,1]]];c=np.zeros(len(v));np.add.at(c,e[:,0],1);np.add.at(c,e[:,1],1);v=v.copy()
    for _ in range(it):
        s=np.zeros_like(v);np.add.at(s,e[:,0],v[e[:,1]]);np.add.at(s,e[:,1],v[e[:,0]]);k=c>1;v[k]+=(s[k]/c[k][:,None]-v[k])*.5
    return v

def make(v,outfit):
    J=joints(v);bf=G=='body';Q=F[bf];QU=UV[FU[bf]];n=normals(v,Q);B={b:i for i,b in enumerate(BONES)}
    y=v[:,1];hipy=J['thighL'][1];kneey=J['shinL'][1];anky=J['footL'][1]
    arm=np.zeros(len(v))  # 0 hombro 1 codo 2 muneca
    for s in 'LR':
        a,b,c=J['uparm'+s],J['forearm'+s],J['hand'+s];sel=(W[:,[B['uparm'+s],B['forearm'+s],B['hand'+s]]].sum(1)>.5)
        t1=((v-a)@(b-a))/((b-a)@(b-a));t2=((v-b)@(c-b))/((c-b)@(c-b))
        arm[sel]=np.where(t1<1,np.clip(t1,0,1),1+np.clip(t2,0,2))[sel]
    armw=sum(W[:,B[k+s]] for k in('uparm','forearm','hand') for s in 'LR');legw=sum(W[:,B[k+s]] for k in('thigh','shin','foot','toe') for s in 'LR')
    headw=W[:,B['head']]+W[:,B['neck']]
    crotch=J['thighL'][1]-.085
    armp=lambda t,s:np.where((t<1)[:,None],J['uparm'+s]+(J['forearm'+s]-J['uparm'+s])*np.minimum(t,1)[:,None],J['forearm'+s]+(J['hand'+s]-J['forearm'+s])*(t-1)[:,None])
    sleeve={'kit':.72,'tee':.62,'hoodie':1.97}[outfit]
    fall=lambda m:m[Q].all(1)
    pieces=[]
    # ---- camiseta ----
    neckline=J['neck'][1]+.012+.05*smoothstep(.05,-.08,v[:,2]) 
    torso=(armw<=.5)&(y>crotch+.015)&(y<neckline+ (0.03 if outfit=='hoodie' else 0))
    sm=torso|((armw>.5)&(arm<sleeve))
    sf=fall(sm)
    base=v+n*.012; sv=smooth(base,Q[sf],14 if outfit!='hoodie' else 20,.5,mask=np.where(y>neckline-.05,.25,1.))
    hem=smoothstep(J['chest'][1]+.05,crotch,y)*(armw<.5); fit={'kit':.012,'tee':.012,'hoodie':.022}[outfit]
    nh=n.copy();nh[:,1]=0;nh/=np.maximum(np.linalg.norm(nh,axis=1,keepdims=True),1e-6)
    out=np.stack([v[:,0]*1.1,0*y,v[:,2]-J['hips'][2]],1);out/=np.maximum(np.linalg.norm(out,axis=1,keepdims=True),1e-6)
    sv+=n*fit+out*(hem*.026)[:,None]
    aw=(armw>.5)*smoothstep(.1,sleeve,arm);sv+=n*(aw*(.018 if outfit!='hoodie' else .008))[:,None]
    sv+=n*(noise3(v,24)*.0014*(.3+hem+aw))[:,None]
    loose=np.clip(hem*1.0+aw*(.7 if outfit!='hoodie' else .15)+.12,0,1)*(headw<.3)
    fq=Q[sf];bd=boundary(fq);isarm=armw>.5
    # bordes limpios: cada vertice del borde se recorre a la linea exacta
    nk=bd&(headw+W[:,B['chest']]+W[:,B['shoulderL']]+W[:,B['shoulderR']]>.5)&(y>J['chest'][1]+.1)&~isarm;sv[nk,1]=neckline[nk]+.004
    he=bd&~isarm&(y<J['spine'][1]);sv[he,1]=crotch+.012
    for s in 'LR':
        k=bd&isarm&(v[:,0]*(1 if s=='L' else -1)>0);sl=np.full(k.sum(),sleeve);sv[k]=v[k]+n[k]*(.02 if outfit!='hoodie' else .013)+armp(sl,s)-armp(arm[k],s)
    sv=smooth_boundary(sv,fq,bd,3)
    ln=np.linalg.norm(J['forearmL']-J['uparmL']);trim=np.minimum(np.where(isarm,(sleeve-arm)*ln,1),np.where(isarm,1,(neckline-y)));trim[nk]=0;trim[bd&isarm]=0
    sp=compact(sv,fq,W,P['shirt'],loose,uvq=planar_corner(v,fq),trim=np.clip(trim/.06,0,1));pieces.append(sp)
    # ---- short / pantalon ----
    top=crotch+.13; low={'kit':kneey+.075,'tee':anky+.035,'hoodie':anky+.055}[outfit]
    pm=(armw<.3)&(y<top)&(y>low); pf=fall(pm); pv=smooth(v+n*.009,Q[pf],10); 
    leg=smoothstep(crotch,low,y); c=np.where(v[:,0]>0,J['shinL'][0],J['shinR'][0]);cz=J['shinL'][2]
    lo=np.stack([v[:,0]-c,0*y,v[:,2]-cz],1);lo/=np.maximum(np.linalg.norm(lo,axis=1,keepdims=True),1e-6)
    pv+=n*.006+lo*(leg*{'kit':.034,'tee':.02,'hoodie':.022}[outfit])[:,None]*np.where((v[:,0]*lo[:,0]<0),.45,1)[:,None]
    pv+=n*(noise3(v,20)*.0016*(.3+leg))[:,None]
    if outfit!='kit':
        pinch=smoothstep(low+.05,low,y)*(1 if outfit=='hoodie' else .2); pv=pv*(1-pinch[:,None]*.75)+(v+n*.014)*(pinch[:,None]*.75)
    pq=Q[pf];pb=boundary(pq)&(y<crotch);pv[pb,1]=low;pv=smooth_boundary(pv,pq,pb,3);trim=np.where(pb,0,np.clip((y-low)/.06,0,1)) if outfit!='tee' else np.ones(len(v))
    pieces.append(compact(pv,pq,W,P['shorts'],np.clip(leg*(.9 if outfit=='kit' else .35),0,1),uvq=planar_corner(v,pq),trim=trim))
    # ---- calcetas ----
    footw=sum(W[:,B[k+s]] for k in('foot','toe') for s in 'LR')
    if outfit=='kit':
        km=(legw>.5)&(y<kneey-.05)&(y>anky-.03);kf=fall(km);kv=v+n*(.004+.006*smoothstep(kneey-.075,kneey-.055,y)+.004*smoothstep(anky+.05,kneey-.1,y)*(v[:,2]>cz))[:,None]
        kq=Q[kf];kb=boundary(kq)&(y>kneey-.15);kv[kb,1]=kneey-.052;pieces.append(compact(kv,kq,W,P['socks'],0,uvq=planar_corner(v,kq),trim=np.where(kb,0,np.clip((kneey-.052-y)/.06,0,1))))
    # ---- tachones: remesh con voxeles en Blender ----
    for s in 'LR':
        fm=(W[:,B['foot'+s]]+W[:,B['toe'+s]]>.4)&(y<anky+.03)
        fqf=fall(fm);p=compact(v+n*.0055,Q[fqf],W,0,0,uvv=np.zeros((len(v),2)))
        me=bpy.data.meshes.new('t');me.from_pydata(p.v.tolist(),[],[list(dict.fromkeys(q)) for q in p.q.tolist()]);ob=bpy.data.objects.new('t',me);bpy.context.collection.objects.link(ob)
        import bmesh;bm=bmesh.new();bm.from_mesh(me);bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary]);bm.to_mesh(me);bm.free()
        bpy.context.view_layer.objects.active=ob
        m=ob.modifiers.new('r','REMESH');m.mode='VOXEL';m.voxel_size=.0065
        m=ob.modifiers.new('s','SMOOTH');m.factor=.6;m.iterations=9
        m=ob.modifiers.new('d','DECIMATE');m.ratio=.22
        dg=bpy.context.evaluated_depsgraph_get();me2=bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        vv=np.array([x.co[:] for x in me2.vertices]);me2.calc_loop_triangles();tt=np.array([t.vertices[:] for t in me2.loop_triangles])
        cen=vv.mean(0);vv[:,0]=cen[0]+(vv[:,0]-cen[0])*1.04;vv[:,2]=cen[2]+(vv[:,2]-cen[2])*1.05
        z=(vv[:,2]-vv[:,2].min())/np.ptp(vv[:,2]);vv[:,1]=np.where(vv[:,1]<.02,.004+vv[:,1]*.35+.012*smoothstep(.86,1,z),vv[:,1])
        dd=((vv[:,None]-p.v[None])**2).sum(-1).argmin(1);tq=np.concatenate([tt,tt[:,2:]],1)
        yy=vv[tq].mean(1)[:,1];part=np.where(yy<.0155,P['sole'],P['shoe'])
        c3=vv[tq];uvq=np.stack([(c3[...,2]-vv[:,2].min())/np.ptp(vv[:,2]),np.clip(c3[...,1]/.13,0,1)],-1)
        pieces.append(Piece(vv,tq,uvq,p.w[dd],part,np.zeros(len(vv))));bpy.data.objects.remove(ob)
    # ---- piel visible ----
    hid=((torso)&(y<neckline-.03))|((armw>.5)&(arm<sleeve-.12))|((armw<.3)&(y<top)&(y>low+(.045 if outfit=='kit' else -.01)))|((footw>.4)&(y<anky+.0))
    if outfit=='kit': hid|=(legw>.5)&(y<kneey-.075)
    else: hid|=(legw>.5)&(y<low+.05)&(y<anky-.01)
    kf=~hid[Q].all(1); pieces.append(compact(v,Q[kf],W,P['skin'],0,uvq=QU[kf]))
    # ---- ojos y pestanas ----
    for side in 'lr':
        ef=G==f'helper-{side}-eye';q=F[ef];ids=np.unique(q);c=v[ids].mean(0);r=np.ptp(v[ids],axis=0).max()/2
        uvv=np.zeros((len(v),2));uvv[:,0]=(v[:,0]-c[0])/r*.5+.5;uvv[:,1]=(v[:,1]-c[1])/r*.5+.5
        back=(v[q].mean(1)[:,2]>c[2]-r*.3);pieces.append(compact(v,q[back],W,P['eye'],0,uvv=uvv))
        for k in sorted('12',key=lambda k:-v[np.unique(F[G==f'helper-{side}-eyelashes-{k}'])][:,1].mean())[:1]:
            lf=G==f'helper-{side}-eyelashes-{k}';pieces.append(compact(v,F[lf],W,P['lash'],0,uvv=np.zeros((len(v),2))))
    return pieces,J

def toblender(name,pieces,J,arm,ratio=1):
    off=0;tr=[];vs=[];fs=[];uv=[];ws=[];pt=[];ls=[]
    for p in pieces:
        vs.append(p.v);fs.append(p.q+off);uv.append(p.uv);ws.append(p.w);pt.append(p.part);ls.append(p.loose);tr.append(p.trim);off+=len(p.v)
    vs=np.concatenate(vs);fs=np.concatenate(fs);uv=np.concatenate(uv);ws=np.concatenate(ws);pt=np.concatenate(pt);ls=np.concatenate(ls);tr=np.concatenate(tr)
    me=bpy.data.meshes.new(name);faces=[list(dict.fromkeys(f)) for f in fs.tolist()];keep=[i for i,f in enumerate(faces) if len(f)>2]
    me.from_pydata(np.stack([vs[:,0],-vs[:,2],vs[:,1]],1).tolist(),[],[faces[i] for i in keep])
    ul=me.uv_layers.new(name='UVMap');ca=me.color_attributes.new('Col','FLOAT_COLOR','CORNER')
    U=[];C=[]
    for i in keep:
        f=fs[i].tolist()
        for vi in faces[i]:
            U+=uv[i][f.index(vi)].tolist();C+=[pt[i]/16,ls[vi],tr[vi],1]
    ul.data.foreach_set('uv',U);ca.data.foreach_set('color',C)
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
    for bi,b in enumerate(BONES):
        vg=ob.vertex_groups.new(name=b);idx=np.nonzero(ws[:,bi]>.01)[0]
        for i in idx.tolist(): vg.add([i],float(ws[i,bi]),'REPLACE')
    if ratio<1:
        bpy.context.view_layer.objects.active=ob;m=ob.modifiers.new('d','DECIMATE');m.ratio=ratio;m.delimit={'UV'} if False else set();bpy.ops.object.modifier_apply(modifier='d')
    ob.parent=arm;m=ob.modifiers.new('a','ARMATURE');m.object=arm
    print(name,len(me.vertices),len(me.polygons));return ob
def armature(name,J):
    ar=bpy.data.armatures.new(name);ob=bpy.data.objects.new(name,ar);bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob
    bpy.ops.object.mode_set(mode='EDIT')
    for b in BONES:
        e=ar.edit_bones.new(b);p=J[b];e.head=(p[0],-p[2],p[1]);e.tail=(p[0],-p[2],p[1]+.08);e.roll=0
        if PAR[b]: e.parent=ar.edit_bones[PAR[b]]
    bpy.ops.object.mode_set(mode='OBJECT');return ob
def hair(v,J,style):
    Q=F[G=='body'];n=normals(v,Q);h=J['head'];y=v[:,1];top=v[np.unique(Q),1].max();x=v[:,0];z=v[:,2]
    f=np.abs(x)/.075;ey=v[np.unique(F[G=='helper-l-eye'])].mean(0)
    front=ey[1]+.062-.012*f**2; back=ey[1]-.045; zz=smoothstep(ey[2]-.045,ey[2]-.09,z)
    line=front*(1-zz)+back*zz; W_h=W[:,BONES.index('head')]>.5
    m=W_h&(y>line-.012)&~((np.abs(x)>.062)&(y<ey[1]+.01)&(z>ey[2]-.105)&(z<ey[2]-.05))
    f_=Q[m[Q].all(1)];up=smoothstep(line,line+.05,y);t=smoothstep(ey[1]+.04,top,y)
    th={'short':.004+.014*t,'curly':.0045+.034*smoothstep(ey[1]+.035,ey[1]+.085,y),'long':.007+.018*up,'cap':.009+.010*t}[style]
    nn=np.zeros_like(y)
    if style=='curly': nn=noise3(v,95)*.010*smoothstep(ey[1]+.03,ey[1]+.08,y)+noise3(v,48)*.008*smoothstep(ey[1]+.03,ey[1]+.08,y)
    if style=='short': nn=noise3(v*[1,1,.4],150)*.0025*t
    if style=='long': nn=noise3(v*[1,.25,1],120)*.003
    hv=v+n*((th+nn)*smoothstep(line-.012,line+.012,y)+.0008)[:,None]
    ids,inv=np.unique(f_,return_inverse=True);q=inv.reshape(f_.shape).tolist();vv=(hv-h)[ids].tolist()
    if style=='long': # cola de caballo
        base=len(vv);c0=np.array([0,ey[1]+.05-h[1],z[W_h].min()-h[2]+.005]);R=12
        for i in range(12):
            a=i/11;c=c0+np.array([0,.02*math.sin(a*3)-.24*a*a,-.055*math.sin(min(1,a*1.6)*1.57)]);r=.006+.027*math.sin(math.pi*min(1,(a+.08)*.93))**.7
            for k in range(R): vv.append((c+np.array([math.cos(k/R*6.283)*r,math.sin(k/R*6.283)*r*.4,math.sin(k/R*6.283)*r*.8])).tolist())
        for i in range(11):
            for k in range(R): q.append([base+i*R+k,base+i*R+(k+1)%R,base+(i+1)*R+(k+1)%R,base+(i+1)*R+k])
    if style=='cap': # visera
        base=len(vv);N=16;yb=ey[1]+.058-h[1];zf=ey[2]-h[2]+.018
        for r in range(6):
            for i in range(N+1):
                a=(i/N-.5)*2;l=r/5;vv.append([a*(.078+.006*l),yb-.012*l-.022*a*a*(.6+.4*l),zf-.065*a*a+l*.075*math.sqrt(max(0,1-a**4))])
        for r in range(5):
            for i in range(N): q.append([base+r*(N+1)+i,base+r*(N+1)+i+1,base+(r+1)*(N+1)+i+1,base+(r+1)*(N+1)+i])
    me=bpy.data.meshes.new('hair_'+style);me.from_pydata([[a,-c,b] for a,b,c in vv],[],[list(dict.fromkeys(f)) for f in q]);me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    ob=bpy.data.objects.new('hair_'+style,me);bpy.context.collection.objects.link(ob)
    if style!='cap' :
        m=ob.modifiers.new('s','SUBSURF');m.levels=1
    return ob
def skin_texture(v):
    S=1024;Q=F[G=='body'];QU=UV[FU[G=='body']];n=normals(v,Q);pos=np.zeros((S,S,3),np.float32);nor=np.zeros((S,S,3),np.float32);lip=np.zeros((S,S),np.float32);hw=np.zeros((S,S),np.float32)
    lipm=np.clip(rawmask(['oris'])*1.0,0,1);cov=np.zeros((S,S),np.uint8);H=W[:,BONES.index('head')]
    for tri in([0,1,2],[0,2,3]):
        for q,u in zip(Q[:,tri],QU[:,tri]):
            p=u*[S,-S]+[0,S];x0,y0=np.floor(p.min(0)).astype(int)-1;x1,y1=np.ceil(p.max(0)).astype(int)+2;x0=max(x0,0);y0=max(y0,0);x1=min(x1,S);y1=min(y1,S)
            if x1<=x0 or y1<=y0: continue
            gx,gy=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5);d=(p[1,0]-p[0,0])*(p[2,1]-p[0,1])-(p[2,0]-p[0,0])*(p[1,1]-p[0,1])
            if abs(d)<1e-9: continue
            b=((gx-p[0,0])*(p[2,1]-p[0,1])-(p[2,0]-p[0,0])*(gy-p[0,1]))/d;c=((p[1,0]-p[0,0])*(gy-p[0,1])-(gx-p[0,0])*(p[1,1]-p[0,1]))/d;a=1-b-c
            k=(a>-.25)&(b>-.25)&(c>-.25)&((cov[y0:y1,x0:x1]==0)|((a>=0)&(b>=0)&(c>=0)))
            bc=np.stack([a,b,c],-1)[k];ii=(gy[k].astype(int),gx[k].astype(int));pos[ii]=bc@v[q];nor[ii]=bc@n[q];lip[ii]=bc@lipm[q];hw[ii]=bc@H[q];cov[ii]=1
    rng=np.random.default_rng(3);e=v[np.unique(F[G=='helper-l-eye'])].mean(0);x=np.abs(pos[...,0]);yy=pos[...,1];z=pos[...,2]
    nz=lambda s:cv2.resize(rng.normal(0,1,(s,s)).astype(np.float32),(S,S),interpolation=cv2.INTER_CUBIC)
    col=np.ones((S,S,3),np.float32)*[.93,.90,.88];col*=(1+.022*nz(64)+.018*nz(256)+.02*nz(1024))[...,None]
    face=hw>.6
    def tint(m,c): nonlocal col; m=np.clip(m,0,1)[...,None];col=col*(1-m)+col*np.array(c)*m
    red=np.exp(-(((x-.043)/.022)**2+((yy-(e[1]-.042))/.022)**2))*(z>e[2]-.05)*face;tint(red*.55,[1,.80,.76])
    nose=np.exp(-((x/.017)**2+((yy-(e[1]-.04))/.014)**2))*(z>e[2]+.0)*face;tint(nose*.5,[1,.80,.76])
    # labios: buscar centro por pesos
    lv=np.nonzero(lipm>.6)[0];lc=v[lv].mean(0) if len(lv) else e-np.array([0,.07,0])
    L=smoothstep(1.12,.85,np.sqrt((x/.0255)**2+((yy-lc[1])/(.0098*(1.15-.3*(x/.025))))**2))*(z>e[2]-.03)*face;tint(L*.8,[.92,.62,.60])
    line=np.exp(-((yy-lc[1]-.0006)/.0011)**2)*smoothstep(.026,.02,x)*(z>e[2]-.03)*face;tint(line*.75,[.5,.32,.32])
    # cejas con pelitos
    t=np.clip((x-.013)/.042,0,1);by=e[1]+.0195+.0075*np.sin(t*2.2)-.006*t**3;thk=.0056*(1-.62*t)
    hairn=.55+.6*nz(700);B=smoothstep(1.25,.35,np.abs(yy-by)/thk)*(x>.010)*(x<.057)*(z>e[2]-.03)*face*np.clip(.8+.22*nz(900),.45,1.1);tint(cv2.GaussianBlur(B.astype(np.float32),(0,0),1.1)*.85,[.20,.15,.13])
    # sombra de barba
    st=face*(yy<lc[1]+.024)*smoothstep(e[2]-.12,e[2]-.06,z)*(yy>lc[1]-.075);st=cv2.GaussianBlur(st.astype(np.float32),(0,0),6)*(1-L);tint(st*(.24+.16*np.clip(nz(1024),0,2)),[.62,.60,.62])
    # parpados y cuencas
    ld=np.exp(-(((x-e[0])/.021)**2+((yy-e[1])/.013)**2))*face*(z>e[2]-.03);tint(ld*.5,[.78,.66,.64])
    # rapado: base oscura del cuero cabelludo
    f=x/.075;front=e[1]+.062-.012*f**2;zz=smoothstep(e[2]-.045,e[2]-.09,z);hl=front*(1-zz)+(e[1]-.045)*zz
    ear=(x>.066)&(yy<e[1]+.012)&(z>e[2]-.11)&(z<e[2]-.05)
    sc=smoothstep(hl-.010,hl+.010,yy)*face*(~ear);tint(cv2.GaussianBlur(sc.astype(np.float32),(0,0),1.5)*(.72+.1*nz(1024)),[.24,.20,.19])
    col=np.clip(col,0,1);im=(col[...,::-1]*255).astype(np.uint8)
    im=np.where(cov[...,None]>0,im,cv2.inpaint(cv2.resize(im,(256,256)),cv2.resize(1-cov,(256,256),interpolation=cv2.INTER_NEAREST),3,cv2.INPAINT_TELEA).repeat(4,0).repeat(4,1))
    cv2.imwrite(OUT+'/skin.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,88])
def export(path):
    bpy.ops.export_scene.gltf(filepath=path,export_format='GLB',export_animations=False,export_skins=True,export_materials='NONE',export_apply=False,export_vertex_color='ACTIVE',export_all_vertex_colors=True,export_yup=True,export_def_bones=False,export_rest_position_armature=True)
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
VAR=dict(a=(dict(caucasian=.55,african=.25,asian=.2),'male',.55,-.05),b=(dict(african=1),'male',.6,-.15),c=(dict(asian=.7,caucasian=.3),'male',.1,.1),d=(dict(caucasian=1),'male',.25,.35),f=(dict(caucasian=.5,asian=.25,african=.25),'female',.2,-.1))
if __name__=='__main__':
    for k,(mix,gen,mu,we) in VAR.items():
        reset();v=shape(mix,gen,mu,we)
        J=joints(v);arm=armature('rig',J)
        for o in('kit','tee','hoodie'):
            pc,_=make(v,o)
            if k=='a': toblender(o+'_hi',pc,J,arm)
            toblender(o+'_lo',pc,J,arm,.30)
        export(f'{OUT}/char_{k}.glb')
        if k=='a':
            skin_texture(v);reset()
            for s in('short','curly','long','cap'): hair(v,J,s)
            bpy.ops.export_scene.gltf(filepath=OUT+'/hair.glb',export_format='GLB',export_materials='NONE',export_apply=True,export_animations=False)
