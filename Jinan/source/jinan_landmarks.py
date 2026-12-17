"""Hand-refined landmarks of SDU Jinan Central Campus (runs inside Blender)."""
import math, random, bpy
from jinan_common import (MB, ensure_ccw, sarea, centroid, inset_poly, offset_poly, pip, triangulate,
                          add_text, rect_pts, min_area_rect)
from jinan_buildings import (EF, build_generic, add_window_strip, add_band,
                             STYLES, clearance, interior_points, add_balcony)
from jinan_common import seg_dist


# ============================================================================ small shared helpers
def curb_ring(mb, poly, width=0.45, h=0.16, mat='石材_浅灰', topmat='石材_白', z=0.05):
    outer = offset_poly(poly, width)
    n = len(poly)
    for i in range(n):
        a = poly[i]; b = poly[(i + 1) % n]; ao = outer[i]; bo = outer[(i + 1) % n]
        mb.face([(a[0], a[1], z), (ao[0], ao[1], z), (bo[0], bo[1], z), (b[0], b[1], z)], topmat)
        mb.face([(a[0], a[1], z + 0.12), (ao[0], ao[1], z + 0.12), (bo[0], bo[1], z + 0.12), (b[0], b[1], z + 0.12)], topmat)
        mb.face([(ao[0], ao[1], z), (ao[0], ao[1], z + 0.12), (bo[0], bo[1], z + 0.12), (bo[0], bo[1], z)], mat)
        mb.face([(a[0], a[1], z + 0.12), (b[0], b[1], z + 0.12), (b[0], b[1], z), (a[0], a[1], z)], mat)
    # inner water-side wall
    inner = inset_poly(poly, 0.0)


def torus(mb, cx, cy, cz, R, r, mat, nseg=28, nt=10, plane='xz'):
    rings = []
    for i in range(nseg):
        th = 2 * math.pi * i / nseg
        ring = []
        for j in range(nt):
            ph = 2 * math.pi * j / nt
            rr = R + r * math.cos(ph)
            if plane == 'xz':
                p = (cx + rr * math.cos(th), cy + r * math.sin(ph), cz + rr * math.sin(th))
            elif plane == 'yz':
                p = (cx + r * math.sin(ph), cy + rr * math.cos(th), cz + rr * math.sin(th))
            else:
                p = (cx + rr * math.cos(th), cy + rr * math.sin(th), cz + r * math.sin(ph))
            ring.append(p)
        rings.append(ring)
    for i in range(nseg):
        a = rings[i]; b = rings[(i + 1) % nseg]
        for j in range(nt):
            k = (j + 1) % nt
            mb.face([a[j], a[k], b[k], b[j]], mat, smooth=True)


def add_clock_face(mb, c, normal, r, face_mat='石材_白', ring_mat='铜_金', hand_mat='铜_暗'):
    nx, ny, nz = normal
    import mathutils
    nrm = mathutils.Vector(normal).normalized()
    up = mathutils.Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else mathutils.Vector((1, 0, 0))
    u = nrm.cross(up).normalized(); v = nrm.cross(u).normalized()
    C = mathutils.Vector(c)
    # backing disc (ring) + face
    n = 36
    mb.disc(tuple(C + nrm * 0.01), nrm, r * 1.12, ring_mat, n)
    mb.disc(tuple(C + nrm * 0.03), nrm, r, face_mat, n)
    # inner ring line
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
        p0 = C + nrm * 0.05 + (u * math.cos(a0) + v * math.sin(a0)) * (r * 0.86)
        p1 = C + nrm * 0.05 + (u * math.cos(a1) + v * math.sin(a1)) * (r * 0.86)
        p2 = C + nrm * 0.05 + (u * math.cos(a1) + v * math.sin(a1)) * (r * 0.84)
        p3 = C + nrm * 0.05 + (u * math.cos(a0) + v * math.sin(a0)) * (r * 0.84)
        mb.face([tuple(p0), tuple(p1), tuple(p2), tuple(p3)], ring_mat)
    for k in range(12):
        a = 2 * math.pi * k / 12
        d = u * math.cos(a) + v * math.sin(a)
        p = -u * math.sin(a) + v * math.cos(a)
        r0 = r * (0.72 if k % 3 else 0.64); r1 = r * 0.83
        w = r * 0.022 * (1.8 if k % 3 == 0 else 1.0)
        q = [C + nrm * 0.055 + d * r0 - p * w, C + nrm * 0.055 + d * r0 + p * w,
             C + nrm * 0.055 + d * r1 + p * w, C + nrm * 0.055 + d * r1 - p * w]
        mb.face([tuple(x) for x in q], hand_mat)
    # hands: hour (10 o'clock direction) and minute (2 o'clock)
    for ang_deg, L, wd in ((300, r * 0.52, r * 0.055), (60, r * 0.78, r * 0.036)):
        a = math.radians(ang_deg)
        d = u * math.cos(a) + v * math.sin(a)
        p = -u * math.sin(a) + v * math.cos(a)
        q = [C + nrm * 0.065 - p * wd, C + nrm * 0.065 + d * L - p * wd * 0.5,
             C + nrm * 0.065 + d * L + p * wd * 0.5, C + nrm * 0.065 + p * wd]
        mb.face([tuple(x) for x in q], hand_mat)
    mb.disc(tuple(C + nrm * 0.075), nrm, r * 0.055, hand_mat, 10)


