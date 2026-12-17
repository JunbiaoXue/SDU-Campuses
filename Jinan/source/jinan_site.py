"""Site layers: ground, greenery, water, roads, context blocks, trees, furniture, collision."""
import bpy, bmesh, math, random, json
from jinan_common import (MB, ensure_ccw, sarea, centroid, inset_poly, offset_poly, pip, seg_dist,
                          ribbon, resample, add_text, new_collection)
from jinan_buildings import EF, clearance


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


# ============================================================================ ground
def build_ground(data, coll):
    mb = MB()
    mb.face([(-3000, -3000, -0.06), (3000, -3000, -0.06), (3000, 3000, -0.06), (-3000, 3000, -0.06)], '校外_地面')
    ground = mb.to_object('场地_校外基底', coll, {'说明': '1 BU = 1 m · 周边街区基底'})
    mb = MB()
    mb.tris_from(ensure_ccw(data['boundary']), 0.012, '铺装_浅')
    camp = mb.to_object('场地_中心校区地坪_OSM边界', coll, {'osm_boundary_way': 31734968, '说明': 'OSM 校园边界 way 31734968 · 校园地坪'})
    return [ground, camp]


# ============================================================================ greens / water / parking
def build_greens(data, coll):
    objs = []
    mb = MB()
    for g in data['greens']:
        if g['dist'] > 140:
            continue
        poly = ensure_ccw(g['footprint'])
        if g['kind'] == 'forest':
            mat = '草坪_深'
        elif g['kind'] == 'park':
            mat = '草坪' if g['area'] > 1500 else '草坪_黄'
        else:
            mat = '草坪' if (g['id'] % 3) else '草坪_深'
        mb.tris_from(poly, 0.026, mat)
    if mb.f:
        objs.append(mb.to_object('景观_草坪林地_OSM绿地', coll, {'说明': 'OSM landuse=grass/forest, leisure=park · 校内及周边 140m'}))
    # water
    mb = MB()
    for w in data['water']:
        mb.tris_from(ensure_ccw(w['footprint']), 0.070, '水_蓝绿')
    for wl in data.get('waterway_lines', []):
        if wl.get('inside') and len(wl['line']) > 1:
            for q in ribbon(wl['line'], 4.0, 0.065):
                mb.face(q, '水_蓝绿')
    if mb.f:
        objs.append(mb.to_object('景观_水面_OSM', coll, {'说明': 'OSM natural=water · 4 处校内水面（含大成广场水系、邵逸夫馆东小湖）'}))
    # parking
    mb = MB()
    for p in data['parking']:
        if p.get('inside'):
            mb.tris_from(ensure_ccw(p['footprint']), 0.031, '铺装_深')
    if mb.f:
        objs.append(mb.to_object('场地_停车场', coll, {'说明': 'OSM amenity=parking'}))
    return objs


