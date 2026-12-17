#!/usr/bin/env python3
"""Render named Qingdao campus camera views headless (EEVEE).
Usage: Blender -b <blend> --python source/render_qingdao.py -- [--preview] [--only 01,02] [--samples N] [--pct 100]
"""
import bpy, sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'renders')
os.makedirs(OUT, exist_ok=True)

VIEWS = [
    ('CAM_01_overview_校园航拍总览', '01_overview_校园航拍总览.png', 1920, 1080),
    ('CAM_02_hero_图书馆_红瓦石材采光顶', '02_hero_图书馆_红瓦石材采光顶.png', 1920, 1080),
    ('CAM_03_博物馆_鼎形白墙蓝幕铜板', '03_hero_博物馆_鼎形白墙蓝幕铜板.png', 1920, 1080),
    ('CAM_04_体育馆_碧波帆影月形屋盖', '04_hero_体育馆_碧波帆影月形屋盖.png', 1920, 1080),
    ('CAM_05_ground_西门育贤广场轴线', '05_西门育贤广场_中轴线人视.png', 1920, 1080),
    ('CAM_06_ground_育贤广场东望图书馆', '06_育贤广场_东望图书馆人视.png', 1600, 900),
    ('CAM_07_会文广场_双楼对置', '07_会文广场_双楼对置.png', 1920, 1080),
    ('CAM_08_华岗苑振声苑_红瓦院落', '08_华岗苑振声苑_红瓦院落.png', 1920, 1080),
    ('CAM_09_凤凰居_红瓦生活区', '09_凤凰居_红瓦生活区.png', 1920, 1080),
    ('CAM_10_体育馆_帆影与碧波前广场', '10_体育馆_帆影碧波前广场.png', 1600, 900),
]
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
preview = '--preview' in args
only = None; samples = None; pct = None; outdir = None
for i, a in enumerate(args):
    if a == '--only' and i + 1 < len(args): only = args[i + 1].split(',')
    if a == '--samples' and i + 1 < len(args): samples = int(args[i + 1])
    if a == '--pct' and i + 1 < len(args): pct = int(args[i + 1])
    if a == '--outdir' and i + 1 < len(args): outdir = args[i + 1]
if outdir:
    OUT = outdir if os.path.isabs(outdir) else os.path.join(ROOT, outdir)
    os.makedirs(OUT, exist_ok=True)
scn = bpy.context.scene
scn.eevee.taa_render_samples = samples or (16 if preview else 48)
if preview:
    scn.render.resolution_percentage = pct or 50
elif pct:
    scn.render.resolution_percentage = pct
scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_mode = 'RGB'
scn.render.image_settings.color_depth = '8'
scn.render.image_settings.compression = 30
for cam_name, fn, w, h in VIEWS:
    key = fn[:2]
    if only and key not in only: continue
    cam = bpy.data.objects.get(cam_name)
    if cam is None:
        print('MISSING CAMERA', cam_name, flush=True); continue
    scn.camera = cam
    scn.render.resolution_x = w; scn.render.resolution_y = h
    scn.render.filepath = os.path.join(OUT, ('preview_' if preview else '') + fn)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print('RENDERED', fn, round(time.time() - t, 1), 's', flush=True)
print('RENDER_DONE')
