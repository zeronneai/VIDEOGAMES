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
    return relax(v)

def relax(v):
    # dedos relajados: cada falange gira sobre su articulacion
    v=v.copy();jt=lambda b,e='head':v[np.array(skel['joints'][skel['bones'][b][e]])].mean(0)
    for s in 'LR':
        k=jt(f'finger2-1.{s}');p=jt(f'finger5-1.{s}');w=jt(f'wrist.{s}');pn=np.cross(k-w,p-w);pn/=np.linalg.norm(pn)
        if pn[1]>0:pn=-pn
        for f in range(1,6):
            for g in range(1,4):
                b=f'finger{f}-{g}.{s}'
                if b not in skel['bones']:continue
                m=rawmask([f'finger{f}-{h}.{s}' for h in range(g,4)]);o=jt(b);d=jt(b,'tail')-o;d/=np.linalg.norm(d);ax=np.cross(d,pn);ax/=np.linalg.norm(ax);a=math.radians((10 if f==1 else 16+f*3.2)*(1 if g<3 else .8))
                x=v-o;r=x*math.cos(a)+np.cross(ax,x)*math.sin(a)+ax*(x@ax)[:,None]*(1-math.cos(a));v=v+(r-x)*np.clip(m,0,1)[:,None]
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

SYS=os.environ['SYS']
P.update(up=9,low=10,shoet=11,brow=12,lashc=13)
def mhclo(path):
    """lee un asset .mhclo de MakeHuman: ajuste baricentrico sobre el cuerpo"""
    d=os.path.dirname(path);ref=[];sc={};sect=None;dele=np.zeros(len(V),bool);objf=None
    for l in open(path,errors='ignore'):
        t=l.split()
        if not t or t[0][0]=='#':continue
        if t[0]=='verts':sect='v';continue
        if t[0]=='delete_verts':sect='d';continue
        if t[0]=='obj_file':objf=t[1];continue
        if t[0][1:]=='_scale':sc['xyz'.index(t[0][0])]=(int(t[1]),int(t[2]),float(t[3]));continue
        if sect=='v' and (t[0].isdigit()):ref.append([float(x) for x in t] if len(t)>=9 else [float(t[0])]*3+[1,0,0,0,0,0])
        elif sect=='d':
            q=' '.join(t).replace(' - ','-').split()
            for x in q:
                if '-' in x:a,b=x.split('-');dele[int(a):int(b)+1]=True
                elif x.isdigit():dele[int(x)]=True
        
    ref=np.array([r[:9] for r in ref]);uv=[];f=[];fu=[]
    for l in open(d+'/'+objf):
        t=l.split()
        if not t:continue
        if t[0]=='vt':uv.append([float(x) for x in t[1:3]])
        elif t[0]=='f':
            a=[x.split('/') for x in t[1:]];a=a if len(a)==4 else a+[a[-1]]
            if len(a)==4:f.append([int(x[0])-1 for x in a]);fu.append([int(x[1])-1 if len(x)>1 and x[1] else 0 for x in a])
    return dict(i=ref[:,:3].astype(int),w=ref[:,3:6],o=ref[:,6:9],sc=sc,f=np.array(f),fu=np.array(fu),uv=np.array(uv) if uv else np.zeros((1,2)),dele=dele)
_c={}
def fit(v,path):
    if path not in _c:_c[path]=mhclo(SYS+'/'+path)
    a=_c[path];s=np.array([abs(v[a['sc'][k][0]][k]-v[a['sc'][k][1]][k])/a['sc'][k][2] for k in range(3)])
    p=(v[a['i']]*a['w'][...,None]).sum(1)+a['o']*s;w=(W[a['i']]*np.clip(a['w'],0,None)[...,None]).sum(1);w/=np.maximum(w.sum(1,keepdims=True),1e-9);return p,w,a
def comps(q,n):
    par=np.arange(n)
    def fd(x):
        while par[x]!=x:par[x]=par[par[x]];x=par[x]
        return x
    for a,b in edges(q):
        a,b=fd(a),fd(b)
        if a!=b:par[a]=b
    return np.array([fd(i) for i in range(n)])
def bnd(q,n):
    e=np.concatenate([q[:,[0,1]],q[:,[1,2]],q[:,[2,3]],q[:,[3,0]]]);e=e[e[:,0]!=e[:,1]];u,c=np.unique(np.sort(e,1),axis=0,return_counts=True);m=np.zeros(n,bool);m[u[c==1]]=True;return m
def sub(p,q,keep):
    ids,inv=np.unique(q[keep],return_inverse=True);return ids,inv.reshape(-1,4)
