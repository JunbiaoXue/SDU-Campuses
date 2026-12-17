"""Qingdao campus site layers: ground, lawns, water, pitches, roads, trees, furniture, collision.
All coordinates in metres, local east-north plane from data/campus_data.json (OSM, ODbL)."""
import bpy, bmesh, math, random, json
from qingdao_common import (MB, ensure_ccw, sarea, centroid, inset_poly, offset_poly, pip, seg_dist,
                            ribbon, resample, add_text, new_collection, min_area_rect, rect_pts, rot2)
from qingdao_buildings import EF, clearance, QSTYLES

# ------------------------------------------------------------------ registries filled by landmarks
TREE_REQ = []        # (species, x, y, scale)
BLOCK_ZONES = []     # designed plazas / reserved landscape polygons (no automatic trees)
COL_PRISMS = []      # extra collision prisms (poly, height, label)


def reset_registries():
    TREE_REQ.clear(); BLOCK_ZONES.clear(); COL_PRISMS.clear()


def add_tree(sp, x, y, s=1.0):
    TREE_REQ.append((sp, float(x), float(y), float(s)))


def block_zone(poly):
    BLOCK_ZONES.append(ensure_ccw([(p[0], p[1]) for p in poly]))


def add_col(poly, h, label=''):
    COL_PRISMS.append((ensure_ccw([(p[0], p[1]) for p in poly]), float(h), label))


def rect_zone(cx, cy, w, d, ang=0.0):
    return ensure_ccw(rect_pts(cx, cy, w, d, ang))


# ------------------------------------------------------------------ width helpers
ROAD_W = {'trunk': 22.0, 'primary': 16.0, 'secondary': 11.5, 'tertiary': 8.5, 'residential': 6.5,
          'unclassified': 5.6, 'service': 5.4, 'footway': 2.6, 'path': 2.2, 'pedestrian': 4.2,
          'cycleway': 2.0, 'steps': 3.0, 'track': 3.0, 'living_street': 4.5}


def road_width(r):
    w = r.get('width')
    try:
        w = float(w)
        if w > 0:
            return w
    except Exception:
        pass
    hw = r.get('highway', 'service')
    w = ROAD_W.get(hw, 5.0)
    return w


# ============================================================================ ground
def build_ground(data, coll):
    mb = MB()
    R = 3200.0
    mb.face([(-R, -R, -0.08), (R, -R, -0.08), (R, R, -0.08), (-R, R, -0.08)], '校外_地面')
    ground = mb.to_object('场地_周边远景基底', coll, {'说明': '1 BU = 1 m · +X东 +Y北 · 周边郊野/城区基底（示意）'})
    # Aoshan Bay horizon hint: far sea plane east of campus (non-navigable scenery)
    mb = MB()
    mb.face([(980, -3400, -0.05), (4200, -3400, -0.05), (4200, 3600, -0.05), (980, 3600, -0.05)], '海_蓝')
    sea = mb.to_object('远景_鳌山湾海面_示意', coll, {'说明': '东侧远景海面示意，非测绘岸线'})
    # campus lawn base
    mb = MB()
    mb.tris_from(ensure_ccw(data['boundary']), 0.0, '草地_亮')
    camp = mb.to_object('场地_青岛校区地坪_OSM边界', coll, {'osm_boundary_way': 548364981, '说明': 'OSM way 548364981 · 校园地坪（草坪基底）'})
    return [ground, sea, camp]


# ============================================================================ aprons (hard paving around every building)
def build_aprons(data, coll):
    mb = MB()
    n = 0
    for b in data['buildings']:
        if str(b['id']) == '982199335':   # gym polygon in OSM conflates sports ground; custom apron built with landmark
            continue
        foot = ensure_ccw(b['footprint'])
        if abs(sarea(foot)) < 30:
            continue
        try:
            ap = offset_poly(foot, 4.2)
            if abs(sarea(ap)) < abs(sarea(foot)) * 1.02 or len(ap) != len(foot):
                ap = offset_poly(foot, 2.2)
        except Exception:
            continue
        mb.tris_from(ap, 0.010, '铺装_米石' if n % 3 else '铺装_暖灰')
        n += 1
    if mb.f:
        return [mb.to_object('场地_建筑周边散水铺装', coll, {'说明': '各建筑外围 2-4m 硬质铺装带'})]
    return []


# ============================================================================ greens / water / pitches
def build_greens(data, coll):
    objs = []
    mb = MB()
    for g in data['green']:
        poly = ensure_ccw(g['outer'])
        mat = '草坪_深' if g['type'] == 'forest' else ('草坪_新绿' if (int(str(g['id'])) % 2) else '草坪')
        mb.tris_from(poly, 0.024, mat)
    if mb.f:
        objs.append(mb.to_object('景观_草坪林地_OSM绿地', coll, {'说明': 'OSM landuse=grass/forest · 校内 7 处'}))
    mb = MB()
    for w in data['water']:
        poly = ensure_ccw(w['outer'])
        mb.tris_from(poly, 0.060, '水_蓝绿')
        if w.get('name') == '景观湖':
            # stone rim
            rim = offset_poly(poly, 1.1)
            for i in range(len(poly)):
                a, b = poly[i], poly[(i + 1) % len(poly)]
                c, d = rim[(i + 1) % len(rim)], rim[i]
                mb.face([(a[0], a[1], 0.07), (b[0], b[1], 0.07), (c[0], c[1], 0.07), (d[0], d[1], 0.07)], '石材_浅灰')
    if mb.f:
        objs.append(mb.to_object('景观_水面_景观湖与北侧河道', coll, {'说明': 'OSM natural=water · 校内水面 3 处（北端景观湖与河道）'}))
    # parking
    mb = MB()
    for p in data.get('parking', []):
        mb.tris_from(ensure_ccw(p['outer']), 0.030, '铺装_深')
    if mb.f:
        objs.append(mb.to_object('场地_停车场', coll, {'说明': 'OSM amenity=parking · 14 处'}))
    return objs


