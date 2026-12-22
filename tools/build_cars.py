"""RETA - carros originales modelados por codigo en Blender (bpy)."""
import bpy,os,math,numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets')
MAT=['paint','glass','black','chrome','light_f','light_r','rim','tire','interior','plate','disc','caliper','signal']
def I(z,pts): # interpolacion suave monotona
    pts=sorted(pts);x=np.array([p[0] for p in pts]);y=np.array([p[1] for p in pts]);d=np.diff(y)/np.diff(x);m=np.zeros(len(x));m[1:-1]=np.where(d[1:]*d[:-1]>0,2*d[1:]*d[:-1]/(d[1:]+d[:-1]+1e-9),0);m[0]=d[0];m[-1]=d[-1]
    z=np.clip(z,x[0],x[-1]);i=np.clip(np.searchsorted(x,z)-1,0,len(x)-2);h=x[i+1]-x[i];t=(z-x[i])/h
    return (2*t**3-3*t**2+1)*y[i]+(t**3-2*t**2+t)*h*m[i]+(-2*t**3+3*t**2)*y[i+1]+(t**3-t**2)*h*m[i+1]
class Mesh:
    def __init__(s):s.v=[];s.f=[];s.m=[]
    def add(s,v,f,m):
        o=len(s.v);s.v+=[tuple(x) for x in v];s.f+=[[o+i for i in q] for q in f];s.m+=[MAT.index(m)]*len(f)
    def grid(s,P,m,flip=False,close=False):
        n,k=P.shape[:2];f=[]
        for i in range(n-1):
            for j in range(k if close else k-1):
                q=[i*k+j,i*k+(j+1)%k,(i+1)*k+(j+1)%k,(i+1)*k+j];f.append(q[::-1] if flip else q)
        s.add(P.reshape(-1,3),f,m)
    def lathe(s,prof,m,c=(0,0,0),seg=40,side=1): # eje x
        a=np.linspace(0,2*math.pi,seg,endpoint=False);P=np.array([[(c[0]+side*x,c[1]+r*math.cos(t),c[2]+r*math.sin(t)) for t in a] for x,r in prof]);s.grid(P,m,close=True,flip=side<0)
    def box(s,c,d,m,r=0,taper=1):
        x,y,z=[q/2 for q in d];V=np.array([(a*x*(taper if b>0 else 1),b*y,e*z) for a in(-1,1) for b in(-1,1) for e in(-1,1)]);
        if r:V=np.stack([V[:,0],V[:,1]*math.cos(r)-V[:,2]*math.sin(r),V[:,1]*math.sin(r)+V[:,2]*math.cos(r)],1)
        s.add(V+np.array(c),[[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]],m)
    def obj(s,name,sub=0,smooth=True):
        me=bpy.data.meshes.new(name);me.from_pydata([(x,-z,y) for x,y,z in s.v],[],s.f)
        for m in MAT:me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
        me.polygons.foreach_set('material_index',s.m);me.polygons.foreach_set('use_smooth',[smooth]*len(s.f));me.validate()
        ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);bpy.context.view_layer.objects.active=ob
        for o in bpy.data.objects:o.select_set(o==ob)
        if sub:
            q=ob.modifiers.new('s','SUBSURF');q.levels=sub;bpy.ops.object.modifier_apply(modifier='s')
        return ob
