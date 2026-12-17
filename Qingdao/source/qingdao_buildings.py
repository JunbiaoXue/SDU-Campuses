"""Procedural OSM-footprint buildings for the Qingdao campus (runs inside Blender)."""
import math, random, bpy
from qingdao_common import (MB, ensure_ccw, sarea, centroid, inset_poly, offset_poly, pip, seg_dist,
                          min_area_rect, rect_pts, rot2, add_text)


class EF:
    """Edge-frame helper: t along edge, off along outward normal, z up."""
    __slots__ = ('A', 'B', 'L', 'dx', 'dy', 'nx', 'ny')

    def __init__(self, A, B):
        self.A = A; self.B = B
        self.dx = B[0] - A[0]; self.dy = B[1] - A[1]
        self.L = math.hypot(self.dx, self.dy) or 1e-6
        self.nx = self.dy / self.L; self.ny = -self.dx / self.L

    def P(self, t, off, z):
        return (self.A[0] + self.dx / self.L * t + self.nx * off,
                self.A[1] + self.dy / self.L * t + self.ny * off, z)

    def quad(self, mb, t0, t1, z0, z1, off, mat):
        mb.face([self.P(t0, off, z0), self.P(t1, off, z0), self.P(t1, off, z1), self.P(t0, off, z1)], mat)


def clearance(x, y, poly):
    return min(seg_dist(x, y, poly[i][0], poly[i][1], poly[(i + 1) % len(poly)][0], poly[(i + 1) % len(poly)][1])
               for i in range(len(poly)))


def interior_points(poly, n=3, sep=4.0):
    cx, cy = centroid(poly)
    if not pip(cx, cy, poly):
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        cands = [(sum(xs) / len(xs), sum(ys) / len(ys))]
    else:
        cands = [(cx, cy)]
    xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    nx = max(2, min(16, int((x1 - x0) / 3.0))); ny = max(2, min(16, int((y1 - y0) / 3.0)))
    for i in range(nx):
        for j in range(ny):
            x = x0 + (i + 0.5) / nx * (x1 - x0); y = y0 + (j + 0.5) / ny * (y1 - y0)
            if pip(x, y, poly):
                cands.append((x, y))
    scored = sorted([(clearance(x, y, poly), x, y) for x, y in cands if pip(x, y, poly)], reverse=True)
    out = []
    for c, x, y in scored:
        if c < 0.7: break
        if all(math.hypot(x - ox, y - oy) >= sep for _, ox, oy in out):
            out.append((c, x, y))
            if len(out) >= n: break
    return out


STYLES = {
    'academic_a': dict(wall='石材_米白', band='石材_白', glass='玻璃_蓝灰', frame='窗框_铝', win='ribbon'),
    'academic_b': dict(wall='石材_浅灰', band='石材_白', glass='玻璃_蓝灰', frame='窗框_深灰', win='ribbon'),
    'academic_c': dict(wall='墙_米黄', band='石材_白', glass='玻璃_蓝灰', frame='窗框_白', win='punched'),
    'research_a': dict(wall='石材_白', band='白色金属', glass='玻璃_蓝灰', frame='窗框_深灰', win='curtain'),
    'research_b': dict(wall='石材_浅灰', band='白色金属', glass='玻璃_蓝灰', frame='窗框_铝', win='ribbon'),
    'dorm_a': dict(wall='砖_暖', band='窗框_白', glass='玻璃_蓝灰', frame='窗框_白', win='dorm'),
    'dorm_b': dict(wall='墙_米黄', band='窗框_白', glass='玻璃_蓝灰', frame='窗框_白', win='dorm'),
    'dorm_c': dict(wall='砖_米', band='石材_白', glass='玻璃_蓝灰', frame='窗框_白', win='dorm'),
    'dining': dict(wall='石材_暖灰', band='石材_白', glass='玻璃_蓝灰', frame='窗框_深灰', win='curtain'),
    'service': dict(wall='石材_浅灰', band='石材_白', glass='玻璃_蓝灰', frame='窗框_铝', win='punched'),
    'admin': dict(wall='石材_浅灰', band='石材_白', glass='玻璃_蓝灰', frame='窗框_铝', win='ribbon'),
    'culture': dict(wall='石材_米白', band='石材_白', glass='玻璃_蓝灰', frame='窗框_铝', win='curtain'),
    'library': dict(wall='石材_白', band='石材_白', glass='玻璃_蓝灰', frame='窗框_铝', win='curtain'),
    'shaw': dict(wall='石材_白', band='石材_白', glass='玻璃_蓝灰', frame='窗框_铝', win='curtain'),
    'zhixin_wing': dict(wall='石材_白', band='白色金属', glass='玻璃_蓝灰', frame='窗框_铝', win='curtain'),
    'zhixin_base': dict(wall='石材_白', band='石材_白', glass='玻璃_蓝灰', frame='窗框_铝', win='ribbon'),
    'sportshall': dict(wall='石材_浅灰', band='白色金属', glass='玻璃_蓝灰', frame='窗框_深灰', win='ribbon'),
}


def pick_style(b):
    cat = b['category']; i = b['id']
    if cat == 'academic':
        k = ('academic_a', 'academic_b', 'academic_c')[i % 3]
    elif cat == 'research':
        k = ('research_a', 'research_b')[i % 2]
    elif cat == 'dorm':
        k = ('dorm_a', 'dorm_b', 'dorm_c')[i % 3]
    elif cat in STYLES:
        k = cat
    else:
        k = 'service'
    return dict(STYLES[k])

