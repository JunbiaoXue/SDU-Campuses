"""Qingdao campus civic places: West Gate + Yuxian Square, Huiwen Square, Huagang/Zhensheng
courtyard complexes, Fenghuangju terracotta-roof living quarters, and the other gates."""
import math, random, bpy
from qingdao_common import (MB, ensure_ccw, sarea, centroid, inset_poly, offset_poly, pip, min_area_rect,
                            rect_pts, rot2, add_text)
import qingdao_buildings as QB
from qingdao_buildings import EF, QSTYLES
import qingdao_site as QS
from qingdao_roofs import hip_roof, hip_roof_ring, beam, add_pitched_roof, decompose_ortho


# ------------------------------------------------------------------ small helpers
def rect_flat(mb, cx, cy, w, d, z, mat, ang=0.0):
    pts = rect_pts(cx, cy, w, d, ang)
    mb.face([(p[0], p[1], z) for p in pts], mat)


def ring_flat(mb, cx, cy, r0, r1, z, mat, n=40, ang=0.0):
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
        p0 = (cx + r0 * math.cos(a0), cy + r0 * math.sin(a0)); p1 = (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0))
        p2 = (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1)); p3 = (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1))
        mb.face([(p0[0], p0[1], z), (p1[0], p1[1], z), (p2[0], p2[1], z), (p3[0], p3[1], z)], mat)


def circle_flat(mb, cx, cy, r, z, mat, n=40):
    for i in range(1, n - 1):
        a0 = 0.0; a1 = 2 * math.pi * i / n; a2 = 2 * math.pi * (i + 1) / n
        mb.face([(cx, cy, z), (cx + r * math.cos(a1), cy + r * math.sin(a1), z), (cx + r * math.cos(a2), cy + r * math.sin(a2), z)], mat)


def radial_band(mb, cx, cy, r0, r1, z, mats, n=24, phase=0.0):
    for i in range(n):
        a0 = phase + 2 * math.pi * i / n; a1 = phase + 2 * math.pi * (i + 1) / n
        mb.face([(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0), z), (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0), z),
                 (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1), z), (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1), z)], mats[i % len(mats)])


def basin(mb, cx, cy, r_pool, r_rim, z_ground, z_rim, mat_rim='石材_线脚', mat_water='水_蓝绿', n=36, mat_side='石材_馆暖'):
    # water disc at z_ground+small, rim ring top and side
    circle_flat(mb, cx, cy, r_pool, z_ground + 0.03, mat_water, n)
    ring_flat(mb, cx, cy, r_pool, r_rim, z_rim, mat_rim, n)
    ring_flat(mb, cx, cy, r_pool, r_rim, z_rim - 0.10, mat_side, n, )
    # inner wall (visible above water)
    for i in range(n):
        a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
        p0 = (cx + r_pool * math.cos(a0), cy + r_pool * math.sin(a0)); p1 = (cx + r_pool * math.cos(a1), cy + r_pool * math.sin(a1))
        mb.face([(p0[0], p0[1], z_ground + 0.03), (p0[0], p0[1], z_rim), (p1[0], p1[1], z_rim), (p1[0], p1[1], z_ground + 0.03)], mat_side)
        q0 = (cx + r_rim * math.cos(a0), cy + r_rim * math.sin(a0)); q1 = (cx + r_rim * math.cos(a1), cy + r_rim * math.sin(a1))
        mb.face([(q0[0], q0[1], z_ground), (q1[0], q1[1], z_ground), (q1[0], q1[1], z_rim), (q0[0], q0[1], z_rim)], mat_rim)


def bench(mb, x, y, z, ang, L=2.2, mat='木_暖'):
    # seat slab, slatted back, metal legs
    mb.box(x, y, z + 0.42, L, 0.52, 0.09, mat, ang, mat)
    ca, sa = math.cos(ang), math.sin(ang)
    bx = x - sa * 0.25; by = y + ca * 0.25
    mb.box(bx, by, z + 0.52, L, 0.09, 0.46, mat, ang, mat)
    for s in (-1, 1):
        lx = x + ca * s * (L / 2 - 0.18); ly = y + sa * s * (L / 2 - 0.18)
        mb.box(lx, ly, z, 0.10, 0.50, 0.43, '金属_灰', ang, '金属_灰')
        mb.box(lx - sa * 0.25, ly + ca * 0.25, z + 0.43, 0.08, 0.08, 0.56, '金属_灰', ang, '金属_灰')


def fountain_jets(mb, cx, cy, base_z, r, n=6, h=2.4, center=4.2):
    mb.cylinder(cx, cy, base_z, base_z + 0.5, r * 0.45, '石材_线脚', 14, '石材_线脚')
    mb.cylinder(cx, cy, base_z + 0.5, base_z + center, 0.14, '水_喷泉', 8, '水_喷泉', r_top=0.05)
    for k in range(n):
        a = 2 * math.pi * k / n
        x = cx + r * math.cos(a); y = cy + r * math.sin(a)
        mb.cylinder(x, y, base_z, base_z + h * (0.8 + 0.2 * ((k % 2))), 0.07, '水_喷泉', 6, '水_喷泉', r_top=0.035)
        # arcing water hint: small tilted bright strip from jet top outward
        mb.box(x + (r * 0.35) * math.cos(a), y + (r * 0.35) * math.sin(a), base_z + 0.2, 0.8, 0.05, 0.05, '水_喷泉', a, '水_喷泉')


