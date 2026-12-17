#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inject the SDU campus walkthrough into a .blend (run inside Blender, headless).

Usage
-----
  Blender -b --factory-startup --python inject_walkthrough.py -- <input.blend> <output.blend> [options]
  Blender -b --factory-startup --python inject_walkthrough.py -- <input.blend> --inplace [options]

Options
-------
  --inplace            overwrite <input.blend> (a timestamped backup is kept by default)
  --backup             keep a timestamped backup (default: ON for --inplace, OFF for explicit output;
                       for explicit output an existing destination is backed up before overwrite)
  --no-backup          never create a backup copy
  --script PATH        walkthrough.py to inject (default: next to this file)
  --name NAME          Text datablock name for the script (default: sdu_walkthrough.py)
  --no-verify          skip reopening the saved file to verify
  --quiet              less progress output

What it writes into the .blend (geometry, materials, cameras and scene props are untouched):
  * Text "sdu_walkthrough.py"   exact source of walkthrough.py, use_module=True (auto-run body
                                calls register() when auto-execute Python is allowed)
  * Text "使用漫游说明.txt"     campus-specific Chinese instructions (spawn list, keys, FAQ)
  * on every Scene: walkthrough_installed=True, walkthrough_version=<version>,
                    walkthrough_script_sha256=<sha256>
Nothing else is modified: the Blender file is opened with use_scripts=False, saved and reopened
for verification; mesh statistics are compared before/after.

Exit/verification: prints ``INJECT_RESULT_JSON: {...}`` and ``INJECT_OK`` on success, else
``INJECT_FAILED`` and raises SystemExit(1).  Run Blender with ``--python-exit-code 1`` too if
you rely on the process exit status.
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCRIPT = os.path.join(HERE, "walkthrough.py")
DEFAULT_TEXT_NAME = "sdu_walkthrough.py"
INSTRUCTIONS_NAME = "使用漫游说明.txt"


# ----------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------

def _get_cli_args(argv=None):
    if argv is None:
        argv = sys.argv
    if "--" in argv:
        return list(argv[argv.index("--") + 1:])
    # when executed directly as a plain python file, drop the script name
    if argv and argv[0].endswith("inject_walkthrough.py"):
        return list(argv[1:])
    return list(argv)


def build_parser():
    p = argparse.ArgumentParser(
        prog="Blender -b --factory-startup --python inject_walkthrough.py --",
        description="Inject SDU walkthrough.py + Chinese instructions into a campus .blend")
    p.add_argument("input", help="input .blend (never modified unless --inplace)")
    p.add_argument("output", nargs="?", default=None,
                   help="output .blend; use --inplace to overwrite the input")
    p.add_argument("--inplace", action="store_true", help="save over the input file")
    p.add_argument("--backup", dest="backup", action="store_true", default=None,
                   help="keep a timestamped backup copy")
    p.add_argument("--no-backup", dest="backup", action="store_false",
                   help="never keep a backup copy")
    p.add_argument("--script", default=DEFAULT_SCRIPT, help="walkthrough.py path")
    p.add_argument("--name", default=DEFAULT_TEXT_NAME, help="script Text datablock name")
    p.add_argument("--no-verify", action="store_true", help="skip reopen verification")
    p.add_argument("--quiet", action="store_true")
    return p


# ----------------------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------------------

def _sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _is_compressed_blend(path):
    """Blender 3.x+ writes compressed .blend as zstd (magic != b'BLENDER')."""
    try:
        with open(path, "rb") as f:
            return f.read(4) != b"BLENDER"
    except Exception:
        return False


def _backup_path(base_path, stamp):
    if base_path.lower().endswith(".blend"):
        stem = base_path[:-6]
    else:
        stem = base_path
    cand = "%s.walkthrough_backup_%s.blend" % (stem, stamp)
    n = 2
    while os.path.exists(cand):
        cand = "%s.walkthrough_backup_%s_%d.blend" % (stem, stamp, n)
        n += 1
    return cand


