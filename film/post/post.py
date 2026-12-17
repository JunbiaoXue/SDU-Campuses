#!/usr/bin/env python3
"""post.py -- final post-composite for the two SDU campus films (Qingdao / Jinan).

  SDU 青岛校区「向海而书」 + 济南中心校区「钟鸣泉城」
  1920x1080 @ 24 fps, 1080 frames = 45.0 s each.

  frames   0- 119 : motion/ graphics_frames/{frame:05d}.png (full-screen intro, direct)
  frames 120- 989 : film/{city}/renders/{frame:05d}.png (1920x960 2:1) -> city grade ->
                    60px letterbox HUD bars -> per-shot bilingual title animation
  frames 990-1079 : graphics_frames/{frame:05d}.png (end card, direct)
  Soft boundary dissolves at 119->120 and 989->990; exposure breath at inner cuts.
  (Three-frame-fade-style transitions, no speed ramps, no cross-scene wipes.)

Usage:
  python3 post.py --render --workers 4 --strict     # both films -> composed/00000..01079.jpg
  python3 post.py --render --city qingdao            # one film only
  python3 post.py --check
  python3 post.py --preview                         # 40 curated lookbook samples / city
  python3 post.py --preview 168,360,915             # selected frames -> post_preview/
  python3 post.py --contact                         # post_contact_qingdao/jinan.jpg
"""
from __future__ import annotations

import argparse
import glob
import math
import multiprocessing as mp
import os
import sys
import time
import traceback
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageEnhance

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import post_utils_sdu as U  # noqa: E402

FILM = HERE.parent
TL, ALL_SHOTS = U.ensure_loaded()
PREVIEW_OUT = HERE / "post_preview"

JPEG_QUALITY = 95
DEFAULT_WORKERS = 4

INTRO_W = {118: 0.08, 119: 0.32, 120: 0.68, 121: 0.92}
OUTRO_W = {988: 0.08, 989: 0.32, 990: 0.68, 991: 0.92}
INTRO_KEYS = frozenset(INTRO_W)
OUTRO_KEYS = frozenset(OUTRO_W)
#: (brightness factor, warm screen blend) for exposure breath, d = frame - cut in -2..2
BREATH = {
    -2: (0.978, 0.000),
    -1: (0.947, 0.030),
    0: (0.905, 0.070),
    1: (0.957, 0.040),
    2: (0.985, 0.000),
}


def city_dir(city):
    return FILM / city


def renders_dir(city):
    return city_dir(city) / "renders"


def graphics_dir(city):
    return city_dir(city) / "graphics_frames"


def composed_dir(city):
    return city_dir(city) / "composed"


def previews_dir(city):
    return city_dir(city) / "preview"


def shots_of(city):
    return ALL_SHOTS[city]


def shot_lookup(city):
    return {f: s for s in shots_of(city) for f in range(s.start, s.end + 1)}


LOOKUPS = {c: shot_lookup(c) for c in U.CITIES}
CUTS = sorted({s.start for s in ALL_SHOTS["qingdao"]} - {120})
# both films share identical shot boundaries
assert [s.start for s in ALL_SHOTS["jinan"]] == [s.start for s in ALL_SHOTS["qingdao"]]


def frame_tag(city, frame):
    if frame < 120:
        return "intro"
    if frame >= 990:
        return "endcard"
    return LOOKUPS[city][frame].key


def plain_deps(frame):
    if frame < 120 or frame >= 990:
        return {("gfx", frame)}
    return {("rnd", frame)}


def boundary_info(frame):
    if frame in INTRO_KEYS:
        a = frame if frame <= 119 else 119
        b = frame if frame >= 120 else 120
        return ("intro", INTRO_W[frame], a, b)
    if frame in OUTRO_KEYS:
        a = frame if frame <= 989 else 989
        b = frame if frame >= 990 else 990
        return ("outro", OUTRO_W[frame], a, b)
    return None


def deps_for(frame):
    bi = boundary_info(frame)
    if bi is None:
        return plain_deps(frame)
    _, _, a, b = bi
    return plain_deps(a) | plain_deps(b)


def breath_for(frame):
    for c in CUTS:
        d = frame - c
        if -2 <= d <= 2:
            return BREATH[d]
    return None


