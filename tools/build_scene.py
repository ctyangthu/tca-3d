"""Turn an Overpass JSON dump into the compact scene.json used by the 3D page.

Usage: python3 -I build_scene.py <overpass.json> <out scene.json>
Local frame: origin at the OSM node 臺北市電腦公會 (八德路三段2號), x = east, y = north, metres.
"""
import json, sys, math, heapq, zlib
from collections import defaultdict

src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src))
els = d['elements']
LAT0, LON0 = 25.047914, 121.549368
KX = 111320 * math.cos(math.radians(LAT0)); KY = 110540
def xy(lat, lon): return ((lon - LON0) * KX, (lat - LAT0) * KY)
nodes = {e['id']: xy(e['lat'], e['lon']) for e in els if e['type'] == 'node' and 'lat' in e}
ways = {e['id']: e for e in els if e['type'] == 'way'}
rels = [e for e in els if e['type'] == 'relation']
R = lambda v: round(v, 1)

def ring(ids):
    pts = [nodes[i] for i in ids if i in nodes]
    if len(pts) > 1 and pts[0] == pts[-1]: pts = pts[:-1]
    return pts
def area(p):
    return 0.5 * sum(p[i-1][0]*p[i][1] - p[i][0]*p[i-1][1] for i in range(len(p)))
def centroid(p):
    return (sum(q[0] for q in p)/len(p), sum(q[1] for q in p)/len(p))
def pip(pt, poly):
    x, y = pt; ins = False
    for i in range(len(poly)):
        x1, y1 = poly[i]; x2, y2 = poly[i-1]
        if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1) + x1: ins = not ins
    return ins
def num(v):
    if v is None: return None
    try: return float(str(v).split(';')[0].replace('m', '').strip())
    except ValueError: return None
def jitter(i, n): return zlib.crc32(str(i).encode()) % n

FLOOR = 3.3
SMALL = {'roof', 'carport', 'shed', 'kiosk', 'toilets', 'hut', 'garage', 'garages', 'container'}
def est_levels(t, a, oid):
    b = t.get('building') or t.get('building:part') or 'yes'
    if b in SMALL: return 1
    if b == 'construction': return 2
    if b in ('house', 'detached', 'terrace'): return 3 + jitter(oid, 2)
    if a < 40: return 2
    if a < 120: return 4 + jitter(oid, 2)
    if a < 300: return 5 + jitter(oid, 2)
    if a < 800: return 6 + jitter(oid, 4)
    if a < 2000: return 9 + jitter(oid, 4)
    return 11 + jitter(oid, 4)

def height_of(t, a, oid):
    h = num(t.get('height')); lv = num(t.get('building:levels'))
    if h: return h, lv, 0
    if lv: return max(3.0, lv * FLOOR + (num(t.get('roof:levels')) or 0) * FLOOR), lv, 0
    lv = est_levels(t, a, oid)
    return lv * FLOOR, lv, 1

# ---------- buildings (ways + multipolygon relations) ----------
polys = []  # (oid, tags, outer, holes, is_part)
for w in ways.values():
    t = w.get('tags', {})
    if 'building' in t or 'building:part' in t:
        p = ring(w['nodes'])
        if len(p) >= 3: polys.append((w['id'], t, p, [], 'building:part' in t and 'building' not in t))

def join_rings(way_ids):
    segs = [list(ways[i]['nodes']) for i in way_ids if i in ways]
    rings = []
    while segs:
        cur = segs.pop(0)
        changed = True
        while cur[0] != cur[-1] and changed:
            changed = False
            for k, s in enumerate(segs):
                if s[0] == cur[-1]: cur += s[1:]
                elif s[-1] == cur[-1]: cur += s[::-1][1:]
                elif s[-1] == cur[0]: cur = s[:-1] + cur
                elif s[0] == cur[0]: cur = s[::-1][:-1] + cur
                else: continue
                segs.pop(k); changed = True; break
        if cur[0] == cur[-1]: rings.append(ring(cur))
    return rings
for r in rels:
    t = r.get('tags', {})
    if 'building' not in t and 'building:part' not in t: continue
    outers = join_rings([m['ref'] for m in r['members'] if m['type'] == 'way' and m.get('role') == 'outer'])
    inners = join_rings([m['ref'] for m in r['members'] if m['type'] == 'way' and m.get('role') == 'inner'])
    for o in outers:
        if len(o) >= 3:
            polys.append((r['id'], t, o, [h for h in inners if len(h) >= 3 and pip(h[0], o)], False))