def bvh(obs):
    V=[];F=[]
    for o in obs:
        n=len(V);V+=[Vector((v.co.x,v.co.z,-v.co.y)) for v in o.data.vertices];F+=[[n+i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(V,F)
def car(name,p):
    L=p['L'];hl=L/2;wb=p['wb']/2;R=p['R'];zF,zR=p['zf'],p['zf']-p['wb'];N=46;zs=np.concatenate([[-hl,-hl+.03],np.linspace(-hl+.10,hl-.10,N-4),[hl-.03,hl]])
    top=I(zs,p['top']);w=I(zs,p['width']);sill=I(zs,p['sill']);S=[]
    for z,t,ww,s in zip(zs,top,w,sill):
        fl=p.get('flare',.03)*(math.exp(-((z-zF)/(R*1.15))**4)+math.exp(-((z-zR)/(R*1.15))**4));H=t-s;cr=p.get('crown',.035);waist=p.get('waist',.02)
        half=[(0,t+cr),(ww*.42,t+cr*.8),(ww*.74,t+cr*.25),(ww*.90+fl*.3,t-H*.045),(ww*.975+fl*.8,t-H*.17),(ww+fl,t-H*.34),(ww-waist+fl*1.1,t-H*.56),(ww-waist*.4+fl,t-H*.76),(ww-.025+fl*.5,s+H*.09),(ww*.9,s),(ww*.45,s-.01),(0,s-.01)]
        ring=half+[(-x,y) for x,y in half[-2:0:-1]];S.append([(x,y,z) for x,y in ring])
    S=np.array(S);b=Mesh();b.grid(S,'paint',close=True,flip=True);k=S.shape[1]
    for e,fl in((0,False),(-1,True)): # tapas
        c=S[e].mean(0);b.add(list(S[e])+[c],[[j,(j+1)%k,k][::(-1 if fl else 1)] for j in range(k)],'paint')
    body=b.obj('b',1)
    # cabina
    g=p['cab'];M=26;cz=np.linspace(g['z0'],g['z1'],M);u=np.linspace(0,1,M);ro=I(cz,g['roof']);bw=I(cz,p['width'])*g.get('bw',.93);belt=I(cz,p['top'])-.02;c=Mesh();rows=[]
    for z,r,ww,bl in zip(cz,ro,bw,belt):
        r=max(r,bl+.004);h=r-bl;ti=g['tumble'];q=min(1,h/.30)
        half=[(0,r+.022*q),(ww*(1-ti)*.55,r+.016*q),(ww*(1-ti)*.86,r-.004),(ww*(1-ti*.93),r-h*.10),(ww*(1-ti*.55),r-h*.45),(ww*(1-ti*.12),r-h*.9),(ww,bl)]
        rows.append([(x,y,z) for x,y in half]+[(-x,y) for x,y in half[-2::-1][:-1]][::1] if False else [(x,y,z) for x,y in half[::-1]]+[(-x,y,z) for x,y in half[1:]])
    Rw=np.array(rows);nk=Rw.shape[1];f=[];m=[];zp=g['pillars']
    for i in range(M-1):
        zm=(cz[i]+cz[i+1])/2
        for j in range(nk-1):
            side=j in(1,2,nk-3,nk-4,) or j in(0,nk-2);topc=not side and j not in(3,nk-5)
            if side: mt='glass' if g['s0']<zm<g['s1'] and not any(abs(zm-x)<.055 for x in zp) and j not in(0,nk-2) else ('glass' if j in(0,nk-2) and g['s0']<zm<g['s1'] and not any(abs(zm-x)<.055 for x in zp) else ('black' if any(abs(zm-x)<.055 for x in zp) and g['s0']<zm<g['s1'] else 'paint'))
            else:
                mt='glass' if topc and (zm>g['ws'] or zm<g['rs']) else ('black' if g.get('blackroof') else 'paint')
            f.append([i*nk+j,i*nk+j+1,(i+1)*nk+j+1,(i+1)*nk+j]);m.append(MAT.index(mt))
    c.v=[tuple(x) for x in Rw.reshape(-1,3)];c.f=f;c.m=m;cab=c.obj('c',1);T=bvh([body]);D=Mesh()
    def patch(fn,ax,mat,n=(10,5),off=.009,mirror=True): # proyecta un parche sobre la carroceria
        for sg in((1,-1) if mirror else(1,)):
            P=np.zeros((n[1]+1,n[0]+1,3));ok=True
            for j in range(n[1]+1):
                for i in range(n[0]+1):
                    a,bv=fn(i/n[0],j/n[1])
                    if ax in('f','r'):
                        d=Vector((0,0,-1 if ax=='f' else 1));o=Vector((a*sg,bv,4 if ax=='f' else -4))
                    elif ax=='s':d=Vector((-sg,0,0));o=Vector((3*sg,bv,a))
                    else:d=Vector((0,-1,0));o=Vector((a*sg,3,bv))
                    h=T.ray_cast(o,d)
                    if h[0] is None:ok=False;continue
                    P[j,i]=h[0]-d*off
            if ok:D.grid(P,mat,flip=((sg<0)!=(ax in('r',)) if ax!='t' else sg>0))
            else:print('parche fuera',name,ax,mat)
    q=lambda x0,x1,y0,y1,sk=0,tp=0:(lambda u,v:(x0+(x1-x0)*u,y0+(y1-y0)*v+sk*u-tp*u*(v-.5)))
    for fn,ax,mat,kw in p['patches'](q):patch(fn,ax,mat,**kw)
    # salpicaderas interiores, aro del arco, ruedas
    wt=I(np.array([zF,zR]),p['width']);
    for z,ww in((zF,wt[0]),(zR,wt[1])):
        for sg in(1,-1):
            a=np.linspace(-.25,math.pi+.25,22);RA=R+.045;x1=ww+p.get('flare',.03)+.004;xs=[x1-.05,x1+.004,x1+.004,x1-.05];rs=[RA-.004,RA-.004,RA+.022,RA+.022]
            D.grid(np.array([[(sg*x,R+r*math.sin(t),z+r*math.cos(t)) for x,r in zip(xs,rs)] for t in a]),'black',flip=sg>0)
            D.grid(np.array([[(sg*x,R+RA*math.sin(t),z+RA*math.cos(t)) for x in(x1-.02,x1-.42)] for t in a]),'black',flip=sg<0)
            D.add([(sg*(x1-.42),R,z)]+[(sg*(x1-.42),R+RA*math.sin(t),z+RA*math.cos(t)) for t in a],[[0,i+1,i+2][::sg] for i in range(21)],'black')
    # espejos, interior, escapes, piso
    mz=g['s1']-.28;my=float(I(np.array([mz]),p['top'])[0])+.07;mw=float(I(np.array([mz]),p['width'])[0])
    for sg in(1,-1):
        a=np.linspace(0,2*math.pi,14,endpoint=False);P=np.array([[(sg*(mw+.10+.10*math.cos(t)*s0),my+.06*math.sin(t)*s0,mz+dz) for t in a] for dz,s0 in((-.045,.92),(-.02,1),(.03,.9),(.065,.55),(.075,.05))]);D.grid(P,'paint',close=True,flip=sg<0)
        D.add([(sg*(mw+.10+.092*math.cos(t)),my+.053*math.sin(t),mz-.047) for t in a],[list(range(14))[::sg]],'chrome');D.box((sg*(mw-.01),my-.035,mz),(.12,.02,.05),'black')
        for zz in p['seats']:
            D.box((sg*.36,p['sy'],zz),(.46,.14,.48),'interior');D.box((sg*.36,p['sy']+.33,zz-.24),(.44,.58,.12),'interior',r=.2,taper=.85);D.box((sg*.36,p['sy']+.68,zz-.32),(.22,.13,.08),'interior',r=.2)
    D2=Mesh() # escapes orientados en z
    for x in p.get('ex',[]):
        for sg in(1,-1):
            a=np.linspace(0,2*math.pi,16,endpoint=False);zz=-hl+.07;P=np.array([[(sg*x+r*math.cos(t),p['exy']+r*math.sin(t),zz+d) for t in a] for d,r in((.1,.045),(-.02,.045),(-.022,.036),(.09,.034),(.09,.001))]);D.grid(P,'chrome',close=True,flip=False)
    dz=p['seats'][0]+.62;D.box((0,p['sy']+.27,dz),(1.36,.2,.3),'interior');D.box((0,p['sy']-.12,(p['seats'][0]+p['seats'][-1])/2),(1.4,.08,2.0),'interior')
    a=np.linspace(0,2*math.pi,24,endpoint=False);sw=[]
    for t in a:
        cx,cy=.18*math.cos(t),.18*math.sin(t);sw.append([(.36+cx*(1+.09*math.cos(e)),p['sy']+.36+cy*(1+.09*math.cos(e))*.93+.016*math.sin(e)*.4,dz-.27+cy*.4+.016*math.sin(e)) for e in np.linspace(0,2*math.pi,6,endpoint=False)])
    sw.append(sw[0]);D.grid(np.array(sw),'interior',close=True);D.box((.36,p['sy']+.36,dz-.27),(.33,.035,.03),'interior');D.box((.36,p['sy']+.33,dz-.16),(.05,.05,.25),'interior')
    if p.get('wing'):
        y,z,ww,ch=p['wing'];a=np.linspace(0,2*math.pi,14,endpoint=False);P=np.array([[(x,y+(.018*math.sin(t)+.02*math.cos(t))*1-.05*(abs(x)/ww)**4,z+ch/2*math.cos(t)) for t in a] for x in np.linspace(-ww,ww,15)]);D.grid(P,p.get('wingm','black'),close=True)
        for sg in(1,-1):
            ty=float(I(np.array([z]),p['top'])[0]);D.box((sg*ww*.6,(y+ty)/2,z),(.022,y-ty,.13),'black');D.box((sg*ww,y-.05,z),(.014,.13,ch*1.15),'black')
    if p.get('split'):
        P=np.array([[(x,p['split'],hl+.0-.32*(abs(x)/.95)**3.2+d) for d in(-.35,.045,.045,-.35)] for x in np.linspace(-.93,.93,15)]);P[:,2:,1]-=.022;D.grid(P,'black',close=True)
    if p.get('rails'):
        for sg in(1,-1):D.box((sg*.56,p['rails'],-.45),(.035,.03,1.6),'chrome')
    if p.get('spare'):pass
    det=D.obj('d');obs=[body,cab,det]
    for o in bpy.data.objects:o.select_set(o in obs)
    bpy.context.view_layer.objects.active=body;bpy.ops.object.join();body.name=name;body.data.name=name
    # rueda
    W=Mesh();tw=p['tw'];r0=p['rim'];W.lathe([(-tw*.42,r0-.005),(-tw*.5,r0+.012),(-tw*.52,(r0+R)/2),(-tw*.47,R-.012),(-tw*.40,R),(-tw*.2,R),(-.19*tw,R-.007),(-.15*tw,R-.007),(-.14*tw,R),(.14*tw,R),(.15*tw,R-.007),(.19*tw,R-.007),(.2*tw,R),(tw*.40,R),(tw*.47,R-.012),(tw*.52,(r0+R)/2),(tw*.5,r0+.012),(tw*.42,r0-.005)],'tire',seg=48)
    W.lathe([(-tw*.42,r0-.005),(-tw*.40,r0-.03),(tw*.25,r0-.035),(tw*.40,r0-.018),(tw*.455,r0-.002),(tw*.47,r0+.004),(tw*.45,r0+.008)],'rim',seg=48)
    W.lathe([(.02,.05),(.02,r0*.80),(.034,r0*.80),(.034,.05)],'disc',seg=36);W.lathe([(tw*.30,.055),(tw*.40,.052),(tw*.43,.032),(tw*.43,.001)],'rim',seg=20)
    ns=p['spokes'];dbl=p.get('dbl',0)
    for i in range(ns):
        for off in((-dbl,dbl) if dbl else(0,)):
            t0=i/ns*2*math.pi;P=[]
            for s in np.linspace(0,1,7):
                rr=.04+(r0-.052)*s;th=t0+off*s+p.get('twist',0)*s;hw=(.024+.012*(1-s)**2+.012*s**3)*p.get('sw',1);xo=tw*(.40+.05*s**2-.06*math.sin(s*3.14));c,s_=math.cos(th),math.sin(th)
                P.append([(xo-dx,rr*c-h*s_,rr*s_+h*c) for h,dx in((-hw,.028),(-hw*.7,0),(hw*.7,0),(hw,.028))])
            W.grid(np.array(P),'rim',flip=False)
    W.obj('wheel_'+name)
    K=Mesh();P=np.array([[(x,r*math.cos(t),r*math.sin(t)) for t in np.linspace(-.5,.5,7)] for x,r in((-.0,r0*.55),(.062,r0*.55),(.062,r0*.86),(-.0,r0*.86))]);K.grid(P,'caliper');K.obj('caliper_'+name)
    return dict(R=R,zf=zF,zr=zR,track=float(wt[0]+p.get('flare',.03)-tw/2-.012),L=L,W=float(max(w)),H=float(ro.max()),RA=R+.045,seat=[.36,p['sy'],p['seats'][0]],doors=p['doors'],sill=float(sill[N//2]))
pl=lambda q,y,ax:(q(-.26,.26,y-.06,y+.06),ax,'plate',dict(n=(4,2),off=.012,mirror=False))
CARS=dict(
 coupe=dict(L=4.62,wb=2.70,zf=1.42,R=.345,rim=.245,tw=.27,spokes=5,dbl=.16,flare=.045,crown=.045,waist=.03,sy=.40,seats=[-.18],doors=[.62,-.68],
  top=[(-2.31,.80),(-2.2,.94),(-1.9,.99),(-1.3,.98),(-.5,.93),(.4,.92),(1.0,.88),(1.7,.79),(2.12,.68),(2.31,.54)],width=[(-2.31,.76),(-2.15,.86),(-1.5,.915),(-.2,.885),(1.3,.91),(1.95,.86),(2.2,.74),(2.31,.62)],sill=[(-2.31,.42),(-2.1,.26),(-1.4,.21),(1.5,.17),(2.2,.19),(2.31,.24)],
  cab=dict(z0=-1.86,z1=.92,roof=[(-1.86,.98),(-1.3,1.16),(-.75,1.305),(-.2,1.345),(.05,1.33),(.5,1.13),(.92,.90)],tumble=.27,pillars=[-.62],s0=-1.38,s1=.56,ws=.12,rs=-.80),wing=(1.12,-2.08,.74,.24),split=.185,ex=[.52],exy=.375,
  patches=lambda q:[(q(.38,.80,.585,.66,.045,.02),'f','light_f',{}),(q(-.60,.60,.27,.44),'f','black',dict(n=(16,5),mirror=False)),(q(.63,.80,.30,.44,.03),'f','black',{}),(q(.16,.80,.80,.865,.0,0),'r','light_r',dict(n=(14,3))),(q(-.62,.62,.30,.42),'r','black',dict(n=(16,3),mirror=False)),pl(q,.60,'r'),(q(.18,.44,1.05,1.28,0,.0),'t','black',{}),(q(-.75,.62,.255,.29),'s','black',dict(n=(12,2)))]),
 super=dict(L=4.55,wb=2.66,zf=1.33,R=.35,rim=.262,tw=.30,spokes=10,twist=.35,sw=.7,flare=.06,crown=.03,waist=.055,sy=.30,seats=[.12],doors=[.92,-.30],
  top=[(-2.27,.82),(-2.1,.93),(-1.5,.97),(-.7,.90),(.2,.82),(.9,.78),(1.35,.76),(1.8,.63),(2.1,.50),(2.27,.40)],width=[(-2.27,.82),(-2.0,.92),(-1.3,.97),(-.1,.90),(1.3,.93),(1.95,.86),(2.18,.70),(2.27,.56)],sill=[(-2.27,.42),(-2.0,.22),(-1.3,.17),(1.4,.13),(2.1,.14),(2.27,.18)],
  cab=dict(z0=-1.75,z1=1.22,roof=[(-1.75,.95),(-1.2,1.02),(-.6,1.11),(-.1,1.155),(.2,1.14),(.7,.97),(1.22,.76)],tumble=.33,pillars=[-.42],s0=-.72,s1=.82,ws=.28,rs=-.62,blackroof=True),wing=(1.17,-2.02,.84,.30),split=.14,ex=[.16],exy=.60,
  patches=lambda q:[(q(.44,.82,.47,.535,.075,.02),'f','light_f',{}),(q(.30,.78,.21,.36,.03,.05),'f','black',{}),(q(-.24,.24,.18,.26),'f','black',dict(mirror=False)),(q(.12,.84,.80,.835,.01),'r','light_r',dict(n=(16,2))),(q(-.70,.70,.28,.50),'r','black',dict(n=(16,4),mirror=False)),pl(q,.70,'r'),(q(-1.02,-.62,.42,.68,.10,.1),'s','black',{}),(q(.10,.50,1.55,1.85,0,.0),'t','black',{}),(q(-.8,.75,.20,.24),'s','black',dict(n=(12,2)))]),
 sedan=dict(L=4.74,wb=2.75,zf=1.44,R=.33,rim=.225,tw=.225,spokes=10,sw=.75,flare=.02,crown=.035,waist=.018,sy=.45,seats=[-.02,-.88],doors=[.86,-.14,-1.08],
  top=[(-2.37,.84),(-2.27,1.0),(-1.9,1.045),(-1.2,1.03),(0,.97),(.9,.95),(1.5,.90),(2.05,.80),(2.28,.68),(2.37,.56)],width=[(-2.37,.74),(-2.2,.83),(-1.4,.885),(0,.89),(1.4,.885),(2.05,.82),(2.28,.72),(2.37,.62)],sill=[(-2.37,.44),(-2.1,.28),(-1.4,.24),(1.5,.21),(2.2,.22),(2.37,.27)],
  cab=dict(z0=-1.92,z1=1.12,roof=[(-1.92,1.03),(-1.5,1.21),(-1.0,1.40),(-.5,1.455),(-.05,1.45),(.35,1.33),(1.12,.94)],tumble=.22,pillars=[-.14],s0=-1.42,s1=.72,ws=.22,rs=-1.05),ex=[.55],exy=.385,
  patches=lambda q:[(q(.42,.78,.62,.74,.035,.03),'f','light_f',{}),(q(-.38,.38,.58,.73),'f','black',dict(n=(12,6),mirror=False)),(q(-.62,.62,.29,.42),'f','black',dict(n=(16,4),mirror=False)),(q(.38,.78,.82,.94,.0,.03),'r','light_r',{}),pl(q,.76,'r'),pl(q,.50,'f'),(q(-.55,.55,.29,.36),'r','black',dict(n=(14,2),mirror=False)),(q(-1.0,.8,.285,.31),'s','chrome',dict(n=(14,1)))]),
 suv=dict(L=4.72,wb=2.80,zf=1.44,R=.39,rim=.262,tw=.27,spokes=6,sw=1.5,flare=.055,crown=.03,waist=.012,sy=.72,seats=[.05,-.85],doors=[.90,-.12,-1.08],
  top=[(-2.36,1.02),(-2.30,1.16),(-1.8,1.19),(0,1.16),(1.0,1.15),(1.75,1.11),(2.15,1.04),(2.30,.93),(2.36,.78)],width=[(-2.36,.84),(-2.2,.90),(-1.4,.925),(0,.92),(1.4,.925),(2.1,.90),(2.28,.83),(2.36,.76)],sill=[(-2.36,.56),(-2.1,.42),(-1.4,.38),(1.5,.36),(2.15,.40),(2.36,.46)],
  cab=dict(z0=-2.28,z1=1.02,roof=[(-2.28,1.18),(-2.18,1.52),(-1.95,1.78),(-1.2,1.835),(-.2,1.83),(.12,1.77),(.45,1.58),(1.02,1.14)],tumble=.17,pillars=[-.12,-1.2],s0=-1.98,s1=.70,ws=.24,rs=-1.98),rails=1.852,ex=[.6],exy=.46,
  patches=lambda q:[(q(.56,.84,.84,.99,.0,.02),'f','light_f',{}),(q(-.50,.50,.80,.99),'f','black',dict(n=(14,7),mirror=False)),(q(-.76,.76,.47,.62),'f','black',dict(n=(18,4),mirror=False)),(q(.70,.86,.80,1.10,.0),'r','light_r',{}),pl(q,.82,'r'),pl(q,.70,'f'),(q(-.76,.76,.46,.62),'r','black',dict(n=(16,4),mirror=False)),(q(-.92,.92,.39,.52),'s','black',dict(n=(14,3)))]))
if __name__=='__main__':
    import json
    bpy.ops.wm.read_factory_settings(use_empty=True);info={}
    for k,p in CARS.items():info[k]=car(k,p)
    bpy.ops.export_scene.gltf(filepath=OUT+'/cars.glb',export_format='GLB',export_animations=False,export_yup=True,export_texcoords=False)
    json.dump(info,open(OUT+'/cars.json','w'));print(info)