def flagpole(mb, x, y, h, flag_mat='旗_红', ang=0.0):
    mb.box(x, y, 0.0, 0.9, 0.9, 0.35, '石材_线脚', 0.0, '石材_线脚')
    mb.cylinder(x, y, 0.35, h, 0.085, '金属_灰', 8, '金属_灰', r_top=0.055)
    mb.cylinder(x, y, h, h + 0.24, 0.17, '铜_金', 8, '铜_金')
    # flag (slightly waving 3-segment ribbon)
    ca, sa = math.cos(ang), math.sin(ang)
    w = 2.4; hf = 1.55; z0 = h - 0.25
    prev = None
    for i in range(5):
        u = i / 4.0
        fx = x + ca * (w * u); fy = y + sa * (w * u)
        off = 0.22 * math.sin(u * math.pi * 1.6)
        px = fx - sa * off; py = fy + ca * off
        zz = z0 - 0.22 * u
        cur = ((px, py, zz), (px, py, zz - hf + 0.2 * math.sin(u * 2.4)))
        if prev:
            mb.face([prev[0], cur[0], cur[1], prev[1]], flag_mat)
        prev = cur


# ============================================================================ WEST GATE + YUXIAN SQUARE
def build_west_gate(data, coll):
    GX, GCY = -181.5, 64.0
    mb = MB()
    # gate forecourt paving
    rect_flat(mb, GX + 2.0, GCY, 66.0, 48.0, 0.034, '铺装_暖灰')
    rect_flat(mb, GX, GCY, 24.0, 13.0, 0.040, '铺装_浅')
    # dark stone inlay bands
    for dx in (-17.0, 17.0):
        mb.box(GX + dx, GCY, 0.034, 0.6, 46.0, 0.012, '铺装_深')
    for sy in (-1, 1):
        ty = GCY + sy * 10.0
        # stepped base
        mb.box(GX, ty, 0.0, 11.6, 12.0, 1.5, '石材_基座深', 0.0, '石材_基座深')
        mb.box(GX, ty, 1.5, 9.6, 10.0, 12.7, '石材_馆暖', 0.0, '石材_线脚')
        # corner piers
        for px in (-1, 1):
            for py in (-1, 1):
                mb.box(GX + px * 4.35, ty + py * 4.55, 1.5, 1.35, 1.35, 12.9, '石材_线脚', 0.0, '石材_线脚')
        # horizontal stone courses & rustication
        for zz in (3.0, 5.0, 7.0, 9.0, 11.0, 12.8):
            mb.box(GX, ty, zz, 9.86, 10.26, 0.20, '石材_线脚', 0.0, '石材_线脚')
        # recessed panels on west/east faces
        for sx in (-1, 1):
            ef = EF((GX + sx * 4.8, ty - 5.0), (GX + sx * 4.8, ty + 5.0)) if sx == 1 else EF((GX - 4.8, ty + 5.0), (GX - 4.8, ty - 5.0))
            mid = ef.L / 2
            # tall dark-glass slit kept low; clean stone above carries the inscription
            a = mid - 0.55; b = mid + 0.55
            ef.quad(mb, a - 0.24, b + 0.24, 4.55, 8.0, 0.045, '石材_线脚')
            ef.quad(mb, a, b, 4.85, 7.70, 0.062, '玻璃_深')
            ef.quad(mb, mid - 0.05, mid + 0.05, 4.85, 7.70, 0.08, '铜_金')
            ef.quad(mb, a, b, 5.62, 5.74, 0.08, '铜_金'); ef.quad(mb, a, b, 6.50, 6.62, 0.08, '铜_金')
            # narrow flanking louvre slits (bronze grilles)
            for t in (mid - 2.6, mid + 2.6):
                ef.quad(mb, t - 0.32, t + 0.32, 4.9, 7.5, 0.055, '石材_基座深')
                for q in range(5):
                    ef.quad(mb, t - 0.32, t + 0.32, 5.05 + q * 0.50, 5.14 + q * 0.50, 0.07, '铜_金')
            # bronze wall sconces flanking the entrance plaque
            for t in (mid - 3.9, mid + 3.9):
                ef.quad(mb, t - 0.14, t + 0.14, 4.4, 5.25, 0.16, '铜_青绿')
                ef.quad(mb, t - 0.09, t + 0.09, 4.55, 5.05, 0.20, '灯_暖')
            # bronze base plaque
            ef.quad(mb, mid - 1.7, mid + 1.7, 2.0, 3.25, 0.055, '铜板_暗')
            ef.quad(mb, mid - 1.58, mid + 1.58, 2.10, 3.15, 0.075, '铜_板_竹简' if False else '铜板_竹简')
        # cornice layers
        mb.box(GX, ty, 14.2, 10.4, 10.8, 0.42, '石材_线脚', 0.0, '石材_线脚')
        mb.box(GX, ty, 14.62, 11.2, 11.6, 0.50, '石材_线脚', 0.0, '石材_线脚')
        mb.box(GX, ty, 15.12, 10.4, 10.8, 0.34, '石材_馆白', 0.0, '石材_馆白')
        mb.box(GX, ty, 15.46, 10.9, 11.3, 0.44, '石材_线脚', 0.0, '石材_线脚')
        # stone-slab pyramidal cap with bronze finial
        hip_roof(mb, GX, ty, 9.6, 10.0, 0.0, 15.9, 18.45, oh=0.55, mat='石材_馆暖', rib_mat='石材_线脚', ridge_mat='石材_基座深',
                 ribs=False, ridges=False, drop=0.30)
        for px in (-1, 1):
            for py in (-1, 1):
                beam(mb, (GX + px * 5.25, ty + py * 5.45, 15.95), (GX, ty, 18.5), 0.34, 0.20, '石材_基座深')
        mb.cylinder(GX, ty, 18.3, 19.4, 0.28, '铜_金', 10, '铜_金', r_top=0.06)
        mb.cylinder(GX, ty, 18.9, 19.25, 0.46, '铜_金', 12, '铜_金')
        QS.add_col(rect_pts(GX, ty, 10.2, 10.6), 19.2, '正门石塔')
    # keep the gate-to-square axis corridor clear of automatic tree scatter
    QS.block_zone([(-242.0, 51.0), (-154.0, 51.0), (-154.0, 79.0), (-242.0, 79.0)])
    # gate threshold darker stone band (flush)
    rect_flat(mb, GX, GCY, 5.6, 9.4, 0.044, '铺装_浅')
    rect_flat(mb, GX, GCY, 3.0, 9.4, 0.047, '铺装_深蓝灰')
    ob = mb.to_object('地标_正门_两座厚重石塔与题字', coll, {'名称': '山东大学青岛校区正门（西门）', '形制': '两座厚重石塔 + 毛体题字位置（金铜色宋体仿真）', '置信度': '材质/塔高为参考公开游记的风格化再创作'})
    # inscriptions on west face of the south (right-hand) tower
    ty = GCY - 10.0
    add_text('山东大学', 1.68, (GX - 4.87, ty + 0.15, 11.05), '铜_金', coll, rot=(math.pi / 2, 0, -math.pi / 2), name='文字_正门_山东大学题字', font='song', extrude=0.075, resolution=3)
    add_text('SHANDONG UNIVERSITY', 0.36, (GX - 4.87, ty + 0.15, 9.28), '铜_金', coll, rot=(math.pi / 2, 0, -math.pi / 2), name='文字_正门_英文校名', font='hiragino', extrude=0.025, resolution=1)
    add_text('青岛校区', 1.05, (GX + 4.87, GCY + 10.0 + 0.15, 10.9), '铜_金', coll, rot=(math.pi / 2, 0, math.pi / 2), name='文字_正门_青岛校区题字', font='song', extrude=0.05, resolution=2)
    # low stone bollards across the pedestrian mouths (visual only, no collision)
    for yy in (GCY - 5.0, GCY - 3.2, GCY + 3.2, GCY + 5.0):
        mb2 = MB()
    return ob


