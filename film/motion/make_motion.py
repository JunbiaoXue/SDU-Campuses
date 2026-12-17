#!/usr/bin/env python3
"""《山海之间 · 山东大学》two-film series graphics.

Writes ONLY the deliverables of this motion-graphics task:
  SDU_Campuses/film/qingdao/graphics_frames/00000-00119.png + 00990-01079.png
  SDU_Campuses/film/jinan/graphics_frames/00000-00119.png   + 00990-01079.png
  SDU_Campuses/film/motion/graphics_contact.jpg
  SDU_Campuses/film/motion/motion_notes.md

Re-run from the workspace root:
    python3 SDU_Campuses/film/motion/make_motion.py                # all 420 frames + contact
    python3 SDU_Campuses/film/motion/make_motion.py --mode qingdao
    python3 SDU_Campuses/film/motion/make_motion.py --mode jinan
    python3 SDU_Campuses/film/motion/make_motion.py --mode contact
    python3 SDU_Campuses/film/motion/make_motion.py --still qingdao intro 90 --out /tmp/q90.png

All frames are 1920x1080 RGB PNG (8-bit, opaque; no alpha).  Deterministic,
parallelised with fork workers (--workers 4 default).  Geometry comes from
SDU_Campuses/{Qingdao,Jinan}/data/campus_data.json, copy from film/common/timeline.json.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, gaussian_filter1d

HERE = Path(__file__).resolve().parent
FILM_DIR = HERE.parent
SDU_DIR = FILM_DIR.parent
WORKSPACE = SDU_DIR.parent
W, H, FPS = 1920, 1080, 24
RIGHT = 1820
CONTACT_PATH = HERE / "graphics_contact.jpg"

# reuse the proven typography helpers from the previous motion task
_ref = WORKSPACE / "SJTU_Minhang_Campus" / "video" / "motion" / "make_graphics.py"
_spec = importlib.util.spec_from_file_location("sdu_motion_ref", str(_ref))
mg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mg)

CREAM = (247, 240, 227)
IVORY = (243, 233, 213)
GOLD = (223, 185, 120)
GOLD_LIGHT = (238, 211, 159)
WARM = (176, 167, 150)
COPPER = (211, 158, 100)
SDU_RED = (190, 67, 57)
Q_GOLD = (236, 197, 140)
Q_TEAL = (120, 216, 211)
Q_DEEP = (4, 16, 23)
Q_WARM = (193, 109, 78)
J_GOLD = (222, 172, 108)
J_COPPER = (210, 152, 92)
J_VOID = (5, 5, 7)
DELETE = object()


def rgb(c, a=None):
    return mg.rgb(c, a)


def clip01(v):
    return max(0.0, min(1.0, float(v)))


def lerp(a, b, t):
    return a + (b - a) * t


def piece(text, kind, size, index, fill, tracking=0.0, pad=8, opacity=1.0):
    strip, p, w, h = mg.tracked_strip(text, mg.get_font(kind, size, index), fill, tracking, pad=pad, opacity=opacity)
    return {"img": strip, "pad": p, "w": w, "h": h}


def arr_layer(img):
    return mg.arr_to_premult(img)


def draw_text(d, x, y, text, kind, size, index, fill, tracking=0.0, align="left", opacity=1.0):
    return mg.draw_tracked(d, x, y, text, mg.get_font(kind, size, index), fill, tracking, align, opacity)


def blit_piece(layer, pc, x, y_ink, origin, opacity=1.0, dy=0.0):
    mg.blit_strip(layer, pc, x, y_ink, origin, opacity, dy)


def centered_text(d, cx, cy, text, font, fill):
    bb = font.getbbox(text)
    d.text((cx - (bb[0] + bb[2]) / 2.0, cy - (bb[1] + bb[3]) / 2.0), text, font=font, fill=fill)


def hi_rgba_to_layer(hi, size, glow_sigma=4.0, glow_gain=0.35):
    arr = np.asarray(hi, dtype=np.float32) / 255.0
    aa = arr[..., 3]
    pp = arr[..., :3] * aa[..., None]
    p, a = mg.resize_premult_layer(pp, aa, size)
    out = {"p": p, "a": a}
    if glow_sigma > 0 and glow_gain > 0:
        g = gaussian_filter(p, sigma=(glow_sigma, glow_sigma, 0), mode="nearest")
        out["g"] = np.clip(g * glow_gain, 0, 1).astype(np.float32)
    return out


def premult_layer_from_pil(img, size=None, glow_sigma=0.0, glow_gain=0.0):
    if size is not None:
        im = img.resize(size, Image.Resampling.LANCZOS)
    else:
        im = img
    return hi_rgba_to_layer(im, im.size, glow_sigma, glow_gain) if False else _pil_to_layer(im, glow_sigma, glow_gain)


def _pil_to_layer(im, glow_sigma=0.0, glow_gain=0.0):
    arr = np.asarray(im, dtype=np.float32) / 255.0
    aa = arr[..., 3]
    pp = arr[..., :3] * aa[..., None]
    out = {"p": pp.astype(np.float32), "a": aa.astype(np.float32)}
    if glow_sigma > 0 and glow_gain > 0:
        g = gaussian_filter(pp, sigma=(glow_sigma, glow_sigma, 0), mode="nearest")
        out["g"] = np.clip(g * glow_gain, 0, 1).astype(np.float32)
    return out


def add_radial(b, cx, cy, sx, sy, delta):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
    b += g[..., None] * np.asarray(delta, dtype=np.float32)[None, None, :]


def add_soft_ring(b, cx, cy, r, color, alpha=0.1, width=1.1):
    pad = 6
    x0, x1 = max(0, int(cx - r - pad)), min(W, int(cx + r + pad) + 1)
    y0, y1 = max(0, int(cy - r - pad)), min(H, int(cy + r + pad) + 1)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dd = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    ring = np.exp(-(((dd - r) / width) ** 2)) * alpha
    b[y0:y1, x0:x1] += ring[..., None] * (np.asarray(color, dtype=np.float32) / 255.0)[None, None, :]


class Plan:
    """metric campus plan -> screen pixels, centred in a portrait frame."""

    def __init__(self, bbox, frame, scale, pad=48, ss=2):
        xmin, xmax, ymin, ymax = bbox
        self.frame = tuple(float(v) for v in frame)
        fx0, fy0, fx1, fy1 = self.frame
        self.gx0, self.gy0 = (fx0 + fx1) / 2.0, (fy0 + fy1) / 2.0
        self.wcx, self.wcy = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
        self.scale = float(scale)
        self.ss = int(ss)
        self.crop = (max(0, int(fx0 - pad)), max(0, int(fy0 - pad)), min(W, int(fx1 + pad + 1)), min(H, int(fy1 + pad + 1)))
        self.cx0, self.cy0, self.cx1, self.cy1 = self.crop
        self.w, self.h = self.cx1 - self.cx0, self.cy1 - self.cy0
        self.hw, self.hh = self.w * ss, self.h * ss

    def g(self, x, y):
        return (self.gx0 + (float(x) - self.wcx) * self.scale, self.gy0 - (float(y) - self.wcy) * self.scale)

    def hp(self, x, y):
        gx, gy = self.g(x, y)
        return ((gx - self.cx0) * self.ss, (gy - self.cy0) * self.ss)

    def new_mask(self):
        return Image.new("L", (self.hw, self.hh), 0)

    def new_rgba(self):
        return Image.new("RGBA", (self.hw, self.hh), (0, 0, 0, 0))


def hr(plan, ring):
    return [plan.hp(p[0], p[1]) for p in ring]


def item_rings(it, pkey, hkey="holes"):
    rr = [it.get(pkey, [])]
    for hh in (it.get(hkey) or []):
        rr.append(hh)
    return [r for r in rr if r]


def add_fill(hi, plan, items, pkey, color, alpha, hkey="holes"):
    m = plan.new_mask()
    d = ImageDraw.Draw(m)
    for it in items:
        for i, ring in enumerate(item_rings(it, pkey, hkey)):
            pts = hr(plan, ring)
            if len(pts) >= 3:
                d.polygon(pts, fill=255 if i == 0 else 0)
    mg.mask_add_solid(hi, m, color, alpha)


def add_outline(hi, plan, items, pkey, color, alpha, width, hkey="holes"):
    m = plan.new_mask()
    d = ImageDraw.Draw(m)
    for it in items:
        for ring in item_rings(it, pkey, hkey):
            pts = hr(plan, ring)
            if len(pts) >= 2:
                d.line(pts + [pts[0]], fill=255, width=width, joint="curve")
    mg.mask_add_solid(hi, m, color, alpha)


def draw_polyline_hi(d, pts, fill, width, closed=False, joint="curve"):
    if len(pts) >= 2:
        d.line(pts + ([pts[0]] if closed else []), fill=fill, width=width, joint=joint)


def add_glow_segment(canvas, x0, y0, x1, y1, color_f, strength=0.8, width=1.4, glow=4.0):
    xa = max(0, int(min(x0, x1) - 4 * glow)); xb = min(W, int(max(x0, x1) + 4 * glow) + 1)
    ya = max(0, int(min(y0, y1) - 4 * glow)); yb = min(H, int(max(y0, y1) + 4 * glow) + 1)
    if xb <= xa or yb <= ya:
        return
    yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
    dx, dy = x1 - x0, y1 - y0
    den = dx * dx + dy * dy
    if den < 1e-6:
        return
    t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / den, 0, 1)
    qx, qy = x0 + t * dx, y0 + t * dy
    dist = np.sqrt((xx - qx) ** 2 + (yy - qy) ** 2)
    core = np.exp(-((dist / width) ** 2))
    halo = np.exp(-((dist / (width * glow)) ** 2)) * 0.24
    al = (core + halo) * strength
    canvas[ya:yb, xa:xb] += al[..., None] * color_f[None, None, :]
    np.clip(canvas[ya:yb, xa:xb], 0, 1, out=canvas[ya:yb, xa:xb])


def add_hbeam(canvas, cy, region, progress_hint=None, intensity=0.5, core_w=2.6, glow_w=28.0, halo_w=95.0,
              core_col=(0.88, 0.96, 0.92), glow_col=(0.35, 0.75, 0.76), tilt=0.0):
    if intensity <= 0.001:
        return
    x0, y0, x1, y1 = region
    ya, yb = max(0, int(cy - halo_w * 2.6)), min(H, int(cy + halo_w * 2.6) + 1)
    xa, xb = max(0, int(x0)), min(W, int(x1) + 1)
    if yb <= ya or xb <= xa:
        return
    yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
    d = yy - (cy + tilt * (xx - (x0 + x1) * 0.5))
    core = np.exp(-((d / core_w) ** 2))
    glow = np.exp(-((d / glow_w) ** 2)) * 0.30
    halo = np.exp(-((d / halo_w) ** 2)) * 0.10
    vx = np.clip(np.minimum(xx - x0, x1 - xx) / 30.0, 0, 1)
    vy = vx * vx * (3 - 2 * vx)
    s = canvas[ya:yb, xa:xb]
    c1 = np.asarray(core_col, np.float32); c2 = np.asarray(glow_col, np.float32)
    s += (core * intensity * vy)[..., None] * c1[None, None, :]
    s += ((glow + halo) * intensity * vy)[..., None] * c2[None, None, :]
    np.clip(s, 0, 1, out=s)


# ===========================================================================
#  CITY ASSETS
# ===========================================================================
def load_specs():
    tl = json.loads((FILM_DIR / "common" / "timeline.json").read_text())
    s = tl["series"]
    specs = {}
    q = tl["films"]["qingdao"]; j = tl["films"]["jinan"]
    specs["qingdao"] = {
        "key": "qingdao", "zh": "青岛", "chapter": "青岛篇", "no": "01",
        "title_zh": q["title_zh"], "title_en": q["title_en"], "campus_zh": q["campus_zh"],
        "city_zh": "青岛 · 即墨 · 鳌山湾畔", "coords": "36.3656° N · 120.6820° E",
        "kicker": "山东大学 · 青岛校区   /   SHANDONG UNIVERSITY · QINGDAO CAMPUS",
        "cityline": "青岛 · 即墨 · 鳌山湾畔   /   36.3656° N · 120.6820° E",
        "data": SDU_DIR / "Qingdao" / "data" / "campus_data.json",
        "outdir": FILM_DIR / "qingdao" / "graphics_frames",
        "frame": (1164.0, 160.0, 1592.0, 957.0), "scale": 0.305, "cap_y": 131,
        "accent": Q_TEAL, "accent2": Q_GOLD, "bar": (191, 108, 77), "title_cols": [CREAM, CREAM, Q_GOLD, Q_GOLD],
        "seal_text": "青岛", "seal_fill": (176, 102, 74), "seal_border": (244, 219, 172),
        "anchors": [
            ("01", "图书馆", "LIBRARY", 180.27, 64.11),
            ("02", "博物馆", "MUSEUM", 72.03, -523.26),
            ("03", "体育馆", "GYMNASIUM", -110.54, -733.79),
        ],
        "stats": [("51", "BUILDING FOOTPRINTS"), ("140", "ROAD SEGMENTS"), ("03", "WATERBODIES"), ("07", "GREEN PARCELS")],
        "credit_stats": "51 BUILDING FOOTPRINTS  ·  140 ROAD SEGMENTS  ·  3 WATERBODIES  ·  7 GREEN PARCELS",
        "way": "548364981", "credit3": "A SHANDONG UNIVERSITY CAMPUS FILM   /   AN UNOFFICIAL FILM",
        "footer_zh": "山东大学校园电影  /  SHANDONG UNIVERSITY CAMPUS FILMS  /  AN UNOFFICIAL FILM",
        "footer_right": "山海之间 · 青岛篇  /  2026", "hdr_right2": "青岛篇  ·  向海而书",
    }
    specs["jinan"] = {
        "key": "jinan", "zh": "济南", "chapter": "济南篇", "no": "02",
        "title_zh": j["title_zh"], "title_en": j["title_en"], "campus_zh": j["campus_zh"],
        "city_zh": "济南 · 历城 · 山大南路", "coords": "36.6760° N · 117.0543° E",
        "kicker": "山东大学 · 济南中心校区   /   SHANDONG UNIVERSITY · JINAN CENTRAL CAMPUS",
        "cityline": "济南 · 历城 · 山大南路   /   36.6760° N · 117.0543° E",
        "data": SDU_DIR / "Jinan" / "data" / "campus_data.json",
        "outdir": FILM_DIR / "jinan" / "graphics_frames",
        "frame": (1164.0, 212.0, 1664.0, 910.0), "scale": 0.68, "cap_y": 180,
        "accent": J_COPPER, "accent2": J_GOLD, "bar": SDU_RED, "title_cols": [CREAM, CREAM, J_GOLD, J_GOLD],
        "seal_text": "济南", "seal_fill": (166, 53, 48), "seal_border": (238, 208, 165),
        "anchors": [
            ("01", "南门", "SOUTH GATE", -21.2, -472.9),
            ("02", "大成广场", "DACHENG SQ.", -29.2, -362.3),
            ("03", "知新楼", "ZHIXIN TOWER", -15.4, 32.0),
            ("04", "体育场", "STADIUM", -126.5, 182.2),
        ],
        "stats": [("95", "BUILDING FOOTPRINTS"), ("78", "CAMPUS ROADS"), ("04", "SPRING POOLS"), ("25", "GREEN PARCELS")],
        "credit_stats": "95 BUILDING FOOTPRINTS  ·  78 CAMPUS ROADS  ·  4 SPRING POOLS  ·  25 GREEN PARCELS",
        "way": "31734968", "credit3": "A SHANDONG UNIVERSITY CAMPUS FILM   /   AN UNOFFICIAL FILM",
        "footer_zh": "山东大学校园电影  /  SHANDONG UNIVERSITY CAMPUS FILMS  /  AN UNOFFICIAL FILM",
        "footer_right": "山海之间 · 济南篇  /  2026", "hdr_right2": "济南篇  ·  钟鸣泉城",
    }
    return specs


class SduCity:
    def __init__(self, spec):
        t0 = time.time()
        self.s = spec
        self.key = spec["key"]
        self.data = json.loads(Path(spec["data"]).read_text())
        self._layout()
        self._build_scaffold()
        if self.key == "qingdao":
            self._build_waves()
            self._build_sail()
        self._build_map()
        if self.key == "jinan":
            self._build_dial()
        self._build_markers()
        self._build_hud()
        self._build_tiles()
        self._build_particles()
        print(f"[{self.key}] assets built in {time.time() - t0:.1f}s", flush=True)

    # --------------------------------------------------------------- layout
    def _layout(self):
        b = self.data["boundary"]
        xs = [p[0] for p in b]; ys = [p[1] for p in b]
        self.bbox = (min(xs), max(xs), min(ys), max(ys))
        self.frame = self.s["frame"]
        self.plan = Plan(self.bbox, self.frame, self.s["scale"], pad=48, ss=2)
        self.fx0, self.fy0, self.fx1, self.fy1 = self.frame
        self.anchor_px = [self.plan.g(a[3], a[4]) for a in self.s["anchors"]]
        yy, xx = np.mgrid[0:self.plan.h, 0:self.plan.w].astype(np.float32)
        gx, gy = xx + self.plan.cx0, yy + self.plan.cy0
        if self.key == "qingdao":
            self.rev = np.clip((self.fy1 - gy) / (self.fy1 - self.fy0), 0.0, 1.06).astype(np.float32)
        else:
            hw, hh = (self.fx1 - self.fx0) / 2.0, (self.fy1 - self.fy0) / 2.0
            self.rev = np.hypot((gx - self.plan.gx0) / hw, (gy - self.plan.gy0) / hh).astype(np.float32)
        self.clock_c = (self.plan.gx0, self.plan.gy0 + (150.0 if self.key == "jinan" else 0.0))
        if self.key == "jinan":
            self.axis_pts = [self.plan.g(a[3], a[4]) for a in self.s["anchors"]]
            self.zhixin_px = self.anchor_px[2]
        else:
            self.zhixin_px = None
        self._build_backgrounds()

    # ---------------------------------------------------------- backgrounds
    def _build_backgrounds(self):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        xn, yn = xx / (W - 1), yy / (H - 1)
        rng = np.random.default_rng(331 if self.key == "qingdao" else 732)
        coarse = np.asarray(Image.fromarray(rng.normal(0, 1, (16, 28)).astype(np.float32), mode="F").resize((W, H), Image.Resampling.BICUBIC), dtype=np.float32)
        grain_rng = np.random.default_rng(8101 if self.key == "qingdao" else 8102)
        self.grain = (grain_rng.normal(0, 1, (H, W, 1)).astype(np.float32) * 0.0036)
        rho = np.sqrt(((xx - 960) / 1180.0) ** 2 + ((yy - 540) / 720.0) ** 2)
        if self.key == "qingdao":
            # ---- intro: deep sea ink, teal swim, low horizon afterglow
            b = np.empty((H, W, 3), np.float32); b[:] = np.asarray((3, 13, 19), np.float32) / 255.0
            t = mg.smoothstep(0.0, 1.0, 0.36 * xn + 0.60 * yn + 0.03)
            b += t[..., None] * (np.asarray((4, 14, 17), np.float32) / 255.0)
            add_radial(b, 1300, 520, 650, 390, [0.008, 0.040, 0.045])
            add_radial(b, 1100, 900, 600, 305, [0.112, 0.062, 0.028])
            add_radial(b, 1050, 900, 380, 155, [0.062, 0.037, 0.011])
            add_radial(b, 320, 250, 520, 330, [0.003, 0.014, 0.017])
            b *= (1.0 - 0.42 * np.power(np.clip(rho, 0, 1.2) / 1.2, 1.55))[..., None]
            # ghost sun: thin ring + faint wash, sunk toward the horizon
            add_soft_ring(b, 1110, 846, 112, (240, 204, 147), 0.110, 1.2)
            add_soft_ring(b, 1110, 846, 165, (140, 208, 202), 0.036, 0.9)
            b += coarse[..., None] * 0.0042
            self.intro_bg = np.clip(b, 0, 1).astype(np.float32)
            # ---- outro: more sunset, warm umber at lower right
            b2 = np.empty((H, W, 3), np.float32); b2[:] = np.asarray((4, 15, 21), np.float32) / 255.0
            t = mg.smoothstep(0.0, 1.0, 0.36 * xn + 0.62 * yn + 0.05)
            b2 += t[..., None] * (np.asarray((7, 17, 19), np.float32) / 255.0)
            add_radial(b2, 1300, 455, 660, 400, [0.010, 0.042, 0.047])
            add_radial(b2, 1250, 930, 660, 360, [0.142, 0.077, 0.028])
            add_radial(b2, 1100, 900, 420, 180, [0.050, 0.028, 0.009])
            add_radial(b2, 300, 260, 520, 340, [0.003, 0.015, 0.018])
            b2 *= (1.0 - 0.38 * np.power(np.clip(rho, 0, 1.2) / 1.2, 1.55))[..., None]
            add_soft_ring(b2, 1110, 846, 112, (242, 207, 150), 0.125, 1.2)
            add_soft_ring(b2, 1110, 846, 165, (140, 208, 202), 0.030, 0.9)
            b2 += coarse[..., None] * 0.0042
            self.outro_bg = np.clip(b2, 0, 1).astype(np.float32)
        else:
            cx, cy = self.clock_c
            # ---- intro: ink black, warm umber bloom, copper breath
            b = np.empty((H, W, 3), np.float32); b[:] = np.asarray((6, 6, 7), np.float32) / 255.0
            t = mg.smoothstep(0.0, 1.0, 0.45 * xn + 0.42 * yn + 0.10)
            b += t[..., None] * (np.asarray((11, 9, 7), np.float32) / 255.0)
            add_radial(b, 1500, 540, 660, 430, [0.060, 0.038, 0.021])
            add_radial(b, 320, 350, 540, 370, [0.024, 0.020, 0.013])
            add_radial(b, 1240, 930, 500, 260, [0.055, 0.017, 0.010])
            b *= (1.0 - 0.42 * np.power(np.clip(rho, 0, 1.2) / 1.2, 1.50))[..., None]
            for rr, aa in ((260, 0.060), (332, 0.040), (422, 0.028)):
                add_soft_ring(b, cx, cy, rr, (218, 172, 112), aa, 1.15)
            b += coarse[..., None] * 0.0040
            self.intro_bg = np.clip(b, 0, 1).astype(np.float32)
            # ---- outro: slightly warmer, SDU-red seated low right
            b2 = np.empty((H, W, 3), np.float32); b2[:] = np.asarray((8, 7, 8), np.float32) / 255.0
            t = mg.smoothstep(0.0, 1.0, 0.45 * xn + 0.44 * yn + 0.12)
            b2 += t[..., None] * (np.asarray((14, 10, 8), np.float32) / 255.0)
            add_radial(b2, 1500, 520, 670, 440, [0.075, 0.047, 0.024])
            add_radial(b2, 320, 340, 540, 370, [0.030, 0.025, 0.017])
            add_radial(b2, 1300, 920, 520, 270, [0.072, 0.022, 0.014])
            b2 *= (1.0 - 0.38 * np.power(np.clip(rho, 0, 1.2) / 1.2, 1.50))[..., None]
            for rr, aa in ((260, 0.062), (332, 0.042), (422, 0.030)):
                add_soft_ring(b2, cx, cy, rr, (222, 175, 113), aa, 1.15)
            b2 += coarse[..., None] * 0.0040
            self.outro_bg = np.clip(b2, 0, 1).astype(np.float32)
        self.void = np.asarray(Q_DEEP if self.key == "qingdao" else J_VOID, np.float32) / 255.0

    def _build_scaffold(self):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        isq = self.key == "qingdao"
        c1 = (128, 195, 189) if isq else (218, 187, 142)
        c2 = (224, 190, 134) if isq else (211, 161, 106)
        for x in range(48, W, 48):
            if x % 192:
                d.line([(x, 0), (x, H)], fill=rgb(c1, 0.026 if isq else 0.022), width=1)
        for y in range(48, H, 48):
            if y % 192:
                d.line([(0, y), (W, y)], fill=rgb(c1, 0.026 if isq else 0.022), width=1)
        for x in range(0, W + 1, 192):
            d.line([(x, 0), (x, H)], fill=rgb(c2, 0.058 if isq else 0.048), width=1)
        for y in range(0, H + 1, 192):
            d.line([(0, y), (W, y)], fill=rgb(c2, 0.058 if isq else 0.048), width=1)
        for x in range(96, W, 384):
            for y in range(96, H, 384):
                d.line([(x - 5, y), (x + 5, y)], fill=rgb(c2, 0.23), width=1)
                d.line([(x, y - 5), (x, y + 5)], fill=rgb(c2, 0.23), width=1)
        for mx in (72, W - 72):
            d.line([(mx, 168), (mx, 914)], fill=rgb(c1, 0.16), width=1)
            for i, ty in enumerate(range(168, 915, 18)):
                ln = 9 if i % 5 == 0 else 5
                d.line([(mx - ln, ty), (mx, ty)], fill=rgb(c1, 0.17 if i % 5 == 0 else 0.09), width=1)
        d.line([(1110, 690), (1110, 996)], fill=rgb(c2, 0.11), width=1)
        self.scaffold = arr_layer(im)

    def _build_waves(self):
        """Isobath / swell contour overlay for Qingdao, antialiased at 2x."""
        hi = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(hi)
        rng = np.random.default_rng(126)
        for k in range(16):
            base = 735 + k * 21 + rng.uniform(-4, 4)
            amp = rng.uniform(8, 22)
            lam = rng.uniform(260, 520)
            ph = rng.uniform(0, math.tau)
            lam2 = rng.uniform(70, 140)
            ph2 = rng.uniform(0, math.tau)
            slope = rng.uniform(-0.018, 0.022)
            col = (119, 199, 196) if k % 4 == 1 else (224, 190, 128)
            al = 0.055 if k % 4 == 1 else 0.070
            pts = []
            for x in range(-20, W + 24, 8):
                y = base + slope * (x - 960) + amp * math.sin(x / lam * math.tau + ph) + 5.0 * math.sin(x / lam2 * math.tau + ph2)
                if -20 < y < H + 20:
                    pts.append((x * 2, y * 2))
            if len(pts) > 2:
                d.line(pts, fill=rgb(col, al), width=2, joint="curve")
        # sweeping upper-right isobath arcs around the ghost sun
        for i, rr in enumerate((185, 238, 302, 378, 468, 575)):
            col = (224, 190, 128) if i % 2 else (119, 199, 196)
            d.arc([(1110 - rr) * 2, (846 - rr) * 2, (1110 + rr) * 2, (846 + rr) * 2],
                  start=192, end=332, fill=rgb(col, 0.065 if i % 2 else 0.048), width=2)
        arr = np.asarray(hi, np.float32) / 255.0
        aa = arr[..., 3]; pp = arr[..., :3] * aa[..., None]
        P, A = mg.resize_premult_layer(pp, aa, (W, H))
        self.q_waves = {"p": P, "a": A}

    def _build_sail(self):
        """A small bespoke line-art sail glyph — quiet Qingdao counterpoint."""
        S = 4; w, h = 112, 174
        hi = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(hi)
        def qcurve(p0, p1, p2, n=24):
            out = []
            for t in np.linspace(0, 1, n):
                x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t ** 2 * p2[0]
                y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t ** 2 * p2[1]
                out.append((x * S, y * S))
            return out
        col = (236, 201, 143)
        main = qcurve((60, 16), (23, 62), (18, 145)) + [(60, 145), (60, 16)]
        d.line([(x * S, y * S) for x, y in main], fill=rgb(col, 0.50), width=int(1.5 * S), joint="curve")
        d.polygon([(x * S, y * S) for x, y in main], fill=rgb(col, 0.050))
        right = [(64, 46)] + qcurve((64, 46), (100, 88), (100, 145)) + [(64, 145), (64, 46)]
        d.line([(x * S, y * S) for x, y in right], fill=rgb(col, 0.40), width=int(1.3 * S), joint="curve")
        d.polygon([(x * S, y * S) for x, y in right], fill=rgb(col, 0.035))
        d.line([(60 * S, 8 * S), (60 * S, 160 * S)], fill=rgb(col, 0.58), width=int(1.4 * S))
        wave = qcurve((6, 158), (38, 168), (104, 157)) + qcurve((104, 157), (68, 176), (6, 158))
        d.line([(x * S, y * S) for x, y in wave], fill=rgb((126, 211, 206), 0.40), width=int(1.3 * S), joint="curve")
        d.line([(36 * S, 168 * S), (78 * S, 168 * S)], fill=rgb(col, 0.36), width=int(1.3 * S))
        self.sail = hi_rgba_to_layer(hi, (w, h), 2.0, 0.25)
        self.sail_origin = (1034, 706)

    def _build_map(self):
        plan = self.plan; data = self.data
        fx0, fy0, fx1, fy1 = self.frame
        yy, xx = np.mgrid[0:plan.h, 0:plan.w].astype(np.float32)
        gx, gy = xx + plan.cx0, yy + plan.cy0
        inside = np.clip(np.minimum.reduce([gx - fx0 - 1, fx1 - 1 - gx, gy - fy0 - 1, fy1 - 1 - gy]) / 1.8, 0, 1).astype(np.float32)

        def finalize(hi, gs, gg):
            L = hi_rgba_to_layer(hi, (plan.w, plan.h), gs, gg)
            L["a"] *= inside; L["p"] *= inside[..., None]
            if "g" in L:
                L["g"] *= inside[..., None]
            return L

        def road_masks(roads, is_j=False):
            mn = plan.new_mask(); mj = plan.new_mask()
            dn, dj = ImageDraw.Draw(mn), ImageDraw.Draw(mj)
            major = {"trunk", "primary", "secondary", "tertiary"}
            for r in roads:
                segs = [r.get("geometry") if "geometry" in r else r.get("line", [])]
                is_major = r.get("highway") in major
                tgt = dj if is_major else dn
                wd = 3 if is_major else 2
                for seg in segs:
                    pts = [plan.hp(p[0], p[1]) for p in seg]
                    if len(pts) >= 2:
                        tgt.line(pts, fill=255, width=wd, joint="curve")
            return mn, mj

        if self.key == "qingdao":
            gre = data["green"]; wat = data["water"]; pit = data["pitches"]; bld = data["buildings"]
            hi = plan.new_rgba()
            forest = [g for g in gre if g.get("type") == "forest"]
            grass = [g for g in gre if g.get("type") != "forest"]
            add_fill(hi, plan, forest, "outer", (33, 86, 74), 0.14)
            add_outline(hi, plan, forest, "outer", (89, 156, 133), 0.25, 2)
            add_fill(hi, plan, grass, "outer", (47, 104, 83), 0.075)
            add_outline(hi, plan, grass, "outer", (108, 172, 143), 0.17, 2)
            add_fill(hi, plan, wat, "outer", (55, 143, 166), 0.29)
            add_outline(hi, plan, wat, "outer", (124, 220, 217), 0.64, 3)
            add_fill(hi, plan, pit, "outer", (161, 104, 72), 0.11)
            add_outline(hi, plan, pit, "outer", (218, 170, 111), 0.30, 2)
            mn, mj = road_masks(data["roads"])
            mg.mask_add_solid(hi, mn, (202, 183, 145), 0.25)
            mg.mask_add_solid(hi, mj, (234, 206, 154), 0.48)
            self.map_base = finalize(hi, 4.0, 0.28)
            # buildings
            hb = plan.new_rgba()
            add_fill(hb, plan, bld, "footprint", (193, 153, 93), 0.14)
            add_outline(hb, plan, bld, "footprint", (234, 204, 150), 0.62, 2)
            specials = [b for b in bld if (b.get("name") or "") in ("图书馆", "博物馆", "体育馆")]
            add_fill(hb, plan, specials, "footprint", (219, 157, 98), 0.24)
            add_outline(hb, plan, specials, "footprint", (251, 220, 158), 0.90, 4)
            self.map_bld = finalize(hb, 4.0, 0.38)
            # boundary
            he = plan.new_rgba()
            bpts = [plan.hp(p[0], p[1]) for p in data["boundary"]]
            m = plan.new_mask(); d = ImageDraw.Draw(m)
            d.line(bpts + [bpts[0]], fill=255, width=4, joint="curve")
            mg.mask_add_solid(he, m, (241, 211, 155), 0.93)
            mv = plan.new_mask(); dv = ImageDraw.Draw(mv)
            for px, py in bpts[::3]:
                dv.ellipse([px - 4, py - 4, px + 4, py + 4], fill=255)
            mg.mask_add_solid(he, mv, (252, 232, 186), 0.88)
            self.map_edge = finalize(he, 4.0, 0.62)
            self.road_polys = data["roads"]
        else:
            gre = data["greens"]; wat = data["water"]; pit = data["pitches"]; plaza = data["plazas"]; bld = data["buildings"]
            hi = plan.new_rgba()
            park = [g for g in gre if g.get("kind") == "park" or g.get("kind") == "grass"]
            forest = [g for g in gre if g not in park]
            add_fill(hi, plan, park, "footprint", (55, 98, 79), 0.12)
            add_outline(hi, plan, park, "footprint", (107, 163, 131), 0.27, 2)
            add_fill(hi, plan, forest, "footprint", (34, 82, 70), 0.13)
            add_outline(hi, plan, forest, "footprint", (98, 155, 126), 0.23, 2)
            add_fill(hi, plan, wat, "footprint", (42, 128, 150), 0.31)
            add_outline(hi, plan, wat, "footprint", (124, 219, 216), 0.66, 3)
            add_fill(hi, plan, plaza, "footprint", (186, 152, 105), 0.095)
            add_outline(hi, plan, plaza, "footprint", (221, 185, 127), 0.34, 3)
            add_fill(hi, plan, pit, "footprint", (150, 84, 67), 0.12)
            add_outline(hi, plan, pit, "footprint", (208, 138, 107), 0.34, 2)
            mn, mj = road_masks(data.get("roads_campus", []), True)
            mg.mask_add_solid(hi, mn, (194, 172, 133), 0.27)
            mg.mask_add_solid(hi, mj, (229, 200, 149), 0.48)
            self.map_base = finalize(hi, 4.0, 0.28)
            hb = plan.new_rgba()
            add_fill(hb, plan, bld, "footprint", (190, 158, 111), 0.095)
            add_outline(hb, plan, bld, "footprint", (225, 195, 145), 0.56, 2)
            specials = [b for b in bld if (b.get("category") in ("zhixin", "gym")) or ("图书馆" in (b.get("name") or "")) or ("体育馆" in (b.get("name") or ""))]
            add_fill(hb, plan, specials, "footprint", (169, 55, 50), 0.32)
            add_outline(hb, plan, specials, "footprint", (236, 122, 100), 0.88, 3)
            self.map_bld = finalize(hb, 4.0, 0.36)
            he = plan.new_rgba()
            bpts = [plan.hp(p[0], p[1]) for p in data["boundary"]]
            m = plan.new_mask(); d = ImageDraw.Draw(m)
            d.line(bpts + [bpts[0]], fill=255, width=4, joint="curve")
            mg.mask_add_solid(he, m, (237, 203, 145), 0.90)
            mv = plan.new_mask(); dv = ImageDraw.Draw(mv)
            for px, py in bpts[::5]:
                dv.ellipse([px - 4, py - 4, px + 4, py + 4], fill=255)
            mg.mask_add_solid(he, mv, (250, 227, 181), 0.84)
            # the south-gate → Dacheng → Zhixin → stadium axis
            am = plan.new_mask(); da = ImageDraw.Draw(am)
            apts = [plan.hp(a[3], a[4]) for a in self.s["anchors"]]
            da.line(apts, fill=255, width=4, joint="curve")
            for px, py in apts:
                da.ellipse([px - 11, py - 11, px + 11, py + 11], fill=255)
            mg.mask_add_solid(he, am, (250, 195, 124), 0.88)
            self.map_edge = finalize(he, 4.0, 0.60)
            self.axis_hi = apts
        self.map_origin = (plan.cx0, plan.cy0)

    def _build_dial(self):
        plan = self.plan; ss = 2
        cx, cy = self.clock_c
        cxl, cyl = (cx - plan.cx0), (cy - plan.cy0)
        hi = Image.new("RGBA", (plan.w * ss, plan.h * ss), (0, 0, 0, 0)); d = ImageDraw.Draw(hi)
        color = (224, 181, 123); col2 = (241, 211, 163)
        def ring(r, alpha, width):
            rr = r * ss
            d.ellipse([cxl * ss - rr, cyl * ss - rr, cxl * ss + rr, cyl * ss + rr], outline=rgb(color, alpha), width=width)
        ring(190, 0.44, 3); ring(182, 0.23, 2); ring(126, 0.10, 2); ring(102, 0.07, 2)
        for i in range(60):
            ang = math.radians(i * 6)
            major = i % 5 == 0
            r1 = 183.0; r0 = r1 - (13.0 if major else 6.0)
            x0, y0 = (cxl + r0 * math.sin(ang)) * ss, (cyl - r0 * math.cos(ang)) * ss
            x1, y1 = (cxl + r1 * math.sin(ang)) * ss, (cyl - r1 * math.cos(ang)) * ss
            d.line([(x0, y0), (x1, y1)], fill=rgb(col2 if major else color, 0.62 if major else 0.31), width=4 if major else 2)
        f_num = ImageFont.truetype(mg.AVENIR, 42, index=5)
        for txt, ang_deg in (("12", 0), ("3", 90), ("6", 180), ("9", 270)):
            ang = math.radians(ang_deg)
            tx, ty = (cxl + 158 * math.sin(ang)) * ss, (cyl - 158 * math.cos(ang)) * ss
            centered_text(d, tx, ty, txt, f_num, rgb(col2, 0.72))
        # small diamond/pip at the top
        tx, ty = (cxl) * ss, (cyl - 204) * ss
        d.polygon([(tx, ty - 8), (tx + 7, ty), (tx, ty + 8), (tx - 7, ty)], fill=rgb((236, 193, 128), 0.86))
        self.dial = hi_rgba_to_layer(hi, (plan.w, plan.h), 2.0, 0.22)

    def _build_markers(self):
        self.badges = []
        for a in self.s["anchors"]:
            ss = 4; size = 34
            im = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            c = size * ss / 2; r = 11.0 * ss
            d.ellipse([c - r - 2 * ss, c - r - 2 * ss, c + r + 2 * ss, c + r + 2 * ss], fill=rgb((4, 12, 15), 0.62))
            d.ellipse([c - r, c - r, c + r, c + r], fill=rgb((234, 203, 145), 0.97), outline=rgb((252, 236, 201), 0.95), width=int(1.0 * ss))
            f = ImageFont.truetype(mg.AVENIR, int(9.4 * ss), index=2)
            centered_text(d, c, c, a[0], f, rgb((8, 22, 26), 0.98))
            sm = im.resize((size, size), Image.Resampling.LANCZOS)
            self.badges.append((arr_layer(sm), size, self.plan.g(a[3], a[4])))
        # square city seal (custom typographic mark; not an institutional logo)
        ss = 4; sw, sh = 58, 72
        im = Image.new("RGBA", (sw * ss, sh * ss), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        fc = self.s["seal_fill"]; bc = self.s["seal_border"]
        d.rounded_rectangle([2 * ss, 2 * ss, (sw - 2) * ss, (sh - 2) * ss], radius=3 * ss, fill=rgb(fc, 0.93))
        d.rectangle([7 * ss, 7 * ss, (sw - 7) * ss - 1, (sh - 7) * ss - 1], outline=rgb(bc, 0.78), width=max(1, int(1.1 * ss)))
        f = ImageFont.truetype(mg.SONGTI, int(25 * ss), index=1)
        for i, ch in enumerate(self.s["seal_text"]):
            centered_text(d, sw * ss / 2, (25 + i * 27) * ss, ch, f, rgb((249, 235, 210), 0.98))
        self.seal = arr_layer(im.resize((sw, sh), Image.Resampling.LANCZOS))
        self.seal_size = (sw, sh)

    # --------------------------------------------------------------- HUD
    def _make_hud(self, mode):
        s = self.s; isq = self.key == "qingdao"
        fx0, fy0, fx1, fy1 = self.frame
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        im.alpha_composite(mg.make_mark_tile(42, main=s["accent2"], accent=s["seal_fill"], dim=s["accent"]), (118 - 21, 78 - 21))
        draw_text(d, 146, 64, "山海之间", "song", 20, 1, CREAM, 1.0, opacity=0.96)
        draw_text(d, 240, 66, "BETWEEN MOUNTAIN AND SEA", "av", 12.5, 2, s["accent2"], 2.5, opacity=0.90)
        draw_text(d, 146, 90, "山东大学  ·  SHANDONG UNIVERSITY  ·  CAMPUS FILM SERIES", "hira", 11.8, 0, WARM, 1.2, opacity=0.70)
        draw_text(d, RIGHT, 63, f"FILM {s['no']} OF 02   /   2026", "av", 12.5, 2, CREAM, 2.35, "right", 0.86)
        draw_text(d, RIGHT, 87, s["hdr_right2"], "hira", 12.5, 0, WARM, 1.2, "right", 0.72)
        d.line([(112, 116), (RIGHT, 116)], fill=rgb((206, 185, 148), 0.19), width=1)
        for tx in (112, 966, RIGHT):
            d.line([(tx, 113), (tx, 119)], fill=rgb((220, 195, 150), 0.50), width=1)
        d.line([(112, 1000), (RIGHT, 1000)], fill=rgb((206, 185, 148), 0.17), width=1)
        draw_text(d, 112, 1016, s["footer_zh"], "hira", 12.2, 0, WARM, 0.55, opacity=0.64)
        draw_text(d, RIGHT, 1016, s["footer_right"], "hira", 12.2, 0, WARM, 0.8, "right", 0.64)
        # map caption
        cy = s["cap_y"]
        cap = "FIG. 01   /   OSM BLUEPRINT" if mode == "intro" else "FIG. 02   /   BLUEPRINT TRACE"
        draw_text(d, fx0 + 2, cy, cap, "av", 11.2, 2, s["accent"], 1.85, opacity=0.90)
        draw_text(d, fx1 - 2, cy, "REAL DATA  /  ODbL", "av", 10.6, 5, WARM, 1.6, "right", 0.72)
        # portrait frame: hairline, operator corner brackets, survey ticks
        d.rectangle([int(fx0), int(fy0), int(fx1), int(fy1)], outline=rgb((150, 179, 165), 0.22), width=1)
        L = 25
        for cx0, cy0, sx, sy in ((fx0, fy0, 1, 1), (fx1, fy0, -1, 1), (fx0, fy1, 1, -1), (fx1, fy1, -1, -1)):
            d.line([(cx0, cy0), (cx0 + sx * L, cy0)], fill=rgb(s["accent2"], 0.82), width=2)
            d.line([(cx0, cy0), (cx0, cy0 + sy * L)], fill=rgb(s["accent2"], 0.82), width=2)
        for tx in range(int(fx0 + 26), int(fx1), 24):
            d.line([(tx, fy0), (tx, fy0 + 4)], fill=rgb((170, 203, 187), 0.25), width=1)
            d.line([(tx, fy1), (tx, fy1 - 4)], fill=rgb((170, 203, 187), 0.20), width=1)
        draw_text(d, fx0 + 15, fy0 + 11, "PLAN  /  " + s["chapter"], "hira", 9.4, 2, WARM, 1.2, opacity=0.58)
        draw_text(d, fx1 - 15, fy0 + 11, "NORTH   /   METRIC", "av", 9.2, 2, WARM, 1.35, "right", 0.58)
        # right-hand marginalia / landmark key
        sx = fx1 + 34
        draw_text(d, sx - 3, 156, s["no"], "av", 78, 8, s["accent"], 1.0, opacity=0.15)
        draw_text(d, sx, 256, "LANDMARK KEY", "av", 10.0, 2, s["accent"], 2.2, opacity=0.88)
        ky = 282 if isq else 286
        row = 72 if isq else 62
        off = 32 if isq else 26
        cns = 22.0 if isq else 18.5
        ens = 10.1 if isq else 8.4
        trk = 1.45 if isq else 0.95
        for num, zh, en in [(a[0], a[1], a[2]) for a in s["anchors"]]:
            draw_text(d, sx, ky + 4, num, "av", 11.0, 2, s["accent"], 1.2, opacity=0.94)
            draw_text(d, sx + off, ky - (3 if isq else 1), zh, "hira", cns, 2, CREAM, 0.8, opacity=0.93)
            draw_text(d, sx + off, ky + (26 if isq else 22), en, "av", ens, 5, WARM, trk, opacity=0.68)
            ly = ky + (46 if isq else 38)
            d.line([(sx + off, ly), (sx + (184 if isq else 158), ly)], fill=rgb(s["accent"], 0.13), width=1)
            ky += row
        ny = ky + (16 if isq else 16)
        draw_text(d, sx, ny, "DATASET NOTES", "av", 9.8, 2, s["accent"], 2.1, opacity=0.86)
        draw_text(d, sx, ny + 18, "OSM BOUNDARY WAY", "av", 8.8, 5, WARM, 1.25, opacity=0.66)
        draw_text(d, sx, ny + 31, s["way"], "av", 13.5, 2, CREAM, 1.25, opacity=0.86)
        draw_text(d, sx, ny + 51, "GEOMETRY  /  ODbL 1.0", "av", 8.4, 5, WARM, 1.1, opacity=0.62)
        return arr_layer(im)

    def _build_hud(self):
        self.hud_intro = self._make_hud("intro")
        self.hud_outro = self._make_hud("outro")

    def _build_tiles(self):
        def tiles(text, size, cols, pad=18):
            f = mg.get_font("song", size, 0)
            out = []
            for i, ch in enumerate(text):
                tile, iw, ih, bbox = mg.make_char_tile(ch, f, cols[i], pad=pad)
                out.append({"i": i, "tile": tile, "iw": iw, "ih": ih, "pad": pad})
            return out
        self.tiles_intro = tiles(self.s["title_zh"], 204, self.s["title_cols"])
        self.tiles_outro = tiles(self.s["title_zh"], 196, self.s["title_cols"])
        self.slate_tiles = tiles("山海之间", 126, [CREAM, CREAM, (233, 205, 153), (233, 205, 153)], pad=16)

    def _build_particles(self):
        rng = np.random.default_rng(900 + int(self.s["no"]))
        if self.key == "qingdao":
            pal = [Q_GOLD, (148, 220, 214), CREAM, Q_GOLD, (123, 186, 194)]
        else:
            pal = [J_GOLD, COPPER, CREAM, J_GOLD, SDU_RED]
        self.particles = []
        for _ in range(54):
            self.particles.append({
                "x": float(rng.uniform(110, 1810)), "y": float(rng.uniform(150, 950)),
                "r": float(rng.uniform(0.6, 1.7)), "phase": float(rng.uniform(0, math.tau)),
                "period": float(rng.uniform(50, 150)), "rise": float(rng.uniform(-10, 12)),
                "sway": float(rng.uniform(2, 9)), "sway_phase": float(rng.uniform(0, math.tau)),
                "color": pal[int(rng.integers(0, len(pal)))], "bright": float(rng.uniform(0.18, 0.62)),
                "delay": float(rng.uniform(0, 18)),
            })


# ===========================================================================
#  RENDERERS
# ===========================================================================
def make_light_field(city_key):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    xn, yn = xx / (W - 1), yy / (H - 1)
    if city_key == "qingdao":
        f = np.empty((H, W, 3), np.float32)
        f[:] = np.asarray((0.855, 0.925, 0.910), np.float32)
        f += yn[..., None] * np.asarray((0.035, 0.020, 0.005), np.float32)
        g1 = np.exp(-(((xx - 1390) / 620) ** 2 + ((yy - 560) / 420) ** 2))
        f += g1[..., None] * np.asarray((0.085, 0.044, 0.028), np.float32)
        g2 = np.exp(-(((xx - 1060) / 720) ** 2 + ((yy - 840) / 210) ** 2))
        f += g2[..., None] * np.asarray((0.050, 0.032, 0.008), np.float32)
        f -= (np.sqrt(((xx - 960) / 1200) ** 2 + ((yy - 540) / 760) ** 2) ** 2)[..., None] * np.asarray((0.030, 0.020, 0.020), np.float32)
    else:
        f = np.empty((H, W, 3), np.float32)
        f[:] = np.asarray((0.930, 0.875, 0.780), np.float32)
        f += yn[..., None] * np.asarray((0.022, 0.014, 0.010), np.float32)
        g1 = np.exp(-(((xx - 1400) / 640) ** 2 + ((yy - 540) / 430) ** 2))
        f += g1[..., None] * np.asarray((0.072, 0.085, 0.105), np.float32)
        g2 = np.exp(-(((xx - 1020) / 540) ** 2 + ((yy - 870) / 240) ** 2))
        f += g2[..., None] * np.asarray((0.036, 0.018, 0.006), np.float32)
        f -= (np.sqrt(((xx - 960) / 1200) ** 2 + ((yy - 540) / 760) ** 2) ** 2)[..., None] * np.asarray((0.060, 0.060, 0.055), np.float32)
    return np.clip(f, 0, 1).astype(np.float32)


class SduAnimator:
    def __init__(self, city: SduCity):
        self.b = city
        self.isq = city.key == "qingdao"
        self.isj = not self.isq
        self.light = make_light_field(city.key)
        # horizontal reveal coordinate for callbacks / particles
        if self.isj:
            pts = city.axis_pts
            seg = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
            tot = sum(seg); self.axis_len = tot
            self.axis_cum = [0.0]
            for d in seg:
                self.axis_cum.append(self.axis_cum[-1] + d)
            self.axis_frac = [c / tot for c in self.axis_cum]
            wpts = [p for w in city.data["water"] for p in w.get("footprint", [])]
            if wpts:
                mx = sum(p[0] for p in wpts) / len(wpts); my = sum(p[1] for p in wpts) / len(wpts)
                self.spring_xy = city.plan.g(mx, my)
            else:
                self.spring_xy = city.plan.g(-20, -400)

    # ------------------------------------------------------------ map scene
    def _map_reveal(self, local, phase):
        b = self.b
        if phase == "intro":
            start, end = 28.0, 74.0
        else:
            start, end = 3.0, 33.0
        t = clip01((local - start) / (end - start))
        if local < start:
            return -1.0, 0.0, 0.0
        e = mg.ease_in_out_cubic(t)
        if self.isq:
            c = -0.10 + 1.36 * e
            prog = clip01((c + 0.10) / 1.36)
            return c, prog, t
        c = -0.12 + 1.80 * e
        prog = clip01((c + 0.12) / 1.80)
        return c, prog, t

    def _draw_map(self, canvas, c, prog):
        b = self.b
        if c < 0:
            return
        rev = b.rev
        if self.isq:
            specs = ((b.map_base, 0.10, 0.075), (b.map_bld, -0.005, 0.085), (b.map_edge, -0.085, 0.075))
        else:
            specs = ((b.map_base, 0.08, 0.11), (b.map_bld, -0.02, 0.11), (b.map_edge, -0.12, 0.10))
        for layer, lead, feat in specs:
            m = np.clip((c + lead - rev) / feat, 0.0, 1.0)
            m = (m * m * (3.0 - 2.0 * m)).astype(np.float32)
            mg.composite_layer_mask(canvas, layer, m, b.map_origin, glow=1.0)
        # scanning front
        env = math.sin(math.pi * clip01(prog)) ** 0.72
        if env > 0.002:
            if self.isq:
                cy = b.fy1 + 18 - prog * ((b.fy1 - b.fy0) + 36)
                add_hbeam(canvas, cy, (b.fx0 + 1, b.fy0 + 1, b.fx1 - 1, b.fy1 - 1),
                          intensity=0.50 * env, core_w=2.2, glow_w=25.0, halo_w=88.0,
                          core_col=(0.88, 0.97, 0.93), glow_col=(0.34, 0.78, 0.77))
            else:
                rr = 18 + prog * 385.0
                col = np.asarray((232, 183, 118), np.float32) / 255.0
                mg.add_ring(canvas, b.plan.gx0, b.plan.gy0, rr, col, 0.30 * env, width=1.25)
                mg.add_ring(canvas, b.plan.gx0, b.plan.gy0, rr * 0.96, np.asarray((126, 212, 202), np.float32) / 255.0, 0.08 * env, width=1.0)
        # clock dial + aligned hand (Jinan)
        if self.isj:
            pc = getattr(self, "_clock_p", 0.0)
            da = getattr(self, "_dial_a", 0.0)
            if da > 0.002:
                mg.composite_p(canvas, b.dial, da * 0.92, origin=b.map_origin, use_glow=0.38)
                self._clock_hand(canvas, pc, da)

    def _clock_hand(self, canvas, prog, alpha):
        b = self.b
        cx, cy = b.clock_c
        zx, zy = b.zhixin_px
        target = math.atan2(zy - cy, zx - cx)
        ang = target - 0.56 * (1.0 - prog)
        L = math.hypot(zx - cx, zy - cy)
        ex, ey = cx + math.cos(ang) * L, cy + math.sin(ang) * L
        copper = np.asarray((224, 169, 104), np.float32) / 255.0
        cream = np.asarray((255, 238, 203), np.float32) / 255.0
        tail_x, tail_y = cx - math.cos(ang) * 26, cy - math.sin(ang) * 26
        add_glow_segment(canvas, cx, cy, ex, ey, copper, 0.95 * alpha, width=2.2, glow=4.2)
        add_glow_segment(canvas, cx, cy, ex, ey, cream, 0.48 * alpha, width=0.65, glow=2.2)
        add_glow_segment(canvas, cx, cy, tail_x, tail_y, copper, 0.65 * alpha, width=2.0, glow=3.0)
        mg.add_ring(canvas, cx, cy, 8.0, copper, 0.78 * alpha, width=1.3)
        mg.add_ring(canvas, cx, cy, 3.5, cream, 0.85 * alpha, width=0.9)
        # pointer tip bead
        add_glow_segment(canvas, ex - 0.2, ey, ex + 0.2, ey, cream, 0.9 * alpha, width=2.0, glow=3.2)

    def _axis_point(self, prog):
        pts = self.b.axis_pts; target = clip01(prog) * self.axis_len
        for i in range(len(pts) - 1):
            if self.axis_cum[i + 1] >= target:
                f = (target - self.axis_cum[i]) / max(1e-6, self.axis_cum[i + 1] - self.axis_cum[i])
                return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f)
        return pts[-1]

    def _draw_axis_bead(self, canvas, p_axis):
        if p_axis <= 0.001:
            return
        x, y = self._axis_point(p_axis)
        col = np.asarray((255, 224, 172), np.float32) / 255.0
        ring = np.asarray((230, 172, 104), np.float32) / 255.0
        mg.add_ring(canvas, x, y, 12.5, ring, 0.52, width=1.3)
        mg.add_ring(canvas, x, y, 18.0, ring, 0.16, width=2.2)
        add_glow_segment(canvas, x - 0.25, y, x + 0.25, y, col, 0.98, width=2.4, glow=3.6)

    def _draw_spring_ripples(self, canvas, lf, alpha):
        if alpha <= 0.002:
            return
        sx, sy = self.spring_xy
        col = np.asarray((130, 216, 208), np.float32) / 255.0
        for k in range(3):
            u = (lf * 0.030 + k / 3.0) % 1.0
            rr = 12 + 112 * (1 - (1 - u) ** 2)
            st = 0.26 * alpha * (1 - u) ** 2.0
            mg.add_ring(canvas, sx, sy, rr, col, st, width=1.15)
        # one slower copper ring
        u2 = (lf * 0.013 + 0.4) % 1.0
        mg.add_ring(canvas, sx, sy, 18 + 132 * u2, np.asarray((232, 189, 124), np.float32) / 255.0,
                    0.13 * alpha * (1 - u2) ** 1.6, width=1.0)

    def _draw_markers(self, canvas, alpha_list):
        b = self.b
        for (layer, size, (px, py)), al in zip(b.badges, alpha_list):
            if al > 0.002:
                mg.composite_p(canvas, layer, al, origin=(int(round(px - size / 2)), int(round(py - size / 2))))

    # ------------------------------------------------------------- text layers
    def _slate_layer(self, f):
        b = self.b
        im = Image.new("RGBA", (760, 330), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        cx = 380
        draw_text(d, cx, 20, f"{b.s['chapter']}   /   FILM {b.s['no']}", "hira", 15.0, 2, b.s["accent"], 4.0, "center",
                  mg.smoothstep(7, 17, f) * 0.95)
        for t in b.slate_tiles:
            st = 6 + t["i"] * 2
            e = clip01((f - st) / 18.0)
            if e <= 0:
                continue
            dest = (95 + t["i"] * (126 + 22), 64)
            mg.paste_tile_reveal(im, t["tile"], dest, (t["iw"], t["ih"]), t["pad"], e,
                                 mg.smoothstep(0, 0.55, e) * 0.98, rise_px=16.0)
        ea = mg.smoothstep(11, 22, f)
        edy = (1 - mg.ease_out_cubic(clip01((f - 11) / 11.0))) * 6.0
        draw_text(d, cx, 219 + edy, "BETWEEN MOUNTAIN AND SEA", "av", 21.0, 5, b.s["accent"], 7.8, "center", ea * 0.96)
        la = mg.smoothstep(9, 19, f)
        if la > 0.003:
            y = 261
            d.line([(cx - 138, y), (cx - 12, y)], fill=rgb(b.s["accent2"], 0.44 * la), width=1)
            d.line([(cx + 12, y), (cx + 138, y)], fill=rgb(b.s["accent2"], 0.44 * la), width=1)
            d.polygon([(cx, y - 5), (cx + 5, y), (cx, y + 5), (cx - 5, y)], fill=rgb(b.s["accent2"], 0.82 * la))
        draw_text(d, cx, 279 + edy * 0.5, "山东大学  ·  SHANDONG UNIVERSITY", "hira", 16.5, 0, WARM, 1.5, "center",
                  mg.smoothstep(13, 24, f) * 0.82)
        return im

    def _intro_title_layer(self, f):
        b = self.b; s = b.s
        org = (64, 220)
        layer = Image.new("RGBA", (920, 520), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        # terracotta / copper accent bar
        ap = mg.ease_out_cubic(clip01((f - 31) / 26.0))
        if ap > 0:
            x, y = 92 - org[0], 282 - org[1]
            d.rectangle([x, y, x + 3, y + int(round(198 * ap))], fill=rgb(s["bar"], 0.95))
        # kicker
        ka = mg.smoothstep(35, 47, f)
        kdy = (1 - mg.ease_out_cubic(clip01((f - 35) / 13.0))) * 8.0
        if ka > 0.003:
            draw_text(d, 122 - org[0], 252 - org[1] + kdy, s["kicker"], "hira", 14.0, 2, s["accent"], 1.65, opacity=ka * 0.95)
        # giant Songti title
        track = lerp(14.5, 8.0, mg.ease_out_cubic(clip01((f - 34) / 50.0)))
        for t in b.tiles_intro:
            i = t["i"]; st = 40 + i * 4
            e = clip01((f - st) / 22.0)
            if e <= 0:
                continue
            x = 114 + i * (204 + track)
            mg.paste_tile_reveal(layer, t["tile"], (x - org[0], 282 - org[1]), (t["iw"], t["ih"]), t["pad"], e,
                                 mg.smoothstep(0, 0.55, e), rise_px=20.0)
        # English title
        ea = mg.smoothstep(54, 69, f)
        edy = (1 - mg.ease_out_cubic(clip01((f - 54) / 15.0))) * 8.0
        if ea > 0.003:
            et = lerp(10.5, 8.0, mg.ease_out_cubic(clip01((f - 54) / 30.0)))
            draw_text(d, 120 - org[0], 504 - org[1] + edy, s["title_en"], "av", 34.0, 5, CREAM, et, opacity=ea * 0.97)
        # city / coordinates
        ca = mg.smoothstep(59, 73, f)
        cdy = (1 - mg.ease_out_cubic(clip01((f - 59) / 14.0))) * 6.0
        if ca > 0.003:
            draw_text(d, 122 - org[0], 552 - org[1] + cdy, s["cityline"], "hira", 19.0, 0, CREAM, 0.6, opacity=ca * 0.87)
        # rule
        rp = mg.ease_out_cubic(clip01((f - 57) / 22.0))
        if rp > 0:
            x0, y = 120 - org[0], 589 - org[1]
            rw = int(round(790 * rp))
            if rw > 0:
                d.rectangle([x0, y, x0 + rw, y + 1], fill=rgb(b.s["accent2"], 0.82))
                d.rectangle([x0 + rw, y - 2, x0 + rw + 3, y + 4], fill=rgb(CREAM, 0.92))
        # real data strip with counts
        for i, (target_s, label) in enumerate(s["stats"]):
            al = mg.smoothstep(64 + i * 3, 74 + i * 3, f)
            if al <= 0.003:
                continue
            x = 120 + i * 190
            lx, ly = x - org[0], 609 - org[1]
            d.line([(lx, ly + 4), (lx + 7, ly + 4)], fill=rgb(s["accent"], 0.88 * al), width=1)
            draw_text(d, x + 13 - org[0], 609 - org[1], label, "av", 10.0, 2, WARM, 1.75, opacity=al * 0.72)
            prog = mg.ease_out_cubic(clip01((f - (65 + i * 3)) / 16.0))
            val = int(round(int(target_s) * prog))
            val_s = f"{val:0{len(target_s)}d}"
            draw_text(d, x - org[0], 627 - org[1], val_s, "av", 35.0, 2, CREAM, 1.0, opacity=al * 0.95)
        ma = mg.smoothstep(76, 89, f)
        if ma > 0.003:
            micro = f"OSM BOUNDARY WAY {s['way']}  ·  {s['stats'][0][0]} FOOTPRINTS  ·  REAL GEOMETRY  ·  ODbL 1.0"
            draw_text(d, 122 - org[0], 680 - org[1], micro, "av", 10.0, 5, WARM, 1.6, opacity=ma * 0.56)
        return layer

    def _outro_title_layer(self, n):
        b = self.b; s = b.s; org = (64, 200)
        layer = Image.new("RGBA", (1060, 700), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        ap = mg.ease_out_cubic(clip01((n - 5) / 28.0))
        if ap > 0:
            x, y = 92 - org[0], 268 - org[1]
            d.rectangle([x, y, x + 3, y + int(round(192 * ap))], fill=rgb(s["bar"], 0.95))
        ka = mg.smoothstep(4, 17, n)
        kdy = (1 - mg.ease_out_cubic(clip01((n - 4) / 14.0))) * 8.0
        if ka > 0.003:
            kick = f"山海之间  ·  {s['chapter']}   /   FILM {s['no']}"
            draw_text(d, 118 - org[0], 234 - org[1] + kdy, kick, "hira", 14.3, 2, s["accent"], 2.2, opacity=ka * 0.94)
        track = lerp(14.0, 8.0, mg.ease_out_cubic(clip01((n - 5) / 48.0)))
        for t in b.tiles_outro:
            i = t["i"]; st = 7 + i * 4
            e = clip01((n - st) / 20.0)
            if e <= 0:
                continue
            x = 112 + i * (196 + track)
            mg.paste_tile_reveal(layer, t["tile"], (x - org[0], 268 - org[1]), (t["iw"], t["ih"]), t["pad"], e,
                                 mg.smoothstep(0, 0.55, e), rise_px=20.0)
        ea = mg.smoothstep(23, 38, n)
        edy = (1 - mg.ease_out_cubic(clip01((n - 23) / 16.0))) * 9.0
        if ea > 0.003:
            et = lerp(10.5, 8.0, mg.ease_out_cubic(clip01((n - 23) / 28.0)))
            draw_text(d, 118 - org[0], 486 - org[1] + edy, s["title_en"], "av", 32.0, 5, s["accent2"], et, opacity=ea * 0.96)
        rp = mg.ease_out_cubic(clip01((n - 27) / 21.0))
        if rp > 0:
            x0, y = 116 - org[0], 541 - org[1]
            rw = int(round(840 * rp))
            if rw > 0:
                d.rectangle([x0, y, x0 + rw, y + 1], fill=rgb(s["accent2"], 0.82))
                d.rectangle([x0 + rw, y - 2, x0 + rw + 3, y + 4], fill=rgb(CREAM, 0.92))
        ca = mg.smoothstep(32, 46, n)
        cdy = (1 - mg.ease_out_cubic(clip01((n - 32) / 15.0))) * 6.0
        if ca > 0.003:
            draw_text(d, 116 - org[0], 561 - org[1] + cdy, s["campus_zh"], "hira", 24.0, 2, CREAM, 0.8, opacity=ca * 0.95)
        city_a = mg.smoothstep(36, 50, n)
        cty_dy = (1 - mg.ease_out_cubic(clip01((n - 36) / 15.0))) * 6.0
        if city_a > 0.003:
            draw_text(d, 116 - org[0], 598 - org[1] + cty_dy, s["city_zh"], "hira", 18.5, 0, CREAM, 0.6, opacity=city_a * 0.82)
        co_a = mg.smoothstep(40, 53, n)
        if co_a > 0.003:
            draw_text(d, 116 - org[0], 630 - org[1], s["coords"], "av", 13.5, 5, GOLD_LIGHT, 2.2, opacity=co_a * 0.86)
        ta = mg.smoothstep(46, 61, n)
        tdy = (1 - mg.ease_out_cubic(clip01((n - 46) / 16.0))) * 8.0
        if ta > 0.003:
            draw_text(d, 116 - org[0], 671 - org[1] + tdy, "一校两城 · 山海相望", "song", 32.0, 1, s["accent2"], 1.8, opacity=ta * 0.96)
        sa = mg.smoothstep(50, 65, n)
        sdy = (1 - mg.ease_out_cubic(clip01((n - 50) / 16.0))) * 6.0
        if sa > 0.003:
            lock = "山海之间   /   BETWEEN MOUNTAIN AND SEA   /   山东大学"
            draw_text(d, 116 - org[0], 720 - org[1] + sdy, lock, "hira", 15.0, 0, WARM, 1.6, opacity=sa * 0.82)
        # billing block, fades in over the final 0.6s before the hold
        crd = mg.smoothstep(61, 75, n)
        if crd > 0.002:
            yl = 782 - org[1]
            d.line([(112 - org[0], yl), (1004 - org[0], yl)], fill=rgb((226, 194, 134), 0.22 * crd), width=1)
            draw_text(d, 112 - org[0], 800 - org[1], s["credit_stats"], "av", 12.4, 2, CREAM, 1.6, opacity=crd * 0.90)
            draw_text(d, 112 - org[0], 824 - org[1], "DATA © OPENSTREETMAP CONTRIBUTORS (ODbL)  ·  MODEL & FILM 2026",
                      "av", 11.4, 5, WARM, 1.55, opacity=crd * 0.74)
            draw_text(d, 112 - org[0], 849 - org[1], s["credit3"], "av", 11.2, 5, WARM, 1.65, opacity=crd * 0.60)
        return layer

    def _composite_text(self, canvas, layer, origin, glow=5.5, gain=0.23, opacity=1.0):
        arr = np.asarray(layer, dtype=np.float32) / 255.0
        a = arr[..., 3].copy() * opacity; p = arr[..., :3] * a[..., None]
        g = gaussian_filter(p, sigma=(glow, glow, 0), mode="nearest") * gain
        mg.composite_p(canvas, {"p": p, "a": a, "g": np.clip(g, 0, 1).astype(np.float32)},
                       1.0, origin=origin, use_glow=1.0)

    # ---------------------------------------------------------------- intro
    def render_intro(self, f):
        b = self.b; s = b.s
        fade = mg.smoothstep(0, 8, f)
        canvas = b.intro_bg.copy()
        if fade < 0.999:
            canvas *= fade; canvas += b.void[None, None, :] * (1.0 - fade)
        mg.composite_p(canvas, b.scaffold, mg.smoothstep(0, 20, f) * 0.96)
        if self.isq:
            mg.composite_p(canvas, b.q_waves, mg.smoothstep(1, 22, f) * 0.92)
            sa = mg.smoothstep(21, 38, f)
            if sa > 0.002:
                mg.composite_p(canvas, b.sail, sa * 0.95, origin=b.sail_origin, use_glow=0.65)
        # map choreography
        c, prog, t = self._map_reveal(f, "intro")
        self._dial_a = mg.smoothstep(30, 46, f)
        self._clock_p = mg.ease_in_out_cubic(clip01((f - 32) / 52.0))
        self._draw_map(canvas, c, prog) if c >= 0 else None
        # markers / axis / ripples
        if self.isj:
            p_axis = mg.ease_in_out_cubic(clip01((f - 42) / 44.0))
            if p_axis > 0.001:
                self._draw_axis_bead(canvas, p_axis)
            self._draw_spring_ripples(canvas, f, mg.smoothstep(48, 68, f))
            alphas = [mg.smoothstep(frac - 0.025, frac + 0.035, p_axis) for frac in self.axis_frac] if p_axis > 0.002 else [0.0] * 4
        else:
            alphas = [mg.smoothstep(63 + i * 4, 74 + i * 4, f) for i in range(len(b.anchor_px))]
        if f >= 42:
            self._draw_markers(canvas, alphas)
        # main layout
        ha = mg.smoothstep(29, 41, f)
        if ha > 0.002:
            mg.composite_p(canvas, b.hud_intro, ha)
        if f >= 31:
            tl = self._intro_title_layer(f)
            self._composite_text(canvas, tl, (64, 220), glow=5.0, gain=0.23)
            # city seal & Qingdao sail counterpart
            seal_a = mg.smoothstep(31, 43, f)
            if seal_a > 0.002:
                mg.composite_p(canvas, b.seal, seal_a, origin=(1014, 282))
        # opening series slate
        if 4 <= f <= 38:
            sa = mg.smoothstep(4, 11, f) * (1.0 - mg.smoothstep(27, 37, f))
            if sa > 0.002:
                sy = int(round(10 * mg.ease_in_cubic(clip01((f - 27) / 10.0))))
                sl = self._slate_layer(f)
                self._composite_text(canvas, sl, (580, 310 - sy), glow=5.0, gain=0.22, opacity=sa)
        # particles + fine grain
        mg.draw_particles(canvas, b.particles, f, 119, strength=1.0, outro=False)
        canvas += b.grain
        # final light dissolve into the first live-action shot
        u = clip01((f - 101) / 18.0)
        if u > 0.0:
            k = (mg.smoothstep(0, 1, u) ** 1.22) * 0.965
            canvas *= 1.0 - k
            canvas += self.light * k
            # soft anamorphic horizon breath on the last few frames
            if f >= 112:
                yy = np.arange(H, dtype=np.float32)[:, None]
                xx = np.arange(W, dtype=np.float32)[None, :]
                cx = 960 if self.isq else 1414
                st = np.exp(-(((yy - 555) / 6.5) ** 2)) * np.exp(-(((xx - cx) / 760.0) ** 2))
                st *= mg.smoothstep(112, 119, f) * 0.35
                canvas += st[..., None] * np.asarray((1.0, 0.95, 0.84), np.float32)[None, None, :]
        return np.clip(canvas, 0, 1)

    # ---------------------------------------------------------------- outro
    def render_outro(self, n):
        b = self.b
        fade = mg.smoothstep(0, 8, n)
        canvas = b.outro_bg.copy()
        if fade < 0.999:
            canvas *= fade; canvas += b.void[None, None, :] * (1.0 - fade)
        mg.composite_p(canvas, b.scaffold, mg.smoothstep(0, 16, n) * 0.96)
        if self.isq:
            mg.composite_p(canvas, b.q_waves, mg.smoothstep(0, 18, n) * 0.92)
            sa = mg.smoothstep(3, 18, n)
            if sa > 0.002:
                mg.composite_p(canvas, b.sail, sa * 0.95, origin=b.sail_origin, use_glow=0.65)
        c, prog, t = self._map_reveal(n, "outro")
        self._dial_a = mg.smoothstep(4, 17, n)
        self._clock_p = mg.ease_in_out_cubic(clip01((n - 6) / 44.0))
        self._draw_map(canvas, c, prog) if c >= 0 else None
        if self.isj:
            p_axis = mg.ease_in_out_cubic(clip01((n - 16) / 34.0))
            if p_axis > 0.001:
                self._draw_axis_bead(canvas, p_axis)
            self._draw_spring_ripples(canvas, n + 16, mg.smoothstep(7, 24, n))
            alphas = [mg.smoothstep(frac - 0.025, frac + 0.035, p_axis) for frac in self.axis_frac] if p_axis > 0.002 else [0.0] * 4
        else:
            alphas = [mg.smoothstep(22 + i * 3, 32 + i * 3, n) for i in range(len(b.anchor_px))]
        if n >= 10:
            self._draw_markers(canvas, alphas)
        ha = mg.smoothstep(2, 14, n)
        if ha > 0.002:
            mg.composite_p(canvas, b.hud_outro, ha)
        tl = self._outro_title_layer(n)
        self._composite_text(canvas, tl, (64, 200), glow=5.5, gain=0.23)
        seal_a = mg.smoothstep(5, 18, n)
        if seal_a > 0.002:
            mg.composite_p(canvas, b.seal, seal_a, origin=(1012, 268))
        mg.draw_particles(canvas, b.particles, n, 89, strength=1.0, outro=True)
        canvas += b.grain
        # settle, then dissolve back into deep ink with a trace of warmth
        fo = mg.smoothstep(80, 89, n)
        if fo > 0:
            k = fo * 0.68
            canvas *= 1.0 - k
            canvas += b.void[None, None, :] * k
            if self.isq:
                ex, ey = 1110.0, 846.0
                col = np.asarray((236, 194, 130), np.float32) / 255.0
            else:
                ex, ey = b.clock_c
                col = np.asarray((220, 162, 98), np.float32) / 255.0
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            ember = np.exp(-(((xx - ex) / 300.0) ** 2 + ((yy - ey) / 200.0) ** 2))
            canvas += ember[..., None] * col[None, None, :] * (0.020 * fo)
            np.clip(canvas, 0, 1, out=canvas)
        return np.clip(canvas, 0, 1)


# ===========================================================================
#  CONTACT SHEET / PARALLEL CLI
# ===========================================================================
CONTACT_ROWS = [
    ("01  —  青岛篇 · 向海而书   /   QINGDAO · A CAMPUS BY THE SEA   —   INTRO", "qingdao", "intro",
     [(12, "COLD OPEN / SEA SLATE"), (24, "SERIES MARK / MAIN TITLE"), (62, "TITLE + RISING BLUEPRINT"), (96, "HERO HOLD / DATA BLUEPRINT")]),
    ("01  —  青岛篇 · 向海而书   /   QINGDAO   —   END CARD", "qingdao", "outro",
     [(8, "DEEP-SEA POSTER ENTRY"), (24, "TITLE / BLUEPRINT REVEAL"), (48, "TAGLINE / KEY LEGEND"), (76, "HERO HOLD — 一校两城 · 山海相望")]),
    ("02  —  济南篇 · 钟鸣泉城   /   JINAN · THE BELL OF JINAN   —   INTRO", "jinan", "intro",
     [(12, "COLD OPEN / BELL SLATE"), (24, "SERIES MARK / MAIN TITLE"), (62, "TITLE + AXIS BLUEPRINT"), (96, "HERO HOLD / CLOCK ALIGNED")]),
    ("02  —  济南篇 · 钟鸣泉城   /   JINAN   —   END CARD", "jinan", "outro",
     [(8, "INK POSTER ENTRY"), (24, "TITLE / RED AXIS REVEAL"), (48, "TAGLINE / SPRING RIPPLES"), (76, "HERO HOLD — 一校两城 · 山海相望")]),
]


def make_contact_sheet():
    cols, tw, th, gap, lx = 4, 560, 315, 18, 40
    cw = lx * 2 + cols * tw + (cols - 1) * gap
    ch = 1668
    im = Image.new("RGB", (cw, ch), (7, 12, 15)); d = ImageDraw.Draw(im)
    # header
    d.rectangle([0, 0, cw, 88], fill=(6, 15, 19))
    d.line([(lx, 88), (cw - lx, 88)], fill=(95, 124, 116), width=1)
    d.line([(lx, 86), (lx + 72, 86)], fill=rgb((214, 173, 108), 0.95), width=3)
    draw_text(d, lx, 20, "BETWEEN MOUNTAIN AND SEA  /  MOTION GRAPHICS CONTACT SHEET", "av", 24.0, 2, CREAM, 3.0, opacity=0.96)
    draw_text(d, lx, 57, "《山海之间 · 山东大学》  —  1920×1080 · 24 FPS · RGB PNG · INTRO 0–119 (5.00 s) + END CARD 990–1079 (3.75 s) · 420 FRAMES",
              "hira", 12.2, 0, WARM, 0.7, opacity=0.86)
    draw_text(d, cw - lx, 23, "SHANDONG UNIVERSITY  /  CAMPUS FILM SERIES  /  2026", "av", 12.2, 2, GOLD_LIGHT, 2.2, "right", 0.88)
    draw_text(d, cw - lx, 53, "GLOBAL FRAME NUMBERS  /  00000–00119  ·  00990–01079", "av", 9.8, 5, WARM, 1.4, "right", 0.62)
    y = 101
    for label, city, phase, items in CONTACT_ROWS:
        draw_text(d, lx, y, label, "hira", 14.2, 2, GOLD_LIGHT, 1.25, opacity=0.92)
        y += 24
        for i, (local, cap) in enumerate(items):
            x = lx + i * (tw + gap)
            gf = local if phase == "intro" else 990 + local
            src = FILM_DIR / city / "graphics_frames" / f"{gf:05d}.png"
            try:
                thumb = Image.open(src).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
                im.paste(thumb, (x, y))
            except Exception:
                d.rectangle([x, y, x + tw, y + th], outline=rgb((190, 70, 60), 0.8), width=2)
                d.text((x + 12, y + 12), "missing " + src.name, fill=rgb((220, 120, 100)))
            d.rectangle([x - 1, y - 1, x + tw, y + th], outline=(34, 59, 58), width=1)
            yy = y + th + 9
            draw_text(d, x, yy, f"{gf:05d}   ·   T+{gf / FPS:05.2f}s", "av", 11.0, 2, CREAM, 1.6, opacity=0.86)
            draw_text(d, x + tw, yy, cap, "hira", 9.7, 0, WARM, 0.8, "right", 0.80)
        y += th + 38 + 26
    draw_text(d, lx, ch - 38, "GENERATED BY film/motion/make_motion.py  ·  REAL OSM CAMPUS GEOMETRY  ·  DETERMINISTIC  ·  DATA © OPENSTREETMAP CONTRIBUTORS (ODbL)  ·  UNOFFICIAL CAMPUS FILMS",
              "av", 9.8, 5, WARM, 1.45, opacity=0.58)
    im.save(CONTACT_PATH, format="JPEG", quality=94, optimize=True, subsampling=0)
    return CONTACT_PATH


_W_ANIMS = {}
_W_OUT = {}


def _render_job(job):
    key, phase, local, gf = job
    an = _W_ANIMS[key]
    arr = an.render_intro(local) if phase == "intro" else an.render_outro(local)
    mg.save_frame(arr, Path(_W_OUT[key]) / f"{gf:05d}.png")
    return key, phase, gf


def _make_city(key, spec):
    city = SduCity(spec)
    return city, SduAnimator(city)


def main(argv=None):
    global _W_ANIMS, _W_OUT
    ap = argparse.ArgumentParser(description="Generate 《山海之间》 Qingdao/Jinan intro + end-card graphics.")
    ap.add_argument("--mode", choices=["all", "qingdao", "jinan", "contact"], default="all")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--still", nargs=3, metavar=("CITY", "PHASE", "LOCAL"), default=None)
    ap.add_argument("--out", default="/tmp/sdu_still.png")
    args = ap.parse_args(argv)
    t0 = time.time()
    specs = load_specs()
    if args.mode == "contact":
        print(f"[contact] {make_contact_sheet()} ({time.time() - t0:.1f}s)", flush=True)
        return 0
    if args.still:
        key, phase, local = args.still[0].lower(), args.still[1].lower(), int(args.still[2])
        if key not in specs or phase not in ("intro", "outro"):
            ap.error("--still CITY(intro|outro) LOCAL, city in {qingdao,jinan}")
        city, an = _make_city(key, specs[key])
        arr = an.render_intro(local) if phase == "intro" else an.render_outro(local)
        mg.save_frame(arr, Path(args.out))
        print(f"[still] {args.out} {key} {phase} {local} — {time.time() - t0:.1f}s", flush=True)
        return 0
    keys = ["qingdao", "jinan"] if args.mode == "all" else [args.mode]
    cities = {}; anims = {}; outdirs = {}
    for k in keys:
        outdirs[k] = str(specs[k]["outdir"])
        Path(outdirs[k]).mkdir(parents=True, exist_ok=True)
        city, an = _make_city(k, specs[k])
        cities[k] = city; anims[k] = an
    jobs = []
    for k in keys:
        jobs += [(k, "intro", f, f) for f in range(120)]
        jobs += [(k, "outro", n, 990 + n) for n in range(90)]
    _W_ANIMS = anims; _W_OUT = outdirs
    t1 = time.time(); done = 0
    use_parallel = args.workers > 1 and len(jobs) > 1 and sys.platform != "win32" and hasattr(os, "fork")
    if use_parallel:
        import multiprocessing as mp
        with ProcessPoolExecutor(max_workers=min(args.workers, 8), mp_context=mp.get_context("fork")) as ex:
            for key, phase, gf in ex.map(_render_job, jobs, chunksize=1):
                done += 1
                if done % 30 == 0 or done == len(jobs):
                    el = time.time() - t1
                    print(f"[render x{args.workers}] {done}/{len(jobs)} frames, {el:.1f}s ({el / done:.2f}s/frame)", flush=True)
    else:
        for job in jobs:
            _render_job(job); done += 1
            if done % 15 == 0 or done == len(jobs):
                el = time.time() - t1
                print(f"[render] {done}/{len(jobs)} frames, {el:.1f}s ({el / done:.2f}s/frame)", flush=True)
    # validate expected files
    for k in keys:
        for f in range(120):
            p = Path(outdirs[k]) / f"{f:05d}.png"
            assert p.exists(), p
            with Image.open(p) as im:
                assert im.size == (W, H) and im.mode == "RGB" and im.format == "PNG", (p, im.size, im.mode)
        for n in range(90):
            p = Path(outdirs[k]) / f"{990 + n:05d}.png"
            assert p.exists(), p
            with Image.open(p) as im:
                assert im.size == (W, H) and im.mode == "RGB" and im.format == "PNG", (p, im.size, im.mode)
    print(f"[verify] {len(jobs)} frames valid (1920x1080 RGB PNG) — {time.time() - t0:.1f}s total", flush=True)
    if args.mode == "all":
        make_contact_sheet()
        print(f"[contact] {CONTACT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
