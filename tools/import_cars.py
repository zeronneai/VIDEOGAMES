"""RETA - importa carros (CC0 / CC BY, ver README) y los normaliza para el juego. CARS=/ruta python3 tools/import_cars.py"""
import bpy,os,sys,json,math,numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
SRC=os.environ['CARS'];OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets')
UF={'body_color_supra.001':'paint','plasticBlur':'black','plasticShiny':'gloss','chrome':'chrome','chrome.001':'chrome','headlightCovers':'lens','chrome_turnlight':'light_f','chrome_StopLight':'light_r','Material.002':'lens_r','Material.001':'light_r','rims.001':'rim','metal_1.001':'disc','brakeCalipers':'caliper','rubber___tires.001':'tire','tireProtector':'tire','blockers':'black'}
C=dict(
 sedan=dict(f='kiri10',L=4.5,rot=90,m={'solar_body':'paint','solar_bottom':'txb','solar_glass':'glass','solar_glass_rim':'gloss','07_-_Default':'light_f','solar_headlights':'txl','solar_tier':'tire','solar_void':'interior'},wheel=['wheels'],tires=['solar_tier'],seat=[.36,.46,.05]),
 suv=dict(f='urban10',L=4.4,rot=90,m={'dust_body':'paint','dust_bottom':'txb','dust_glass':'glass','dust_glass_rim':'gloss','dust_headlights':'txl','WX220_tier_1t':'tire','dust_void':'interior'},wheel=['wheels'],tires=['WX220_tier_1t'],seat=[.36,.66,.05]),
 pickup=dict(f='conquer',L=4.95,rot=90,m={'body':'paint','GEN4DR_INTERIOR':'txi','Numberplates':'black','RB4_StampedEuro_black':'txw','Riverside88_lights':'txl','UCB_BOTTOM':'txb','UCB_GLASS_CLEAN':'glass'},wheel=['Wheel_'],tires=['RB4_StampedEuro_black'],seat=[.36,.62,.30]),
 electric=dict(f='c002',L=4.4,rot=0,m={'blocker':'black','carpaint':'paint','chrome':'chrome','glass1':'glassd','glass2':'lens','glass3':'light_r','metal1':'disc','metal2':'rim','plastic':'gloss','rubber':'tire','taillights':'light_r'},wmat=['rim','tire'],tires=['rubber'],dec=.42),
 coupe=dict(f='c040',L=4.25,rot=0,m=UF,wmat=['rim','disc','caliper','tire'],tires=['rubber___tires.001'],dec=.27),
 super=dict(f='c039',L=4.68,rot=0,m=UF,wmat=['rim','disc','caliper','tire'],tires=['rubber___tires.001'],dec=.27))
def mat(n,tex=None):
    m=bpy.data.materials.get('M_'+n)
    if m:return m
    m=bpy.data.materials.new('M_'+n);m.use_nodes=True;b=next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED')
    if tex:
        t=m.node_tree.nodes.new('ShaderNodeTexImage');t.image=tex;m.node_tree.links.new(t.outputs['Color'],b.inputs['Base Color'])
    return m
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
    for o in objs:
        me=o.data;mn_=me.materials[0].name if me.materials else '';cls=p['m'].get(mn_,'black');cl0=cls
        tex=img.get(mn_) if cls.startswith('tx') else None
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
            q.data.materials.clear();q.data.materials.append(mat(cls,tex));q['cls']=cls
            if isw:
                a=np.array([v.co[:] for v in q.data.vertices]);c=(a.min(0)+a.max(0))/2;best=min(W,key=lambda w:np.linalg.norm((c-W[w]['c'])[1:])+(0 if c[0]*W[w]['c'][0]>0 else 9));w=W[best];d=np.linalg.norm((a-w['c'])[:,1:],axis=1).max()
                if d<w['R']*1.03 and abs(c[0]-w['c'][0])<w['w']*1.2:
                    (cal if cls=='caliper' else wheel).append((best,q));continue
            body.append(q)
    for nm,q in wheel+cal:
        if nm!=TP:bpy.data.objects.remove(q)
        else:q.data.transform(Matrix.Translation(Vector(-W[TP]['c'])))
    wheel=[q for n,q in wheel if n==TP];cal=[q for n,q in cal if n==TP]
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
    for im in bpy.data.images:
        if max(im.size)>1024:im.scale(1024,1024)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/car_{k}.glb',export_format='GLB',export_animations=False,export_yup=True,export_vertex_color='ACTIVE',export_all_vertex_colors=True,export_image_format='WEBP',export_image_quality=82)
    f,rr=W['fl'],W['rl'];return dict(R=round(f['R'],4),Rr=round(rr['R'],4),zf=round(-f['c'][1],3),zr=round(-rr['c'][1],3),track=round(f['c'][0],3),trackr=round(rr['c'][0],3),L=p['L'],W=round(float(np.abs(v[:,0]).max())*.94,3),H=round(float(v[:,2].max()),3),seat=p.get('seat'),y=round(f['c'][2],3))
if __name__=='__main__':
    only=sys.argv[1:] or list(C);fn=OUT+'/cars.json';info=json.load(open(fn)) if os.path.exists(fn) and sys.argv[1:] else {}
    for k in only:info[k]=loadcar(k,C[k])
    json.dump(info,open(fn,'w'));print(json.dumps(info))
