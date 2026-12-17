#!/usr/bin/env python3
"""Build Shandong University · Qingdao Campus (Aoshan Bay, Jimo) — independent Blender 5.2 scene.

Run:  /Applications/Blender.app/Contents/MacOS/Blender -b --python source/build_qingdao.py
Outputs: Shandong_University_Qingdao_Campus.blend, walk_spawns.json  (in SDU_Campuses/Qingdao/)
"""
import bpy, sys, os, json, math, random, time
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
from mathutils import Vector
import qingdao_common as JC
import qingdao_buildings as QB
import qingdao_site as QS
import qingdao_roofs as QR
import qingdao_icons as QI
import qingdao_places as QP

DATA = json.load(open(os.path.join(ROOT, 'data', 'campus_data.json'), encoding='utf-8'))
OUT_BLEND = os.path.join(ROOT, 'Shandong_University_Qingdao_Campus.blend')
OUT_SPAWNS = os.path.join(ROOT, 'walk_spawns.json')


# ============================================================================ scene reset
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    scn.name = '山东大学 · 青岛校区'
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
    scn.view_settings.exposure = -0.22
    scn.view_settings.gamma = 1.0
    return scn


def setup_world(scn, cam_coll):
    w = bpy.data.worlds.new('天空_青岛_海滨晴空')
    scn.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes['Background']
    bg.inputs['Strength'].default_value = 0.070
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_elevation = math.radians(39.0)
    sky.sun_rotation = math.radians(212.0)
    sky.sun_intensity = 0.32
    for k, v in (('air_density', 1.0), ('aerosol_density', 1.1), ('dust_density', 1.1), ('ozone_density', 1.25)):
        try:
            setattr(sky, k, v)
        except Exception:
            pass
    try:
        sky.sun_disc = False
    except Exception:
        pass
    nt.links.new(sky.outputs['Color'], bg.inputs['Color'])
    # crisp warm sun from the south-west, lighting west + south landmark facades
    ld = bpy.data.lights.new('LIGHT_太阳_西南向清朗日光', 'SUN')
    ld.energy = 9.6
    ld.angle = math.radians(1.15)
    ld.color = (1.0, 0.895, 0.77)
    lo = bpy.data.objects.new('LIGHT_太阳_西南向清朗日光', ld)
    cam_coll.objects.link(lo)
    sun_dir = Vector((0.47, 0.56, -0.68)).normalized()
    lo.rotation_euler = sun_dir.to_track_quat('-Z', 'Y').to_euler()
    lo.location = (-300, -450, 420)
    # broad cool sky fill
    ad = bpy.data.lights.new('LIGHT_天空蓝色柔光', 'AREA')
    ad.energy = 58.0
    ad.shape = 'RECTANGLE'
    ad.size = 620.0
    ad.size_y = 480.0
    ad.color = (0.68, 0.81, 1.0)
    ao = bpy.data.objects.new('LIGHT_大面积天光补光', ad)
    cam_coll.objects.link(ao)
    ao.location = (250, 420, 220)
    ao.rotation_euler = (Vector((30, 0, 20)) - Vector(ao.location)).to_track_quat('-Z', 'Y').to_euler()
    return w


def add_camera(name, loc, target, lens, coll):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.clip_start = 0.25
    cd.clip_end = 8000.0
    ob = bpy.data.objects.new(name, cd)
    coll.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


