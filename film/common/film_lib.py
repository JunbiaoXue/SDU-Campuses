#!/usr/bin/env python3
"""Shared Blender render library for the two SDU cinematic campus films (2:1 active image).

Loads a campus .blend read-only, applies the per-shot smooth cinematic camera path
(no FPV), and renders native 1920x960 EEVEE frames (global frames 120..989;
frames 0-119 are motion-graphics intro and 990-1079 are endcard produced separately).

Usage inside Blender:
  Blender -b --factory-startup --python <film>.py -- --preview [--shot key]
  Blender -b --factory-startup --python <film>.py -- --render [--shot key]
"""
import bpy, sys, os, math, time, json
from mathutils import Vector, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PREVIEW = '--preview' in ARGS
RENDER = '--render' in ARGS
ONLY = ARGS[ARGS.index('--shot') + 1] if '--shot' in ARGS else None
DO_PREVIEWS = None

def lerp(a,b,t): return a + (b-a)*t
def clamp(x, lo=0.0, hi=1.0): return lo if x < lo else hi if x > hi else x
def sm(p):
    p=clamp(p); return p*p*p*(p*(6*p-15)+10)  # smootherstep
def ease(p):
    p=clamp(p); return p*p*(3-2*p)
def lerp3(a,b,t):
    return Vector((lerp(a[0],b[0],t),lerp(a[1],b[1],t),lerp(a[2],b[2],t)))
def orbit(target, R, az_deg, el_deg):
    """Camera on a sphere around target: az=0 from south, positive toward east; el=0 horizon."""
    az=math.radians(az_deg); el=math.radians(el_deg)
    return Vector((target[0]+R*math.sin(az)*math.cos(el), target[1]-R*math.cos(az)*math.cos(el), target[2]+R*math.sin(el)))
def S(loc,target,lens,fstop=0.0,roll=0.0):
    return dict(loc=Vector(loc), target=Vector(target), lens=float(lens), fstop=float(fstop), roll=float(roll))

def make_shots(shot_list):
    """shot_list entries: dict(key,start,dur,fn[,label]) ; totals verified."""
    total=sum(s['dur'] for s in shot_list)
    assert total==870, f"3D shot total must be 870, got {total}"
    assert shot_list[0]['start']==120
    for a,b in zip(shot_list,shot_list[1:]): assert a['start']+a['dur']==b['start']
    assert shot_list[-1]['start']+shot_list[-1]['dur']==990
    return shot_list

def load_and_apply(blend_path):
    bpy.ops.wm.open_mainfile(filepath=blend_path)
    scene=bpy.context.scene
    cam=scene.camera
    if cam is None:
        cam=bpy.data.objects.new('Film_Camera',bpy.data.cameras.new('Film_Camera')); scene.collection.objects.link(cam); scene.camera=cam
    cam.name='Film_TourCamera'
    cam.data.shift_x=0.0; cam.data.shift_y=0.0
    cam.data.sensor_width=36.0; cam.data.sensor_fit='HORIZONTAL'
    cam.data.clip_start=0.25; cam.data.clip_end=10000.0
    cam.rotation_mode='QUATERNION'
    # hide tiny 2D scale strip if any; doesn't affect the two SDU builds
    scene.render.engine='BLENDER_EEVEE'
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGB'
    scene.render.image_settings.color_depth='8'
    scene.render.image_settings.compression=15
    scene.render.fps=24; scene.render.fps_base=1.0
    scene.render.use_file_extension=True
    try: scene.render.use_persistent_data=True
    except Exception: pass
    return scene,cam

def apply_pose(cam, pose):
    cam.location=pose['loc']
    d=pose['target']-pose['loc']
    q=d.to_track_quat('-Z','Y')
    if abs(pose.get('roll',0.0))>1e-6:
        q=q @ Quaternion((0.0,0.0,1.0),math.radians(pose['roll']))
    cam.rotation_mode='QUATERNION'; cam.rotation_quaternion=q
    cam.data.lens=pose['lens']
    cam.data.dof.use_dof=pose.get('fstop',0.0)>0
    if pose.get('fstop',0.0)>0:
        cam.data.dof.focus_distance=d.length
        cam.data.dof.aperture_fstop=pose['fstop']

def run(shot_list, blend_path, out_root, preview_only=False, render_only=False):
    scene,cam=load_and_apply(blend_path)
    prev_dir=os.path.join(out_root,'preview'); rend_dir=os.path.join(out_root,'renders')
    os.makedirs(prev_dir,exist_ok=True); os.makedirs(rend_dir,exist_ok=True)
    if PREVIEW:
        scene.eevee.taa_render_samples=10
        scene.render.resolution_x=960; scene.render.resolution_y=480
        scene.render.image_settings.file_format='JPEG'; scene.render.image_settings.quality=92
        for sh in shot_list:
            if ONLY and sh['key']!=ONLY: continue
            for i,p in enumerate((0.0,0.5,1.0)):
                pose=sh['fn'](p); apply_pose(cam,pose)
                out=os.path.join(prev_dir,f"{sh['key']}_{i}.jpg")
                scene.render.filepath=out
                t=time.time(); bpy.ops.render.render(write_still=True)
                print(f"PREVIEW {sh['key']} p={p:.2f} loc=({pose['loc'].x:.1f},{pose['loc'].y:.1f},{pose['loc'].z:.1f}) target=({pose['target'].x:.1f},{pose['target'].y:.1f},{pose['target'].z:.1f}) lens={pose['lens']:.1f} t={time.time()-t:.1f}s",flush=True)
        print('PREVIEW_DONE',flush=True); return
    if RENDER:
        scene.render.resolution_x=1920; scene.render.resolution_y=960
        scene.render.image_settings.file_format='PNG'
        # v2 anti-flicker fix: 12 TAA samples left stochastic shadow/GI speckle that
        # changed every frame. 64 samples (the same quality used for the approved
        # stills) makes the temporal noise effectively invisible.
        scene.eevee.taa_render_samples=int(os.environ.get('SDU_FILM_SAMPLES','64'))
        print(f"RENDER_SAMPLES {scene.eevee.taa_render_samples} (TAA, EEVEE)",flush=True)
        # make sure no motion blur / film transparency from source settings
        try: scene.render.use_motion_blur=False
        except Exception: pass
        scene.render.film_transparent=False
        t0=time.time(); done=0
        total=sum(s['dur'] for s in shot_list if (not ONLY or s['key']==ONLY))
        for sh in shot_list:
            if ONLY and sh['key']!=ONLY: continue
            dur=sh['dur']
            for k in range(dur):
                gf=sh['start']+k
                out=os.path.join(rend_dir,f'{gf:05d}.png')
                if os.path.exists(out) and os.path.getsize(out)>5000:
                    done+=1
                    if done%30==0: print(f"PROGRESS {sh['key']} {gf} [{done}/{total}] elapsed={time.time()-t0:.0f}s (skip)",flush=True)
                    continue
                pose=sh['fn'](k/max(1,dur-1)); apply_pose(cam,pose)
                scene.render.filepath=out
                t1=time.time(); bpy.ops.render.render(write_still=True); dt=time.time()-t1
                done+=1
                if done<=8 or done%20==0 or k==dur-1:
                    print(f"PROGRESS {sh['key']} gf={gf} [{done}/{total}] last={dt:.2f}s elapsed={time.time()-t0:.0f}s",flush=True)
        print('RENDER_DONE',round(time.time()-t0,1),flush=True); return
    print('Specify --preview or --render')