# ============================================================================ Qingdao-specific styles
QSTYLES = {
    'college_a': dict(wall='石材_米白清', band='白色金属', glass='玻璃_青', frame='窗框_铝', win='curtain'),
    'college_b': dict(wall='浅灰_墙', band='白色金属', glass='玻璃_蓝幕', frame='窗框_深灰', win='curtain'),
    'college_c': dict(wall='石材_馆白', band='石材_线脚', glass='玻璃_青', frame='窗框_铝', win='ribbon'),
    'college_d': dict(wall='暖灰_墙', band='白色金属', glass='玻璃_蓝幕', frame='窗框_深灰', win='curtain'),
    'lab': dict(wall='石材_馆白', band='石材_线脚', glass='玻璃_青', frame='窗框_铝', win='ribbon'),
    'college_mix': dict(wall='米白_墙', band='白色金属', glass='玻璃_青', frame='窗框_深灰', win='ribbon'),
    'huiwen': dict(wall='石材_馆暖', band='石材_线脚', glass='玻璃_蓝幕', frame='窗框_铝', win='ribbon', fins=True),
    'dorm_red_a': dict(wall='暖灰_墙', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_白', win='dorm', pitched=True),
    'dorm_red_b': dict(wall='米白_墙', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_白', win='dorm', pitched=True),
    'dorm_red_c': dict(wall='陶土_墙', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_白', win='dorm', pitched=True),
    'expert': dict(wall='石材_馆暖', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_白', win='ribbon', pitched=True),
    'north_res': dict(wall='暖灰_墙', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_白', win='dorm', pitched=True),
    'dining': dict(wall='石材_暖灰', band='石材_线脚', glass='玻璃_蓝幕', frame='窗框_深灰', win='curtain'),
    'univ_a': dict(wall='石材_馆暖', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_铝', win='ribbon'),
    'univ_b': dict(wall='浅灰_墙', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_铝', win='ribbon'),
    'univ_c': dict(wall='米白_墙', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_铝', win='punched'),
    'sportshall': dict(wall='石材_馆白', band='白色金属', glass='玻璃_青', frame='窗框_深灰', win='ribbon'),
    'innovation': dict(wall='石材_馆白', band='白色金属', glass='玻璃_蓝幕', frame='窗框_深灰', win='curtain'),
    'museum': dict(wall='博物馆白', band='石材_线脚', glass='玻璃_深蓝', frame='窗框_深灰', win='curtain'),
    'library': dict(wall='石材_馆白', band='石材_线脚', glass='玻璃_蓝灰', frame='窗框_铝', win='curtain'),
}


def add_vertical_fins(mb, ef, z0, z1, spacing=2.2, depth=0.38, width=0.16, mat='石材_线脚'):
    """Projecting stone fins along an edge (used on Huiwen teaching blocks)."""
    n = max(2, int(round(ef.L / spacing)))
    for k in range(n + 1):
        t = 0.35 + (ef.L - 0.7) * k / n
        ef.quad(mb, t - width / 2, t + width / 2, z0, z1, depth, mat)
        mb.face([ef.P(t - width / 2, 0.0, z1), ef.P(t - width / 2, depth, z1), ef.P(t + width / 2, depth, z1), ef.P(t + width / 2, 0.0, z1)], mat)
        mb.face([ef.P(t - width / 2, 0.0, z0), ef.P(t + width / 2, 0.0, z0), ef.P(t + width / 2, depth, z0), ef.P(t - width / 2, depth, z0)], mat)
        mb.face([ef.P(t - width / 2, 0.0, z0), ef.P(t - width / 2, depth, z0), ef.P(t - width / 2, depth, z1), ef.P(t - width / 2, 0.0, z1)], mat)
        mb.face([ef.P(t + width / 2, 0.0, z0), ef.P(t + width / 2, 0.0, z1), ef.P(t + width / 2, depth, z1), ef.P(t + width / 2, depth, z0)], mat)


# ============================================================================ facade pieces
def add_window_strip(mb, ef, z_s, z_e, st, t0=None, t1=None, skip=False):
    if skip:
        return
    L = ef.L
    win = st['win']; glass = st['glass']; frame = st['frame']; band = st['band']
    if t0 is None: t0 = 0.0
    if t1 is None: t1 = L

    if win in ('ribbon', 'curtain'):
        if win == 'curtain':
            a = t0 + max(0.22, min(0.5, (t1 - t0) * 0.02)); b = t1 - a
        else:
            a = t0 + min(1.0, (t1 - t0) * 0.12); b = t1 - a
        if b - a < 1.2:
            return
        # frame backing
        ef.quad(mb, a - 0.07, b + 0.07, z_s - 0.07, z_e + 0.07, 0.030, frame)
        ef.quad(mb, a, b, z_s, z_e, 0.050, glass)
        n = max(1, int(round((b - a) / (1.75 if win == 'curtain' else 2.9))))
        for k in range(1, n):
            t = a + (b - a) * k / n
            ef.quad(mb, t - 0.05, t + 0.05, z_s, z_e, 0.068, frame)
        zm = z_s + (z_e - z_s) * 0.62
        ef.quad(mb, a, b, zm - 0.035, zm + 0.035, 0.066, frame)
        if win == 'curtain':
            # protruding vertical fins on every bay line
            for k in range(0, n + 1):
                t = a + (b - a) * k / n
                w = 0.09
                ef.quad(mb, t - w, t + w, z_s - 0.25, z_e + 0.25, 0.26, band)
                mb.face([ef.P(t - w, 0.0, z_s - 0.25), ef.P(t - w, 0.26, z_s - 0.25),
                         ef.P(t + w, 0.26, z_s - 0.25), ef.P(t + w, 0.0, z_s - 0.25)], band)
                mb.face([ef.P(t - w, 0.0, z_e + 0.25), ef.P(t - w, 0.26, z_e + 0.25),
                         ef.P(t + w, 0.26, z_e + 0.25), ef.P(t + w, 0.0, z_e + 0.25)], band)
            # spandrel band at the bottom of the storey
            ef.quad(mb, t0, t1, z_s - 0.40, z_s - 0.28, 0.085, band)
    else:  # punched / dorm
        Lw = t1 - t0
        bay_w = 3.2 if win == 'dorm' else 3.5
        n = max(1, int(round(Lw / bay_w)))
        bay = Lw / n
        ww = min(1.55 if win == 'dorm' else 2.05, bay - 1.05)
        if ww < 0.6:
            return
        for k in range(n):
            tc = t0 + (k + 0.5) * bay
            a = tc - ww / 2; b = tc + ww / 2
            ef.quad(mb, a - 0.10, b + 0.10, z_s - 0.10, z_e + 0.10, 0.028, frame)
            ef.quad(mb, a, b, z_s, z_e, 0.046, glass)
            ef.quad(mb, tc - 0.035, tc + 0.035, z_s, z_e, 0.062, frame)
            zm = z_s + (z_e - z_s) * 0.68
            ef.quad(mb, a, b, zm - 0.03, zm + 0.03, 0.060, frame)
            if win == 'dorm':
                # window sill
                mb.face([ef.P(a - 0.12, 0.0, z_s - 0.11), ef.P(a - 0.12, 0.12, z_s - 0.11),
                         ef.P(b + 0.12, 0.12, z_s - 0.11), ef.P(b + 0.12, 0.0, z_s - 0.11)],
                        '石材_白') if False else None
        return n, bay


def add_band(mb, ef, z, hth, d, mat):
    ef.quad(mb, 0.0, ef.L, z - hth, z + hth, d, mat)
    mb.face([ef.P(0, 0, z + hth), ef.P(0, d, z + hth), ef.P(ef.L, d, z + hth), ef.P(ef.L, 0, z + hth)], mat)
    mb.face([ef.P(0, 0, z - hth), ef.P(ef.L, 0, z - hth), ef.P(ef.L, d, z - hth), ef.P(0, d, z - hth)], mat)


def add_balcony(mb, ef, tc, zf, ww, depth, rail_mat, slab_mat):
    a = tc - ww / 2; b = tc + ww / 2
    z0 = zf + 0.02
    th = 0.16
    # slab top and bottom + front
    mb.face([ef.P(a, 0, z0 + th), ef.P(a, depth, z0 + th), ef.P(b, depth, z0 + th), ef.P(b, 0, z0 + th)], slab_mat)
    mb.face([ef.P(a, 0, z0), ef.P(b, 0, z0), ef.P(b, depth, z0), ef.P(a, depth, z0)], slab_mat)
    mb.face([ef.P(a, depth, z0), ef.P(b, depth, z0), ef.P(b, depth, z0 + th), ef.P(a, depth, z0 + th)], slab_mat)
    mb.face([ef.P(a, 0, z0), ef.P(a, depth, z0), ef.P(a, depth, z0 + th), ef.P(a, 0, z0 + th)], slab_mat)
    mb.face([ef.P(b, 0, z0), ef.P(b, 0, z0 + th), ef.P(b, depth, z0 + th), ef.P(b, depth, z0)], slab_mat)
    # solid balustrade panel (white) + metal cap
    r0 = z0 + th; r1 = r0 + 0.95
    mb.face([ef.P(a, depth - 0.06, r0), ef.P(b, depth - 0.06, r0), ef.P(b, depth - 0.06, r1), ef.P(a, depth - 0.06, r1)], rail_mat)
    mb.face([ef.P(a, 0.02, r0), ef.P(a, depth - 0.06, r0), ef.P(a, depth - 0.06, r1), ef.P(a, 0.02, r1)], rail_mat)
    mb.face([ef.P(b, 0.02, r0), ef.P(b, 0.02, r1), ef.P(b, depth - 0.06, r1), ef.P(b, depth - 0.06, r0)], rail_mat)
    mb.face([ef.P(a, 0.02, r1), ef.P(a, depth - 0.06, r1), ef.P(b, depth - 0.06, r1), ef.P(b, 0.02, r1)], '窗框_深灰')


def add_ac_unit(mb, ef, tc, z):
    a = tc - 0.38; b = tc + 0.38
    o0 = 0.14; o1 = 0.56; h = 0.56
    # front grille
    mb.face([ef.P(a, o1, z), ef.P(b, o1, z), ef.P(b, o1, z + h), ef.P(a, o1, z + h)], '设备_百叶')
    # top, sides, bottom
    mb.face([ef.P(a, o0, z + h), ef.P(a, o1, z + h), ef.P(b, o1, z + h), ef.P(b, o0, z + h)], '浅灰金属')
    mb.face([ef.P(a, o0, z), ef.P(b, o0, z), ef.P(b, o1, z), ef.P(a, o1, z)], '设备_百叶')
    mb.face([ef.P(a, o0, z), ef.P(a, o1, z), ef.P(a, o1, z + h), ef.P(a, o0, z + h)], '浅灰金属')
    mb.face([ef.P(b, o0, z), ef.P(b, o0, z + h), ef.P(b, o1, z + h), ef.P(b, o1, z)], '浅灰金属')


def add_steps_and_canopy(mb, ef, tc, z_floor, w, plinth_h, st, cat='generic'):
    """Entrance stoop, canopy, columns, doors. tc = centre along edge."""
    # --- steps -------------------------------------------------------------
    nsteps = 3 if plinth_h >= 0.45 else 1
    ww = w + 2.2
    for i in range(nsteps):
        ztop = plinth_h * (i + 1) / nsteps
        outer = 0.18 + (nsteps - i) * 0.5
        a = tc - ww / 2; b = tc + ww / 2
        mb.face([ef.P(a, 0.05, ztop), ef.P(a, outer, ztop), ef.P(b, outer, ztop), ef.P(b, 0.05, ztop)], '石材_浅灰')
        mb.face([ef.P(a, outer, 0.0), ef.P(b, outer, 0.0), ef.P(b, outer, ztop), ef.P(a, outer, ztop)], '石材_浅灰')
        mb.face([ef.P(a, 0.05, 0.0), ef.P(a, 0.05, ztop), ef.P(a, outer, ztop), ef.P(a, outer, 0.0)], '石材_浅灰')
        mb.face([ef.P(b, 0.05, 0.0), ef.P(b, outer, 0.0), ef.P(b, outer, ztop), ef.P(b, 0.05, ztop)], '石材_浅灰')
    # --- doors -------------------------------------------------------------
    door_h = min(3.25, max(2.4, z_floor + 2.2)) if z_floor else 2.8
    a = tc - w / 2; b = tc + w / 2
    mb.face([ef.P(a - 0.12, 0.20, 0.02), ef.P(b + 0.12, 0.20, 0.02), ef.P(b + 0.12, 0.20, door_h), ef.P(a - 0.12, 0.20, door_h)], st['frame'])
    mb.face([ef.P(a, 0.215, 0.08), ef.P(b, 0.215, 0.08), ef.P(b, 0.215, door_h - 0.08), ef.P(a, 0.215, door_h - 0.08)], '玻璃_深')
    nd = 4
    for k in range(1, nd):
        t = a + (b - a) * k / nd
        ef.quad(mb, t - 0.045, t + 0.045, 0.05, door_h - 0.05, 0.235, st['frame'])
    # top transom
    mb.face([ef.P(a, 0.222, door_h - 0.45), ef.P(b, 0.222, door_h - 0.45), ef.P(b, 0.222, door_h - 0.38), ef.P(a, 0.222, door_h - 0.38)], st['frame'])
    # --- canopy ------------------------------------------------------------
    depth = 2.9 if w > 8 else 2.2
    ca = tc - w / 2 - 1.0; cb = tc + w / 2 + 1.0
    cz = max(door_h + 0.35, 3.55)
    th = 0.30
    mb.face([ef.P(ca, 0.15, cz + th), ef.P(ca, depth, cz + th), ef.P(cb, depth, cz + th), ef.P(cb, 0.15, cz + th)], st['band'])
    mb.face([ef.P(ca, 0.15, cz), ef.P(cb, 0.15, cz), ef.P(cb, depth, cz), ef.P(ca, depth, cz)], '浅灰金属')
    mb.face([ef.P(ca, depth, cz), ef.P(cb, depth, cz), ef.P(cb, depth, cz + th), ef.P(ca, depth, cz + th)], st['band'])
    mb.face([ef.P(ca, 0.15, cz), ef.P(ca, depth, cz), ef.P(ca, depth, cz + th), ef.P(ca, 0.15, cz + th)], st['band'])
    mb.face([ef.P(cb, 0.15, cz), ef.P(cb, 0.15, cz + th), ef.P(cb, depth, cz + th), ef.P(cb, depth, cz)], st['band'])
    # canopy edge accent strip (red only on landmarks)
    # --- columns -----------------------------------------------------------
    cols = [tc - w / 2 - 0.4, tc + w / 2 + 0.4]
    if w > 8.5:
        cols = [tc - w / 2 - 0.4, tc - w / 6, tc + w / 6, tc + w / 2 + 0.4]
    for ct in cols:
        cw = 0.22
        x0 = ef.P(ct - cw, depth - 0.32, 0)[0:2]; x1 = ef.P(ct + cw, depth - 0.32, 0)[0:2]
        mb.box_between(x0, x1, 0.18, cz, cw * 2, st['band'])
    return {'tc': tc, 'w': w, 'depth': depth, 'cz': cz, 'door_h': door_h}


def build_generic(b, coll, style=None, collect_extra=False, override_height=None, override_levels=None):
    foot = ensure_ccw(b['footprint'])
    H = float(override_height or b['height'])
    levels = max(1, int(override_levels or b.get('levels', 1)))
    cat = b.get('category', 'academic')
    area = abs(sarea(foot))
    st = dict(style or pick_style(b))
    rnd = random.Random(b['id'])
    mb = MB()
    tiny = (area < 75) or H < 5.5
    if tiny:
        levels = 1
    plinth_h = 0.0 if (tiny or H < 6.5) else (0.95 if cat in ('academic', 'research', 'admin', 'library', 'shaw') else 0.65)
    if cat in ('dorm',):
        plinth_h = 0.55
    parapet_h = 0.9 if H > 12 else (0.55 if H > 6.5 else 0.35)
    if H < 9: parapet_h = 0.35
    body_h = H - parapet_h
    if body_h <= plinth_h + 1.2:
        plinth_h = 0.0
        body_h = H - parapet_h
    E = [EF(foot[i], foot[(i + 1) % len(foot)]) for i in range(len(foot))]

    # ---------------- plinth & body
    if plinth_h > 0.05:
        mb.prism(offset_poly(foot, 0.20), 0.0, plinth_h, '石材_基座', top_mat=None)
    mb.prism(foot, plinth_h, body_h, st['wall'])
    # ---------------- parapet, rim, roof deck
    inset = inset_poly(foot, 0.55 if not tiny else 0.25)
    for i, ef in enumerate(E):
        aa = foot[i]; bb = foot[(i + 1) % len(foot)]; ia = inset[i]; ib = inset[(i + 1) % len(foot)]
        # outer parapet face
        mb.face([(aa[0], aa[1], body_h), (bb[0], bb[1], body_h), (bb[0], bb[1], H), (aa[0], aa[1], H)], st['wall'])
        # rim top
        mb.face([(aa[0], aa[1], H), (bb[0], bb[1], H), (ib[0], ib[1], H), (ia[0], ia[1], H)], st['band'])
        # inner parapet face (looks down onto roof)
        mb.face([(ia[0], ia[1], H), (ib[0], ib[1], H), (ib[0], ib[1], body_h + 0.02), (ia[0], ia[1], body_h + 0.02)], st['wall'])
    roof_mat = '屋顶_灰' if (cat in ('research', 'academic', 'admin', 'library', 'shaw') or rnd.random() < 0.5) else '屋顶_浅'
    mb.tris_from(inset, body_h + 0.015, roof_mat)

    # ---------------- storey bands & windows
    fh = (body_h - plinth_h) / levels if levels else 3.5
    band_mat = st['band']
    if levels > 1 and not tiny:
        for f in range(1, levels):
            z = plinth_h + f * fh
            for ef in E:
                if ef.L < 2.0: continue
                add_band(mb, ef, z, 0.105 if st['win'] == 'curtain' else 0.125, 0.12 if st['win'] == 'curtain' else 0.10, band_mat)

    front = None; best = -1e9
    for i, ef in enumerate(E):
        if ef.L < 5.0: continue
        sc = ef.L + 18.0 * max(0.0, -ef.ny) - 10.0 * max(0.0, ef.ny)
        if sc > best:
            best = sc; front = i
    # entrance geometry (used to keep ground-floor openings clean)
    ent = None
    if front is not None and not tiny and H > 6.0 and plinth_h >= 0:
        fe = E[front]
        w = min(max(0.32 * fe.L, 4.2), 10.5)
        ent = add_steps_and_canopy(mb, fe, fe.L / 2, plinth_h, w, plinth_h, st, cat)

    for f in range(levels):
        zf = plinth_h + f * fh
        if zf > body_h - 0.5: break
        if st['win'] == 'curtain':
            z_s = zf + fh * 0.16; z_e = zf + fh * 0.86
        elif st['win'] == 'ribbon':
            z_s = zf + fh * 0.30; z_e = zf + fh * 0.79
        else:
            z_s = zf + fh * 0.32; z_e = z_s + min(1.8, fh * 0.48) if st['win'] != 'dorm' else z_s + min(1.5, fh * 0.45)
        if z_e > body_h - 0.25:
            z_e = body_h - 0.25
        if z_e - z_s < 0.6:
            continue
        for ei, ef in enumerate(E):
            if ef.L < 2.2: continue
            if ent is not None and f == 0 and ei == front:
                # leave the middle for the doorway: two short window runs either side
                gap = ent['w'] / 2 + 0.9
                if ef.L / 2 - gap > 1.6:
                    add_window_strip(mb, ef, z_s, z_e, st, 0.0, ef.L / 2 - gap)
                    add_window_strip(mb, ef, z_s, z_e, st, ef.L / 2 + gap, ef.L)
                continue
            add_window_strip(mb, ef, z_s, z_e, st)
            if st['win'] == 'dorm' and f >= 1 and ef.ny < -0.55 and ef.L > 9.0:
                # south-facing balconies
                bay_w = 3.2
                n = max(1, int(round(ef.L / bay_w)))
                bay = ef.L / n
                for k in range(n):
                    tc = (k + 0.5) * bay
                    add_balcony(mb, ef, tc, zf, min(2.5, bay - 0.7), 1.25, '窗框_白', '石材_浅灰')
            if st['win'] == 'dorm' and f >= 1 and rnd.random() < 0.30 and ef.L > 6:
                t = rnd.uniform(1.5, ef.L - 1.5)
                add_ac_unit(mb, ef, t, z_s - 0.62)

    if st.get('fins'):
        for ef in E:
            if ef.L > 6.0:
                add_vertical_fins(mb, ef, plinth_h + fh * 1.2, body_h - 0.55, spacing=2.3, depth=0.34, width=0.14, mat=st['wall'])

    # ---------------- roof equipment
    rf = interior_points(inset, n=4, sep=max(3.5, min(9.0, math.sqrt(max(area, 50)) * 0.55))) if not tiny else []
    if rf and not st.get('pitched'):
        c0, x0, y0 = rf[0]
        sw = min(4.6, max(2.2, c0 * 1.5)); sd = min(5.6, max(2.6, c0 * 1.7)); sh = 2.6 if H > 12 else 1.6
        mb.box(x0, y0, body_h + 0.02, sw, sd, sh, '屋顶_设备', 0.0, '屋顶_灰')
        # stair door (dark sliver) on south face
        mb.face([(x0 - 0.55, y0 - sd / 2 - 0.02, body_h + 0.04), (x0 + 0.55, y0 - sd / 2 - 0.02, body_h + 0.04),
                 (x0 + 0.55, y0 - sd / 2 - 0.02, body_h + 2.0), (x0 - 0.55, y0 - sd / 2 - 0.02, body_h + 2.0)], '设备_百叶')
        for j in range(1, len(rf)):
            cj, xj, yj = rf[j]
            if cj < 1.4: break
            ww = min(2.8, cj * 1.4); dd = min(1.8, cj * 0.95)
            mb.box(xj, yj, body_h + 0.02, ww, dd, 1.15, '屋顶_设备', 0.0, '屋顶_设备')
            # louvre stripes
            for s in range(3):
                zz = body_h + 0.30 + s * 0.26
                mb.face([(xj - ww * 0.36, yj - dd / 2 - 0.02, zz), (xj + ww * 0.36, yj - dd / 2 - 0.02, zz),
                         (xj + ww * 0.36, yj - dd / 2 - 0.02, zz + 0.10), (xj - ww * 0.36, yj - dd / 2 - 0.02, zz + 0.10)], '设备_百叶')
        if cat == 'dorm' and len(rf) > 1 and rf[1][0] > 1.8:
            cj, xj, yj = rf[1]
            mb.cylinder(xj, yj, body_h + 0.02, body_h + 2.5, 1.05, '浅灰金属', 14, '屋顶_设备')
            mb.cylinder(xj, yj, body_h + 2.5, body_h + 2.62, 1.15, '金属_灰', 14, '金属_灰')
        if cat in ('research', 'academic') and area > 700:
            # solar hot-water array (tilted dark panels) if room
            for j in range(1, min(3, len(rf))):
                cj, xj, yj = rf[j]
                if cj < 2.0: continue
                for s in range(3):
                    xa = xj - 2.4 + s * 1.7
                    mb.face([(xa, yj + 1.3, body_h + 0.55), (xa + 1.4, yj + 1.3, body_h + 0.55),
                             (xa + 1.4, yj - 1.0, body_h + 1.15), (xa, yj - 1.0, body_h + 1.15)], '玻璃_深')

    ob = mb.to_object(f'建筑_{b["id"]}_{b.get("name") or "未命名"}'[:44], coll, {
        'osm_id': b['id'], '名称': b.get('name', ''), '类别': b.get('label', cat),
        '高度_m': H, '层数': levels, '高度来源': b.get('height_source', '估算'),
        'OSM_footprint': 'yes', '说明': '普通 OSM 建筑 · 程序化立面',
    })
    return ob, mb, {'ent': ent, 'front': front, 'E': E, 'plinth_h': plinth_h, 'body_h': body_h, 'fh': fh}


# ============================================================================ 风雨操场
def build_sports_hall(b, coll):
    foot = ensure_ccw(b['footprint'])
    H = 16.5
    cx, cy, w, d, ang = min_area_rect(foot)
    # local frame: long axis u, short axis v
    if d > w:
        w, d = d, w; ang += math.pi / 2
    u = (math.cos(ang), math.sin(ang)); v = (-math.sin(ang), math.cos(ang))
    def LP(s, t, z):  # s along long axis, t across
        return (cx + u[0] * s + v[0] * t, cy + u[1] * s + v[1] * t, z)
    halfL = w / 2; halfW = d / 2
    wallH = 7.0; rise = 8.0
    mb = MB()
    # plinth
    mb.box(cx, cy, 0, w + 0.5, d + 0.5, 0.5, '石材_基座', ang, '石材_基座')
    # side walls (long sides) up to wallH
    for sgn in (-1, 1):
        a = LP(-halfL, sgn * halfW, 0.5); bq = LP(halfL, sgn * halfW, 0.5)
        if sgn < 0:
            quad = [LP(-halfL, -halfW, 0.5), LP(halfL, -halfW, 0.5), LP(halfL, -halfW, wallH), LP(-halfL, -halfW, wallH)]
        else:
            quad = [LP(halfL, halfW, 0.5), LP(-halfL, halfW, 0.5), LP(-halfL, halfW, wallH), LP(halfL, halfW, wallH)]
        mb.face(quad, '石材_浅灰')
        # ribbon glass strip on side wall
        zb0 = 2.1; zb1 = 5.6
        for i in range(10):
            s0 = -halfL + 1.0 + i * (2 * halfL - 2.0) / 10 + 0.12
            s1 = -halfL + 1.0 + (i + 1) * (2 * halfL - 2.0) / 10 - 0.12
            if sgn < 0:
                mb.face([LP(s0, -halfW - 0.04, zb0), LP(s1, -halfW - 0.04, zb0), LP(s1, -halfW - 0.04, zb1), LP(s0, -halfW - 0.04, zb1)], '玻璃_蓝灰')
            else:
                mb.face([LP(s1, halfW + 0.04, zb0), LP(s0, halfW + 0.04, zb0), LP(s0, halfW + 0.04, zb1), LP(s1, halfW + 0.04, zb1)], '玻璃_蓝灰')
    # end walls with gable triangles
    ns = 14
    arc_l = [(-halfW + 2 * halfW * i / ns, wallH + rise * math.sin(math.pi * i / ns)) for i in range(ns + 1)]
    for sgn in (-1, 1):
        s = sgn * halfL
        # rectangle wall below spring line
        pts = [LP(s, -halfW, 0.5), LP(s, halfW, 0.5), LP(s, halfW, wallH), LP(s, -halfW, wallH)]
        if sgn > 0: pts.reverse()
        mb.face(pts, '石材_浅灰')
        # arch spandrel: quads from spring line to arc
        for i in range(ns):
            t0, z0 = arc_l[i]; t1, z1 = arc_l[i + 1]
            q = [LP(s, t0, z0), LP(s, t1, z1), LP(s, t1, wallH), LP(s, t0, wallH)]
            if sgn < 0: q.reverse()
            mb.face(q, '石材_浅灰')
        # large end glazing + door
        zc = 2.0; zt = 5.8
        g = [LP(s + sgn * 0.04, -halfW * 0.55, zc), LP(s + sgn * 0.04, halfW * 0.55, zc),
             LP(s + sgn * 0.04, halfW * 0.55, zt), LP(s + sgn * 0.04, -halfW * 0.55, zt)]
        if sgn < 0: g.reverse()
        mb.face(g, '玻璃_蓝灰')
        for k in range(1, 6):
            tt = -halfW * 0.55 + k * (halfW * 1.1) / 6
            q = [LP(s + sgn * 0.06, tt - 0.06, zc), LP(s + sgn * 0.06, tt + 0.06, zc),
                 LP(s + sgn * 0.06, tt + 0.06, zt), LP(s + sgn * 0.06, tt - 0.06, zt)]
            if sgn < 0: q.reverse()
            mb.face(q, '窗框_深灰')
    # barrel vault roof
    nL = 16
    for j in range(nL):
        sa = -halfL + w * j / nL; sb = -halfL + w * (j + 1) / nL
        for i in range(ns):
            t0, z0 = arc_l[i]; t1, z1 = arc_l[i + 1]
            q = [LP(sa, t0, z0), LP(sb, t0, z0), LP(sb, t1, z1), LP(sa, t1, z1)]
            mb.face(q, '屋顶_浅' if (i % 2 == 0) else '浅灰金属', smooth=True)
    # roof ribs
    for j in range(0, nL + 1, 4):
        s = -halfL + w * j / nL
        for i in range(ns):
            t0, z0 = arc_l[i]; t1, z1 = arc_l[i + 1]
            wdt = 0.14
            mb.face([LP(s - wdt, t0, z0 + 0.09), LP(s + wdt, t0, z0 + 0.09), LP(s + wdt, t1, z1 + 0.09), LP(s - wdt, t1, z1 + 0.09)], '金属_灰')
    # entrance canopy on south long side
    mb.box(cx - v[0] * (halfW + 1.4) + u[0] * 0, cy - v[1] * (halfW + 1.4), 3.6, 12.0, 2.8, 0.32, '白色金属', ang, '白色金属')
    for k in (-4.8, 0.0, 4.8):
        px = cx + u[0] * k - v[0] * (halfW + 2.4); py = cy + u[1] * k - v[1] * (halfW + 2.4)
        mb.box(px, py, 0.5, 0.30, 0.30, 3.1, '白色金属', ang, '白色金属')
    ob = mb.to_object(f'建筑_{b["id"]}_风雨操场', coll, {
        'osm_id': b['id'], '名称': '风雨操场', '类别': '文体 · 风雨操场', '高度_m': H, '层数': 1,
        '高度来源': '估算 · 大跨空间', 'OSM_footprint': 'yes',
    })
    return ob, mb, {'cx': cx, 'cy': cy, 'w': w, 'd': d, 'ang': ang}


# ============================================================================ 体育馆 · 刀片立面
def build_gym(b, coll):
    foot = ensure_ccw(b['footprint'])
    mb = MB()
    H = 25.2
    c0 = centroid(foot)
    angles = [math.atan2(p[1] - c0[1], p[0] - c0[0]) for p in foot]
    # plinth ring
    mb.prism(offset_poly(foot, 1.0), 0, 0.9, '石材_基座', top_mat='石材_基座')
    # dark graphite core
    mb.prism(foot, 0.9, 20.4, '深灰合金', None)
    # ---- 10 stacked alloy blade skirts with sector-varying projection (knife/reef look)
    nblade = 10
    for k in range(nblade):
        z0 = 1.1 + k * 1.93
        z1 = z0 + 2.05
        base = 0.30 + 0.085 * k + (0.40 if k % 2 else 0.0)
        for i in range(len(foot)):
            ef = EF(foot[i], foot[(i + 1) % len(foot)])
            ang = angles[i]
            ex = 0.34 * math.sin(2 * ang + 0.62 * k) + 0.18 * math.sin(5 * ang - 0.35 * k) + 0.12 * ((i * 7 + k * 3) % 4) / 3.0
            off = max(0.28, base + ex + (0.42 if (i + k) % 5 == 0 else 0.0))
            # slanted outer blade plate
            mb.face([ef.P(0, off, z0), ef.P(ef.L, off, z0), ef.P(ef.L, off + 0.22, z1), ef.P(0, off + 0.22, z1)],
                    '浅灰金属' if k % 4 == 1 else '深灰合金')
            # top ledge (dark shadow / bright edge alternating)
            mb.face([ef.P(0, 0.0, z1), ef.P(0, off + 0.22, z1), ef.P(ef.L, off + 0.22, z1), ef.P(ef.L, 0.0, z1)],
                    '设备_百叶' if k % 2 else '深灰合金')
            # underside lip
            mb.face([ef.P(0, 0.0, z0), ef.P(ef.L, 0.0, z0), ef.P(ef.L, off, z0), ef.P(0, off, z0)], '设备_百叶')
            # brushed titanium highlight strip on every other blade
            if k % 2 == 0:
                mb.face([ef.P(0, off + 0.04, z1 + 0.02), ef.P(ef.L, off + 0.04, z1 + 0.02),
                         ef.P(ef.L, off + 0.20, z1 + 0.16), ef.P(0, off + 0.20, z1 + 0.16)], '浅灰金属')
    # ---- big tilted vertical blades leaning outward like tilted shards
    rnd = random.Random(4242)
    for i in range(len(foot)):
        ef = EF(foot[i], foot[(i + 1) % len(foot)])
        if ef.L < 3.2:
            continue
        n = max(1, int(round(ef.L / 5.0)))
        for j in range(n):
            t = (j + 0.5) * ef.L / n + rnd.uniform(-0.5, 0.5)
            zlo = 2.2 + rnd.uniform(0, 7.0)
            zhi = min(24.4, zlo + rnd.uniform(8.0, 16.0))
            pro = rnd.uniform(1.4, 3.4)
            lean = pro * rnd.uniform(0.35, 0.75)
            w = rnd.uniform(0.16, 0.26)
            tilt_t = rnd.uniform(-0.7, 0.7)
            # two faces of the blade
            mb.face([ef.P(t - w, 0, zlo), ef.P(t - w + tilt_t, pro, zlo + lean), ef.P(t - w + tilt_t, pro, zhi + lean), ef.P(t - w, 0, zhi)], '深灰合金')
            mb.face([ef.P(t + w, 0, zlo), ef.P(t + w, 0, zhi), ef.P(t + w + tilt_t, pro, zhi + lean), ef.P(t + w + tilt_t, pro, zlo + lean)], '深灰合金')
            # leading edge strip (bright titanium)
            mb.face([ef.P(t - w + tilt_t, pro, zlo + lean), ef.P(t + w + tilt_t, pro, zlo + lean),
                     ef.P(t + w + tilt_t, pro, zhi + lean), ef.P(t - w + tilt_t, pro, zhi + lean)], '浅灰金属')
            # top cap
            mb.face([ef.P(t - w, 0, zhi), ef.P(t - w + tilt_t, pro, zhi + lean),
                     ef.P(t + w + tilt_t, pro, zhi + lean), ef.P(t + w, 0, zhi)], '浅灰金属')
            # bottom cap (shadow)
            mb.face([ef.P(t - w, 0, zlo), ef.P(t + w, 0, zlo),
                     ef.P(t + w + tilt_t, pro, zlo + lean), ef.P(t - w + tilt_t, pro, zlo + lean)], '设备_百叶')
            # occasional horizontal cross-fin
            if rnd.random() < 0.35:
                zc = zlo + (zhi - zlo) * 0.6
                mb.face([ef.P(t - w * 2.0, 0, zc), ef.P(t - w * 2.0, pro * 0.8, zc + lean * 0.8),
                         ef.P(t + w * 2.0, pro * 0.8, zc + lean * 0.8), ef.P(t + w * 2.0, 0, zc)], '浅灰金属')
    # ---- stepped crown: 4 slab tiers + flat roof with glazed skylight
    scales = [(20.4, 1.04), (21.7, 0.985), (22.9, 0.925), (23.9, 0.865), (24.7, 0.81)]
    rings = []
    for zz, k in scales:
        rings.append([(c0[0] + (p[0] - c0[0]) * k, c0[1] + (p[1] - c0[1]) * k) for p in foot])
    for j in range(len(rings) - 1):
        for i in range(len(foot)):
            ra = rings[j][i]; rb = rings[j][(i + 1) % len(foot)]
            c = rings[j + 1][(i + 1) % len(foot)]; d = rings[j + 1][i]
            mb.face([(ra[0], ra[1], scales[j][0]), (rb[0], rb[1], scales[j][0]),
                     (c[0], c[1], scales[j + 1][0]), (d[0], d[1], scales[j + 1][0])],
                    '深灰合金' if j % 2 == 0 else '屋顶_灰', smooth=False)
        # vertical bright lip at the base of each tier
        for i in range(len(foot)):
            ra = rings[j][i]; rb = rings[j][(i + 1) % len(foot)]
            mb.face([(ra[0], ra[1], scales[j][0]), (rb[0], rb[1], scales[j][0]),
                     (rb[0], rb[1], scales[j][0] + 0.32), (ra[0], ra[1], scales[j][0] + 0.32)], '浅灰金属')
    mb.tris_from(rings[-1], scales[-1][0], '屋顶_灰')
    # rim blades on the crown
    for i in range(0, len(foot), 2):
        ra = rings[-1][i]; rb = rings[-1][(i + 1) % len(foot)]
        mb.face([(ra[0], ra[1], scales[-1][0]), (rb[0], rb[1], scales[-1][0]),
                 (rb[0], rb[1], scales[-1][0] + 0.9), (ra[0], ra[1], scales[-1][0] + 0.9)], '深灰合金')
    # crown blade shards standing on the rim (jagged "reef" silhouette visible from above)
    ring_top = rings[-1]; ztop = scales[-1][0]
    for i in range(0, len(foot), 2):
        ef = EF(ring_top[i], ring_top[(i + 1) % len(ring_top)])
        t = ef.L * 0.5
        hh = 2.2 + ((i * 5) % 5) * 1.25
        pro = 1.6 + ((i * 3) % 4) * 0.6
        ww = 0.26
        lean = pro * 0.55
        mb.face([ef.P(t - ww, 0, ztop), ef.P(t - ww, pro, ztop + lean), ef.P(t - ww, pro, ztop + hh + lean), ef.P(t - ww, 0, ztop + hh)], '深灰合金')
        mb.face([ef.P(t + ww, 0, ztop), ef.P(t + ww, 0, ztop + hh), ef.P(t + ww, pro, ztop + hh + lean), ef.P(t + ww, pro, ztop + lean)], '深灰合金')
        mb.face([ef.P(t - ww, pro, ztop + lean), ef.P(t + ww, pro, ztop + lean), ef.P(t + ww, pro, ztop + hh + lean), ef.P(t - ww, pro, ztop + hh + lean)], '浅灰金属')
        mb.face([ef.P(t - ww, 0, ztop + hh), ef.P(t - ww, pro, ztop + hh + lean), ef.P(t + ww, pro, ztop + hh + lean), ef.P(t + ww, 0, ztop + hh)], '浅灰金属')
    # central glass skylight (long strip) + titanium frame
    zsk = scales[-1][0] + 0.11
    mb.face([(c0[0] - 7.5, c0[1] - 30, zsk), (c0[0] + 7.5, c0[1] - 30, zsk), (c0[0] + 7.5, c0[1] + 30, zsk), (c0[0] - 7.5, c0[1] + 30, zsk)], '玻璃_天')
    for sgn in (-1, 1):
        mb.face([(c0[0] + sgn * 7.8 - 0.3, c0[1] - 30.4, zsk + 0.02), (c0[0] + sgn * 7.8 + 0.3, c0[1] - 30.4, zsk + 0.02),
                 (c0[0] + sgn * 7.8 + 0.3, c0[1] + 30.4, zsk + 0.02), (c0[0] + sgn * 7.8 - 0.3, c0[1] + 30.4, zsk + 0.02)], '浅灰金属')
        mb.face([(c0[0] - 7.8, c0[1] + sgn * 30.3 - 0.3, zsk + 0.02), (c0[0] + 7.8, c0[1] + sgn * 30.3 - 0.3, zsk + 0.02),
                 (c0[0] + 7.8, c0[1] + sgn * 30.3 + 0.3, zsk + 0.02), (c0[0] - 7.8, c0[1] + sgn * 30.3 + 0.3, zsk + 0.02)], '浅灰金属')
    for k in range(1, 8):
        yy = c0[1] - 30 + k * 60 / 8
        mb.face([(c0[0] - 7.5, yy - 0.12, zsk + 0.03), (c0[0] + 7.5, yy - 0.12, zsk + 0.03),
                 (c0[0] + 7.5, yy + 0.12, zsk + 0.03), (c0[0] - 7.5, yy + 0.12, zsk + 0.03)], '浅灰金属')
    # radial roof ribs
    for i in range(0, len(foot), 2):
        pa = foot[i]
        mb.face([(c0[0] + (pa[0] - c0[0]) * 0.30, c0[1] + (pa[1] - c0[1]) * 0.30, scales[-1][0] + 0.14),
                 (c0[0] + (pa[0] - c0[0]) * 0.80, c0[1] + (pa[1] - c0[1]) * 0.80, scales[-1][0] + 0.14),
                 (c0[0] + (pa[0] - c0[0]) * 0.80 + 0.3, c0[1] + (pa[1] - c0[1]) * 0.80, scales[-1][0] + 0.14),
                 (c0[0] + (pa[0] - c0[0]) * 0.30 + 0.3, c0[1] + (pa[1] - c0[1]) * 0.30, scales[-1][0] + 0.14)], '浅灰金属')
    # entrance portico on south side
    ex = c0[0]; ey = min(p[1] for p in foot) - 0.8
    mb.box(ex, ey - 1.6, 4.0, 15.0, 4.6, 0.45, '深灰合金', 0.0, '浅灰金属')
    mb.box(ex, ey - 3.9, 4.05, 15.2, 0.22, 0.16, '浅灰金属', 0.0, '浅灰金属')
    for k in (-6.2, -2.1, 2.1, 6.2):
        mb.box(ex + k, ey - 3.3, 0.9, 0.36, 0.36, 3.1, '浅灰金属', 0.0, '浅灰金属')
    # glass doorway
    mb.face([(ex - 5.2, ey - 0.3, 0.15), (ex + 5.2, ey - 0.3, 0.15), (ex + 5.2, ey - 0.3, 3.8), (ex - 5.2, ey - 0.3, 3.8)], '玻璃_深')
    for k in range(-4, 5):
        mb.face([(ex + k * 1.15 - 0.05, ey - 0.33, 0.15), (ex + k * 1.15 + 0.05, ey - 0.33, 0.15),
                 (ex + k * 1.15 + 0.05, ey - 0.33, 3.8), (ex + k * 1.15 - 0.05, ey - 0.33, 3.8)], '窗框_铝')
    # steps
    for k in range(3):
        mb.box(ex, ey + 0.9 - k * 0.5, 0.0, 15.5 + k * 1.2, 3.8 - k * 0.9, 0.3 + 0.25 * (2 - k), '石材_浅灰', 0.0, '石材_浅灰')
    add_text('山东大学体育馆', 0.62, (ex, ey - 4.02, 4.27), '铜_金', coll, name='地标_体育馆_门额', font='song', extrude=0.04, resolution=2)
    ob = mb.to_object(f'建筑_{b["id"]}_山东大学体育馆_刀片立面', coll, {
        'osm_id': b['id'], '名称': '山东大学体育馆', '类别': '地标 · 体育馆（刀片立面）', '高度_m': H,
        '高度来源': '估算 · 大跨空间（形制据公开资料）', 'OSM_footprint': 'yes',
        '说明': '深灰合金叠层刀片立面 · 10 层叠片裙 + 斜挑戴冠鳍片 + 四层退台冠顶 + 采光天窗',
    })
    return ob, mb, {'ex': ex, 'ey': ey, 'c0': c0}
