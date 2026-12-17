"""Qingdao iconic landmarks: Library (stone + terracotta hip roof + glass lantern),
Museum (abstract Ding: white walls, deep-blue glazing, bronze bamboo-slip corners),
Comprehensive Gymnasium (Bibo Fanying: crescent plan + sail roof)."""
import math, random, bpy
from qingdao_common import (MB, ensure_ccw, sarea, centroid, inset_poly, offset_poly, pip, min_area_rect,
                            rect_pts, rot2, add_text, seg_dist, resample)
from qingdao_buildings import EF, clearance, QSTYLES
import qingdao_site as QS
from qingdao_roofs import hip_roof, hip_roof_ring, beam


# ------------------------------------------------------------------ generic facade helpers
def glazing(mb, ef, t0, t1, z0, z1, off=0.06, ns=1.9, nh=None, glass='玻璃_蓝灰', frame='窗框_深灰',
            surround=None, sw=0.0, mull=0.075, border=True, inset_glass=0.0, emboss=0.03):
    """Glazed panel in an edge frame with mullions/transoms; optionally a stone surround."""
    if surround:
        ef.quad(mb, t0 - sw, t1 + sw, z0 - sw, z1 + sw, off - emboss, surround)
    a, b = t0 + inset_glass, t1 - inset_glass
    if b - a < 0.2 or z1 - z0 < 0.2:
        return
    ef.quad(mb, a, b, z0, z1, off + 0.015, glass)
    if border or True:
        n = max(1, int(round((b - a) / ns)))
        for k in range(n + 1):
            t = a + (b - a) * k / n
            ef.quad(mb, t - mull, t + mull, z0, z1, off + 0.05, frame)
        nh = nh if nh is not None else max(1, int(round((z1 - z0) / 1.55)))
        for k in range(1, nh):
            zz = z0 + (z1 - z0) * k / nh
            ef.quad(mb, a, b, zz - mull * 0.8, zz + mull * 0.8, off + 0.048, frame)
        ef.quad(mb, a, b, z0, z0 + mull * 1.3, off + 0.055, frame)
        ef.quad(mb, a, b, z1 - mull * 1.3, z1, off + 0.055, frame)


def pilaster(mb, ef, tc, w, z0, z1, depth, mat):
    a = tc - w / 2; b = tc + w / 2
    ef.quad(mb, a, b, z0, z1, depth, mat)
    # side return faces
    mb.face([ef.P(a, 0.0, z0), ef.P(a, depth, z0), ef.P(a, depth, z1), ef.P(a, 0.0, z1)], mat)
    mb.face([ef.P(b, 0.0, z0), ef.P(b, 0.0, z1), ef.P(b, depth, z1), ef.P(b, depth, z0)], mat)
    # top & bottom caps
    mb.face([ef.P(a, 0.0, z1), ef.P(a, depth, z1), ef.P(b, depth, z1), ef.P(b, 0.0, z1)], mat)
    mb.face([ef.P(a, 0.0, z0), ef.P(b, 0.0, z0), ef.P(b, depth, z0), ef.P(a, depth, z0)], mat)


def band(mb, ef, z, hth, depth, mat):
    mb.face([ef.P(0, 0, z - hth), ef.P(0, depth, z - hth), ef.P(ef.L, depth, z - hth), ef.P(ef.L, 0, z - hth)], mat)
    mb.face([ef.P(0, 0, z + hth), ef.P(ef.L, 0, z + hth), ef.P(ef.L, depth, z + hth), ef.P(0, depth, z + hth)], mat)
    ef.quad(mb, 0, ef.L, z - hth, z + hth, depth, mat)


def ellipse_poly(cx, cy, rx, ry, n=40, ang=0.0):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rot2(rx * math.cos(a), ry * math.sin(a), ang)
        pts.append((cx + x, cy + y))
    return pts


