"""RETA - importa y optimiza props y arboles de Poly Haven (CC0). PH=/ruta/ph python3 tools/import_props.py"""
import bpy,os,json,math,numpy as np
from mathutils import Matrix,Vector
PH=os.environ['PH'];OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../public/assets')
# nombre: archivo, filtro de objetos, triangulos objetivo, tamano de textura, anclaje (c=centro xy piso, w=pegado a pared y=0)
P=[('hydrant','fire_hydrant',lambda n:n.endswith('_aged') and 'chain' not in n,2600,512,'c'),('utilA','utility_box_01',None,1300,512,'c'),('utilB','utility_box_02',None,1300,512,'c'),('trashbag','trashbag',None,900,512,'c'),('chair','plastic_monobloc_chair_01',None,1300,256,'c'),('table','outdoor_table_chair_set_01',None,3000,512,'c'),
('bench','modular_street_seating',lambda n:n in('legs_single','legs_double','seat','seat_back','back_support_l','back_support_r','arm_rest_01','arm_rest_02','crossbar'),2400,512,'c'),
('ac','exterior_aircon_unit',lambda n:n=='exterior_aircon_unit',1500,512,'w'),('acr','exterior_aircon_unit',lambda n:n.endswith('rusted'),1500,512,'w'),('doorA','rollershutter_door',lambda n:n=='rollershutter_door',552,1024,'w'),('doorB','rollershutter_door',lambda n:n.endswith('graffiti'),552,1024,'w'),('shutA','rollershutter_window_01',lambda n:n=='rollershutter_window_01',552,512,'w'),('shutB','rollershutter_window_01',lambda n:n.endswith('graffiti'),552,1024,'w'),
('can','metal_trash_can',lambda n:'rust' not in n,1700,512,'c'),('canr','metal_trash_can',lambda n:'rust' in n,1700,512,'c'),('escP','modular_fire_escape',lambda n:n.endswith('platform_middle'),900,512,'t'),('escR','modular_fire_escape',lambda n:n.endswith('railing_middle'),800,512,'e'),('escS','modular_fire_escape',lambda n:n.endswith('stairs'),2400,512,'e'),
('planter','planter_box_01',None,900,512,'c'),('cam','security_camera_01',None,900,256,'w'),('covered','covered_car',None,4200,1024,'c'),('barrier','concrete_road_barrier_02',None,1100,512,'c'),('balon','dirty_football',None,3200,512,'o'),('manhole','water_manhole_cover',None,900,512,'c'),('walllamp','street_lamp_02',None,2200,512,'w'),
('poleA','modular_electricity_poles',lambda n:n.startswith('preset_02'),4200,1024,'p'),('poleB','modular_electricity_poles',lambda n:n.startswith('preset_03'),5200,1024,'p'),('box','cardboard_box_01',None,900,512,'c'),('potplant','potted_plant_04',None,2600,512,'c')]
bpy.ops.wm.read_factory_settings(use_empty=True);info={}
def act(o):
    for x in bpy.context.scene.objects:x.select_set(x==o)
    bpy.context.view_layer.objects.active=o
def clean_mat(m,size):
    if 'aircon' in m.name or 'camera' in m.name or 'lamp' in m.name:
        for l in list(m.node_tree.links):
            if l.to_socket.name=='Alpha':m.node_tree.links.remove(l)
        for n in list(m.node_tree.nodes):
            if n.type=='TEX_IMAGE' and n.image and 'opacity' in n.image.name:m.node_tree.nodes.remove(n)
    for n in m.node_tree.nodes:
        if n.type=='TEX_IMAGE' and n.image and max(n.image.size)>size:n.image.scale(size,size)