# ============================================================================ roads
def build_roads(data, coll):
    mb_in = MB(); mb_out = MB(); mb_curb = MB(); mb_mark = MB()
    for r in data['roads']:
        line = r['line']; w = r['width']; ht = r['highway']
        inside = r.get('inside', False)
        is_path = ht in ('footway', 'path', 'cycleway', 'steps', 'pedestrian')
        if inside:
            z = 0.050 if not is_path else 0.058
            if is_path:
                mat = '铺装_步道' if ht != 'steps' else '铺装_轴线'
            elif ht == 'service':
                mat = '沥青' if w >= 4.2 else '铺装_步道'
            elif ht in ('residential', 'unclassified', 'living_street'):
                mat = '沥青'
            elif ht in ('tertiary', 'secondary', 'primary'):
                mat = '沥青'
            else:
                mat = '铺装_步道'
            target = mb_in
        else:
            z = 0.030 if not is_path else 0.036
            mat = '铺装_步道' if is_path else '沥青_校外'
            target = mb_out
        if r.get('bridge'):
            z += 0.2
        for q in ribbon(line, w, z):
            target.face(q, mat)
        if inside and w >= 4.0 and not is_path:
            # sidewalks
            for sgn in (1, -1):
                sl = _shift_line(line, sgn * (w / 2 + 1.05))
                for q in ribbon(sl, 1.9, z - 0.004):
                    mb_in.face(q, '铺装_步道')
            # curbs
            for sgn in (1, -1):
                sl = _shift_line(line, sgn * (w / 2 + 0.11))
                for q in ribbon(sl, 0.22, z + 0.012):
                    mb_curb.face(q, '路缘石')
            if w >= 8:
                _dashes(mb_mark, line, 7.0, 3.0, 0.14, z + 0.015, '标线_白')
        elif inside and is_path == False:
            for sgn in (1, -1):
                sl = _shift_line(line, sgn * (w / 2 + 0.11))
                for q in ribbon(sl, 0.20, z + 0.010):
                    mb_curb.face(q, '路缘石')
    objs = []
    if mb_in.f:
        objs.append(mb_in.to_object('道路_校内道路_人行道', coll, {'说明': 'OSM highway · 校内 78 段；含沥青道、人行步道、路缘石'}))
    if mb_out.f:
        objs.append(mb_out.to_object('道路_校外城市路网', coll, {'说明': 'OSM highway · 周边城市路网（低模）'}))
    if mb_curb.f:
        objs.append(mb_curb.to_object('道路_校内路缘石', coll, {'说明': '道路两侧路缘石'}))
    if mb_mark.f:
        objs.append(mb_mark.to_object('道路_校内车道标线', coll, {'说明': '主路中心虚线'}))
    return objs


# ============================================================================ context blocks
def build_context(data, coll):
    mb = MB()
    mats = ['校外_墙', '校外_墙2', '校外_墙3']
    for b in data['context_buildings']:
        foot = ensure_ccw(b['footprint'])
        if abs(sarea(foot)) < 12:
            continue
        h = min(36.0, float(b.get('height', 12.0)))
        mb.prism(foot, 0.0, h, mats[b['id'] % 3], top_mat='校外_屋顶')
    if not mb.f:
        return []
    return [mb.to_object('周边街区_448栋校外建筑_低模', coll, {'说明': 'OSM 校园边界外建筑 · 简化棱柱体量 · 氛围背景'})]


