#!/usr/bin/env python3
"""Preprocess merged OSM data for Jinan · Shandong University Central Campus.

Input : data/raw/boundary_way.json, data/raw/overpass_campus.json
Output: data/campus_data.json  (projected local metres, +X east, +Y north)

Data © OpenStreetMap contributors · ODbL 1.0
"""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, '..', 'data')
RAW = os.path.join(DATA, 'raw')

# features whose centroid lies within this many metres of the boundary count as campus
CAMPUS_BUFFER = 12.0


# ----------------------------------------------------------------------------- geometry
def poly_signed_area(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))


def point_in_poly(x, y, poly):
    c = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]; x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def dist_point_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_point_poly(x, y, poly):
    if point_in_poly(x, y, poly):
        return 0.0
    return min(dist_point_seg(x, y, poly[i][0], poly[i][1], poly[(i + 1) % len(poly)][0], poly[(i + 1) % len(poly)][1])
               for i in range(len(poly)))


def closed(poly):
    if len(poly) > 2 and abs(poly[0][0] - poly[-1][0]) < 1e-6 and abs(poly[0][1] - poly[-1][1]) < 1e-6:
        poly = poly[:-1]
    return poly


def clean_ring(poly, tol=0.03):
    poly = closed(poly)
    out = []
    for p in poly:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > tol:
            out.append(p)
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < tol:
        out.pop()
    # drop collinear points
    if len(out) > 3:
        keep = []
        n = len(out)
        for i in range(n):
            a = out[(i - 1) % n]; b = out[i]; c = out[(i + 1) % n]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if abs(cross) > 0.02:
                keep.append(b)
        if len(keep) >= 3:
            out = keep
    if len(out) > 2 and poly_signed_area(out) < 0:
        out.reverse()
    return out


class Proj:
    def __init__(self, lon0, lat0):
        self.lon0 = lon0; self.lat0 = lat0
        self.kx = 111320.0 * math.cos(math.radians(lat0))
        self.ky = 110540.0

    def __call__(self, lon, lat):
        return (round((lon - self.lon0) * self.kx, 2), round((lat - self.lat0) * self.ky, 2))


# ----------------------------------------------------------------------------- classification
LEVEL_DEFAULT = {
    'academic': (5, 3.9), 'research': (5, 3.9), 'dorm': (6, 3.25), 'dining': (3, 4.5),
    'library': (5, 4.6), 'sports': (1, 22.0), 'culture': (3, 5.0), 'admin': (5, 3.9),
    'service': (2, 3.6), 'other': (3, 3.8),
}

ZHIXIN_IDS = {1551438608, 1551438609, 1551438610, 1551438611, 1551438612, 1551438613}
ZHIXIN_BRIDGES = {1551438603, 1551438604, 1551438605, 1551438606, 1551438607}
LIBRARY_IDS = {1551438619, 1551438615, 1551438616, 1551438617, 1551438618}


def classify(name, btype, area, osm_id):
    if osm_id in ZHIXIN_IDS:
        return 'zhixin'
    if osm_id in LIBRARY_IDS:
        return 'library'
    if '邵逸夫科学馆' in name:
        return 'shao'
    if '山东大学食堂' in name or '食堂' in name:
        return 'dining'
    if '风雨操场' in name:
        return 'sports_hall'
    if '体育馆' in name:
        return 'gym'
    if '科学会堂' in name:
        return 'culture'
    if '公寓' in name or '宿舍' in name or btype in ('apartments', 'dormitory'):
        return 'dorm'
    if '留学生' in name or '国际教育学院' in name:
        return 'dorm'
    if any(k in name for k in ('换热站', '储煤场', '金谛园', '工人住宅区', '出版社仓库', '出行服务中心')):
        return 'service'
    if '办公楼' in name:
        return 'admin'
    if '图书馆' in name:
        return 'library'
    if name in ('理综楼', '文史楼', '数学楼', '公教楼(董明珠楼)', '化学楼', '经管楼', '生物楼',
                '环境工程学院', '信息科学与工程学院', '山东大学信息科学与工程学院',
                '山东大学光电材料与器件研究所', '晶体所', '实验中心', '院士楼', '外国专家楼',
                '新一代半导体研发中心', '国家重点晶体实验室', '后勤办公楼', '金谛园'):
        return 'research' if ('研究所' in name or '晶体' in name or '研发' in name or '实验' in name or '院士' in name) else 'academic'
    for kw in ('实验', '研究所', '研发', '实验室', '晶体', '科学'):
        if kw in name:
            return 'research'
    if '办公楼' in name or '办公' in name:
        return 'admin'
    if btype in ('university', 'college', 'school', 'kindergarten'):
        return 'academic'
    if btype in ('office', 'public', 'government'):
        return 'admin'
    if btype in ('commercial', 'retail', 'supermarket'):
        return 'service'
    if btype in ('hospital',):
        return 'service'
    if area > 600:
        return 'academic' if area < 4500 else 'research'
    if area < 90:
        return 'service'
    return 'service' if area < 300 else 'academic'