def armparam(v,p,w,J):
    B={b:i for i,b in enumerate(BONES)};arm=np.zeros(len(p));aw=np.zeros(len(p))
    for s in 'LR':
        a,b,c=J['uparm'+s],J['forearm'+s],J['hand'+s];ww=w[:,[B['uparm'+s],B['forearm'+s],B['hand'+s]]].sum(1);t1=((p-a)@(b-a))/((b-a)@(b-a));t2=((p-b)@(c-b))/((c-b)@(c-b));k=ww>.35
        arm[k]=np.where(t1<1,np.clip(t1,0,1),1+np.clip(t2,0,2))[k];aw+=ww
    return arm,aw
import drape as DR
def cloth(pc,v,outfit,k,J):
    # simula playera y short sobre el cuerpo; las variantes a y f ademas hornean pliegues y sombras
    q=F[G=='body'];tx=OUT+'/tex/'
    for p in pc:
        pt=int(p.part[0])
        if pt not in(P['shirt'],P['up'],P['shorts']):continue
        y=p.v[:,1]
        if pt==P['shorts']:pin=smoothstep(y.max()-.05,y.max()-.02,y);n=normals(p.v,p.q);nm='short_d' if k=='a' else None;g=.075
        else:
            nk=np.linalg.norm((p.v-J['neck'])*[1,.6,1],axis=1);pin=smoothstep(.135,.105,nk);nm=dict(kit='kit_d',tee='tee_d').get(outfit) if k=='a' else 'kitf_d' if k=='f' and outfit=='kit' else None;g=.045 if outfit=='kit' else .035
        bv=v if pt==P['shorts'] or outfit!='kit' else v+normals(v,q)*(.013*smoothstep(J['spine'][1]+.10,J['spine'][1]-.02,v[:,1]))[:,None]
        base=Piece(p.v,p.q,p.uv,p.w,p.part,p.loose,p.trim);nv,H=DR.drape(base,bv,q,pin,grow=g)
        if not np.isfinite(nv).all() or np.linalg.norm(nv-p.v,axis=1).max()>.25:print('  tela inestable, se queda la original');bpy.data.objects.remove(H);continue
        if nm:DR.bake(base,nv,H,tx+nm+'.webp',1024 if pt!=P['shorts'] else 512)
        bpy.data.objects.remove(H);p.v=nv
def scalp(v,J):
    # cuero cabelludo para el pelo por capas: r=largo (degradado a los lados), g=densidad en la orilla
    Q=F[G=='body'];n=normals(v,Q);h=J['head'];y=v[:,1];x=v[:,0];z=v[:,2];ey=v[np.unique(F[G=='helper-l-eye'])].mean(0);f=np.abs(x)/.075
    front=ey[1]+.060-.010*f**2;back=ey[1]-.052;zz=smoothstep(ey[2]-.045,ey[2]-.09,z);line=front*(1-zz)+back*zz
    side=smoothstep(.052,.066,np.abs(x))*smoothstep(ey[2]-.03,ey[2]-.05,z);line=np.where((side>0)&(z>ey[2]-.105),np.minimum(line,line*(1-side)+(ey[1]-.004)*side),line)
    Wh=W[:,BONES.index('head')]>.5;ear=(np.abs(x)>.069)&(y<ey[1]+.014)&(z>ey[2]-.115)&(z<ey[2]-.052);m=Wh&(y>line-.012)&~ear;fq=Q[m[Q].all(1)]
    top=y[Wh].max();ln=smoothstep(ey[1]+.012,ey[1]+.072,y+.012*smoothstep(ey[2]-.03,ey[2]-.1,z)*-1);sd=np.clip(smoothstep(.040,.060,np.abs(x))+smoothstep(ey[2]-.09,ey[2]-.13,z),0,1);dn=smoothstep(line-.010,line+.014+.052*sd,y)
    ids,inv=np.unique(fq,return_inverse=True);o=DR.obj('hair_scalp',(v+n*.0006-h)[ids],inv.reshape(fq.shape));ca=o.data.color_attributes.new('Col','FLOAT_COLOR','POINT');c=np.ones((len(ids),4));c[:,0]=ln[ids];c[:,1]=dn[ids];ca.data.foreach_set('color',c.reshape(-1));o.data.color_attributes.active_color=ca
    DR.act(o);s_=o.modifiers.new('s','SUBSURF');s_.levels=1;bpy.ops.object.modifier_apply(modifier='s');print('cuero',len(o.data.vertices))