# ============================================================================ trees
def _make_tree_mesh(species):
    """Return a Mesh datablock for a tree prototype (meters)."""
    verts = []; faces = []; fm = []; smooth = []
    mats = []

    def mat_idx(mn):
        if mn not in mats: mats.append(mn)
        return mats.index(mn)

    def add_ring(center, r, n=9):
        i0 = len(verts)
        for i in range(n):
            a = 2 * math.pi * i / n
            verts.append((center[0] + r * math.cos(a), center[1] + r * math.sin(a), center[2]))
        return i0

    def add_tube(p0, p1, r0, r1, mat, n=8):
        ax = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        L = math.sqrt(sum(c * c for c in ax)) or 1e-6
        ax = tuple(c / L for c in ax)
        # build orthonormal basis
        up = (0, 0, 1) if abs(ax[2]) < 0.9 else (1, 0, 0)
        ux = (ax[1] * up[2] - ax[2] * up[1], ax[2] * up[0] - ax[0] * up[2], ax[0] * up[1] - ax[1] * up[0])
        ul = math.sqrt(sum(c * c for c in ux)) or 1e-6
        ux = tuple(c / ul for c in ux)
        vx = (ax[1] * ux[2] - ax[2] * ux[1], ax[2] * ux[0] - ax[0] * ux[2], ax[0] * ux[1] - ax[1] * ux[0])
        i0 = len(verts); i1 = i0 + n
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

    rnd = random.Random(hash(species) & 0xffff)
    if species == '法桐':
        add_tube((0, 0, 0), (0.15, 0.1, 5.0), 0.29, 0.17, '树干')
        for i in range(5):
            a = i * 1.25 + 0.3
            add_tube((0.1, 0.08, 4.2), (2.6 * math.cos(a), 2.6 * math.sin(a), 8.6), 0.125, 0.05, '树干', 7)
        blobs = [(0, 0, 10.6, 4.5, 4.4, 3.1, '树叶_法桐_浅'),
                 (-3.0, -1.5, 9.5, 3.1, 3.0, 2.4, '树叶_法桐'),
                 (3.0, 0.9, 9.8, 3.2, 3.2, 2.4, '树叶_法桐'),
                 (0.5, 3.1, 9.4, 2.9, 2.9, 2.3, '树叶_法桐_浅'),
                 (-0.8, -3.1, 9.2, 2.9, 2.9, 2.3, '树叶_法桐'),
                 (0.6, 0.4, 12.3, 2.9, 2.9, 2.1, '树叶_法桐_浅'),
                 (-1.8, 1.7, 11.4, 2.4, 2.4, 1.9, '树叶_法桐'),
                 (2.1, -1.7, 11.2, 2.2, 2.2, 1.8, '树叶_法桐_浅')]
    elif species == '国槐':
        add_tube((0, 0, 0), (0.1, 0.05, 4.1), 0.36, 0.24, '树干')
        for i in range(4):
            a = i * 1.57 + 0.5
            add_tube((0.05, 0.05, 3.4), (2.1 * math.cos(a), 2.1 * math.sin(a), 7.0), 0.17, 0.07, '树干', 7)
        blobs = [(0, 0, 8.3, 3.75, 3.7, 3.0, '树叶_国槐'),
                 (-2.3, -1.2, 7.4, 2.6, 2.6, 2.2, '树叶_国槐'),
                 (2.4, 0.7, 7.6, 2.7, 2.7, 2.2, '树叶_国槐'),
                 (0.4, 2.4, 7.4, 2.5, 2.5, 2.0, '树叶_国槐'),
                 (-0.6, -2.5, 7.3, 2.5, 2.5, 2.0, '树叶_国槐'),
                 (0.3, 0.2, 10.2, 2.6, 2.5, 2.0, '树叶_国槐')]
    elif species == '晚樱':
        add_tube((0, 0, 0), (0.15, 0.08, 2.5), 0.24, 0.15, '树干')
        for i in range(3):
            a = i * 2.1 + 0.4
            add_tube((0.1, 0.05, 2.1), (1.6 * math.cos(a), 1.6 * math.sin(a), 4.3), 0.12, 0.05, '树干', 6)
        blobs = [(0.0, 0.0, 4.6, 2.4, 2.4, 1.9, '树叶_晚樱'),
                 (-1.7, -0.8, 4.1, 1.7, 1.7, 1.4, '树叶_晚樱_浅'),
                 (1.7, 0.7, 4.2, 1.7, 1.7, 1.4, '树叶_晚樱'),
                 (0.3, 1.8, 4.0, 1.5, 1.5, 1.2, '树叶_晚樱_浅'),
                 (-0.3, -1.9, 3.9, 1.5, 1.5, 1.2, '树叶_晚樱'),
                 (0.2, 0.1, 5.9, 1.6, 1.6, 1.2, '树叶_晚樱_浅')]
    else:  # 银杏
        add_tube((0, 0, 0), (0.05, 0.0, 3.6), 0.28, 0.18, '树干')
        blobs = [(0, 0, 4.7, 1.7, 1.7, 1.5, '树叶_银杏_绿'),
                 (0.2, 0.1, 6.2, 2.1, 2.1, 2.0, '树叶_银杏'),
                 (-0.1, -0.1, 8.0, 1.95, 1.95, 1.8, '树叶_银杏'),
                 (0.1, 0.2, 9.6, 1.5, 1.5, 1.5, '树叶_银杏'),
                 (0.0, 0.0, 11.0, 0.95, 0.95, 1.1, '树叶_银杏'),
                 (1.0, 0.5, 7.1, 1.1, 1.1, 1.2, '树叶_银杏_绿')]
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


