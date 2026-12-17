"""Shared geometry + material toolkit for the Jinan campus build (runs inside Blender)."""
import bpy, bmesh, math, random
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

# ============================================================================ geo helpers
def sarea(poly):
    return 0.5 * sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                     for i in range(len(poly)))


def ensure_ccw(poly):
    poly = [tuple(p[:2]) for p in poly]
    if sarea(poly) < 0:
        poly = list(reversed(poly))
    return poly


def pip(x, y, poly):
    c = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def poly_dist(x, y, poly):
    if pip(x, y, poly):
        return 0.0
    return min(seg_dist(x, y, poly[i][0], poly[i][1], poly[(i + 1) % len(poly)][0], poly[(i + 1) % len(poly)][1])
               for i in range(len(poly)))


def centroid(poly):
    a = sarea(poly)
    if abs(a) < 1e-9:
        return (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
    cx = cy = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        f = x1 * y2 - x2 * y1
        cx += (x1 + x2) * f; cy += (y1 + y2) * f
    return (cx / (6 * a), cy / (6 * a))


def offset_poly(poly, d):
    """Miter-offset a simple CCW polygon (positive d = outward)."""
    n = len(poly); out = []
    for i in range(n):
        p0 = poly[i - 1]; p1 = poly[i]; p2 = poly[(i + 1) % n]
        e1 = (p1[0] - p0[0], p1[1] - p0[1]); e2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1 = math.hypot(*e1) or 1e-6; l2 = math.hypot(*e2) or 1e-6
        n1 = (e1[1] / l1, -e1[0] / l1); n2 = (e2[1] / l2, -e2[0] / l2)
        bx, by = n1[0] + n2[0], n1[1] + n2[1]
        bl = math.hypot(bx, by)
        if bl < 1e-6:
            bx, by, bl = n1[0], n1[1], 1.0
        bx /= bl; by /= bl
        den = max(0.4, bx * n1[0] + by * n1[1])
        out.append((p1[0] + bx * d / den, p1[1] + by * d / den))
    return out


def inset_poly(poly, d):
    """Safely inset; falls back to centroid scaling if the miter collapses."""
    a = abs(sarea(poly))
    p2 = offset_poly(poly, -d)
    if sarea(p2) < max(1.0, 0.25 * a):
        c = centroid(poly)
        k = max(0.2, 1.0 - 2.0 * d / max(1.0, math.sqrt(a)))
        p2 = [(c[0] + (p[0] - c[0]) * k, c[1] + (p[1] - c[1]) * k) for p in poly]
    return p2


def triangulate(poly):
    """Triangulate a CCW simple polygon, returns index triplets (CCW)."""
    if len(poly) < 3:
        return []
    try:
        res = tessellate_polygon([[Vector((p[0], p[1], 0.0)) for p in poly]])
        tris = []
        for t in res:
            a, b, c = int(t[0]), int(t[1]), int(t[2])
            if a >= len(poly) or b >= len(poly) or c >= len(poly):
                continue
            ar = (poly[b][0] - poly[a][0]) * (poly[c][1] - poly[a][1]) - (poly[b][1] - poly[a][1]) * (poly[c][0] - poly[a][0])
            if abs(ar) < 1e-9:
                continue
            tris.append((a, b, c) if ar > 0 else (a, c, b))
        if tris:
            return tris
    except Exception:
        pass
    # fallback fan
    return [(0, i, i + 1) for i in range(1, len(poly) - 1)]


def rot2(x, y, ang):
    c, s = math.cos(ang), math.sin(ang)
    return (x * c - y * s, x * s + y * c)


def rect_pts(cx, cy, w, h, ang=0.0):
    pts = [(cx + rot2(x, y, ang)[0], cy + rot2(x, y, ang)[1]) for x, y in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    return pts


def convex_hull(points):
    pts = sorted(set((round(p[0], 4), round(p[1], 4)) for p in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def min_area_rect(poly):
    """Returns (cx, cy, w, h, angle) of the minimum-area bounding rectangle."""
    hp = convex_hull(poly)
    if len(hp) < 3:
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(xs) - min(xs), max(ys) - min(ys), 0.0)
    best = None
    for i in range(len(hp)):
        x1, y1 = hp[i]; x2, y2 = hp[(i + 1) % len(hp)]
        ang = math.atan2(y2 - y1, x2 - x1)
        c, s = math.cos(-ang), math.sin(-ang)
        us = [x * c - y * s for x, y in hp]; vs = [x * s + y * c for x, y in hp]
        w = max(us) - min(us); h = max(vs) - min(vs)
        if best is None or w * h < best[2] * best[3]:
            cu = (max(us) + min(us)) / 2; cv = (max(vs) + min(vs)) / 2
            cx = cu * math.cos(ang) - cv * math.sin(ang); cy = cu * math.sin(ang) + cv * math.cos(ang)
            best = (cx, cy, w, h, ang)
    return best


def ribbon(polyline, width, z):
    """Return list of quads (list of 4 (x,y,z)) for a polyline ribbon, mitered."""
    hw = width / 2.0
    n = len(polyline)
    L = []; R = []
    for i in range(n):
        if i == 0:
            dx, dy = polyline[1][0] - polyline[0][0], polyline[1][1] - polyline[0][1]
            nl = (-dy, dx); nlen = math.hypot(*nl) or 1
            lx, ly = nl[0] / nlen * hw, nl[1] / nlen * hw
        elif i == n - 1:
            dx, dy = polyline[-1][0] - polyline[-2][0], polyline[-1][1] - polyline[-2][1]
            nl = (-dy, dx); nlen = math.hypot(*nl) or 1
            lx, ly = nl[0] / nlen * hw, nl[1] / nlen * hw
        else:
            d1 = (polyline[i][0] - polyline[i - 1][0], polyline[i][1] - polyline[i - 1][1])
            d2 = (polyline[i + 1][0] - polyline[i][0], polyline[i + 1][1] - polyline[i][1])
            l1 = math.hypot(*d1) or 1e-6; l2 = math.hypot(*d2) or 1e-6
            n1 = (-d1[1] / l1, d1[0] / l1); n2 = (-d2[1] / l2, d2[0] / l2)
            bx, by = n1[0] + n2[0], n1[1] + n2[1]
            bl = math.hypot(bx, by)
            if bl < 1e-6:
                bx, by, bl = n1[0], n1[1], 1.0
            bx /= bl; by /= bl
            den = max(0.45, bx * n1[0] + by * n1[1])
            lx, ly = bx * hw / den, by * hw / den
        x, y = polyline[i]
        L.append((x + lx, y + ly)); R.append((x - lx, y - ly))
    quads = []
    for i in range(n - 1):
        a = (L[i][0], L[i][1], z); b = (R[i][0], R[i][1], z)
        c = (R[i + 1][0], R[i + 1][1], z); d = (L[i + 1][0], L[i + 1][1], z)
        if math.hypot(a[0] - d[0], a[1] - d[1]) + math.hypot(b[0] - c[0], b[1] - c[1]) < 0.05:
            continue
        quads.append((a, b, c, d))
    return quads


def resample(line, step, offset=0.0, start=0.0, end=None):
    """Resample a polyline at step metres; returns [(x,y,tangent_unit)] optionally offset to the left."""
    out = []
    seglen = [math.hypot(line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1]) for i in range(len(line) - 1)]
    total = sum(seglen)
    if total < step:
        return out
    end = total if end is None else min(end, total)
    d = start
    while d <= end:
        acc = 0.0
        for i, sl in enumerate(seglen):
            if acc + sl >= d and sl > 1e-6:
                t = (d - acc) / sl
                x = line[i][0] + (line[i + 1][0] - line[i][0]) * t
                y = line[i][1] + (line[i + 1][1] - line[i][1]) * t
                dx = (line[i + 1][0] - line[i][0]) / sl; dy = (line[i + 1][1] - line[i][1]) / sl
                out.append((x - dy * offset, y + dx * offset, dx, dy))
                break
            acc += sl
        d += step
    return out


# ============================================================================ mesh builder
class MB:
    """Accumulates polygons with material names into one Blender mesh."""

    def __init__(self):
        self.v = []; self.f = []; self.mi = []; self.matnames = []; self.smooth = []

    def _mat(self, name):
        if name not in self.matnames:
            self.matnames.append(name)
        return self.matnames.index(name)

    def face(self, pts, mat, smooth=False):
        n = len(pts)
        if n < 3:
            return
        i0 = len(self.v)
        self.v.extend((float(p[0]), float(p[1]), float(p[2])) for p in pts)
        self.f.append(tuple(range(i0, i0 + n)))
        self.mi.append(self._mat(mat))
        self.smooth.append(bool(smooth))

    def tris_from(self, poly, z, mat, up=True, smooth=False):
        for a, b, c in triangulate(poly):
            pts = [(poly[a][0], poly[a][1], z), (poly[b][0], poly[b][1], z), (poly[c][0], poly[c][1], z)]
            if not up:
                pts.reverse()
            self.face(pts, mat, smooth)

    def prism(self, poly, z0, z1, side_mat, top_mat=None, bottom_mat=None, smooth=False):
        n = len(poly)
        for i in range(n):
            a = poly[i]; b = poly[(i + 1) % n]
            self.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], side_mat, smooth)
        if top_mat:
            self.tris_from(poly, z1, top_mat)
        if bottom_mat:
            self.tris_from(poly, z0, bottom_mat, up=False)

    def box(self, cx, cy, z0, w, d, h, mat, ang=0.0, top_mat=None, bottom=False):
        pts = rect_pts(cx, cy, w, d, ang)
        self.prism(pts, z0, z0 + h, mat, top_mat or mat, mat if bottom else None)

    def box_between(self, a, b, z0, z1, w, mat, top_mat=None):
        """Oriented box whose long axis runs from point a to b (2D)."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 1e-4:
            return
        ang = math.atan2(dy, dx)
        cx = (a[0] + b[0]) / 2; cy = (a[1] + b[1]) / 2
        self.box(cx, cy, z0, L, w, z1 - z0, mat, ang, top_mat)

    def cylinder(self, cx, cy, z0, z1, r, mat, n=16, top_mat=None, r_top=None, bottom=False):
        r_top = r if r_top is None else r_top
        ring0 = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        ring1 = [(cx + r_top * math.cos(2 * math.pi * i / n), cy + r_top * math.sin(2 * math.pi * i / n)) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            self.face([(ring0[i][0], ring0[i][1], z0), (ring0[j][0], ring0[j][1], z0),
                       (ring1[j][0], ring1[j][1], z1), (ring1[i][0], ring1[i][1], z1)], mat, smooth=True)
        if top_mat:
            self.face([(p[0], p[1], z1) for p in ring1], top_mat)
        if bottom:
            self.face([(p[0], p[1], z0) for p in reversed(ring0)], mat)

    def segment(self, p0, p1, r0, r1, mat, n=6, caps=False):
        """3D tapered cylinder between two 3D points."""
        a = Vector(p0); b = Vector(p1)
        axis = b - a
        L = axis.length
        if L < 1e-5:
            return
        axis.normalize()
        up = Vector((0, 0, 1)) if abs(axis.z) < 0.95 else Vector((1, 0, 0))
        u = axis.cross(up).normalized(); v = axis.cross(u).normalized()
        ra = []; rb = []
        for i in range(n):
            th = 2 * math.pi * i / n
            ra.append(a + (u * math.cos(th) + v * math.sin(th)) * r0)
            rb.append(b + (u * math.cos(th) + v * math.sin(th)) * r1)
        for i in range(n):
            j = (i + 1) % n
            self.face([ra[i], ra[j], rb[j], rb[i]], mat, smooth=True)
        if caps:
            self.face([ra[i] for i in reversed(range(n))], mat)
            self.face([rb[i] for i in range(n)], mat)

    def disc(self, center, normal, radius, mat, n=24):
        c = Vector(center); nrm = Vector(normal).normalized()
        up = Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((1, 0, 0))
        u = nrm.cross(up).normalized(); v = nrm.cross(u).normalized()
        pts = [c + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * radius for i in range(n)]
        self.face([tuple(p) for p in pts], mat)

    def append(self, other):
        i0 = len(self.v)
        self.v.extend(other.v)
        for f in other.f:
            self.f.append(tuple(i + i0 for i in f))
        for m in other.mi:
            self.matnames.append(other.matnames[m]) if False else None
        # merge material indices properly
        mm = []
        for m in other.mi:
            nm = other.matnames[m]
            if nm not in self.matnames:
                self.matnames.append(nm)
            mm.append(self.matnames.index(nm))
        self.mi.extend(mm)
        self.smooth.extend(other.smooth)

    def to_object(self, name, collection, props=None):
        me = bpy.data.meshes.new(name + '_mesh')
        me.from_pydata(self.v, [], self.f)
        me.update()
        for i, mn in enumerate(self.matnames):
            mat = bpy.data.materials.get(mn)
            if mat is None:
                mat = get_missing_material(mn)
            me.materials.append(mat)
        if self.mi:
            me.polygons.foreach_set('material_index', self.mi)
        if any(self.smooth):
            me.polygons.foreach_set('use_smooth', self.smooth)
        me.update()
        ob = bpy.data.objects.new(name, me)
        collection.objects.link(ob)
        if props:
            for k, v in props.items():
                if isinstance(v, int) and not (-2147483648 <= v <= 2147483647):
                    v = str(v)
                ob[k] = v
        return ob


# ============================================================================ materials
_MAT_DEFS = {}


def _register_materials():
    D = {
        '石材_米白': dict(c=(0.62, 0.53, 0.39), r=0.82, noise=0.04, bump=0.15),
        '石材_浅灰': dict(c=(0.46, 0.47, 0.44), r=0.82, noise=0.035, bump=0.12),
        '石材_白': dict(c=(0.74, 0.73, 0.67), r=0.52, noise=0.02, bump=0.08),
        '石材_暖灰': dict(c=(0.44, 0.40, 0.34), r=0.84, noise=0.035, bump=0.15),
        '石材_基座': dict(c=(0.22, 0.20, 0.175), r=0.74, noise=0.035, bump=0.2),
        '墙_米黄': dict(c=(0.60, 0.47, 0.30), r=0.86, noise=0.04, bump=0.18),
        '砖_暖': dict(c=(0.36, 0.17, 0.10), r=0.9, noise=0.055, bump=0.3),
        '砖_米': dict(c=(0.48, 0.34, 0.21), r=0.9, noise=0.055, bump=0.3),
        '砖_红': dict(c=(0.36, 0.10, 0.06), r=0.88, noise=0.04, bump=0.25),
        '白色金属': dict(c=(0.76, 0.78, 0.77), r=0.33, m=0.45, noise=0.01),
        '浅灰金属': dict(c=(0.55, 0.57, 0.58), r=0.36, m=0.55),
        '深灰合金': dict(c=(0.045, 0.055, 0.062), r=0.32, m=0.82, noise=0.015),
        '玻璃_蓝灰': dict(c=(0.025, 0.070, 0.125), r=0.08, m=0.3, noise=0.015, emit=(0.012, 0.032, 0.06), es=0.22),
        '玻璃_深': dict(c=(0.012, 0.030, 0.065), r=0.07, m=0.30, emit=(0.01, 0.025, 0.05), es=0.22),
        '玻璃_暖': dict(c=(0.42, 0.26, 0.12), r=0.16, m=0.25, emit=(0.9, 0.55, 0.25), es=2.2),
        '玻璃_天': dict(c=(0.045, 0.12, 0.23), r=0.06, m=0.3, emit=(0.02, 0.06, 0.13), es=0.35),
        '窗框_铝': dict(c=(0.63, 0.65, 0.67), r=0.3, m=0.8),
        '窗框_深灰': dict(c=(0.03, 0.035, 0.042), r=0.4, m=0.55),
        '窗框_白': dict(c=(0.77, 0.77, 0.74), r=0.42, m=0.15),
        '屋顶_灰': dict(c=(0.065, 0.075, 0.085), r=0.86, noise=0.05, bump=0.25),
        '屋顶_浅': dict(c=(0.23, 0.24, 0.25), r=0.86, noise=0.04, bump=0.2),
        '屋顶_压顶': dict(c=(0.5, 0.49, 0.45), r=0.76, noise=0.02),
        '屋顶_设备': dict(c=(0.24, 0.26, 0.28), r=0.48, m=0.55, noise=0.02),
        '设备_百叶': dict(c=(0.025, 0.03, 0.035), r=0.62, m=0.3),
        '铜_金': dict(c=(0.58, 0.36, 0.085), r=0.3, m=1.0),
        '铜_青铜': dict(c=(0.09, 0.06, 0.03), r=0.4, m=0.95, noise=0.03),
        '铜_暗': dict(c=(0.22, 0.14, 0.06), r=0.5, m=0.85),
        '山大红': dict(c=(0.30, 0.026, 0.022), r=0.48, noise=0.035, bump=0.25),
        '红漆': dict(c=(0.42, 0.045, 0.035), r=0.6),
        '旗_红': dict(c=(0.5, 0.02, 0.016), r=0.7),
        '旗_黄': dict(c=(0.8, 0.55, 0.1), r=0.6),
        '沥青': dict(c=(0.028, 0.031, 0.036), r=0.95, noise=0.08, bump=0.45),
        '沥青_校外': dict(c=(0.052, 0.056, 0.062), r=0.95, noise=0.08, bump=0.35),
        '铺装_广场': dict(c=(0.30, 0.275, 0.22), r=0.86, noise=0.075, bump=0.3),
        '铺装_轴线': dict(c=(0.52, 0.44, 0.31), r=0.8, noise=0.05, bump=0.2),
        '铺装_浅': dict(c=(0.47, 0.435, 0.37), r=0.86, noise=0.05, bump=0.2),
        '铺装_步道': dict(c=(0.30, 0.27, 0.225), r=0.88, noise=0.06, bump=0.25),
        '铺装_深': dict(c=(0.15, 0.145, 0.14), r=0.86, noise=0.04, bump=0.2),
        '路缘石': dict(c=(0.50, 0.49, 0.46), r=0.8),
        '草坪': dict(c=(0.062, 0.135, 0.038), r=0.96, noise=0.12, bump=0.35),
        '草坪_深': dict(c=(0.032, 0.08, 0.028), r=0.96, noise=0.1, bump=0.3),
        '草坪_黄': dict(c=(0.13, 0.145, 0.05), r=0.95, noise=0.1, bump=0.3),
        '花境': dict(c=(0.26, 0.055, 0.09), r=0.9, noise=0.08),
        '花境_金': dict(c=(0.50, 0.30, 0.07), r=0.9, noise=0.06),
        '土地': dict(c=(0.19, 0.14, 0.09), r=0.95, noise=0.08, bump=0.4),
        '水_蓝绿': dict(c=(0.010, 0.060, 0.070), r=0.05, m=0.22, emit=(0.015, 0.05, 0.065), es=0.55, water=True),
        '水_喷泉': dict(c=(0.55, 0.75, 0.82), r=0.1, m=0.1, emit=(0.45, 0.68, 0.8), es=0.4),
        '塑胶跑道': dict(c=(0.28, 0.06, 0.04), r=0.9, noise=0.045, bump=0.25),
        '球场_蓝': dict(c=(0.035, 0.095, 0.18), r=0.9, noise=0.045, bump=0.2),
        '球场_绿': dict(c=(0.045, 0.13, 0.07), r=0.9, noise=0.045),
        '球场_红': dict(c=(0.27, 0.07, 0.048), r=0.9, noise=0.04),
        '运动场草': dict(c=(0.045, 0.125, 0.042), r=0.95, noise=0.09, bump=0.2),
        '运动场草_浅': dict(c=(0.07, 0.16, 0.05), r=0.95, noise=0.09, bump=0.2),
        '标线_白': dict(c=(0.78, 0.78, 0.74), r=0.62),
        '金属_灰': dict(c=(0.28, 0.30, 0.32), r=0.38, m=0.8),
        '校外_墙': dict(c=(0.29, 0.30, 0.31), r=0.9),
        '校外_墙2': dict(c=(0.34, 0.335, 0.33), r=0.9),
        '校外_墙3': dict(c=(0.245, 0.265, 0.285), r=0.9),
        '校外_屋顶': dict(c=(0.12, 0.135, 0.15), r=0.9),
        '校外_地面': dict(c=(0.15, 0.165, 0.13), r=0.95, noise=0.07, bump=0.3),
        '树池': dict(c=(0.12, 0.085, 0.05), r=0.95, noise=0.06, bump=0.3),
        '树干': dict(c=(0.11, 0.075, 0.045), r=0.95, noise=0.06, bump=0.4),
        '树叶_法桐': dict(c=(0.040, 0.110, 0.024), r=0.9, noise=0.18, bump=0.5),
        '树叶_法桐_浅': dict(c=(0.085, 0.185, 0.035), r=0.9, noise=0.18, bump=0.5),
        '树叶_国槐': dict(c=(0.022, 0.075, 0.018), r=0.9, noise=0.14, bump=0.45),
        '树叶_银杏': dict(c=(0.35, 0.25, 0.028), r=0.9, noise=0.16, bump=0.45),
        '树叶_银杏_绿': dict(c=(0.10, 0.16, 0.028), r=0.9, noise=0.16, bump=0.45),
        '树叶_晚樱': dict(c=(0.40, 0.115, 0.19), r=0.9, noise=0.16, bump=0.4),
        '树叶_晚樱_浅': dict(c=(0.62, 0.27, 0.34), r=0.9, noise=0.16, bump=0.4),
        '灌木_绿': dict(c=(0.075, 0.17, 0.045), r=0.95, noise=0.1, bump=0.3),
        '雕塑_不锈钢': dict(c=(0.6, 0.62, 0.63), r=0.22, m=1.0),
        '雕塑_白': dict(c=(0.78, 0.78, 0.76), r=0.45),
        '灯_暖': dict(c=(1.0, 0.75, 0.42), r=0.3, emit=(1.0, 0.66, 0.3), es=6.0),
        '水晶_蓝': dict(c=(0.25, 0.55, 0.7), r=0.1, m=0.3, emit=(0.2, 0.5, 0.7), es=0.6),
        # ---------------- Qingdao additions: terracotta, stone, sea-blue glass, bronze
        '红陶瓦': dict(c=(0.235, 0.048, 0.026), r=0.72, noise=0.04, bump=0.30, nscale=0.45),
        '红陶瓦_亮': dict(c=(0.305, 0.070, 0.037), r=0.70, noise=0.035, bump=0.26, nscale=0.45),
        '红陶瓦_阴': dict(c=(0.165, 0.032, 0.019), r=0.78, noise=0.035, bump=0.26, nscale=0.45),
        '红陶瓦_脊': dict(c=(0.105, 0.021, 0.013), r=0.62, noise=0.03, bump=0.18),
        '灰瓦': dict(c=(0.085, 0.095, 0.11), r=0.72, noise=0.045, bump=0.22, nscale=0.8),
        '灰瓦_脊': dict(c=(0.045, 0.052, 0.065), r=0.62),
        '石材_馆白': dict(c=(0.60, 0.545, 0.45), r=0.56, noise=0.04, bump=0.14),
        '石材_馆暖': dict(c=(0.46, 0.36, 0.245), r=0.66, noise=0.045, bump=0.18),
        '石材_米白清': dict(c=(0.62, 0.585, 0.515), r=0.52, noise=0.025, bump=0.10),
        '石材_基座深': dict(c=(0.18, 0.165, 0.14), r=0.72, noise=0.05, bump=0.22),
        '石材_线脚': dict(c=(0.735, 0.675, 0.555), r=0.5, noise=0.025, bump=0.1),
        '陶土_墙': dict(c=(0.25, 0.105, 0.058), r=0.86, noise=0.055, bump=0.26, nscale=0.6),
        '暖灰_墙': dict(c=(0.265, 0.235, 0.195), r=0.88, noise=0.05, bump=0.22, nscale=0.6),
        '米白_墙': dict(c=(0.50, 0.445, 0.36), r=0.82, noise=0.04, bump=0.16, nscale=0.6),
        '浅灰_墙': dict(c=(0.34, 0.34, 0.32), r=0.82, noise=0.035, bump=0.13, nscale=0.6),
        '博物馆白': dict(c=(0.74, 0.735, 0.68), r=0.36, noise=0.012, bump=0.05),
        '玻璃_深蓝': dict(c=(0.015, 0.048, 0.135), r=0.07, m=0.35, noise=0.015, emit=(0.012, 0.035, 0.10), es=0.20),
        '玻璃_蓝幕': dict(c=(0.020, 0.060, 0.145), r=0.075, m=0.35, noise=0.02, emit=(0.012, 0.04, 0.09), es=0.22),
        '玻璃_青': dict(c=(0.032, 0.09, 0.155), r=0.08, m=0.32, noise=0.02, emit=(0.018, 0.05, 0.09), es=0.22),
        '玻璃_美术馆天窗': dict(c=(0.04, 0.11, 0.20), r=0.07, m=0.3, emit=(0.02, 0.055, 0.11), es=0.25),
        '铜板_竹简': dict(c=(0.36, 0.205, 0.060), r=0.40, m=0.60, noise=0.035, bump=0.2),
        '铜板_亮': dict(c=(0.60, 0.375, 0.10), r=0.33, m=0.78, noise=0.03, bump=0.12),
        '铜板_暗': dict(c=(0.08, 0.05, 0.02), r=0.5, m=0.7),
        '铜_青绿': dict(c=(0.045, 0.17, 0.14), r=0.55, m=0.45),
        '帆白': dict(c=(0.78, 0.80, 0.82), r=0.36, m=0.10, noise=0.012, bump=0.05),
        '帆银': dict(c=(0.58, 0.62, 0.68), r=0.33, m=0.22, noise=0.015, bump=0.05),
        '帆肋': dict(c=(0.86, 0.87, 0.88), r=0.3, m=0.18),
        '天窗蓝': dict(c=(0.022, 0.065, 0.14), r=0.07, m=0.3, emit=(0.015, 0.045, 0.10), es=0.25),
        '木_暖': dict(c=(0.28, 0.16, 0.07), r=0.72, noise=0.05, bump=0.15),
        '草地_亮': dict(c=(0.065, 0.145, 0.04), r=0.96, noise=0.11, bump=0.3),
        '草坪_新绿': dict(c=(0.08, 0.17, 0.045), r=0.96, noise=0.1, bump=0.3),
        '花_樱粉': dict(c=(0.60, 0.20, 0.29), r=0.9, noise=0.08),
        '花_樱浅': dict(c=(0.80, 0.48, 0.54), r=0.9, noise=0.08),
        '花_连翘': dict(c=(0.66, 0.43, 0.045), r=0.9, noise=0.08),
        '花_玉兰': dict(c=(0.82, 0.76, 0.68), r=0.9, noise=0.07),
        '花_紫': dict(c=(0.30, 0.12, 0.36), r=0.9, noise=0.08),
        '花_红': dict(c=(0.48, 0.06, 0.055), r=0.9, noise=0.08),
        '花_黄': dict(c=(0.72, 0.52, 0.06), r=0.9, noise=0.07),
        '树叶_新绿': dict(c=(0.080, 0.175, 0.034), r=0.9, noise=0.16, bump=0.45),
        '树叶_国槐_春': dict(c=(0.050, 0.125, 0.028), r=0.9, noise=0.14, bump=0.4),
        '树叶_玉兰': dict(c=(0.055, 0.12, 0.03), r=0.9, noise=0.14, bump=0.4),
        '花瓣_白': dict(c=(0.86, 0.82, 0.78), r=0.85),
        '树叶_松': dict(c=(0.018, 0.06, 0.042), r=0.9, noise=0.12, bump=0.35),
        '树叶_松_浅': dict(c=(0.030, 0.085, 0.045), r=0.9, noise=0.12, bump=0.35),
        '海_蓝': dict(c=(0.012, 0.065, 0.11), r=0.08, m=0.25, water=True),
        '铺装_米石': dict(c=(0.39, 0.35, 0.285), r=0.84, noise=0.055, bump=0.22),
        '铺装_暖灰': dict(c=(0.275, 0.25, 0.215), r=0.86, noise=0.05, bump=0.2),
        '铺装_红陶': dict(c=(0.36, 0.16, 0.085), r=0.86, noise=0.05, bump=0.2),
        '铺装_浅蓝灰': dict(c=(0.28, 0.31, 0.32), r=0.84, noise=0.045, bump=0.18),
        '铺装_深蓝灰': dict(c=(0.065, 0.085, 0.105), r=0.84, noise=0.045, bump=0.18),
        '木栈道': dict(c=(0.30, 0.19, 0.095), r=0.82, noise=0.06, bump=0.22),
        '灯_青光': dict(c=(0.65, 0.86, 0.95), r=0.2, m=0.1, emit=(0.55, 0.8, 1.0), es=2.0),
        '帆缝': dict(c=(0.40, 0.44, 0.48), r=0.32, m=0.25),
    }
    _MAT_DEFS.update(D)


def get_missing_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    if bs:
        bs.inputs['Base Color'].default_value = (0.6, 0.1, 0.6, 1)
    return m


def setup_materials():
    _register_materials()
    for name, d in _MAT_DEFS.items():
        if name in bpy.data.materials:
            continue
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        bs = nt.nodes.get('Principled BSDF')
        col = d['c']
        bs.inputs['Base Color'].default_value = (col[0], col[1], col[2], 1.0)
        bs.inputs['Roughness'].default_value = d.get('r', 0.6)
        bs.inputs['Metallic'].default_value = d.get('m', 0.0)
        if 'emit' in d:
            bs.inputs['Emission Color'].default_value = (*d['emit'], 1.0)
            bs.inputs['Emission Strength'].default_value = d.get('es', 1.0)
        if d.get('noise', 0) > 0 or d.get('bump', 0) > 0:
            tex = nt.nodes.new('ShaderNodeTexNoise')
            tex.inputs['Scale'].default_value = d.get('nscale', 1.0)
            tex.inputs['Detail'].default_value = 4.0
            tex.inputs['Roughness'].default_value = 0.6
            # object coordinates so the pattern is in metres-ish
            tc = nt.nodes.new('ShaderNodeTexCoord')
            mp = nt.nodes.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = (d.get('nscale', 1.0), d.get('nscale', 1.0), d.get('nscale', 1.0))
            nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
            nt.links.new(mp.outputs['Vector'], tex.inputs['Vector'])
            amp = d.get('noise', 0.04) * 2.0
            ramp = nt.nodes.new('ShaderNodeValToRGB')
            ramp.color_ramp.elements[0].position = 0.32
            ramp.color_ramp.elements[1].position = 0.68
            ramp.color_ramp.elements[0].color = (max(0, col[0] * (1 - amp)), max(0, col[1] * (1 - amp)), max(0, col[2] * (1 - amp)), 1)
            ramp.color_ramp.elements[1].color = (min(1, col[0] * (1 + amp)), min(1, col[1] * (1 + amp)), min(1, col[2] * (1 + amp)), 1)
            nt.links.new(tex.outputs['Fac'], ramp.inputs['Fac'])
            nt.links.new(ramp.outputs['Color'], bs.inputs['Base Color'])
            if d.get('bump', 0) > 0:
                bp = nt.nodes.new('ShaderNodeBump')
                bp.inputs['Strength'].default_value = d['bump']
                bp.inputs['Distance'].default_value = 0.08
                nt.links.new(tex.outputs['Fac'], bp.inputs['Height'])
                nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
        if d.get('water'):
            tex = nt.nodes.new('ShaderNodeTexNoise')
            tex.inputs['Scale'].default_value = 1.4
            tex.inputs['Detail'].default_value = 5.0
            tex.inputs['Distortion'].default_value = 1.2
            tc = nt.nodes.new('ShaderNodeTexCoord')
            nt.links.new(tc.outputs['Object'], tex.inputs['Vector'])
            bp = nt.nodes.new('ShaderNodeBump')
            bp.inputs['Strength'].default_value = 0.25
            bp.inputs['Distance'].default_value = 0.12
            nt.links.new(tex.outputs['Fac'], bp.inputs['Height'])
            nt.links.new(bp.outputs['Normal'], bs.inputs['Normal'])
        m.diffuse_color = (col[0], col[1], col[2], 1.0)
    return _MAT_DEFS


# ============================================================================ text helper
_FONTS = {}


def load_fonts():
    paths = {
        'song': '/System/Library/Fonts/Supplemental/Songti.ttc',
        'hei': '/System/Library/Fonts/STHeiti Medium.ttc',
        'hiragino': '/System/Library/Fonts/Hiragino Sans GB.ttc',
    }
    for k, p in paths.items():
        try:
            f = bpy.data.fonts.load(p)
            try:
                f.pack()
            except Exception:
                pass
            _FONTS[k] = f
        except Exception as e:
            print('font load failed', p, e)
    return _FONTS


def add_text(body, size, loc, mat, coll, rot=(math.pi / 2, 0, 0), font='song', extrude=0.04,
             resolution=2, name=None, align='CENTER'):
    """Create a text mesh, facing -Y by default (mounted on a south facade)."""
    cu = bpy.data.curves.new('TXT_' + (name or body[:8]), 'FONT')
    cu.body = body
    cu.font = _FONTS.get(font) or (_FONTS.get('hei') if _FONTS else None)
    cu.size = size
    cu.align_x = align
    cu.align_y = 'CENTER'
    cu.extrude = extrude
    cu.resolution_u = resolution
    ob = bpy.data.objects.new(name or ('文字_' + body[:10]), cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target='MESH')
    ob = bpy.context.view_layer.objects.active
    ob.select_set(False)
    ob.location = loc
    ob.rotation_euler = rot
    m = bpy.data.materials.get(mat)
    if m:
        ob.data.materials.append(m)
    # move into target collection
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    return ob


def new_collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
    if parent is not None:
        if c.name not in [x.name for x in parent.children]:
            parent.children.link(c)
    elif c.name not in [x.name for x in bpy.context.scene.collection.children]:
        bpy.context.scene.collection.children.link(c)
    return c