def make(v,outfit,fem=False):
    J=joints(v);B={b:i for i,b in enumerate(BONES)};bf=G=='body';Q=F[bf];QU=UV[FU[bf]];n=normals(v,Q);y=v[:,1]
    kneey=J['shinL'][1];anky=J['footL'][1];crotch=J['thighL'][1]-.085;pieces=[];hide=np.zeros(len(v),bool)
    suit='clothes/female_casualsuit01/female_casualsuit01.mhclo' if fem else 'clothes/male_casualsuit05/male_casualsuit05.mhclo' if outfit=='hoodie' else 'clothes/male_casualsuit06/male_casualsuit06.mhclo'
    p,w,a=fit(v,suit);q=a['f'];uvq=a['uv'][a['fu']];cmp=comps(q,len(p));legw=sum(w[:,B[k+s]] for k in('thigh','shin','foot','toe') for s in 'LR')
    # pantalon = componentes conexos cuyo centro queda bajo la cintura
    lowc={c:(p[cmp==c,1].mean()<crotch+.06) for c in np.unique(cmp[q])};lowv=np.array([lowc.get(c,False) for c in cmp]);qlow=lowv[q].all(1)
    arm,aw=armparam(v,p,w,J)
    ups=~qlow;ids,qi=sub(p,q,ups);pu=p[ids].copy();wu=w[ids];bd=bnd(qi,len(ids));nu=normals(pu,qi)
    lowest=pu[:,1].min();hem=smoothstep(J['chest'][1]+.05,lowest,pu[:,1])*(aw[ids]<.5);ax=smoothstep(.15,.7,arm[ids])*(aw[ids]>.5)*(1 if outfit!='hoodie' else .12)
    if outfit=='kit':  # corte deportivo: mas suelta y un poco mas larga
        pu[:,1]-=hem**2*.03;rd=np.stack([pu[:,0]*1.1,0*hem,pu[:,2]-J['hips'][2]],1);rd/=np.maximum(np.linalg.norm(rd,axis=1,keepdims=True),1e-6);pu+=rd*(hem*.016)[:,None]+nu*(ax*.010)[:,None]
    # distancia al borde para ribetes
    from scipy.spatial import cKDTree
    B0=bd&((pu[:,1]>J['neck'][1]-.12)|(ax>.4)) if outfit!='hoodie' else np.zeros(len(pu),bool);trim=np.ones(len(pu))
    if B0.any():trim=np.clip(cKDTree(pu[B0]).query(pu)[0]/.06,0,1)
    loose=np.clip(hem*(1 if outfit!='hoodie' else .5)+ax*.7+.08,0,1)
    pieces.append(Piece(pu,qi,uvq[ups],wu,np.full(len(qi),P['shirt'] if outfit=='kit' else P['up']),loose,trim))
    if outfit!='kit':
        ids,qi=sub(p,q,qlow);pl=p[ids];leg=smoothstep(kneey+.1,anky,pl[:,1]);pieces.append(Piece(pl,qi,uvq[qlow],w[ids],np.full(len(qi),P['low']),leg*.35));hide|=a['dele']
        hide|=(y<crotch)&(y>anky+.02)&(sum(W[:,B[k+s]] for k in('uparm','forearm','hand') for s in 'LR')<.3)
    else:
        # short deportivo generado sobre el cuerpo + calcetas
        armw=sum(W[:,B[k+s]] for k in('uparm','forearm','hand') for s in 'LR');legB=sum(W[:,B[k+s]] for k in('thigh','shin','foot','toe') for s in 'LR')
        top=crotch+.15;low=kneey+.06;pm=(armw<.3)&(y<top)&(y>low);pf=pm[Q].all(1);pv=smooth(v+n*.009,Q[pf],10);leg=smoothstep(crotch,low,y);c=np.where(v[:,0]>0,J['shinL'][0],J['shinR'][0]);cz=J['shinL'][2]
        lo=np.stack([v[:,0]-c,0*y,v[:,2]-cz],1);lo/=np.maximum(np.linalg.norm(lo,axis=1,keepdims=True),1e-6);an=np.arctan2(lo[:,0],lo[:,2])
        pv+=n*.004+lo*(leg*(.036+.009*np.sin(an*5+np.sign(v[:,0])*1.1)+.004*np.sin(an*9+2)))[:,None]*np.where((v[:,0]*lo[:,0]<0),.5,1)[:,None];pq=Q[pf];pb=boundary(pq)&(y<crotch);pv[pb,1]=low;pv=smooth_boundary(pv,pq,pb,3)
        pieces.append(compact(pv,pq,W,P['shorts'],np.clip(leg*.9,0,1),uvq=planar_corner(v,pq),trim=np.where(pb,0,np.clip((y-low)/.06,0,1))))
        km=(legB>.5)&(y<kneey-.05)&(y>anky-.02);kf=km[Q].all(1);guard=np.exp(-((y-(kneey+anky)/2)/.09)**4)*(v[:,2]>cz+.0)*np.exp(-((v[:,0]-c)/.04)**2)
        kv=v+n*(.004+.006*smoothstep(kneey-.075,kneey-.055,y)+.007*guard)[:,None];kq=Q[kf];kb=boundary(kq)&(y>kneey-.15);kv[kb,1]=kneey-.052
        pieces.append(compact(kv,kq,W,P['socks'],0,uvq=planar_corner(v,kq),trim=np.where(kb,0,np.clip((kneey-.052-y)/.06,0,1))))
        hide|=((armw<.3)&(y<top)&(y>low+.04))|((legB>.5)&(y<kneey-.08))
        hide|=a['dele']&(y>crotch)&(armw<.45)
    # ---- tenis / tachones ----
    p,w,a=fit(v,'clothes/shoes05/shoes05.mhclo');q=a['f'];lim=anky+(.012 if outfit=='kit' else .05);keep=(p[q][...,1]<lim).all(1);p=p+normals(p,q)*.0015
    if outfit=='kit':
        st=p[:,1]<.018;p[~st,1]+=.004
    ids,qi=sub(p,q,keep);pieces.append(Piece(p[ids],qi,a['uv'][a['fu']][keep],w[ids],np.full(len(qi),P['shoet']),np.zeros(len(ids))))
    if outfit=='kit': # tacos
        ps=p[ids]
        for s in 'LR':
            k=(ps[:,0]>0)==(s=='L');pp=ps[k];z0,z1=pp[:,2].min(),pp[:,2].max();ft=pp[pp[:,1]<.03]
            for t,o in((.10,-.35),(.10,.35),(.24,0),(.56,-.55),(.56,.5),(.70,-.6),(.70,.55),(.86,-.3),(.86,.35)):
                z=z0+(z1-z0)*t;b=ft[np.abs(ft[:,2]-z)<.02];
                if len(b)<3:continue
                cx=(b[:,0].min()+b[:,0].max())/2+o*(b[:,0].max()-b[:,0].min())*.42;R=8;V8=np.array([[cx+math.cos(i/R*6.283)*r,yy,z+math.sin(i/R*6.283)*r] for yy,r in((.013,.0085),(-.003,.0055)) for i in range(R)]+[[cx,-.003,z]])
                fs=[[i,(i+1)%R,R+(i+1)%R,R+i] for i in range(R)]+[[R+i,R+(i+1)%R,2*R,2*R] for i in range(R)];ww=np.zeros((len(V8),len(BONES)));ww[:,B[('toe' if t>.65 else 'foot')+s]]=1;pieces.append(Piece(V8,np.array(fs),np.zeros((len(fs),4,2)),ww,np.full(len(fs),P['sole']),np.zeros(len(V8))))
    footw=sum(W[:,B[k+s]] for k in('foot','toe') for s in 'LR');hide|=(footw>.4)&(y<anky+.02)
    kf=~hide[Q].all(1);pieces.append(compact(v,Q[kf],W,P['skin'],0,uvq=QU[kf]))
    # ---- ojos, cejas, pestanas ----
    p,w,a=fit(v,'eyes/low-poly/low-poly.mhclo');q=a['f'];zc=[p[p[:,0]*s>0][:,2].mean() for s in(1,-1)];keep=p[q].mean(1)[:,2]>min(zc)-.002;ids,qi=sub(p,q,keep);pieces.append(Piece(p[ids],qi,a['uv'][a['fu']][keep],w[ids],np.full(len(qi),P['eye']),np.zeros(len(ids))))
    for f,o,pt in(('eyebrows/eyebrow012/eyebrow012.mhclo',0,'brow'),('eyelashes/eyelashes02/eyelashes02.mhclo',.5,'lashc')):
        p,w,a=fit(v,f);uvq=a['uv'][a['fu']].copy();uvq[...,0]=uvq[...,0]*.5+o;pieces.append(Piece(p,a['f'],uvq,w,np.full(len(a['f']),P[pt]),np.zeros(len(p))))
    return pieces,J
