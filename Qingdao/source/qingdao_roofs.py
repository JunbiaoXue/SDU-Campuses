"""Terracotta / ceramic hipped roofs, ring roofs, and orthogonal footprint decomposition."""
import math
from qingdao_common import MB, ensure_ccw, sarea, pip, min_area_rect, rot2, rect_pts, centroid


def _loc(cx, cy, ang, x, y, z):
    u, v = rot2(x, y, ang)
    return (cx + u, cy + v, z)


def beam(mb, p0, p1, width, height, mat, cap=True):
    """Raised rectangular ridge/cap along a 3D segment (height added mostly vertically)."""
    ax, ay, az = p0; bx, by, bz = p1
    dx, dy = bx - ax, by - ay
    L = math.hypot(dx, dy) or 1e-6
    nx, ny = -dy / L * width / 2, dx / L * width / 2
    a0 = (ax - nx, ay - ny, az); a1 = (ax + nx, ay + ny, az)
    b0 = (bx - nx, by - ny, bz); b1 = (bx + nx, by + ny, bz)
    a0t = (ax - nx, ay - ny, az + height); a1t = (ax + nx, ay + ny, az + height)
    b0t = (bx - nx, by - ny, bz + height); b1t = (bx + nx, by + ny, bz + height)
    mb.face([a0, b0, b0t, a0t], mat)
    mb.face([a1, a1t, b1t, b1], mat)
    mb.face([a0, a0t, a1t, a1], mat)
    mb.face([b0, b1, b1t, b0t], mat)
    if cap:
        mb.face([a0t, b0t, b1t, a1t], mat)


def _rib(mb, p0, p1, width, mat, rise=0.09, width_dir=(1, 0)):
    """Thin raised tile rib on a roof slope from p0 to p1 (3D), width across horizontal direction."""
    dx, dy = width_dir
    hw = width / 2
    a = (p0[0] - dx * hw, p0[1] - dy * hw, p0[2]); b = (p0[0] + dx * hw, p0[1] + dy * hw, p0[2])
    c = (p1[0] + dx * hw, p1[1] + dy * hw, p1[2]); d = (p1[0] - dx * hw, p1[1] - dy * hw, p1[2])
    at = (a[0], a[1], a[2] + rise); bt = (b[0], b[1], b[2] + rise); ct = (c[0], c[1], c[2] + rise + 0.0); dt = (d[0], d[1], d[2] + rise)
    # top
    mb.face([at, bt, ct, dt], mat)
    # the two long sides drop down to the roof surface
    mb.face([a, at, dt, d], mat)
    mb.face([b, c, ct, bt], mat)
    # end caps
    mb.face([a, b, bt, at], mat)
    mb.face([d, dt, ct, c], mat)