def _oval_ring(mb, cx, cy, rx, ry, z, mat, n=48, r_in=None, ang=0.0):
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
        p0 = (rx * math.cos(a0), ry * math.sin(a0)); p1 = (rx * math.cos(a1), ry * math.sin(a1))
        if r_in is None:
            q = [rot2(0, 0, ang), rot2(*p0, ang), rot2(*p1, ang)]
            mb.face([(cx + q[0][0], cy + q[0][1], z), (cx + q[1][0], cy + q[1][1], z), (cx + q[2][0], cy + q[2][1], z)], mat)
        else:
            q0 = (rx * r_in * math.cos(a0), ry * r_in * math.sin(a0)); q1 = (rx * r_in * math.cos(a1), ry * r_in * math.sin(a1))
            pts = [rot2(*p, ang) for p in (p0, p1, q1, q0)]
            mb.face([(cx + x, cy + y, z) for x, y in pts], mat)


def _court_lines(mb, cx, cy, w, h, ang, z, lw=0.11, mat='标线_白', mid=True, circle=True, extra=True):
    c, s = math.cos(ang), math.sin(ang)

    def P(u, v):
        return (cx + u * c - v * s, cy + u * s + v * c, z)

    def bar(u0, v0, u1, v1, ww=None):
        ww = lw if ww is None else ww
        mb.face([P(u0, v0), P(u1, v0), P(u1, v0 + ww), P(u0, v0 + ww)], mat)
    # boundary
    bar(-w / 2, -h / 2, w / 2, -h / 2); bar(-w / 2, -h / 2, -w / 2, h / 2 - lw)
    bar(w / 2 - lw, -h / 2, w / 2, h / 2 - lw); bar(-w / 2, h / 2 - lw, w / 2, h / 2 - lw)
    if mid:
        bar(-lw / 2, -h / 2, lw / 2, h / 2)
    if circle:
        r = min(w, h) * 0.16
        n = 28
        for i in range(n):
            a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
            p0 = (cx + (r * math.cos(a0)) * c - (r * math.sin(a0)) * s, cy + (r * math.cos(a0)) * s + (r * math.sin(a0)) * c)
            p1 = (cx + (r * math.cos(a1)) * c - (r * math.sin(a1)) * s, cy + (r * math.cos(a1)) * s + (r * math.sin(a1)) * c)
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L * lw * 0.5, dx / L * lw * 0.5
            mb.face([(p0[0] - nx, p0[1] - ny, z), (p1[0] - nx, p1[1] - ny, z), (p1[0] + nx, p1[1] + ny, z), (p0[0] + nx, p0[1] + ny, z)], mat)
    if extra and w > 12 and h > 12:
        # penalty-box hints
        for sgn in (-1, 1):
            bar(-w * 0.14, sgn * (h / 2 - lw) - (0.0 if sgn > 0 else h * 0.16), w * 0.14, sgn * (h / 2 - lw) - (0.0 if sgn > 0 else h * 0.16), lw)
            bar(sgn * w * 0.14 - lw / 2, sgn * (h / 2 - lw) - (0.0 if sgn > 0 else h * 0.16), sgn * w * 0.14 + lw / 2, sgn * (h / 2 - lw), lw)