# ============================================================================ 1. LIBRARY
def build_library(data, coll):
    cx, cy = 180.2, 64.0
    W, D = 78.0, 88.0          # shaft
    PW, PD = 84.0, 94.0        # podium
    E = []
    mb = MB()
    # ---------------- terraces & podium
    mb.box(cx, cy, 0.0, PW + 3.2, PD + 3.2, 1.0, '石材_基座深', 0.0, '石材_浅灰')
    mb.box(cx, cy, 1.0, PW, PD, 16.2, '石材_馆白', 0.0, '石材_馆白')
    mb.box(cx, cy, 1.0, PW + 0.5, PD + 0.5, 2.1, '石材_馆暖', 0.0, '石材_馆暖')
    # rusticated grooves on lower podium
    for zz in (4.0, 5.15, 6.3, 7.45, 8.6, 9.75, 10.9, 12.05, 13.2, 14.35, 15.5, 16.65):
        pass
    # podium facade frames
    for (A, B, nbay) in (((cx - PW / 2, cy - PD / 2), (cx + PW / 2, cy - PD / 2), 9),
                         ((cx + PW / 2, cy - PD / 2), (cx + PW / 2, cy + PD / 2), 10),
                         ((cx + PW / 2, cy + PD / 2), (cx - PW / 2, cy + PD / 2), 9),
                         ((cx - PW / 2, cy + PD / 2), (cx - PW / 2, cy - PD / 2), 10)):
        ef = EF(A, B)
        bay = ef.L / nbay
        # horizontal rustication joints
        for zz in (3.45, 4.55, 5.65, 6.75, 7.85, 8.95, 10.05, 11.15, 12.25, 13.35, 14.45, 15.55, 16.55):
            ef.quad(mb, 0.0, ef.L, zz - 0.035, zz + 0.035, 0.025, '石材_馆暖')
        # three storeys of paired tall windows
        rows = [(3.15, 6.05), (7.25, 10.35), (11.45, 14.55)]
        for (z0, z1) in rows:
            for k in range(nbay):
                tc = (k + 0.5) * bay
                ww = min(bay * 0.60, 4.6)
                for s in (-1, 1):
                    a = tc + s * ww * 0.26 - ww * 0.22; b = tc + s * ww * 0.26 + ww * 0.22
                    glazing(mb, ef, a, b, z0, z1, off=0.045, ns=0.98, nh=3, glass='玻璃_蓝灰', frame='窗框_深灰',
                            surround='石材_线脚', sw=0.15, mull=0.055)
                # sill course & small pediment lintel on top row
                ef.quad(mb, tc - ww * 0.52, tc + ww * 0.52, z0 - 0.30, z0 - 0.14, 0.19, '石材_线脚')
                ef.quad(mb, tc - ww * 0.52, tc + ww * 0.52, z1 + 0.15, z1 + 0.34, 0.22, '石材_线脚')
        # top podium band
        band(mb, ef, 16.45, 0.16, 0.24, '石材_线脚'); band(mb, ef, 3.15, 0.16, 0.18, '石材_线脚')

    # ---------------- podium cornice (17.2 -> 18.0)
    mb.box(cx, cy, 17.2, PW + 1.6, PD + 1.6, 0.35, '石材_线脚', 0.0, '石材_线脚')
    mb.box(cx, cy, 17.55, PW + 0.7, PD + 0.7, 0.28, '石材_馆白', 0.0, '石材_馆白')
    mb.box(cx, cy, 17.83, PW - 1.0, PD - 1.0, 0.22, '石材_线脚', 0.0, '石材_线脚')

    # ---------------- shaft body 18.05 -> 55.2
    SZ0, SZ1 = 18.05, 55.2
    mb.box(cx, cy, SZ0, W, D, SZ1 - SZ0, '石材_馆白', 0.0, '石材_馆白')
    NF = 9; FH = 4.13
    for (A, B, nbay) in (((cx - W / 2, cy - D / 2), (cx + W / 2, cy - D / 2), 9),
                         ((cx + W / 2, cy - D / 2), (cx + W / 2, cy + D / 2), 10),
                         ((cx + W / 2, cy + D / 2), (cx - W / 2, cy + D / 2), 9),
                         ((cx - W / 2, cy + D / 2), (cx - W / 2, cy - D / 2), 10)):
        ef = EF(A, B)
        bay = ef.L / nbay
        # corner quoins
        pilaster(mb, ef, 0.62, 1.0, SZ0, SZ1, 0.42, '石材_线脚')
        pilaster(mb, ef, ef.L - 0.62, 1.0, SZ0, SZ1, 0.42, '石材_线脚')
        for k in range(1, nbay):
            pilaster(mb, ef, k * bay, 0.74, SZ0, SZ0 + 0.45 + (SZ1 - SZ0 - 0.45), 0.38, '石材_线脚')
        # horizontal string courses per floor
        for f in range(NF):
            zf = SZ0 + f * FH
            band(mb, ef, zf + 0.16, 0.10, 0.20, '石材_线脚')
            z0 = zf + 0.92; z1 = zf + 3.36
            for k in range(nbay):
                tc = (k + 0.5) * bay
                ww = min(bay * 0.58, 4.55)
                # paired tall windows
                for s in (-1, 1):
                    a = tc + s * ww * 0.265 - ww * 0.23; b = tc + s * ww * 0.265 + ww * 0.23
                    glazing(mb, ef, a, b, z0, z1, off=0.075, ns=(b - a) / 2.0, nh=3, glass='玻璃_蓝灰', frame='窗框_深灰',
                            surround='石材_线脚', sw=0.145, mull=0.06)
                # central stone mullion panel, sill and lintel
                ef.quad(mb, tc - 0.26, tc + 0.26, z0, z1, 0.10, '石材_线脚')
                ef.quad(mb, tc - ww * 0.52, tc + ww * 0.52, z0 - 0.30, z0 - 0.12, 0.23, '石材_线脚')
                ef.quad(mb, tc - ww * 0.52, tc + ww * 0.52, z1 + 0.13, z1 + 0.33, 0.26, '石材_线脚')
                if f in (0, NF - 1):
                    # keystone-like bracket on top/bottom row
                    ef.quad(mb, tc - 0.30, tc + 0.30, z1 + 0.33, z1 + 0.62, 0.33, '石材_线脚')

    # ---------------- main cornice & frieze 55.2 -> 57.65
    mb.box(cx, cy, 55.2, W + 1.4, D + 1.4, 0.42, '石材_线脚', 0.0, '石材_线脚')
    mb.box(cx, cy, 55.62, W + 2.2, D + 2.2, 0.42, '石材_馆白', 0.0, '石材_馆白')
    mb.box(cx, cy, 56.04, W + 3.3, D + 3.3, 0.46, '石材_线脚', 0.0, '石材_线脚')
    mb.box(cx, cy, 56.50, W + 4.6, D + 4.6, 0.52, '石材_线脚', 0.0, '石材_线脚')
    mb.box(cx, cy, 57.02, W + 2.4, D + 2.4, 0.40, '石材_馆白', 0.0, '石材_馆白')
    # dentil frieze under cornice (little stone blocks around the shaft top)
    for (A, B) in (((cx - W / 2, cy - D / 2), (cx + W / 2, cy - D / 2)), ((cx + W / 2, cy - D / 2), (cx + W / 2, cy + D / 2)),
                   ((cx + W / 2, cy + D / 2), (cx - W / 2, cy + D / 2)), ((cx - W / 2, cy + D / 2), (cx - W / 2, cy - D / 2))):
        ef = EF(A, B)
        nd = int(ef.L / 1.22)
        for k in range(nd):
            t = (k + 0.5) * ef.L / nd
            ef.quad(mb, t - 0.26, t + 0.26, 55.62, 56.06, 0.34, '石材_馆白')
            mb.face([ef.P(t - 0.26, 0.0, 56.06), ef.P(t - 0.26, 0.34, 56.06), ef.P(t + 0.26, 0.34, 56.06), ef.P(t + 0.26, 0.0, 56.06)], '石材_线脚')

    # balustrade posts on cornice top around roof
    for (sx, sy) in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        pass

    # ---------------- red terracotta hipped ring roof + corner tourelles
    ZE, ZT = 57.42, 64.72
    hip_roof_ring(mb, cx, cy, W + 2.2, D + 2.2, 0.0, ZE, ZT, 42.0, 52.0, oh=3.0, mat='红陶瓦', rib_mat='红陶瓦_亮',
                  ridge_mat='红陶瓦_脊', rib_spacing=0.94, ribs=True, drop=0.42)
    # subtle tile-course eave trim row (second decorative edge)
    for (A, B) in (((cx - 43.1, cy - 48.1), (cx + 43.1, cy - 48.1)), ((cx + 43.1, cy - 48.1), (cx + 43.1, cy + 48.1)),
                   ((cx + 43.1, cy + 48.1), (cx - 43.1, cy + 48.1)), ((cx - 43.1, cy + 48.1), (cx - 43.1, cy - 48.1))):
        ef = EF(A, B)
        ef.quad(mb, 0, ef.L, ZE - 0.74, ZE - 0.44, 0.16, '石材_线脚')
        for k in range(int(ef.L / 1.55)):
            t = (k + 0.5) * ef.L / int(ef.L / 1.55)
            ef.quad(mb, t - 0.22, t + 0.22, ZE - 0.72, ZE - 0.52, 0.30, '石材_馆白')
    # corner stone tourelles with pyramidal terracotta caps
    for sx in (-1, 1):
        for sy in (-1, 1):
            tx = cx + sx * (W / 2 - 0.6); ty = cy + sy * (D / 2 - 0.6)
            mb.box(tx, ty, 52.0, 6.4, 6.4, 6.4, '石材_馆白', 0.0, '石材_馆白')
            mb.box(tx, ty, 57.9, 7.6, 7.6, 0.5, '石材_线脚', 0.0, '石材_线脚')
            hip_roof(mb, tx, ty, 5.2, 5.2, 0.0, 58.4, 63.6, oh=1.5, mat='红陶瓦', rib_mat='红陶瓦_亮', ridge_mat='红陶瓦_脊',
                     ribs=True, rib_spacing=0.85, drop=0.25)
            mb.box(tx, ty, 63.5, 0.5, 0.5, 1.2, '铜_青绿', 0.0, '铜_青绿')
            mb.cylinder(tx, ty, 64.6, 65.4, 0.38, '铜_青绿', 10, '铜_青绿', r_top=0.08)

    # ---------------- central steel-glass lantern (采光顶) 64.6 -> 71.3
    mb.box(cx, cy, 63.9, 45.2, 55.2, 0.75, '金属_灰', 0.0, '铜_青绿')
    mb.box(cx, cy, 64.65, 43.2, 53.2, 0.35, '石材_线脚', 0.0, '石材_线脚')
    DZ0, DZ1 = 65.0, 67.7
    box = rect_pts(cx, cy, 38.5, 48.5)
    for i in range(4):
        ef = EF(box[i], box[(i + 1) % 4])
        glazing(mb, ef, 0.4, ef.L - 0.4, DZ0, DZ1, off=0.06, ns=2.45, nh=1, glass='玻璃_美术馆天窗', frame='铜_青绿', surround='金属_灰', sw=0.16, mull=0.075)
        for k in range(int(ef.L / 2.45) + 1):
            t = 0.4 + (ef.L - 0.8) * k / max(1, int(ef.L / 2.45))
            pilaster(mb, ef, t, 0.16, DZ0, DZ1, 0.26, '铜_青绿')
    # solid roof deck inside the glazed drum and glass cap
    mb.tris_from(ensure_ccw(box), DZ1 + 0.02, '天窗蓝')
    # glazed hipped roof
    hip_roof_ring(mb, cx, cy, 38.5, 48.5, 0.0, DZ1 + 0.05, 71.3, 11.0, 18.0, oh=0.85, mat='天窗蓝', rib_mat='铜_青绿',
                  ridge_mat='金属_灰', rib_spacing=2.15, ribs=True, drop=0.18)
    # glass cap over ridge rectangle + bronze finial
    mb.box(cx, cy, 71.22, 11.6, 18.6, 0.16, '帆肋', 0.0, '天窗蓝')
    mb.box(cx, cy, 71.38, 12.4, 19.4, 0.12, '金属_灰', 0.0, '金属_灰')
    for sxx in (-1, 1):
        for syy in (-1, 1):
            mb.cylinder(cx + sxx * 5.6, cy + syy * 9.3, 71.4, 73.0, 0.16, '铜_青绿', 8, '铜_青绿', r_top=0.04)
    mb.cylinder(cx, cy, 71.4, 74.2, 0.28, '铜_金', 10, '铜_金', r_top=0.05)
    mb.cylinder(cx, cy, 72.3, 72.75, 0.52, '铜_金', 12, '铜_金')

    # ---------------- west grand portico
    WX = cx - PW / 2           # 138.2
    TER = 15.2
    # terrace
    mb.box((WX - 5.2 + WX) / 2, cy, 0.0, WX - (WX - 5.2), TER * 2, 1.0, '石材_浅灰', 0.0, '铺装_浅')
    # steps descending west from terrace edge x = WX-5.2 (=133.0)
    for k in range(5):
        h = 1.0 - k * 0.2
        outer = WX - 5.2 - (k + 1) * 0.85
        mb.box((WX - 5.2 + outer) / 2, cy, 0.0, (WX - 5.2 - outer), TER * 2 - k * 0.0, h, '石材_浅灰', 0.0, '铺装_浅')
    # six giant columns
    col_x = WX - 5.6
    for yy in (-11.4, -6.85, -2.3, 2.3, 6.85, 11.4):
        mb.box(col_x, cy + yy, 1.0, 2.7, 2.7, 0.55, '石材_线脚', 0.0, '石材_线脚')
        mb.cylinder(col_x, cy + yy, 1.55, 15.1, 0.98, '石材_线脚', 18, '石材_线脚')
        mb.cylinder(col_x, cy + yy, 1.55, 2.15, 1.16, '石材_馆白', 18, '石材_馆白')
        mb.cylinder(col_x, cy + yy, 14.55, 15.1, 1.27, '石材_馆白', 18, '石材_馆白')
        mb.box(col_x, cy + yy, 15.1, 2.62, 2.62, 0.58, '石材_线脚', 0.0, '石材_线脚')
    # entablature & attic
    ent_x0 = WX - 8.4
    mb.box((ent_x0 + WX) / 2 + 0.2, cy, 15.68, WX - ent_x0 + 0.4, 29.6, 1.5, '石材_馆白', 0.0, '石材_线脚')
    mb.box((ent_x0 + WX) / 2 + 0.1, cy, 15.35, WX - ent_x0 + 0.3, 28.2, 0.36, '石材_线脚', 0.0, '石材_线脚')
    mb.box((ent_x0 + WX) / 2 + 0.25, cy, 17.18, WX - ent_x0 + 0.6, 30.8, 0.45, '石材_线脚', 0.0, '石材_线脚')
    mb.box((ent_x0 + WX) / 2 + 0.25, cy, 17.63, WX - ent_x0 + 0.1, 30.4, 0.34, '石材_馆白', 0.0, '石材_线脚')
    # portico balustrade
    for k in range(13):
        yy = cy - 14.8 + k * 2.4667
        mb.box(ent_x0 + 0.25, yy, 17.97, 0.34, 0.34, 1.05, '石材_馆白', 0.0, '石材_线脚')
    mb.box(ent_x0 + 0.25, cy, 18.95, 0.42, 29.8, 0.24, '石材_线脚', 0.0, '石材_线脚')
    mb.box(ent_x0 + 0.25, cy, 18.05, 0.22, 29.8, 0.22, '石材_线脚', 0.0, '石材_线脚')
    # entrance doors (dark glass) on west face behind columns
    efw = EF((cx - PW / 2, cy - PD / 2), (cx - PW / 2, cy + PD / 2)) if False else None
    # west face runs S->N: edge from (cx-PW/2, cy-PD/2) to (cx-PW/2, cy+PD/2)
    ef_w = EF((cx - PW / 2, cy - PD / 2), (cx - PW / 2, cy + PD / 2))
    mid = ef_w.L / 2
    glazing(mb, ef_w, mid - 4.0, mid + 4.0, 1.15, 5.4, off=0.06, ns=1.8, nh=2, glass='玻璃_深', frame='铜_青绿', surround='石材_线脚', sw=0.28, mull=0.08)
    # portico ceiling soffit light strip
    mb.box((ent_x0 + WX) / 2 + 0.3, cy, 15.58, WX - ent_x0 - 1.0, 1.2, 0.10, '灯_暖', 0.0, '灯_暖')

    # ---------------- south portico (4 columns, smaller)
    SY = cy - PD / 2
    mb.box(cx, SY - 2.4, 0.0, 21.0, 6.8, 1.0, '石材_浅灰', 0.0, '铺装_浅')
    for k in range(4):
        h = 1.0 - k * 0.2
        outer = SY - 5.8 - (k + 1) * 0.85
        mb.box(cx, (SY - 5.8 + outer) / 2, 0.0, 21.0, (SY - 5.8 - outer), h, '石材_浅灰', 0.0, '铺装_浅')
    col_y = SY - 3.4
    for xx in (-7.8, -2.6, 2.6, 7.8):
        mb.box(cx + xx, col_y, 1.0, 2.2, 2.2, 0.5, '石材_线脚', 0.0, '石材_线脚')
        mb.cylinder(cx + xx, col_y, 1.5, 12.6, 0.78, '石材_线脚', 16, '石材_线脚')
        mb.cylinder(cx + xx, col_y, 12.05, 12.6, 1.02, '石材_馆白', 16, '石材_馆白')
        mb.box(cx + xx, col_y, 12.6, 2.05, 2.05, 0.48, '石材_线脚', 0.0, '石材_线脚')
    mb.box(cx, col_y + 0.2, 13.08, 19.4, 6.2, 1.2, '石材_馆白', 0.0, '石材_线脚')
    mb.box(cx, col_y + 0.2, 13.0, 20.8, 7.2, 0.32, '石材_线脚', 0.0, '石材_线脚')
    mb.box(cx, col_y + 0.2, 14.26, 21.2, 7.5, 0.38, '石材_线脚', 0.0, '石材_线脚')
    ef_s = EF((cx - PW / 2, cy - PD / 2), (cx + PW / 2, cy - PD / 2))
    mid = ef_s.L / 2
    glazing(mb, ef_s, mid - 3.4, mid + 3.4, 1.15, 5.2, off=0.06, ns=1.7, nh=2, glass='玻璃_深', frame='铜_青绿', surround='石材_线脚', sw=0.26, mull=0.08)
    mb.box(cx, col_y + 0.2, 12.98, 1.0, 0.4, 0.09, '灯_暖', 0.0, '灯_暖')

    ob = mb.to_object('地标_图书馆_石材立面与红陶瓦采光顶', coll, {'名称': '山东大学图书馆', '层数': 12, '高度_m': 74.2,
                    '形制': '浅色干挂石材三段式立面 + 四周红陶瓦四坡环屋顶 + 中央钢构玻璃采光顶 + 石柱门廊', '置信度': '外观据公开资料风格化再创作'})
    # inscriptions (packed Songti)
    add_text('山东大学图书馆', 1.32, (ent_x0 - 0.09, cy, 16.02), '铜_金', coll, rot=(math.pi / 2, 0, -math.pi / 2), name='文字_图书馆_西立面题字', font='song', extrude=0.055, resolution=2)
    add_text('SHANDONG UNIVERSITY LIBRARY', 0.30, (ent_x0 - 0.09, cy, 15.52), '铜_板亮', coll, rot=(math.pi / 2, 0, -math.pi / 2), name='文字_图书馆_西立面英文', font='hiragino', extrude=0.025, resolution=1)
    add_text('图书馆', 0.86, (cx, col_y - 3.36, 13.32), '铜_金', coll, rot=(math.pi / 2, 0, 0), name='文字_图书馆_南立面题字', font='song', extrude=0.04, resolution=2)
    return ob


