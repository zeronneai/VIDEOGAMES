"""RETA - importa carros (CC0 / CC BY, ver README) y los normaliza para el juego. CARS=/ruta python3 tools/import_cars.py"""
import bpy,os,sys,json,math,numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
SRC=os.environ['CARS'];OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets')
Z={'GEN4DR_INTERIOR':'txi','Numberplates':'txn','Numberplates_dif':'txn','GENERIC_BADGES':'txg','UCB_BOTTOM':'txb','UCB_BOTTOM_DIF':'txb','UCB_GLASS_CLEAN':'glass','GENERIC_LIGHT_GLASS':'txl','Riverside88_lights':'txl','Riverside88_lights_glass':'txl','krmlgtbdy85_headlights':'txl','krmlgtbdy85_interior':'txi','lasley67_interior':'txi','GENSPORT_INTERIOR':'txi','ucb_grill':'txk','wp_tire_01':'txt','BRAKES_UCB':'txd','Material_26':'txe'}
C=dict(
 sedan=dict(f='kiri10',L=4.5,rot=90,m={'solar_body':'paint','solar_bottom':'txb','solar_glass':'glass','solar_glass_rim':'gloss','07_-_Default':'light_f','solar_headlights':'txl','solar_tier':'tire','solar_void':'interior'},wheel=['wheels'],tires=['solar_tier'],seat=[.36,.46,.05]),
 suv=dict(f='urban10',L=4.4,rot=90,m={'dust_body':'paint','dust_bottom':'txb','dust_glass':'glass','dust_glass_rim':'gloss','dust_headlights':'txl','WX220_tier_1t':'tire','dust_void':'interior'},wheel=['wheels'],tires=['WX220_tier_1t'],seat=[.36,.66,.05]),
 # Daniel Zhabotinsky, CC BY 4.0
 jdm=dict(f='jdm86',L=4.42,rot=90,low=.055,m=dict(Z,Bodycolor='paint',RIMSTOCK_02_1='txw'),wheel=['Wheel_'],tires=['RIMSTOCK_02_1'],seat=[.36,.44,.05]),
 muscle=dict(f='muscle71',L=4.85,rot=0,low=.03,m=dict(Z,body='paint',RIMMUSCLE_01='txw'),wheel=['Wheel_'],tires=['RIMMUSCLE_01'],seat=[.36,.34,.2]),
 troca=dict(f='pick85',L=4.75,rot=90,m=dict(Z,krmlghtbdy85_body='paint',RIMOFFROAD_01_3='txw'),wheel=['Wheel_'],tires=['RIMOFFROAD_01_3'],seat=[.36,.66,.1]),
 ss=dict(f='hptruck',L=4.75,rot=90,low=.04,m={'krm_lgtbdy_body':'paint','krm_lgtbdy_grill_v2':'txk','krm_lgtbdy_void':'interior','Material_466':'txn','krm_lgtbdy_plastic':'gloss','krm_lgtbdy_headlights':'txh','krm_lgtbdy_headlights_glass':'lens','krm_lgtbdy_glass':'glassd','krm_lgtbdy_bottom':'txb','krm_lgtbdy_doorshut':'black','krm_lgtbdy_chrome':'chrome','lights':'txl','lights_glass':'lens','krm_lgtbdy_rimcolour':'txw','krm_lgtbdy_tiers':'txt','krm_lgtbdy_brakes_1s':'txd'},wheel=['wheel_'],tires=['krm_lgtbdy_tiers']),
 camino=dict(f='pick78',L=4.8,rot=90,low=.03,m=dict(Z,Bodycolour='paint',RM4_StragarSt8_rim='txw'),wheel=['Wheel_'],tires=['wp_tire_01'],seat=[.36,.42,-.05]),
 rally=dict(f='hatchB',L=3.9,rot=90,m={'body':'paint2','body_secondary':'paint','void':'interior','plastic':'black','headlights':'txl','glass':'glassd','headlights_glass':'lens','bottom':'txb','Material_1309':'txh','ucb_grill':'txk','Material_691':'txw','Material_679':'txt'},wheel=['wheel_'],tires=['Material_679']),
 hotrod=dict(f='hotrod',L=4.23,rot=90,m=dict(Z,body='paint',RM5_Tourqe5sp_rim='txw'),wheel=['Wheel_'],tires=['wp_tire_01'],seat=[.3,.42,.55]),
 proto=dict(f='proto95',L=4.5,rot=90,m=dict(Z,prototipos95_bodycolour='paint',RIMSPORT_03_2='txw'),wheel=['Wheel_'],tires=['RIMSPORT_03_2'],seat=[.36,.24,0]),
 low=dict(f='sedan80',L=5.15,rot=-90,low=.1,wire=True,m=dict(Z,bodycolour='paint',RIMSTOCK_07='txw'),wheel=['Wheel_'],tires=['RIMSTOCK_07'],seat=[.38,.46,.1]),
 patrulla=dict(f='police80',L=5.05,rot=90,m=dict(Z,Bodycolor='txp',RIMSTOCK_05='txw'),wheel=['Wheel_'],tires=['RIMSTOCK_05'],seat=[.38,.46,.1]),
 taxi=dict(f='taxi',L=5.05,rot=90,m=dict(Z,Taxi_old_bodycolour='txp',RIMSTOCK_05='txw'),wheel=['Wheel_'],tires=['RIMSTOCK_05'],seat=[.38,.6,.2]))