def build_yuxian_square(data, coll):
    X0, X1, Y0, Y1 = -160.0, -22.0, 32.0, 97.0
    FX, FY = -93.0, 64.5
    mb = MB()
    rect_flat(mb, (X0 + X1) / 2, (Y0 + Y1) / 2, X1 - X0, Y1 - Y0, 0.030, '铺装_米石')
    # border bands
    for xx in (X0 + 2.5, X1 - 2.5):
        mb.box(xx, (Y0 + Y1) / 2, 0.030, 0.9, Y1 - Y0 - 2.0, 0.008, '铺装_暖灰')
    for yy in (Y0 + 2.5, Y1 - 2.5):
        mb.box((X0 + X1) / 2, yy, 0.030, X1 - X0 - 2.0, 0.9, 0.008, '铺装_暖灰')
    # central east-west axis carpet
    rect_flat(mb, (X0 + X1) / 2, FY, X1 - X0 - 6.0, 7.6, 0.034, '铺装_浅')
    for yy in (FY - 2.15, FY + 2.15):
        mb.box((X0 + X1) / 2, yy, 0.034, X1 - X0 - 6.0, 0.24, 0.010, '铜_青绿')
    # central circular fountain plaza
    circle_flat(mb, FX, FY, 17.2, 0.038, '铺装_暖灰', 48)
    radial_band(mb, FX, FY, 11.4, 16.9, 0.042, ['铺装_浅', '铺装_米石'], 24, math.pi / 24)
    ring_flat(mb, FX, FY, 10.9, 11.5, 0.05, '石材_线脚', 40)
    basin(mb, FX, FY, 7.2, 7.9, 0.05, 0.52, '石材_线脚', '水_蓝绿' if '水_蓝绿' in [] else '水_喷泉', 40, '石材_馆暖')
    # fix pool water use teal: add an inner water disc above basin mat
    circle_flat(mb, FX, FY, 7.15, 0.535, '水_蓝绿', 40)
    fountain_jets(mb, FX, FY, 0.16, 4.4, n=6, h=2.0, center=4.4)
    # four lawn parterres with spring flower ribbons
    beds = [(-140.5, 50.2, 22.0, 9.6), (-52.5, 50.2, 22.0, 9.6), (-140.5, 80.3, 22.0, 9.6), (-52.5, 80.3, 22.0, 9.6)]
    for bi, (bx, by, bw, bd) in enumerate(beds):
        mb.box(bx, by, 0.030, bw + 1.0, bd + 1.0, 0.10, '石材_线脚', 0.0, '铺装_米石')
        rect_flat(mb, bx, by, bw, bd, 0.135, '草坪_新绿')
        # ornamental spring ribbon beds
        for k in range(3):
            col = ('花_樱粉', '花_连翘', '花_紫' if bi % 2 else '花_红')[k % 3]
            z0 = by - bd / 2 + 1.4 + k * 0.62
            mb.box(bx - bw * 0.15, z0, 0.135, bw * 0.56, 0.36, 0.16, col, 0.0, col)
            mb.box(bx + bw * 0.27, z0 + 1.2, 0.135, bw * 0.22, 0.30, 0.16, ('花_黄', '花_玉兰', '花_樱浅')[(k + bi) % 3], 0.0, ('花_黄', '花_玉兰', '花_樱浅')[(k + bi) % 3])
    # benches facing the axis / fountain
    for (bx, by, ang) in ((-140.5, 59.4, 0.0), (-52.5, 59.4, 0.0), (-140.5, 70.6, math.pi), (-52.5, 70.6, math.pi), (-112.5, 64.5, -math.pi / 2), (-75.5, 64.5, math.pi / 2)):
        bench(mb, bx, by, 0.034, ang)
    # low lamp bollards along axis
    for k in range(10):
        lx = -152 + k * 13.0
        if abs(lx - FX) < 13:
            continue
        for sy in (-1, 1):
            ly = FY + sy * 4.1
            mb.box(lx, ly, 0.03, 0.30, 0.30, 0.85, '深灰合金', 0.0, '深灰合金')
            mb.box(lx, ly, 0.88, 0.24, 0.24, 0.14, '灯_暖', 0.0, '灯_暖')
    # flagpoles on east side facing library
    for k, (fx, fy, fh) in enumerate(((-32.5, 57.5, 13.5), (-32.5, 64.5, 15.5), (-32.5, 71.5, 13.5))):
        flagpole(mb, fx, fy, fh, '旗_红', 0.0)
    # motto stone on the south lawn edge (facing north toward the axis? both sides get text)
    sx, sy = -126.0, 33.4
    mb.box(sx, sy, 0.03, 8.2, 1.7, 0.45, '石材_基座深', 0.0, '石材_基座深')
    mb.prism(ensure_ccw([(sx - 3.9, sy - 0.65), (sx + 3.9, sy - 0.65), (sx + 3.55, sy + 0.55), (sx - 3.55, sy + 0.55)]), 0.45, 2.45, '石材_馆暖', top_mat='石材_馆暖')
    ob = mb.to_object('地标_育贤广场_中轴铺装喷泉花境与旗阵', coll, {'名称': '育贤广场', '形制': '西门—图书馆东西轴线上的仪式广场：中轴铺装、圆形喷泉、春花坛、旗阵、校训石', '置信度': '设计性景观（位置与轴线据 OSM/公开资料）'})
    add_text('学无止境 气有浩然', 0.58, (sx, sy + 0.565, 1.36), '铜_金', coll, rot=(math.pi / 2, 0, math.pi), name='文字_育贤广场_校训石', font='song', extrude=0.04, resolution=2)
    # manual trees: avenue rows outside paving + blossom accents at parterres
    for k in range(14):
        tx = -153.0 + k * 9.9
        if abs(tx - FX) < 16:
            continue
        QS.add_tree('法桐' if k % 2 else '银杏', tx, 29.0, 1.02 + 0.05 * (k % 3))
        QS.add_tree('银杏' if k % 2 else '法桐', tx, 101.0, 1.0 + 0.05 * (k % 2))
    for (sp, tx, ty, sc) in (('晚樱', -150.0, 88.2, 0.95), ('晚樱', -43.0, 88.2, 0.95), ('晚樱', -150.0, 42.4, 0.92), ('晚樱', -43.0, 42.4, 0.92),
                             ('玉兰', -132.0, 87.4, 0.98), ('玉兰', -61.0, 87.4, 0.98), ('玉兰', -132.0, 72.8, 0.92), ('玉兰', -61.0, 72.8, 0.92),
                             ('连翘', -104.0, 47.0, 0.9), ('连翘', -82.0, 47.0, 0.88), ('连翘', -104.0, 82.0, 0.9), ('连翘', -82.0, 82.0, 0.88),
                             ('法桐', -12.0, 39.5, 1.05), ('法桐', -12.0, 91.5, 1.05), ('银杏', -168.0, 44.0, 1.0), ('银杏', -168.0, 84.0, 1.0)):
        QS.add_tree(sp, tx, ty, sc)
    QS.block_zone([(X0 - 3, Y0 - 3), (X1 + 3, Y0 - 3), (X1 + 3, Y1 + 3), (X0 - 3, Y1 + 3)])
    return ob