def hip_roof(mb, cx, cy, w, d, ang, z_eave, z_ridge, oh=0.9, mat='红陶瓦', rib_mat='红陶瓦_亮',
             ridge_mat='红陶瓦_脊', fascia_mat=None, rib_spacing=0.95, ribs=True, ridges=True, drop=0.32):
    """Hipped roof over rectangle w (long) x d (short) rotated by ang. Ridge parallel to w."""
    if w < d:
        w, d = d, w; ang += math.pi / 2
    a = w / 2 + oh; b = d / 2 + oh
    r = max(0.0, a - b)
    Z0, Z1 = z_eave, z_ridge
    fascia_mat = fascia_mat or ridge_mat
    L = lambda x, y, z: _loc(cx, cy, ang, x, y, z)
    # four slope faces
    mb.face([L(-a, -b, Z0), L(a, -b, Z0), L(r, 0, Z1), L(-r, 0, Z1)], mat, smooth=False)
    mb.face([L(a, b, Z0), L(-a, b, Z0), L(-r, 0, Z1), L(r, 0, Z1)], mat, smooth=False)
    mb.face([L(a, -b, Z0), L(a, b, Z0), L(r, 0, Z1)], mat, smooth=False)
    mb.face([L(-a, b, Z0), L(-a, -b, Z0), L(-r, 0, Z1)], mat, smooth=False)
    # fascia board around eaves (outer faces + soffit strip)
    za = Z0 - drop
    E = [(-a, -b), (a, -b), (a, b), (-a, b)]
    for i in range(4):
        p = E[i]; q = E[(i + 1) % 4]
        mb.face([L(p[0], p[1], za), L(q[0], q[1], za), L(q[0], q[1], Z0 + 0.02), L(p[0], p[1], Z0 + 0.02)], fascia_mat)
        # eave overhang underside (toward wall)
    if ribs:
        # south & north slopes: ribs run from eave up to ridge
        n = max(3, int(round(2 * a / rib_spacing)))
        for k in range(n + 1):
            u = -a + 2 * a * k / n
            if abs(u) > a - 0.15:
                continue
            # top/world positions at s=0 and s=1
            pts = []
            for s in (0.0, 0.55, 1.0):
                xx = u + (r - u) * s if u > 0 else u + (-r - u) * s
                yy0 = -b * (1 - s); zz = Z0 + (Z1 - Z0) * s
                pts.append((xx, yy0, zz))
            # local x direction for rib width
            wd = rot2(1, 0, ang)
            _rib(mb, L(*pts[0]), L(*pts[1]), 0.115, rib_mat, 0.085, wd)
            _rib(mb, L(*pts[1]), L(*pts[2]), 0.115, rib_mat, 0.085, wd)
            ptsn = [(p[0], -p[1], p[2]) for p in pts]
            _rib(mb, L(*ptsn[2]), L(*ptsn[1]), 0.115, rib_mat, 0.085, wd)
            _rib(mb, L(*ptsn[1]), L(*ptsn[0]), 0.115, rib_mat, 0.085, wd)
        # hip end fans (radiating ribs from ridge ends to eave ends)
        if r < a - 0.4:
            for sgn in (1, -1):
                nf = max(3, int(round(2 * b / (rib_spacing * 1.05))))
                for k in range(1, nf):
                    v = -b + 2 * b * k / nf
                    # on +x hip triangle: eave (a, v) to ridge (r, 0)
                    p0 = (a, v, Z0); p1 = (r, 0, Z1)
                    wd = rot2(0, 1, ang)
                    _rib(mb, L(*p0), L(*p1), 0.115, rib_mat, 0.085, wd)
                    p0 = (-a, v, Z0); p1 = (-r, 0, Z1)
                    _rib(mb, L(*p0), L(*p1), 0.115, rib_mat, 0.085, wd)
    if ridges:
        rw = 0.30; rh = 0.22
        beam(mb, L(-r, 0, Z1 + 0.02), L(r, 0, Z1 + 0.02), rw, rh, ridge_mat)
        for (sx, sy) in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            beam(mb, L(sx * a, sy * b, Z0 + 0.01), L(sx * r, sy * 0, Z1 + 0.04), rw, rh, ridge_mat)
        # small finials at ridge ends
        for sx in (-1, 1):
            bx, by, bz = L(sx * r, 0, Z1 + 0.20)
            mb.box(bx, by, bz, 0.42, 0.42, 0.55, ridge_mat, ang + math.pi / 4, ridge_mat)