part_centroids = [centroid(p) for (_, _, p, _, isp) in polys if isp]
buildings = []
for oid, t, p, holes, isp in polys:
    a = abs(area(p))
    if t.get('location') == 'underground' or (num(t.get('layer')) or 0) < 0:
        continue
    if not isp and part_centroids and any(pip(c, p) for c in part_centroids):
        # outline replaced by its building:part pieces; keep only if no part sits inside
        continue
    h, lv, est = height_of(t, a, oid)
    mh = num(t.get('min_height'))
    if mh is None and num(t.get('building:min_level')): mh = num(t.get('building:min_level')) * FLOOR
    b = {'id': oid, 'p': [[R(x), R(y)] for x, y in p], 'h': R(h)}
    if holes: b['holes'] = [[[R(x), R(y)] for x, y in hh] for hh in holes]
    if mh: b['mh'] = R(mh)
    if est: b['e'] = 1
    if lv: b['lv'] = lv
    n = t.get('name') or t.get('building:name')
    if n: b['n'] = n
    kind = t.get('building') if t.get('building') not in (None, 'yes') else t.get('building:part')
    if kind and kind not in ('yes',): b['k'] = kind
    buildings.append(b)

# ---------- roads ----------
WID = {'primary': 20, 'secondary': 16, 'tertiary': 11, 'tertiary_link': 7, 'residential': 7, 'unclassified': 7,
       'living_street': 6, 'service': 4.5, 'pedestrian': 5, 'footway': 2.2, 'path': 2, 'cycleway': 2, 'steps': 2.4,
       'trunk': 9, 'trunk_link': 7}
roads = []
for w in ways.values():
    t = w.get('tags', {}); k = t.get('highway')
    if k not in WID: continue
    if t.get('area') == 'yes': continue
    if t.get('tunnel') == 'yes' or t.get('level', '0').startswith('-'): continue
    c = [nodes[i] for i in w['nodes'] if i in nodes]
    if len(c) < 2: continue
    r = {'c': [[R(x), R(y)] for x, y in c], 'k': k, 'w': WID[k]}
    if t.get('bridge') == 'yes': r['z'] = 8.5 if t.get('layer', '1') == '1' else 15
    if t.get('name'): r['n'] = t['name']
    roads.append(r)

# ---------- rail (underground) ----------
rail = []
for w in ways.values():
    t = w.get('tags', {})
    if t.get('railway') not in ('subway', 'rail'): continue
    n = t.get('name', '')
    if '板南' in n: line = 'BL'
    elif '松山新店' in n: line = 'G'
    elif t.get('railway') == 'rail': line = 'TR'
    else: continue
    c = [nodes[i] for i in w['nodes'] if i in nodes]
    rail.append({'c': [[R(x), R(y)] for x, y in c], 'line': line, 'n': n})

# ---------- green / sports areas ----------
green = []
for w in ways.values():
    t = w.get('tags', {})
    k = t.get('leisure') or t.get('landuse')
    if k not in ('park', 'pitch', 'track', 'playground', 'grass', 'recreation_ground', 'garden'): continue
    p = ring(w['nodes'])
    if len(p) >= 3 and w['nodes'][0] == w['nodes'][-1]:
        g = {'p': [[R(x), R(y)] for x, y in p], 'k': k}
        if t.get('name'): g['n'] = t['name']
        green.append(g)

# ---------- transit points ----------
pts = {e['id']: e for e in els if e['type'] == 'node' and 'tags' in e}
def P(i):
    x, y = nodes[i]; return [R(x), R(y)]
entrances = []
for e in pts.values():
    t = e['tags']
    if t.get('railway') == 'subway_entrance' and t.get('highway') != 'elevator':
        x, y = nodes[e['id']]
        st = 'BL16' if y < -400 and x > -300 else ('G17' if y > 300 and x > 0 else ('G16' if y > 300 else 'BL15'))
        entrances.append({'id': e['id'], 'x': R(x), 'y': R(y), 'ref': t.get('ref'), 'st': st})