# ---------------------------------------------------------------------------
# City compositor
# ---------------------------------------------------------------------------
class CityCompositor:
    def __init__(self, city, mode):
        self.city = city
        self.mode = mode                          # 'render' | 'preview'
        self.cfg = U.CITY_CFG[city]
        self.shots = shots_of(city)
        self.lookup = LOOKUPS[city]
        self.look = U.Look(city)
        self.blocks = {s.key: U.build_subtitle_block(self.cfg, s, TL) for s in self.shots}
        self.scrims = {}
        for s in self.shots:
            if s.layout not in self.scrims:
                self.scrims[s.layout] = U.build_scrim(s.layout, self.cfg["ink"])
        self.top, self.bot, self.ticks, self.tick_x, self.tick_y = U.build_hud_bars(city, TL, self.cfg, self.shots)

        # warm screen tile for exposure breath / boundary glow
        warm = (255, 235, 203) if city == "qingdao" else (255, 226, 184)
        self.warm_screen = Image.new("RGB", (U.W, U.H), warm)

        self._preview_cache = {}
        self._gfx_cache = {}
        if mode == "preview":
            self._warm_previews()

    # ---- sources -----------------------------------------------------------
    def _warm_previews(self):
        for s in self.shots:
            for i in range(3):
                p = previews_dir(self.city) / f"{s.key}_{i}.jpg"
                if p.is_file():
                    im = Image.open(p).convert("RGB").resize((U.FW, U.FH), Image.Resampling.LANCZOS)
                    self._preview_cache[(s.key, i)] = im

    def _mock_plate(self, shot, frame):
        lf = frame - shot.start
        pos = lf / max(1, shot.end - shot.start)
        i = 0 if pos < 0.25 else (1 if pos < 0.75 else 2)
        im = self._preview_cache.get((shot.key, i)) or self._preview_cache.get((shot.key, 1))
        if im is None:
            im = Image.new("RGB", (U.FW, U.FH), (60, 80, 90))
        return im.copy()

    def plate(self, frame):
        shot = self.lookup[frame]
        if self.mode == "preview":
            p = renders_dir(self.city) / f"{frame:05d}.png"
            if p.is_file():
                im = Image.open(p); im.load()
                if im.size == (U.FW, U.FH):
                    return im.convert("RGB")
            return self._mock_plate(shot, frame)
        p = renders_dir(self.city) / f"{frame:05d}.png"
        im = Image.open(p); im.load()
        if im.size != (U.FW, U.FH):
            raise ValueError(f"render {self.city}/{p.name}: expected {U.FW}x{U.FH}, got {im.size[0]}x{im.size[1]}")
        return im.convert("RGB")

    def graphics_image(self, frame):
        p = graphics_dir(self.city) / f"{frame:05d}.png"
        if p.is_file():
            im = Image.open(p); im.load()
            if im.size == (U.W, U.H):
                return im.convert("RGB")
            if self.mode == "preview":
                return im.convert("RGB").resize((U.W, U.H), Image.Resampling.LANCZOS)
            raise ValueError(f"graphics {self.city}/{p.name}: expected {U.W}x{U.H}, got {im.size[0]}x{im.size[1]}")
        if self.mode == "preview":
            im = self._gfx_cache.get(frame)
            if im is None:
                im = U.make_placeholder_graphics(self.city, frame, TL, self.cfg)
                self._gfx_cache[frame] = im
            return im.copy()
        raise FileNotFoundError(f"graphics frame missing: {p}")

    # ---- 3D frame -----------------------------------------------------------
    def compose_3d(self, frame):
        shot = self.lookup[frame]
        im = self.look.grade(self.plate(frame), shot.key)

        br = breath_for(frame)
        if br is not None:
            factor, amp = br
            if abs(factor - 1.0) > 1e-4:
                im = ImageEnhance.Brightness(im).enhance(factor)
            if amp > 0:
                im = Image.blend(im, ImageChops.screen(im, self.warm_screen), amp)

        arr = self.look.add_grain(np.asarray(im, dtype=np.uint8), frame)
        canvas = np.empty((U.H, U.W, 3), dtype=np.uint8)
        canvas[:U.TOP] = self.top
        canvas[U.BOTTOM:] = self.bot
        canvas[U.TOP:U.BOTTOM] = arr
        rgba = Image.fromarray(canvas, "RGB").convert("RGBA")
        rgba.alpha_composite(self.ticks[shot.idx], (self.tick_x, self.tick_y))

        p = U.presence_at(shot, frame)
        if p > 0.001:
            scr, sx, sy = self.scrims[shot.layout]
            rgba.alpha_composite(U.scale_alpha(scr, p), (sx, sy + U.TOP))
            blk, bx, by = self.blocks[shot.key]
            rgba.alpha_composite(U.scale_alpha(blk, p), (bx, by + U.slide_at(shot, frame)))
        return rgba.convert("RGB")

    def compose_plain(self, frame):
        if frame < 120 or frame >= 990:
            return self.graphics_image(frame)
        return self.compose_3d(frame)

    def compose(self, frame):
        bi = boundary_info(frame)
        if bi is None:
            return self.compose_plain(frame)
        _, w, a, b = bi
        A = self.compose_plain(a)
        B = self.compose_plain(b)
        out = Image.blend(A, B, w)
        amp = math.sin(math.pi * w) * 0.12
        if amp > 0.001:
            out = Image.blend(out, ImageChops.screen(out, self.warm_screen), amp)
        return out