def _make_instancer(species, pts, proto_coll, coll):
    """pts: list of (x,y,scale,rot). Build vertex-only instancer + geometry nodes."""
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


def _conflict(x, y, b_fps, margins=1.3):
    for fp in b_fps:
        if pip(x, y, fp):
            return True
        if clearance(x, y, fp) < margins:
            return True
    return False


def build_trees(data, coll_trees, coll_proto, blocked_fps):
    """Collect tree positions then instance 3 species via Geometry Nodes."""
    rnd = random.Random(20261216)
    trees = {'法桐': [], '国槐': [], '银杏': [], '晚樱': []}
    water_fps = [ensure_ccw(w['footprint']) for w in data['water']]
    b_fps = [ensure_ccw(b['footprint']) for b in data['buildings'] if b['category'] not in ('gym', 'sports_hall')] + list(blocked_fps)
    plaza_fps = [ensure_ccw(p['footprint']) for p in data['plazas']]
    pitch_fps = [ensure_ccw(p['footprint']) for p in data['pitches'] if p['id'] != 162818102]
    green_fps = [ensure_ccw(g['footprint']) for g in data['greens']]

    def ok(x, y, mg=1.4, allow_plaza=False):
        if _conflict(x, y, b_fps, mg):
            return False
        for w in water_fps:
            if pip(x, y, w) or clearance(x, y, w) < 1.1:
                return False
        if not allow_plaza:
            for p in plaza_fps:
                if pip(x, y, p):
                    return False
        for p in pitch_fps:
            if pip(x, y, p):
                return False
        return True

    # --- forest / grove trees
    for g in data['greens']:
        if g['kind'] != 'forest' or not g['inside'] or g['area'] < 300:
            continue
        poly = ensure_ccw(g['footprint'])
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        step = 5.4 if g['id'] == 39631957 else 6.4
        y = min(ys) + step * 0.5
        while y < max(ys):
            x = min(xs) + step * 0.5
            while x < max(xs):
                px = x + rnd.uniform(-1.5, 1.5); py = y + rnd.uniform(-1.5, 1.5)
                if pip(px, py, poly) and ok(px, py, 1.5):
                    if g['id'] == 39631957 and (abs(px + 128) < 2.2 or abs(py + 201.0) < 2.2 or math.hypot(px + 128, py + 201) < 6.5):
                        x += step
                        continue
                    if g['id'] == 39631957:
                        sp = '法桐' if rnd.random() < 0.9 else '国槐'
                        sc = rnd.uniform(1.12, 1.48)
                    else:
                        sp = ('法桐', '国槐', '银杏')[rnd.randrange(3)]
                        sc = rnd.uniform(0.82, 1.18)
                    trees[sp].append((px, py, sc, rnd.uniform(0, 6.28)))
                x += step
            y += step

    # --- avenue trees along campus roads
    avenue = []
    for r in data['roads']:
        if not r.get('inside') or r['highway'] in ('steps', 'cycleway', 'track', 'construction'):
            continue
        if r['name']:  # named arteries first, 法桐
            step = 11.5
        else:
            step = 15.0
        line = r['line']; w = min(r['width'], 8.0)
        if len(line) < 2:
            continue
        total = sum(math.hypot(line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1]) for i in range(len(line) - 1))
        if total < 14:
            continue
        for side in (1, -1):
            off = side * (w / 2 + (2.0 if r['name'] else 1.5))
            for (x, y, dx, dy) in resample(line, step, off, 4.0, total - 3.0):
                px = x + rnd.uniform(-0.5, 0.5); py = y + rnd.uniform(-0.5, 0.5)
                if not ok(px, py, 1.5):
                    continue
                if r['name'] in ('立德大道', '成德大道', '厚德大道', '明德大道', '宏德大道'):
                    sp = '法桐'
                elif r['name']:
                    sp = '法桐' if rnd.random() < 0.55 else ('国槐' if rnd.random() < 0.6 else '银杏')
                else:
                    sp = ('国槐', '法桐', '银杏')[rnd.randrange(3)]
                avenue.append((px, py, rnd.uniform(0.82, 1.12), rnd.uniform(0, 6.28), sp))
    rnd.shuffle(avenue)
    avenue = avenue[:460]
    for (x, y, sc, ro, sp) in avenue:
        trees[sp].append((x, y, sc, ro))

    # --- park / garden trees
    for g in data['greens']:
        if g['kind'] != 'park' or not g['inside'] or g['area'] < 300:
            continue
        if any(p['id'] == g['id'] or (p['centroid'] and abs(p['centroid'][0] - g['centroid'][0]) < 3 and abs(p['centroid'][1] - g['centroid'][1]) < 3) for p in data['plazas']):
            continue
        poly = ensure_ccw(g['footprint'])
        xs = [p[0] for p in poly]; ys = [p[1] for p in poly]
        step = 11.0
        y = min(ys) + step * 0.5
        while y < max(ys):
            x = min(xs) + step * 0.5
            while x < max(xs):
                px = x + rnd.uniform(-2.5, 2.5); py = y + rnd.uniform(-2.5, 2.5)
                if pip(px, py, poly) and ok(px, py, 1.6):
                    sp = ('国槐', '银杏', '法桐')[rnd.randrange(3)]
                    trees[sp].append((px, py, rnd.uniform(0.85, 1.15), rnd.uniform(0, 6.28)))
                x += step
            y += step

    # --- Dacheng square flanks (tree rows)
    for xx in (-45.0, 2.0):
        yy = -435.0
        while yy < -300.0:
            px = xx + rnd.uniform(-0.5, 0.5); py = yy + rnd.uniform(-0.5, 0.5)
            if ok(px, py, 1.6, allow_plaza=True) and not _in_any(px, py, water_fps, 2.0):
                # keep clear of sculpture/monolith/flag platform
                if not (abs(px + 57) < 5 and abs(py + 428) < 3) and math.hypot(px + 20.4, py + 322.2) > 11.5:
                    trees['法桐'].append((px, py, rnd.uniform(1.0, 1.3), rnd.uniform(0, 6.28)))
            yy += 12.5
    # --- Jixia square edge trees
    for xx in (-252.5, -215.5):
        for yy in (112.0, 128.0, 262.0, 273.0):
            px = xx + rnd.uniform(-1.0, 1.0); py = yy + rnd.uniform(-1.0, 1.0)
            if ok(px, py, 1.5, allow_plaza=True) and clearance(px, py, ensure_ccw([p for p in data['plazas'] if p['id'] == 160843568][0]['footprint'])) < 4.0:
                trees['国槐'].append((px, py, rnd.uniform(0.9, 1.15), rnd.uniform(0, 6.28)))
    # --- Shaw front lawn trees + pond
    for (px, py) in ((92, -127), (150, -130), (163, -122), (207, -123), (250, -112), (100, -128)):
        if ok(px, py, 1.2, allow_plaza=True):
            trees['银杏'] .append((px, py, rnd.uniform(0.8, 1.05), rnd.uniform(0, 6.28)))
    # --- a restrained handful of late cherries (pink accents near the library / Shaw lawn)
    existing = [(q[0], q[1]) for sp in ('法桐', '国槐', '银杏') for q in trees[sp]]
    for (px, py) in ((12, -412), (22, -426), (10, -382), (-86, -394), (-82, -366), (40, -330), (30, -436),
                     (88, -140), (165, -125), (192, -99), (212, -94), (55, -75), (-90, -245), (-100, -262),
                     (-142, -142), (-110, -142), (30, 84), (52, 96), (-206, 112), (-264, 262)):
        if ok(px, py, 1.2, allow_plaza=True) and all(math.hypot(px - ex, py - ey) > 5.5 for ex, ey in existing):
            trees['晚樱'].append((px, py, rnd.uniform(0.85, 1.1), rnd.uniform(0, 6.28)))
    # --- OSM tree nodes (none in this snapshot) kept for completeness
    for t in data.get('trees_osm', []):
        if ok(t['x'], t['y'], 1.3, allow_plaza=False):
            trees['国槐'].append((t['x'], t['y'], 0.95, rnd.uniform(0, 6.28)))

    # --- prototypes (one child collection per species so each instancer only sees its own tree)
    sub = {}
    for sp in ('法桐', '国槐', '银杏', '晚樱'):
        me = _make_tree_mesh(sp)
        po = bpy.data.objects.new('原型_' + sp, me)
        csp = bpy.data.collections.new('原型_' + sp)
        coll_proto.children.link(csp)
        csp.objects.link(po)
        sub[sp] = csp

    counts = {}
    for sp in trees:
        pts = trees[sp]
        if not pts:
            continue
        _make_instancer(sp, pts, sub[sp], coll_trees)
        counts[sp] = len(pts)
    print('TREES', counts, 'total', sum(counts.values()))
    return counts


