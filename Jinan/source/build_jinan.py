#!/usr/bin/env python3
"""Build Shandong University · Jinan (Central Campus) — independent Blender 5.2 scene.

Run:  Blender -b --python source/build_jinan.py
Outputs: Shandong_University_Jinan_Center_Campus.blend, walk_spawns.json
"""
import bpy, sys, os, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
from mathutils import Vector
import jinan_common as JC
import jinan_buildings as JB
import jinan_landmarks as JL
import jinan_site as JS

DATA = json.load(open(os.path.join(ROOT, 'data', 'campus_data.json'), encoding='utf-8'))
OUT_BLEND = os.path.join(ROOT, 'Shandong_University_Jinan_Center_Campus.blend')
OUT_SPAWNS = os.path.join(ROOT, 'walk_spawns.json')


# ============================================================================ scene reset / collections
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.name = '山东大学 · 济南中心校区'
    scn.unit_settings.system = 'METRIC'
    scn.unit_settings.scale_length = 1.0
    scn.unit_settings.length_unit = 'METERS'
    scn.render.engine = 'BLENDER_EEVEE'
    scn.render.resolution_x = 1920
    scn.render.resolution_y = 1080
    scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = 'PNG'
    scn.render.image_settings.color_mode = 'RGB'
    scn.render.image_settings.color_depth = '8'
    scn.render.film_transparent = False
    scn.render.fps = 30
    scn.eevee.taa_render_samples = 48
    try:
        scn.eevee.use_raytracing = False
        scn.eevee.use_shadows = True
        scn.eevee.ray_tracing_options.resolution_scale = '2'
    except Exception as e:
        print('eevee setting', e)
    scn.view_settings.view_transform = 'AgX'
    for _look in ('AgX - High Contrast', 'Medium High Contrast'):
        try:
            scn.view_settings.look = _look
            break
        except Exception:
            continue
    scn.view_settings.exposure = -0.2
    scn.view_settings.gamma = 1.0
    return scn


def setup_world(scn, cam_coll):
    w = bpy.data.worlds.new('天空_济南_午后晴空')
    scn.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    bg.inputs['Strength'].default_value = 0.085
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = math.radians(30.0)
    sky.sun_rotation = math.radians(215.0)
    sky.sun_intensity = 0.35
    for k, v in (('air_density', 1.0), ('aerosol_density', 2.2), ('dust_density', 2.2), ('ozone_density', 1.0)):
        try:
            setattr(sky, k, v)
        except Exception:
            pass
    try:
        sky.sun_disc = False
    except Exception:
        pass
    nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    # warm fill area light: soft bounce from the opposite (north-west), low energy
    ld = bpy.data.lights.new('LIGHT_天光补光', 'SUN')
    ld.energy = 11.0
    ld.angle = math.radians(1.6)
    ld.color = (1.0, 0.89, 0.74)
    lo = bpy.data.objects.new('LIGHT_太阳_西南向暖光', ld)
    cam_coll.objects.link(lo)
    # sun from SW (lighting south & west facades), elevation ~36°
    sun_dir = Vector((0.50, 0.60, -0.60)).normalized()   # direction the light travels (toward NE & down)
    lo.rotation_euler = sun_dir.to_track_quat('-Z', 'Y').to_euler()
    lo.location = (-300, -450, 420)
    # area fill
    ad = bpy.data.lights.new('LIGHT_北侧柔光', 'AREA')
    ad.energy = 60.0
    ad.shape = 'RECTANGLE'
    ad.size = 500.0
    ad.size_y = 400.0
    ad.color = (0.72, 0.82, 1.0)
    ao = bpy.data.objects.new('LIGHT_大面积补光', ad)
    cam_coll.objects.link(ao)
    ao.location = (250, 520, 180)
    ao.rotation_euler = (Vector((0, 0, 20)) - Vector(ao.location)).to_track_quat('-Z', 'Y').to_euler()
    # warm understory fill for the plane-tree grove (文渊林) camera
    pl = bpy.data.lights.new('LIGHT_文渊林_林下补光', 'POINT')
    pl.energy = 2600.0
    pl.color = (1.0, 0.88, 0.70)
    pl.shadow_soft_size = 4.0
    po = bpy.data.objects.new('LIGHT_文渊林_林下补光', pl)
    cam_coll.objects.link(po)
    po.location = (-128, -188, 8.0)
    return w