def mat(n,tex=None):
    m=bpy.data.materials.get('M_'+n)
    if m:return m
    if tex and not isinstance(tex,bpy.types.Image):tex.name='M_'+n;return tex
    m=bpy.data.materials.new('M_'+n);m.use_nodes=True;b=next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED')
    if tex:
        t=m.node_tree.nodes.new('ShaderNodeTexImage');t.image=tex;m.node_tree.links.new(t.outputs['Color'],b.inputs['Base Color'])
    return m
def wire(R,w):
    # rin de rayos cruzados con llanta de cara blanca (lowrider), hecho con codigo
    out=[]
    def lathe(prof,cls,n=64):
        V=[];F=[];m=len(prof)
        for i in range(n):
            a=i/n*math.tau
            for x,r_ in prof:V.append((x,r_*math.cos(a),r_*math.sin(a)))
        for i in range(n):
            for j in range(m-1):F.append((i*m+j,i*m+j+1,((i+1)%n)*m+j+1,((i+1)%n)*m+j))
        add(V,F,cls)
    def add(V,F,cls):
        me=bpy.data.meshes.new(cls);me.from_pydata(V,[],F);me.materials.append(mat(cls));o=bpy.data.objects.new(cls,me);bpy.context.scene.collection.objects.link(o);o['cls']=cls;out.append(o)
        import bmesh;b=bmesh.new();b.from_mesh(me);bmesh.ops.recalc_face_normals(b,faces=b.faces);b.to_mesh(me);b.free()
    h=w/2;ri=R*.62
    lathe([(-h*.8,ri),(-h,ri*1.05),(-h*1.05,R*.86),(-h*.8,R*.97),(-h*.4,R),(h*.4,R),(h*.8,R*.97),(h*1.0,R*.92)],'tire')
    lathe([(h*1.0,R*.92),(h*1.07,R*.86),(h*1.08,R*.72)],'white');lathe([(h*1.08,R*.72),(h*1.03,ri*1.04),(h*.8,ri)],'tire')
    lathe([(h*.9,ri*1.06),(h*1.02,ri*1.03),(h*.98,ri*.97),(h*.5,ri*.93),(h*.1,ri*.86),(-h*.6,ri*.86),(-h*.8,ri)],'rim')
    lathe([(-.02,.052),(h*.62,.046),(h*.72,.040),(h*.80,.022),(h*.98,.018),(h*1.0,.0005)],'rim',24)
    V=[];F=[]
    for k in range(84):
        a=k/84*math.tau;l=k%3;s_=1 if (k//3)%2 else -1;x0=h*(.55,.25,.0)[l];x1=h*(.55,.35,.1)[l];b=a+s_*.42
        p0=Vector((x0,.048*math.cos(b),.048*math.sin(b)));p1=Vector((x1,ri*.91*math.cos(a),ri*.91*math.sin(a)));d=(p1-p0).normalized();u=d.cross(Vector((1,0,0))).normalized()*.0021;v=d.cross(u);n0=len(V)
        for P_ in(p0,p1):
            for c in range(4):V.append(tuple(P_+u*math.cos(c*math.pi/2)+v*math.sin(c*math.pi/2)))
        for c in range(4):F.append((n0+c,n0+(c+1)%4,n0+4+(c+1)%4,n0+4+c))
    add(V,F,'rim')
    for kk in range(3):  # mariposa
        a=kk/3*math.tau;c,s_=math.cos(a),math.sin(a);x=h*1.0;V=[(x,.010*-s_,.010*c),(x,.010*s_,-.010*c),(x+.004,.055*c+.008*s_,.055*s_-.008*c),(x+.004,.055*c-.008*s_,.055*s_+.008*c)];V+=[(q[0]-.008,q[1],q[2]) for q in V];add(V,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],'rim')
    return out