# Category label in Chinese + facade style
CAT_LABEL = {
    'zhixin': '地标 · 知新楼', 'library': '地标 · 图书馆', 'shao': '地标 · 邵逸夫科学馆',
    'gym': '地标 · 体育馆', 'sports_hall': '文体 · 风雨操场', 'dining': '生活 · 食堂',
    'dorm': '生活 · 学生公寓', 'culture': '文化 · 礼堂', 'research': '教学科研 · 实验楼',
    'academic': '教学科研 · 教学楼', 'admin': '行政 · 办公楼', 'service': '校园服务',
    'other': '其他', 'context': '校外周边',
}

# per-id level fixes (OSM building:levels is sparse; these are documented estimates)
LEVEL_OVERRIDE = {
    162814943: (5, 'OSM building:levels=5'),
    446463663: (4, 'OSM building:levels=4'),
    162818102: (3, '估算 · 大跨体育馆'),
    160843566: (1, 'OSM building:levels=1 (estimated roof height)'),
    162817946: (3, '估算 · 礼堂'),
    1551438583: (4, '估算'),
}
HEIGHT_OVERRIDE = {
    162818102: 27.5, 160843566: 16.5, 162817946: 15.5,
}
NAME_EN = {
    '山东大学图书馆': 'SDU Library (Wenli Library)',
    '山东大学体育馆': 'SDU Gymnasium',
    '邵逸夫科学馆': 'Run Run Shaw Science Building',
    '山东大学食堂': 'SDU Canteen',
    '科学会堂': 'Science Hall',
    '知新楼A区': 'Zhixin Building A', '知新楼B区': 'Zhixin Building B', '知新楼C区': 'Zhixin Building C',
}