def build_cameras(coll):
    cams = {}
    cams['overview'] = add_camera('CAM_01_overview_校园航拍总览', (540, -1335, 760), (55, -265, 2), 29, coll)
    cams['library'] = add_camera('CAM_02_hero_图书馆_红瓦石材采光顶', (-26, -92, 68), (180, 65, 40), 36, coll)
    cams['museum'] = add_camera('CAM_03_博物馆_鼎形白墙蓝幕铜板', (18, -645, 20.5), (72, -522, 16.0), 31, coll)
    cams['gym'] = add_camera('CAM_04_体育馆_碧波帆影月形屋盖', (32, -618, 44), (-112, -735, 13.5), 29, coll)
    cams['axis'] = add_camera('CAM_05_ground_西门育贤广场轴线', (-215, 64.5, 1.90), (160, 64.7, 21.0), 25, coll)
    cams['axis2'] = add_camera('CAM_06_ground_育贤广场东望图书馆', (-142, 63.5, 1.80), (180, 65, 23.0), 27, coll)
    cams['huiwen'] = add_camera('CAM_07_会文广场_双楼对置', (318, 57.5, 21), (480, 62, 8.5), 30, coll)
    cams['courts'] = add_camera('CAM_08_华岗苑振声苑_红瓦院落', (-156, -25, 64), (-24, -268, 7), 36, coll)
    cams['dorm'] = add_camera('CAM_09_凤凰居_红瓦生活区', (110, -548, 62), (385, -900, 8), 33, coll)
    cams['gym_forecourt'] = add_camera('CAM_10_体育馆_帆影与碧波前广场', (-192, -792, 12.5), (-98, -730, 13.5), 25, coll)
    return cams


# ============================================================================ spawns
def make_spawns():
    raw = [
        ('正门（西门）· 两座石塔题字前', [-196.0, 64.5, 0.0], 90.0, 7.0),
        ('育贤广场 · 中轴喷泉西侧', [-117.5, 64.5, 0.0], 90.0, 9.0),
        ('育贤广场 · 春花坛与校训石', [-124.0, 41.5, 0.0], 58.0, 12.0),
        ('图书馆西南草坪 · 仰拍红瓦与采光顶', [87.0, -10.0, 0.0], 52.0, 17.0),
        ('会文广场 · 喷泉雕塑与春花坛', [399.0, 44.0, 0.0], 66.0, 5.0),
        ('校友广场 · 南望博物馆鼎形白墙', [26.0, -594.0, 0.0], 33.0, 16.0),
        ('综合体育馆东北侧开敞地 · 碧波帆影', [-55.0, -655.0, 0.0], -145.0, 14.0),
        ('华岗苑—振声苑之间 · 林荫道', [-25.5, -220.5, 0.0], 180.0, 6.0),
        ('华岗苑 · 围合内院', [-25.5, -150.0, 0.0], 0.0, 4.0),
        ('振声苑 · 围合内院', [-25.5, -350.0, 0.0], 0.0, 4.0),
        ('凤凰居1号楼 · 红瓦院落', [250.0, -702.0, 0.0], -90.0, 10.0),
        ('曦园餐厅 · 生活区主街', [470.0, -748.0, 0.0], 0.0, 6.0),
        ('生命科学学院 · 科研内街', [247.5, -232.0, 0.0], 180.0, 11.0),
        ('东门 · 会文广场东端西望主轴', [585.0, 59.0, 0.0], -90.0, 4.0),
        ('北门 · 远北历史转译门塔', [82.0, 1222.0, 0.0], 0.0, 9.0),
        ('北区 · 景观湖西南岸', [-80.0, 1085.0, 0.0], 35.0, 2.0),
    ]
    return [{'name': n, 'pos': p, 'yaw': y, 'pitch': pi} for (n, p, y, pi) in raw]


# ============================================================================ building categorisation
SPECIAL_NAMES = ('图书馆', '博物馆', '体育馆', '振声苑', '华岗苑', '会文北楼', '会文南楼', '曦园餐厅')


def classify(b):
    name = b.get('name') or ''
    kind = b.get('kind') or 'university'
    if kind in ('dorm', 'expert_apartment', 'north_residence'):
        return 'dorm'
    if kind == 'canteen':
        return 'dining'
    if kind in ('college', 'lab_teaching', 'innovation'):
        return 'research'
    return 'academic'