def build_pitches(data, coll):
    mb = MB(); mb_lines = MB()
    for p in data['pitches']:
        outer = ensure_ccw(p['outer'])
        sport = p.get('sport', '')
        area = p.get('area', 0.0)
        cx, cy, w, h, ang = min_area_rect(outer)
        if sport == 'soccer':
            mb.tris_from(outer, 0.045, '运动场草')
            _court_lines(mb_lines, cx, cy, w - 2.0, h - 2.0, ang, 0.056, lw=0.14)
            # centre spot line stripes
            if area > 6000:
                for k in range(-3, 4):
                    xx = cx + k * (w / 8.5) * math.cos(ang) - 0 * math.sin(ang)
                    pass
        elif sport == 'basketball':
            mb.tris_from(outer, 0.045, '球场_蓝' if (int(str(p['id'])) % 2) else '球场_红')
            _court_lines(mb_lines, cx, cy, w - 1.0, h - 1.0, ang, 0.055, lw=0.09, circle=True, extra=True)
        elif sport == 'tennis':
            mb.tris_from(outer, 0.045, '球场_绿')
            _court_lines(mb_lines, cx, cy, w - 1.4, h - 1.4, ang, 0.055, lw=0.09, mid=True, circle=False, extra=True)
        elif sport == 'badminton':
            mb.tris_from(outer, 0.045, '球场_红')
            _court_lines(mb_lines, cx, cy, w - 0.6, h - 0.6, ang, 0.055, lw=0.07, mid=False, circle=False, extra=False)
        elif sport == 'volleyball':
            mb.tris_from(outer, 0.045, '球场_蓝')
            _court_lines(mb_lines, cx, cy, w - 1.2, h - 1.2, ang, 0.055, lw=0.09, mid=True, circle=False, extra=False)
        else:
            if area > 9000:
                # stadium: red track ring around green infield
                mb.tris_from(outer, 0.045, '塑胶跑道')
                inner = inset_poly(outer, 7.2)
                mb.tris_from(inner, 0.052, '运动场草')
                icx, icy, iw, ih, iang = min_area_rect(inner)
                _court_lines(mb_lines, icx, icy, iw - 1.5, ih - 1.5, iang, 0.060, lw=0.16)
            else:
                mb.tris_from(outer, 0.045, '球场_绿' if (int(str(p['id'])) % 2) else '铺装_浅蓝灰')
                _court_lines(mb_lines, cx, cy, w - 1.4, h - 1.4, ang, 0.055, lw=0.1, circle=True, extra=True)
    objs = []
    if mb.f:
        objs.append(mb.to_object('运动场_41片场地_足球篮球网球排球', coll, {'说明': 'OSM leisure=pitch · 41 片运动场地'}))
    if mb_lines.f:
        objs.append(mb.to_object('运动场_场地标线', coll, {'说明': '球场白线/中线/中圈'}))
    return objs


# ============================================================================ roads
def _shift_line(line, d):
    n = len(line); out = []
    for i in range(n):
        if i == 0:
            dx, dy = line[1][0] - line[0][0], line[1][1] - line[0][1]
            L = math.hypot(dx, dy) or 1e-6
            out.append((line[i][0] - dy / L * d, line[i][1] + dx / L * d))
        elif i == n - 1:
            dx, dy = line[-1][0] - line[-2][0], line[-1][1] - line[-2][1]
            L = math.hypot(dx, dy) or 1e-6
            out.append((line[i][0] - dy / L * d, line[i][1] + dx / L * d))
        else:
            d1 = (line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1])
            d2 = (line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1])
            l1 = math.hypot(*d1) or 1e-6; l2 = math.hypot(*d2) or 1e-6
            bx = -d1[1] / l1 - d2[1] / l2; by = d1[0] / l1 + d2[0] / l2
            bl = math.hypot(bx, by)
            if bl < 1e-6:
                bx, by, bl = -d1[1] / l1, d1[0] / l1, 1.0
            bx /= bl; by /= bl
            den = max(0.45, bx * (-d1[1] / l1) + by * (d1[0] / l1))
            out.append((line[i][0] + bx * d / den, line[i][1] + by * d / den))
    return out


def _dashes(mb, line, spacing, dashlen, width, z, mat):
    total = sum(math.hypot(line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1]) for i in range(len(line) - 1))
    if total < spacing:
        return
    pts = resample(line, spacing, 0.0, 0.0, total - dashlen)
    for (x, y, dx, dy) in pts:
        nx, ny = -dy * width / 2, dx * width / 2
        px, py = x + dx * dashlen, y + dy * dashlen
        mb.face([(x - nx, y - ny, z), (px - nx, py - ny, z), (px + nx, py + ny, z), (x + nx, y + ny, z)], mat)


def build_roads(data, coll):
    mb_in = MB(); mb_out = MB(); mb_curb = MB(); mb_mark = MB(); mb_walk = MB()
    for r in data['roads']:
        line = r['geometry']; w = road_width(r); ht = r.get('highway', 'service')
        inside = bool(r.get('campus', False))
        is_path = ht in ('footway', 'path', 'cycleway', 'steps', 'pedestrian', 'bridleway')
        if inside:
            z = 0.050 if not is_path else 0.058
            if is_path:
                mat = '铺装_步道' if ht != 'steps' else '铺装_轴线'
            elif ht == 'service':
                mat = '沥青' if w >= 4.6 else '铺装_步道'
            else:
                mat = '沥青'
            target = mb_in
        else:
            z = 0.030 if not is_path else 0.036
            mat = '铺装_步道' if is_path else '沥青_校外'
            target = mb_out
        if r.get('bridge'):
            z += 0.2
        if len(line) >= 2:
            for q in ribbon(line, w, z):
                target.face(q, mat)
        if inside and w >= 4.0 and not is_path:
            for sgn in (1, -1):
                sl = _shift_line(line, sgn * (w / 2 + 0.85))
                for q in ribbon(sl, 1.55, z - 0.006):
                    mb_walk.face(q, '铺装_步道')
            for sgn in (1, -1):
                sl = _shift_line(line, sgn * (w / 2 + 0.11))
                for q in ribbon(sl, 0.22, z + 0.012):
                    mb_curb.face(q, '路缘石')
            if w >= 7.0:
                _dashes(mb_mark, line, 7.5, 3.2, 0.14, z + 0.015, '标线_白')
        elif inside:
            for sgn in (1, -1):
                sl = _shift_line(line, sgn * (w / 2 + 0.10))
                for q in ribbon(sl, 0.18, z + 0.010):
                    mb_curb.face(q, '路缘石')
    objs = []
    if mb_in.f:
        objs.append(mb_in.to_object('道路_校内车行道与步道', coll, {'说明': 'OSM highway campus=true · 校内道路/步道'}))
    if mb_walk.f:
        objs.append(mb_walk.to_object('道路_校内人行道', coll, {'说明': '车行道两侧人行道铺装'}))
    if mb_out.f:
        objs.append(mb_out.to_object('道路_校外城市路网', coll, {'说明': 'OSM highway campus=false · 周边城市路网（低模）'}))
    if mb_curb.f:
        objs.append(mb_curb.to_object('道路_校内路缘石', coll, {'说明': '路缘石'}))
    if mb_mark.f:
        objs.append(mb_mark.to_object('道路_校内车道标线', coll, {'说明': '主路中心虚线'}))
    return objs