# ---------------------------------------------------------------------------
# Worker
# ---------------------------------------------------------------------------
_COMP = {}


def _worker(task):
    city, frame, out_path, force = task
    if not force and os.path.exists(out_path) and os.path.getsize(out_path) > 4096:
        return (city, frame, "skip", "")
    t0 = time.time()
    try:
        path = Path(out_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        im = _COMP[city].compose(frame)
        tmp = path.with_name(f".{path.stem}.{os.getpid()}.tmp")
        im.save(tmp, "JPEG", quality=JPEG_QUALITY, subsampling=0, optimize=False, dpi=(72, 72))
        os.replace(tmp, path)
        return (city, frame, "done", f"{time.time() - t0:.2f}")
    except Exception:
        return (city, frame, "error", traceback.format_exc())


# ---------------------------------------------------------------------------
# preflight / check
# ---------------------------------------------------------------------------
def missing_inputs(cities, frames):
    miss = {c: {"rnd": set(), "gfx": set()} for c in cities}
    bad_frames = {c: set() for c in cities}
    for c in cities:
        for f in frames:
            for kind, n in deps_for(f):
                if kind == "rnd":
                    if not (renders_dir(c) / f"{n:05d}.png").is_file():
                        miss[c]["rnd"].add(n); bad_frames[c].add(f)
                else:
                    if not (graphics_dir(c) / f"{n:05d}.png").is_file():
                        miss[c]["gfx"].add(n); bad_frames[c].add(f)
    return miss, bad_frames


def _print_missing(miss):
    for c in miss:
        r = sorted(miss[c]["rnd"]); g = sorted(miss[c]["gfx"])
        if r:
            print(f"  [MISSING] {c} renders ({len(r)}): {U.format_ranges(r[:80])}{' …' if len(r) > 80 else ''}  -> {renders_dir(c)}")
        if g:
            print(f"  [MISSING] {c} graphics ({len(g)}): {U.format_ranges(g[:80])}{' …' if len(g) > 80 else ''}  -> {graphics_dir(c)}")


def run_check():
    fonts_missing = U.check_fonts()
    print("=" * 78)
    print("SDU campus films | post-composite input / output readiness")
    print("=" * 78)
    print(f"  work dir : {HERE}")
    print(f"  fonts    : {'OK' if not fonts_missing else 'MISSING ' + ', '.join(fonts_missing)}")
    ok = not fonts_missing
    for c in U.CITIES:
        film = TL["films"][c]
        mr = [f for f in range(120, 990) if not (renders_dir(c) / f"{f:05d}.png").is_file()]
        mg = [f for f in list(range(0, 120)) + list(range(990, 1080)) if not (graphics_dir(c) / f"{f:05d}.png").is_file()]
        have_c = sum(1 for f in range(1080) if (composed_dir(c) / f"{f:05d}.jpg").is_file())
        print(f"  {c:8s} {film['title_zh']} / {film['title_en']}")
        print(f"    renders : {870 - len(mr)}/870 present (120–989)" + ("" if not mr else f" | missing {len(mr)}: {U.format_ranges(mr)}"))
        print(f"    graphics: {210 - len(mg)}/210 present (0–119, 990–1079)" + ("" if not mg else f" | missing {len(mg)}: {U.format_ranges(mg)}"))
        print(f"    composed: {have_c}/1080 present in {composed_dir(c)}")
        ok = ok and not mr and not mg
    nprev = len(list(PREVIEW_OUT.glob("*.jpg")))
    contact = [HERE / f"post_contact_{c}.jpg" for c in U.CITIES]
    print(f"  post_preview : {nprev} jpg; contact={'yes' if all(p.is_file() for p in contact) else 'no'}")
    print("-" * 78)
    print("  READY for --render" if ok else "  NOT READY — inputs still missing (see above)")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# contact sheet
# ---------------------------------------------------------------------------
def find_sample(city, frame):
    p = composed_dir(city) / f"{frame:05d}.jpg"
    if p.is_file():
        return p, "final"
    for pat, kind in ((f"render_{city}_{frame:05d}_*.jpg", "render"), (f"preview_{city}_{frame:05d}_*.jpg", "preview")):
        hits = sorted(glob.glob(str(PREVIEW_OUT / pat)))
        if hits:
            return Path(hits[0]), kind
    return None, None


def build_contact(city):
    cfg = U.CITY_CFG[city]
    film = TL["films"][city]
    accent = tuple(cfg["accent"]); accent2 = tuple(cfg["accent2"])
    cream = (242, 233, 216)
    margin, gap, tw, th, cap_h, row_gap = 32, 16, 452, 254, 32, 16
    top0, header_h, rows, footer_h = 22, 96, 4, 56
    ch = top0 + header_h + rows * (th + cap_h + row_gap) + footer_h

    yy = np.linspace(0, 1, ch, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, U.W, dtype=np.float32)[None, :]
    bg = np.empty((ch, U.W, 3), dtype=np.float32)
    bg[..., 0] = cfg["ink"][0] + 4 + 6 * yy
    bg[..., 1] = cfg["ink"][1] + 4 + 9 * yy
    bg[..., 2] = cfg["ink"][2] + 5 + 8 * yy
    bg += np.exp(-((xx / 0.6) ** 2 + (yy / 0.30) ** 2))[..., None] * np.array([8, 8, 5], dtype=np.float32)
    bg += np.random.default_rng(13 if city == "qingdao" else 17).normal(0, 0.8, (ch, U.W, 1)).astype(np.float32)
    canv = Image.fromarray(np.clip(bg + 0.5, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(canv)
    d.rectangle([18, 18, U.W - 19, ch - 19], outline=tuple(int(v * 0.45) for v in accent), width=1)

    t1 = U.render_tracked(f"{film['title_zh']}  ·  {film['campus_zh']}  ·  后期合成样帧",
                          (*U.F_SONG_BLACK, 36), (*U.F_HIRA_W6, 24), 1.8,
                          cfg["title_top"], cfg["title_bottom"], 1.0)
    canv.paste(t1, (margin, top0 + 2), t1)
    sub = U.render_tracked(f"{film['title_en']}  ·  SDU CAMPUS FILM  ·  POST-COMPOSITE LOOKBOOK",
                           (*U.F_AV_DEMI, 12), (*U.F_HIRA_W3, 12), 2.8, accent, alpha=0.95)
    canv.paste(sub, (margin + 2, top0 + 61), sub)
    right = U.render_tracked("1920 × 1080  ·  24 FPS  ·  45.00 s  ·  1080 FRAMES",
                             (*U.F_AV_MED, 12), (*U.F_HIRA_W3, 12), 2.0, (178, 170, 153), alpha=0.85)
    canv.paste(right, (U.W - margin - right.size[0], top0 + 47), right)
    d.line([(margin, top0 + header_h - 13), (U.W - margin, top0 + header_h - 13)],
           fill=tuple(int(v * 0.42) for v in accent), width=1)

    grid_top = top0 + header_h
    missing = []
    shot_label_frames = {168, 255, 360, 465, 555, 645, 735, 825, 915}
    for i, (frame, caption) in enumerate(U.CONTACT_PLAN[:16]):
        if frame in shot_label_frames:
            s = LOOKUPS[city].get(frame)
            if s is not None:
                caption = f"{s.n} · {s.label_zh} / {s.label_en}"
        col, row = i % 4, i // 4
        x = margin + col * (tw + gap)
        y = grid_top + row * (th + cap_h + row_gap)
        src, kind = find_sample(city, frame)
        if src is None:
            missing.append(frame)
            tile = Image.new("RGB", (tw, th), (20, 28, 32))
        else:
            tile = Image.open(src).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        canv.paste(tile, (x, y))
        d.rectangle([x, y, x + tw - 1, y + th - 1], outline=tuple(int(v * 0.34) for v in accent), width=1)
        cap_l = U.render_tracked(caption, (*U.F_AV_DEMI, 14), (*U.F_HIRA_W3, 15), 0.8, cream, alpha=0.94)
        canv.paste(cap_l, (x + 2, y + th + 6), cap_l)
        fr = U.render_tracked(f"F {frame:05d}", (*U.F_AV_MED, 12), (*U.F_HIRA_W3, 12), 1.8, accent, alpha=0.9)
        canv.paste(fr, (x + tw - fr.size[0] - 2, y + th + 10), fr)
        if kind is not None:
            if kind == "preview" and (frame < 120 or frame >= 990) and (graphics_dir(city) / f"{frame:05d}.png").is_file():
                label, col = "GFX", accent2
            elif kind == "render" and (frame < 120 or frame >= 990):
                label, col = "GFX", accent2
            elif kind == "final":
                label, col = "FINAL", accent2
            elif kind == "render":
                label, col = "REAL", accent2
            else:
                label, col = "MOCK", (165, 158, 140)
            chip = U.render_tracked(label, (*U.F_AV_DEMI, 9), (*U.F_AV_DEMI, 9), 1.5, col, alpha=0.9)
            canv.paste(chip, (x + 2, y + 4), chip)

    footer = ("FINAL = composed 成片帧（优先）；REAL = 真实 renders 样张；MOCK = --preview 占位素材；"
              "GFX = graphics_frames 成片（片头/片尾原样读取；缺帧时 --preview 用占位）。"
              "字幕文案取自 common/timeline.json。")
    foot = U.render_tracked(footer, (*U.F_AV_REG, 12), (*U.F_HIRA_W3, 12), 0.3, (154, 151, 138), alpha=0.82)
    canv.paste(foot, (margin, ch - footer_h + 17), foot)

    out = HERE / f"post_contact_{city}.jpg"
    tmp = out.with_name(f".post_contact_{city}.tmp")
    canv.save(tmp, "JPEG", quality=93, subsampling=0, optimize=True)
    os.replace(tmp, out)
    print(f"contact sheet -> {out}  ({canv.size[0]}x{canv.size[1]})")
    if missing:
        print(f"  WARNING: missing sample frames for {city}: {U.format_ranges(missing)}")
        return 1, canv
    return 0, canv


# ---------------------------------------------------------------------------
# run
# ---------------------------------------------------------------------------
def run(args):
    if args.city == "both":
        cities = list(U.CITIES)
    else:
        cities = [args.city]

    if args.render and args.preview is not None:
        print("error: use either --render or --preview, not both", file=sys.stderr); return 2
    if args.preview is not None:
        mode = "preview"
    elif args.render:
        mode = "render"
    elif args.frames is not None:
        mode = "preview"
    else:
        print("error: give --render, --preview [FRAMES], --frames FRAMES, --check or --contact", file=sys.stderr)
        return 2

    if args.preview is not None and args.frames is not None and args.preview != "reps":
        print("error: use either --preview FRAMES or --frames FRAMES, not both", file=sys.stderr); return 2
    if args.preview is not None:
        spec = args.frames if (args.frames is not None and args.preview == "reps") else args.preview
    else:
        spec = args.frames
    if spec is None:
        frames = list(range(U.TOTAL)) if mode == "render" else list(U.PREVIEW_REPS)
    else:
        try:
            frames = U.parse_frame_spec(spec, U.TOTAL, U.PREVIEW_REPS)
        except Exception as e:
            print(f"error: bad frame selection {spec!r}: {e}", file=sys.stderr); return 2
    if not frames:
        print("error: no frames selected", file=sys.stderr); return 2

    # output plan
    multi = len(cities) > 1
    if args.out_dir:
        base = Path(args.out_dir).expanduser().resolve()
        out_dirs = {c: (base / c if multi else base) for c in cities}
        named = False; prefix = ""
    elif mode == "render" and args.frames is None:
        out_dirs = {c: composed_dir(c) for c in cities}
        named = False; prefix = ""
    else:
        out_dirs = {c: PREVIEW_OUT for c in cities}
        named = True; prefix = "preview" if mode == "preview" else "render"

    def out_path(c, f):
        if named:
            return out_dirs[c] / f"{prefix}_{c}_{f:05d}_{frame_tag(c, f)}.jpg"
        return out_dirs[c] / f"{f:05d}.jpg"

    workers = max(1, min(8, int(args.workers)))
    print("=" * 78)
    print(f"SDU post-composite | mode={mode} | cities={','.join(cities)} | frames={len(frames)}"
          f"{' (' + U.format_ranges(frames) + ')' if len(frames) <= 30 else ''}")
    for c in cities:
        print(f"  {c:8s} -> {out_dirs[c]}  ({'named ' + prefix + '_xxxxx.jpg' if named else 'xxxxx.jpg'})")
    print(f"  quality: JPEG q{JPEG_QUALITY}, 4:4:4 (subsampling=0), {U.W}x{U.H} | workers={workers} | force={bool(args.force)}")
    print("=" * 78)

    fm = U.check_fonts()
    if fm:
        print("error: required system fonts missing:\n  " + "\n  ".join(fm), file=sys.stderr); return 2

    preflight_missing = False
    full_run = (mode == "render" and args.frames is None)
    if mode == "render":
        miss, bad_frames = missing_inputs(cities, frames)
        any_missing = any(miss[c]["rnd"] or miss[c]["gfx"] for c in cities)
        if any_missing:
            preflight_missing = True
            print("Missing input frames:")
            _print_missing(miss)
            if args.strict:
                print("--strict: aborting before any work.", file=sys.stderr); return 2
            for c in cities:
                bad = bad_frames[c]
                print(f"  {c}: {len(frames) - len(bad)} composable, {len(bad)} left for a later run")
            # per-city filtered frame list
            frames_by_city = {c: [f for f in frames if f not in bad_frames[c]] for c in cities}
            if not any(frames_by_city.values()):
                print("Nothing composable yet — aborting.", file=sys.stderr); return 2
        else:
            frames_by_city = {c: list(frames) for c in cities}
        for c in cities:
            out_dirs[c].mkdir(parents=True, exist_ok=True)
    else:
        for c in cities:
            out_dirs[c].mkdir(parents=True, exist_ok=True)
        frames_by_city = {c: list(frames) for c in cities}

    tasks = []
    preskip = 0
    for c in cities:
        for f in frames_by_city[c]:
            op = out_path(c, f)
            if not args.force and op.is_file() and op.stat().st_size > 4096:
                preskip += 1
                continue
            tasks.append((c, f, str(op), bool(args.force)))
    if preskip:
        print(f"skipping {preskip} frame(s) already present (use --force to overwrite)")

    t0 = time.time()
    errors = []
    done = skipped = 0
    if tasks:
        print("building static assets (grade LUTs, blocks, scrims, bars)…", flush=True)
        tb = time.time()
        global _COMP
        _COMP = {c: CityCompositor(c, mode) for c in cities}
        print(f"  assets ready in {time.time() - tb:.2f}s", flush=True)
        nw = min(workers, max(1, len(tasks)))
        if nw == 1:
            gen = (_worker(t) for t in tasks); pool = None
        else:
            try:
                ctx = mp.get_context("fork")
            except ValueError:
                ctx = mp.get_context()
            if ctx.get_start_method() == "fork":
                pool = ctx.Pool(processes=nw)
            else:
                pool = ctx.Pool(processes=nw, initializer=_spawn_init, initargs=(mode, [c for c in cities]))
            gen = pool.imap_unordered(_worker, tasks, chunksize=4)
        total = len(tasks)
        last = time.time()
        try:
            for k, (city, frame, status, info) in enumerate(gen, 1):
                if status == "done":
                    done += 1
                elif status == "skip":
                    skipped += 1
                else:
                    errors.append((city, frame, info))
                    print(f"\n[ERROR] {city} frame {frame}: {info.strip().splitlines()[-1] if info.strip() else 'error'}")
                now = time.time()
                if k == total or k % 40 == 0 or (now - last) > 15:
                    el = now - t0
                    rate = (done + skipped) / max(el, 1e-6)
                    eta = (total - k) / max(rate, 1e-6)
                    print(f"  [{k:4d}/{total}] done={done} skip={skipped} err={len(errors)} | {rate:5.1f} f/s | eta {int(eta // 60)}:{int(eta % 60):02d}", flush=True)
                    last = now
        finally:
            if pool is not None:
                pool.close(); pool.join()
    else:
        print("all requested frames already present — nothing to do")

    elapsed = time.time() - t0
    print("-" * 78)
    print(f"finished in {elapsed:.1f}s: composed={done}, skipped={skipped}, pre-skipped={preskip}, errors={len(errors)}")
    for c in cities:
        print(f"output[{c}]: {out_dirs[c]}")
    if errors:
        print("errors on frames: " + ", ".join(f"{c}:{f}" for c, f, _ in errors[:30]))
        return 1
    if mode == "render" and preflight_missing:
        if full_run:
            print("NOTE: inputs are still missing — rerun --render once renders/graphics are complete.")
        else:
            print("NOTE: some requested frames could not be composed (missing inputs listed above).")
        return 2
    if full_run:
        incomplete = {}
        for c in cities:
            mr = [f for f in range(U.TOTAL) if not (composed_dir(c) / f"{f:05d}.jpg").is_file()]
            if mr:
                incomplete[c] = mr
        if incomplete:
            print("NOTE: composed output incomplete: " + "; ".join(f"{c} {len(v)} missing" for c, v in incomplete.items()))
            return 2
    return 0


def _spawn_init(mode, cities):
    global _COMP
    _COMP = {c: CityCompositor(c, mode) for c in cities}


def make_parser():
    p = argparse.ArgumentParser(
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="SDU campuses film post-composite (Qingdao · A Campus by the Sea / Jinan · The Bell of Jinan).",
        epilog="""
examples:
  python3 post.py --render --workers 4 --strict      both films -> film/{city}/composed/xxxxx.jpg
  python3 post.py --render --city qingdao           one film only
  python3 post.py --check                           readiness (exit 0 when all inputs complete)
  python3 post.py --preview                         curated lookbook samples -> post_preview/
  python3 post.py --preview 168,360,915             selected frames (both cities by default)
  python3 post.py --city jinan --preview 645        one city
  python3 post.py --contact                         post_contact_qingdao/jinan.jpg
""")
    p.add_argument("--render", action="store_true", help="final mode: renders + graphics -> composed")
    p.add_argument("--preview", nargs="?", const="reps", default=None, metavar="FRAMES",
                   help="look-dev/preview mode; uses real renders when present, else clips previews; placeholder graphics")
    p.add_argument("--frames", metavar="FRAMES", help="frame list: 168,360,915 or ranges 120-200; 'all' / 'reps'")
    p.add_argument("--city", choices=["both", "qingdao", "jinan"], default="both", help="which film(s) (default both)")
    p.add_argument("--out-dir", metavar="DIR", help="override output directory")
    p.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help=f"worker processes (default {DEFAULT_WORKERS}, max 8)")
    p.add_argument("--force", action="store_true", help="overwrite existing outputs")
    p.add_argument("--strict", action="store_true", help="--render: abort before work if any input is missing")
    p.add_argument("--check", action="store_true", help="print readiness report and exit")
    p.add_argument("--contact", action="store_true", help="build post_contact_qingdao/jinan.jpg and exit")
    return p


def main(argv=None):
    args = make_parser().parse_args(argv)
    if args.check and args.contact:
        print("error: --check and --contact are separate commands", file=sys.stderr); return 2
    if args.check:
        if args.render or args.preview is not None or args.frames:
            print("error: --check cannot be combined with rendering options", file=sys.stderr); return 2
        return run_check()
    if args.contact:
        if args.render or args.preview is not None or args.frames:
            print("error: --contact cannot be combined with rendering options", file=sys.stderr); return 2
        cities = list(U.CITIES) if args.city == "both" else [args.city]
        rc = 0
        canvases = {}
        for c in cities:
            r, cv = build_contact(c); rc = rc or r; canvases[c] = cv
        if len(canvases) == 2:
            comb = Image.new("RGB", (U.W, canvases["qingdao"].size[1] * 2))
            comb.paste(canvases["qingdao"], (0, 0)); comb.paste(canvases["jinan"], (0, canvases["qingdao"].size[1]))
            out = HERE / "post_contact_both.jpg"
            tmp = out.with_name(".post_contact_both.tmp")
            comb.save(tmp, "JPEG", quality=92, subsampling=0, optimize=True); os.replace(tmp, out)
            print(f"combined contact -> {out} ({comb.size[0]}x{comb.size[1]})")
        return rc
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
