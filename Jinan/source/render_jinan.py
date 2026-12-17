#!/usr/bin/env python3
"""Render the named camera views of the Jinan campus .blend (EEVEE, headless).

Usage: Blender -b <blend> --python source/render_jinan.py -- [--preview] [--only 01,02] [--samples N]
"""
import bpy, sys, os, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'renders')
os.makedirs(OUT, exist_ok=True)

VIEWS = [
    ('CAM_01_overview_校园航拍总览', '01_overview_校园航拍总览.png', 1920, 1080),
    ('CAM_02_hero_知新楼', '02_hero_知新楼.png', 1920, 1080),
    ('CAM_03_图书馆_大成广场', '03_图书馆_大成广场.png', 1920, 1080),
    ('CAM_04_ground_大成广场人视', '04_ground_大成广场人视.png', 1920, 1080),
    ('CAM_05_文渊林_法桐隧道', '05_文渊林_法桐隧道.png', 1600, 900, 0.55),
    ('CAM_06_体育场与体育馆', '06_体育场与体育馆.png', 1920, 1080),
    ('CAM_07_稷下广场', '07_稷下广场.png', 1600, 900),
    ('CAM_08_邵逸夫科学馆', '08_邵逸夫科学馆.png', 1600, 900),
]

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
preview = '--preview' in args
only = None
samples = None
for i, a in enumerate(args):
    if a == '--only' and i + 1 < len(args):
        only = args[i + 1].split(',')
    if a == '--samples' and i + 1 < len(args):
        samples = int(args[i + 1])

scn = bpy.context.scene
scn.eevee.taa_render_samples = samples or (16 if preview else 48)
if preview:
    scn.render.resolution_percentage = 50
scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_mode = 'RGB'

for view in VIEWS:
    cam_name, fn, w, h = view[:4]
    ev = view[4] if len(view) > 4 else 0.0
    key = fn[:2]
    if only and key not in only:
        continue
    cam = bpy.data.objects.get(cam_name)
    if cam is None:
        print('MISSING CAMERA', cam_name); continue
    scn.camera = cam
    scn.view_settings.exposure = -0.2 + ev
    scn.render.resolution_x = w; scn.render.resolution_y = h
    scn.render.filepath = os.path.join(OUT, ('preview_' if preview else '') + fn)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print('RENDERED', fn, round(time.time() - t, 1), 's', flush=True)
print('RENDER_DONE')
