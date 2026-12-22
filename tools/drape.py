"""RETA - tela simulada en Blender y horneada con Cycles.
La prenda ligera se subdivide, cae sobre el cuerpo con fisica de tela y su relieve (normales) y sombras (oclusion) se
imprimen en una textura que usa el modelo ligero del juego. Lo llama build_characters.py"""
import bpy, numpy as np, cv2, os
def obj(name, v, q, uv=None):
    me = bpy.data.meshes.new(name); fs = [list(dict.fromkeys(f)) for f in q.tolist()]; me.from_pydata(np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1).tolist(), [], fs)
    if uv is not None:
        U = []
        for f, g, u in zip(q.tolist(), fs, uv): U += [c for vi in g for c in u[f.index(vi)].tolist()]
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', U)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o
def act(o):
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
def co(me): a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a); a = a.reshape(-1, 3); return np.stack([a[:, 0], a[:, 2], -a[:, 1]], 1)
def drape(piece, body_v, body_q, pin, grow=.05, frames=42, levels=2, bend=.12):
    """regresa (vertices nuevos de la prenda ligera, objeto de alta)"""
    sc = bpy.context.scene; sc.gravity = (0, 0, -9.81); sc.frame_start = 1; sc.frame_end = frames
    B = obj('cuerpo', body_v, body_q); m = B.modifiers.new('c', 'COLLISION'); B.collision.thickness_outer = .0035; B.collision.cloth_friction = 9
    H = obj('alta', piece.v, piece.q, piece.uv); act(H); s = H.modifiers.new('s', 'SUBSURF'); s.levels = levels; s.boundary_smooth = 'PRESERVE_CORNERS'; s.uv_smooth = 'NONE'
    g = H.vertex_groups.new(name='pin')
    for i in np.nonzero(pin > .02)[0].tolist(): g.add([i], float(pin[i]), 'REPLACE')
    bpy.ops.object.modifier_apply(modifier='s'); c = H.modifiers.new('t', 'CLOTH'); S = c.settings; S.quality = 9; S.mass = .16; S.tension_stiffness = 14; S.compression_stiffness = 14; S.shear_stiffness = 4; S.bending_stiffness = bend; S.air_damping = 2; S.vertex_group_mass = 'pin'; S.shrink_min = -grow; S.shrink_max = -grow; c.collision_settings.distance_min = .0035; c.collision_settings.collision_quality = 3; c.point_cache.frame_end = frames
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(H.evaluated_get(dg)); H.modifiers.clear(); H.data = me; me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); bpy.data.objects.remove(B)
    v = co(me); n = len(piece.v); d = np.linalg.norm(v[:n] - piece.v, axis=1); print('  tela', len(v), 'verts, mov medio', round(float(d.mean()), 4), 'max', round(float(d.max()), 3)); return v[:n].copy(), H
def bake(piece, low_v, H, path, size=1024):
    L = obj('baja', low_v, piece.q, piece.uv); im = bpy.data.images.new('b', size, size, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; m = bpy.data.materials.new('b'); m.use_nodes = True; t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = im; m.node_tree.nodes.active = t; L.data.materials.append(m)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; act(L); H.select_set(True); R = []
    for x in bpy.data.objects: x.hide_render = x not in (L, H)  # nada mas debe hacer sombra
    for kind, sm in (('NORMAL', 6), ('AO', 48)):
        sc.cycles.samples = sm; bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=.035, max_ray_distance=.09, margin=12, use_clear=True); R.append(np.array(im.pixels[:], np.float32).reshape(size, size, 4)[::-1])
    n, a = R; o = np.dstack([n[..., 0], n[..., 1], a[..., 0]]); miss = (a[..., 0] < .02) | (n[..., 3] < .5); lp = np.array(o); lp[miss] = [.5, .5, .95]; w_ = cv2.GaussianBlur((~miss).astype(np.float32), (0, 0), 3); f_ = cv2.GaussianBlur(np.where(miss[..., None], 0, o).astype(np.float32), (0, 0), 3) / np.maximum(w_, .02)[..., None]; o = np.where(miss[..., None], np.where(w_[..., None] > .05, f_, lp), o); o[..., 2] = cv2.GaussianBlur(o[..., 2], (0, 0), 1.6); cv2.imwrite(path, (np.clip(o, 0, 1)[..., ::-1] * 255).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, 90]); print('  horneado', os.path.basename(path), os.path.getsize(path)); bpy.data.objects.remove(L)
    for x in bpy.data.objects: x.hide_render = False