# ============================================================================ trees
def _make_tree_mesh(species):
    verts = []; faces = []; fm = []; smooth = []; mats = []

    def mat_idx(mn):
        if mn not in mats: mats.append(mn)
        return mats.index(mn)

    def add_tube(p0, p1, r0, r1, mat, n=8):
        ax = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        L = math.sqrt(sum(c * c for c in ax)) or 1e-6
        ax = tuple(c / L for c in ax)
        up = (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)
        ux = (ax[1] * up[2] - ax[2] * up[1], ax[2] * up[0] - ax[0] * up[2], ax[0] * up[1] - ax[1] * up[0])
        ul = math.sqrt(sum(c * c for c in ux)) or 1e-6
        ux = tuple(c / ul for c in ux)
        vx = (ax[1] * ux[2] - ax[2] * ux[1], ax[2] * ux[0] - ax[0] * ux[2], ax[0] * ux[1] - ax[1] * ux[0])
        i0 = len(verts)
        for i in range(n):
            a = 2 * math.pi * i / n; ca, sa = math.cos(a), math.sin(a)
            verts.append((p0[0] + (ux[0] * ca + vx[0] * sa) * r0, p0[1] + (ux[1] * ca + vx[1] * sa) * r0, p0[2] + (ux[2] * ca + vx[2] * sa) * r0))
            verts.append((p1[0] + (ux[0] * ca + vx[0] * sa) * r1, p1[1] + (ux[1] * ca + vx[1] * sa) * r1, p1[2] + (ux[2] * ca + vx[2] * sa) * r1))
        for i in range(n):
            a = i * 2; b = ((i + 1) % n) * 2; c = b + 1; d = a + 1
            faces.append((i0 + a, i0 + b, i0 + c, i0 + d)); fm.append(mat_idx(mat)); smooth.append(True)

    def add_blob(cx, cy, cz, rx, ry, rz, mat, sub=2):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
        i0 = len(verts)
        for v in bm.verts:
            verts.append((cx + v.co.x * rx, cy + v.co.y * ry, cz + v.co.z * rz))
        for f in bm.faces:
            faces.append(tuple(i0 + v.index for v in f.verts)); fm.append(mat_idx(mat)); smooth.append(True)
        bm.free()

    blobs = []
    if species == '法桐':
        add_tube((0, 0, 0), (0.15, 0.1, 4.8), 0.42, 0.25, '树干')
        for i in range(5):
            a = i * 1.25 + 0.3
            add_tube((0.1, 0.08, 4.0), (2.5 * math.cos(a), 2.5 * math.sin(a), 8.2), 0.19, 0.065, '树干', 7)
        blobs = [(0, 0, 10.0, 4.4, 4.3, 3.0, '树叶_法桐_浅'),
                 (-2.9, -1.4, 9.0, 3.0, 2.9, 2.3, '树叶_法桐'),
                 (2.9, 0.9, 9.3, 3.1, 3.1, 2.3, '树叶_法桐'),
                 (0.5, 3.0, 8.9, 2.8, 2.8, 2.2, '树叶_法桐_浅'),
                 (-0.8, -3.0, 8.7, 2.8, 2.8, 2.2, '树叶_法桐'),
                 (0.6, 0.4, 11.6, 2.8, 2.8, 2.0, '树叶_法桐_浅'),
                 (-1.7, 1.6, 10.8, 2.3, 2.3, 1.8, '树叶_法桐'),
                 (2.0, -1.6, 10.6, 2.1, 2.1, 1.7, '树叶_法桐_浅')]
    elif species == '国槐':
        add_tube((0, 0, 0), (0.1, 0.05, 4.0), 0.35, 0.23, '树干')
        for i in range(4):
            a = i * 1.57 + 0.5
            add_tube((0.05, 0.05, 3.3), (2.0 * math.cos(a), 2.0 * math.sin(a), 6.8), 0.16, 0.065, '树干', 7)
        blobs = [(0, 0, 8.0, 3.65, 3.6, 2.9, '树叶_国槐_春'),
                 (-2.2, -1.2, 7.1, 2.5, 2.5, 2.1, '树叶_国槐'),
                 (2.3, 0.7, 7.3, 2.6, 2.6, 2.1, '树叶_国槐'),
                 (0.4, 2.3, 7.1, 2.4, 2.4, 1.95, '树叶_国槐_春'),
                 (-0.6, -2.4, 7.0, 2.4, 2.4, 1.95, '树叶_国槐'),
                 (0.3, 0.2, 9.8, 2.5, 2.4, 1.9, '树叶_国槐_春')]
    elif species == '晚樱':
        add_tube((0, 0, 0), (0.12, 0.08, 2.3), 0.22, 0.14, '树干')
        for i in range(3):
            a = i * 2.1 + 0.4
            add_tube((0.08, 0.05, 1.9), (1.5 * math.cos(a), 1.5 * math.sin(a), 4.0), 0.11, 0.05, '树干', 6)
        blobs = [(0.0, 0.0, 4.3, 2.35, 2.35, 1.8, '花_樱粉'),
                 (-1.65, -0.8, 3.85, 1.65, 1.65, 1.35, '花_樱浅'),
                 (1.65, 0.7, 3.95, 1.65, 1.65, 1.35, '花_樱粉'),
                 (0.3, 1.75, 3.75, 1.45, 1.45, 1.15, '花_樱浅'),
                 (-0.3, -1.8, 3.65, 1.45, 1.45, 1.15, '花_樱粉'),
                 (0.2, 0.1, 5.55, 1.55, 1.55, 1.15, '花_樱浅')]
    elif species == '玉兰':
        add_tube((0, 0, 0), (0.08, 0.05, 3.4), 0.24, 0.15, '树干')
        for i in range(4):
            a = i * 1.57 + 0.2
            add_tube((0.05, 0.03, 2.7), (1.4 * math.cos(a), 1.4 * math.sin(a), 5.2), 0.11, 0.05, '树干', 6)
        blobs = [(0.0, 0.0, 5.5, 2.05, 2.05, 1.85, '花_玉兰'),
                 (-1.45, -0.9, 4.9, 1.5, 1.5, 1.25, '花_玉兰'),
                 (1.5, 0.75, 5.0, 1.5, 1.5, 1.25, '花_樱浅'),
                 (0.35, 1.6, 4.8, 1.35, 1.35, 1.1, '花_玉兰'),
                 (-0.4, -1.7, 4.7, 1.3, 1.3, 1.1, '花_樱浅'),
                 (0.1, 0.1, 6.9, 1.35, 1.35, 1.15, '花_玉兰'),
                 (1.9, -1.2, 4.35, 1.0, 1.0, 0.9, '树叶_玉兰')]
    elif species == '连翘':
        for (dx, dy, dz, r, mn) in [(0, 0, 1.05, 1.15, '花_连翘'), (-0.8, 0.35, 0.8, 0.8, '花_连翘'), (0.75, 0.3, 0.85, 0.85, '花_连翘'), (0.2, -0.7, 0.75, 0.8, '花_连翘'), (0.1, 0.4, 1.55, 0.85, '花_连翘'), (0.5, -0.2, 0.5, 0.8, '树叶_新绿')]:
            blobs.append((dx, dy, dz, r, r, r * 0.82, mn))
    elif species == '松柏':
        add_tube((0, 0, 0), (0.0, 0.0, 3.0), 0.26, 0.16, '树干')
        for (zz, r, hh, mn) in ((2.6, 2.5, 1.3, '树叶_松'), (4.7, 2.1, 1.3, '树叶_松_浅'), (6.7, 1.65, 1.2, '树叶_松'), (8.5, 1.15, 1.1, '树叶_松_浅'), (10.0, 0.65, 1.0, '树叶_松')):
            add_blob(0, 0, zz + hh * 0.4, r, r, hh, mn, 2)
    else:  # 银杏
        add_tube((0, 0, 0), (0.05, 0.0, 3.6), 0.27, 0.17, '树干')
        blobs = [(0, 0, 4.7, 1.65, 1.65, 1.45, '树叶_银杏_绿'),
                 (0.2, 0.1, 6.2, 2.05, 2.05, 1.95, '树叶_银杏'),
                 (-0.1, -0.1, 8.0, 1.9, 1.9, 1.75, '树叶_银杏'),
                 (0.1, 0.2, 9.6, 1.45, 1.45, 1.45, '树叶_银杏'),
                 (0.0, 0.0, 11.0, 0.9, 0.9, 1.05, '树叶_银杏'),
                 (1.0, 0.5, 7.1, 1.05, 1.05, 1.15, '树叶_银杏_绿')]
    for (cx, cy, cz, rx, ry, rz, mn) in blobs:
        add_blob(cx, cy, cz, rx, ry, rz, mn, 2)
    me = bpy.data.meshes.new('原型_' + species + '_mesh')
    me.from_pydata(verts, [], faces)
    me.update()
    for mn in mats:
        m = bpy.data.materials.get(mn)
        if m is None:
            m = bpy.data.materials.new(mn); m.use_nodes = True
        me.materials.append(m)
    me.polygons.foreach_set('material_index', fm)
    me.polygons.foreach_set('use_smooth', smooth)
    me.update()
    return me