def _in_any(x, y, fps, margin=0.0):
    for fp in fps:
        if pip(x, y, fp) or clearance(x, y, fp) < margin:
            return True
    return False


# ============================================================================ furniture
def build_furniture(data, coll):
    rnd = random.Random(77)
    # --- street lamps
    mb = MB()
    n = 0
    for r in data['roads']:
        if not r.get('inside') or r['highway'] in ('footway', 'path', 'steps', 'cycleway', 'pedestrian'):
            continue
        if r['width'] < 4.2:
            continue
        line = r['line']
        total = sum(math.hypot(line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1]) for i in range(len(line) - 1))
        if total < 22:
            continue
        for (x, y, dx, dy) in resample(line, 30.0, r['width'] / 2 + 0.7, 10.0, total - 6.0):
            if not _inside_any_building(x, y, data['buildings'], 0.9):
                # pole
                mb.box(x, y, 0.0, 0.16, 0.16, 6.4, '金属_灰', 0.0, '金属_灰')
                mb.box(x, y, 0.0, 0.34, 0.34, 0.28, '石材_浅灰', 0.0, '石材_浅灰')
                # arm toward the road centre
                nx, ny = -dx, -dy
                ax = x + nx * 0.9; ay = y + ny * 0.9
                mb.face([(x - 0.07, y - 0.07, 6.25), (ax - 0.07, ay - 0.07, 6.25), (ax - 0.07, ay - 0.07, 6.42), (x - 0.07, y - 0.07, 6.42)], '金属_灰')
                mb.face([(x + 0.07, y + 0.07, 6.25), (x + 0.07, y + 0.07, 6.42), (ax + 0.07, ay + 0.07, 6.42), (ax + 0.07, ay + 0.07, 6.25)], '金属_灰')
                mb.box(ax, ay, 6.12, 0.72, 0.32, 0.16, '金属_灰', 0.0, '金属_灰')
                mb.face([(ax - 0.26, ay - 0.10, 6.11), (ax + 0.26, ay - 0.10, 6.11), (ax + 0.26, ay + 0.10, 6.11), (ax - 0.26, ay + 0.10, 6.11)], '灯_暖')
                n += 1
                if n >= 90:
                    break
        if n >= 90:
            break
    objs = []
    if mb.f:
        objs.append(mb.to_object('设施_校内路灯_发光灯头', coll, {'说明': '校内主路人行道 LED 路灯（约90盏）'}))
    # --- bike racks near dorm areas
    mb = MB()
    for (bx, by, ang) in ((-250, 30, 0.0), (-232, 60, 0.0), (-290, 120, 1.57), (-170, 80, 0.0), (250, 60, 0.0), (-180, -8, 0.0)):
        for k in range(6):
            x = bx + k * 0.8
            for s in range(2):
                mb.box(x, by + s * 0.55, 0.0, 0.06, 0.06, 0.8, '金属_灰', 0.0, '金属_灰')
            mb.box(x, by + 0.28, 0.78, 0.06, 0.62, 0.06, '金属_灰', 0.0, '金属_灰')
    if mb.f:
        objs.append(mb.to_object('设施_自行车停车架', coll, {'说明': '宿舍区与教学楼旁自行车架'}))
    # --- guide board at the south gate
    mb = MB()
    gx, gy = -37.0, -457.0
    mb.box(gx, gy, 0.0, 0.30, 0.30, 2.5, '金属_灰', 0.0, '金属_灰')
    mb.box(gx + 1.3, gy, 0.0, 0.30, 0.30, 2.5, '金属_灰', 0.0, '金属_灰')
    mb.box(gx + 0.65, gy, 1.25, 3.4, 0.22, 1.35, '深灰合金', 0.0, '深灰合金')
    mb.box(gx + 0.65, gy - 0.12, 2.28, 3.2, 0.03, 0.22, '山大红', 0.0, '山大红')
    add_text('山东大学 · 中心校区', 0.28, (gx + 0.65, gy - 0.15, 2.38), '铜_金', coll, name='设施_南门导览牌_标题', font='song', extrude=0.02, resolution=2)
    add_text('JINAN CENTRAL CAMPUS', 0.17, (gx + 0.65, gy - 0.15, 2.05), '石材_白', coll, name='设施_南门导览牌_英文', font='hiragino', extrude=0.01, resolution=1)
    for k in range(4):
        mb.box(gx - 0.35, gy - 0.115, 1.55 - k * 0.22, 1.0 + (k % 2) * 0.5, 0.015, 0.07, '石材_白', 0.0, '石材_白')
        mb.box(gx + 1.25, gy - 0.115, 1.55 - k * 0.22, 0.85, 0.015, 0.07, '石材_白', 0.0, '石材_白')
    if mb.f:
        objs.append(mb.to_object('设施_南门导览牌', coll, {'说明': '南门内导览标识牌（中英文）'}))
    return objs


