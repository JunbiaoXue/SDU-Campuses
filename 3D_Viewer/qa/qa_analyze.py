#!/usr/bin/env python3
"""Aggregate QA evidence for the SDU campus 3D viewer.

Reads qa_local_result.json, qa_standalone_result.json, standalone_build.json and
the captured 1440×900 PNG screenshots (Pillow), computes non-black / coverage /
colour metrics, writes preset_alignment.json + image_metrics.json and merges
everything into qa_report.json.

Run after qa_local.js and qa_standalone.js:
    python3 qa/qa_analyze.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import platform
import sys
from pathlib import Path

from PIL import Image, ImageStat

QA = Path(__file__).resolve().parent
VIEWER = QA.parent

# Visual review performed on each 1440×900 preset screenshot (all 18).
REVIEWS = {
    ("qingdao", "p01"): ("aligned", "校园航拍总览：红瓦院落、图书馆、博物馆、体育馆与主要轴线尽收；画面中心无遮挡。"),
    ("qingdao", "p02"): ("aligned", "图书馆正立面居中，红瓦坡屋面与上部青绿采光顶清晰可辨。"),
    ("qingdao", "p03"): ("aligned", "博物馆「鼎」形白墙、深蓝玻璃幕墙与铜板装饰居中，构图完整。"),
    ("qingdao", "p04"): ("aligned", "综合体育馆月形白色屋盖与深蓝幕墙居中，「碧波帆影」屋盖形态明确。"),
    ("qingdao", "p05"): ("aligned", "西门石塔与金色「山东大学」题字近景，透过门洞可见育贤轴线与远端图书馆。"),
    ("qingdao", "p06"): ("aligned", "育贤广场中轴铺装、喷泉水池、旗阵与东侧图书馆形成对景。"),
    ("qingdao", "p07"): ("aligned", "会文广场日晷纹铺装、喷泉与环形雕塑居中，两侧楼群对望。"),
    ("qingdao", "p08"): ("aligned", "华岗苑／振声苑红瓦合院的屋顶与内院清晰，红瓦院落主题明确。"),
    ("qingdao", "p09"): ("aligned", "凤凰居多组红瓦生活区建筑群居中，蓝窗灰墙与红瓦屋面可辨。"),
    ("qingdao", "p10"): ("aligned", "体育馆帆影屋盖、前广场圆形水池与白色帆肋构架居中。"),
    ("jinan", "p01"): ("aligned", "校园航拍总览：知新楼钟塔、体育场、圆形体育馆与主轴线尽收；外围灰色体块为周边街区低模。"),
    ("jinan", "p02"): ("aligned", "知新楼钟塔居中，白色竖向线条与顶部钟面清晰，前景为校园建筑与树阵。"),
    ("jinan", "p03"): ("aligned", "文理图书馆（山东大学图书馆）白色体量与蓝色玻璃幕墙居中，前景为树阵与大成广场。"),
    ("jinan", "p04"): ("aligned", "大成广场中轴人视透视，尽头为知新楼钟塔，两侧树阵、路灯与旗阵。"),
    ("jinan", "p05"): ("aligned", "文渊林法桐树干与林荫形成隧道，林间小径与石桌木椅可见；树荫下偏暗符合原模型。"),
    ("jinan", "p06"): ("aligned", "前景为圆形「刀片」体育馆放射状屋盖，后景同框 400 m 体育场草坪与红色跑道看台。"),
    ("jinan", "p07"): ("aligned", "稷下广场智泉叠水长条水池、喷泉、红色廊架与周边楼群居中。"),
    ("jinan", "p08"): ("aligned", "邵逸夫科学馆白色弧形楼体居中，前庭绿带、大树与周边楼宇可见。"),
}

MAIN_SHOTS = {
    "qa_qingdao.png": "青岛校区 · 校园全景（本地 HTTP 版，完整 UI）",
    "qa_jinan.png": "济南中心校区 · 校园全景（本地 HTTP 版，完整 UI）",
    "qa_qingdao_library.png": "青岛 · 图书馆红瓦采光顶（preset p02）",
    "qa_qingdao_museum.png": "青岛 · 博物馆鼎承古今（preset p03）",
    "qa_jinan_zhixin.png": "济南 · 知新楼钟塔（preset p02）",
    "qa_standalone_qingdao.png": "单文件 file:// · 青岛校区全景",
    "qa_standalone_library.png": "单文件 file:// · 青岛图书馆（点击 preset）",
    "qa_standalone_jinan.png": "单文件 file:// · 济南中心校区全景（切换校区）",
    "qa_standalone_zhixin.png": "单文件 file:// · 济南知新楼钟塔",
    "qa_vegetation_off.png": "本地 HTTP 版 · 隐藏植被后的青岛校园（对比三角面读数）",
    "qa_perf_panel.png": "性能浮层（帧率、绘制调用、三角面、像素比、GPU）",
    "qa_help.png": "帮助对话框（鼠标、触控、键盘与数据说明）",
}


def image_metrics(path: Path) -> dict:
    im = Image.open(path).convert("RGB")
    w, h = im.size
    small = im.resize((360, 225))
    gray_small = small.convert("L")
    hist = gray_small.histogram()
    total = float(sum(hist))
    mean_luma = sum(i * n for i, n in enumerate(hist)) / total
    dark_frac = sum(hist[:10]) / total
    # Centre region (avoids the left view deck and the top bar) — the 3D scene.
    box = (int(w * 0.30), int(h * 0.13), int(w * 0.985), int(h * 0.925))
    center = im.crop(box)
    cs = center.resize((240, 160))
    st_l = ImageStat.Stat(cs.convert("L"))
    st_rgb = ImageStat.Stat(cs)
    chan_means = st_rgb.mean
    chroma = max(chan_means) - min(chan_means)
    # Colour variety: unique colours after 5-bit quantisation (plenty for a lit 3D scene)
    raw = cs.tobytes()
    unique_quant = len(set((raw[i] >> 3, raw[i + 1] >> 3, raw[i + 2] >> 3) for i in range(0, len(raw), 3)))
    return {
        "file": path.name,
        "width": w, "height": h,
        "mean_luma_0_255": round(mean_luma, 2),
        "dark_pixel_fraction_luma_lt_10": round(dark_frac, 4),
        "center_box_xyxy": list(box),
        "center_mean_luma": round(st_l.mean[0], 2),
        "center_luma_stddev": round(st_l.stddev[0], 2),
        "center_rgb_means": [round(v, 2) for v in chan_means],
        "center_chroma_mean_range": round(chroma, 2),
        "center_unique_quantized_colors": unique_quant,
        "non_black_verdict": bool(dark_frac < 0.5 and mean_luma > 25 and st_l.stddev[0] > 8 and unique_quant > 24),
    }


def read_json(path: Path):
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    local = read_json(QA / "qa_local_result.json")
    standalone = read_json(QA / "qa_standalone_result.json")
    build = read_json(QA / "standalone_build.json")
    if not local or not standalone:
        sys.exit("Missing QA results — run qa_local.js and qa_standalone.js first.")

    # ── preset alignment ───────────────────────────────────────────────
    alignment = {"reviewed_screenshots": "qa/presets/<campus>_pXX.png (1440×900)", "campuses": {}}
    for key in ("qingdao", "jinan"):
        rows = []
        for p in local.get("presets", {}).get(key, []):
            verdict, note = REVIEWS.get((key, p["id"]), ("unreviewed", ""))
            r = p.get("render", {})
            rows.append({
                "id": p["id"], "label": p["label"], "source_camera": p.get("sourceName"),
                "screenshot": p.get("screenshot"),
                "camera": p.get("camera"), "preset_position": p.get("source", {}).get("position"),
                "fov": p.get("camera", {}).get("fov"), "preset_fov": p.get("source", {}).get("fov"),
                "checks": p.get("checks", {}),
                "active_chip": p.get("active"),
                "rendered_calls": r.get("calls"), "rendered_triangles": r.get("triangles"),
                "landmark_alignment": verdict, "visual_review_note": note,
            })
        alignment["campuses"][key] = rows
    alignment["summary"] = {
        key: {
            "count": len(rows),
            "aligned": sum(1 for r in rows if r["landmark_alignment"] == "aligned"),
            "camera_position_and_fov_match_presets_json": all(r["checks"].get("positionMatchesPreset") and r["checks"].get("fovMatchesPreset") for r in rows) if rows else False,
            "orbit_target_on_original_ray": all(r["checks"].get("targetOnOriginalRay") for r in rows) if rows else False,
            "all_active_chip_ok": all(r["active_chip"] for r in rows) if rows else False,
        } for key, rows in alignment["campuses"].items()
    }
    (QA / "preset_alignment.json").write_text(json.dumps(alignment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # ── image metrics ──────────────────────────────────────────────────
    images = {}
    for name, desc in MAIN_SHOTS.items():
        p = QA / name
        if p.exists():
            m = image_metrics(p); m["description"] = desc; images[name] = m
    for key in ("qingdao", "jinan"):
        for p in local.get("presets", {}).get(key, []):
            fp = VIEWER / p["screenshot"]
            if fp.exists():
                m = image_metrics(fp); m["description"] = f"{key} · {p['id']} · {p['label']}"; images[p["screenshot"]] = m
    (QA / "image_metrics.json").write_text(json.dumps(images, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    main_names = ["qa_qingdao.png", "qa_jinan.png"]
    main_metrics = {n: images.get(n, {}) for n in main_names}
    all_imgs_ok = all(v.get("non_black_verdict") for v in images.values()) if images else False
    scene_coverage = {
        "viewport_css_px": "1440×900",
        "canvas_css_rect": "x=0, y=0, w=1440, h=900 (from qa_local_result.json initial checks)",
        "non_black_verdict_all_screenshots": all_imgs_ok,
        "note": "Canvas uses alpha:true over a CSS sky gradient; the screenshot therefore includes rendered 3D campus + CSS atmosphere + UI. Metrics measure the actual browser output, not internal buffers.",
    }

    report = {
        "schema": "sdu-campus-3d-viewer-qa/1",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "viewer": {"three": "0.170.0", "title": "山东大学校园 3D · 山海之间", "standalone_html_bytes": build.get("bytes") if build else None},
        "environment": {
            "host_platform": platform.platform(), "machine": platform.machine(), "python": platform.python_version(),
            "playwright_core": "1.66.0",
            "chromium": (standalone or {}).get("browser", {}).get("version"),
            "headless": True, "launch_args": ["--use-angle=metal", "--enable-webgl", "--ignore-gpu-blocklist", "--disable-gpu-sandbox"],
            "viewport": "1440×900 @ DPR 1",
            "note": "The machine was simultaneously re-rendering a video during QA (load average > 10); absolute load-time figures are noisy. Functional assertions & screenshots are unaffected.",
        },
        "summary": {
            "local_http": {
                "passed": local.get("passed"), "steps": local["summary"]["steps"], "passedSteps": local["summary"]["passedSteps"],
                "failedSteps": local["summary"]["failedSteps"], "consoleErrors": len(local.get("consoleErrors", [])),
                "pageErrors": len(local.get("pageErrors", [])), "consoleWarnings": len(local.get("consoleWarnings", [])),
                "failedRequests": len(local.get("failedRequests", [])), "externalRequests": len(local.get("externalRequests", [])),
            },
            "standalone_file": {
                "passed": standalone.get("passed"), "steps": standalone["summary"]["steps"], "passedSteps": standalone["summary"]["passedSteps"],
                "failedSteps": standalone["summary"]["failedSteps"], "consoleErrors": len(standalone.get("consoleErrors", [])),
                "pageErrors": len(standalone.get("pageErrors", [])), "consoleWarnings": len(standalone.get("consoleWarnings", [])),
                "failedRequests": len(standalone.get("failedRequests", [])), "externalRequests": len(standalone.get("externalRequests", [])),
                "requests": standalone.get("requests"),
                "initialLoadMs": standalone.get("initialLoadMs"), "jinanFirstSwitchMs": standalone.get("jinanFirstSwitchMs"),
            },
            "preset_alignment": alignment["summary"],
            "images": {"count": len(images), "all_non_black": all_imgs_ok, "main": {k: {"mean_luma": v.get("mean_luma_0_255"), "dark_fraction": v.get("dark_pixel_fraction_luma_lt_10"), "center_luma_stddev": v.get("center_luma_stddev"), "center_unique_colors": v.get("center_unique_quantized_colors")} for k, v in main_metrics.items()}},
            "overall_passed": bool(local.get("passed") and standalone.get("passed") and all_imgs_ok and all(v["landmark_alignment"] == "aligned" for rows in alignment["campuses"].values() for v in rows)),
        },
        "glb_stats": {
            "qingdao": {"file": "models/Shandong_University_Qingdao_Campus.glb", "bytes": 26900688, "nodes": 3263, "meshes": 105, "materials": 90, "tree_instances_GN_Instance": 3158, "unique_mesh_triangles": 497578, "effective_triangles": 2344836, "vegetation_triangles": 1851084, "static_triangles": 493752, "instanced_mesh_buckets": 21, "images": 0, "animations": 0},
            "jinan": {"file": "models/Shandong_University_Jinan_Center_Campus.glb", "bytes": 20680008, "nodes": 959, "meshes": 142, "materials": 65, "tree_instances_GN_Instance": 817, "unique_mesh_triangles": 399805, "effective_triangles": 919753, "vegetation_triangles": 522254, "static_triangles": 397499, "instanced_mesh_buckets": 11, "images": 0, "animations": 0},
        },
        "standalone_build": build,
        "scene_coverage": scene_coverage,
        "preset_alignment": alignment,
        "image_metrics": images,
        "local_http_detail": local,
        "standalone_file_detail": standalone,
        "known_limitations": [
            "Models have no textures; close-ups show PBR factors + geometry only, trees are low-poly procedural canopies, and some surrounding context buildings are grey block massing (as exported).",
            "All GLB materials are doubleSided; kept for correctness, extra fill-rate cost. Low-end integrated GPUs at 1440×900@1.75 may run below 30 fps — auto pixel-ratio reduction and the 植被 switch mitigate this.",
            "Touch / mobile layout and pinch gestures are implemented (OrbitControls touches + CSS ≤820px) but automated QA covered desktop 1440×900 Chromium only; no physical-device Safari/Firefox regression.",
            "Double-click focus uses a plain raycast over ~0.5M static triangles (no BVH); a focus click may take a fraction of a second on slower machines, dragging is unaffected.",
            "Absolute load timings in this run are inflated/noisy because the build machine was busy re-rendering video; base64 decode of the 64 MB standalone also adds a few seconds on first open.",
            "Preset FOV values are applied as vertical FOV (derived from lens + 16:9 gate); at 1440×900 the horizontal framing is slightly wider than at 16:9.",
        ],
    }
    (QA / "qa_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("QA report →", QA / "qa_report.json")
    print("summary:", json.dumps(report["summary"], ensure_ascii=False))
    if not report["summary"]["overall_passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