def hip_roof_ring(mb, cx, cy, w, d, ang, z_eave, z_top, w_in, d_in, oh=0.9, mat='红陶瓦', rib_mat='红陶瓦_亮',
                  ridge_mat='红陶瓦_脊', rib_spacing=1.0, ribs=True, drop=0.4):
    """Hipped roof ring: outer eaves (w+2oh)x(d+2oh) rising to inner rectangle w_in x d_in (open centre)."""
    a = w / 2 + oh; b = d / 2 + oh
    ai = w_in / 2; bi = d_in / 2
    Z0, Z1 = z_eave, z_top
    L = lambda x, y, z: _loc(cx, cy, ang, x, y, z)
    # four slopes: outer rectangle (CCW) to inner rectangle
    quads = [
        ((-a, -b), (a, -b), (ai, -bi), (-ai, -bi)),
        ((a, -b), (a, b), (ai, bi), (ai, -bi)),
        ((a, b), (-a, b), (-ai, bi), (ai, bi)),
        ((-a, b), (-a, -b), (-ai, -bi), (-ai, bi)),
    ]
    for q in quads:
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = q
        mb.face([L(x0, y0, Z0), L(x1, y1, Z0), L(x2, y2, Z1), L(x3, y3, Z1)], mat)
    # eaves fascia
    za = Z0 - drop
    E = [(-a, -b), (a, -b), (a, b), (-a, b)]
    for i in range(4):
        p = E[i]; q = E[(i + 1) % 4]
        mb.face([L(p[0], p[1], za), L(q[0], q[1], za), L(q[0], q[1], Z0 + 0.03), L(p[0], p[1], Z0 + 0.03)], ridge_mat)

    def surf_rib(outer_xy0, outer_xy1, inner_xy0, inner_xy1, wd):
        _rib(mb, L(*outer_xy0, Z0), L(*inner_xy0, Z1), 0.125, rib_mat, 0.10, wd)
        _rib(mb, L(*outer_xy1, Z0), L(*inner_xy1, Z1), 0.125, rib_mat, 0.10, wd)

    if ribs:
        wd_x = rot2(1, 0, ang); wd_y = rot2(0, 1, ang)
        # south & north slopes: ribs parallel to y, parameter x from outer to inner
        n = max(4, int(round(2 * a / rib_spacing)))
        for k in range(n + 1):
            xo = -a + 2 * a * k / n
            if abs(xo) > a - 0.15: continue
            xi = xo * ai / a
            xs = [(xo, -b), ((xo + xi) / 2, -(b + bi) / 2), (xi, -bi)]
            # south ribs (two segments)
            _rib(mb, L(xs[0][0], xs[0][1], Z0), L(xs[1][0], xs[1][1], (Z0 + Z1) / 2), 0.125, rib_mat, 0.10, wd_x)
            _rib(mb, L(xs[1][0], xs[1][1], (Z0 + Z1) / 2), L(xs[2][0], xs[2][1], Z1), 0.125, rib_mat, 0.10, wd_x)
            # north ribs
            _rib(mb, L(xs[0][0], -xs[0][1], Z0), L(xs[1][0], -xs[1][1], (Z0 + Z1) / 2), 0.125, rib_mat, 0.10, wd_x)
            _rib(mb, L(xs[1][0], -xs[1][1], (Z0 + Z1) / 2), L(xs[2][0], -xs[2][1], Z1), 0.125, rib_mat, 0.10, wd_x)
        # east & west slopes: ribs along x, parameter y from outer to inner
        n = max(4, int(round(2 * b / rib_spacing)))
        for k in range(n + 1):
            yo = -b + 2 * b * k / n
            if abs(yo) > b - 0.15: continue
            yi = yo * bi / b
            ys = [(a, yo), ((a + ai) / 2, (yo + yi) / 2), (ai, yi)]
            _rib(mb, L(ys[0][0], ys[0][1], Z0), L(ys[1][0], ys[1][1], (Z0 + Z1) / 2), 0.125, rib_mat, 0.10, wd_y)
            _rib(mb, L(ys[1][0], ys[1][1], (Z0 + Z1) / 2), L(ys[2][0], ys[2][1], Z1), 0.125, rib_mat, 0.10, wd_y)
            _rib(mb, L(-ys[0][0], ys[0][1], Z0), L(-ys[1][0], ys[1][1], (Z0 + Z1) / 2), 0.125, rib_mat, 0.10, wd_y)
            _rib(mb, L(-ys[1][0], ys[1][1], (Z0 + Z1) / 2), L(-ys[2][0], ys[2][1], Z1), 0.125, rib_mat, 0.10, wd_y)
    # hip ridges (corner lines) and inner top ridge ring
    rw = 0.32; rh = 0.22
    for (sx, sy) in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        beam(mb, L(sx * a, sy * b, Z0 + 0.01), L(sx * ai, sy * bi, Z1 + 0.03), rw, rh, ridge_mat)
    # top ring cap (raised rectangular rim)
    ZT = Z1 + 0.02
    beam(mb, L(-ai, -bi, ZT), L(ai, -bi, ZT), rw, rh, ridge_mat)
    beam(mb, L(ai, -bi, ZT), L(ai, bi, ZT), rw, rh, ridge_mat)
    beam(mb, L(ai, bi, ZT), L(-ai, bi, ZT), rw, rh, ridge_mat)
    beam(mb, L(-ai, bi, ZT), L(-ai, -bi, ZT), rw, rh, ridge_mat)