SPECIES = ('法桐', '国槐', '银杏', '晚樱', '玉兰', '连翘', '松柏')


def _make_instancer(species, pts, proto_coll, coll):
    me = bpy.data.meshes.new('实例点_' + species)
    me.from_pydata([(p[0], p[1], 0.0) for p in pts], [], [])
    me.update()
    a = me.attributes.new('scale', 'FLOAT', 'POINT')
    a.data.foreach_set('value', [float(p[2]) for p in pts])
    b = me.attributes.new('rot', 'FLOAT', 'POINT')
    b.data.foreach_set('value', [float(p[3]) for p in pts])
    me.update()
    ob = bpy.data.objects.new('植被_' + species + '_实例_' + str(len(pts)) + '株', me)
    coll.objects.link(ob)
    ng = bpy.data.node_groups.new('GN_树木实例_' + species, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nd = ng.nodes; lk = ng.links
    gi = nd.new('NodeGroupInput'); gi.location = (-500, 0)
    go = nd.new('NodeGroupOutput'); go.location = (500, 0)
    ci = nd.new('GeometryNodeCollectionInfo'); ci.location = (-260, -120)
    ci.inputs[0].default_value = proto_coll
    try:
        ci.inputs['Separate Children'].default_value = True
        ci.inputs['Reset Children'].default_value = True
    except Exception:
        ci.inputs[1].default_value = True; ci.inputs[2].default_value = True
    iop = nd.new('GeometryNodeInstanceOnPoints'); iop.location = (160, 0)
    tr = nd.new('GeometryNodeInputNamedAttribute'); tr.location = (-380, -280); tr.data_type = 'FLOAT'
    tr.inputs['Name'].default_value = 'rot'
    cb = nd.new('ShaderNodeCombineXYZ'); cb.location = (-160, -260)
    ts = nd.new('GeometryNodeInputNamedAttribute'); ts.location = (-380, -420); ts.data_type = 'FLOAT'
    ts.inputs['Name'].default_value = 'scale'
    lk.new(gi.outputs[0], iop.inputs['Points'])
    lk.new(ci.outputs['Instances'], iop.inputs['Instance'])
    lk.new(tr.outputs['Attribute'], cb.inputs['Z'])
    lk.new(cb.outputs['Vector'], iop.inputs['Rotation'])
    lk.new(ts.outputs['Attribute'], iop.inputs['Scale'])
    lk.new(iop.outputs['Instances'], go.inputs[0])
    md = ob.modifiers.new('GN_树木实例化', 'NODES')
    md.node_group = ng
    return ob


def _conflict(x, y, fps, margins=1.3):
    for fp in fps:
        if pip(x, y, fp) or clearance(x, y, fp) < margins:
            return True
    return False


def build_trees(data, coll_trees, coll_proto, blocked_fps=None, spawn_points=None):
    spawn_points = spawn_points or []
    spawn_clear = [(p[0], p[1]) for p in spawn_points]
    rnd = random.Random(20261216)
    trees = {sp: [] for sp in SPECIES}
    water_fps = [ensure_ccw(w['outer']) for w in data['water']]
    b_fps = [ensure_ccw(b['footprint']) for b in data['buildings'] if str(b['id']) not in ('982199335', '13110946', '13110947')] + list(blocked_fps or []) + BLOCK_ZONES
    pitch_fps = [ensure_ccw(p['outer']) for p in data['pitches']]
    parking_fps = [ensure_ccw(p['outer']) for p in data.get('parking', [])]
    roads = []
    for r in data['roads']:
        if r.get('campus') and len(r['geometry']) >= 2 and r.get('highway') in ('service', 'trunk', 'primary', 'secondary', 'tertiary', 'residential', 'unclassified'):
            roads.append((r['geometry'], road_width(r) / 2.0 + 1.4))
    # highway skip: some campus service roads are actually the axis mall; still keep small sidewalks clear
    for fp in []:
        pass

    def near_road(x, y, extra=0.0):
        for line, hw in roads:
            for i in range(len(line) - 1):
                if seg_dist(x, y, line[i][0], line[i][1], line[i + 1][0], line[i + 1][1]) < hw + extra:
                    return True
        return False

    def ok(x, y, mg=1.4, check_zone=True):
        if _conflict(x, y, b_fps, mg):
            return False
        for (sx, sy) in spawn_clear:
            if (x - sx) ** 2 + (y - sy) ** 2 < 3.4 ** 2:
                return False
        if check_zone:
            for w in water_fps:
                if pip(x, y, w) or clearance(x, y, w) < 1.6:
                    return False
            for p in pitch_fps:
                if pip(x, y, p) or clearance(x, y, p) < 1.2:
                    return False
            for p in parking_fps:
                if pip(x, y, p):
                    return False
            if near_road(x, y, 0.4):
                return False
        return True

    # --- 1. manual requests from landmarks (designed avenues, groves, blossom walks)
    for (sp, x, y, sc) in TREE_REQ:
        if sp not in trees:
            sp = '国槐'
        if ok(x, y, 0.9, check_zone=True):
            trees[sp].append((x, y, sc, rnd.uniform(0, 6.28)))

    # --- 2. forest polygons from OSM
    for g in data['green']:
        if g['type'] != 'forest':
            continue
        poly = ensure_ccw(g['outer'])
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        step = 7.0
        y = min(ys) + step * 0.5
        while y < max(ys):
            x = min(xs) + step * 0.5
            while x < max(xs):
                px = x + rnd.uniform(-2.0, 2.0); py = y + rnd.uniform(-2.0, 2.0)
                if pip(px, py, poly) and ok(px, py, 1.5):
                    r = rnd.random()
                    sp = '法桐' if r < 0.36 else ('国槐' if r < 0.68 else ('银杏' if r < 0.90 else '松柏'))
                    trees[sp].append((px, py, rnd.uniform(0.82, 1.18), rnd.uniform(0, 6.28)))
                x += step
            y += step

    # --- 3. avenue trees along campus roads
    avenue = []
    for r in data['roads']:
        if not r.get('campus') or r['highway'] in ('steps', 'cycleway', 'track', 'construction'):
            continue
        line = r['geometry']; w = min(road_width(r), 9.0)
        if len(line) < 2:
            continue
        total = sum(math.hypot(line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1]) for i in range(len(line) - 1))
        if total < 16:
            continue
        if r['highway'] in ('footway', 'path', 'pedestrian'):
            if total < 45:
                continue
            step = 17.0
        elif r.get('name'):
            step = 11.5
        else:
            step = 14.5
        for side in (1, -1):
            off = side * (w / 2 + (2.15 if r['highway'] not in ('footway', 'path') else 1.8))
            for (x, y, dx, dy) in resample(line, step, off, 3.0, total - 3.0):
                px = x + rnd.uniform(-0.45, 0.45); py = y + rnd.uniform(-0.45, 0.45)
                if not (-1010 < py < 260):
                    continue
                if not ok(px, py, 1.4):
                    continue
                nm = r.get('name') or ''
                in_axis = (-175 < px < 120 and 25 < py < 105)
                if in_axis:
                    sp = '法桐' if rnd.random() < 0.55 else '银杏'
                elif nm in ('敦品大道', '明伦大道', '图强大道', '崇实大道', '格物路'):
                    sp = '法桐' if rnd.random() < 0.62 else ('国槐' if rnd.random() < 0.55 else '银杏')
                elif nm:
                    sp = '国槐' if rnd.random() < 0.5 else ('法桐' if rnd.random() < 0.55 else '银杏')
                else:
                    sp = ('国槐', '法桐', '银杏', '国槐')[rnd.randrange(4)]
                avenue.append((px, py, rnd.uniform(0.86, 1.14), rnd.uniform(0, 6.28), sp))
    rnd.shuffle(avenue)
    for (x, y, sc, ro, sp) in avenue[:640]:
        trees[sp].append((x, y, sc, ro))

    # --- 4. general park / lawn scatter across campus (dense core, sparser north)
    boundary = ensure_ccw(data['boundary'])
    step = 13.5
    x = -400.0
    while x < 660.0:
        y = -1120.0
        while y < 1280.0:
            px = x + rnd.uniform(-4.8, 4.8); py = y + rnd.uniform(-4.8, 4.8)
            density = 0.18
            if -1100 < py < -640:
                density = 0.21
            elif -640 < py < -240:
                density = 0.34
            elif -240 < py < 200:
                density = 0.42
            else:
                density = 0.13
            if rnd.random() < density and pip(px, py, boundary) and ok(px, py, 2.0):
                r = rnd.random()
                if py > 1000:
                    sp = '国槐' if r < 0.55 else '松柏'
                elif py > 200:
                    sp = '国槐' if r < 0.4 else ('法桐' if r < 0.68 else ('银杏' if r < 0.90 else '松柏'))
                else:
                    sp = ('国槐' if r < 0.27 else '法桐' if r < 0.55 else '银杏' if r < 0.70 else '晚樱' if r < 0.79 else '玉兰' if r < 0.86 else '松柏' if r < 0.93 else '连翘')
                trees[sp].append((px, py, rnd.uniform(0.78, 1.12) * (0.82 if sp in ('晚樱', '玉兰', '连翘') else 1.0), rnd.uniform(0, 6.28)))
            y += step
        x += step

    # --- prototypes
    sub = {}
    for sp in SPECIES:
        me = _make_tree_mesh(sp)
        po = bpy.data.objects.new('原型_' + sp, me)
        csp = bpy.data.collections.new('原型_' + sp)
        coll_proto.children.link(csp)
        csp.objects.link(po)
        sub[sp] = csp
    counts = {}
    for sp in SPECIES:
        pts = trees[sp]
        if not pts:
            continue
        _make_instancer(sp, pts, sub[sp], coll_trees)
        counts[sp] = len(pts)
    print('TREES', counts, 'total', sum(counts.values()))
    return counts