# ============================================================================ HUIWEN SQUARE
def build_huiwen_square(data, coll):
    CX, CY = 437.5, 61.5
    X0, X1, Y0, Y1 = 349.0, 526.0, 23.5, 100.0
    mb = MB()
    rect_flat(mb, (X0 + X1) / 2, (Y0 + Y1) / 2, X1 - X0, Y1 - Y0, 0.030, '铺装_米石')
    # frame bands
    for xx in (X0 + 2.0, X1 - 2.0):
        mb.box(xx, (Y0 + Y1) / 2, 0.030, 1.0, Y1 - Y0 - 1.0, 0.008, '铺装_暖灰')
    for yy in (Y0 + 2.0, Y1 - 2.0):
        mb.box((X0 + X1) / 2, yy, 0.030, X1 - X0 - 1.0, 1.0, 0.008, '铺装_暖灰')
    # axis carpet EW and NS
    rect_flat(mb, CX, CY, X1 - X0 - 6.0, 6.6, 0.035, '铺装_浅')
    rect_flat(mb, CX, CY, 6.6, Y1 - Y0 - 6.0, 0.035, '铺装_浅')
    for yy in (CY - 2.1, CY + 2.1):
        mb.box(CX, yy, 0.035, X1 - X0 - 8.0, 0.22, 0.010, '铜_青绿')
    # sunburst fountain circle
    circle_flat(mb, CX, CY, 21.0, 0.039, '铺装_暖灰', 56)
    radial_band(mb, CX, CY, 11.6, 20.6, 0.043, ['铺装_浅蓝灰', '铺装_米石', '铺装_暖灰'], 32, math.pi / 64)
    ring_flat(mb, CX, CY, 11.0, 11.7, 0.055, '石材_线脚', 44)
    circle_flat(mb, CX, CY, 8.6, 0.060, '水_蓝绿', 44)
    ring_flat(mb, CX, CY, 8.5, 9.1, 0.50, '石材_线脚', 44)
    ring_flat(mb, CX, CY, 8.5, 9.1, 0.40, '石材_馆暖', 44)
    for i in range(44):
        a0 = 2 * math.pi * i / 44; a1 = 2 * math.pi * (i + 1) / 44
        p0 = (CX + 8.5 * math.cos(a0), CY + 8.5 * math.sin(a0)); p1 = (CX + 8.5 * math.cos(a1), CY + 8.5 * math.sin(a1))
        mb.face([(p0[0], p0[1], 0.06), (p1[0], p1[1], 0.06), (p1[0], p1[1], 0.50), (p0[0], p0[1], 0.50)], '石材_馆暖')
    # central sculpture: three interlocked copper rings / "文" abstract orb
    mb.cylinder(CX, CY, 0.06, 1.5, 2.2, '石材_基座深', 20, '石材_线脚', r_top=1.5)
    mb.cylinder(CX, CY, 1.5, 2.3, 1.0, '石材_线脚', 20, '石材_线脚', r_top=0.6)
    for k in range(3):
        ang = k * math.pi / 3
        # tilted copper ring approximated by torus-like segmented cylinder in plane
        for s in range(16):
            a0 = 2 * math.pi * s / 16; a1 = 2 * math.pi * (s + 1) / 16
            r = 2.2
            # circle in XZ-like plane rotated around Z by ang
            q0 = (r * math.cos(a0), 0.0, 3.2 + r * math.sin(a0)); q1 = (r * math.cos(a1), 0.0, 3.2 + r * math.sin(a1))
            ca, sa = math.cos(ang), math.sin(ang)
            p0 = (CX + q0[0] * ca, CY + q0[0] * sa, q0[2]); p1 = (CX + q1[0] * ca, CY + q1[0] * sa, q1[2])
            mb.segment(p0, p1, 0.17, 0.17, '铜_金', 6)
    fountain_jets(mb, CX, CY + 0.3, 0.06, 6.2, n=8, h=2.0, center=5.2)
    # outer four flower parterres
    beds = [(373.0, 41.6, 34.0, 13.4), (502.0, 41.6, 34.0, 13.4), (373.0, 81.4, 34.0, 13.4), (502.0, 81.4, 34.0, 13.4)]
    for bi, (bx, by, bw, bd) in enumerate(beds):
        mb.box(bx, by, 0.030, bw + 1.0, bd + 1.0, 0.11, '石材_线脚', 0.0, '铺装_浅')
        rect_flat(mb, bx, by, bw, bd, 0.145, '草坪_新绿')
        for k in range(3):
            col = ('花_樱粉', '花_连翘', '花_紫', '花_玉兰')[((k + bi) % 4)]
            mb.box(bx, by - bd / 2 + 1.7 + k * 1.15, 0.145, bw - 5.0 - k * 2.0, 0.55, 0.17, col, 0.0, col)
    # benches around fountain and parterres
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        bx = CX + 24.0 * math.cos(a); by = CY + 24.0 * math.sin(a)
        bench(mb, bx, by, 0.034, a + math.pi / 2)
    # three ceremonial flagpoles on the north axis
    for k, (dy, fh) in enumerate(((-6.0, 14.0), (0.0, 16.0), (6.0, 14.0))):
        # place them north of the fountain on the grass? shift off the paving axis: put at x=CX+26? use north lawn centre
        pass
    for k, (fx, fy, fh) in enumerate(((CX, 91.0, 14.0), (CX - 4.6, 91.0, 13.0), (CX + 4.6, 91.0, 13.0))):
        flagpole(mb, fx, fy, fh, '旗_红', 0.0)
    ob = mb.to_object('地标_会文广场_日晷纹铺装喷泉雕塑与春花坛', coll, {'名称': '会文广场', '形制': '位于会文北楼/南楼之间的对称仪式广场：轴线铺装、喷泉水景、铜环雕塑、春花坛、旗阵', '置信度': '设计性景观；会文北/南楼位置据 OSM'})
    # low bollard lamps lining the fountain circle and E-W axis
    for k in range(12):
        lx = 354 + k * 15.2
        if abs(lx - CX) < 23.5:
            continue
        for sy in (-1, 1):
            ly = CY + sy * 4.05
            mb.box(lx, ly, 0.03, 0.26, 0.26, 0.92, '深灰合金', 0.0, '深灰合金')
            mb.box(lx, ly, 0.95, 0.20, 0.20, 0.14, '灯_暖', 0.0, '灯_暖')
    # trees: ginkgo + cherry + magnolia on the parterres / edge rows
    for (sp, tx, ty, sc) in (('银杏', 361.0, 41.6, 1.0), ('银杏', 385.0, 41.6, 1.02), ('银杏', 490.0, 41.6, 1.0), ('银杏', 514.0, 41.6, 1.02),
                             ('银杏', 361.0, 81.4, 1.0), ('银杏', 385.0, 81.4, 1.02), ('银杏', 490.0, 81.4, 1.0), ('银杏', 514.0, 81.4, 1.02),
                             ('晚樱', 373.0, 47.0, 0.9), ('晚樱', 502.0, 47.0, 0.9), ('晚樱', 373.0, 75.8, 0.9), ('晚樱', 502.0, 75.8, 0.9),
                             ('玉兰', 359.0, 58.0, 0.95), ('玉兰', 359.0, 66.0, 0.92), ('玉兰', 516.0, 58.0, 0.95), ('玉兰', 516.0, 66.0, 0.92),
                             ('晚樱', 402.0, 57.2, 0.82), ('晚樱', 472.0, 57.2, 0.82), ('晚樱', 402.0, 66.0, 0.82), ('晚樱', 472.0, 66.0, 0.82)):
        QS.add_tree(sp, tx, ty, sc)
    QS.block_zone([(X0 - 2, Y0 - 2), (X1 + 2, Y0 - 2), (X1 + 2, Y1 + 2), (X0 - 2, Y1 + 2)])
    return ob


