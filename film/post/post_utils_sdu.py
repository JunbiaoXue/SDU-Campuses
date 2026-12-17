"""post_utils_sdu.py -- shared post-composite helpers for the two SDU films.

  SDU · 青岛校区「向海而书」 / 济南中心校区「钟鸣泉城」
  1920x1080, 24 fps, 1080 frames = 45.0 s each.
  Frames 0-119 + 990-1079: motion-graphics full-screen frames (read directly)
  Frames 120-989: 1920x960 EEVEE 2:1 plates inside 60px letterbox bars
                  with per-shot bilingual subtitles and city-specific grade.

Standalone (numpy + Pillow only).  Independent from the SJTU post scripts.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
FILM = HERE.parent                    # .../SDU_Campuses/film
TIMELINE_PATH = FILM / "common" / "timeline.json"

W, H = 1920, 1080
FW, FH = 1920, 960
TOP, BOTTOM = 60, 1020
FPS = 24
TOTAL = 1080
INTRO_END = 120
END_START = 990
CITIES = ("qingdao", "jinan")

FONT_FILES = {
    "songti": "/System/Library/Fonts/Supplemental/Songti.ttc",
    "hiragino": "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "avenir": "/System/Library/Fonts/Avenir Next.ttc",
}
F_SONG_BLACK = ("songti", 0)
F_HIRA_W3 = ("hiragino", 0)
F_HIRA_W6 = ("hiragino", 2)
F_AV_REG = ("avenir", 7)
F_AV_MED = ("avenir", 5)
F_AV_DEMI = ("avenir", 2)


def check_fonts():
    return [p for p in FONT_FILES.values() if not Path(p).is_file()]


@lru_cache(maxsize=None)
def get_font(family, index, size):
    return ImageFont.truetype(FONT_FILES[family], int(size), index=int(index))


# ---------------------------------------------------------------------------
# Palette & per-city treatment config
# ---------------------------------------------------------------------------
CITY_CFG = {
    "qingdao": dict(
        key="qingdao",
        ink=(3, 15, 22),
        bar_top_top=(4, 14, 22), bar_top_bot=(9, 29, 37),
        bar_bot_top=(8, 27, 35), bar_bot_bot=(3, 10, 16),
        accent=(236, 204, 148), accent2=(126, 207, 211),
        title_top=(255, 250, 238), title_bottom=(237, 218, 184),
        en=(234, 226, 210), shadow=(2, 10, 15),
        sub_en=(232, 224, 207),
    ),
    "jinan": dict(
        key="jinan",
        ink=(14, 10, 9),
        bar_top_top=(16, 12, 10), bar_top_bot=(38, 29, 23),
        bar_bot_top=(34, 26, 21), bar_bot_bot=(12, 8, 7),
        accent=(222, 171, 118), accent2=(192, 80, 68),
        title_top=(255, 246, 228), title_bottom=(235, 208, 171),
        en=(236, 224, 204), shadow=(11, 8, 7),
        sub_en=(236, 224, 203),
    ),
}


def load_timeline():
    with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@dataclass(frozen=True)
class Shot:
    city: str
    n: str
    key: str
    start: int
    end: int
    caption_zh: str
    caption_en: str
    label_zh: str
    label_en: str
    layout: str
    title_size: int
    in_delay: int
    in_dur: int
    out_dur: int
    out_margin: int
    idx: int


def build_shots(tl, city):
    out = []
    for i, s in enumerate(tl["films"][city]["shots"]):
        layout = "top_left" if i == 0 else ("center" if i == len(tl["films"][city]["shots"]) - 1 else "bottom_left")
        feature = layout in ("top_left", "center")
        out.append(Shot(
            city=city, n=str(s["n"]), key=s["key"], start=int(s["start"]), end=int(s["end"]),
            caption_zh=s["caption_zh"], caption_en=s["caption_en"],
            label_zh=s.get("label_zh", ""), label_en=s.get("label_en", s.get("label_en", "")),
            layout=layout,
            title_size=82 if layout == "center" else (76 if layout == "top_left" else 68),
            in_delay=12 if feature else 10,
            in_dur=18 if feature else 14,
            out_dur=16 if feature else 12,
            out_margin=12 if feature else 10,
            idx=i,
        ))
    return tuple(out)


def make_shot_index(shots):
    lookup = {}
    for s in shots:
        for f in range(s.start, s.end + 1):
            lookup[f] = s
    return lookup


ALL_SHOTS = {}
ALL_TL = None


def ensure_loaded():
    global ALL_TL, ALL_SHOTS
    if ALL_TL is None:
        ALL_TL = load_timeline()
        for c in CITIES:
            ALL_SHOTS[c] = build_shots(ALL_TL, c)
    return ALL_TL, ALL_SHOTS


# ---------------------------------------------------------------------------
# title animation timing
# ---------------------------------------------------------------------------
def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def smoothstep(x):
    x = clamp01(x)
    return x * x * (3.0 - 2.0 * x)


def ease_out_cubic(x):
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3


def _tparams(shot):
    a0 = shot.start + shot.in_delay
    a1 = a0 + shot.in_dur
    b1 = shot.end + 1 - shot.out_margin
    b0 = b1 - shot.out_dur
    return a0, a1, b0, b1


def presence_at(shot, frame):
    a0, a1, b0, b1 = _tparams(shot)
    if frame < a0 or frame >= b1:
        return 0.0
    if frame < a1:
        return smoothstep((frame - a0 + 1) / shot.in_dur)
    if frame < b0:
        return 1.0
    return smoothstep((b1 - frame) / shot.out_dur)


def slide_at(shot, frame, slide_in=14, slide_out=5):
    a0, a1, b0, b1 = _tparams(shot)
    if frame < a0 or frame >= b1:
        return 0
    if frame < a1:
        e = (frame - a0 + 1) / shot.in_dur
        return int(round(slide_in * (1.0 - ease_out_cubic(e))))
    if frame >= b0:
        e = 1.0 - (b1 - frame) / shot.out_dur
        return -int(round(slide_out * smoothstep(e)))
    return 0


# ---------------------------------------------------------------------------
# Text rendering (PIL, tracked, alpha/gradient, soft shadow)
# ---------------------------------------------------------------------------
_EXTRA_LATIN = set("·−×°")


def _is_latin(ch):
    return ord(ch) < 128 or ch in _EXTRA_LATIN


def _pick_font(ch, latin_spec, cjk_spec):
    fam, idx, size = (latin_spec if (_is_latin(ch) and latin_spec) else (cjk_spec or latin_spec))
    return get_font(fam, idx, size)


def line_width(text, latin_spec, cjk_spec, tracking):
    if not text:
        return 0.0
    total = 0.0
    for ch in text:
        f = _pick_font(ch, latin_spec, cjk_spec)
        total += f.getlength(ch) + tracking
    return total - tracking


def render_tracked(text, latin_spec, cjk_spec, tracking, top_color, bottom_color=None, alpha=1.0):
    if bottom_color is None:
        bottom_color = top_color
    if not text:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    specs = {latin_spec or cjk_spec, cjk_spec or latin_spec}
    asc = max(get_font(*s).getmetrics()[0] for s in specs)
    desc = max(get_font(*s).getmetrics()[1] for s in specs)
    pad = 4
    total_w = line_width(text, latin_spec, cjk_spec, tracking)
    cw = int(math.ceil(total_w)) + 2 * pad
    chh = int(asc + desc) + 2 * pad
    baseline = pad + asc
    mask = Image.new("L", (cw, chh), 0)
    d = ImageDraw.Draw(mask)
    x = float(pad)
    for ch in text:
        f = _pick_font(ch, latin_spec, cjk_spec)
        if ch != " ":
            d.text((x, baseline), ch, font=f, fill=255, anchor="ls")
        x += f.getlength(ch) + tracking
    bbox = mask.getbbox()
    if bbox is None:
        return Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    l = max(0, bbox[0] - 1); t = max(0, bbox[1] - 1)
    r = min(cw, bbox[2] + 1); b = min(chh, bbox[3] + 1)
    mask = mask.crop((l, t, r, b))
    w, h = mask.size
    m = np.asarray(mask, dtype=np.float32) / 255.0
    m = np.clip(m * alpha, 0.0, 1.0)
    g = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    tc = np.asarray(top_color, dtype=np.float32)[None, None, :]
    bc = np.asarray(bottom_color, dtype=np.float32)[None, None, :]
    rgb = tc * (1.0 - g) + bc * g
    out = np.empty((h, w, 4), dtype=np.uint8)
    out[..., :3] = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(m * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def scale_alpha(layer, k):
    if k >= 0.999:
        return layer
    a = layer.getchannel("A").point(lambda v: int(v * max(0.0, k) + 0.5))
    out = layer.copy()
    out.putalpha(a)
    return out


def _solid_rgba(w, h, color, alpha=1.0):
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    arr[..., 3] = int(round(255 * max(0.0, min(1.0, alpha))))
    return Image.fromarray(arr, "RGBA")


def _vbar(w, h, top_color, bottom_color, alpha=0.95):
    """Thin vertical accent bar with gradient; optionally thicker at bottom."""
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    tc = np.asarray(top_color, dtype=np.float32)[None, None, :]
    bc = np.asarray(bottom_color, dtype=np.float32)[None, None, :]
    rgb = tc * (1.0 - t) + bc * t
    arr = np.zeros((h, w, 4), dtype=np.uint8)
    arr[..., :3] = np.clip(np.broadcast_to(rgb, (h, w, 3)) + 0.5, 0, 255).astype(np.uint8)
    arr[..., 3] = int(round(255 * alpha))
    return Image.fromarray(arr, "RGBA")


def _hairline(w, h, color, a_left=220, a_right=0):
    arr = np.zeros((h, w, 4), dtype=np.float32)
    al = np.linspace(a_left, a_right, w, dtype=np.float32) / 255.0
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    arr[..., 3] = np.clip(np.tile(al[None, :], (h, 1)), 0, 1)
    out = np.empty((h, w, 4), dtype=np.uint8)
    out[..., :3] = arr[..., :3].astype(np.uint8)
    out[..., 3] = np.clip(arr[..., 3] * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


# ---------------------------------------------------------------------------
# Subtitle block (alignments: bottom_left / top_left / center)
# ---------------------------------------------------------------------------
def build_subtitle_block(cfg, shot, tl):
    accent = tuple(cfg["accent"])
    accent2 = tuple(cfg["accent2"])
    title_top = tuple(cfg["title_top"])
    title_bottom = tuple(cfg["title_bottom"])
    shadow_rgb = tuple(cfg["shadow"])

    eyebrow = render_tracked(f"{shot.n}  /  {shot.label_en}", (*F_AV_DEMI, 17), (*F_HIRA_W6, 17), 3.9,
                             accent, accent, 1.0)
    title = render_tracked(shot.caption_zh, (*F_SONG_BLACK, shot.title_size), (*F_SONG_BLACK, shot.title_size),
                           1.8 if shot.title_size <= 70 else 2.6, title_top, title_bottom, 1.0)
    en = render_tracked(shot.caption_en.upper(), (*F_AV_MED, 19), (*F_HIRA_W3, 18), 2.3,
                        cfg["en"], cfg["en"], 0.90)

    if shot.layout == "center":
        # center-aligned finale: add hairline + series signature (slogan feel)
        gap_rule = 15
        rule = _hairline(96, 2, accent, a_left=40, a_right=40)
        # symmetric alpha for centered rule: rebuild solid centre
        arr = np.zeros((2, 96, 4), dtype=np.float32)
        x = np.linspace(-1.0, 1.0, 96, dtype=np.float32)
        fa = (1.0 - np.abs(x) ** 1.8)
        arr[..., 0], arr[..., 1], arr[..., 2] = accent
        arr[..., 3] = np.clip(fa * 0.82, 0, 1)
        rule = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")
        series = render_tracked(
            f"{tl['series']['title_zh']}  ·  {tl['series']['title_en']}",
            (*F_AV_MED, 14), (*F_HIRA_W6, 14), 3.2, accent, accent, 0.92)
        items = [(eyebrow, 8), (title, 10), (en, gap_rule), (rule, 12), (series, 0)]
        bar = True
        bar_gap = 26
    elif shot.layout == "top_left":
        items = [(eyebrow, 8), (title, 10), (en, 0)]
        bar = True
        bar_gap = 26
    else:
        items = [(eyebrow, 8), (title, 10), (en, 0)]
        bar = True
        bar_gap = 26

    content_w = max(im.size[0] for im, _ in items)
    content_h = sum(im.size[1] + g for im, g in items)
    bar_w = 2 if bar else 0
    inner_w = content_w + (bar_w + bar_gap if bar else 0)

    PL = PR = 46
    PT = 28
    PB = 58
    Lw, Lh = inner_w + PL + PR, content_h + PT + PB
    content = Image.new("RGBA", (Lw, Lh), (0, 0, 0, 0))
    if bar:
        vbar = _vbar(bar_w, content_h, accent, accent2, 0.94)
        content.alpha_composite(vbar, (PL, PT))
    y = PT
    for lay, gap in items:
        if shot.layout == "center":
            x = PL + bar_w + bar_gap + (content_w - lay.size[0]) // 2
        else:
            x = PL + (bar_w + bar_gap if bar else 0)
        content.alpha_composite(lay, (x, y))
        y += lay.size[1] + gap

    alpha_im = content.getchannel("A")
    soft = np.asarray(alpha_im.filter(ImageFilter.GaussianBlur(8.5)), dtype=np.float32) / 255.0
    tight = np.asarray(alpha_im.filter(ImageFilter.GaussianBlur(2.0)), dtype=np.float32) / 255.0
    sh = np.zeros_like(soft)
    sh[3:, :] += soft[:-3, :] * 0.58
    sh[1:, :] += tight[:-1, :] * 0.42
    np.clip(sh, 0.0, 0.85, out=sh)
    shadow = np.zeros((Lh, Lw, 4), dtype=np.uint8)
    shadow[..., 0], shadow[..., 1], shadow[..., 2] = shadow_rgb
    shadow[..., 3] = np.clip(sh * 255.0 + 0.5, 0, 255).astype(np.uint8)
    full = Image.alpha_composite(Image.fromarray(shadow, "RGBA"), content)
    bbox = full.getchannel("A").getbbox()
    if bbox is None:
        return full, 0, 0
    crop = full.crop(bbox)

    if shot.layout == "bottom_left":
        left, bottom = 110, 968
        top = bottom - content_h
        x0 = left - PL + bbox[0]
        y0 = top - PT + bbox[1]
    elif shot.layout == "top_left":
        left, top = 110, 104
        x0 = left - PL + bbox[0]
        y0 = top - PT + bbox[1]
    else:  # center
        cx, bottom = W // 2, 958
        top = bottom - content_h
        start_x = cx - inner_w // 2
        x0 = start_x - PL + bbox[0]
        y0 = top - PT + bbox[1]
    return crop, int(x0), int(y0)


# ---------------------------------------------------------------------------
# Scrims
# ---------------------------------------------------------------------------
def build_scrim(layout, ink, version=0):
    if layout == "bottom_left":
        x0, x1, y0, y1 = 0, W, 480, FH
        yy = (np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5)
        xx = (np.arange(x0, x1, dtype=np.float32)[None, :] + 0.5)
        v = np.clip((yy - 0.535 * FH) / (FH - 0.535 * FH), 0.0, 1.0)
        av = (v * v * (3.0 - 2.0 * v)) ** 1.10 * 0.86
        w = np.clip((0.84 * W - xx) / (0.84 * W), 0.0, 1.0)
        hw = 0.58 + 0.42 * (w * w * (3.0 - 2.0 * w))
        a = av * hw
        color = ink
    elif layout == "top_left":
        x0, x1, y0, y1 = 0, int(0.76 * W), 0, int(0.68 * FH)
        yy = (np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5) / FH
        xx = (np.arange(x0, x1, dtype=np.float32)[None, :] + 0.5) / W
        ax = np.clip((0.74 - xx) / 0.74, 0.0, 1.0)
        ay = np.clip((0.66 - yy) / 0.66, 0.0, 1.0)
        a = 0.70 * (ax ** 1.35) * (ay ** 1.2)
        color = ink
    elif layout == "center":
        x0, x1, y0, y1 = 0, W, int(0.44 * FH), FH
        yy = (np.arange(y0, y1, dtype=np.float32)[:, None] + 0.5) / FH
        xx = (np.arange(0, W, dtype=np.float32)[None, :] + 0.5) / W
        v = np.clip((yy - 0.495) / (1.0 - 0.495), 0.0, 1.0)
        av = (v * v * (3.0 - 2.0 * v)) ** 1.08 * 0.90
        cx = np.exp(-((xx - 0.5) / 0.46) ** 2).astype(np.float32)
        a = av * (0.78 + 0.22 * cx)
        x0, x1 = 0, W
        color = ink
    else:
        raise ValueError(layout)
    a = np.clip(a, 0.0, 1.0).astype(np.float32)
    ys, xs = np.nonzero(a > 0.003)
    cy0 = max(0, int(ys.min()) + y0 - 2); cy1 = min(FH, int(ys.max()) + y0 + 3)
    cx0 = max(0, int(xs.min()) + x0 - 2); cx1 = min(W, int(xs.max()) + x0 + 3)
    arr = np.zeros((cy1 - cy0, cx1 - cx0, 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = color
    sub = a[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0]
    arr[..., 3] = np.clip(sub * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA"), cx0, cy0


# ---------------------------------------------------------------------------
# Letterbox bars + persistent HUD
# ---------------------------------------------------------------------------
def _vgrad_strip(top_col, bot_col, seed):
    h = 60
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    top = np.asarray(top_col, dtype=np.float32)[None, None, :]
    bot = np.asarray(bot_col, dtype=np.float32)[None, None, :]
    strip = (top * (1.0 - t) + bot * t).copy()
    strip = np.broadcast_to(strip, (h, W, 3)).copy()
    xr = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
    strip[..., 0] += xr * 0.7
    strip[..., 2] -= xr * 0.35
    rng = np.random.default_rng(seed)
    strip += rng.normal(0.0, 0.85, (h, W, 1)).astype(np.float32)
    return np.clip(strip + 0.5, 0, 255).astype(np.uint8)


def _paste_layer_rgb(strip, layer, x, y):
    if layer.mode != "RGBA":
        layer = layer.convert("RGBA")
    lw, lh = layer.size
    x = int(round(x)); y = int(round(y))
    sx0, sy0 = max(0, x), max(0, y)
    sx1, sy1 = min(strip.shape[1], x + lw), min(strip.shape[0], y + lh)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    sub = np.asarray(layer.crop((sx0 - x, sy0 - y, sx1 - x, sy1 - y)), dtype=np.float32) / 255.0
    dst = strip[sy0:sy1, sx0:sx1].astype(np.float32)
    a = sub[..., 3:4]
    out = dst * (1.0 - a) + sub[..., :3] * 255.0 * a
    strip[sy0:sy1, sx0:sx1] = np.clip(out + 0.5, 0, 255).astype(np.uint8)


def _put_center_v(strip, layer, x, center_y):
    _paste_layer_rgb(strip, layer, x, int(round(center_y - layer.size[1] / 2.0)))


def build_hud_bars(city, tl, cfg, shot_list):
    top = _vgrad_strip(cfg["bar_top_top"], cfg["bar_top_bot"], 101)
    bot = _vgrad_strip(cfg["bar_bot_top"], cfg["bar_bot_bot"], 202)
    accent = tuple(cfg["accent"])
    accent2 = tuple(cfg["accent2"])
    cream = (240, 231, 214)
    # hairline on frame edge
    for arr, row in ((top, 59), (bot, 0)):
        line = arr[row].astype(np.float32) * 0.58 + np.asarray(accent, dtype=np.float32) * 0.42
        arr[row] = np.clip(line + 0.5, 0, 255).astype(np.uint8)

    film = tl["films"][city]
    series = tl["series"]
    padl = 64
    # ---- top-left: SHANDONG UNIVERSITY · 山东大学 --------------------------
    t_left1 = render_tracked("SHANDONG UNIVERSITY", (*F_AV_MED, 12), (*F_HIRA_W3, 12), 3.0, cream, cream, 0.74)
    _put_center_v(top, t_left1, padl, 30)
    x = padl + t_left1.size[0] + 14
    _paste_layer_rgb(top, _solid_rgba(1, 12, accent, 0.45), x, 24)
    x += 15
    t_left2 = render_tracked("山东大学", (*F_HIRA_W6, 12), (*F_HIRA_W6, 12), 2.2, cream, cream, 0.74)
    _put_center_v(top, t_left2, x, 30)

    # ---- top-right: series signature --------------------------------------
    t_right = render_tracked(f"{series['title_zh']}  /  {series['title_en']}",
                             (*F_AV_MED, 12), (*F_HIRA_W6, 12), 2.8, cream, cream, 0.68)
    _put_center_v(top, t_right, W - padl - t_right.size[0], 30)

    # ---- bottom-left: film title + EN -------------------------------------
    bz = render_tracked(film["title_zh"], (*F_SONG_BLACK, 24), (*F_SONG_BLACK, 24), 2.4,
                        cfg["title_top"], cfg["title_bottom"], 1.0)
    _put_center_v(bot, bz, padl, 30)
    x = padl + bz.size[0] + 16
    _paste_layer_rgb(bot, _solid_rgba(1, 20, accent, 0.52), x, 20)
    x += 16
    ben = render_tracked(film["title_en"], (*F_AV_MED, 12), (*F_HIRA_W3, 12), 3.2, accent, accent, 0.88)
    _put_center_v(bot, ben, x, 30)

    # ---- bottom-right: city + coords --------------------------------------
    br = render_tracked(f"{film['city_zh']}    {film['coords']}",
                        (*F_AV_MED, 12), (*F_HIRA_W3, 12), 1.9, cream, cream, 0.68)
    _put_center_v(bot, br, W - padl - br.size[0], 30)

    # ---- progress ticks (9 shots) -----------------------------------------
    nshots = len(shot_list)
    slot, tw, th, th_on = 24, 15, 2, 27
    total_w = nshots * slot + 12
    tick_layers = []
    for active in range(nshots):
        arr = np.zeros((10, total_w, 4), dtype=np.uint8)
        for i in range(nshots):
            cx = 6 + i * slot + slot // 2
            w_ = th_on if i == active else tw
            x0 = cx - w_ // 2; x1 = x0 + w_
            if i == active:
                col, al = accent, 238
            elif i < active:
                col, al = cream, 118
            else:
                col, al = cream, 42
            arr[3:3 + th, x0:x1, 0] = col[0]; arr[3:3 + th, x0:x1, 1] = col[1]; arr[3:3 + th, x0:x1, 2] = col[2]
            arr[3:3 + th, x0:x1, 3] = al
        tick_layers.append(Image.fromarray(arr, "RGBA"))
    tick_x = (W - total_w) // 2
    tick_y = BOTTOM + 25
    return top, bot, tick_layers, tick_x, tick_y


# ---------------------------------------------------------------------------
# Film look (city-specific)
# ---------------------------------------------------------------------------
def _sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class Look:
    def __init__(self, city, grain_seed=20261218, grain_std=1.5, grain_tiles=12):
        self.city = city
        x = np.arange(256, dtype=np.float32) / 255.0
        if city == "qingdao":
            c = 0.15
            xc = np.clip(x + c * (x - 0.5) * (1.0 - (2.0 * x - 1.0) ** 2), 0.0, 1.0)
            hi = _sstep(0.57, 0.95, xc)
            sh = 1.0 - _sstep(0.10, 0.48, xc)
            r = (xc + hi * 0.004 - sh * 0.005) * 1.006
            g = (xc + hi * 0.014 + sh * 0.001) * 1.004
            b = (xc + hi * 0.026 + sh * 0.016) * 1.018
            self.sat = 1.11
            self.bloom_amt = 0.30
            self.bloom_blur = 5.2
            self.vig_k, self.vig_p = 0.135, 2.1
            self.grain_std = grain_std
        else:
            c = 0.16
            xc = np.clip(x + c * (x - 0.5) * (1.0 - (2.0 * x - 1.0) ** 2), 0.0, 1.0)
            hi = _sstep(0.58, 0.95, xc)
            sh = 1.0 - _sstep(0.10, 0.48, xc)
            r = (xc + hi * 0.026 - sh * 0.004) * 1.016
            g = (xc + hi * 0.011 + sh * 0.002) * 1.002
            b = (xc - hi * 0.011 + sh * 0.009) * 0.979
            self.sat = 1.075
            self.bloom_amt = 0.30
            self.bloom_blur = 5.4
            self.vig_k, self.vig_p = 0.155, 2.1
            self.grain_std = grain_std
        lut = []
        for ch in (r, g, b):
            lut.extend(np.clip(ch * 255.0 + 0.5, 0, 255).astype(np.uint8).tolist())
        self.lut = lut
        bl = np.clip((x - 0.61) / (0.83 - 0.61), 0.0, 1.0) ** 1.25
        self.bloom_lut = np.clip(bl * 255.0 + 0.5, 0, 255).astype(np.uint8).tolist()

        yy, xx = np.mgrid[0:FH, 0:FW].astype(np.float32)
        dx = (xx / (FW - 1) - 0.5) * 2.0
        dy = (yy / (FH - 1) - 0.5) * 2.0
        rr = np.sqrt(dx * dx + dy * dy) / math.sqrt(2.0)
        vig = np.clip((1.0 - self.vig_k * rr ** self.vig_p) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        self.vig_rgb = Image.fromarray(vig, "L").convert("RGB")

        rng = np.random.default_rng(grain_seed)
        self.grain = [rng.normal(0.0, self.grain_std, (FH, FW)).astype(np.int16)
                      for _ in range(grain_tiles)]

        # Wenyuan Grove (Jinan shot 06): lifted, gently warmed forest floor + canopy light
        self.wenyuan_shots = {"j06_wenyuan"}
        self._wenyuan_prep()

    def _wenyuan_prep(self):
        x = np.arange(256, dtype=np.float32) / 255.0
        # gamma lift: shadows/mids +~30%, highlights unchanged (no bleach)
        base = np.clip((x ** 0.86) * 1.105, 0.0, 1.0)
        r = np.clip(base * 1.045, 0, 1)
        g = np.clip(base * 1.012, 0, 1)
        b = np.clip(base * 0.93, 0, 1)
        self.wenyuan_lut = np.clip(np.concatenate([r, g, b]) * 255.0 + 0.5, 0, 255).astype(np.uint8).tolist()

        yy, xx = np.mgrid[0:FH, 0:FW].astype(np.float32)
        xn = xx / (FW - 1); yn = yy / (FH - 1)
        # warm canopy glow, upper centre-right, broad and soft
        g1 = np.exp(-0.5 * (((xn - 0.58) / 0.34) ** 2 + ((yn - 0.25) / 0.30) ** 2))
        g2 = np.exp(-0.5 * (((xn - 0.30) / 0.30) ** 2 + ((yn - 0.72) / 0.32) ** 2)) * 0.35
        g = np.clip(g1 + g2, 0.0, 1.0) * 0.17
        rgb = np.stack([g * 255.0 * 1.0, g * 255.0 * 0.83, g * 255.0 * 0.56], axis=-1)
        self.wenyuan_glow = Image.fromarray(np.clip(rgb + 0.5, 0, 255).astype(np.uint8), "RGB")

    def grade(self, im, shot_key=None):
        im = im.point(self.lut)
        gray = im.convert("L").convert("RGB")
        im = Image.blend(gray, im, self.sat)
        l = im.convert("L")
        hl = l.point(self.bloom_lut)
        bs = ImageChops.multiply(im, Image.merge("RGB", (hl, hl, hl)))
        bs = bs.resize((FW // 4, FH // 4), Image.Resampling.BILINEAR)
        bs = bs.filter(ImageFilter.GaussianBlur(self.bloom_blur))
        bs = bs.resize((FW, FH), Image.Resampling.BILINEAR)
        im = Image.blend(im, ImageChops.screen(im, bs), self.bloom_amt)
        im = ImageChops.multiply(im, self.vig_rgb)
        if self.city == "jinan" and shot_key in self.wenyuan_shots:
            im = im.point(self.wenyuan_lut)
            im = ImageChops.screen(im, self.wenyuan_glow)
        return im

    def add_grain(self, frame_arr, frame):
        tile = self.grain[frame % len(self.grain)]
        x = frame_arr.astype(np.int16)
        x += tile[..., None]
        np.clip(x, 0, 255, out=x)
        return x.astype(np.uint8)


# ---------------------------------------------------------------------------
# Preview-only helpers / placeholders
# ---------------------------------------------------------------------------
def make_placeholder_graphics(city, frame, tl, cfg):
    """Clearly labelled stand-in when graphics_frames/{frame}.png is not there yet."""
    film = tl["films"][city]
    intro = frame < 120
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    bg = np.empty((H, W, 3), dtype=np.float32)
    ink = cfg["ink"]
    acc = cfg["accent"]
    bg[..., 0] = ink[0] + 8 * yy + 3 * (1 - xx)
    bg[..., 1] = ink[1] + 10 * yy + 3 * (1 - xx)
    bg[..., 2] = ink[2] + 11 * yy + 2 * (1 - xx)
    g = np.exp(-(((xx - 0.5) / 0.44) ** 2 + ((yy - 0.45) / 0.40) ** 2))
    bg += g[..., None] * np.array([13.0, 16.0, 15.0], dtype=np.float32)
    # faint technical rings
    r = np.sqrt((xx - 0.5) ** 2 + (yy - 0.48) ** 2)
    rings = ((r * 105.0) % 1.0 > 0.972).astype(np.float32)
    bg += rings[..., None] * np.asarray(acc, dtype=np.float32) / 255.0 * 8.0
    im = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    kick = render_tracked("OPENING SEQUENCE  ·  MOTION GRAPHICS PLACEHOLDER" if intro else
                          "END CARD  ·  MOTION GRAPHICS PLACEHOLDER",
                          (*F_AV_DEMI, 19), (*F_HIRA_W6, 18), 3.3, acc, acc, 0.95)
    title = render_tracked(film["title_zh"], (*F_SONG_BLACK, 108), (*F_SONG_BLACK, 108), 6.0,
                           cfg["title_top"], cfg["title_bottom"], 1.0)
    en = render_tracked(film["title_en"], (*F_AV_MED, 27), (*F_HIRA_W3, 27), 6.0, acc, acc, 0.92)
    sub = render_tracked(f"{film['campus_zh']}  ·  {film['city_zh']}", (*F_HIRA_W3, 20), (*F_HIRA_W3, 20),
                         2.0, (226, 216, 198), alpha=0.8)
    note = render_tracked(f"占位预览 PLACEHOLDER · graphics_frames/{frame:05d}.png 尚未生成（最终由 motion-graphics 提供）",
                          (*F_AV_REG, 14), (*F_HIRA_W3, 14), 1.0, (160, 154, 140), alpha=0.8)
    cx = W // 2
    y = 360
    for lay, dy in ((kick, 0), (title, 44), (en, 44 + title.size[1] + 22),
                    (sub, 44 + title.size[1] + 22 + en.size[1] + 28)):
        im.alpha_composite(lay, (cx - lay.size[0] // 2, y + dy))
    im.alpha_composite(note, (cx - note.size[0] // 2, H - 104))
    return im.convert("RGB")


def format_ranges(nums):
    nums = sorted(set(int(n) for n in nums))
    if not nums:
        return ""
    out = []
    a = b = nums[0]
    for n in nums[1:]:
        if n == b + 1:
            b = n
        else:
            out.append(f"{a}" if a == b else f"{a}–{b}")
            a = b = n
    out.append(f"{a}" if a == b else f"{a}–{b}")
    return ", ".join(out)


def parse_frame_spec(spec, total=TOTAL, reps=None):
    s = spec.strip().lower()
    if s in ("all", "*"):
        return list(range(total))
    if s in ("reps", "preview", "default"):
        return list(reps if reps is not None else PREVIEW_REPS)
    out = set()
    for part in spec.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a, b = int(a), int(b)
            if a > b:
                raise ValueError(f"bad range: {part}")
            out.update(range(a, b + 1))
        else:
            out.add(int(part))
    bad = [n for n in out if n < 0 or n >= total]
    if bad:
        raise ValueError(f"frames out of range 0..{total - 1}: {format_ranges(bad)}")
    return sorted(out)


#: curated preview frames -- identical shot boundaries for both campuses
PREVIEW_REPS = (
    60,
    # 9 shots: fade-in sample / full-mid / fade-out sample
    140, 168, 190,
    226, 255, 284,
    316, 360, 404,
    436, 465, 494,
    526, 555, 584,
    616, 645, 674,
    706, 735, 764,
    796, 825, 854,
    890, 915, 970,
    # boundaries + cuts + end card
    119, 120, 210, 300, 420, 510, 600, 690, 780, 870, 990, 1035, 1079,
)

#: (frame, caption) for the 4x4 contact sheet -- 9 shots + opening/cut/fade/end
CONTACT_PLAN = (
    (60, "OPENING  ·  graphics_frames/00060"),
    (168, "01 · 序 / PROLOGUE"),
    (255, "02 · 西门 / WEST GATE"),
    (360, "03 · 图书馆 / LIBRARY"),
    (465, "04 · 博物馆 / MUSEUM"),
    (555, "05 · 综合体育馆 / GYMNASIUM"),
    (645, "06 · 会文广场 / HUIWEN SQUARE"),
    (735, "07 · 红瓦院落 / COURTYARDS"),
    (825, "08 · 凤凰居 / RESIDENCES"),
    (915, "09 · 终章 / FINALE"),
    (210, "CUT · breath  01→02"),
    (284, "FADE-OUT · 02  f0284"),
    (600, "CUT · breath  05→06"),
    (420, "CUT · breath  03→04"),
    (1035, "END CARD  ·  local 0045"),
    (1079, "END CARD  ·  final frame"),
)