# ============================================================================ furniture
def build_furniture(data, coll):
    rnd = random.Random(77)
    mb = MB(); mb_arm = MB()
    n = 0
    for r in data['roads']:
        if not r.get('campus') or r['highway'] in ('footway', 'path', 'steps', 'cycleway', 'pedestrian'):
            continue
        w = road_width(r)
        if w < 4.2:
            continue
        line = r['geometry']
        total = sum(math.hypot(line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1]) for i in range(len(line) - 1))
        if total < 26:
            continue
        for (x, y, dx, dy) in resample(line, 30.0, w / 2 + 1.0, 11.0, total - 8.0):
            if not (-1050 < y < 260):
                continue
            if _inside_any_building(x, y, data['buildings'], 1.5):
                continue
            mb.box(x, y, 0.0, 0.15, 0.15, 6.2, '金属_灰', 0.0, '金属_灰')
            mb.box(x, y, 0.0, 0.34, 0.34, 0.30, '石材_浅灰', 0.0, '石材_浅灰')
            # arm toward road centre
            nx, ny = -dx, -dy
            ang = math.atan2(ny, nx)
            ax = x + nx * 0.95; ay = y + ny * 0.95
            mb.box_between((x, y), (ax, ay), 6.02, 6.12, 0.10, '金属_灰')
            mb.box(ax, ay, 5.86, 0.72, 0.34, 0.14, '金属_灰', ang, '金属_灰')
            mb.face([(ax - nx * 0.10 - dx * 0.24, ay - ny * 0.10 - dy * 0.24, 5.855), (ax - nx * 0.10 + dx * 0.24, ay - ny * 0.10 + dy * 0.24, 5.855),
                     (ax - nx * 0.10 + dx * 0.24, ay - ny * 0.10 + dy * 0.24, 5.85)][:3], '灯_暖')
            mb.face([(ax - dx * 0.26 - nx * 0.11, ay - dy * 0.26 - ny * 0.11, 5.85), (ax + dx * 0.26 - nx * 0.11, ay + dy * 0.26 - ny * 0.11, 5.85),
                     (ax + dx * 0.26 - nx * 0.11, ay + dy * 0.26 - ny * 0.11, 6.0), (ax - dx * 0.26 - nx * 0.11, ay - dy * 0.26 - ny * 0.11, 6.0)], '灯_暖')
            n += 1
            if n >= 150:
                break
        if n >= 150:
            break
    objs = []
    if mb.f:
        objs.append(mb.to_object('设施_校内路灯_弧形灯臂', coll, {'说明': '校内主路人行道 LED 路灯（约 %d 盏）' % n}))
    # bike racks at teaching / dorm clusters
    mb = MB()
    for (bx, by, ang) in ((448, 60, 0.0), (300, -196, 0.0), (90, -410, 0.4), (260, -620, 0.0), (340, -770, 0.0), (170, -110, 0.0), (365, -470, 0.0), (225, -427, 0.0)):
        ca, sa = math.cos(ang), math.sin(ang)
        for k in range(7):
            ox = (k - 3) * 0.82
            x = bx + ox * ca; y = by + ox * sa
            for s in (-1, 1):
                px = x - sa * 0.28 * s; py = y + ca * 0.28 * s
                mb.box(px, py, 0.0, 0.055, 0.055, 0.78, '金属_灰', 0.0, '金属_灰')
            mb.box_between((x - sa * 0.28, y + ca * 0.28), (x + sa * 0.28, y - ca * 0.28), 0.74, 0.80, 0.055, '金属_灰')
    if mb.f:
        objs.append(mb.to_object('设施_自行车停车架', coll, {'说明': '教学区/生活区自行车架 8 组'}))
    return objs