# ============================================================================ COURTYARD COMPLEXES
def build_courtyard(data, coll, name, bbox, key, eave, levels, roof_mat, rib_mat, ridge_mat, court_style='huagang', seed=0):
    x0, y0, x1, y1 = bbox
    W = x1 - x0; D = y1 - y0
    tw, dn = 21.0, 22.0
    cx = (x0 + x1) / 2; cy = (y0 + y1) / 2
    wings = [('北翼', (x0, y1 - dn, x1, y1)), ('南翼', (x0, y0, x1, y0 + dn)),
             ('西翼', (x0, y0 + dn, x0 + tw, y1 - dn)), ('东翼', (x1 - tw, y0 + dn, x1, y1 - dn))]
    style = dict(QB.QSTYLES[key]); style['pitched'] = True
    roof_mb = MB()
    objs = []
    for wi, (wn, (ax, by, bx, by2)) in enumerate(wings):
        foot = [(ax, by), (bx, by), (bx, by2), (ax, by2)]
        wb = {'id': 910000 + seed * 10 + wi, 'name': name + wn, 'footprint': foot, 'height': eave, 'levels': levels,
              'category': 'academic', 'height_source': '设计估算'}
        ob, mbx, info = QB.build_generic(wb, coll, style=style, override_height=eave, override_levels=levels)
        ob.name = '建筑_%s_%s' % (name, wn)
        ob['名称'] = name + ' · ' + wn; ob['说明'] = '围合院落式楼房，坡屋顶另见独立对象'
        cxw = (ax + bx) / 2; cyw = (by + by2) / 2; ww = bx - ax; dd = by2 - by
        ridge = eave + 5.6
        add_pitched_roof(roof_mb, wb, eave - 0.62, kind='red' if False else 'red', ribs=True)
        # override colors by rebuilding roof directly with requested materials
        objs.append(ob)
    # The roofs above used default red terracotta; rebuild with requested colours in a dedicated pass:
    roof_mb = MB()
    for wi, (wn, (ax, by, bx, by2)) in enumerate(wings):
        cxw = (ax + bx) / 2; cyw = (by + by2) / 2; ww = bx - ax; dd = by2 - by
        ridge = eave + 5.6
        hip_roof(roof_mb, cxw, cyw, ww, dd, 0.0, eave - 0.62, ridge, oh=1.05, mat=roof_mat, rib_mat=rib_mat, ridge_mat=ridge_mat,
                 rib_spacing=0.92, ribs=True, drop=0.30)
        QS.add_col(rect_pts(cxw, cyw, ww + 0.6, dd + 0.6), ridge, name + wn)
    rob = roof_mb.to_object('建筑_%s_四翼红陶瓦坡屋顶' % name, coll, {'名称': name + ' · 坡屋顶', '说明': '四面坡红陶瓦屋顶，带瓦垄、屋脊与檐口'})
    objs.append(rob)

    # ---------------- inner courtyard garden
    mb = MB()
    cx0, cy0, cx1, cy1 = x0 + tw, y0 + dn, x1 - tw, y1 - dn
    cw, cd = cx1 - cx0, cy1 - cy0
    rect_flat(mb, cx, cy, cw, cd, 0.032, '铺装_米石')
    # cross paths
    rect_flat(mb, cx, cy, cw, 4.6, 0.038, '铺装_浅')
    rect_flat(mb, cx, cy, 4.6, cd, 0.038, '铺装_浅')
    # central circle & parterre
    if court_style == 'huagang':
        circle_flat(mb, cx, cy, 9.5, 0.042, '铺装_暖灰', 40)
        ring_flat(mb, cx, cy, 7.8, 8.6, 0.44, '石材_线脚', 36)
        ring_flat(mb, cx, cy, 7.8, 8.6, 0.34, '石材_馆暖', 36)
        for i in range(36):
            a0 = 2 * math.pi * i / 36; a1 = 2 * math.pi * (i + 1) / 36
            p0 = (cx + 7.8 * math.cos(a0), cy + 7.8 * math.sin(a0)); p1 = (cx + 7.8 * math.cos(a1), cy + 7.8 * math.sin(a1))
            mb.face([(p0[0], p0[1], 0.04), (p1[0], p1[1], 0.04), (p1[0], p1[1], 0.44), (p0[0], p0[1], 0.44)], '石材_馆暖')
        circle_flat(mb, cx, cy, 7.8, 0.30, '草坪_新绿', 36)
        for k in range(10):
            a = 2 * math.pi * k / 10
            mb.cylinder(cx + 5.9 * math.cos(a), cy + 5.9 * math.sin(a), 0.30, 0.58, 0.45, ('花_樱粉', '花_连翘', '花_紫', '花_玉兰')[k % 4], 10, '花_连翘')
        # central ginkgo
        QS.add_tree('银杏', cx, cy, 1.18)
    else:
        circle_flat(mb, cx, cy, 9.2, 0.042, '铺装_浅蓝灰', 40)
        radial_band(mb, cx, cy, 5.8, 8.9, 0.046, ['铺装_米石', '铺装_浅蓝灰'], 24, math.pi / 48)
        basin(mb, cx, cy, 3.9, 4.4, 0.05, 0.46, '石材_线脚', '水_蓝绿', 32, '石材_馆暖')
        circle_flat(mb, cx, cy, 3.88, 0.475, '水_蓝绿', 32)
        fountain_jets(mb, cx, cy, 0.14, 2.2, n=4, h=1.5, center=3.0)
    # lawn quadrants with spring flower ribbons
    px0 = max(9.5, 9.0); px = 4.4
    for qi, (sx, sy) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
        lw = cw / 2 - 10.5; ld = cd / 2 - 10.5
        lx = cx + sx * (cw / 4 + 1.6); ly = cy + sy * (cd / 4 + 1.6)
        if lw < 4 or ld < 4:
            continue
        mb.box(lx, ly, 0.032, lw + 0.8, ld + 0.8, 0.10, '石材_线脚', 0.0, '铺装_浅')
        rect_flat(mb, lx, ly, lw, ld, 0.135, '草坪_新绿')
        # curved-ish flower ribbons as offset straight strips
        for k in range(3):
            col = ('花_樱粉', '花_玉兰', '花_连翘', '花_紫')[((k + qi) % 4)]
            mb.box(lx, ly + (-ld / 2 + 1.4 + k * 0.9), 0.135, lw * (0.86 - 0.2 * k), 0.42, 0.16, col, 0.0, col)
    # benches at circle edges
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        bench(mb, cx + 11.6 * math.cos(a), cy + 11.6 * math.sin(a), 0.04, a + math.pi / 2, L=1.8)
    # courtyard trees
    if court_style == 'huagang':
        for sx in (-1, 1):
            for sy in (-1, 1):
                QS.add_tree('银杏', cx + sx * (cw * 0.34), cy + sy * (cd * 0.33), 1.02)
                QS.add_tree('晚樱', cx + sx * (cw * 0.20), cy + sy * (cd * 0.36), 0.88)
                QS.add_tree('玉兰', cx + sx * (cw * 0.38), cy + sy * (cd * 0.16), 0.9)
    else:
        for sx in (-1, 1):
            for sy in (-1, 1):
                QS.add_tree('玉兰', cx + sx * (cw * 0.31), cy + sy * (cd * 0.31), 1.0)
                QS.add_tree('晚樱', cx + sx * (cw * 0.38), cy + sy * (cd * 0.15), 0.9)
                QS.add_tree('法桐', cx + sx * (cw * 0.18), cy + sy * (cd * 0.37), 0.85)
    gob = mb.to_object('景观_%s_内院花园铺装花境' % name, coll, {'名称': name + ' · 内院', '说明': '四翼围合内院：十字步道、中心景观、春花带与庭荫树'})
    objs.append(gob)
    # block entire complex from automatic tree scatter (courtyard trees registered manually)
    QS.block_zone([(x0 - 2, y0 - 2), (x1 + 2, y0 - 2), (x1 + 2, y1 + 2), (x0 - 2, y1 + 2)])
    return objs


