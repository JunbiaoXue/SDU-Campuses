#!/usr/bin/env python3
"""Headless QA for an SDU campus .blend.

Usage:
  Blender -b <campus.blend> --python qa_campus.py -- [output.json]

Checks: geometry scale/counts, collections, materials, packed assets, cameras,
walk_spawns + collision height-field validity. Read-only; never saves the blend.
"""
import bpy, sys, os, json, math, time
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
outjson = args[0] if args else None
scene = bpy.context.scene
dg = bpy.context.evaluated_depsgraph_get()

def tri_count_mesh(me):
    try:
        me.calc_loop_triangles()
        return len(me.loop_triangles), len(me.polygons), len(me.vertices)
    except Exception:
        return 0, 0, len(me.vertices)

report = {'file': bpy.data.filepath, 'blender': bpy.app.version_string, 'scene': scene.name}
report['scene_props'] = {k: scene[k] for k in scene.keys() if k != '_RNA_UI'}
report['render'] = {'engine': scene.render.engine, 'resolution': [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
                    'world': scene.world.name if scene.world else None}
report['counts'] = {t: sum(1 for o in bpy.data.objects if o.type == t) for t in sorted(set(o.type for o in bpy.data.objects))}
report['datablocks'] = {'objects': len(bpy.data.objects), 'meshes': len(bpy.data.meshes), 'materials': len(bpy.data.materials),
                        'collections': len(bpy.data.collections), 'images': len(bpy.data.images), 'fonts': len(bpy.data.fonts),
                        'texts': len(bpy.data.texts), 'node_groups': len(bpy.data.node_groups), 'actions': len(bpy.data.actions)}

# collections
cols = []
for c in bpy.data.collections:
    obs = [o for o in c.objects]
    mt = sum((len(o.data.polygons) if o.type == 'MESH' and o.data else 0) for o in obs)
    cols.append({'name': c.name, 'objects': len(obs), 'polys': mt, 'hide_render': c.hide_render, 'hide_viewport': c.hide_viewport})
report['collections'] = sorted(cols, key=lambda x: -x['polys'])

# meshes
meshes = []
total_tris = total_faces = total_verts = 0
render_tris = 0; render_faces = 0
bad_nonfinite = 0
all_min = Vector((1e30, 1e30, 1e30)); all_max = Vector((-1e30, -1e30, -1e30))
for o in bpy.data.objects:
    if o.type != 'MESH' or not o.data:
        continue
    me = o.data
    tr, po, ve = tri_count_mesh(me)
    total_tris += tr; total_faces += po; total_verts += ve
    renderable = not (o.hide_render or any(c.hide_render for c in o.users_collection))
    if renderable:
        render_tris += tr; render_faces += po
    try:
        for co in o.bound_box:
            w = o.matrix_world @ Vector(co)
            if not all(math.isfinite(v) for v in w):
                bad_nonfinite += 1; break
            all_min.x = min(all_min.x, w.x); all_min.y = min(all_min.y, w.y); all_min.z = min(all_min.z, w.z)
            all_max.x = max(all_max.x, w.x); all_max.y = max(all_max.y, w.y); all_max.z = max(all_max.z, w.z)
    except Exception:
        pass
    meshes.append({'name': o.name, 'tris': tr, 'polys': po, 'verts': ve, 'hide_render': bool(o.hide_render),
                   'collections': [c.name for c in o.users_collection], 'dims': [round(v, 2) for v in o.dimensions]})
report['geometry'] = {'total_tris': total_tris, 'total_polys': total_faces, 'total_verts': total_verts,
                      'renderable_tris': render_tris, 'renderable_polys': render_faces,
                      'mesh_objects': len(meshes), 'bad_nonfinite_bbox': bad_nonfinite,
                      'bbox_min': [round(v, 2) for v in all_min], 'bbox_max': [round(v, 2) for v in all_max],
                      'bbox_dims': [round(all_max[i] - all_min[i], 2) for i in range(3)]}
report['largest_meshes'] = sorted(meshes, key=lambda x: -x['tris'])[:15]

# materials
mats = []
for m in bpy.data.materials:
    users = m.users
    mats.append({'name': m.name, 'users': users})
report['materials'] = mats

# external assets
imgs = []
for im in bpy.data.images:
    if im.source == 'FILE' or im.filepath:
        if im.type in ('RENDER_RESULT', 'COMPOSITING'):
            continue
        packed = bool(im.packed_file) or bool(im.packed_files)
        imgs.append({'name': im.name, 'filepath': im.filepath, 'packed': packed, 'size': list(im.size)})
report['images'] = imgs
report['external_images_unpacked'] = [x['name'] for x in imgs if not x['packed'] and x.get('filepath')]
fonts = []
for f in bpy.data.fonts:
    if f.filepath and f.filepath != '<builtin>':
        fonts.append({'name': f.name, 'filepath': f.filepath, 'packed': bool(f.packed_file)})
report['fonts'] = fonts
report['external_fonts_unpacked'] = [x['name'] for x in fonts if not x['packed']]
report['libraries'] = [l.filepath for l in bpy.data.libraries]

# cameras / lights
report['cameras'] = [{'name': o.name, 'type': o.data.type, 'lens': round(o.data.lens, 1), 'location': [round(v, 2) for v in o.location]} for o in bpy.data.objects if o.type == 'CAMERA']
report['lights'] = [{'name': o.name, 'type': o.data.type, 'energy': round(getattr(o.data, 'energy', 0), 1)} for o in bpy.data.objects if o.type == 'LIGHT']
report['texts'] = [{'name': t.name, 'chars': len(t.as_string())} for t in bpy.data.texts]

# walkthrough interface
spawns = []
try:
    raw = scene.get('walk_spawns', '[]')
    spawns = json.loads(raw) if isinstance(raw, str) else list(raw)
except Exception as e:
    report['spawns_parse_error'] = str(e)

colname = scene.get('walk_collision_object', 'COL_Collision')
col = bpy.data.objects.get(colname)
report['collision'] = {'object': colname, 'found': bool(col)}
if col and col.type == 'MESH':
    me = col.data
    me.calc_loop_triangles()
    verts = [tuple(col.matrix_world @ v.co) for v in me.vertices]
    tris = [tuple(t.vertices) for t in me.loop_triangles]
    report['collision'].update({'tris': len(tris), 'verts': len(verts), 'hide_render': bool(col.hide_render), 'hide_viewport': bool(col.hide_viewport),
                                 'collections': [c.name for c in col.users_collection]})
    bvh = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    def ground(x, y, ztop=500.0):
        hit = bvh.ray_cast(Vector((x, y, ztop)), Vector((0, 0, -1)))
        loc = hit[0]
        return None if loc is None else float(loc.z)
    report['collision']['bbox_z'] = [round(min(v[2] for v in verts), 2), round(max(v[2] for v in verts), 2)]
    report['spawn_checks'] = []
    for i, s in enumerate(spawns):
        try:
            x, y, z = [float(v) for v in s['pos']]
            g = ground(x, y)
            g2 = ground(x + 0.3, y) if g is not None else None
            g3 = ground(x - 0.3, y) if g is not None else None
            ok = g is not None and abs(g - z) < 0.35 and abs((g2 if g2 is not None else 99) - z) < 0.35 and abs((g3 if g3 is not None else 99) - z) < 0.35
            report['spawn_checks'].append({'i': i, 'name': s.get('name'), 'pos': [round(x, 2), round(y, 2), round(z, 2)], 'ground_z': None if g is None else round(g, 3), 'ok': bool(ok)})
        except Exception as e:
            report['spawn_checks'].append({'i': i, 'name': str(s)[:80], 'ok': False, 'error': str(e)})
else:
    report['spawn_checks'] = []

# simple spawn report
report['spawns_count'] = len(spawns)
report['spawns'] = [{'name': s.get('name'), 'pos': [round(float(v), 2) for v in s.get('pos', [])], 'yaw': s.get('yaw'), 'pitch': s.get('pitch')} for s in spawns if isinstance(s, dict)]
report['timestamp'] = time.strftime('%Y-%m-%d %H:%M:%S')

if outjson:
    os.makedirs(os.path.dirname(os.path.abspath(outjson)), exist_ok=True)
    with open(outjson, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print('QA_WROTE', outjson)
print('QA_SUMMARY', json.dumps({k: report[k] for k in ('counts','datablocks','geometry','external_images_unpacked','external_fonts_unpacked','spawns_count','cameras') if k in report}, ensure_ascii=False))
print('QA_COLLISION', json.dumps(report['collision'], ensure_ascii=False))
if report.get('spawn_checks'):
    print('QA_SPAWNS', json.dumps(report['spawn_checks'], ensure_ascii=False))