def dress_prism(mb, poly, z0, z1, floors, st, top_mat='屋顶_灰', windows=True, bands=True, inset_top=True):
    """Curtain/ribbon-dressed vertical prism (no plinth)."""
    poly = ensure_ccw(poly)
    E = [EF(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]
    fh = (z1 - z0) / floors
    mb.prism(poly, z0, z1, st['wall'])
    if bands:
        for f in range(1, floors):
            z = z0 + f * fh
            for ef in E:
                if ef.L > 2.0:
                    add_band(mb, ef, z, 0.10, 0.14 if st['win'] == 'curtain' else 0.10, st['band'])
    if windows:
        for f in range(floors):
            zf = z0 + f * fh
            if st['win'] == 'curtain':
                zs = zf + fh * 0.16; ze = zf + fh * 0.86
            else:
                zs = zf + fh * 0.30; ze = zf + fh * 0.79
            if ze > z1 - 0.2: ze = z1 - 0.2
            for ef in E:
                if ef.L > 2.2:
                    add_window_strip(mb, ef, zs, ze, st)
    if top_mat:
        mb.tris_from(poly, z1, top_mat)
    return E


# ============================================================================ 知新楼
def build_zhixin(data, coll):
    bs = {b['id']: b for b in data['buildings']}
    st_w = dict(STYLES['zhixin_wing']); st_b = dict(STYLES['zhixin_base'])
    objs = []
    # podiums / wings
    for bid, style, label in ((1551438608, st_b, '知新楼A座 · 西裙房'),
                              (1551438610, st_b, '知新楼A座 · 西翼'),
                              (1551438613, st_w, '知新楼B座'),
                              (1551438611, st_w, '知新楼C座（高层段）'),
                              (1551438612, st_w, '知新楼C座（低层段）')):
        b = dict(bs[bid])
        ob, mb, info = build_generic(b, coll, style=style)
        objs.append(ob)

    # ---------------- A tower (1551438609): 27F shaft + setbacks + clock tower = 139.1 m
    tb = bs[1551438609]
    foot = ensure_ccw(tb['footprint'])
    mb = MB()
    z_pl = 1.4
    # plinth
    mb.prism(offset_poly(foot, 0.32), 0.0, z_pl, '石材_基座', top_mat='石材_基座')
    z_shaft = 95.0
    dress_prism(mb, foot, z_pl, z_shaft, 24, st_w, top_mat=None)
    # podium-transition cornice
    for ef in [EF(foot[i], foot[(i + 1) % len(foot)]) for i in range(len(foot))]:
        add_band(mb, ef, 22.0, 0.32, 0.30, '白色金属')
        add_band(mb, ef, 7.9, 0.28, 0.45, '白色金属')
    # two tall atrium light strips on the south facade
    ys = min(p[1] for p in foot)
    for xc, ww in ((-30.0, 5.4), (-8.0, 6.2)):
        mb.face([(xc - ww / 2, ys - 0.10, 4.0), (xc + ww / 2, ys - 0.10, 4.0),
                 (xc + ww / 2, ys - 0.10, 91.5), (xc - ww / 2, ys - 0.10, 91.5)], '玻璃_天')
        for k in range(1, 6):
            xx = xc - ww / 2 + k * ww / 6
            mb.face([(xx - 0.06, ys - 0.13, 4.0), (xx + 0.06, ys - 0.13, 4.0),
                     (xx + 0.06, ys - 0.13, 91.5), (xx - 0.06, ys - 0.13, 91.5)], '窗框_铝')
        for zz in (24, 42, 60, 78):
            mb.face([(xc - ww / 2, ys - 0.13, zz - 0.07), (xc + ww / 2, ys - 0.13, zz - 0.07),
                     (xc + ww / 2, ys - 0.13, zz + 0.07), (xc - ww / 2, ys - 0.13, zz + 0.07)], '窗框_铝')

    # tier 2: setback 2.0 m, 95 → 103.5
    t2 = inset_poly(foot, 2.0)
    mb.tris_from(inset_poly(foot, 0.0), z_shaft, '屋顶_灰')
    for ef in [EF(foot[i], foot[(i + 1) % len(foot)]) for i in range(len(foot))]:
        # ledge at setback
        add_band(mb, ef, z_shaft, 0.18, 0.35, '白色金属')
    dress_prism(mb, t2, z_shaft, 103.5, 2, st_w, top_mat='屋顶_灰')
    # tier 3: crown / louvre plant, inset 4.0 m, 103.5 → 110.0
    t3 = inset_poly(foot, 4.2)
    mb.prism(t3, 103.5, 110.0, '白色金属', top_mat='屋顶_灰')
    E3 = [EF(t3[i], t3[(i + 1) % len(t3)]) for i in range(len(t3))]
    for ef in E3:
        if ef.L < 3: continue
        n = max(2, int(ef.L / 1.8))
        for k in range(n):
            tc = (k + 0.5) * ef.L / n
            ef.quad(mb, tc - 0.42, tc + 0.42, 104.4, 109.2, 0.05, '深灰合金')
    for ef in E3:
        add_band(mb, ef, 110.0, 0.28, 0.45, '白色金属')

    # ---------------- clock tower 110 → 134.5, square 12.6 m
    c = centroid(foot)
    hw = 6.6
    sq = rect_pts(c[0], c[1], 2 * hw, 2 * hw, 0.0)
    mb.prism(sq, 110.0, 134.0, '石材_白')
    # vertical white piers at corners and thirds
    for (px, py) in [(c[0] + sx * hw, c[1] + sy * hw) for sx in (-1, 1) for sy in (-1, 1)] + \
                    [(c[0] + sx * hw, c[1] + sy * hw * 0.33) for sx in (-1, 1) for sy in (-1, 0, 1)] + \
                    [(c[0] + sx * hw * 0.33, c[1] + sy * hw) for sx in (-1, 1) for sy in (-1, 1)]:
        mb.box(px, py, 110.0, 1.35, 1.35, 24.0, '白色金属', 0.0, '白色金属')
    # horizontal cornice bands
    for zz in (116.0, 127.6, 133.6):
        for ef in [EF(sq[i], sq[(i + 1) % len(sq)]) for i in range(4)]:
            add_band(mb, ef, zz, 0.22, 0.30, '白色金属')
    # narrow glazing slots on the clock tower
    for (nx, ny) in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        if ny:
            o = 0.03; cxp = c[0]; cy = c[1] + ny * (hw + o)
            for xo in (-2.0, 2.0):
                q = [(cxp + xo - 0.5, cy, 111.5), (cxp + xo + 0.5, cy, 111.5),
                     (cxp + xo + 0.5, cy, 115.4), (cxp + xo - 0.5, cy, 115.4)]
                if ny > 0: q.reverse()
                mb.face(q, '玻璃_蓝灰')
                for zz in (128.6, 129.8, 131.0):
                    q = [(cxp + xo - 0.5, cy, zz), (cxp + xo + 0.5, cy, zz),
                         (cxp + xo + 0.5, cy, zz + 0.8), (cxp + xo - 0.5, cy, zz + 0.8)]
                    if ny > 0: q.reverse()
                    mb.face(q, '玻璃_蓝灰')
        else:
            o = 0.03; yp = c[1]; cx = c[0] + nx * (hw + o)
            for yo in (-2.0, 2.0):
                q = [(cx, yp + yo - 0.5, 111.5), (cx, yp + yo + 0.5, 111.5),
                     (cx, yp + yo + 0.5, 115.4), (cx, yp + yo - 0.5, 115.4)]
                if nx < 0: q.reverse()
                mb.face(q, '玻璃_蓝灰')
                for zz in (128.6, 129.8, 131.0):
                    q = [(cx, yp + yo - 0.5, zz), (cx, yp + yo + 0.5, zz),
                         (cx, yp + yo + 0.5, zz + 0.8), (cx, yp + yo - 0.5, zz + 0.8)]
                    if nx < 0: q.reverse()
                    mb.face(q, '玻璃_蓝灰')
    # four clock faces at z=122.3
    zc = 122.3
    add_clock_face(mb, (c[0], c[1] - hw - 0.28, zc), (0, -1, 0), 4.15)
    add_clock_face(mb, (c[0], c[1] + hw + 0.28, zc), (0, 1, 0), 4.15)
    add_clock_face(mb, (c[0] - hw - 0.28, c[1], zc), (-1, 0, 0), 4.15)
    add_clock_face(mb, (c[0] + hw + 0.28, c[1], zc), (1, 0, 0), 4.15)
    # cap: hipped crown to 139.1 m
    apex = (c[0], c[1], 139.1)
    zt = 134.0
    for (p0, p1) in ((sq[0], sq[1]), (sq[1], sq[2]), (sq[2], sq[3]), (sq[3], sq[0])):
        mb.face([(p0[0], p0[1], zt), (p1[0], p1[1], zt), apex], '屋顶_灰')
    # gold finial band + spire needle
    mb.cylinder(c[0], c[1], 137.0, 139.1, 0.55, '铜_金', 8, r_top=0.0, top_mat='铜_金')
    # tower name plaque
    ob = mb.to_object('地标_知新楼A座_主塔_钟楼_139m', coll, {
        'osm_id': 1551438609, '名称': '知新楼A座', '类别': '地标 · 知新楼 · A座主塔',
        '高度_m': 139.1, '层数': 27, '高度来源': '公开资料 · 27层+30m钟塔，总高139.1m',
        '说明': '玻璃幕墙 + 白色竖向肋 + 退台 + 冠顶 + 四面钟塔 + 尖顶；OSM 轮廓',
    })
    objs.append(ob)

    # ---------------- sky bridges (glass corridors around 11F)
    mb = MB()
    for br in data.get('bridges', []):
        f = ensure_ccw(br['footprint'])
        if abs(sarea(f)) < 4:
            continue
        z0, z1 = 39.2, 43.4
        mb.prism(f, z0, z1, '玻璃_蓝灰', top_mat='白色金属', bottom_mat='浅灰金属')
        lo = offset_poly(f, 0.06)
        # white edge bands
        for i in range(len(f)):
            a = f[i]; b = f[(i + 1) % len(f)]
            mb.face([(a[0], a[1], z1 - 0.28), (b[0], b[1], z1 - 0.28), (b[0], b[1], z1 - 0.12), (a[0], a[1], z1 - 0.12)], '白色金属')
            mb.face([(a[0], a[1], z0 + 0.15), (b[0], b[1], z0 + 0.15), (b[0], b[1], z0 + 0.32), (a[0], a[1], z0 + 0.32)], '白色金属')
    if mb.f:
        ob = mb.to_object('地标_知新楼_玻璃连廊', coll, {'名称': '知新楼玻璃连廊', '类别': '地标 · 知新楼', '说明': '5 段 OSM building=bridge 连廊'})
        objs.append(ob)

    # ---------------- tower forecourt: white colonnade portal + steps + name
    mb = MB()
    # entrance frame at the south of A podium (x -47..-27, y 11.5)
    px = -38.0; py = 11.4
    mb.box(px - 7.2, py - 0.9, 0.0, 1.6, 2.4, 12.4, '白色金属', 0.0, '白色金属')
    mb.box(px + 7.2, py - 0.9, 0.0, 1.6, 2.4, 12.4, '白色金属', 0.0, '白色金属')
    mb.box(px, py - 0.9, 11.0, 17.2, 3.0, 1.5, '白色金属', 0.0, '白色金属')
    for k in (-4.4, -1.5, 1.5, 4.4):
        mb.box(px + k, py - 1.6, 0.0, 0.55, 0.55, 11.0, '白色金属', 0.0, '白色金属')
    mb.face([(px - 6.4, py - 2.18, 0.1), (px + 6.4, py - 2.18, 0.1), (px + 6.4, py - 2.18, 10.9), (px - 6.4, py - 2.18, 10.9)], '玻璃_深')
    for k in range(-5, 6):
        mb.face([(px + k * 1.15 - 0.04, py - 2.20, 0.1), (px + k * 1.15 + 0.04, py - 2.20, 0.1),
                 (px + k * 1.15 + 0.04, py - 2.20, 10.9), (px + k * 1.15 - 0.04, py - 2.20, 10.9)], '窗框_铝')
    for k in range(3):
        mb.box(px, py - 1.4 - k * 0.55, 0.0, 18.0 + k * 1.2, 3.0 - k * 0.9, 0.28 + 0.25 * (2 - k), '石材_浅灰', 0.0, '石材_浅灰')
    ob = mb.to_object('地标_知新楼_南入口柱廊与台阶', coll, {'名称': '知新楼南入口', '类别': '地标 · 知新楼'})
    objs.append(ob)
    # name signs
    add_text('知新楼', 2.1, (px, py - 2.56, 11.75), '铜_金', coll, name='地标_知新楼_门额题字', font='song', extrude=0.10, resolution=3)

    # tower forecourt paving (light granite in front of the tower, up to library forecourt)
    return objs


# ============================================================================ 文理图书馆 extras
def build_library_extras(data, coll):
    bs = {b['id']: b for b in data['buildings']}
    b = bs[1551438619]
    foot = ensure_ccw(b['footprint'])
    xs = [p[0] for p in foot]; ys = [p[1] for p in foot]
    cx = (min(xs) + max(xs)) / 2; yf = min(ys) - 0.0
    mb = MB()
    # monumental portal: two pylons + top beam + 4 slim colonnade columns
    halfw = 19.0
    for sx in (-halfw, halfw):
        mb.box(cx + sx, yf - 1.0, 0.0, 3.0, 2.8, 23.0, '石材_白', 0.0, '石材_白')
    mb.box(cx, yf - 1.0, 20.2, 2 * halfw + 3.0, 3.0, 3.1, '石材_白', 0.0, '石材_白')
    mb.box(cx, yf - 1.0, 18.4, 2 * halfw + 1.0, 2.4, 0.5, '白色金属', 0.0, '白色金属')
    for k in (-10.5, -3.6, 3.6, 10.5):
        mb.box(cx + k, yf - 2.0, 0.0, 1.0, 1.0, 20.2, '石材_白', 0.0, '石材_白')
        mb.box(cx + k, yf - 2.0, 0.0, 1.35, 1.35, 0.42, '石材_浅灰', 0.0, '石材_浅灰')
    # glazed screen behind the columns
    mb.face([(cx - halfw + 1.7, yf - 2.4, 0.95), (cx + halfw - 1.7, yf - 2.4, 0.95),
             (cx + halfw - 1.7, yf - 2.4, 20.1), (cx - halfw + 1.7, yf - 2.4, 20.1)], '玻璃_天')
    for k in range(-8, 9):
        mb.face([(cx + k * 2.1 - 0.07, yf - 2.43, 0.95), (cx + k * 2.1 + 0.07, yf - 2.43, 0.95),
                 (cx + k * 2.1 + 0.07, yf - 2.43, 20.1), (cx + k * 2.1 - 0.07, yf - 2.43, 20.1)], '窗框_铝')
    for zz in (7.0, 13.2, 19.4):
        mb.face([(cx - halfw + 1.7, yf - 2.44, zz - 0.08), (cx + halfw - 1.7, yf - 2.44, zz - 0.08),
                 (cx + halfw - 1.7, yf - 2.44, zz + 0.08), (cx - halfw + 1.7, yf - 2.44, zz + 0.08)], '窗框_铝')
    # central doorway (warm light)
    mb.face([(cx - 3.0, yf - 2.46, 0.95), (cx + 3.0, yf - 2.46, 0.95), (cx + 3.0, yf - 2.46, 4.8), (cx - 3.0, yf - 2.46, 4.8)], '玻璃_暖')
    for k in (-2.0, -0.7, 0.7, 2.0):
        mb.face([(cx + k - 0.06, yf - 2.48, 0.95), (cx + k + 0.06, yf - 2.48, 0.95),
                 (cx + k + 0.06, yf - 2.48, 4.8), (cx + k - 0.06, yf - 2.48, 4.8)], '窗框_铝')
    # steps in front (4 risers)
    for k in range(4):
        mb.box(cx, yf - 3.2 - k * 0.55, 0.0, 2 * halfw + 5.0 + k * 1.0, 2.6 - k * 0.55, 0.24 * (4 - k) + 0.03, '石材_浅灰', 0.0, '石材_浅灰')
    # terrace apron
    mb.box(cx, yf - 6.4, 0.0, 2 * halfw + 12.0, 3.2, 0.06, '铺装_轴线', 0.0, '铺装_轴线')
    # skylights on the library roof (two long strips)
    for x0, x1 in ((min(xs) + 6, min(xs) + 26), (max(xs) - 28, max(xs) - 6)):
        mb.box((x0 + x1) / 2, (min(ys) + max(ys)) / 2, 24.55, (x1 - x0), 5.0, 0.55, '玻璃_天', 0.0, '窗框_铝')
        for k in range(5):
            xx = x0 + k * (x1 - x0) / 4
            mb.face([(xx - 0.06, max(ys) - 5.9, 24.56), (xx + 0.06, max(ys) - 5.9, 24.56),
                     (xx + 0.06, max(ys) - 5.9, 25.11), (xx - 0.06, max(ys) - 5.9, 25.11)], '窗框_铝')
    ob = mb.to_object('地标_山东大学图书馆_南门巨构柱廊', coll, {
        '名称': '山东大学图书馆 · 南门柱廊', '类别': '地标 · 图书馆', '高度_m': 25.5,
        '说明': '浅灰白石材 + 玻璃幕墙；南入口巨构柱廊、玻璃门厅、屋顶采光天窗',
    })
    add_text('山东大学图书馆', 1.35, (cx, yf - 2.62, 21.7), '铜_金', coll, name='地标_图书馆_门额题字', font='song', extrude=0.07, resolution=2)
    return [ob]


# ============================================================================ 邵逸夫科学馆 extras
def build_shaw_extras(data, coll):
    b = {x['id']: x for x in data['buildings']}[162814943]
    foot = ensure_ccw(b['footprint'])
    xs = [p[0] for p in foot]; ys = [p[1] for p in foot]
    yf = min(ys); cx = 126.0
    mb = MB()
    # white entrance frame + canopy
    for sx in (-8.0, 8.0):
        mb.box(cx + sx, yf - 0.9, 0.0, 1.7, 2.3, 13.0, '石材_白', 0.0, '石材_白')
    mb.box(cx, yf - 0.9, 11.2, 17.7, 2.5, 1.9, '石材_白', 0.0, '石材_白')
    for k in (-4.2, -1.4, 1.4, 4.2):
        mb.box(cx + k, yf - 1.6, 0.0, 0.48, 0.48, 11.2, '白色金属', 0.0, '白色金属')
    mb.face([(cx - 7.2, yf - 2.15, 0.9), (cx + 7.2, yf - 2.15, 0.9), (cx + 7.2, yf - 2.15, 11.1), (cx - 7.2, yf - 2.15, 11.1)], '玻璃_天')
    for k in range(-4, 5):
        mb.face([(cx + k * 1.6 - 0.05, yf - 2.18, 0.9), (cx + k * 1.6 + 0.05, yf - 2.18, 0.9),
                 (cx + k * 1.6 + 0.05, yf - 2.18, 11.1), (cx + k * 1.6 - 0.05, yf - 2.18, 11.1)], '窗框_铝')
    mb.face([(cx - 2.4, yf - 2.2, 0.9), (cx + 2.4, yf - 2.2, 0.9), (cx + 2.4, yf - 2.2, 4.4), (cx - 2.4, yf - 2.2, 4.4)], '玻璃_暖')
    for k in range(4):
        mb.box(cx, yf - 2.8 - k * 0.5, 0.0, 22.0 + k * 1.0, 2.4 - k * 0.5, 0.22 * (4 - k) + 0.02, '石材_浅灰', 0.0, '石材_浅灰')
    # roof crown band + railing
    E = [EF(foot[i], foot[(i + 1) % len(foot)]) for i in range(len(foot))]
    ob = mb.to_object('地标_邵逸夫科学馆_白色门廊', coll, {
        'osm_id': 162814943, '名称': '邵逸夫科学馆', '类别': '地标 · 邵逸夫科学馆',
        '说明': '白色现代楼体，南侧白色门廊 + 玻璃门厅 + 台阶',
    })
    add_text('邵逸夫科学馆', 0.95, (cx, yf - 2.36, 12.15), '铜_金', coll, name='地标_邵逸夫科学馆_门额', font='song', extrude=0.05, resolution=2)
    # small pond east of the hall (OSM water 39631953) — fountain jets + shoreline stones
    px, py = 230.0, -103.0
    mb.cylinder(px, py, 0.07, 0.34, 1.1, '石材_浅灰', 18, '石材_白')
    mb.cylinder(px, py, 0.34, 0.48, 0.62, '石材_白', 14, '石材_白')
    mb.cylinder(px, py, 0.48, 4.2, 0.095, '水_喷泉', 8, r_top=0.02, top_mat='水_喷泉')
    for a in (0.0, 1.57, 3.14, 4.71):
        mb.cylinder(px + 1.05 * math.cos(a), py + 1.05 * math.sin(a), 0.07, 2.5, 0.055, '水_喷泉', 6, r_top=0.015)
    for (rx, ry) in ((219, -111), (224, -116), (238, -115), (244, -108), (225, -93), (239, -91)):
        mb.box(rx, ry, 0.05, 1.6, 1.0, 0.33 + 0.08 * (rx % 3), '石材_暖灰', 0.5, '石材_浅灰')
    ob2 = mb.to_object('地标_邵逸夫科学馆_东侧小湖喷泉', coll, {'名称': '邵逸夫科学馆东侧小湖 · 喷泉', '类别': '地标 · 邵逸夫科学馆', 'osm_water': 39631953})
    return [ob, ob2]


# ============================================================================ 正南门（2011）
def build_south_gate(data, coll):
    gx, gy = -21.2, -472.9
    mb = MB()
    # --- outer circular plaza (ring with radial paving bands)
    R = 27.0
    ring = [(gx + R * math.cos(2 * math.pi * i / 64), gy - 3.0 + R * math.sin(2 * math.pi * i / 64)) for i in range(64)]
    mb.tris_from(ring, 0.035, '铺装_浅')
    for rr, w in ((27.0, 0.5), (21.0, 0.36), (12.5, 0.32)):
        for i in range(64):
            a0 = 2 * math.pi * i / 64; a1 = 2 * math.pi * (i + 1) / 64
            p = [(gx + (rr - w) * math.cos(a0), gy - 3 + (rr - w) * math.sin(a0)), (gx + rr * math.cos(a0), gy - 3 + rr * math.sin(a0)),
                 (gx + rr * math.cos(a1), gy - 3 + rr * math.sin(a1)), (gx + (rr - w) * math.cos(a1), gy - 3 + (rr - w) * math.sin(a1))]
            mb.tris_from(p, 0.048, '铺装_深')
    # inlaid red welcome band
    for i in range(24):
        a0 = 2 * math.pi * i / 24 + 0.02; a1 = 2 * math.pi * (i + 1) / 24 - 0.02
        p = [(gx + 15.6 * math.cos(a0), gy - 3 + 15.6 * math.sin(a0)), (gx + 17.8 * math.cos(a0), gy - 3 + 17.8 * math.sin(a0)),
             (gx + 17.8 * math.cos(a1), gy - 3 + 17.8 * math.sin(a1)), (gx + 15.6 * math.cos(a1), gy - 3 + 15.6 * math.sin(a1))]
        mb.tris_from(p, 0.047, '铺装_轴线')

    # --- main pylons (11 m)
    half = 22.0
    towers = []
    for sgn in (-1, 1):
        tx = gx + sgn * half
        towers.append(tx)
        # stepped base
        mb.box(tx, gy, 0.0, 6.4, 6.4, 0.6, '石材_浅灰', 0.0, '石材_浅灰')
        # main pylon white stone with recessed vertical flutes
        mb.box(tx, gy, 0.6, 4.8, 4.8, 9.1, '石材_白', 0.0, '石材_白')
        mb.box(tx, gy, 9.7, 5.3, 5.3, 0.55, '白色金属', 0.0, '白色金属')
        mb.box(tx, gy, 10.25, 4.4, 4.4, 0.75, '石材_白', 0.0, '石材_白')
        # glowing lantern cap
        mb.box(tx, gy, 11.0, 3.2, 3.2, 0.55, '灯_暖', 0.0, '白色金属')
        mb.box(tx, gy, 11.55, 3.9, 3.9, 0.32, '白色金属', 0.0, '白色金属')
        # vertical flutes: thin dark shadow grooves on all four faces
        for (nx, ny) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for k in (-1.35, -0.45, 0.45, 1.35):
                if nx != 0:
                    xx = tx + nx * 2.42; yy = gy + k
                    q = [(xx, yy - 0.10, 1.4), (xx, yy + 0.10, 1.4), (xx, yy + 0.10, 8.9), (xx, yy - 0.10, 8.9)]
                    if nx > 0: q.reverse()
                    mb.face(q, '石材_暖灰')
                else:
                    yy = gy + ny * 2.42; xx = tx + k
                    q = [(xx - 0.10, yy, 1.4), (xx + 0.10, yy, 1.4), (xx + 0.10, yy, 8.9), (xx - 0.10, yy, 8.9)]
                    if ny < 0: q.reverse()
                    mb.face(q, '石材_暖灰')
        # red vertical accent (山大红)
        mb.box(tx - sgn * 2.47, gy, 2.5, 0.12, 0.55, 5.8, '山大红', 0.0, '山大红')

    # --- central lintel beam with the school name, spanning between main pylons
    mb.box(gx, gy, 8.6, half * 2 - 4.6, 1.5, 1.65, '石材_白', 0.0, '白色金属')
    mb.box(gx, gy, 8.45, half * 2 - 4.0, 1.8, 0.18, '白色金属', 0.0, '白色金属')
    mb.box(gx, gy, 10.2, half * 2 - 4.4, 1.65, 0.20, '白色金属', 0.0, '白色金属')
    # support mullions under the beam (thin, keep the passage open)
    for k in (-13.0, -4.4, 4.4, 13.0):
        mb.box(gx + k, gy, 0.0, 0.46, 0.72, 8.6, '石材_白', 0.0, '石材_白')
        mb.box(gx + k, gy, 0.0, 0.75, 1.0, 0.45, '石材_浅灰', 0.0, '石材_浅灰')
    # dark plaque band behind the name
    mb.face([(gx - 11.6, gy - 0.78, 8.82), (gx + 11.6, gy - 0.78, 8.82),
             (gx + 11.6, gy - 0.78, 10.05), (gx - 11.6, gy - 0.78, 10.05)], '山大红')
    add_text('山东大学', 2.15, (gx, gy - 0.88, 9.45), '铜_金', coll, name='地标_南门_毛体校名', font='song', extrude=0.09, resolution=4)

    # --- embracing colonnade arms: sweeping from each pylon outwards & south
    for sgn in (-1, 1):
        arm = []
        for i in range(7):
            t = i / 6.0
            x = gx + sgn * (half + 2.7 + t * 12.5)
            y = gy + 0.2 - 3.8 * (t ** 1.6)
            arm.append((x, y))
            # descending square columns
            ch = 7.6 - 2.6 * t
            mb.box(x, y, 0.0, 0.56, 0.56, ch, '石材_白', 0.0, '石材_白')
            mb.box(x, y, 0.0, 0.8, 0.8, 0.32, '石材_浅灰', 0.0, '石材_浅灰')
        # curved top beam segments
        for i in range(len(arm) - 1):
            a = arm[i]; b = arm[i + 1]
            za = 7.6 - 2.6 * (i / 6.0); zb = 7.6 - 2.6 * ((i + 1) / 6.0)
            dx = b[0] - a[0]; dy = b[1] - a[1]; L = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            cx = (a[0] + b[0]) / 2; cy = (a[1] + b[1]) / 2
            mb.box(cx, cy, min(za, zb) - 0.55, L + 0.18, 0.95, abs(za - zb) + 0.55 + 0.35, '石材_白', ang, '石材_白')
        # secondary terminal tower
        ex, ey = arm[-1][0] + sgn * 1.6, arm[-1][1]
        mb.box(ex, ey, 0.0, 3.0, 3.0, 5.0, '石材_白', 0.0, '石材_白')
        mb.box(ex, ey, 5.0, 3.4, 3.4, 0.4, '白色金属', 0.0, '白色金属')
        mb.box(ex, ey, 5.4, 2.6, 2.6, 0.35, '灯_暖', 0.0, '白色金属')
        # motto wall outside terminal tower (2.2 m high, 山大红)
        wx = ex + sgn * 7.6
        mb.box(wx, ey + 0.6, 0.0, 11.0, 0.75, 2.3, '山大红', 0.0, '石材_浅灰')
        mb.box(wx, ey + 0.6, 0.0, 11.6, 1.3, 0.35, '石材_浅灰', 0.0, '石材_浅灰')
    # --- two engraved motto walls (south side)
    add_text('为天下储人才', 0.62, (gx - half - 22.5, gy - 3.2, 1.62), '铜_金', coll, name='地标_南门_校训上', font='song', extrude=0.04, resolution=2, rot=(math.pi / 2, 0, 0))
    add_text('为国家图富强', 0.62, (gx - half - 22.5, gy - 3.2, 0.82), '铜_金', coll, name='地标_南门_校训下', font='song', extrude=0.04, resolution=2, rot=(math.pi / 2, 0, 0))
    add_text('为天下储人才', 0.62, (gx + half + 22.5, gy - 3.2, 1.62), '铜_金', coll, name='地标_南门_校训上_东', font='song', extrude=0.04, resolution=2, rot=(math.pi / 2, 0, 0))
    add_text('为国家图富强', 0.62, (gx + half + 22.5, gy - 3.2, 0.82), '铜_金', coll, name='地标_南门_校训下_东', font='song', extrude=0.04, resolution=2, rot=(math.pi / 2, 0, 0))

    # --- bollards and planters around the ring
    for i in range(16):
        a = 2 * math.pi * i / 16 + math.pi / 16
        bx = gx + 19.0 * math.cos(a); by = gy - 3 + 19.0 * math.sin(a)
        if abs(bx - gx) < 17.0 and by > gy - 2:  # keep the gate passage clear
            continue
        mb.cylinder(bx, by, 0.05, 0.95, 0.22, '金属_灰', 10, '金属_灰')
        mb.cylinder(bx, by, 0.95, 1.05, 0.25, '铜_金', 10, '铜_金')
    # 2 low red stone name steles flanking the approach
    for sgn in (-1, 1):
        sx = gx + sgn * 35.0; sy = gy - 12.5
        mb.box(sx, sy, 0.0, 1.4, 0.5, 2.3, '山大红', 0.25 * sgn, '石材_浅灰')
        mb.box(sx, sy, 0.0, 2.2, 1.2, 0.28, '石材_浅灰', 0.25 * sgn, '石材_浅灰')
    ob = mb.to_object('地标_正南门_双塔柱廊_山大红校训墙', coll, {
        '名称': '中心校区正南门（2011年重建）', '类别': '地标 · 正南门',
        '高度_m': 11.9, '说明': '双主塔(11m) + 中央门额“山东大学” + 相向弧形柱廊 + 次级塔 + 环形广场 + 山大红校训景墙',
        'osm_gate_node': 2334997368,
    })
    return [ob]


# ============================================================================ 大成广场
def build_dacheng(data, coll):
    plaza = [p for p in data['plazas'] if p['id'] == 1551438634]
    mb = MB()
    tri = []
    if plaza:
        poly = ensure_ccw(plaza[0]['footprint'])
        mb.tris_from(poly, 0.042, '铺装_广场')
        tri = poly
    xc = -21.5
    # axis band between water end and library apron
    mb.face([(xc - 7.0, -326.0, 0.052), (xc + 7.0, -326.0, 0.052), (xc + 7.0, -296.0, 0.052), (xc - 7.0, -296.0, 0.052)], '铺装_轴线')
    mb.face([(xc - 9.6, -326.0, 0.056), (xc - 8.9, -326.0, 0.056), (xc - 8.9, -296.0, 0.056), (xc - 9.6, -296.0, 0.056)], '铺装_深')
    mb.face([(xc + 8.9, -326.0, 0.056), (xc + 9.6, -326.0, 0.056), (xc + 9.6, -296.0, 0.056), (xc + 8.9, -296.0, 0.056)], '铺装_深')
    for yy in range(-323, -296, 4):
        mb.face([(xc - 7.0, yy - 0.12, 0.058), (xc + 7.0, yy - 0.12, 0.058), (xc + 7.0, yy + 0.12, 0.058), (xc - 7.0, yy + 0.12, 0.058)], '铺装_深')
    # side walkway strips along the water (east/west banks)
    for x0, x1 in ((-43.0, -37.8), (-5.2, 0.0)):
        mb.face([(x0, -436.0, 0.05), (x1, -436.0, 0.05), (x1, -326.0, 0.05), (x0, -326.0, 0.05)], '铺装_步道')
    # water rim curbs
    for w in data['water']:
        if w['inside']:
            curb_ring(mb, ensure_ccw(w['footprint']), 0.42, 0.16, '石材_浅灰', '石材_白', z=0.055)
    # flagpole platform (octagon), 3 steps
    fx, fy = -20.4, -322.2
    for i, (rad, zt) in enumerate(((9.6, 0.22), (8.6, 0.44), (7.6, 0.66))):
        pts = [(fx + rad * math.cos(2 * math.pi * k / 8 + math.pi / 8), fy + rad * math.sin(2 * math.pi * k / 8 + math.pi / 8)) for k in range(8)]
        mb.prism(pts, 0.0, zt, '石材_浅灰', top_mat='石材_白')
    # flagpoles (OSM node heights) + flags
    for k, (px, py) in enumerate(((-21.7, -322.6), (-18.8, -322.4), (-20.2, -322.5))):
        mb.cylinder(px, py, 0.66, 17.0, 0.075, '白色金属', 8, '铜_金')
        mb.cylinder(px, py, 17.0, 17.22, 0.14, '铜_金', 10, '铜_金')
        # wavy flag (red) flowing east (+X) from pole
        h = 2.4; w = 3.8; z0 = 14.4
        prev = None
        for seg in range(8):
            u0 = seg / 8.0; u1 = (seg + 1) / 8.0
            def fp(u, v):
                return (px + 0.08 + u * w, py + 0.35 * math.sin(u * 6.5 + k) * u, z0 + v * h - 0.15 * u * u)
            q = [fp(u0, 0), fp(u1, 0), fp(u1, 1), fp(u0, 1)]
            mb.face(q, '旗_红', smooth=True)
        # yellow small star (abstract) on the flag
        mb.face([(px + 0.5, py + 0.02, z0 + h - 0.35), (px + 0.9, py + 0.02, z0 + h - 0.55), (px + 0.9, py + 0.02, z0 + h - 0.95), (px + 0.5, py + 0.02, z0 + h - 0.75)], '旗_黄')
    # fountains at OSM nodes (-21,-381.8) and (-20.3,-330)
    for (fx2, fy2, hh) in ((-21.0, -381.8, 8.2), (-20.4, -330.2, 5.0), (-28.0, -409.0, 3.2)):
        mb.cylinder(fx2, fy2, 0.08, 0.42, 1.3, '白色金属', 16, '白色金属')
        mb.cylinder(fx2, fy2, 0.42, 0.47, 1.05, '水_喷泉', 16, '水_喷泉')
        mb.cylinder(fx2, fy2, 0.45, hh, 0.10, '水_喷泉', 8, r_top=0.02, top_mat='水_喷泉')
        for a in (0.0, 1.57, 3.14, 4.71):
            mb.cylinder(fx2 + 0.55 * math.cos(a), fy2 + 0.55 * math.sin(a), 0.45, hh * 0.62, 0.055, '水_喷泉', 6, r_top=0.01)
        mb.disc((fx2, fy2, 0.48), (0, 0, 1), 1.6, '水_喷泉', 18)
    # 校规石 (山大红) with gold motto, at the south-west side of the square
    rx, ry = -57.0, -428.0
    mb.box(rx, ry, 0.0, 7.0, 2.2, 0.35, '石材_浅灰', 0.0, '石材_浅灰')
    # irregular monolith: two offset slabs
    mb.box(rx, ry, 0.35, 6.2, 1.8, 2.45, '山大红', 0.02, '山大红')
    mb.box(rx + 0.6, ry + 0.35, 2.55, 5.2, 1.25, 0.55, '山大红', 0.02, '山大红')
    add_text('为天下储人才 · 为国家图富强', 0.42, (rx, ry - 0.95, 1.95), '铜_金', coll, name='地标_大成广场_校规石题刻', font='song', extrude=0.05, resolution=2)
    add_text('山东大学校规', 0.24, (rx, ry - 0.95, 1.32), '铜_金', coll, name='地标_大成广场_校规石落款', font='song', extrude=0.03, resolution=2)
    # 《大学》地雕 — 9×9 m engraved stone plate east of the water
    qx, qy = 10.0, -414.0
    mb.box(qx, qy, 0.045, 9.4, 9.4, 0.05, '铺装_深', 0.0, '铺装_深')
    mb.box(qx, qy, 0.09, 8.0, 8.0, 0.025, '铺装_轴线', 0.0, '铺装_轴线')
    for k in range(5):
        mb.box(qx, qy - 3.2 + k * 1.6, 0.115, 6.4, 0.09, 0.012, '铜_暗', 0.0, '铜_暗')
    for k in range(3):
        mb.box(qx - 2.2 + k * 2.2, qy, 0.115, 0.09, 6.4, 0.012, '铜_暗', 0.0, '铜_暗')
    add_text('大学之道', 0.75, (qx, qy - 3.45, 0.2), '铜_暗', coll, name='地标_大成广场_大学地雕题', font='song', extrude=0.04, resolution=2, rot=(math.pi / 2, 0, 0))
    # 8 bronze relief tiles along axis sides
    for j, yy in enumerate((-424.0, -406.0, -388.0, -366.0)):
        for sgn, xx in ((-1, -41.0), (1, -2.0)):
            mb.box(xx, yy, 0.045, 2.2, 2.2, 0.05, '铜_暗', 0.0, '铜_暗')
            mb.box(xx, yy, 0.095, 1.75, 1.75, 0.025, '铜_青铜', 0.0, '铜_青铜')
            # embossed inner lines (gold)
            for k in (-0.55, 0.0, 0.55):
                mb.box(xx, yy + k, 0.12, 1.2, 0.06, 0.01, '铜_金', 0.0, '铜_金')
            mb.box(xx, yy, 0.12, 0.06, 1.2, 0.01, '铜_金', 0.0, '铜_金')
    # 玉琮灯柱列 (jade-cong light columns), north stretch
    for j in range(4):
        for xx in (-37.0, -6.0):
            cong_pillar(mb, xx, -299.0 - j * 7.5, 0.05, 2.55, 0.95)
    # also south along the water banks (pairs every 14 m)
    for j in range(3):
        for xx in (-46.0, 3.0):
            cong_pillar(mb, xx, -420.0 + j * 16.0, 0.05, 2.35, 0.85)

    # garden beds (raised planters) on both sides (as dark red / gold flower bands)
    for (bx0, bx1) in ((17.0, 39.0), (-88.0, -70.0)):
        for k in range(3):
            cyb = -416.0 + k * 28.0
            mb.box((bx0 + bx1) / 2, cyb, 0.04, bx1 - bx0, 12.0, 0.22, '石材_浅灰', 0.0, '草坪')
            # coloured flower strips inlaid on the planter top
            for j, (dy, matf) in enumerate(((-4.6, '花境'), (-3.2, '花境_金'), (-1.8, '花境'), (1.8, '花境_金'), (3.2, '花境'), (4.6, '花境_金'))):
                mb.face([(bx0 + 1.2, cyb + dy - 0.42, 0.265), (bx1 - 1.2, cyb + dy - 0.42, 0.265),
                         (bx1 - 1.2, cyb + dy + 0.42, 0.265), (bx0 + 1.2, cyb + dy + 0.42, 0.265)], matf)
            # central lawn panel
            mb.face([(bx0 + 1.2, cyb - 1.4, 0.262), (bx1 - 1.2, cyb - 1.4, 0.262),
                     (bx1 - 1.2, cyb + 1.4, 0.262), (bx0 + 1.2, cyb + 1.4, 0.262)], '草坪_黄')
    # benches (stone) along axis sides
    for yy in (-398.0, -380.0, -362.0, -344.0):
        for xx, fl in ((-47.5, 1), (4.5, -1)):
            bench(mb, xx, yy, 0.0, 0.0)

    ob = mb.to_object('地标_大成广场_校规石_水系_喷泉_玉琮灯柱_地雕', coll, {
        '名称': '大成广场', '类别': '地标 · 大成广场（礼乐中轴）',
        '说明': '南门→校规石→《大学》地雕→校规石→中心水系/喷泉→玉琮灯柱→青铜地雕→旗杆台→图书馆',
    })
    return [ob]


def cong_pillar(mb, x, y, z0, h, w):
    """玉琮灯柱: hollow square bronze column with a warm luminous core."""
    t = w * 0.22
    for sx, sy, ww, dd in ((-1, 0, t, w), (1, 0, t, w), (0, -1, w - 2 * t, t), (0, 1, w - 2 * t, t)):
        mb.box(x + sx * (w / 2 - t / 2), y + sy * (w / 2 - t / 2), z0, ww, dd, h, '铜_暗', 0.0, '铜_金')
    mb.box(x, y, z0 + h, w, w, 0.10, '铜_金', 0.0, '铜_金')
    mb.box(x, y, z0 + h + 0.10, w * 0.42, w * 0.42, 0.18, '灯_暖', 0.0, '铜_金')
    mb.box(x, y, z0, w * 1.25, w * 1.25, 0.14, '石材_浅灰', 0.0, '石材_浅灰')


def bench(mb, x, y, z, ang, L=2.0, color='砖_米'):
    if ang == 0.0:
        mb.box(x, y, z + 0.38, L, 0.52, 0.10, color, 0.0, color)
        mb.box(x - L / 2 + 0.12, y, z, 0.18, 0.48, 0.38, '石材_浅灰', 0.0, '石材_浅灰')
        mb.box(x + L / 2 - 0.12, y, z, 0.18, 0.48, 0.38, '石材_浅灰', 0.0, '石材_浅灰')
    else:
        mb.box(x, y, z + 0.38, 0.52, L, 0.10, color, 0.0, color)
        mb.box(x, y - L / 2 + 0.12, z, 0.48, 0.18, 0.38, '石材_浅灰', 0.0, '石材_浅灰')
        mb.box(x, y + L / 2 - 0.12, z, 0.48, 0.18, 0.38, '石材_浅灰', 0.0, '石材_浅灰')


# ============================================================================ 稷下广场
def build_jixia(data, coll):
    plaza = [p for p in data['plazas'] if p['id'] == 160843568]
    mb = MB()
    if plaza:
        poly = ensure_ccw(plaza[0]['footprint'])
        mb.tris_from(poly, 0.042, '铺装_广场')
    xc = -234.0
    # stepped cascade: 3 pools (north high, south low) + stone terraces
    pools = [(216.0, 245.0, 0.92, '水_蓝绿'), (185.0, 214.0, 0.62, '水_蓝绿'), (145.0, 183.0, 0.30, '水_蓝绿')]
    for (y0, y1, wz, _) in pools:
        mb.box(xc, (y0 + y1) / 2, 0.0, 12.6, y1 - y0 + 2.4, wz + 0.10, '石材_浅灰', 0.0, '石材_浅灰')
        mb.face([(xc - 4.8, y0 + 0.4, wz + 0.12), (xc + 4.8, y0 + 0.4, wz + 0.12),
                 (xc + 4.8, y1 - 0.4, wz + 0.12), (xc - 4.8, y1 - 0.4, wz + 0.12)], '水_蓝绿')
        # water sheet falling on the south face (white rippling strip)
        mb.face([(xc - 4.0, y0 - 0.02, wz * 0.35), (xc + 4.0, y0 - 0.02, wz * 0.35),
                 (xc + 4.0, y0 - 0.02, wz + 0.10), (xc - 4.0, y0 - 0.02, wz + 0.10)], '水_喷泉')
    # upper tall water wall at the north edge + 智泉 circular fountain
    mb.box(xc, 248.5, 0.0, 11.5, 1.3, 3.2, '石材_浅灰', 0.0, '石材_浅灰')
    mb.face([(xc - 5.0, 247.82, 0.3), (xc + 5.0, 247.82, 0.3), (xc + 5.0, 247.82, 3.22), (xc - 5.0, 247.82, 3.22)], '水_喷泉')
    # 智泉 fountain basin at OSM node (-233.6, 257)
    fx, fy = -233.6, 257.0
    mb.cylinder(fx, fy, 0.05, 0.55, 5.0, '石材_浅灰', 28, '石材_浅灰')
    mb.cylinder(fx, fy, 0.55, 0.60, 4.55, '水_蓝绿', 28, '水_蓝绿')
    mb.cylinder(fx, fy, 0.6, 1.4, 0.65, '铜_青铜', 14, '铜_青铜')
    mb.cylinder(fx, fy, 1.4, 3.0, 0.35, '铜_青铜', 12, r_top=0.1, top_mat='铜_金')
    for i in range(8):
        a = 2 * math.pi * i / 8
        mb.cylinder(fx + 2.6 * math.cos(a), fy + 2.6 * math.sin(a), 0.6, 2.1, 0.06, '水_喷泉', 6, r_top=0.015)
    mb.cylinder(fx, fy, 3.0, 6.2, 0.085, '水_喷泉', 8, r_top=0.02)

    # 齐文化墙 (west edge): red stone wall with gold relief panels and a coping
    wx = -252.0; wyc = 190.0
    mb.box(wx, wyc, 0.0, 0.9, 54.0, 3.3, '山大红', 0.0, '石材_浅灰')
    mb.box(wx, wyc, 3.3, 1.4, 55.0, 0.35, '石材_浅灰', 0.0, '石材_浅灰')
    mb.box(wx, wyc, 0.0, 1.6, 55.5, 0.35, '石材_浅灰', 0.0, '石材_浅灰')
    for k in range(5):
        yy = wyc - 21.0 + k * 10.5
        mb.box(wx + 0.48, yy, 0.75, 0.05, 7.6, 1.9, '铜_暗', 0.0, '铜_暗')
        mb.box(wx + 0.52, yy, 0.9, 0.05, 7.2, 1.6, '铜_青铜', 0.0, '铜_青铜')
        for j in range(3):
            mb.box(wx + 0.56, yy, 1.25 + j * 0.38, 0.02, 5.4, 0.10, '铜_金', 0.0, '铜_金')
    add_text('稷下学宫', 1.25, (wx + 0.62, wyc, 2.72), '铜_金', coll, name='地标_稷下广场_齐文化墙题刻', font='song', extrude=0.06, resolution=3, rot=(math.pi / 2, 0, math.pi / 2))

    # 镂空雕塑: two open "玉璧" rings on a low plinth at the south end
    sx, sy = -234.0, 121.0
    mb.box(sx, sy, 0.0, 9.0, 3.2, 0.45, '石材_浅灰', 0.0, '石材_浅灰')
    torus(mb, sx, sy + 0.1, 4.2, 3.3, 0.40, '雕塑_不锈钢', 32, 10, 'xz')
    torus(mb, sx + 0.4, sy + 0.1, 4.0, 2.3, 0.30, '铜_金', 28, 9, 'xz')
    mb.box(sx, sy, 0.45, 1.2, 0.8, 0.9, '石材_浅灰', 0.0, '石材_浅灰')

    # 十圣石 along the east side: 10 standing steles with gold plaques
    for k in range(10):
        yy = 122.0 + k * 12.0
        xx = -212.0
        hh = 1.5 + (k * 7 % 5) * 0.13
        ww = 0.72 + (k % 3) * 0.12
        mb.box(xx, yy, 0.0, ww + 0.5, 1.8, 0.26, '石材_浅灰', 0.0, '石材_浅灰')
        mb.box(xx, yy, 0.26, ww, 0.75, hh, '石材_暖灰', 0.08 * (k % 3 - 1), '石材_浅灰')
        mb.box(xx, yy - 0.385, 0.26 + hh * 0.55, ww * 0.62, 0.03, hh * 0.30, '铜_金', 0.0, '铜_金')

    # sunken-plaza stepped seating on both long sides
    for sgn, xx in ((-1, -248.5), (1, -219.5)):
        for r in range(3):
            mb.box(xx + sgn * r * 0.9, 185.0, 0.0, 0.9, 100.0, 0.28 + r * 0.28, '石材_浅灰', 0.0, '石材_浅灰')
    # 玉琮 pillars flanking the cascade
    for k in range(3):
        for xx in (-243.0, -225.0):
            cong_pillar(mb, xx, 150.0 + k * 28.0, 0.05, 2.4, 0.85)
    # benches near the lower pool
    for k in range(3):
        bench(mb, -243.5, 137.0 + k * 9.0, 0.0, 1.57)
        bench(mb, -224.5, 137.0 + k * 9.0, 0.0, 1.57)

    ob = mb.to_object('地标_稷下广场_下沉水景_齐文化墙_玉璧雕塑_十圣石', coll, {
        '名称': '稷下广场', '类别': '地标 · 稷下广场（齐文化）',
        '说明': '三级叠水 + 智泉 + 齐文化红墙 + 玉璧镂空雕塑 + 十圣石 + 玉琮灯柱 + 阶梯坐席',
    })
    return [ob]


# ============================================================================ 体育场 / 田径场
def poly_loop_ribbon(mb, poly, width, z, mat):
    outer = offset_poly(poly, width / 2); inner = inset_poly(poly, width / 2)
    n = len(poly)
    for i in range(n):
        mb.face([(inner[i][0], inner[i][1], z), (outer[i][0], outer[i][1], z),
                 (outer[(i + 1) % n][0], outer[(i + 1) % n][1], z), (inner[(i + 1) % n][0], inner[(i + 1) % n][1], z)], mat)


def ring_flat(mb, cx, cy, r0, r1, z, mat, n=40):
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
        mb.face([(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z), (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z),
                 (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z), (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z)], mat)


def build_stadium(data, coll):
    pmap = {p['id']: p for p in data['pitches']}
    mb = MB()
    # apron
    p_all = ensure_ccw(pmap[970108717]['footprint'])
    mb.tris_from(p_all, 0.032, '铺装_浅')
    track = ensure_ccw(pmap[162817947]['footprint'])
    mb.tris_from(track, 0.048, '塑胶跑道')
    inner = inset_poly(track, 10.4)
    mb.tris_from(inner, 0.056, '运动场草')
    # lanes: 8 lane lines (0.08m white) between inner and outer
    for k in range(9):
        d = 0.35 + k * 1.25
        lane = inset_poly(track, 10.4 - d)
        poly_loop_ribbon(mb, lane, 0.075, 0.064, '标线_白')
    # football field
    fp = ensure_ccw(pmap[160895859]['footprint'])
    mb.tris_from(fp, 0.060, '运动场草')
    fxs = [p[0] for p in fp]; fys = [p[1] for p in fp]
    fx0, fx1, fy0, fy1 = min(fxs), max(fxs), min(fys), max(fys)
    stripe_w = (fy1 - fy0) / 12.0
    for k in range(1, 12, 2):
        ya = fy0 + k * stripe_w + 0.18; yb = fy0 + (k + 1) * stripe_w - 0.18
        mb.face([(fx0 + 0.3, ya, 0.063), (fx1 - 0.3, ya, 0.063), (fx1 - 0.3, yb, 0.063), (fx0 + 0.3, yb, 0.063)], '运动场草_浅')
    def line(x0, y0, x1, y1, w=0.12, z=0.068):
        if abs(x1 - x0) > abs(y1 - y0):
            mb.face([(x0, y0 - w / 2, z), (x1, y0 - w / 2, z), (x1, y0 + w / 2, z), (x0, y0 + w / 2, z)], '标线_白')
        else:
            mb.face([(x0 - w / 2, y0, z), (x0 + w / 2, y0, z), (x0 + w / 2, y1, z), (x0 - w / 2, y1, z)], '标线_白')
    line(fx0 + 0.3, fy0 + 0.3, fx1 - 0.3, fy0 + 0.3); line(fx0 + 0.3, fy1 - 0.3, fx1 - 0.3, fy1 - 0.3)
    line(fx0 + 0.3, fy0 + 0.3, fx0 + 0.3, fy1 - 0.3); line(fx1 - 0.3, fy0 + 0.3, fx1 - 0.3, fy1 - 0.3)
    line(fx0 + 0.3, (fy0 + fy1) / 2, fx1 - 0.3, (fy0 + fy1) / 2, 0.12)
    fcx = (fx0 + fx1) / 2; fcy = (fy0 + fy1) / 2
    ring_flat(mb, fcx, fcy, 9.0, 9.12, 0.068, '标线_白', 40)
    for sgn, yy in ((-1, fy0 + 17.0), (1, fy1 - 17.0)):
        x0 = fcx - 20.15; x1 = fcx + 20.15
        line(x0, yy, x1, yy); line(x0, yy, x0, (fcy if sgn < 0 else fcy)) if False else None
        # penalty box 16.5m x 40.3m
        yb = yy + (16.5 if sgn < 0 else -16.5)
        line(x0, yy, x0, yb); line(x1, yy, x1, yb); line(x0, yb, x1, yb)
        # six yard box and goal
        xa = fcx - 9.16; xb = fcx + 9.16; yg = yy + (5.5 if sgn < 0 else -5.5)
        line(xa, yy, xa, yg); line(xb, yy, xb, yg); line(xa, yg, xb, yg)
        for xx in (fcx - 3.66, fcx + 3.66):
            mb.box(xx, yy + sgn * 0.55, 0.06, 0.14, 0.14, 2.44, '白色金属', 0.0, '白色金属')
        mb.box(fcx, yy + sgn * 0.55, 2.44, 7.46, 0.14, 0.14, '白色金属', 0.0, '白色金属')
    # west grandstand: 8 tiers, seats, canopy on steel posts
    sy0, sy1 = 151.5, 240.0
    for r in range(8):
        xa = -176.6 - (r + 1) * 0.95; xb = -176.6 - r * 0.95
        zt = 0.5 + r * 0.48
        mb.box((xa + xb) / 2, (sy0 + sy1) / 2, 0.0, xb - xa, sy1 - sy0, zt, '石材_浅灰' if r % 2 else '石材_白', 0.0, '石材_浅灰')
        mb.face([(xa + 0.06, sy0 + 0.4, zt + 0.025), (xb - 0.14, sy0 + 0.4, zt + 0.025), (xb - 0.14, sy1 - 0.4, zt + 0.025), (xa + 0.06, sy1 - 0.4, zt + 0.025)],
                '山大红' if r % 2 else '球场_蓝')
    # back wall
    mb.box(-184.8, (sy0 + sy1) / 2, 0.0, 0.45, sy1 - sy0, 5.2, '石材_浅灰', 0.0, '石材_浅灰')
    # canopy: sloping plate
    for k in range(8):
        yy0 = sy0 + k * (sy1 - sy0) / 8; yy1 = sy0 + (k + 1) * (sy1 - sy0) / 8
        mb.face([(-189.0, yy0, 11.2), (-189.0, yy1, 11.2), (-176.5, yy1, 9.6), (-176.5, yy0, 9.6)], '白色金属')
        mb.face([(-189.0, yy0, 11.2), (-176.5, yy0, 9.6), (-176.5, yy1, 9.6), (-189.0, yy1, 11.2)], '浅灰金属')
    mb.box(-189.0, (sy0 + sy1) / 2, 10.5, 0.4, sy1 - sy0, 0.9, '白色金属', 0.0, '白色金属')
    for k in range(7):
        yy = sy0 + 4.0 + k * (sy1 - sy0 - 8) / 6
        mb.box(-188.2, yy, 0.0, 0.34, 0.34, 10.6, '白色金属', 0.0, '白色金属')
    # front railing
    mb.box(-176.5, (sy0 + sy1) / 2, 0.55, 0.10, sy1 - sy0, 1.0, '金属_灰', 0.0, '金属_灰')
    # edge apron path
    mb.face([(-195.2, 100.0, 0.034), (-196.0, 100.0, 0.034), (-196.0, 262.0, 0.034), (-195.2, 262.0, 0.034)], '标线_白')
    ob = mb.to_object('地标_体育场_400m跑道_足球场_西看台', coll, {
        '名称': '中心校区体育场（田径场 · 足球场）', '类别': '地标 · 体育场',
        '说明': 'OSM 跑道与足球场轮廓；8 道塑胶跑道 + 白色道线；标准足球场标线；8 排西看台 + 悬挑雨棚',
        'osm_track': 162817947, 'osm_pitch': 160895859,
    })
    return [ob], (-190.0, -176.6, sy0, sy1, 5.2)


def build_basketball(data, coll):
    p = {x['id']: x for x in data['pitches']}.get(160898766)
    if not p: return []
    poly = ensure_ccw(p['footprint'])
    mb = MB()
    mb.tris_from(poly, 0.045, '球场_蓝')
    xs = [q[0] for q in poly]; ys = [q[1] for q in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    # border line of the whole court group
    def line(ax, ay, bx, by, w=0.12, z=0.06):
        if abs(bx - ax) > abs(by - ay):
            mb.face([(ax, ay - w / 2, z), (bx, ay - w / 2, z), (bx, ay + w / 2, z), (ax, ay + w / 2, z)], '标线_白')
        else:
            mb.face([(ax - w / 2, ay, z), (ax + w / 2, ay, z), (ax + w / 2, by, z), (ax - w / 2, by, z)], '标线_白')
    line(x0 + 0.4, y0 + 0.4, x1 - 0.4, y0 + 0.4); line(x0 + 0.4, y1 - 0.4, x1 - 0.4, y1 - 0.4)
    line(x0 + 0.4, y0 + 0.4, x0 + 0.4, y1 - 0.4); line(x1 - 0.4, y0 + 0.4, x1 - 0.4, y1 - 0.4)
    # 2 columns x 3 rows of courts (28 x 15 m)
    cols = 2; rows = 3
    cw = (x1 - x0 - 1.2) / cols; ch = (y1 - y0 - 1.2) / rows
    for i in range(cols):
        for j in range(rows):
            xc = x0 + 0.6 + (i + 0.5) * cw; yc = y0 + 0.6 + (j + 0.5) * ch
            line(xc - 14.0, yc - 7.5, xc + 14.0, yc - 7.5); line(xc - 14.0, yc + 7.5, xc + 14.0, yc + 7.5)
            line(xc - 14.0, yc - 7.5, xc - 14.0, yc + 7.5); line(xc + 14.0, yc - 7.5, xc + 14.0, yc + 7.5)
            line(xc, yc - 7.5, xc, yc + 7.5)
            ring_flat(mb, xc, yc, 1.8, 1.9, 0.06, '标线_白', 24)
            for sgn in (-1, 1):
                gx0 = xc + sgn * 14.0
                # key rectangle + hoop
                mb.box(gx0 - sgn * 2.9, yc, 0.05, 5.8, 4.9, 0.015, '球场_红', 0.0, '球场_红')
                mb.box(gx0 - sgn * 1.2, yc, 0.06, 0.14, 0.14, 3.3, '金属_灰', 0.0, '金属_灰')
                mb.box(gx0 - sgn * 1.35, yc, 3.0, 0.08, 1.8, 1.05, '白色金属', 0.0, '白色金属')
                # ring (octagon)
                for k in range(6):
                    a0 = 2 * math.pi * k / 6; a1 = 2 * math.pi * (k + 1) / 6
                    mb.face([(gx0 - sgn * 0.55, yc + 0.23 * math.cos(a0), 3.05 + 0.0),
                             (gx0 - sgn * 0.55, yc + 0.23 * math.cos(a1), 3.05),
                             (gx0 - sgn * 0.75, yc + 0.23 * math.cos(a1), 3.05),
                             (gx0 - sgn * 0.75, yc + 0.23 * math.cos(a0), 3.05)], '铜_金')
    ob = mb.to_object('地标_篮球场_六片_标线与篮架', coll, {'名称': '中心校区篮球场（6片）', '类别': '体育 · 篮球场', '说明': 'OSM 球场轮廓上叠加 2×3 片篮球场标线与篮架（示意）'})
    return [ob]


# ============================================================================ 文渊林 / 八马同槽
def build_wenyuanlin(data, coll):
    mb = MB()
    # gravel paths crossing the little forest
    pts_ns = [(-128.0, -240.0), (-126.0, -224.0), (-130.0, -206.0), (-127.0, -188.0), (-129.0, -170.0), (-127.0, -160.0)]
    from jinan_common import ribbon
    for q in ribbon(pts_ns, 2.6, 0.062):
        mb.face(q, '铺装_步道')
    pts_ew = [(-154.0, -201.0), (-140.0, -199.0), (-128.0, -204.0), (-116.0, -199.0), (-102.0, -201.0)]
    for q in ribbon(pts_ew, 2.5, 0.064):
        mb.face(q, '铺装_步道')
    # a small round clearing at the crossing
    disc = [(-128.0 + 4.6 * math.cos(2 * math.pi * i / 24), -201.0 + 4.6 * math.sin(2 * math.pi * i / 24)) for i in range(24)]
    mb.tris_from(disc, 0.066, '铺装_浅')
    # stone tables + stools (5 groups)
    tables = [(-136.0, -216.0), (-119.0, -212.0), (-136.0, -185.0), (-119.0, -182.0), (-126.0, -196.0)]
    for (tx, ty) in tables:
        mb.cylinder(tx, ty, 0.05, 0.80, 0.56, '石材_浅灰', 16, '石材_白')
        mb.cylinder(tx, ty, 0.0, 0.14, 0.30, '石材_浅灰', 12, '石材_浅灰')
        for k in range(4):
            a = 2 * math.pi * k / 4 + 0.5
            sx = tx + 1.25 * math.cos(a); sy = ty + 1.25 * math.sin(a)
            mb.cylinder(sx, sy, 0.05, 0.46, 0.23, '石材_浅灰', 12, '石材_白')
    # wooden benches under trees
    for (bx, by, ba) in ((-146.0, -208.0, 1.57), (-111.0, -222.0, 1.57), (-143.0, -181.0, 0.2), (-112.0, -185.0, 1.3), (-132.0, -238.0, 0.1)):
        bench(mb, bx, by, 0.05, ba, 1.9, '砖_米')
        mb.box(bx, by + 0.32, 0.48, 1.9, 0.09, 0.55, '砖_米', 0.0, '砖_米') if ba == 0.0 else None
    # tree-corridor pergola on the east edge (long corridor): 6 posts × 2 rows + timber beams
    for i in range(7):
        yy = -231.0 + i * 5.5
        for xx in (-108.0, -103.6):
            mb.box(xx, yy, 0.05, 0.26, 0.26, 3.0, '砖_米', 0.0, '砖_米')
        mb.box(-105.8, yy, 3.05, 5.4, 0.20, 0.26, '砖_米', 0.0, '砖_米')
    for k in range(18):
        yy = -230.0 + k * 2.0
        mb.box(-105.8, yy, 3.32, 5.6, 0.12, 0.10, '砖_米', 0.0, '砖_米')
    # name stone 文渊林
    mb.box(-139.5, -234.0, 0.04, 2.8, 1.0, 0.35, '石材_浅灰', 0.0, '石材_浅灰')
    mb.box(-139.5, -234.0, 0.39, 1.9, 0.75, 1.45, '石材_暖灰', 0.06, '石材_浅灰')
    add_text('文渊林', 0.56, (-139.5, -234.42, 1.22), '铜_金', coll, name='地标_文渊林_景石题刻', font='song', extrude=0.04, resolution=3)
    # low timber platform under the trees (for the stone-table clearing)
    mb.box(-126.0, -196.0, 0.0, 9.0, 6.0, 0.10, '砖_米', 0.0, '砖_米')
    ob = mb.to_object('地标_文渊林_法桐隧道_石桌木椅_长廊', coll, {
        '名称': '文渊林（小树林）', '类别': '地标 · 文渊林（法桐林）',
        '说明': 'OSM 小树林轮廓；法桐密林（在植被实例中）、碎石步道、石桌石凳、木椅、木长廊、景石',
    })
    return [ob]


def add_horse(mb, cx, cy, ang, s=1.0):
    ca, sa = math.cos(ang), math.sin(ang)
    def tr(x, y): return (cx + (x * ca - y * sa) * s, cy + (x * sa + y * ca) * s)
    def bx(x, y, z0, w, d, h, mat, a=0.0):
        px, py = tr(x, y)
        mb.box(px, py, z0, w * s, d * s, h * s, mat, ang + a, mat)
    # legs
    for lx, ly in ((-0.55, -0.16), (-0.55, 0.16), (0.50, -0.16), (0.50, 0.16)):
        bx(lx, ly, 0.0, 0.12, 0.12, 0.85, '铜_青铜')
    # body
    bx(0, 0, 0.82, 1.35, 0.42, 0.52, '铜_青铜')
    bx(0.55, 0, 0.95, 0.55, 0.38, 0.42, '铜_青铜')
    # neck & head (props using lean boxes via rotated slab; approximate with boxes)
    bx(0.80, 0, 1.15, 0.34, 0.30, 0.70, '铜_青铜', 0.4)
    bx(1.03, 0, 1.72, 0.55, 0.24, 0.26, '铜_青铜', 0.25)
    # ears, mane, tail
    bx(0.86, 0, 1.86, 0.10, 0.10, 0.22, '铜_青铜')
    bx(-0.62, 0, 1.15, 0.16, 0.14, 0.72, '铜_青铜', -0.5)
    bx(-0.74, 0, 0.60, 0.10, 0.10, 0.62, '铜_青铜', -0.2)


def build_horse_sculpture(coll):
    mb = MB()
    cx, cy = -118.7, -135.6
    # low oval plinth
    mb.cylinder(cx, cy, 0.0, 0.32, 6.0, '石材_浅灰', 32, '石材_浅灰')
    mb.cylinder(cx, cy, 0.32, 0.42, 5.5, '石材_白', 32, '石材_白')
    mb.box(cx, cy, 0.42, 6.4, 1.0, 0.55, '石材_浅灰', 0.0, '石材_白')
    # 8 bronze horses in two rows facing each other across the trough
    for i in range(4):
        for sgn in (-1, 1):
            xx = cx - 3.3 + i * 2.2
            yy = cy + sgn * 1.75
            add_horse(mb, xx, yy, 0.0 if sgn < 0 else math.pi, 0.85)
    ob = mb.to_object('地标_八马同槽_铜像', coll, {
        '名称': '八马同槽铜像', '类别': '地标 · 雕塑', 'osm_node': 4437260107,
        '说明': 'OSM 节点定位 · 两组四匹青铜奔马 + 石槽 · 示意性再创作',
    })
    return [ob]


# ============================================================================ 北门 / 西门 / 南2门
def build_other_gates(data, coll):
    objs = []
    gates = {g['name']: g for g in data.get('gates', []) if g.get('name')}
    specs = [('北2门', '山东大学 · 北门', 5.8, 12.0, False), ('西门', '山东大学 · 西门', 5.2, 10.0, True)]
    for nm, title, h, span, side in specs:
        g = gates.get(nm)
        if not g: continue
        gx, gy = g['x'], g['y']
        mb = MB()
        if side:
            for sgn in (-1, 1):
                mb.box(gx, gy + sgn * span / 2, 0.0, 2.2, 2.0, h, '石材_白', 0.0, '石材_白')
                mb.box(gx, gy + sgn * (span / 2), h, 2.6, 2.4, 0.35, '白色金属', 0.0, '白色金属')
            mb.box(gx, gy, h - 1.3, 1.2, span + 2.0, 1.5, '石材_白', 0.0, '白色金属')
            mb.box(gx, gy, h - 0.1, 1.0, span + 2.3, 0.24, '山大红', 0.0, '山大红')
            add_text(title, 0.9, (gx - 0.65, gy, h - 0.6), '铜_金', coll, rot=(math.pi / 2, 0, -math.pi / 2), name='地标_' + nm + '_门额', font='song', extrude=0.05, resolution=2)
        else:
            for sgn in (-1, 1):
                mb.box(gx + sgn * span / 2, gy, 0.0, 2.0, 2.0, h, '石材_白', 0.0, '石材_白')
                mb.box(gx + sgn * span / 2, gy, h, 2.4, 2.4, 0.35, '白色金属', 0.0, '白色金属')
            mb.box(gx, gy, h - 1.4, span + 2.0, 1.1, 1.4, '石材_白', 0.0, '白色金属')
            mb.box(gx, gy, h + 0.0, span + 2.2, 0.9, 0.22, '山大红', 0.0, '山大红')
            add_text(title, 0.78, (gx, gy - 0.58, h - 0.7), '铜_金', coll, name='地标_' + nm + '_门额', font='song', extrude=0.05, resolution=2)
        ob = mb.to_object('地标_' + nm + '_校门', coll, {'名称': nm, '类别': '地标 · 校门', '说明': '次要校门（简化门廊，非精修）'})
        objs.append(ob)
    return objs