# ============================================================================ FENGHUANGJU dorm roofs & expert apartments
DORM_IDS = ['970257676', '970257679', '970257677', '970257680', '970257678', '970257681', '982199358']
EXPERT_IDS = ['970257688', '970257687', '970257686']
NORTH_IDS = ['982180796', '982180798', '982180797']


def build_dorm_roofs(data, coll, bs):
    rnd = random.Random(88)
    roof_mb = MB()
    info_out = []
    for k, bid in enumerate(DORM_IDS):
        b = bs[bid]
        key = ('dorm_red_a', 'dorm_red_b', 'dorm_red_c', 'dorm_red_b', 'dorm_red_a', 'dorm_red_c', 'dorm_red_b')[k % 7]
        style = dict(QB.QSTYLES[key]); style['pitched'] = True
        eave = 18.8
        ob, mbx, info = QB.build_generic(b, coll, style=style, override_height=eave)
        roots = add_pitched_roof(roof_mb, b, eave - 0.62, kind=('red', 'deep', 'red')[k % 3], ribs=True)
        info_out.append((bid, roots))
    for k, bid in enumerate(EXPERT_IDS):
        b = bs[bid]; style = dict(QB.QSTYLES['expert']); style['pitched'] = True
        eave = 18.8
        QB.build_generic(b, coll, style=style, override_height=eave)
        add_pitched_roof(roof_mb, b, eave - 0.62, kind='red', ribs=True)
    for k, bid in enumerate(NORTH_IDS):
        b = bs[bid]
        style = dict(QB.QSTYLES['north_res']); style['pitched'] = True
        eave = 18.8
        QB.build_generic(b, coll, style=style, override_height=eave)
        add_pitched_roof(roof_mb, b, eave - 0.62, kind='red', ribs=True)
    rob = roof_mb.to_object('建筑_凤凰居专家公寓北区宿舍_红陶瓦坡屋顶', coll, {'说明': '凤凰居1/2/5/6/9/10/11-13、专家公寓、北区宿舍红陶瓦四坡屋顶（带瓦垄/屋脊）'})
    return rob