def _inside_any_building(x, y, buildings, margin=0.5):
    for b in buildings:
        fp = b['footprint']
        if pip(x, y, fp) or clearance(x, y, fp) < margin:
            return True
    return False


# ============================================================================ collision
def build_collision(data, coll, skip_ids=(), custom_heights=None):
    """Merged invisible height-field: ground z=0 + every building prism + custom landmark prisms + water z=4."""
    custom_heights = custom_heights or {}
    mb = MB()
    S = 1600.0
    mb.face([(-S, -S, 0), (S, -S, 0), (S, S, 0)], 'col')
    mb.face([(-S, -S, 0), (S, S, 0), (-S, S, 0)], 'col')
    npr = 0
    for b in data['buildings']:
        if str(b['id']) in skip_ids:
            continue
        foot = ensure_ccw(b['footprint'])
        h = float(custom_heights.get(str(b['id']), b['height']))
        mb.prism(foot, 0.0, h, 'col', top_mat='col')
        npr += 1
    for (poly, h, label) in COL_PRISMS:
        try:
            mb.prism(poly, 0.0, h, 'col', top_mat='col')
            npr += 1
        except Exception as e:
            print('collision prism failed', label, e)
    for w in data['water']:
        mb.prism(ensure_ccw(w['outer']), 0.0, 4.0, 'col', top_mat='col')
    ob = mb.to_object('COL_Collision', coll, {'说明': '统一漫游高度场：地面 z=0；建筑/地标棱柱到顶（%d 组）；水面 z=4 阻挡' % npr})
    ob.data.materials.clear()
    m = bpy.data.materials.new('COL_碰撞体')
    m.use_nodes = True
    ob.data.materials.append(m)
    ob.hide_render = True
    ob.hide_viewport = True
    coll.hide_render = True
    coll.hide_viewport = True
    return ob