def _snapshot():
    """Cheap geometry/asset fingerprint used to prove injection does not change geometry."""
    import bpy
    h = hashlib.sha1()
    meshes = sorted(bpy.data.meshes, key=lambda m: m.name)
    total_v = total_p = 0
    for me in meshes:
        nv, np_ = len(me.vertices), len(me.polygons)
        total_v += nv
        total_p += np_
        h.update(("%s|%d|%d|" % (me.name, nv, np_)).encode("utf-8", "replace"))
        if nv:
            v = me.vertices[0].co
            h.update(("%.4f,%.4f,%.4f;" % (v.x, v.y, v.z)).encode())
    return {
        "objects": len(bpy.data.objects),
        "meshes": len(meshes),
        "mesh_vertices": total_v,
        "mesh_polygons": total_p,
        "collections": len(bpy.data.collections),
        "materials": len(bpy.data.materials),
        "cameras": len(bpy.data.cameras),
        "lights": len(bpy.data.lights),
        "mesh_digest": h.hexdigest()[:16],
    }


def _load_walkthrough_module(script_path):
    """Import walkthrough.py (under a private module name) without triggering register()."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_sdu_walkthrough_injected", script_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _get_text(name):
    import bpy
    return bpy.data.texts.get(name)


def _write_text(name, content, use_module, use_fake_user=True):
    import bpy
    t = bpy.data.texts.get(name)
    created = t is None
    if created:
        t = bpy.data.texts.new(name)
    t.clear()
    t.write(content)
    t.use_module = bool(use_module)
    try:
        t.use_fake_user = bool(use_fake_user)
    except Exception:
        pass
    return t, created


# ----------------------------------------------------------------------------------------
# Chinese instructions (campus-specific)
# ----------------------------------------------------------------------------------------

def build_instructions(info):
    """info keys: campus, city, file_name, version, sha256_short, eye_height, collision_name,
    collision_collection, collision_found, collision_verts, spawns, default_index,
    spawns_error, install_time, toggle_key."""
    spawns = info["spawns"]
    lines = []
    add = lines.append
    add("山东大学校园 · 交互漫游使用说明")
    add("=" * 64)
    add("由 SDU_Campuses/Common/inject_walkthrough.py 自动写入  ·  脚本版本 %s" % info["version"])
    add("工程文件：%s" % info["file_name"])
    add("生成时间：%s" % info["install_time"])
    add("")
    campus = info["campus"] or "（未设置 campus_name）"
    city = info["city"] or "（未设置 campus_city）"
    add("校园：%s    城市：%s" % (campus, city))
    add("景点：%d 个   默认出生点：#%d %s" % (
        len(spawns), info["default_index"] + 1,
        spawns[info["default_index"]]["name"] if spawns else "-"))
    add("碰撞：对象 %r，集合 %r —— %s" % (
        info["collision_name"], info["collision_collection"],
        ("已找到（%d 个顶点），已建立 BVH 高度场" % info["collision_verts"]) if info["collision_found"]
        else "未找到 → 自动回退为 z=0 平面（无建筑阻挡）"))
    add("眼高：%.2f m    HUD 字体：%s" % (info["eye_height"], info["hud_note"]))
    add("脚本 SHA-256：%s…   （纯文本脚本块 %s，use_module=True）" % (
        info["sha256_short"], info["script_name"]))
    add("")
    add("一、怎样开始漫游")
    add("-" * 64)
    add("方法 A（推荐）：按 %s  —— 需要脚本已经注册" % info["toggle_key"])
    add("  · 本文件已把 %s 文本块标记为 Register（use_module=True）。" % info["script_name"])
    add("    若 Blender 允许“自动运行 Python 脚本”（偏好设置 → 保存和加载 → 自动运行 Python")
    add("    脚本；或打开时在“信任/自动运行”提示中允许；或命令行 --enable-autoexec），")
    add("    打开文件时会自动执行脚本主体并注册 F8 键位 + 左下角提示：")
    add("       F8  开始校园漫游 · 第三人称 / 第一人称")
    add("  · 鼠标移到 3D 视图里按 %s 即可开始。macOS 笔记本若 F8 是媒体键，请按 fn+F8，" % info["toggle_key"])
    add("    或改用 F3 操作搜索。")
    add("")
    add("方法 B（手动，最可靠）：在 Scripting 工作区运行脚本")
    add("  1) 切到顶部 Scripting 工作区；在文本编辑器下拉列表选择 %r；" % info["script_name"])
    add("  2) 点击文本编辑器的 ▶ Run Script（或 Alt+P）——注册 F8 与提示；")
    add("  3) 回到 Layout（或任意带 3D 视图的工作区），鼠标放在 3D 视图上：")
    add("     按 %s，或按 F3 搜索 “SDU: Start Walkthrough” 回车。" % info["toggle_key"])
    add("  （Run Script 是 Blender 的常规手动运行方式，不需要开启自动运行权限。）")
    add("")
    add("方法 C（命令行）：")
    add("  Blender --enable-autoexec \"%s\"   # 仅本次自动注册；打开后按 %s" % (info["file_name"], info["toggle_key"]))
    add("  或：Common/launch_walk.sh \"%s\"  （等价；加 --autostart 可不按 F8 直接进入）" % info["file_name"])
    add("  --enable-autoexec 只影响本次启动，不修改全局偏好设置。")
    add("")
    add("二、操作键")
    add("-" * 64)
    add("  W A S D          前进 / 左移 / 后退 / 右移（相对镜头水平朝向）")
    add("  鼠标移动          环顾（进入后鼠标被捕获并隐藏，鼠标移动即转动视角）")
    add("  方向键 ← → ↑ ↓   不使用鼠标时转动 yaw / 俯仰视角")
    add("  Shift（按住）     奔跑（约 6.5 m/s；普通步行约 3.2 m/s）")
    add("  Ctrl（按住）      慢走（约 1.6 m/s）")
    add("  Space             跳跃（初速 4.2 m/s，约 0.9 m 高，重力 9.8 m/s²）")
    add("  V                 切换 第三人称探索员 SDU_Explorer / 第一人称")
    add("  1 … 9             传送到第 1–9 个景点（对应下面列表序号）")
    add("  Tab / T           下一个景点（循环）；Shift+Tab 上一个景点")
    add("  R                 回到当前景点出生点（位置 + 朝向 + 俯仰复位）")
    add("  Esc / Q / %-4s    退出漫游，恢复进入前的相机 / 视角 / 鼠标指针 / 界面" % info["toggle_key"])
    add("  F3 操作搜索       “SDU: Start Walkthrough / 开始或退出校园漫游”")
    add("")
    add("三、景点列表（来自场景属性 walk_spawns）")
    add("-" * 64)
    add("数字键 1–9 对应序号 1–9；超过 9 个的景点用 Tab / T 循环到达。* = 当前/默认出生点。")
    if not spawns:
        add("  （没有可用景点）")
    for i, sp in enumerate(spawns):
        mark = "*" if i == info["default_index"] else " "
        key = ("[%d]" % (i + 1)) if i < 9 else "    "
        x, y, z = sp["pos"]
        add(" %s %s %2d. %-18s pos=(%.2f, %.2f, %.2f)  yaw=%.1f°  pitch=%.1f°" % (
            mark, key, i + 1, sp["name"], x, y, z, sp["yaw"], sp["pitch"]))
    add("")
    add("  yaw：0=北(+Y)，90=东(+X)，180=南(-Y)，-90=西(-X)；pitch 正=抬头。")
    add("  传送会落在 pos 指定的双脚位置并重置视角；Tab / T 循环所有景点（不限于前 9 个）。")
    if info.get("spawns_error"):
        add("  注意：%s" % info["spawns_error"])
    add("")
    add("四、碰撞与地面（按场景属性读取，启动时建立 BVH）")
    add("-" * 64)
    add("  walk_collision_object     = %r" % info["collision_name"])
    add("  walk_collision_collection = %r" % info["collision_collection"])
    add("  walk_eye_height           = %.2f m" % info["eye_height"])
    add("  walk_default              = %d" % info["default_index"])
    add("  碰撞网格即使 hide_viewport / hide_render 或集合被隐藏，也会直接从 mesh 数据建立 BVH。")
    add("  算法：在目标 XY 从高处向下 raycast，取最高的面 z_hit 作为该点的“地面高度”。角色是")
    add("  半径 0.32 m 的圆柱：中心 + 圆周 8 点都必须满足 z_hit <= 当前脚高 + 0.45 m（在地面时）")
    add("  或 + 0.10 m（跳跃/空中时），否则该方向被阻挡。整步被挡时分别沿 X、Y 轴再试，实现")
    add("  贴墙滑动；可走上不超过 0.45 m 的矮台阶；水面棱柱顶 z=4.0 因此无法进入。跳跃按")
    add("  重力积分，落地到脚下的最高支撑面；可以跳上低于跳跃高度的屋顶/平台。不会掉出")
    add("  碰撞网格的 XY 外接矩形（内缩 0.34 m）。没有碰撞网格的工程回退为 z=0 平面。")
    add("")
    add("五、第三人称 / 第一人称（V 切换）")
    add("-" * 64)
    add("  · 第三人称（默认）：运行时生成低多边形探索员 SDU_Explorer——暖橙色外套、米白")
    add("    围巾、青绿背包（含铺盖卷）、护目镜与宽檐帽、深色长裤和靴子，约 1.74 m 高，")
    add("    脚在原点；脚下有暖色发光圆环和指向朝向的箭头。角色朝向随移动方向平滑转动，")
    add("    站立时保留朝向，移动时手臂/腿摆动、身体轻微起伏。")
    add("  · 第三人称相机：位于角色后上方，弹簧平滑跟随；默认距离 4.5 m、24 mm 镜头；")
    add("    鼠标控制 yaw 与 pitch（-70° … +25°）。相机会对碰撞网格做射线检测：遇到建筑/")
    add("    水面会被拉近，不会穿进模型；低于地面会被抬高；相机被挤到很近时自动隐藏")
    add("    角色避免穿模。")
    add("  · 第一人称：按 V。眼高由 walk_eye_height 决定（默认 1.70 m），19 mm 镜头，角色")
    add("    隐藏；pitch -85° … +85°；移动时轻微 head-bob。")
    add("  · 按键替换：方向键可代替鼠标转动/俯仰；其他可调参数在 sdu_walkthrough.py 顶部常量")
    add("    （WALK_SPEED / RUN_SPEED / JUMP_SPEED / GRAVITY / MOUSE_SENSITIVITY / THIRD_DISTANCE /")
    add("    PLAYER_RADIUS / MAX_STEP / TOGGLE_KEY 等）。")
    add("  · 没有 walk_spawns 或 JSON 损坏时：出生点回退为“当前相机脚下的地面”，朝向沿用")
    add("    相机朝向；没有相机时从世界原点(0,0,0)开始。SJTU 等非本约定的微缩工程仅作冒烟")
    add("    回退，没有碰撞网格时不会阻挡，且比例不是米制校园。")
    add("")
    add("六、退出与清理 / 注意")
    add("-" * 64)
    add("  · Esc、Q 或 %s：停止计时器、移除 HUD 绘制、还原鼠标指针与 3D 视图区域视角；" % info["toggle_key"])
    add("    恢复进入前的活动相机（对象引用、位置、旋转、镜头、裁剪、类型）；恢复/隐藏状态；")
    add("    删除本次创建的 SDU_Explorer 各部件、圆环、材质、网格和临时集合。若 SDU_Explorer")
    add("    在进入前已存在：复用并只还原，不删除。")
    add("  · 请不要在漫游进行中保存工程（Ctrl+S）：相机位置和临时角色会被写进 .blend；退出")
    add("    后再保存即可。若已经保存：下次启动仍可使用（脚本会复用 SDU_Explorer 并做清理），")
    add("    但原先制作的相机姿态不会自动回来。")
    add("  · 脚本只临时修改相机/视图并添加运行时临时对象，不修改任何网格/材质/几何数据。")
    add("  · HUD 用 blf 绘制：优先加载系统中文字体（macOS: Hiragino Sans GB 等；Linux: Noto/文泉驿；")
    add("    Windows: 微软雅黑），找不到时自动退回英文 ASCII HUD（不会崩溃）。")
    add("  · 无网络、无多人、无手柄/触屏；不需要安装任何插件，运行时只依赖 Blender 自带模块。")
    add("")
    add("七、常见问题")
    add("-" * 64)
    add("  · 按 %s 没有反应：脚本尚未注册。若自动运行被禁用/拒绝，请用上面的“方法 B”手动" % info["toggle_key"])
    add("    运行一次；或确认鼠标在 3D 视图内（按 F8 的键位挂在 3D View 键位表上）；")
    add("    macOS 媒体键需 fn+F8；或用 F3 搜索 “SDU: Start Walkthrough”。")
    add("  · 鼠标不能转动视角：先用鼠标在 3D 视图里点一下再按 %s；在远程桌面/虚拟机里" % info["toggle_key"])
    add("    cursor_warp 可能受限，可用方向键 ←/→/↑/↓ 转向。")
    add("  · 提示只有 1 个景点或“当前位置”：walk_spawns 缺失或 JSON 无效，已自动回退。")
    add("  · 建筑挡不住 / 掉到地面下：检查 walk_collision_object 与 walk_collision_collection")
    add("    是否指向真实的碰撞网格；可以设置 Text Editor 的 Python Console 运行")
    add("    bpy.context.scene.get('walk_collision_object') 查看。")
    add("  · HUD 显示英文而不是中文：系统没有找到可用的中文字体；可用环境变量")
    add("    SDU_WALK_FONT=/path/to/font.ttf 指定字体后重启 Blender，或忽略（功能不受影响）。")
    add("  · 想改启动键：编辑 %s 顶部的 TOGGLE_KEY 后重新 Run Script / 重新注入。" % info["script_name"])
    add("    漫游中始终可用 Esc 或 Q 退出。")
    add("  · 多处保存的 blend 都是独立副本；--inplace 注入可选自动备份 *_walkthrough_backup_*.blend。")
    add("")
    add("（完）")
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------------------

def run(args, log=print):
    import bpy

    t0 = time.time()
    input_path = os.path.abspath(os.path.expanduser(args.input))
    script_path = os.path.abspath(os.path.expanduser(args.script))
    if not os.path.isfile(input_path):
        raise FileNotFoundError("input .blend not found: %s" % input_path)
    if not os.path.isfile(script_path):
        raise FileNotFoundError("walkthrough.py not found: %s" % script_path)

    # Resolve output / in-place / backup policy
    inplace = bool(args.inplace)
    output = args.output
    if output == "--inplace":
        inplace = True
        output = None
    if inplace and output:
        raise ValueError("give either an output path or --inplace, not both")
    if not inplace and not output:
        raise ValueError("no output: pass <output.blend> or --inplace")
    output_path = input_path if inplace else os.path.abspath(os.path.expanduser(output))
    if not inplace and output_path == input_path:
        inplace = True
    backup = args.backup
    if backup is None:
        backup = True if inplace else False

    with open(script_path, "r", encoding="utf-8") as f:
        script_src = f.read()
    compile(script_src, script_path, "exec")  # syntax check before touching anything
    src_sha = _sha256(script_src)

    if not os.path.isdir(os.path.dirname(output_path) or "."):
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_src = input_path if inplace else output_path
    backup_path = None
    if backup and os.path.isfile(backup_src):
        backup_path = _backup_path(backup_src, stamp)

    log("[inject] input : %s" % input_path)
    log("[inject] output: %s%s" % (output_path, "  (in-place)" if output_path == input_path else ""))
    log("[inject] script: %s  sha256=%s" % (script_path, src_sha[:16]))
    if backup_path:
        log("[inject] backup will be saved to: %s" % backup_path)

    # Open WITHOUT running any embedded scripts
    bpy.ops.wm.open_mainfile(filepath=input_path, use_scripts=False)
    try:
        bpy.context.preferences.filepaths.save_version = 0  # no stray .blend1 files
    except Exception:
        pass
    scene = bpy.context.scene
    if scene is None:
        raise RuntimeError("opened .blend has no active scene")
    scene_names = [s.name for s in bpy.data.scenes]

    # Import the walkthrough module (for sanitize_spawns / VERSION / collision lookup)
    wt = _load_walkthrough_module(script_path)
    version = str(getattr(wt, "VERSION", "1.0.0"))
    toggle_key = str(getattr(wt, "TOGGLE_KEY", "F8"))

    snaps_before = _snapshot()
    log("[inject] opened: %d scenes, %d objects, %d meshes, %d verts, %d polys, %d materials"
        % (len(bpy.data.scenes), snaps_before["objects"], snaps_before["meshes"],
           snaps_before["mesh_vertices"], snaps_before["mesh_polygons"], snaps_before["materials"]))

    # ----- scene data summary for the instructions (read-only) --------------------------
    campus = str(scene.get("campus_name") or "").strip()
    city = str(scene.get("campus_city") or "").strip()
    eye = wt.safe_eye_height(scene.get("walk_eye_height", wt.EYE_HEIGHT))
    try:
        raw_spawns = scene.get("walk_spawns")
    except Exception:
        raw_spawns = None
    spawns = wt.sanitize_spawns(raw_spawns)
    spawns_error = ""
    if not spawns:
        spawns = [{"name": "当前位置（回退出生点）", "pos": (0.0, 0.0, 0.0), "yaw": 0.0, "pitch": 0.0}]
        spawns_error = ("walk_spawns 缺失或无法解析，运行时将回退为当前相机脚下的地面；"
                        "请检查场景是否设置了 walk_spawns JSON。")
    try:
        default_index = int(scene.get("walk_default", 0))
    except Exception:
        default_index = 0
    if default_index < 0 or default_index >= len(spawns):
        default_index = 0
    collision_name = str(scene.get("walk_collision_object") or "COL_Collision")
    collision_collection = str(scene.get("walk_collision_collection") or "90_Collision")
    col_obj = None
    try:
        col_obj = wt.find_collision_object(scene)
    except Exception:
        traceback.print_exc()
    collision_found = col_obj is not None
    collision_verts = len(col_obj.data.vertices) if collision_found and col_obj.data else 0

    # ----- write Text blocks + scene markers -------------------------------------------
    info = {
        "campus": campus, "city": city, "file_name": os.path.basename(output_path),
        "version": version, "sha256_short": src_sha[:16], "sha256": src_sha,
        "eye_height": eye, "collision_name": collision_name,
        "collision_collection": collision_collection, "collision_found": collision_found,
        "collision_verts": collision_verts, "spawns": spawns,
        "default_index": default_index, "spawns_error": spawns_error,
        "install_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "toggle_key": toggle_key, "script_name": args.name,
        "hud_note": "优先加载系统中文字体，加载失败时自动回退英文（不崩溃）",
    }
    instructions = build_instructions(info)

    script_text, script_created = _write_text(args.name, script_src, use_module=True)
    instr_text, instr_created = _write_text(INSTRUCTIONS_NAME, instructions, use_module=False)
    for sc in bpy.data.scenes:
        sc["walkthrough_installed"] = True
        sc["walkthrough_version"] = version
        sc["walkthrough_script_sha256"] = src_sha
    try:
        bpy.context.view_layer.update()
    except Exception:
        pass

    log("[inject] text blocks: %r (created=%s, use_module=True, %d chars) + %r (%d chars)"
        % (script_text.name, script_created, len(script_src), instr_text.name, len(instructions)))
    log("[inject] campus=%r city=%r spawns=%d default=%d collision=%s(%d verts)"
        % (campus, city, len(spawns), default_index,
           col_obj.name if collision_found else "NOT FOUND", collision_verts))

    # ----- backup + save ---------------------------------------------------------------
    if backup_path:
        shutil.copy2(backup_src, backup_path)
        log("[inject] backup written: %s" % backup_path)

    compress = _is_compressed_blend(input_path)
    try:
        bpy.ops.wm.save_as_mainfile(filepath=output_path, check_existing=False, compress=compress)
    except TypeError:
        bpy.ops.wm.save_as_mainfile(filepath=output_path, check_existing=False)
    except Exception:
        traceback.print_exc()
        raise
    log("[inject] saved: %s (compress=%s)" % (output_path, compress))

    result = {
        "ok": True, "input": input_path, "output": output_path,
        "in_place": bool(output_path == input_path), "backup": backup_path,
        "version": version, "sha256": src_sha, "text_script": args.name,
        "text_instructions": INSTRUCTIONS_NAME,
        "scenes": scene_names, "spawns": [s["name"] for s in spawns],
        "default_index": default_index, "collision_found": collision_found,
        "collision_object": col_obj.name if collision_found else None,
        "collision_vertices": collision_verts,
    }

    # ----- verification (reopen, compare) ------------------------------------------------
    if not args.no_verify:
        bpy.ops.wm.open_mainfile(filepath=output_path, use_scripts=False)
        v_script = bpy.data.texts.get(args.name)
        v_instr = bpy.data.texts.get(INSTRUCTIONS_NAME)
        assert v_script is not None, "verification failed: script text block missing after reload"
        assert v_script.as_string() == script_src, "verification failed: script text content differs"
        assert bool(v_script.use_module) is True, "verification failed: use_module not True"
        assert v_instr is not None and len(v_instr.as_string()) > 100, "verification failed: instructions text missing"
        assert bool(v_instr.use_module) is False, "verification failed: instructions text must not be a module"
        compile(v_script.as_string(), "sdu_walkthrough.py", "exec")
        snaps_after = _snapshot()
        assert snaps_after == snaps_before, ("verification failed: geometry/asset stats changed: before=%r after=%r"
                                             % (snaps_before, snaps_after))
        for sc in bpy.data.scenes:
            if any(s == sc.name for s in scene_names):
                assert bool(sc.get("walkthrough_installed")), "verification failed: scene marker missing"
        result["verified"] = True
        result["geometry_unchanged"] = True
        log("[inject] verified by reopen: texts OK, use_module=True, geometry digest unchanged (%s)"
            % snaps_after["mesh_digest"])

    result["elapsed_sec"] = round(time.time() - t0, 2)
    log("[inject] RESULT " + json.dumps(result, ensure_ascii=False))
    log("INJECT_RESULT_JSON: " + json.dumps(result, ensure_ascii=False))
    log("INJECT_OK")
    return result


def main(argv=None):
    args_list = _get_cli_args(argv)
    parser = build_parser()
    if not args_list:
        parser.print_help()
        print("INJECT_FAILED: no arguments (pass them after '--' when invoking through Blender)")
        return 2
    if any(a in ("-h", "--help") for a in args_list):
        parser.print_help()
        return 0
    args = parser.parse_args(args_list)
    quiet = bool(getattr(args, "quiet", False))
    log = (lambda *a, **k: None) if quiet else print
    try:
        run(args, log=log)
        return 0
    except SystemExit:
        raise
    except Exception as exc:
        traceback.print_exc()
        print("INJECT_FAILED: %s: %s" % (type(exc).__name__, exc))
        return 1


if __name__ == "__main__":
    # NOTE: this file must be executed by Blender's Python (imports bpy in run()).
    # In Blender, raising SystemExit from a --python script ends the process.
    rc = main()
    if rc not in (0, None):
        sys.exit(rc)