def style_for(b, idx):
    name = b.get('name') or ''
    kind = b.get('kind') or 'university'
    if kind == 'canteen':
        return dict(QB.QSTYLES['dining'])
    if kind == 'lab_teaching':
        return dict(QB.QSTYLES['lab'])
    if kind == 'innovation':
        return dict(QB.QSTYLES['innovation'])
    if kind == 'gymnasium_small':
        return dict(QB.QSTYLES['sportshall'])
    if kind == 'college':
        table = {
            '生命科学学院北楼': 'college_c', '生命科学学院南楼': 'college_a', '计算机科学与技术学院': 'college_b',
            '信息科学与工程学院': 'college_a', '网络空间安全学院': 'college_mix', '环境工程与科学学院': 'college_c',
            '海洋研究院': 'college_b', '微生物国家重点实验室': 'lab',
        }
        return dict(QB.QSTYLES[table.get(name, 'college_a')])
    if b.get('levels', 3) <= 3 and kind == 'university':
        arr = ('univ_a', 'univ_b', 'univ_c', 'univ_b')
        return dict(QB.QSTYLES[arr[idx % 4]])
    return dict(QB.QSTYLES[('college_mix', 'univ_a', 'college_c')[idx % 3]])


# ============================================================================ main
def main():
    t0 = time.time()
    scn = reset_scene()
    JC.setup_materials()
    JC.load_fonts()
    QS.reset_registries()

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
        'library': JC.new_collection('04a_图书馆', C_lm),
        'museum': JC.new_collection('04b_博物馆', C_lm),
        'gym': JC.new_collection('04c_综合体育馆', C_lm),
        'west': JC.new_collection('04d_正门与育贤广场', C_lm),
        'huiwen': JC.new_collection('04e_会文广场', C_lm),
        'courts': JC.new_collection('04f_华岗苑与振声苑', C_lm),
        'dorm': JC.new_collection('04g_凤凰居与生活区', C_lm),
        'gates': JC.new_collection('04h_东门南门北门', C_lm),
    }
    C_tree = JC.new_collection('05_植被', coll_root)
    C_proto = JC.new_collection('91_树木原型', coll_root)
    C_furn = JC.new_collection('06_设施与标识', coll_root)
    C_cam = JC.new_collection('08_光照与相机', coll_root)
    C_col = JC.new_collection('90_Collision', coll_root)

    # ---- base layers
    JS_ground = QS.build_ground(DATA, C_ground)
    QS.build_greens(DATA, C_green)
    QS.build_aprons(DATA, C_road)
    QS.build_pitches(DATA, C_road)
    QS.build_roads(DATA, C_road)
    print('site base done', round(time.time() - t0, 1), flush=True)

    # ---- normalise building categories
    for b in DATA['buildings']:
        if 'category' not in b or b['category'] is None:
            b['category'] = classify(b)
        b['label'] = {'academic': '教学科研/公共建筑', 'research': '科研学院楼', 'dorm': '宿舍/公寓', 'dining': '餐厅'}.get(b['category'], b['category'])

    skip_ids = {'982199335', '13110946', '13110947'}
    skip_names = {'图书馆', '博物馆', '体育馆', '振声苑', '华岗苑', '会文北楼', '会文南楼', '曦园餐厅'}
    generic = [b for b in DATA['buildings'] if str(b['id']) not in skip_ids and (b.get('name') or '') not in skip_names]
    print('generic buildings', len(generic), flush=True)
    idx = 0
    for b in generic:
        if b['category'] == 'dorm':
            continue  # built with bespoke terracotta roofs in QP.build_dorm_roofs
        cat = b['category']
        if cat in ('dining',):
            target = C_bld_c
        elif cat == 'academic' and (b.get('kind') == 'university' and (b.get('levels') or 3) <= 3):
            target = C_bld_c
        elif cat in ('research', 'academic'):
            target = C_bld_a
        else:
            target = C_bld_c
        try:
            QB.build_generic(b, target, style=style_for(b, idx))
        except Exception as e:
            import traceback; traceback.print_exc()
            print('FAILED generic', b['id'], b.get('name'), e)
        idx += 1
    print('generic built', round(time.time() - t0, 1), flush=True)

    # ---- Huiwen north / south teaching blocks (bespoke stone + fins style)
    bs = {str(b['id']): b for b in DATA['buildings']}
    for bid in ('970257672', '970257673'):
        b = bs[bid]
        try:
            QB.build_generic(b, LM['huiwen'], style=dict(QB.QSTYLES['huiwen']))
        except Exception as e:
            import traceback; traceback.print_exc(); print('FAILED huiwen', e)
    # Xiyuan canteen
    try:
        QB.build_generic(bs['868015917'], LM['dorm'], style=dict(QB.QSTYLES['dining']))
    except Exception as e:
        import traceback; traceback.print_exc(); print('FAILED canteen', e)

    # ---- landmarks
    QI.build_library(DATA, LM['library'])
    QI.build_museum(DATA, LM['museum'])
    QI.build_gym(DATA, LM['gym'])
    print('icons done', round(time.time() - t0, 1), flush=True)
    QP.build_west_gate(DATA, LM['west'])
    QP.build_yuxian_square(DATA, LM['west'])
    QP.build_huiwen_square(DATA, LM['huiwen'])
    QP.build_courtyard(DATA, LM['courts'], '华岗苑', (-88.0, -187.0, 37.5, -62.0), 'college_c', 17.4, 4,
                       '红陶瓦', '红陶瓦_亮', '红陶瓦_脊', court_style='huagang', seed=1)
    QP.build_courtyard(DATA, LM['courts'], '振声苑', (-87.0, -393.0, 35.0, -255.0), 'college_a', 17.8, 4,
                       '红陶瓦', '红陶瓦_亮', '灰瓦_脊', court_style='zhensheng', seed=2)
    QP.build_dorm_roofs(DATA, LM['dorm'], bs)
    QP.build_east_gate(DATA, LM['gates'])
    QP.build_south_gate(DATA, LM['gates'])
    QP.build_north_gate(DATA, LM['gates'])
    print('places done', round(time.time() - t0, 1), flush=True)

    # ---- trees, furniture
    spawns = make_spawns()
    spawn_pts = [s['pos'] for s in spawns]
    QS.build_trees(DATA, C_tree, C_proto, blocked_fps=[], spawn_points=spawn_pts)
    QS.build_furniture(DATA, C_furn)
    C_proto.hide_render = True
    C_proto.hide_viewport = True
    print('trees & furniture done', round(time.time() - t0, 1), flush=True)

    # ---- collision
    custom_h = {'970257674': 71.3, '970257675': 36.0}
    for bid in QP.DORM_IDS + QP.EXPERT_IDS + QP.NORTH_IDS:
        custom_h[bid] = 24.9
    col = QS.build_collision(DATA, C_col, skip_ids=skip_ids, custom_heights=custom_h)
    print('collision tris', sum(len(p.vertices) - 2 for p in col.data.polygons), flush=True)

    # ---- cameras / lights / world
    cams = build_cameras(C_cam)
    setup_world(scn, C_cam)
    scn.camera = cams['overview']

    # ---- walkthrough metadata
    scn['campus_name'] = '山东大学（青岛校区）'
    scn['campus_city'] = '青岛 · 即墨'
    scn['walk_spawns'] = json.dumps(spawns, ensure_ascii=False)
    scn['walk_default'] = 0
    scn['walk_collision_collection'] = '90_Collision'
    scn['walk_collision_object'] = 'COL_Collision'
    scn['walk_eye_height'] = 1.70
    scn['campus_scale'] = '1 BU = 1 m · +X 东 +Y 北 +Z 上 · 地面 z=0'
    scn['campus_data_license'] = '© OpenStreetMap contributors · ODbL 1.0 · https://www.openstreetmap.org/copyright'
    scn['campus_osm_boundary_way'] = 548364981
    scn['campus_osm_snapshot'] = '2026-12-16 (campus_data.json 预处理快照)'
    scn['campus_build_date'] = '2026-12-16'
    scn['campus_note'] = '非测绘；51 栋 OSM 建筑轮廓为定位底图（高度多为估算），图书馆/博物馆/体育馆/振声苑/华岗苑/凤凰居屋顶等为据公开资料或设计推演的再创作。'
    json.dump(spawns, open(OUT_SPAWNS, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

    # ---- in-file text blocks
    txt = bpy.data.texts.new('开始阅读 · README')
    txt.write('山东大学 · 青岛校区 | Shandong University, Qingdao Campus\n'
              '1 BU = 1 m; +X east, +Y north, +Z up; ground z=0.\n'
              'OSM boundary way 548364981; snapshot 2026-12-16; (c) OpenStreetMap contributors, ODbL 1.0.\n'
              '51 OSM buildings, 140 road ways, 3 water polygons, 41 pitches, 7 green polygons.\n'
              'Main axis (west -> east): 正门（西门） -> 育贤广场 -> 图书馆 -> 会文广场（会文北/南楼） -> 东门.\n'
              'Landmarks: 图书馆 (12F stone + terracotta hipped ring roof + steel-glass lantern);\n'
              '博物馆 (abstract Ding: white walls, deep-blue glazing, bronze bamboo-slip corners, in the south);\n'
              '综合体育馆 (crescent "月" plan, Bibo Fanying sail roof ~35 m, silver/white);\n'
              '正门两座石塔 + 校名题字; 会文广场; 华岗苑/振声苑 four-wing walled courtyards with terracotta roofs;\n'
              '凤凰居/专家公寓/北区宿舍 red-tile pitched roofs + 曦园餐厅; 科研学院楼群 modern cool-grey curtain walls.\n'
              'Walkthrough: scene props walk_spawns / walk_collision_object (COL_Collision in 90_Collision),\n'
              'walk_eye_height=1.70, walk_default=0. Spawns also in walk_spawns.json.\n'
              'Cameras CAM_01..CAM_10 are stored in 08_光照与相机.\n'
              'Not a survey; see README.md for scope, confidence and licenses.\n')
    src = bpy.data.texts.new('数据来源与许可 · SOURCES')
    src.write('Data: SDU_Campuses/Qingdao/data/campus_data.json (copied to Qingdao/data)\n'
              '  - OpenStreetMap boundary way 548364981; OSM API/Overpass snapshot 2026-12-16.\n'
              '  - (c) OpenStreetMap contributors, Open Database License (ODbL) 1.0.\n'
              '  - https://www.openstreetmap.org/copyright\n'
              'Reference brief (not embedded): SDU_Campuses/Reference/qingdao_brief.md\n'
              '  - library 12F/66 m, red terracotta roofs + central steel-glass skylight; museum abstract Ding;\n'
              '  - gym Bibo Fanying; west gate is the main gate; north gate historic translation (16.2m/5.18m).\n'
              'All meshes and materials are procedural; fonts are packed (Songti SC/STHeiti/Hiragino).\n')

    # ---- stats & save
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print('SAVED', OUT_BLEND, os.path.getsize(OUT_BLEND), 'in', round(time.time() - t0, 1), 's')
    mesh_objs = [o for o in bpy.data.objects if o.type == 'MESH']
    print('OBJECTS', len(bpy.data.objects), 'MESH_OBJECTS', len(mesh_objs), 'MESHES', len(bpy.data.meshes), 'COLLECTIONS', len(bpy.data.collections))
    tris = 0
    for o in mesh_objs:
        o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
    print('TOTAL_TRIS (base meshes)', tris)


if __name__ == '__main__':
    main()