def add_camera(name, loc, target, lens, coll, ortho_scale=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.clip_start = 0.3
    cd.clip_end = 6000.0
    if ortho_scale:
        cd.type = 'ORTHO'; cd.ortho_scale = ortho_scale
    ob = bpy.data.objects.new(name, cd)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


def build_cameras(coll):
    cams = {}
    cams['overview'] = add_camera('CAM_01_overview_校园航拍总览', (540, -960, 710), (0, -45, 5), 36, coll)
    cams['hero'] = add_camera('CAM_02_hero_知新楼', (48, -262, 52), (-12, 28, 66), 30, coll)
    cams['library'] = add_camera('CAM_03_图书馆_大成广场', (-115, -392, 55), (-20, -270, 8), 42, coll)
    cams['ground'] = add_camera('CAM_04_ground_大成广场人视', (-21.0, -432, 1.75), (-20.5, -260, 27), 21, coll)
    cams['forest'] = add_camera('CAM_05_文渊林_法桐隧道', (-128, -163, 2.2), (-128, -210, 4.5), 21, coll)
    cams['sports'] = add_camera('CAM_06_体育场与体育馆', (110, 60, 120), (-92, 190, 5), 32, coll)
    cams['jixia'] = add_camera('CAM_07_稷下广场', (-178, 320, 58), (-236, 185, 2), 30, coll)
    cams['shaw'] = add_camera('CAM_08_邵逸夫科学馆', (258, -160, 48), (135, -88, 9), 30, coll)
    return cams


# ============================================================================ spawns
def make_spawns():
    # yaw: 0=+Y north, 90=+X east, 180=-Y south, -90=-X west ; pitch positive = look up
    raw = [
        ('中心校区南门 · 入口', [-21.2, -455.0, 0.0], 0.0, 4.0),
        ('大成广场 · 校规石前', [-44.0, -438.0, 0.0], -18.0, 3.0),
        ('大成广场 · 中心水系', [-37.5, -370.0, 0.0], 0.0, 2.0),
        ('文理图书馆 · 南门', [-19.5, -292.0, 0.0], 0.0, 12.0),
        ('文渊林 · 法桐林', [-126.0, -215.0, 0.0], 100.0, 6.0),
        ('知新楼 · 前广场', [-35.0, -5.0, 0.0], 0.0, 24.0),
        ('邵逸夫科学馆 · 草坪', [120.0, -124.0, 0.0], 0.0, 12.0),
        ('体育场 · 田径场', [-124.0, 92.0, 0.0], 0.0, 2.0),
        ('体育馆 · 南入口', [-7.0, 98.0, 0.0], 0.0, 14.0),
        ('稷下广场 · 智泉', [-236.0, 270.0, 0.0], 180.0, -2.0),
        ('第一食堂 · 生活区', [-200.0, -25.0, 0.0], 0.0, 4.0),
        ('北门 · 北2门', [-7.0, 300.0, 0.0], 180.0, 2.0),
        ('西门 · 立德大道', [-343.0, -158.0, 0.0], 90.0, 0.0),
    ]
    return [{'name': n, 'pos': p, 'yaw': y, 'pitch': pi} for (n, p, y, pi) in raw]


# ============================================================================ main
def main():
    t0 = time.time()
    scn = reset_scene()
    JC.setup_materials()
    JC.load_fonts()

    coll_root = scn.collection
    C_ground = JC.new_collection('00_场地基底', coll_root)
    C_road = JC.new_collection('01_道路与铺装', coll_root)
    C_green = JC.new_collection('02_绿地与水系', coll_root)
    C_bld = JC.new_collection('03_建筑群_OSM', coll_root)
    C_bld_a = JC.new_collection('03a_教学科研', C_bld)
    C_bld_b = JC.new_collection('03b_学生生活', C_bld)
    C_bld_c = JC.new_collection('03c_服务设施', C_bld)
    C_lm = JC.new_collection('04_地标精修', coll_root)
    LM = {
        'zhixin': JC.new_collection('04a_知新楼', C_lm),
        'library': JC.new_collection('04b_文理图书馆', C_lm),
        'gate': JC.new_collection('04c_正南门', C_lm),
        'dacheng': JC.new_collection('04d_大成广场', C_lm),
        'jixia': JC.new_collection('04e_稷下广场', C_lm),
        'sports': JC.new_collection('04f_体育馆与体育场', C_lm),
        'shaw': JC.new_collection('04g_邵逸夫科学馆', C_lm),
        'forest': JC.new_collection('04h_文渊林与雕塑', C_lm),
        'gates': JC.new_collection('04i_北门与西门', C_lm),
    }
    C_tree = JC.new_collection('05_植被', coll_root)
    C_proto = JC.new_collection('91_树木原型', coll_root)
    C_furn = JC.new_collection('06_设施与标识', coll_root)
    C_ctx = JC.new_collection('07_周边街区', coll_root)
    C_cam = JC.new_collection('08_光照与相机', coll_root)
    C_col = JC.new_collection('90_Collision', coll_root)

    # ---- ground / greens / roads / context
    JS.build_ground(DATA, C_ground)
    JS.build_greens(DATA, C_green)
    JS.build_roads(DATA, C_road)
    JS.build_context(DATA, C_ctx)

    # ---- buildings
    bs = {b['id']: b for b in DATA['buildings']}
    special = {'zhixin', 'library', 'shao', 'gym', 'sports_hall'}
    generic = [b for b in DATA['buildings'] if b['category'] not in special and b['id'] != 162934150]
    print('generic buildings', len(generic))
    for i, b in enumerate(generic):
        cat = b['category']
        if cat in ('dorm', 'dining'):
            target = C_bld_b
        elif cat in ('academic', 'research', 'admin', 'culture'):
            target = C_bld_a
        else:
            target = C_bld_c
        try:
            JB.build_generic(b, target)
        except Exception as e:
            import traceback; traceback.print_exc()
            print('FAILED building', b['id'], b.get('name'), e)
        if i % 20 == 0:
            print('  built', i, time.time() - t0, flush=True)

    # ---- landmarks
    JL.build_zhixin(DATA, LM['zhixin'])
    for bid in (1551438619, 1551438615, 1551438616, 1551438617, 1551438618):
        JB.build_generic(bs[bid], LM['library'], style=dict(JB.STYLES['library']))
    JL.build_library_extras(DATA, LM['library'])
    JB.build_generic(bs[162814943], LM['shaw'], style=dict(JB.STYLES['shaw']))
    JL.build_shaw_extras(DATA, LM['shaw'])
    JB.build_gym(bs[162818102], LM['sports'])
    JB.build_sports_hall(bs[160843566], LM['sports'])
    JL.build_stadium(DATA, LM['sports'])
    JL.build_basketball(DATA, LM['sports'])
    JL.build_south_gate(DATA, LM['gate'])
    JL.build_dacheng(DATA, LM['dacheng'])
    JL.build_jixia(DATA, LM['jixia'])
    JL.build_wenyuanlin(DATA, LM['forest'])
    JL.build_horse_sculpture(LM['forest'])
    JL.build_other_gates(DATA, LM['gates'])
    print('landmarks done', time.time() - t0, flush=True)

    # ---- trees & furniture
    blocked = []
    # keep trees away from the giant gate circle & forecourts (plaza rows handled separately)
    JS.build_trees(DATA, C_tree, C_proto, blocked)
    JS.build_furniture(DATA, C_furn)
    # hide prototypes: Collection Info in Geometry Nodes still renders instances
    C_proto.hide_render = True
    C_proto.hide_viewport = True
    print('trees & furniture done', time.time() - t0, flush=True)

    # ---- collision
    col = JS.build_collision(DATA, C_col)
    print('collision tris', sum(len(p.vertices) - 2 for p in col.data.polygons), flush=True)

    # ---- cameras / lights
    cams = build_cameras(C_cam)
    setup_world(scn, C_cam)
    scn.camera = cams['overview']

    # ---- scene metadata (walkthrough contract)
    spawns = make_spawns()
    scn['campus_name'] = '山东大学（济南中心校区）'
    scn['campus_city'] = '济南 · 历城'
    scn['walk_spawns'] = json.dumps(spawns, ensure_ascii=False)
    scn['walk_default'] = 0
    scn['walk_collision_collection'] = '90_Collision'
    scn['walk_collision_object'] = 'COL_Collision'
    scn['walk_eye_height'] = 1.70
    scn['campus_scale'] = '1 BU = 1 m · +X 东 +Y 北 +Z 上 · 地面 z=0'
    scn['campus_data_license'] = '© OpenStreetMap contributors · ODbL 1.0 · https://www.openstreetmap.org/copyright'
    scn['campus_osm_boundary_way'] = 31734968
    scn['campus_osm_snapshot'] = DATA['meta'].get('osm_snapshot', '')
    scn['campus_build_date'] = '2026-12-16'
    scn['campus_note'] = '非测绘；普通建筑来自 OSM footprint，高度多为估算；地标为参考公开资料的风格化再创作。'
    json.dump(spawns, open(OUT_SPAWNS, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

    # ---- text blocks
    txt = bpy.data.texts.new('开始阅读 · README')
    txt.write('山东大学 · 济南中心校区 | Shandong University, Jinan Central Campus\n'
              '1 BU = 1 m; +X east, +Y north, +Z up; ground z=0.\n'
              'OSM boundary way 31734968 snapshot 2026-12-16, © OpenStreetMap contributors, ODbL 1.0.\n'
              '95 campus buildings, 448 context blocks, 4 water polygons, 78 campus road ways.\n'
              'Main axis (south → north): 正南门 → 大成广场 → 文理图书馆 → 知新楼 → 体育场 / 体育馆 → 北门.\n'
              'Landmarks: 知新楼 A座 139.1m (27F + clock tower), 文理图书馆, 正南门, 大成广场, 稷下广场,\n'
              '体育馆刀片立面 + 田径场, 邵逸夫科学馆, 文渊林, 八马同槽铜像, 第一食堂与公寓生活区.\n'
              'Walkthrough: use scene props walk_spawns / walk_collision_object (COL_Collision in 90_Collision),\n'
              'walk_eye_height=1.70, walk_default=0. Spawns also in walk_spawns.json.\n'
              'Cameras CAM_01..CAM_08 are stored in 08_光照与相机.\n'
              'Not a survey; heights without OSM tags are estimates. See README.md for full notes.\n')
    src = bpy.data.texts.new('数据来源与许可 · SOURCES')
    src.write('OpenStreetMap · Geofabrik-free official OSM API 0.6 map tiles (cached in data/raw/osm_tiles).\n'
              'Boundary: way 31734968 山东大学(中心校区); snapshot 2026-12-16T06:57:05Z.\n'
              'License: Open Database License (ODbL) 1.0 — © OpenStreetMap contributors.\n'
              'https://www.openstreetmap.org/copyright\n'
              'Reference (not embedded):\n'
              ' - 新校门暨大成广场落成 http://view.sdu.edu.cn/info/1026/46078.htm\n'
              ' - 知新楼A座竣工验收 http://www.jj.sdu.edu.cn/info/1004/1371.htm\n'
              ' - 体育馆“刀片”立面 http://sd.dzwww.com/sdnews/201702/t20170222_15578816_3.htm\n'
              ' - 邵逸夫科学馆旧报道 https://www.media.sdu.edu.cn/info/1002/19876.htm\n'
              ' - 云游攻略 (总建筑面积 127455 m²; 大成/稷下细节) 校方公众号\n'
              'All materials procedural; fonts: system Songti/Heiti/Hiragino packed into blend.\n')

    # ---- save
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print('SAVED', OUT_BLEND, os.path.getsize(OUT_BLEND), 'in', round(time.time() - t0, 1), 's')
    print('OBJECTS', len(bpy.data.objects), 'MESHES', len(bpy.data.meshes), 'COLLECTIONS', len(bpy.data.collections))
    tris = 0
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data:
            o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
    print('TOTAL_TRIS (base meshes)', tris)


if __name__ == '__main__':
    main()