# ============================================================================ 2. MUSEUM
def build_museum(data, coll):
    cx, cy = 72.0, -523.5
    mb = MB()
    W, D, CH = 116.0, 66.0, 10.0
    ZB, ZT = 8.5, 22.5
    white = '博物馆白'; glass = '玻璃_深蓝'; bronze = '铜板_竹简'; gold = '铜板_亮'; dark = '铜板_暗'

    def octagon(w, d, ch):
        return [(cx - w / 2 + ch, cy - d / 2), (cx + w / 2 - ch, cy - d / 2), (cx + w / 2, cy - d / 2 + ch),
                (cx + w / 2, cy + d / 2 - ch), (cx + w / 2 - ch, cy + d / 2), (cx - w / 2 + ch, cy + d / 2),
                (cx - w / 2, cy + d / 2 - ch), (cx - w / 2, cy - d / 2 + ch)]

    # recessed glazed ground storey (deep-blue curtain wall)
    gx, gy, gw, gd = cx, cy, 94.0, 44.0, 
    mb.box(cx, cy, 0.35, 96.0, 46.0, ZB - 0.35, glass, 0.0, '屋顶_灰')
    for (A, B) in (((cx - 48, cy - 23), (cx + 48, cy - 23)), ((cx + 48, cy - 23), (cx + 48, cy + 23)),
                   ((cx + 48, cy + 23), (cx - 48, cy + 23)), ((cx - 48, cy + 23), (cx - 48, cy - 23))):
        ef = EF(A, B)
        n = int(ef.L / 2.4)
        for k in range(n + 1):
            t = ef.L * k / n
            ef.quad(mb, t - 0.06, t + 0.06, 0.35, ZB, 0.08, '窗框_深灰')
        ef.quad(mb, 0, ef.L, 3.75, 3.88, 0.085, '窗框_深灰')
        ef.quad(mb, 0, ef.L, 6.3, 6.42, 0.085, '窗框_深灰')
        # ground base band
        ef.quad(mb, 0, ef.L, 0.0, 0.55, 0.24, '石材_基座深')
    # four white corner legs (鼎足) — chamfered squat piers
    leg_centers = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx = cx + sx * 50.5; ly = cy + sy * 26.0
            leg_centers.append((lx, ly, sx, sy))
            lp = [(lx - 7.5 + 2.0, ly - 7.5), (lx + 7.5 - 2.0, ly - 7.5), (lx + 7.5, ly - 7.5 + 2.0), (lx + 7.5, ly + 7.5 - 2.0),
                  (lx + 7.5 - 2.0, ly + 7.5), (lx - 7.5 + 2.0, ly + 7.5), (lx - 7.5, ly + 7.5 - 2.0), (lx - 7.5, ly - 7.5 + 2.0)]
            mb.prism(lp, 0.0, ZB + 0.25, white, top_mat=white)
            # sculptural splay chevron on leg outer faces (white fins)
            for k in range(3):
                zz = 1.2 + k * 2.2
                xo = lx + sx * (7.5 + 0.05); yo = ly + sy * (7.5 + 0.05)
                # thin horizontal shadow reveals on outer faces
                mb.box(lx + sx * 7.55, ly, zz, 0.10, 10.5 - k * 0.8, 0.16, '石材_线脚', 0.0, '石材_线脚')
                mb.box(lx, ly + sy * 7.55, zz, 10.5 - k * 0.8, 0.10, 0.16, '石材_线脚', 0.0, '石材_线脚')
            # vertical blue glass slit on outer faces
            mb.box(lx + sx * 7.58, ly, 2.2, 0.06, 1.8, 4.8, glass, 0.0, glass)
            mb.box(lx, ly + sy * 7.58, 2.2, 1.8, 0.06, 4.8, glass, 0.0, glass)
    # white "belly" block (chamfered octagon) from ZB to ZT
    mb.prism(octagon(W, D, CH), ZB, ZT, white, top_mat=white)
    # a slightly projecting white cornice band and base reveal
    mb.prism(octagon(W + 1.4, D + 1.4, CH + 0.5), ZB - 0.35, ZB + 0.5, white, top_mat=white)
    mb.prism(octagon(W + 1.6, D + 1.6, CH + 0.5), ZT - 0.55, ZT + 0.15, white, top_mat=white)

    # facade straight frames
    hs = W / 2 - CH   # 48
    hd = D / 2 - CH   # 23
    faces = [((cx - hs, cy - D / 2), (cx + hs, cy - D / 2), 'S'),
             ((cx + hs, cy - D / 2), (cx + W / 2, cy - hd), 'SE'),
             ((cx + W / 2, cy - hd), (cx + W / 2, cy + hd), 'E'),
             ((cx + W / 2, cy + hd), (cx + hs, cy + D / 2), 'NE'),
             ((cx + hs, cy + D / 2), (cx - hs, cy + D / 2), 'N'),
             ((cx - hs, cy + D / 2), (cx - W / 2, cy + hd), 'NW'),
             ((cx - W / 2, cy + hd), (cx - W / 2, cy - hd), 'W'),
             ((cx - W / 2, cy - hd), (cx - hs, cy - D / 2), 'SW')]
    for (A, B, tag) in faces:
        ef = EF(A, B)
        if tag in ('S', 'N'):
            mid = ef.L / 2
            # big central curtain wall
            glazing(mb, ef, mid - 12.5, mid + 12.5, ZB + 1.15, 20.15, off=0.07, ns=2.08, nh=3, glass=glass, frame='窗框_深灰', surround='铜板_暗', sw=0.22, mull=0.085)
            # side horizontal ribbon windows
            for (a, b) in ((11.5, mid - 16.0), (mid + 16.0, ef.L - 11.5)):
                for (z0, z1) in ((ZB + 2.2, ZB + 4.35), (ZB + 7.8, ZB + 9.95)):
                    glazing(mb, ef, a, b, z0, z1, off=0.07, ns=2.05, nh=1, glass=glass, frame='窗框_深灰', surround=white, sw=0.10, mull=0.07)
            # white vertical fins between ribbon panels
            for k in range(5):
                t = 12.8 + k * (ef.L - 25.6) / 4
                pilaster(mb, ef, t, 0.42, ZB + 1.0, ZB + 11.0, 0.18, white)
        elif tag in ('E', 'W'):
            mid = ef.L / 2
            glazing(mb, ef, mid - 10.2, mid + 10.2, ZB + 2.2, 21.0, off=0.07, ns=2.04, nh=3, glass=glass, frame='窗框_深灰', surround='铜板_暗', sw=0.22, mull=0.085)
            for (a, b) in ((0.5, mid - 11.6), (mid + 11.6, ef.L - 0.5)):
                glazing(mb, ef, a, b, ZB + 8.6, ZB + 10.55, off=0.07, ns=2.0, nh=1, glass=glass, frame='窗框_深灰', surround=white, sw=0.08, mull=0.07)
        else:
            # chamfer faces: inset blue vertical glass slot framed in white
            mid = ef.L / 2
            glazing(mb, ef, mid - 3.0, mid + 3.0, ZB + 1.5, ZT - 1.2, off=0.06, ns=1.5, nh=5, glass=glass, frame='窗框_深灰', surround='石材_线脚', sw=0.22, mull=0.075)

    # bronze bamboo-slip corner buttresses: dense vertical bronze blades grouped in four sculptural corners
    for (lx, ly, sx, sy) in leg_centers:
        # south / north face screens: 7 blades per corner, top line steps down inward from the corner
        for k in range(7):
            x = cx + sx * (hs - 0.55 - k * 0.94)
            y = cy + sy * (D / 2 + 0.24)
            top = 30.6 - k * 0.42
            bot = ZB - 0.20
            mb.box(x, y + sy * 0.17, bot, 0.84, 0.38, top - bot, bronze, 0.0, gold)
            for bz in (9.55, 13.35, 17.15, 20.95, 24.75, 28.45):
                if bz < top - 0.45:
                    mb.box(x, y + sy * 0.37, bz, 0.86, 0.035, 0.085, gold, 0.0, gold)
            # dark shadow-edge at inner side of every slip
            mb.box(x + sx * 0.43, y + sy * 0.19, bot, 0.045, 0.30, top - bot, dark, 0.0, dark)
        # east / west face screens
        for k in range(7):
            y = cy + sy * (hd - 0.55 - k * 0.94)
            x = cx + sx * (W / 2 + 0.24)
            top = 30.6 - k * 0.42
            bot = ZB - 0.20
            mb.box(x + sx * 0.17, y, bot, 0.38, 0.84, top - bot, bronze, 0.0, gold)
            for bz in (9.55, 13.35, 17.15, 20.95, 24.75, 28.45):
                if bz < top - 0.45:
                    mb.box(x + sx * 0.37, y, bz, 0.035, 0.86, 0.085, gold, 0.0, gold)
        # chamfer corner bundle: 4 rotated blades wrapping the 45-degree corner, tallest at the diagonal
        cxa = cx + sx * (hs + 0.72); cya = cy + sy * (D / 2 - 0.55)
        cxb = cx + sx * (W / 2 - 0.55); cyb = cy + sy * (hd + 0.72)
        ang = math.atan2(cyb - cya, cxb - cxa)
        Lch = math.hypot(cxb - cxa, cyb - cya)
        ux, uy = (cxb - cxa) / Lch, (cyb - cya) / Lch
        for k in range(4):
            off = (k - 1.5) * 0.92
            mx = (cxa + cxb) / 2 + ux * off + sx * 0.06
            my = (cya + cyb) / 2 + uy * off + sy * 0.06
            top = 31.45 - abs(k - 1.5) * 0.33
            mb.box(mx, my, ZB - 0.20, 0.82, 0.40, top - (ZB - 0.20), bronze, ang, gold)
            for bz in (13.35, 17.15, 20.95, 24.75, 28.45):
                if bz < top - 0.45:
                    mb.box(mx, my, bz, 0.86, 0.04, 0.085, gold, ang, gold)

    # ---------------- roof deck: raised glazed crown (高敞中央体量)
    mb.box(cx, cy, ZT + 0.04, 102.0, 54.0, 0.14, '屋顶_浅', 0.0, '屋顶_浅')
    CW, CD = 30.0, 32.0
    mb.box(cx, cy, ZT, CW, CD, 4.9, white, 0.0, white)
    crect = rect_pts(cx, cy, CW - 1.5, CD - 1.5)
    for i in range(4):
        ef = EF(crect[i], crect[(i + 1) % 4])
        glazing(mb, ef, 1.15, ef.L - 1.15, ZT + 0.72, ZT + 4.10, off=0.07, ns=1.82, nh=1,
                glass='玻璃_深蓝', frame='窗框_深灰', surround='石材_线脚', sw=0.17, mull=0.085)
    # thin white fins on the crown glazing
    for (dx, dy) in ((-1, 0), (1, 0)):
        for k in range(9):
            y = cy - 12.8 + k * 3.2
            mb.box(cx + dx * (CW / 2 + 0.03), y, ZT + 0.15, 0.22, 0.26, 4.5, white, 0.0, white)
    mb.box(cx, cy, ZT + 4.9, CW + 1.3, CD + 1.3, 0.40, '石材_线脚', 0.0, '石材_线脚')
    mb.box(cx, cy, ZT + 5.30, CW + 0.35, CD + 0.35, 0.24, white, 0.0, white)
    # sky-light lantern on the crown
    mb.box(cx, cy, ZT + 5.54, 20.4, 11.2, 0.42, '金属_灰', 0.0, '天窗蓝')
    for k in range(7):
        xx = cx - 9.3 + k * 3.1
        mb.box(xx, cy, ZT + 5.58, 0.16, 11.3, 0.48, '窗框_铝', 0.0, '窗框_铝')
    mb.box(cx, cy, ZT + 5.58, 20.5, 0.24, 0.48, '窗框_铝', 0.0, '窗框_铝')

    # ---------------- two upright "ear" loop portals (鼎耳) rising above the roof
    for ex in (-29.0, 29.0):
        for px in (-8.0, 8.0):
            mb.box(cx + ex + px, cy, ZT, 3.6, 17.0, 12.9, white, 0.0, white)
        mb.box(cx + ex, cy, ZT + 8.7, 19.6, 17.0, 4.2, white, 0.0, white)
        # bronze reveal lining inside the rectangular handle opening (emphasises the loop)
        for px in (-6.13, 6.13):
            mb.box(cx + ex + px, cy, ZT + 0.55, 0.12, 15.1, 8.15, '铜板_竹简', 0.0, '铜板_竹简')
        mb.box(cx + ex, cy, ZT + 8.63, 12.38, 15.1, 0.13, '铜板_竹简', 0.0, '铜板_竹简')
        # thin copper inlay lines along outer top edges & base of each ear
        for sy2 in (-8.52, 8.52):
            mb.box(cx + ex, cy + sy2, ZT + 12.46, 19.6, 0.05, 0.11, '铜板_亮', 0.0, '铜板_亮')
            mb.box(cx + ex, cy + sy2, ZT + 0.55, 19.62, 0.05, 0.14, '铜板_竹简', 0.0, '铜板_竹简')
        for px in (-9.82, 9.82):
            mb.box(cx + ex + px, cy, ZT + 12.46, 0.05, 17.0, 0.11, '铜板_亮', 0.0, '铜板_亮')
    # cast shadow reveal at the junction between belly cornice and roof deck
    mb.box(cx, cy, ZT + 0.18, 100.0, 52.0, 0.04, '石材_基座深', 0.0, '石材_基座深')
    # entrance canopy & steps on south side
    y_glass = cy - 23.0
    # wide low stair
    for k in range(5):
        h = 0.5 - k * 0.1
        outer = y_glass - 2.0 - (k + 1) * 0.9
        mb.box(cx, (y_glass - 2.0 + outer) / 2, 0.0, 28.0 + k * 1.2, (y_glass - 2.0 - outer), max(0.12, h), '石材_浅灰', 0.0, '铺装_浅')
    mb.box(cx, y_glass - 1.1, 0.0, 29.0, 2.2, 0.5, '石材_浅灰', 0.0, '铺装_浅')
    # canopy slab projecting from belly
    mb.box(cx, cy - D / 2 - 2.1, 8.62, 31.0, 5.2, 0.42, '博物馆白', 0.0, '博物馆白')
    mb.box(cx, cy - D / 2 - 2.1, 8.56, 30.2, 5.0, 0.08, '铜板_竹简', 0.0, '铜板_竹简')
    for xx in (-14.0, 14.0):
        mb.box(cx + xx, cy - D / 2 - 4.3, 0.5, 0.42, 0.42, 8.1, '金属_灰', 0.0, '金属_灰')
    # entry doors
    ef_e = EF((cx - 11.0, y_glass), (cx + 11.0, y_glass))
    glazing(mb, ef_e, 2.0, 20.0, 0.55, 5.35, off=0.35, ns=2.25, nh=1, glass='玻璃_深', frame='金属_灰', surround='铜板_暗', sw=0.16, mull=0.075)

    ob = mb.to_object('地标_博物馆_鼎形白墙深蓝幕窗与竹简铜板', coll, {'名称': '山东大学博物馆', '层数': 6, '高度_m': 36.0,
                      '形制': '“鼎”字抽象：四角白墙鼎足 + 倒凸腹部体量 + 双耳环 + 四角竹简铜板竖屏；白墙、深蓝玻璃幕窗', '置信度': '形制为艺术化再创作'})
    add_text('山东大学博物馆', 1.06, (cx, cy - D / 2 - 0.10, 21.05), '铜板_亮', coll, rot=(math.pi / 2, 0, 0), name='文字_博物馆_南立面题字', font='song', extrude=0.05, resolution=2)
    add_text('SHANDONG UNIVERSITY MUSEUM', 0.25, (cx, cy - D / 2 - 0.10, 20.03), '铜板_亮', coll, rot=(math.pi / 2, 0, 0), name='文字_博物馆_南立面英文', font='hiragino', extrude=0.02, resolution=1)
    # spring blossom grove of the alumni forest around the museum (manual accent trees)
    for (sp, tx, ty, sc) in (('晚樱', -14, -578, 1.02), ('晚樱', -3, -590, 1.05), ('晚樱', 10, -604, 0.98), ('晚樱', 24, -612, 1.0),
                             ('晚樱', 128, -575, 1.0), ('晚樱', 140, -588, 1.04), ('晚樱', 151, -602, 0.98), ('晚樱', 162, -586, 1.0),
                             ('玉兰', 38, -584, 0.96), ('玉兰', 106, -584, 0.96), ('玉兰', 46, -602, 0.92), ('玉兰', 98, -602, 0.92),
                             ('连翘', 4, -572, 0.92), ('连翘', 140, -572, 0.92), ('连翘', 64, -606, 0.9), ('连翘', 80, -606, 0.9),
                             ('银杏', -26, -604, 1.02), ('银杏', 172, -602, 1.0), ('法桐', -36, -556, 1.05), ('法桐', 180, -550, 1.05)):
        QS.add_tree(sp, tx, ty, sc)
    return ob


