#!/usr/bin/env python3
"""Fetch the Jinan campus + 200 m context via the official OSM API 0.6 map call.

Overpass mirrors were unreachable on 2026-12-16, so we politely download
0.0055° x 0.0055° tiles, cache each raw XML, merge and convert to a compact
Overpass-like JSON (`data/raw/overpass_campus.json`).

Data © OpenStreetMap contributors, ODbL 1.0 · https://www.openstreetmap.org/copyright
"""
import json, os, sys, time, urllib.request, urllib.error, xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, '..', 'data', 'raw')
TILE_DIR = os.path.join(RAW, 'osm_tiles')
os.makedirs(TILE_DIR, exist_ok=True)
UA = 'SDU-Jinan-Campus-Model/1.0 (academic campus modelling; cached tile fetch)'

LONS = [117.0475, 117.0525, 117.0575]
LATS = [36.6695, 36.6745, 36.6795]
DLON, DLAT = 0.0055, 0.0055


def fetch_tile(i, lon, lat):
    p = os.path.join(TILE_DIR, f'tile_{i:02d}.osm')
    if os.path.exists(p) and os.path.getsize(p) > 1000:
        print('cached', p, os.path.getsize(p)); return p
    bbox = f'{lon:.4f},{lat:.4f},{lon+DLON:.4f},{lat+DLAT:.4f}'
    url = f'https://api.openstreetmap.org/api/0.6/map?bbox={bbox}'
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
            if b'<osm' not in body[:500]:
                raise RuntimeError(body[:200])
            open(p, 'wb').write(body)
            print('fetched tile', i, bbox, len(body), flush=True)
            return p
        except Exception as e:
            print('  retry tile', i, type(e).__name__, str(e)[:160], flush=True)
            time.sleep(4 + attempt * 6)
    raise RuntimeError(f'tile {i} failed')


def main():
    paths = []
    for i, lat in enumerate(LATS):
        for j, lon in enumerate(LONS):
            paths.append(fetch_tile(i * len(LONS) + j, lon, lat))
            time.sleep(0.7)

    nodes = {}; ways = {}; rels = {}
    for p in paths:
        root = ET.parse(p).getroot()
        for n in root.findall('node'):
            i = int(n.get('id'))
            tags = {t.get('k'): t.get('v') for t in n.findall('tag')}
            # keep nodes with tags or referenced later; merge duplicates
            nodes[i] = {'type': 'node', 'id': i, 'lat': float(n.get('lat')), 'lon': float(n.get('lon')),
                        'tags': tags, 'version': n.get('version')}
        for w in root.findall('way'):
            i = int(w.get('id'))
            nd = [int(x.get('ref')) for x in w.findall('nd')]
            tags = {t.get('k'): t.get('v') for t in w.findall('tag')}
            ways[i] = {'type': 'way', 'id': i, 'nodes': nd, 'tags': tags, 'version': w.get('version')}
        for r in root.findall('relation'):
            i = int(r.get('id'))
            mem = [{'type': m.get('type'), 'ref': int(m.get('ref')), 'role': m.get('role') or ''}
                   for m in r.findall('member')]
            tags = {t.get('k'): t.get('v') for t in r.findall('tag')}
            rels[i] = {'type': 'relation', 'id': i, 'members': mem, 'tags': tags, 'version': r.get('version')}
    print('merged nodes', len(nodes), 'ways', len(ways), 'relations', len(rels))

    # drop untagged, unreferenced nodes
    refs = set()
    for w in ways.values(): refs.update(w['nodes'])
    for r in rels.values():
        for m in r['members']:
            if m['type'] == 'node': refs.add(m['ref'])
    out = []
    for i, n in nodes.items():
        if n['tags'] or i in refs:
            out.append(n)
    for w in ways.values():
        geom = [{'lat': nodes[k]['lat'], 'lon': nodes[k]['lon']} for k in w['nodes'] if k in nodes]
        w['geometry'] = geom
        w.pop('nodes', None)
        out.append(w)
    for r in rels.values():
        for m in r['members']:
            if m['type'] == 'way' and m['ref'] in ways:
                m['geometry'] = ways[m['ref']].get('geometry', [])
        out.append(r)

    d = {'version': 0.6, 'generator': 'OSM API 0.6 map tiles (merged)',
         'osm3s': {'timestamp_osm_base': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                   'copyright': 'The data included in this document is from www.openstreetmap.org. The data is made available under ODbL.'},
         'elements': out,
         'tile_bboxes': [[lon, lat, lon + DLON, lat + DLAT] for lat in LATS for lon in LONS]}
    dst = os.path.join(RAW, 'overpass_campus.json')
    json.dump(d, open(dst, 'w'), ensure_ascii=False)
    print('wrote', dst, os.path.getsize(dst), 'elements', len(out))

    from collections import Counter
    c = Counter()
    for el in out:
        t = el.get('tags', {})
        if el['type'] == 'way' and 'building' in t: c['building_ways'] += 1
        if el['type'] == 'relation' and 'building' in t: c['building_rels'] += 1
        if 'highway' in t: c['highway'] += 1
        if 'natural' in t: c['natural'] += 1
        if 'water' in t or 'waterway' in t: c['water'] += 1
        if 'leisure' in t: c['leisure'] += 1
        if 'amenity' in t: c['amenity'] += 1
        if t.get('natural') == 'tree': c['tree_nodes'] += 1
    print('SUMMARY', dict(c))
    json.dump(dict(c), open(os.path.join(RAW, 'fetch_summary.json'), 'w'), indent=2)
    named = [(el['type'], el['id'], el['tags'].get('name'), el['tags'].get('building')) for el in out
             if 'building' in el.get('tags', {}) and el['tags'].get('name')]
    print('NAMED BUILDINGS', len(named))
    for x in named: print('  ', x)


if __name__ == '__main__':
    main()