# ============================================================================ east / north / south gates
def build_east_gate(data, coll):
    gx, gy = 590.0, 59.0
    mb = MB()
    rect_flat(mb, gx - 2.0, gy, 26.0, 30.0, 0.034, '铺装_米石')
    for sy in (-1, 1):
        ty = gy + sy * 8.55
        mb.box(gx, ty, 0.0, 4.6, 4.2, 0.6, '石材_基座深', 0.0, '石材_基座深')
        mb.box(gx, ty, 0.6, 3.8, 3.6, 6.8, '石材_馆白', 0.0, '石材_线脚')
        for zz in (2.0, 4.2, 5.8):
            mb.box(gx, ty, zz, 3.95, 3.75, 0.18, '石材_馆暖', 0.0, '石材_线脚')
        mb.box(gx, ty, 7.4, 4.2, 4.0, 0.36, '石材_线脚', 0.0, '石材_线脚')
        mb.box(gx, ty, 7.76, 3.6, 3.4, 0.55, '铜_青绿', 0.0, '铜_青绿')
        QS.add_col(rect_pts(gx, ty, 3.9, 3.7), 8.3, '东门门柱')
    mb.box(gx, gy, 6.65, 1.8, 17.4, 1.15, '石材_线脚', 0.0, '石材_线脚')
    mb.box(gx, gy, 6.55, 1.95, 15.2, 0.28, '铜_青绿', 0.0, '铜_青绿')
    ob = mb.to_object('地标_东门_现代石材门柱与横梁', coll, {'名称': '山东大学青岛校区东门', '说明': '主轴东端现代门柱+横梁题字'})
    add_text('山东大学', 0.92, (gx - 0.93, gy, 6.88), '铜_金', coll, rot=(math.pi / 2, 0, -math.pi / 2), name='文字_东门_西面校名', font='song', extrude=0.04, resolution=2)
    add_text('山东大学', 0.92, (gx + 0.93, gy, 6.88), '铜_金', coll, rot=(math.pi / 2, 0, math.pi / 2), name='文字_东门_东面校名', font='song', extrude=0.04, resolution=2)
    return ob