def hairs(v,J,styles):
    for k,f in styles.items():
        p,w,a=fit(v,f'hair/{f}/{f}.mhclo');h=J['head'];q=a['f'];p=p-h;me=bpy.data.meshes.new('hair_'+k);me.from_pydata([[x,-z,yy] for x,yy,z in p.tolist()],[],[list(dict.fromkeys(f)) for f in q.tolist()]);ul=me.uv_layers.new(name='UVMap');U=[]
        for f_,fu in zip(q.tolist(),a['fu'].tolist()):
            for vi in dict.fromkeys(f_):U+=a['uv'][fu[f_.index(vi)]].tolist()
        ul.data.foreach_set('uv',U);me.polygons.foreach_set('use_smooth',[True]*len(me.polygons));ob=bpy.data.objects.new('hair_'+k,me);bpy.context.collection.objects.link(ob)
def ao(pieces):
    from mathutils.bvhtree import BVHTree
    V0=[];F0=[];o=0
    for p in pieces:
        if p.part[0] in(P['brow'],P['lashc']):continue
        V0+=[Vector(x) for x in p.v.tolist()];F0+=[[i+o for i in dict.fromkeys(f)] for f in p.q.tolist()];o+=len(p.v)
    T=BVHTree.FromPolygons(V0,F0);r=np.random.default_rng(1);D=r.normal(size=(40,3));D/=np.linalg.norm(D,axis=1,keepdims=True)
    for p in pieces:
        n=normals(p.v,p.q);A=np.ones(len(p.v))
        for i,(x,m) in enumerate(zip(p.v,n)):
            h=t=0;o=Vector(x+m*.004)
            for d in D:
                c=d@m
                if c<.12:continue
                t+=c;q=T.ray_cast(o,Vector(d),.35)
                if q[0] is not None:h+=c*(1-q[3]/.35*.6)
            A[i]=1-h/max(t,1e-6)
        if p.part[0] in(P['brow'],P['lashc'],P['eye']):A[:]=1
        p.ao=smoothv(A,p.q)