def loadcar(k,p):
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=f"{SRC}/{p['f']}.glb");objs=[o for o in bpy.data.objects if o.type=='MESH'];img={}
    for m in bpy.data.materials:
        for n in(m.node_tree.nodes if m.node_tree else []):
            if n.type=='TEX_IMAGE' and n.image:img.setdefault(m.name,n.image)
    A=[]
    for o in objs:
        M=o.matrix_world.copy();o.parent=None;o.data.transform(M);o.matrix_world=Matrix.Identity(4)
        if p['rot']:o.data.transform(Matrix.Rotation(math.radians(p['rot']),4,'Z'))
        A.append(np.array([v.co[:] for v in o.data.vertices]))
    allv=np.concatenate(A);mn,mx=allv.min(0),allv.max(0);s=p['L']/(mx[1]-mn[1])
    tv=np.concatenate([a for o,a in zip(objs,A) if o.data.materials and o.data.materials[0].name in p['tires'] and (not p.get('wheel') or any(o.name.startswith(w) for w in p['wheel']))])
    off=Vector((-(mn[0]+mx[0])/2,-(mn[1]+mx[1])/2,-tv[:,2].min()));T=Matrix.Scale(s,4)@Matrix.Translation(off);cx=(mn[0]+mx[0])/2;tv=(tv+np.array(off))*s
    for o in objs:o.data.transform(T)
    # llantas (blender: x izq, -y adelante)
    W={}
    for nm,sx,sy in(('fl',1,-1),('rl',1,1),('fr',-1,-1),('rr',-1,1)):
        q=tv[(tv[:,0]*sx>0)&(tv[:,1]*sy>0)];W[nm]=dict(c=(q.min(0)+q.max(0))/2,R=(q[:,2].max()-q[:,2].min())/2,w=np.ptp(q[:,0]),x0=np.abs(q[:,0]).min(),x1=np.abs(q[:,0]).max())
    print(k,'esc',round(s,4),{a:(b['c'].round(2).tolist(),round(b['R'],3),round(b['w'],2)) for a,b in W.items()})
    TP='rl' if W['fl']['w']>1.2*W['rl']['w'] else 'fl'
    if TP=='rl':W['fl']['c'][0]=W['rl']['c'][0]
    body=[];wheel=[];cal=[]
    for o in objs:o['mn']=o.data.materials[0].name if o.data.materials else ''
    for o in objs:
        me=o.data;mn_=o['mn'];cls=p['m'].get(mn_,'black');cl0=cls
        tex=me.materials[0] if cls.startswith('tx') and mn_ in img else None
        # separar por partes sueltas
        bpy.context.view_layer.objects.active=o
        for x in bpy.data.objects:x.select_set(x==o)
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.remove_doubles(threshold=.0004)
        isw=(p.get('wheel') and any(o.name.startswith(w) for w in p['wheel'])) or cls in p.get('wmat',[]);parts=[o]
        if isw:
            bpy.ops.mesh.separate(type='LOOSE')
        bpy.ops.object.mode_set(mode='OBJECT')
        if isw:parts=[x for x in bpy.context.selected_objects]
        for q in parts:
            M0=mat(cls,tex);q.data.materials.clear();q.data.materials.append(M0);q['cls']=cls
            if isw:
                a=np.array([v.co[:] for v in q.data.vertices]);c=(a.min(0)+a.max(0))/2;best=min(W,key=lambda w:np.linalg.norm((c-W[w]['c'])[1:])+(0 if c[0]*W[w]['c'][0]>0 else 9));w=W[best];d=np.linalg.norm((a-w['c'])[:,1:],axis=1).max()
                if d<w['R']*1.03 and abs(c[0]-w['c'][0])<w['w']*1.2:
                    (cal if cls=='caliper' else wheel).append((best,q));continue
            body.append(q)
    for nm,q in wheel+cal:
        if nm!=TP:bpy.data.objects.remove(q)
        else:q.data.transform(Matrix.Translation(Vector(-W[TP]['c'])))
    wheel=[q for n,q in wheel if n==TP];cal=[q for n,q in cal if n==TP]
    if p.get('low'):
        for q in body:q.data.transform(Matrix.Translation((0,0,-p['low'])))
    if p.get('wire'):
        for q in wheel:bpy.data.objects.remove(q)
        wheel=wire(.305,.165);W[TP]['R']=.305
        for n in W:W[n]['R']=.305;W[n]['c'][2]=.305
    # luces con textura: separar adelante/atras
    def join(L,name):
        if not L:return None
        for x in bpy.data.objects:x.select_set(x in L)
        bpy.context.view_layer.objects.active=L[0]
        if len(L)>1:bpy.ops.object.join()
        o=bpy.context.view_layer.objects.active;o.name=name;o.data.name=name;return o
    if p.get('dec'):
        for q in body+wheel+cal:
            if len(q.data.polygons)>300:
                bpy.context.view_layer.objects.active=q;m=q.modifiers.new('d','DECIMATE');m.ratio=p['dec']*(1.25 if q['cls'] in('paint','light_f','lens') else .8);bpy.ops.object.modifier_apply(modifier='d')
    b=join(body,'car_'+k);w=join(wheel,'wheel_'+k);c=join(cal,'caliper_'+k)
    for o in(b,w,c):
        if not o:continue
        for x in bpy.data.objects:x.select_set(x==o)
        bpy.context.view_layer.objects.active=o
        try:o.data.free_normals_split() if hasattr(o.data,'free_normals_split') else None
        except Exception:pass
        try:bpy.ops.mesh.customdata_custom_splitnormals_clear()
        except Exception as e:pass
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(38));o.data.validate()
    # AO horneado por vertice (incluye el piso)
    r=np.random.default_rng(2);D=r.normal(size=(36,3));D/=np.linalg.norm(D,axis=1,keepdims=True)
    V=[v.co.copy() for v in b.data.vertices];P=[list(q.vertices) for q in b.data.polygons]
    for nm in W:
        cc=Vector(W[nm]['c']);n0=len(V);sg=1 if W[nm]['c'][0]>0 else -1;V+=[Vector((v.co.x*sg,v.co.y,v.co.z))+cc for v in w.data.vertices];P+=[[i+n0 for i in q.vertices] for q in w.data.polygons]
    n0=len(V);V+=[Vector((-9,-9,0)),Vector((9,-9,0)),Vector((9,9,0)),Vector((-9,9,0))];P.append([n0,n0+1,n0+2,n0+3]);T=BVHTree.FromPolygons(V,P)
    def ao(o,shift=None):
        n=len(o.data.vertices);co=np.empty(n*3);o.data.vertices.foreach_get('co',co);co=co.reshape(-1,3);no=np.empty(n*3);o.data.vertices.foreach_get('normal',no);no=no.reshape(-1,3);R=np.ones(n)
        for i in range(n):
            m=no[i];o0=Vector(co[i]+(shift if shift is not None else 0)+m*.006);h=t=0
            for d in D:
                c=float(d@m)
                if c<.1:continue
                t+=c;q=T.ray_cast(o0,Vector(d),1.1)
                if q[0] is not None:h+=c*(1-q[3]/1.1*.75)
            R[i]=1-h/max(t,1e-6)
        ca=o.data.color_attributes.new('Col','FLOAT_COLOR','POINT');q=np.ones((n,4));q[:,:3]=R[:,None];ca.data.foreach_set('color',q.reshape(-1));o.data.color_attributes.active_color=ca
    ao(b);ao(w,W['fl']['c'])
    if c:ao(c,W['fl']['c'])
    for o in(b,w,c):
        if o:
            for m in o.data.materials:print('   ',o.name,m.name,end=' ')
    print(len(b.data.polygons),len(w.data.polygons))
    v=np.array([x.co[:] for x in b.data.vertices]);bpy.ops.object.select_all(action='DESELECT')
    for im in list(bpy.data.images):
        users=[m.name for m in bpy.data.materials if m.node_tree and any(n.type=='TEX_IMAGE' and n.image==im for n in m.node_tree.nodes)];S=1024 if any(u in('M_txb','M_txp','M_txw') for u in users) and im.colorspace_settings.name=='sRGB' else 256 if any(u in('M_txn','M_txk') for u in users) else 512
        if max(im.size)>S:im.scale(S,S)
        # se vuelve a guardar como PNG: el exportador pierde algunas imagenes escaladas
        if im.size[0]:
            fp=f'/tmp/_im_{abs(hash(im.name))}.png';im.file_format='PNG';im.save(filepath=fp);import cv2;q=cv2.imread(fp,cv2.IMREAD_UNCHANGED);q=q if q.ndim==3 else cv2.cvtColor(q,cv2.COLOR_GRAY2BGR);q=cv2.cvtColor(q[...,:1].copy(),cv2.COLOR_GRAY2BGR) if q.shape[2]<3 else q;cv2.imwrite(fp,q);cs=im.colorspace_settings.name;ni=bpy.data.images.load(fp);ni.colorspace_settings.name=cs;ni.pack();ni.name=im.name+'_p'
            for m in bpy.data.materials:
                for n in(m.node_tree.nodes if m.node_tree else []):
                    if n.type=='TEX_IMAGE' and n.image==im:n.image=ni
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/car_{k}.glb',export_format='GLB',export_animations=False,export_yup=True,export_vertex_color='ACTIVE',export_all_vertex_colors=True,export_image_format='WEBP',export_image_quality=82)
    f,rr=W['fl'],W['rl'];return dict(Rt=round(W[TP]['R'],4),ww=round(W['rl']['w']/W['rr' if TP=='rl' else TP]['w'],3),R=round(f['R'],4),Rr=round(rr['R'],4),zf=round(-f['c'][1],3),zr=round(-rr['c'][1],3),track=round(f['c'][0],3),trackr=round(rr['c'][0],3),L=p['L'],W=round(float(np.abs(v[:,0]).max())*.94,3),H=round(float(v[:,2].max()),3),seat=p.get('seat'),y=round(f['c'][2],3))
if __name__=='__main__':
    only=sys.argv[1:] or list(C);fn=OUT+'/cars.json';info=json.load(open(fn)) if os.path.exists(fn) and sys.argv[1:] else {}
    for k in only:info[k]=loadcar(k,C[k])
    json.dump(info,open(fn,'w'));print(json.dumps(info))