def build_south_gate(data, coll):
    gy = -964.2
    mb = MB()
    rect_flat(mb, -42.0, gy, 34.0, 22.0, 0.032, '铺装_米石')
    for sx in (-1, 1):
        px = -42.05 + sx * 9.2
        mb.box(px, gy, 0.0, 2.2, 2.2, 0.45, '石材_基座深', 0.0, '石材_基座深')
        mb.box(px, gy, 0.45, 1.6, 1.6, 5.4, '石材_馆白', 0.0, '石材_线脚')
        mb.box(px, gy, 5.85, 1.95, 1.95, 0.32, '石材_线脚', 0.0, '石材_线脚')
        mb.box(px, gy, 6.17, 1.3, 1.3, 0.35, '铜_青绿', 0.0, '铜_青绿')
        QS.add_col(rect_pts(px, gy, 1.8, 1.8), 6.5, '南门门柱')
    mb.box(-42.05, gy, 4.9, 21.6, 0.9, 0.95, '石材_线脚', 0.0, '石材_线脚')
    mb.box(-42.05, gy, 4.82, 20.4, 1.05, 0.20, '铜_青绿', 0.0, '铜_青绿')
    ob = mb.to_object('地标_南门_石柱横梁', coll, {'名称': '山东大学青岛校区南门', '说明': '生活区南侧校门 · 简化门柱与校名横梁'})
    add_text('山东大学青岛校区', 0.74, (-42.05, gy - 0.56, 5.12), '铜_金', coll, rot=(math.pi / 2, 0, 0), name='文字_南门_南面校名', font='song', extrude=0.035, resolution=2)
    add_text('山东大学青岛校区', 0.74, (-42.05, gy + 0.56, 5.12), '铜_金', coll, rot=(math.pi / 2, 0, math.pi), name='文字_南门_北面校名', font='song', extrude=0.035, resolution=2)
    return ob


def build_north_gate(data, coll):
    # Historic-translation north gate: west main tower 16.2 m + east gatehouse 5.18 m (per public reports)
    gy = 1250.0
    TX, TY = 75.2, gy
    EX, EY = 91.0, gy
    mb = MB()
    rect_flat(mb, 82.0, gy - 4.0, 36.0, 28.0, 0.034, '铺装_米石')
    # main stone tower
    mb.box(TX, TY, 0.0, 8.4, 8.4, 0.8, '石材_基座深', 0.0, '石材_基座深')
    mb.box(TX, TY, 0.8, 7.0, 7.0, 11.4, '石材_馆暖', 0.0, '石材_线脚')
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box(TX + sx * 3.1, TY + sy * 3.1, 0.8, 0.95, 0.95, 11.6, '石材_线脚', 0.0, '石材_线脚')
    for zz in (3.4, 6.0, 8.6, 11.2):
        mb.box(TX, TY, zz, 7.3, 7.3, 0.22, '石材_线脚', 0.0, '石材_线脚')
    # arched gateway motif on south face (toward campus)
    ef = EF((TX - 3.5, TY - 3.5), (TX + 3.5, TY - 3.5)); mid = ef.L / 2
    ef.quad(mb, mid - 1.45, mid + 1.45, 1.1, 4.9, 0.05, '石材_线脚')
    ef.quad(mb, mid - 1.05, mid + 1.05, 1.2, 4.5, 0.07, '玻璃_深')
    for k in range(5):
        a0 = math.pi * k / 4; zz = 4.5 + 0.85 * math.cos(a0)
    # observation / clock tier
    mb.box(TX, TY, 12.2, 6.2, 6.2, 2.5, '石材_馆白', 0.0, '石材_线脚')
    for sx in (-1, 1):
        for k in (-1, 0, 1):
            if sx == 1:
                mb.box(TX + sx * 3.08, TY + k * 1.7, 12.9, 0.14, 0.85, 1.25, '玻璃_深', 0.0, '玻璃_深')
            else:
                mb.box(TX + sx * 3.08, TY + k * 1.7, 12.9, 0.14, 0.85, 1.25, '玻璃_深', 0.0, '玻璃_深')
    mb.box(TX, TY, 14.7, 7.0, 7.0, 0.38, '石材_线脚', 0.0, '石材_线脚')
    mb.box(TX, TY, 15.08, 7.5, 7.5, 0.34, '石材_线脚', 0.0, '石材_线脚')
    hip_roof(mb, TX, TY, 6.2, 6.2, 0.0, 15.42, 16.25, oh=0.7, mat='灰瓦', rib_mat='灰瓦_脊', ridge_mat='灰瓦_脊', ribs=False, ridges=False, drop=0.22)
    mb.cylinder(TX, TY, 16.1, 16.75, 0.22, '铜_青绿', 8, '铜_青绿', r_top=0.05)
    # east gatehouse (5.18m)
    mb.box(EX, EY, 0.0, 5.2, 4.4, 0.5, '石材_基座深', 0.0, '石材_基座深')
    mb.box(EX, EY, 0.5, 4.4, 3.6, 3.9, '石材_馆白', 0.0, '石材_线脚')
    mb.box(EX, EY, 4.4, 4.9, 4.1, 0.34, '石材_线脚', 0.0, '石材_线脚')
    mb.box(EX + 0.0, EY, 4.74, 4.0, 3.3, 0.44, '灰瓦', 0.0, '灰瓦_脊')
    mb.box(EX, EY - 1.83, 1.2, 2.6, 0.06, 2.2, '玻璃_深', 0.0, '玻璃_深')
    # low stone screen wall between towers
    mb.box((TX + EX) / 2, gy + 1.5, 0.0, 7.8, 0.7, 2.4, '石材_馆暖', 0.0, '石材_线脚')
    mb.box((TX + EX) / 2, gy + 1.5, 2.4, 8.1, 0.95, 0.22, '石材_线脚', 0.0, '石材_线脚')
    mb.cylinder(TX + 3.6, gy - 5.2, 0.0, 3.4, 0.06, '金属_灰', 6, '金属_灰')
    QS.add_col(rect_pts(TX, TY, 8.2, 8.2), 16.8, '北门主塔')
    QS.add_col(rect_pts(EX, EY, 4.9, 4.0), 5.2, '北门东门房')
    ob = mb.to_object('地标_北门_历史转译主塔与东侧门房', coll, {'名称': '山东大学青岛校区北门', '形制': '2021年建成，以老鱼山校区校门塔为原型；西侧主塔高约16.2m、东侧门房约5.18m', '置信度': '高度据公开报道；细部为风格化转译'})
    add_text('山东大学', 0.74, (TX, TY - 4.25, 9.7), '铜_金', coll, rot=(math.pi / 2, 0, 0), name='文字_北门_校名', font='song', extrude=0.04, resolution=2)
    return ob