def _inside_any_building(x, y, buildings, margin=0.5):
    for b in buildings:
        fp = b['footprint']
        if pip(x, y, fp) or clearance(x, y, fp) < margin:
            return True
    return False


# ============================================================================ collision
def build_collision(data, coll):
    """One merged height-field mesh: ground z=0 + every building prism + water z=4."""
    mb = MB()
    S = 700.0
    mb.face([(-S, -S, 0), (S, -S, 0), (S, S, 0)], 'col')  # placeholder; materials fixed below
    mb.face([(-S, -S, 0), (S, S, 0), (-S, S, 0)], 'col')
    for b in data['buildings']:
        foot = ensure_ccw(b['footprint'])
        h = float(b['height'])
        # side walls + top (the top is triangulated with concavity handled)
        mb.prism(foot, 0.0, h, 'col', top_mat='col')
    for w in data['water']:
        if w.get('inside'):
            mb.prism(ensure_ccw(w['footprint']), 0.0, 4.0, 'col', top_mat='col')
    ob = mb.to_object('COL_Collision', coll, {'说明': '统一漫游高度场：地面 z=0；95 栋建筑真实 footprint 棱柱（高=屋顶）；水面 z=4 阻挡；主校门柱廊不入碰撞以保通行'})
    ob.data.materials.clear()
    m = bpy.data.materials.new('COL_碰撞体')
    m.use_nodes = True
    ob.data.materials.append(m)
    ob.hide_render = True
    ob.hide_viewport = True
    coll.hide_render = True
    return ob