cache={}
for name,f,flt,tg,ts,anc in P:
    before=set(bpy.data.objects);bpy.ops.import_scene.gltf(filepath=f'{PH}/{f}/{f}.gltf');new=[o for o in bpy.data.objects if o not in before];L=[]
    for o in new:
        if o.type=='MESH' and (flt is None or flt(o.name.split('.')[0])):
            M=o.matrix_world.copy();o.parent=None;o.data.transform(M);o.matrix_world=Matrix.Identity(4);L.append(o)
    for o in new:
        if o not in L:bpy.data.objects.remove(o)
    for x in bpy.context.scene.objects:x.select_set(x in L)
    bpy.context.view_layer.objects.active=L[0]
    if len(L)>1:bpy.ops.object.join()
    o=bpy.context.view_layer.objects.active;o.name=name;o.data.name=name
    for m in o.data.materials:
        k=(m.name.split('.')[0],ts);clean_mat(m,ts);m.name=name+'_'+m.name
    if len(o.data.polygons)>tg*1.1:
        bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.remove_doubles(threshold=.0002);bpy.ops.object.mode_set(mode='OBJECT')
        m=o.modifiers.new('d','DECIMATE');m.ratio=tg/len(o.data.polygons);bpy.ops.object.modifier_apply(modifier='d')
    v=np.array([x.co[:] for x in o.data.vertices]);a,b=v.min(0),v.max(0);c=(a+b)/2
    t={'c':(-c[0],-c[1],-a[2]),'w':(-c[0],-b[1],-a[2]),'t':(-c[0],-b[1],-(a[2]+.62)),'e':(-c[0],-b[1],-a[2]),'o':tuple(-c),'p':(-round(c[0]*2)/2 if 0 else {'poleA':4.5,'poleB':6.5}.get(name,-c[0]),0,-a[2])}[anc];o.data.transform(Matrix.Translation(Vector(t)))
    act(o)
    try:bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except Exception:pass
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35));o.data.validate();info[name]=[round(float(x),3) for x in (b-a)];print(name,len(o.data.polygons),info[name])
def tree(name,f,keepL,scaleL,trunkT,branchT,H):
    bpy.ops.import_scene.gltf(filepath=f'{PH}/{f}/{f}.gltf');o=[x for x in bpy.context.selected_objects if x.type=='MESH'][0];me=o.data;n=len(me.vertices);co=np.empty(n*3,np.float32);me.vertices.foreach_get('co',co);co=co.reshape(-1,3);me.calc_loop_triangles();T=np.empty(len(me.loop_triangles)*3,np.int32);me.loop_triangles.foreach_get('vertices',T);T=T.reshape(-1,3);LT=np.empty(len(T)*3,np.int32);me.loop_triangles.foreach_get('loops',LT);LT=LT.reshape(-1,3);mi=np.empty(len(T),np.int32);me.loop_triangles.foreach_get('material_index',mi);uv=np.empty(len(me.loops)*2,np.float32);me.uv_layers[0].data.foreach_get('uv',uv);uv=uv.reshape(-1,2)
    names=[m.name for m in me.materials];print(name,names,n,len(T));from scipy.sparse import coo_matrix;from scipy.sparse.csgraph import connected_components
    r=np.random.default_rng(4);res=[]
    for k,m in enumerate(names):
        s=mi==k;t=T[s];lt=LT[s];ids,inv=np.unique(t,return_inverse=True);t2=inv.reshape(-1,3);v=co[ids];nc,lab=connected_components(coo_matrix((np.ones(len(t2)*2),(np.r_[t2[:,0],t2[:,1]],np.r_[t2[:,1],t2[:,2]])),shape=(len(ids),)*2),directed=False);sz=np.bincount(lab[t2[:,0]],minlength=nc);print('  ',m,nc,'partes',np.percentile(sz,[5,50,95]))
        if 'leaves' in m:
            # cada ramita se reemplaza por un cuadro con su misma textura: 10 veces mas follaje por poligono
            cand=np.nonzero(sz>4)[0];pick_=r.permutation(cand)[:keepL];U0=np.zeros((len(ids),2),np.float32);U0[t2.reshape(-1)]=uv[lt.reshape(-1)];od=np.argsort(lab,kind='stable');st=np.searchsorted(lab[od],np.arange(nc+1));qv=[];qu=[];qf=[]
            for c in pick_:
                vi=od[st[c]:st[c+1]];a=U0[vi];pv=v[vi];A=np.c_[a,np.ones(len(a))];X,*_=np.linalg.lstsq(A,pv,rcond=None);lo,hi=a.min(0),a.max(0);cu=np.array([[lo[0],lo[1]],[hi[0],lo[1]],[hi[0],hi[1]],[lo[0],hi[1]]]);q3=np.c_[cu,np.ones(4)]@X;cc=pv.mean(0)
                if np.ptp(q3,axis=0).max()>4*max(np.ptp(pv,axis=0).max(),1e-6):continue
                b0=len(qv);qv+=(cc+(q3-cc)*scaleL).tolist();qu+=cu.tolist();qf+=[[b0,b0+1,b0+2,b0+3]]
            q=bpy.data.meshes.new(name+m);q.from_pydata(qv,[],qf);q.uv_layers.new(name='UVMap').data.foreach_set('uv',np.array(qu,np.float32).reshape(-1));q.materials.append(me.materials[k]);ob=bpy.data.objects.new(name+'_leaves',q);bpy.context.collection.objects.link(ob);clean_mat(me.materials[k],1024);res.append(ob);print('   -> hojas',len(qf));continue
        elif 'branches' in m:
            ext=np.zeros(nc);mx=np.full((nc,3),-1e9);mn=np.full((nc,3),1e9);np.maximum.at(mx,lab,v);np.minimum.at(mn,lab,v);ext=np.linalg.norm(mx-mn,axis=1);o_=np.argsort(-ext);keep=np.zeros(nc,bool);tot=0
            for c in o_:
                keep[c]=True;tot+=sz[c]
                if tot>branchT*14:break
            tk=keep[lab[t2[:,0]]]
        else:tk=np.ones(len(t2),bool)
        t3=t2[tk];uu=uv[lt[tk]].reshape(-1,2);ids2,inv2=np.unique(t3,return_inverse=True);q=bpy.data.meshes.new(name+m);q.from_pydata(v[ids2].tolist(),[],inv2.reshape(-1,3).tolist());q.uv_layers.new(name='UVMap').data.foreach_set('uv',uu.reshape(-1));q.materials.append(me.materials[k]);ob=bpy.data.objects.new(name+'_'+('leaves' if 'leaves' in m else 'wood'),q);bpy.context.collection.objects.link(ob);tg={'leaves':0,'branches':branchT}.get(m.split('_')[-1],trunkT)
        if tg and len(q.polygons)>tg:
            act(ob);bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.remove_doubles(threshold=.0005);bpy.ops.object.mode_set(mode='OBJECT');d=ob.modifiers.new('d','DECIMATE');d.ratio=tg/len(q.polygons);bpy.ops.object.modifier_apply(modifier='d')
        clean_mat(me.materials[k],1024 if 'leaves' in m else 512);res.append(ob);print('   ->',len(ob.data.polygons))
    s=H/(co[:,2].max()-co[:,2].min());z0=co[:,2].min();base=co[co[:,2]<z0+.15*(co[:,2].max()-z0)].mean(0)
    for ob in res:
        ob.data.transform(Matrix.Scale(s,4)@Matrix.Translation(Vector((-base[0],-base[1],-z0-.05))));act(ob);bpy.ops.object.shade_smooth()
    bpy.data.objects.remove(o)
tree('treeA','tree_small_02',4600,3.3,900,1500,6.6)
tree('treeB','jacaranda_tree',5200,4.6,1100,1800,8.4)
bpy.ops.object.select_all(action='DESELECT')
bpy.ops.export_scene.gltf(filepath=OUT+'/props_raw.glb',export_format='GLB',export_animations=False,export_yup=True,export_image_format='WEBP',export_image_quality=80)
json.dump(info,open(OUT+'/props.json','w'))