# ------------------------------------------------------------------ ortho decomposition
def decompose_ortho(poly, tol=0.9):
    """Split an axis-aligned orthogonal polygon into disjoint rectangles (x0,y0,x1,y1).
    Coordinates are clustered with a small tolerance (OSM walls are not perfectly square)."""
    poly = [(p[0], p[1]) for p in poly]

    def cluster(vals, tol):
        vals = sorted(vals)
        groups = []; cur = [vals[0]]
        for v in vals[1:]:
            if v - cur[-1] <= tol:
                cur.append(v)
            else:
                groups.append(sum(cur) / len(cur)); cur = [v]
        groups.append(sum(cur) / len(cur))
        return groups
    xs = cluster([p[0] for p in poly], tol)
    ys = cluster([p[1] for p in poly], tol)
    if len(xs) > 10 or len(ys) > 10:
        return []
    cells = set()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx = (xs[i] + xs[i + 1]) / 2; cy = (ys[j] + ys[j + 1]) / 2
            if pip(cx, cy, poly):
                cells.add((i, j))
    if not cells:
        return []
    # merge horizontally along x within each row
    used = set(); rects = []
    for (i, j) in sorted(cells, key=lambda c: (c[1], c[0])):
        if (i, j) in used: continue
        i2 = i
        while (i2 + 1, j) in cells and (i2 + 1, j) not in used:
            i2 += 1
        for k in range(i, i2 + 1): used.add((k, j))
        rects.append((xs[i], ys[j], xs[i2 + 1], ys[j + 1]))
    # merge vertically rects with same x-range (repeat until stable)
    changed = True
    while changed:
        changed = False
        rects.sort(key=lambda r: (r[0], r[1]))
        merged = []
        for r in rects:
            hit = False
            for mi, p in enumerate(merged):
                if abs(p[0] - r[0]) < 1e-3 and abs(p[2] - r[2]) < 1e-3 and abs(p[3] - r[1]) < 1e-3:
                    merged[mi] = (p[0], p[1], p[2], r[3]); hit = True; changed = True; break
            if not hit:
                merged.append(r)
        rects = merged
    tot = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rects)
    if abs(tot - abs(sarea(poly))) > 0.06 * max(1.0, abs(sarea(poly))):
        return []
    return rects


def add_pitched_roof(mb, b, z_eave, kind='red', ribs=True):
    """Overlay terracotta hipped roof(s) on a dorm / expert apartment / north residence."""
    mat = '红陶瓦' if kind == 'red' else ('红陶瓦_阴' if kind == 'deep' else '红陶瓦_亮')
    rib_mat = '红陶瓦_亮' if kind == 'red' else ('红陶瓦' if kind == 'deep' else '红陶瓦_亮')
    ridge_mat = '红陶瓦_脊'
    foot = ensure_ccw(b['footprint'])
    rects = decompose_ortho(foot)
    n = len(rects)
    if n == 0 or n > 4:
        # non-orthogonal (e.g. 凤凰居11-13 fan slab): use oriented bounding rectangle
        cx, cy, w, d, ang = min_area_rect(foot)
        if w < d: w, d = d, w; ang += math.pi / 2
        ridge = z_eave + min(6.8, 0.36 * d + 1.4)
        hip_roof(mb, cx, cy, w, d, ang, z_eave, ridge, oh=1.05, mat=mat, rib_mat=rib_mat, ridge_mat=ridge_mat, ribs=ribs, rib_spacing=1.05)
        return [(cx, cy, w, d, ang, ridge)]
    out = []
    for (x0, y0, x1, y1) in rects:
        w = x1 - x0; d = y1 - y0
        if min(w, d) < 4.0:
            continue
        cx = (x0 + x1) / 2; cy = (y0 + y1) / 2
        if w < d:
            w, d = d, w; ang = math.pi / 2
            # dimensions swap: ridge along y
        else:
            ang = 0.0
        ridge = z_eave + min(6.4, 0.36 * d + 0.9)
        hip_roof(mb, cx, cy, w, d, ang, z_eave, ridge, oh=1.0, mat=mat, rib_mat=rib_mat, ridge_mat=ridge_mat, ribs=ribs, rib_spacing=0.98)
        out.append((cx, cy, w, d, ang, ridge))
    return out