# ============================================================================ 3. GYM
GYM_CENTER = (-111.0, -734.0)


def gym_curves(y):
    cx, cy = GYM_CENTER
    ax, ay = 43.5, 81.0
    dxc, bx, by = 22.0, 33.0, 70.0
    q = max(0.0, 1.0 - (y / ay) ** 2) ** 0.5
    xo = cx - ax * q; xe = cx + ax * q
    if abs(y) < by:
        xin = cx - dxc + bx * max(0.0, 1.0 - (y / by) ** 2) ** 0.5
        xw = max(xo, xin)
    else:
        xw = xo
    return xw, xe


def gym_roof_z(y, u, t):
    """Sail / wave roof height over crescent chord parameter u (0 west concave .. 1 east convex)."""
    eave = 10.4 + 1.3 * math.sin(math.pi * t)
    hp = eave + 2.0 + 22.0 * math.exp(-((t - 0.66) / 0.225) ** 2) + 4.6 * math.exp(-((t - 0.25) / 0.125) ** 2)
    ur = 0.62 - 0.16 * t
    if u <= ur:
        s = u / ur
    else:
        s = (1 - u) / (1 - ur)
    f = 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, s)))
    return eave + (hp - eave) * f


def build_gym(data, coll):
    cx, cy = GYM_CENTER
    ay = 81.0
    mb = MB()
    # ---------------- crescent roof shell
    NY = 46
    ys = [-ay + 2 * ay * i / NY for i in range(NY + 1)]
    # parameter u grid (0=west concave edge, 1=east convex edge)
    us = [j / 14.0 for j in range(15)]
    NU = len(us) - 1
    grid = []
    for i, y in enumerate(ys):
        t = (y + ay) / (2 * ay)
        xw, xe = gym_curves(y)
        row = []
        for j, u in enumerate(us):
            x = xw + (xe - xw) * u
            z = gym_roof_z(y, u, t)
            row.append((x, y + cy, z))
        grid.append(row)
    # roof faces with ridge skylight strip
    for i in range(NY):
        for j in range(NU):
            A = grid[i][j]; B = grid[i][j + 1]; C = grid[i + 1][j + 1]; D = grid[i + 1][j]
            ym = (ys[i] + ys[i + 1]) / 2 + cy
            tm = (ys[i] + ys[i + 1]) / 2 / (2 * ay) + 0.5
            um = (us[j] + us[j + 1]) / 2
            ur = 0.54 + 0.08 * math.sin(2 * math.pi * (tm - 0.08))
            near_ridge = abs(um - ur) < 0.042
            mat = '天窗蓝' if near_ridge and 0.035 < tm < 0.955 else '帆白'
            mb.face([A, B, C, D], mat, smooth=True)
    # ---------------- longitudinal seams (silver ribbons slightly raised)
    for uf in (0.18, 0.42, 0.72, 0.88):
        for i in range(NY):
            t0 = (ys[i] + ay) / (2 * ay); t1 = (ys[i + 1] + ay) / (2 * ay)
            xw0, xe0 = gym_curves(ys[i]); xw1, xe1 = gym_curves(ys[i + 1])
            a = (xw0 + (xe0 - xw0) * uf, ys[i] + cy, gym_roof_z(ys[i], uf, t0) + 0.055)
            b = (xw1 + (xe1 - xw1) * uf, ys[i + 1] + cy, gym_roof_z(ys[i + 1], uf, t1) + 0.055)
            dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L * 0.11, dx / L * 0.11
            mb.face([(a[0] - nx, a[1] - ny, a[2]), (a[0] + nx, a[1] + ny, a[2]), (b[0] + nx, b[1] + ny, b[2]), (b[0] - nx, b[1] - ny, b[2])], '帆缝')
    # ---------------- transverse structural ribs (arcs over roof every 2 rows)
    for i in range(0, NY + 1, 2):
        y = ys[i]; t = (y + ay) / (2 * ay)
        xw, xe = gym_curves(y)
        pts = []
        for j in range(0, 41):
            u = j / 40.0
            # sample with extra density around ridge not needed
            pts.append((xw + (xe - xw) * u, y + cy, gym_roof_z(y, u, t) + 0.13))
        for j in range(len(pts) - 1):
            mb.segment(pts[j], pts[j + 1], 0.12, 0.12, '帆缝', 5)
    # ---------------- eave fascia + glass curtain walls + stone plinth
    def boundary_pt(i, side, z_extra=0.0):
        y = ys[i]; xw, xe = gym_curves(y)
        x = xw if side == 0 else xe
        t = (y + ay) / (2 * ay)
        return (x, y + cy, gym_roof_z(y, 1.0 if side else 0.0, t) * 0.0 + 10.4 + 1.3 * math.sin(math.pi * t) + z_extra)
    # glass walls
    for i in range(NY):
        y0, y1 = ys[i] + cy, ys[i + 1] + cy
        xw0, xe0 = gym_curves(ys[i]); xw1, xe1 = gym_curves(ys[i + 1])
        e0 = 10.4 + 1.3 * math.sin(math.pi * (ys[i] + ay) / (2 * ay)); e1 = 10.4 + 1.3 * math.sin(math.pi * (ys[i + 1] + ay) / (2 * ay))
        zpl = 1.15
        # east wall (convex, faces east): CCW from outside
        A = (xe0, y0, zpl); B = (xe1, y1, zpl); C = (xe1, y1, e1); D = (xe0, y0, e0)
        mb.face([A, B, C, D], '玻璃_蓝幕')
        mb.face([(xe0, y0 - 0.0, e0 - 0.62), (xe0, y0, e0 + 0.02), (xe1, y1, e1 + 0.02), (xe1, y1, e1 - 0.62)], '帆肋')
        mb.face([(xe0, y0 + 0.05, 0.0), (xe1, y1 + 0.02, 0.0), (xe1, y1, zpl), (xe0, y0, zpl)], '石材_馆白')
        # west wall (concave, faces west)
        A = (xw0, y0, zpl); B = (xw1, y1, zpl); C = (xw1, y1, e1); D = (xw0, y0, e0)
        mb.face([A, D, C, B], '玻璃_蓝幕')
        mb.face([(xw0, y0, e0 - 0.62), (xw0, y0, e0 + 0.02), (xw1, y1, e1 + 0.02), (xw1, y1, e1 - 0.62)], '帆肋')
        mb.face([(xw0, y0, 0.0), (xw0, y0, zpl), (xw1, y1, zpl), (xw1, y1, 0.0)], '石材_馆白')
    # vertical mullions & transoms on both boundaries
    for i in range(0, NY + 1, 1):
        y = ys[i] + cy; xw, xe = gym_curves(ys[i]); t = (ys[i] + ay) / (2 * ay)
        e = 10.4 + 1.3 * math.sin(math.pi * t)
        if i % 2 == 0:
            for x, sgn in ((xe, 1), (xw, -1)):
                mb.box(x + sgn * 0.10, y, 1.15, 0.18, 0.22, e - 1.15 - 0.55, '帆肋', 0.0, '帆肋')
                mb.box(x + sgn * 0.10, y, 5.0, 0.20, 0.26, 0.14, '金属_灰', 0.0, '金属_灰')
                mb.box(x + sgn * 0.10, y, e - 2.1, 0.20, 0.24, 0.13, '金属_灰', 0.0, '金属_灰')
    # large entry portal & glass canopy in the west concavity (center y = cy)
    yc = cy
    xw_c, xe_c = gym_curves(0.0)
    xw_c = max(xw_c, cx - 22.0 + 33.0)
    # canopy projecting west from concave glass
    mb.box(xw_c - 3.2, yc, 8.55, 6.6, 25.0, 0.38, '帆白', 0.0, '帆肋')
    mb.box(xw_c - 3.2, yc, 8.45, 6.2, 24.0, 0.10, '灯_暖', 0.0, '灯_暖')
    for yy in (-10.5, -3.5, 3.5, 10.5):
        mb.box(xw_c - 6.1, yc + yy, 0.0, 0.36, 0.36, 8.55, '帆肋', 0.0, '帆肋')
    # entry doors (dark glass panels) at concave wall center
    y0d = yc - 10.5; y1d = yc + 10.5
    xw_d, _ = gym_curves(-2.0)
    # ---------------- entrance forecourt: sea-wave reflecting pool & paving
    # ellipse plaza nested in crescent opening
    pcx = -134.0; pcy = cy
    plaza = ellipse_poly(pcx, pcy, 48.0, 70.0, 44)
    mb.tris_from(ensure_ccw(plaza), 0.032, '铺装_浅蓝灰')
    ring = ellipse_poly(pcx, pcy, 34.0, 53.0, 44)
    mb.tris_from(ensure_ccw(ring), 0.038, '铺装_米石')
    # wavy reflecting pool (two overlapping ellipses)
    for (ox, oy, rx, ry) in ((0, 0, 19.0, 30.0), (-1.5, 11.0, 12.5, 16.0), (1.0, -12.0, 13.5, 15.5)):
        mb.tris_from(ensure_ccw(ellipse_poly(pcx + ox, pcy + oy, rx, ry, 28)), 0.060, '水_蓝绿')
    # pool rim (stone edging) slightly raised
    for (ox, oy, rx, ry) in ((0, 0, 19.8, 30.8),):
        n = 36
        for i in range(n):
            a0 = 2 * math.pi * i / n; a1 = 2 * math.pi * (i + 1) / n
            inner0 = (pcx + ox + rx * 0.96 * math.cos(a0), pcy + oy + ry * 0.96 * math.sin(a0))
            outer0 = (pcx + ox + rx * math.cos(a0), pcy + oy + ry * math.sin(a0))
            inner1 = (pcx + ox + rx * 0.96 * math.cos(a1), pcy + oy + ry * 0.96 * math.sin(a1))
            outer1 = (pcx + ox + rx * math.cos(a1), pcy + oy + ry * math.sin(a1))
            mb.face([(inner0[0], inner0[1], 0.11), (outer0[0], outer0[1], 0.11), (outer1[0], outer1[1], 0.11), (inner1[0], inner1[1], 0.11)], '石材_线脚')
            mb.face([(outer0[0], outer0[1], 0.0), (outer1[0], outer1[1], 0.0), (outer1[0], outer1[1], 0.11), (outer0[0], outer0[1], 0.11)], '石材_线脚')
    # "sails" sculpture in pool: three curved white blades rising 8-12m
    for (ox, oy, hh, ww, lean) in ((-3.0, 6.0, 10.5, 3.4, 0.25), (3.0, -5.0, 8.0, 2.8, -0.2), (0.0, 16.0, 6.0, 2.2, 0.15)):
        sx = pcx + ox; sy = pcy + oy
        mb.box(sx, sy, 0.1, 1.6, 1.6, 0.7, '石材_基座', 0.0, '石材_基座')
        mb.face([(sx - ww / 2, sy, 0.7), (sx + ww / 2, sy, 0.7), (sx + ww / 2 + lean * hh, sy + 0.5, 0.7 + hh), (sx - ww / 2 + lean * hh, sy + 0.5, 0.7 + hh)], '帆白')
        mb.face([(sx + ww / 2, sy, 0.7), (sx + ww / 2 - 0.02, sy + 0.16, 0.7), (sx + ww / 2 - 0.02 + lean * hh, sy + 0.66, 0.7 + hh), (sx + ww / 2 + lean * hh, sy + 0.5, 0.7 + hh)], '帆银')
    # ---------------- forecourt furniture: benches & banner poles
    for k in range(6):
        ang = math.radians(215 + k * 22)
        bx = pcx + 42.0 * math.cos(ang); by = pcy + 58.0 * math.sin(ang) * 0.92
        if k in (0, 5):
            pass
    # trees around gym edge (manual requests, outside pavilion)
    for (sp, dx, dy, sc) in (('银杏', -190, -668, 1.05), ('银杏', -186, -700, 1.0), ('银杏', -184, -768, 1.05), ('银杏', -178, -802, 0.98),
                             ('银杏', 16, -668, 1.05), ('银杏', 18, -700, 1.0), ('银杏', 16, -770, 1.05), ('银杏', 10, -805, 0.98),
                             ('晚樱', -36, -650, 0.95), ('晚樱', -28, -668, 0.92), ('晚樱', -30, -810, 0.9), ('晚樱', -40, -825, 0.95),
                             ('法桐', -78, -640, 1.0), ('法桐', -44, -632, 1.02), ('国槐', -96, -846, 1.05), ('国槐', -52, -840, 1.05)):
        QS.add_tree(sp, cx + dx, cy + dy + 0, sc)
    # block landscape zone: crescent + surrounding plaza
    QS.block_zone(ellipse_poly(pcx + 4, pcy, 66.0, 86.0, 24))
    # collision prism for the crescent building (rough outline)
    outline = []
    for i in range(0, NY + 1, 2):
        y = ys[i]; xw, xe = gym_curves(y); outline.append((xw, y + cy))
    for i in range(NY, -1, -2):
        y = ys[i]; xw, xe = gym_curves(y); outline.append((xe, y + cy))
    # dedupe near-coincident points
    clean = []
    for p in outline:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.8:
            clean.append(p)
    clean = ensure_ccw(clean)
    QS.add_col(clean, 22.0, '综合体育馆帆形屋盖')

    ob = mb.to_object('地标_综合体育馆_碧波帆影月形屋盖', coll, {'名称': '山东大学综合体育馆（宋君复体育馆）', '高度_m': 37.2,
                    '形制': '篆书“月”形凹月牙平面 + 银白帆形流线屋盖（最高约35m）+ 蓝色玻璃幕墙 + 碧波水池前广场', '置信度': '形体为根据公开报道的艺术化再创作'})
    add_text('综合体育馆', 1.15, (xw_c - 0.55, yc, 8.15), '铜_青绿', coll, rot=(math.pi / 2, 0, -math.pi / 2), name='文字_体育馆_西入口题字', font='song', extrude=0.05, resolution=2)
    return ob