stations = [{'n': pts[i]['tags']['name'], 'ref': pts[i]['tags']['ref'], 'x': P(i)[0], 'y': P(i)[1]} for i in (3639530945, 3812564397)]
bus = defaultdict(list)
for e in pts.values():
    t = e['tags']
    if t.get('highway') == 'bus_stop' and t.get('name') in ('臺視', '市立體育場', '市民敦化路口'):
        bus[t['name']].append(P(e['id']))

# ---------- walking graph ----------
WALK = {'primary', 'secondary', 'tertiary', 'tertiary_link', 'residential', 'unclassified', 'living_street',
        'service', 'pedestrian', 'footway', 'path', 'cycleway', 'steps'}
adj = defaultdict(list)
for w in ways.values():
    t = w.get('tags', {})
    if t.get('highway') not in WALK or t.get('tunnel') == 'yes' or t.get('level', '0').startswith('-'): continue
    if t.get('access') in ('private', 'no') or t.get('foot') in ('no', 'private'): continue
    ids = [i for i in w['nodes'] if i in nodes]
    for a, b in zip(ids, ids[1:]):
        L = math.dist(nodes[a], nodes[b])
        adj[a].append((b, L)); adj[b].append((a, L))
def nearest(pt):
    return min(adj, key=lambda i: math.dist(nodes[i], pt))
def route(a_pt, b_pt):
    s, g = nearest(a_pt), nearest(b_pt)
    dist = {s: 0}; prev = {}; pq = [(0, s)]
    while pq:
        dd, u = heapq.heappop(pq)
        if u == g: break
        if dd > dist[u]: continue
        for v, L in adj[u]:
            nd = dd + L
            if nd < dist.get(v, 1e18): dist[v] = nd; prev[v] = u; heapq.heappush(pq, (nd, v))
    path = [g]
    while path[-1] != s: path.append(prev[path[-1]])
    path = path[::-1]
    line = [tuple(a_pt)] + [nodes[i] for i in path] + [tuple(b_pt)]
    total = sum(math.dist(p, q) for p, q in zip(line, line[1:]))
    return [[R(x), R(y)] for x, y in line], round(total)

DOOR = (6.0, 21.5)   # 三傑大廈 north frontage on 八德路三段 (sidewalk side)
routes = {}
for key, start in (('G17-2', (150.4, 383.6)), ('BL16-8', (-17.7, -661.1))):
    c, L = route(start, DOOR); routes[key] = {'c': c, 'm': L}
for name, plist in bus.items():
    best = min(plist, key=lambda p: math.dist(p, DOOR))
    c, L = route(best, DOOR); routes['bus-' + name] = {'c': c, 'm': L, 'stop': best}

# ---------- street labels: longest named way per major street ----------
best = {}
for r in roads:
    if r['k'] in ('primary', 'secondary', 'tertiary') and r.get('n') and 'z' not in r:
        c = r['c']; L = sum(math.dist(p, q) for p, q in zip(c, c[1:]))
        if L > best.get(r['n'], (0,))[0]:
            # point at half length
            half, acc, mid = L / 2, 0, c[0]
            for p, q in zip(c, c[1:]):
                s = math.dist(p, q)
                if acc + s >= half:
                    f = (half - acc) / s; mid = [R(p[0] + f*(q[0]-p[0])), R(p[1] + f*(q[1]-p[1]))]; break
                acc += s
            best[r['n']] = (L, mid)
street_labels = [{'n': n, 'x': v[1][0], 'y': v[1][1]} for n, v in best.items()]

scene = {'origin': {'lat': LAT0, 'lon': LON0}, 'osm_timestamp': d['osm3s']['timestamp_osm_base'],
         'buildings': buildings, 'roads': roads, 'rail': rail, 'green': green,
         'entrances': entrances, 'stations': stations, 'bus': bus, 'routes': routes,
         'streets': street_labels, 'tca': 247678971, 'door': DOOR}
json.dump(scene, open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
print('buildings', len(buildings), 'est', sum(1 for b in buildings if b.get('e')), 'roads', len(roads), 'rail', len(rail), 'green', len(green))
for k, v in routes.items(): print(k, v['m'], 'm')
print('streets', [s['n'] for s in street_labels])
named = sorted((b for b in buildings if b.get('n')), key=lambda b: -abs(area(b['p'])) * b['h'])
for b in named[:40]: print(b['id'], b['n'], b['h'], b.get('lv'), round(abs(area(b['p']))), [round(v) for v in centroid(b['p'])])