def main():
    boundary = json.load(open(os.path.join(RAW, 'boundary_way.json')))['elements'][0]['geometry']
    lons = [p['lon'] for p in boundary]; lats = [p['lat'] for p in boundary]
    lon0 = (min(lons) + max(lons)) / 2.0; lat0 = (min(lats) + max(lats)) / 2.0
    P = Proj(lon0, lat0)
    bpoly = [P(p['lon'], p['lat']) for p in boundary]
    bpoly = closed(bpoly)

    src = json.load(open(os.path.join(RAW, 'overpass_campus.json')))
    els = src['elements']
    ways = {e['id']: e for e in els if e['type'] == 'way'}
    way_tags = {e['id']: e.get('tags', {}) for e in els if e['type'] == 'way'}

    def proj_geom(geom):
        return [P(p['lon'], p['lat']) for p in geom if p]

    def geom_centroid(pts):
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))

    def in_campus_soft(pts, buffer=CAMPUS_BUFFER):
        c = geom_centroid(pts)
        return point_in_poly(c[0], c[1], bpoly) or dist_point_poly(c[0], c[1], bpoly) <= buffer

    # ----------------------------------------------------------------- buildings
    raw_buildings = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'way' and 'building' in t:
            pts = clean_ring(proj_geom(e.get('geometry', [])))
            if len(pts) < 3: continue
            raw_buildings.append({'id': e['id'], 'tags': t, 'pts': pts})
        elif e['type'] == 'relation' and 'building' in t:
            # assemble outer rings from member ways (already include geometry)
            outers = [m for m in e.get('members', []) if m['role'] in ('outer', '') and m['type'] == 'way' and m.get('geometry')]
            # simple stitching by endpoints
            segs = [proj_geom(m['geometry']) for m in outers]
            rings = []
            while segs:
                cur = segs.pop(0)
                changed = True
                while changed and (len(cur) < 3 or math.hypot(cur[0][0] - cur[-1][0], cur[0][1] - cur[-1][1]) > 0.05):
                    changed = False
                    for i, s in enumerate(segs):
                        if math.hypot(cur[-1][0] - s[0][0], cur[-1][1] - s[0][1]) < 0.1:
                            cur += s[1:]; segs.pop(i); changed = True; break
                        if math.hypot(cur[-1][0] - s[-1][0], cur[-1][1] - s[-1][1]) < 0.1:
                            cur += list(reversed(s))[1:]; segs.pop(i); changed = True; break
                rings.append(clean_ring(cur))
            for ring in rings:
                if len(ring) >= 3 and abs(poly_signed_area(ring)) > 15:
                    raw_buildings.append({'id': e['id'], 'tags': t, 'pts': ring})

    buildings = []; context_buildings = []; bridges = []
    for rb in raw_buildings:
        t = rb['tags']; pts = rb['pts']; area = abs(poly_signed_area(pts))
        if area < 8:  # tiny sheds / gatehouses
            tier = 'tiny'
        cx, cy = geom_centroid(pts)
        inside = point_in_poly(cx, cy, bpoly)
        name = t.get('name', '') or ''
        btype = t.get('building', 'yes')
        if rb['id'] in ZHIXIN_BRIDGES or btype == 'bridge':
            bridges.append({'id': rb['id'], 'name': name, 'footprint': pts, 'levels': t.get('building:levels')})
            continue
        rec = {'id': rb['id'], 'name': name, 'name_en': NAME_EN.get(name, ''),
               'building': btype, 'footprint': pts, 'area': round(area, 1),
               'centroid': [round(cx, 1), round(cy, 1)], 'inside': inside}
        rec['tags'] = {k: v for k, v in t.items() if k in ('building', 'name', 'building:levels', 'height', 'amenity', 'operator', 'layer')}
        if inside:
            cat = classify(name, btype, area, rb['id'])
            rec['category'] = cat
            lv = t.get('building:levels')
            lv = int(float(lv)) if lv and str(lv).replace('.', '', 1).isdigit() else None
            lsrc = 'OSM building:levels' if lv else '估算'
            if rb['id'] in LEVEL_OVERRIDE:
                lv = LEVEL_OVERRIDE[rb['id']][0]; lsrc = LEVEL_OVERRIDE[rb['id']][1]
            if lv is None:
                if cat in ('gym', 'sports_hall'):
                    lv = 1
                elif cat == 'dining':
                    lv = 3 if area < 1500 else 4
                elif cat == 'culture':
                    lv = 3
                elif cat == 'dorm':
                    lv = 6
                elif cat == 'research':
                    lv = 5 if area > 500 else 3
                elif cat == 'academic':
                    lv = 5 if area > 800 else 4
                elif cat == 'service':
                    lv = 1 if area < 90 else (2 if area < 260 else 3)
                else:
                    lv = 4
            rec['levels'] = int(lv); rec['levels_source'] = lsrc
            # heights
            if rb['id'] in HEIGHT_OVERRIDE:
                h = HEIGHT_OVERRIDE[rb['id']]; hsrc = '估算 · 大跨空间'
            elif rb['id'] in ZHIXIN_IDS:
                h = {1551438608: 21.5, 1551438609: 139.1, 1551438610: 24.6,
                     1551438611: 52.5, 1551438613: 52.5, 1551438612: 35.0}[rb['id']]
                hsrc = '公开资料 · 知新楼A座27层+30m钟塔总高139.1m'
            elif rb['id'] == 1551438619:
                h = 25.5; hsrc = '估算 · 5层'
            elif cat == 'library':
                h = 19.0; hsrc = '估算 · 4层'
            elif cat == 'shao':
                h = 20.5; hsrc = '估算 · 5层'
            elif cat == 'dorm':
                h = lv * 3.25 + 1.0; hsrc = '估算 · 层高3.25m'
            elif cat == 'dining':
                h = lv * 4.4 + 1.6; hsrc = '估算'
            elif cat == 'sports_hall':
                h = 16.5; hsrc = '估算 · 大跨'
            elif cat == 'gym':
                h = 27.5; hsrc = '估算 · 大跨'
            elif cat == 'culture':
                h = 15.5; hsrc = '估算'
            else:
                h = lv * (3.9 if cat in ('academic', 'research', 'admin') else 3.6) + (1.0 if lv > 1 else 0.8)
                hsrc = '估算 · 层数×层高'
            hgt = t.get('height')
            if hgt and cat not in ('zhixin', 'gym', 'sports_hall'):
                try:
                    h = float(str(hgt).replace('m', '').strip()) ; hsrc = 'OSM height'
                except Exception:
                    pass
            rec['height'] = round(h, 1); rec['height_source'] = hsrc
            rec['floor_h'] = round(max(2.8, (h - 1.2) / max(1, lv)), 2)
            rec['label'] = CAT_LABEL.get(cat, cat)
            buildings.append(rec)
        else:
            hc = min(32.0, 7.0 + (t.get('building:levels') and int(float(t.get('building:levels'))) or 3) * 3.2)
            rec['height'] = round(hc, 1)
            rec['category'] = 'context'
            context_buildings.append(rec)

    buildings.sort(key=lambda b: (-b['area']))
    context_buildings.sort(key=lambda b: -b['area'])

    # ----------------------------------------------------------------- areas / landuse
    def collect_polys(keys, min_area=20):
        out = []
        for e in els:
            t = e.get('tags', {})
            if e['type'] != 'way' or not any(k in t for k in keys):
                continue
            pts = clean_ring(proj_geom(e.get('geometry', [])))
            if len(pts) < 3: continue
            a = abs(poly_signed_area(pts))
            if a < min_area: continue
            cx, cy = geom_centroid(pts)
            d = dist_point_poly(cx, cy, bpoly)
            if d > 260: continue
            out.append({'id': e['id'], 'tags': {k: t[k] for k in t if k not in ('note', 'source')},
                        'footprint': pts, 'area': round(a, 1), 'centroid': [round(cx, 1), round(cy, 1)],
                        'inside': point_in_poly(cx, cy, bpoly), 'dist': round(d, 1)})
        return out

    water = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'way' and ('natural' in t and t['natural'] == 'water' or 'water' in t or 'waterway' in t or t.get('landuse') == 'reservoir'):
            pts = clean_ring(proj_geom(e.get('geometry', [])))
            if len(pts) < 3: continue
            a = abs(poly_signed_area(pts))
            if a < 30: continue
            cx, cy = geom_centroid(pts)
            if dist_point_poly(cx, cy, bpoly) > 260: continue
            water.append({'id': e['id'], 'kind': 'poly', 'tags': t, 'footprint': pts, 'area': round(a, 1),
                          'inside': point_in_poly(cx, cy, bpoly)})
    waterway_lines = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'way' and 'waterway' in t and 'geometry' in e:
            pts = [P(p['lon'], p['lat']) for p in e['geometry']]
            if len(pts) < 2: continue
            cx, cy = geom_centroid(pts)
            if dist_point_poly(cx, cy, bpoly) <= 250:
                waterway_lines.append({'id': e['id'], 'waterway': t['waterway'], 'name': t.get('name', ''),
                                       'line': pts, 'inside': point_in_poly(cx, cy, bpoly)})

    greens = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] != 'way': continue
        lu = t.get('landuse'); nat = t.get('natural'); le = t.get('leisure')
        if not (lu in ('grass', 'forest', 'meadow', 'village_green', 'recreation_ground', 'orchard') or
                nat in ('wood', 'grassland', 'scrub') or le in ('garden', 'park', 'nature_reserve')):
            continue
        pts = clean_ring(proj_geom(e.get('geometry', [])))
        if len(pts) < 3: continue
        a = abs(poly_signed_area(pts))
        if a < 30: continue
        cx, cy = geom_centroid(pts)
        d = dist_point_poly(cx, cy, bpoly)
        if d > 220: continue
        inside = point_in_poly(cx, cy, bpoly)
        kind = 'forest' if (lu == 'forest' or nat == 'wood' or t.get('name') == '小树林') else (
            'park' if le in ('park', 'garden') else 'grass')
        greens.append({'id': e['id'], 'kind': kind, 'name': t.get('name', ''), 'footprint': pts,
                       'area': round(a, 1), 'centroid': [round(cx, 1), round(cy, 1)], 'inside': inside, 'dist': round(d, 1)})
    greens.sort(key=lambda g: -g['area'])

    plazas = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'way' and (t.get('place') in ('square', 'plaza') or (t.get('highway') == 'pedestrian' and t.get('area') == 'yes') or t.get('leisure') == 'park' and t.get('name')):
            pts = clean_ring(proj_geom(e.get('geometry', [])))
            if len(pts) < 3: continue
            cx, cy = geom_centroid(pts)
            if dist_point_poly(cx, cy, bpoly) > 80: continue
            plazas.append({'id': e['id'], 'name': t.get('name', ''), 'tags': t, 'footprint': pts,
                           'area': round(abs(poly_signed_area(pts)), 1), 'centroid': [round(cx, 1), round(cy, 1)],
                           'inside': point_in_poly(cx, cy, bpoly)})

    pitches = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'way' and (t.get('leisure') in ('pitch', 'track', 'stadium') or 'sport' in t):
            pts = clean_ring(proj_geom(e.get('geometry', [])))
            if len(pts) < 3: continue
            cx, cy = geom_centroid(pts)
            if dist_point_poly(cx, cy, bpoly) > 60: continue
            pitches.append({'id': e['id'], 'name': t.get('name', ''), 'sport': t.get('sport', ''),
                            'leisure': t.get('leisure', ''), 'surface': t.get('surface', ''),
                            'footprint': pts, 'area': round(abs(poly_signed_area(pts)), 1),
                            'centroid': [round(cx, 1), round(cy, 1)], 'inside': point_in_poly(cx, cy, bpoly)})
    for e in els:  # pitches mapped as nodes (fountain etc. not here)
        pass

    parking = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'way' and t.get('amenity') == 'parking':
            pts = clean_ring(proj_geom(e.get('geometry', [])))
            if len(pts) >= 3:
                cx, cy = geom_centroid(pts)
                if dist_point_poly(cx, cy, bpoly) < 30:
                    parking.append({'id': e['id'], 'name': t.get('name', ''), 'footprint': pts,
                                    'area': round(abs(poly_signed_area(pts)), 1), 'inside': point_in_poly(cx, cy, bpoly)})

    # ----------------------------------------------------------------- roads
    ROAD_W = {'motorway': 18, 'trunk': 16, 'primary': 15, 'secondary': 12, 'tertiary': 9, 'unclassified': 6,
              'residential': 6.5, 'service': 5, 'living_street': 5, 'pedestrian': 4.5, 'steps': 2.2,
              'footway': 2.2, 'path': 2.0, 'cycleway': 2.0, 'track': 3.0, 'construction': 4.0, 'bus_stop': 2.5}
    roads = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'way' and 'highway' in t and e.get('geometry'):
            pts = [P(p['lon'], p['lat']) for p in e['geometry']]
            if len(pts) < 2: continue
            cx, cy = geom_centroid(pts)
            d = dist_point_poly(cx, cy, bpoly)
            if d > 260: continue
            ht = t['highway']
            w = float(t.get('width', ROAD_W.get(ht, 3.0)) or ROAD_W.get(ht, 3.0))
            w = max(1.4, min(w, 26.0))
            roads.append({'id': e['id'], 'highway': ht, 'name': t.get('name', ''), 'width': w,
                          'line': pts, 'bridge': t.get('bridge', ''), 'tunnel': t.get('tunnel', ''),
                          'layer': t.get('layer', ''), 'surface': t.get('surface', ''),
                          'inside': point_in_poly(cx, cy, bpoly), 'dist': round(d, 1),
                          'foot': t.get('foot', ''), 'lit': t.get('lit', '')})
    roads_in = [r for r in roads if r['inside'] or r['dist'] < 14]

    # ----------------------------------------------------------------- POIs, trees, gates
    pois = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'node' and any(k in t for k in ('amenity', 'tourism', 'historic', 'man_made', 'shop', 'office', 'leisure')):
            x, y = P(e['lon'], e['lat'])
            if dist_point_poly(x, y, bpoly) > 20: continue
            kind = t.get('amenity') or t.get('tourism') or t.get('historic') or t.get('man_made') or t.get('leisure') or t.get('shop') or t.get('office')
            if kind in ('bench', 'bicycle_parking', 'waste_basket', 'street_lamp', 'atm', 'parking', 'shelter'):
                continue
            pois.append({'id': e['id'], 'x': round(x, 1), 'y': round(y, 1), 'kind': kind, 'name': t.get('name', ''),
                         'tags': {k: v for k, v in t.items() if k in ('amenity', 'tourism', 'historic', 'man_made', 'leisure', 'sport')}})
    trees_osm = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'node' and t.get('natural') == 'tree':
            x, y = P(e['lon'], e['lat'])
            if point_in_poly(x, y, bpoly):
                trees_osm.append({'x': round(x, 1), 'y': round(y, 1), 'species': t.get('species', t.get('genus', '')),
                                  'height': t.get('height', '')})
    gates = []
    for e in els:
        t = e.get('tags', {})
        if e['type'] == 'node' and ('barrier' in t or 'entrance' in t) and ('name' in t or t.get('barrier') == 'gate' or t.get('entrance') == 'main'):
            x, y = P(e['lon'], e['lat'])
            if dist_point_poly(x, y, bpoly) < 60:
                gates.append({'id': e['id'], 'name': t.get('name', ''), 'kind': t.get('barrier') or t.get('entrance'),
                              'x': round(x, 1), 'y': round(y, 1), 'inside': point_in_poly(x, y, bpoly)})

    # ----------------------------------------------------------------- output
    data = {
        'meta': {
            'campus_name': '山东大学（济南中心校区）',
            'campus_city': '济南 · 历城',
            'address': '济南市历城区山大南路27号 · 立德大道',
            'osm_boundary_way': 31734968,
            'osm_snapshot': src.get('osm3s', {}).get('timestamp_osm_base', '2026-12-16'),
            'license': '© OpenStreetMap contributors · ODbL 1.0 · https://www.openstreetmap.org/copyright',
            'projection': {'lon0': lon0, 'lat0': lat0, 'm_per_deg_lon': P.kx, 'm_per_deg_lat': P.ky,
                           'note': '+X east, +Y north, 1 BU = 1 m, z=0 ground'},
            'sources': 'OSM boundary way 31734968 + official OSM API 0.6 map tiles (cached in data/raw/osm_tiles)',
        },
        'boundary': [[round(x, 2), round(y, 2)] for x, y in bpoly],
        'buildings': buildings,
        'context_buildings': context_buildings,
        'bridges': bridges,
        'greens': greens,
        'water': water,
        'waterway_lines': waterway_lines,
        'plazas': plazas,
        'pitches': pitches,
        'parking': parking,
        'roads': roads,
        'roads_campus': roads_in,
        'pois': pois,
        'trees_osm': trees_osm,
        'gates': gates,
    }
    dst = os.path.join(DATA, 'campus_data.json')
    json.dump(data, open(dst, 'w'), ensure_ascii=False, indent=1)

    # stats for the README / report
    inside = buildings
    stats = {
        'buildings_inside': len(inside), 'buildings_context': len(context_buildings),
        'named_inside': sum(1 for b in inside if b['name']),
        'by_category': {},
        'height_estimates': sum(1 for b in inside if '估算' in b.get('height_source', '')),
        'roads_total': len(roads), 'roads_campus': len(roads_in),
        'roads_named_campus': len({r['name'] for r in roads_in if r['name']}),
        'water_polys': len(water), 'greens': len(greens), 'plazas': len(plazas),
        'pitches': len(pitches), 'pois': len(pois), 'trees_osm': len(trees_osm), 'gates': len(gates),
        'boundary_area_m2': round(abs(poly_signed_area(bpoly)), 1),
        'water_area_m2': round(sum(w['area'] for w in water), 1),
        'building_footprint_area_m2': round(sum(b['area'] for b in inside), 1),
    }
    for b in inside:
        stats['by_category'][b['category']] = stats['by_category'].get(b['category'], 0) + 1
    json.dump(stats, open(os.path.join(DATA, 'stats.json'), 'w'), ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print('\nNamed campus buildings:')
    for b in sorted(inside, key=lambda b: (-b['area'])):
        if b['name']:
            print('  ', b['id'], b['name'], b['category'], b['levels'], b['height'], b['height_source'], b['area'])
    print('\nTop unnamed:')
    for b in inside:
        if not b['name']:
            print('  ', b['id'], b['category'], b['levels'], b['height'], b['area'], b['centroid'])
    print('\nWater:')
    for w in water: print('  ', w['id'], w['area'], w['inside'], w['tags'].get('name',''), w['tags'].get('natural'), w['tags'].get('water'))
    print('\nPlazas:')
    for p in plazas: print('  ', p['id'], p['name'], p['area'], p['centroid'], p['inside'])
    print('\nPitches:')
    for p in pitches: print('  ', p['id'], p['name'], p['sport'], p['leisure'], p['area'], p['centroid'], p['inside'])
    print('\nGates:', gates)
    print('\nForests/parks:')
    for g in greens:
        if g['inside'] and g['area'] > 200:
            print('  ', g['id'], g['kind'], g['name'], g['area'], g['centroid'])


if __name__ == '__main__':
    main()