def smoothv(a,q):
    return smooth(np.stack([a,a,a],1),q,2)[:,0]

def toblender(name,pieces,J,arm,ratio=1):
    off=0;tr=[];aa=[];vs=[];fs=[];uv=[];ws=[];pt=[];ls=[]
    for p in pieces:
        vs.append(p.v);fs.append(p.q+off);uv.append(p.uv);ws.append(p.w);pt.append(p.part);ls.append(p.loose);tr.append(p.trim);aa.append(getattr(p,'ao',np.ones(len(p.v))));off+=len(p.v)
    vs=np.concatenate(vs);fs=np.concatenate(fs);uv=np.concatenate(uv);ws=np.concatenate(ws);pt=np.concatenate(pt);ls=np.concatenate(ls);tr=np.concatenate(tr);aa=np.concatenate(aa)
    me=bpy.data.meshes.new(name);faces=[list(dict.fromkeys(f)) for f in fs.tolist()];keep=[i for i,f in enumerate(faces) if len(f)>2]
    me.from_pydata(np.stack([vs[:,0],-vs[:,2],vs[:,1]],1).tolist(),[],[faces[i] for i in keep])
    ul=me.uv_layers.new(name='UVMap');ca=me.color_attributes.new('Col','FLOAT_COLOR','CORNER')
    U=[];C=[]
    for i in keep:
        f=fs[i].tolist()
        for vi in faces[i]:
            U+=uv[i][f.index(vi)].tolist();C+=[pt[i]/16,ls[vi],tr[vi],aa[vi]]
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
        base=len(vv);N=16;yb=ey[1]+.058-h[1];zf=max(q[2] for q in vv if abs(q[0])<.02 and q[1]<yb+.03)-.012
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
MALE=dict(short='short01',quiff='short02',side='short04',afro='afro01')
if __name__=='__main__':
    import sys
    only=sys.argv[1] if len(sys.argv)>1 else 'abcdf'
    for k,(mix,gen,mu,we) in VAR.items():
        if k not in only:continue
        reset();fem=k=='f';v=shape(mix,gen,mu,we);J=joints(v);arm=armature('rig',J)
        for o in(('kit','tee','hoodie') if not fem else ('kit','tee')):
            pc,_=make(v,o,fem)
            if o!='hoodie':cloth(pc,v,o,k,J)
            ao(pc)
            if k=='a':toblender(o+'_hi',pc,J,arm)
            toblender(o+'_lo',pc,J,arm,.42)
        hairs(v,J,MALE if not fem else dict(tail='ponytail01',bob='bob01'))
        scalp(v,J)
        if k=='a':hair(v,J,'cap')
        export(f'{OUT}/char_{k}.glb')
