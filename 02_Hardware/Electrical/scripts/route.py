"""트리 날개 보드의 부품 방향, 커패시터 자리, 배선을 자동으로 정해 02_Hardware/Electrical/Tree/layout.json에 쓴다.

앞면은 GND, 뒷면은 VLED로 채우므로, 채운 구리와 같은 넷의 패드는 따로 잇지 않는다.
모양이나 LED 자리를 바꿔도 geometry.py만 고치고 다시 돌리면 된다.
"""
import heapq, itertools, json, math, pathlib, random, sys, time
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import geometry as g

ROOT = pathlib.Path(__file__).resolve().parents[3]
STEP, CLR = 0.1, 0.16                      # 격자, 구리 사이 간격
NECK = .15                                 # 채운 구리에서 가장 가는 목의 절반. 이보다 가늘면 따로 잇는다
WD, WP, VIA, DRILL = 0.2, 0.3, 0.5, 0.3    # 데이터선, 전원선, 비아
L = g.leds(); N = len(L)
BOARD = g.HALF
# 핀: 번호 -> (역할, x, y, 폭, 높이). KiCad 풋프린트의 방향 0, 앞면, y는 아래쪽
PADS = {"S": {1: ("DOUT", -.8, -.48, .7, .66), 2: ("VSS", -.8, .48, .7, .66), 3: ("DIN", .8, .48, .7, .66), 4: ("VDD", .8, -.48, .7, .66)},
        "B": {1: ("VDD", -2.45, -1.65, 1.5, .9), 2: ("DOUT", -2.45, 1.65, 1.5, .9), 3: ("VSS", 2.45, 1.65, 1.5, .9), 4: ("DIN", 2.45, -1.65, 1.5, .9)},
        "C": {1: ("VDD", -.48, 0, .56, .62), 2: ("VSS", .48, 0, .56, .62)}, "K": {1: ("VDD", -.95, 0, 1.0, 1.45), 2: ("VSS", .95, 0, 1.0, 1.45)}}
BODY = {"S": (3.06, 2.52), "B": (6.92, 5.52), "C": (1.84, .94), "K": (3.42, 1.98)}   # KiCad 풋프린트의 코트야드


def place(kind, x, y, rot, back):
    """{역할: (핀 번호, 패드 다각형)}. 뒷면 부품은 KiCad에서 위아래로 뒤집힌 뒤 같은 방향으로 돈다."""
    a = math.radians(rot); c, s = round(math.cos(a)), round(math.sin(a)); out = {}
    for n, (role, px, py, w, h) in PADS[kind].items():
        if back: py = -py
        cx, cy = x + px * c + py * s, y - px * s + py * c
        if c == 0: w, h = h, w
        out[role] = (n, box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    return out


def body(kind, x, y, rot):
    w, h = BODY[kind] if rot % 180 == 0 else BODY[kind][::-1]; return box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)


flip = lambda p: shapely.transform(p, lambda q: q * [1, -1])
AREA = flip(BOARD)                         # 이제부터 y는 KiCad처럼 아래쪽
shapes = {}                                # id(모양) -> (넷, 층 또는 None(비아), 모양)


SEED = 9                                   # LED 방향을 조금씩 달리해 본 번호. 0은 데이터선이 가장 짧은 방향. 전원 구리가 끊기지 않고 비아가 적은 것을 골랐다
if "--seed" in sys.argv: SEED = int(sys.argv.pop(sys.argv.index("--seed") + 1)); sys.argv.remove("--seed")
SHAKE = random.Random(SEED) if SEED else None


def orient(order, back):
    """데이터선이 짧아지도록 LED 방향을 고른다 (동적 계획법)."""
    best = []
    for i, k in enumerate(order):
        r, z, kind = L[k]; opts = []
        for rot in (0, 90, 180, 270):
            p = place(kind, r, -z, rot, back); pad = unary_union([q for _, q in p.values()])
            if not AREA.buffer(-.31).contains(pad): continue
            d = p["DIN"][1].centroid; o = p["DOUT"][1].centroid
            if i == 0: c, prev = math.dist((d.x, d.y), (4, -14 - g.LIFT)), None
            else: c, prev = min((q[0] + math.hypot(q[3].x - d.x, q[3].y - d.y) + 8 * (not AREA.buffer(-.4).contains(LineString([q[3], d]))), j) for j, q in enumerate(best[-1]))
            opts.append((c + (SHAKE.random() * 3 if SHAKE else 0), prev, rot, o))
        assert opts, ("LED가 가장자리에 너무 가까움", L[k]); best.append(opts)
    j = min(range(len(best[-1])), key=lambda j: best[-1][j][0]); out = []
    for opts in best[::-1]: out.append(opts[j][2]); j = opts[j][1]
    return out[::-1]


def caps(leds, back):
    """LED마다 VDD 패드 옆에 0402 커패시터를 놓는다. 부품끼리는 코트야드가 겹치지 않게 한다."""
    tree = [body(p["kind"], p["x"], p["y"], p["rot"]) for p in leds]; out = []
    ok = AREA.buffer(-.4).difference(box(-1, -(g.CORE_TOP + 1.5), g.CORE_R + .35, 10)); grid = np.arange(-6, 6.01, .2); half = PADS["C"][2][1]; reach = {"S": 4.6, "B": 6.2}
    for p in leds:
        v = p["pads"]["VDD"][1].centroid; cand = []; near = [s for s in tree if s.distance(Point(p["x"], p["y"])) < 8]
        for dx, dy in itertools.product(grid, grid):
            if math.hypot(dx, dy) > reach[p["kind"]]: continue
            for rot, (ux, uy) in ((0, (-1, 0)), (90, (0, 1)), (180, (1, 0)), (270, (0, -1))):     # 1번 패드 방향
                cand.append((math.hypot(p["x"] + dx + ux * half - v.x, p["y"] + dy + uy * half - v.y) + .15 * abs(dx * dy) ** .5, round(p["x"] + dx, 2), round(p["y"] + dy, 2), rot))
        for _, x, y, rot in sorted(cand):
            a = box(x - .76, y - .31, x + .76, y + .31) if rot % 180 == 0 else box(x - .31, y - .76, x + .31, y + .76)
            s = body("C", x, y, rot)
            if not ok.contains(a) or any(q.distance(s) < .02 for q in near): continue
            q = place("C", x, y, rot, back); break
        else: raise SystemExit(f"커패시터 자리가 없음: {p['ref']}")
        tree.append(s); out.append(dict(ref="C" + p["ref"][1:], kind="C", x=x, y=y, rot=rot, pads=q, led=p))
    return out


# ---------- 격자
X0, Y0, X1, Y1 = 0.0, -g.HEIGHT - 1, 48.0, 0.0
NX, NY = round((X1 - X0) / STEP) + 1, round((Y1 - Y0) / STEP) + 1
cell = lambda x, y: (min(NY - 1, max(0, round((y - Y0) / STEP))), min(NX - 1, max(0, round((x - X0) / STEP))))
xy = lambda c: (round(X0 + c[1] * STEP, 3), round(Y0 + c[0] * STEP, 3))
HALFW = {"D": WD / 2, "P": WP / 2, "V": VIA / 2}
occ = {(k, l): np.zeros((NY, NX), np.int16) for k in HALFW for l in (0, 1)}
gx, gy = np.meshgrid(X0 + np.arange(NX) * STEP, Y0 + np.arange(NY) * STEP)
hard = {k: ~shapely.contains_xy(AREA.buffer(-(.31 + w)), gx, gy) for k, w in HALFW.items()}


def raster(shape, w):
    s = shape.buffer(w + CLR - 1e-6); x0, y0, x1, y1 = s.bounds; a, b = cell(x0, y0), cell(x1, y1)
    r = (slice(a[0], b[0] + 1), slice(a[1], b[1] + 1)); return r, shapely.contains_xy(s, gx[r], gy[r])


def put(net, layer, shape, sign=1):
    if sign > 0: shapes[id(shape)] = (net, layer, shape)
    else: del shapes[id(shape)]
    for k, w in HALFW.items():
        r, m = raster(shape, w)
        for l in ((0, 1) if layer is None else (layer,)): occ[k, l][r] += sign * m


def free(net, k, win):
    """이 넷이 지나갈 수 있는 칸 (창 안만). [층] -> bool 배열"""
    out = []; wb = box(*win).buffer(1)
    for l in (0, 1):
        o = occ[k, l].copy()
        for n, ly, s in shapes.values():
            if n == net and ly in (None, l) and s.intersects(wb): r, m = raster(s, HALFW[k]); o[r] -= m
        out.append((o <= 0) & ~hard[k])
    return out


def search(net, k, starts, goals, window, via_cost, goal_via=None, flat=False):
    """A*. starts/goals: {(층, 칸)}. goal_via: 빈 비아 자리로 끝내도 되는지 (비용)."""
    f = free(net, k, window); v = free(net, "V", window) if via_cost or goal_via is not None else f; vok = v[0] & v[1]; (a0, b0), (a1, b1) = cell(*window[:2]), cell(*window[2:])
    gy_, gx_ = next(iter(goals))[1] if goals else (0, 0)
    def h(c):
        if goal_via is not None or flat: return 0
        a, b = abs(c[0] - gy_), abs(c[1] - gx_); return max(a, b) + .414 * min(a, b)
    dist, prev, pq, cnt = {}, {}, [], itertools.count()
    for s in starts: dist[s, -1] = 0; heapq.heappush(pq, (h(s[1]), next(cnt), 0, s, -1))
    D = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]
    while pq:
        _, _, d, s, di = heapq.heappop(pq)
        if d > dist.get((s, di), 1e9): continue
        (l, c) = s
        if s in goals or (goal_via is not None and s[0] == -1):
            path = [s]; q = (s, di)
            while q in prev: q = prev[q]; path.append(q[0])
            return path[::-1]
        if goal_via is not None and vok[c]:
            t = (-1, c); nd = d + goal_via
            if nd < dist.get((t, 0), 1e9): dist[t, 0] = nd; prev[t, 0] = (s, di); heapq.heappush(pq, (nd, next(cnt), nd, t, 0))
        for i, (dy, dx) in enumerate(D):
            e = (c[0] + dy, c[1] + dx)
            if not (a0 <= e[0] <= a1 and b0 <= e[1] <= b1) or not f[l][e]: continue
            turn = 0 if di in (-1, i) else (.6 if min((i - di) % 8, (di - i) % 8) == 1 else 4)
            nd = d + (1 if dy == 0 or dx == 0 else 1.414) + turn
            if nd < dist.get(((l, e), i), 1e9): dist[(l, e), i] = nd; prev[(l, e), i] = (s, di); heapq.heappush(pq, (nd + h(e), next(cnt), nd, (l, e), i))
        if via_cost and vok[c] and f[1 - l][c]:
            t = (1 - l, c); nd = d + via_cost
            if nd < dist.get((t, -1), 1e9): dist[t, -1] = nd; prev[t, -1] = (s, di); heapq.heappush(pq, (nd + h(c), next(cnt), nd, t, -1))
    return None


routes = {}                                # 이름 -> dict(net, w, tracks=[(층, [점])], vias=[점], items=[put한 것])


def commit(name, net, w, path, ends):
    """칸 경로를 선과 비아로 바꿔 등록한다. ends: 양 끝의 정확한 패드 중심."""
    tr, vias, run = [], [], [path[0]]
    for a, b in zip(path, path[1:]):
        if a[0] != b[0]: tr.append(run); vias.append(xy(b[1])); run = [b] if b[0] >= 0 else []
        else: run.append(b)
    if run: tr.append(run)
    out = []
    for i, r in enumerate(tr):
        pts = [xy(c) for _, c in r]
        if i == 0 and ends[0]: pts = [ends[0]] + pts
        if i == len(tr) - 1 and ends[1] and path[-1][0] >= 0: pts = pts + [ends[1]]
        keep = [pts[0]]
        for p, q in zip(pts[1:], pts[2:]):
            if abs((p[0] - keep[-1][0]) * (q[1] - p[1]) - (p[1] - keep[-1][1]) * (q[0] - p[0])) > 1e-6: keep.append(p)
        if len(pts) > 1: keep.append(pts[-1])
        if len(keep) > 1 and LineString(keep).length > .01: out.append((r[0][0], keep))
    items = [(net, l, LineString(p).buffer(w / 2, 4)) for l, p in out] + [(net, None, Point(p).buffer(VIA / 2, 8)) for p in vias]
    for it in items: put(*it)
    routes[name] = dict(net=net, w=w, tracks=out, vias=vias, items=items)


def unroute(name):
    for it in routes.pop(name)["items"]: put(*it, sign=-1)


mid = lambda p: (p.centroid.x, p.centroid.y)
def window(ps, m): xs, ys = zip(*ps); return min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m


def power(name, net, layer, pad, near):
    """패드를 같은 넷의 가까운 비아나 선에 잇거나 새 비아를 뚫는다."""
    c = mid(pad); goals = set()
    for nm in near:
        if nm in routes:
            for p in routes[nm]["vias"]: goals.add((layer, cell(*p)))
    path = search(net, "P", {(layer, cell(*c))}, goals, window([c], 6), 0, goal_via=9)
    if path: commit(name, net, WP, path, (c, None)); return True
    return False


def data(name, net, a, la, b, lb, margins=(4, 10, 25)):
    for m in margins:
        path = search(net, "D", {(la, cell(*mid(a)))}, {(lb, cell(*mid(b)))}, window([mid(a), mid(b)], m), 45)
        if path: commit(name, net, WD, path, (mid(a), mid(b))); return True
    return False


# ---------- 배치
sides = []
for back in (False, True):
    order = list(range(N)); rots = orient(order, back); leds = []
    for i, (k, rot) in enumerate(zip(order, rots)):
        r, z, kind = L[k]; leds.append(dict(ref=f"D{back * N + i + 1}", kind=kind, x=r, y=-z, rot=rot, pads=place(kind, r, -z, rot, back)))
    sides.append((leds, caps(leds, back)))
NETNAME = {"DIN": "DATA", "GND": "GND", "VLED": "VLED"}; HY = -(g.Z0 + g.HEAD_BACK); fingers = [(NETNAME[n], r, box(r - .51, HY - 1.6, r + .51, HY + 1.6)) for n, r in zip(g.PIN_NET, g.PIN_R)]         # 앞면의 핀헤더 패드
# 비아는 어느 면이든 부품 패드에서 0.1 mm 넘게 떨어뜨린다. 패드 안에 있으면 납이 구멍으로 빨려 들어간다
hard["V"] |= shapely.contains_xy(unary_union([q.buffer(VIA / 2 + .11) for leds, cs in sides for p in leds + cs for _, q in p["pads"].values()] + [p.buffer(VIA / 2 + .11) for *_, p in fingers]), gx, gy)
for n, r, p in fingers: put(n, 0, p)
for l, (leds, cs) in enumerate(sides):
    chain = [p["ref"] for p in leds]
    for i, p in enumerate(leds):
        n0 = l * N; p["din"] = "DATA" if i == 0 else f"N{n0 + i}"; p["dout"] = f"N{n0 + i + 1}" if i < N - 1 else f"END{l}"          # 면마다 한 줄이고 둘 다 같은 데이터로 시작한다
        for role, net in (("DIN", p["din"]), ("DOUT", p["dout"]), ("VDD", "VLED"), ("VSS", "GND")): put(net, l, p["pads"][role][1])
    for c in cs: put("VLED", l, c["pads"]["VDD"][1]); put("GND", l, c["pads"]["VSS"][1])


def fixed(name, net, w, tracks, vias):
    items = [(net, l, LineString(p).buffer(w / 2, 4)) for l, p in tracks] + [(net, None, Point(p).buffer(VIA / 2, 8)) for p in vias]
    for it in items: put(*it)
    routes[name] = dict(net=net, w=w, tracks=tracks, vias=vias, items=items)


for i, (n, r, p) in enumerate(fingers):                               # VLED는 헤더 몸통 밑의 비아로 뒷면에 내려간다. GND 패드는 앞면에 채운 구리에 바로 닿는다
    if n == "VLED": fixed(f"tab{i}", n, .8, [(0, [(r + a, HY + 1.2), (r + a, HY + 4.1)]) for a in (-.4, .4)] + [(0, [(r - .4, y), (r + .4, y)]) for y in (HY + 2.5, HY + 4.1)], [(r + a, y) for a in (-.4, .4) for y in (HY + 2.5, HY + 3.3, HY + 4.1)])
# 데이터선은 아래 끝과 홈 쪽 벽에 붙여 올린다. 가운데로 가면 줄기에서 GND 길을 막는다
DX, DY = g.EDGE_CORE + .5, -(g.Z0 + .5); DTOP = -(g.FOOT[1] + 11); fixed("trunkDATA", "DATA", WD, [(0, [(g.PIN_R[0], HY + 1.3), (g.PIN_R[0], DY), (DX, DY), (DX, DTOP)])], [])

# ---------- 배선: 전원부터, 그다음 데이터. 막히면 걸리는 것을 뜯고 다시
jobs = {}
for l, (leds, cs) in enumerate(sides):
    role, net = (("VDD", "VLED"), ("VSS", "GND"))[l]
    for p, c in zip(leds, cs):
        jobs[f"{c['ref']}p"] = ("P", net, l, c["pads"][role][1], [f"{p['ref']}p"]); jobs[f"{p['ref']}p"] = ("P", net, l, p["pads"][role][1], [f"{c['ref']}p"])
    for i, (a, b) in enumerate(zip(leds, leds[1:])): jobs[f"{a['ref']}d"] = ("D", a["dout"], a["pads"]["DOUT"][1], l, b["pads"]["DIN"][1], l)
for l in (0, 1): jobs[f"J{l + 1}d"] = ("D", "DATA", box(DX - .1, DTOP - .1, DX + .1, DTOP + .1), 0, sides[l][0][0]["pads"]["DIN"][1], l)          # 뒷면 줄은 비아로 건너간다


def run(name):
    j = jobs[name]; return power(name, *j[1:]) if j[0] == "P" else data(name, *j[1:])


def span(name):
    j = jobs[name]; return [mid(j[3])] if j[0] == "P" else [mid(j[2]), mid(j[4])]


length = lambda n: (0 if jobs[n][0] == "P" else 1, 0 if len(span(n)) < 2 else math.dist(*span(n)))
todo = sorted(jobs, key=length); tries = {}; rips = 0; T0 = time.time(); print("자리 잡기 끝", flush=True)
while todo:
    if time.time() - T0 > float(sys.argv[1] if len(sys.argv) > 1 else 400): print("시간 초과", len(todo), todo[:8]); break
    n = todo.pop(0)
    if run(n): continue
    tries[n] = tries.get(n, 0) + 1; rips += 1
    if tries[n] > 14 or rips > 900: print("실패:", n, jobs[n][1]); break
    x0, y0, x1, y1 = window(span(n), 1.2 + .7 * tries[n]); w = box(x0, y0, x1, y1)
    hit = [m for m in routes if m in jobs and jobs[m][1] != jobs[n][1] and any(it[2].intersects(w) for it in routes[m]["items"])]
    for m in hit: unroute(m)
    ok = run(n); print(f"  {time.time() - T0:5.0f}s {n} 다시({tries[n]}) 뜯음 {len(hit)} {'됨' if ok else '안 됨'}", flush=True); todo = ([] if ok else [n]) + sorted(hit, key=length) + todo
left = [n for n in jobs if n not in routes]

# ---------- 데이터선에 막혀 따로 떨어진 구리 조각을 찾아 본체와 잇는다
pour = flip(g.HALF.buffer(-.32).intersection(box(0, g.Z0, 60, 200))); pour = max(getattr(pour, "geoms", [pour]), key=lambda k: k.area)
for rnd, (l, net) in enumerate(((0, "GND"), (1, "VLED")) * 4):           # 한쪽을 이으면서 반대쪽이 끊길 수 있어 번갈아 본다
    capp = [c["pads"][role][1] for c in sides[l][1] for role in ("VDD", "VSS") if (role == "VDD") == (net == "VLED")]; ring = unary_union([q.buffer(.2, join_style=2) for q in capp]); legs = []       # 커패시터 패드는 KiCad처럼 가는 살 네 개로만 이어진다
    for q in capp:
        x0, y0, x1, y1 = q.bounds; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        legs += [(box(x1, cy - .15, x1 + .3, cy + .15), box(x1 + .22, cy - .14, x1 + .3, cy + .14)), (box(x0 - .3, cy - .15, x0, cy + .15), box(x0 - .3, cy - .14, x0 - .22, cy + .14)),
                 (box(cx - .15, y1, cx + .15, y1 + .3), box(cx - .14, y1 + .22, cx + .14, y1 + .3)), (box(cx - .15, y0 - .3, cx + .15, y0), box(cx - .14, y0 - .3, cx + .14, y0 - .22))]
    leg, toe = (np.array(v, object) for v in zip(*legs))
    for turn in range(40):
        cut = pour.difference(unary_union([s.buffer(.155) for n, ly, s in shapes.values() if n != net and ly in (None, l)])).difference(ring).buffer(-NECK).buffer(NECK); shapely.prepare(cut); cut = unary_union([cut, *leg[shapely.contains(cut, toe)]])
        own = [s for n, ly, s in shapes.values() if n == net and ly in (None, l)]; blob = unary_union([cut] + own); comp = sorted(getattr(blob, "geoms", [blob]), key=lambda q: -q.area)
        links = [(ly, r) for r in routes.values() if r["net"] == net for ly in (0, 1)]
        stray = [(q, [s for s in own if q.intersects(s)]) for q in comp[1:]]; stray = [(q, s) for q, s in stray if s and not any(q.intersects(Point(v)) and q is not comp[0] and any(comp[0].intersects(Point(w)) for w in r["vias"]) for r in routes.values() if r["net"] == net for v in r["vias"])]
        if not stray: break
        q, ss = stray[0]; main = comp[0]; done = False
        for m in (6, 12, 24):
            c = mid(ss[0]); win = window([c], m); a, b = cell(*win[:2]), cell(*win[2:]); sl = (slice(a[0], b[0] + 1), slice(a[1], b[1] + 1)); inside = shapely.contains_xy(main.buffer(-.2), gx[sl], gy[sl]); iy, ix = np.nonzero(inside)
            path = search(net, "P", {(l, cell(*c))}, {(l, (int(y) + a[0], int(x) + a[1])) for y, x in zip(iy, ix)}, win, 30, flat=True)
            if path: commit(f"tie{rnd}_{turn}", net, WP, path, (c, None)); done = True; break
        if not done: left.append(f"구리 조각 {net} {c}"); break
    print(f"{net} 구리: 조각 잇기 {turn}번")
print("배선", len(routes), "/", len(jobs) + 2, "뜯은 횟수", rips, "남음", left, "| 비아", sum(len(r["vias"]) for r in routes.values()), "| 데이터선 %.0f mm" % sum(LineString(p).length for r in routes.values() if r["w"] == WD for _, p in r["tracks"]))

# ---------- 눈과 별 실크: 패드를 피하고 구멍 없는 조각으로
silk = []
for l, (leds, cs) in enumerate(sides):
    pads = unary_union([q.buffer(.22, 2) for p in leds + cs for _, q in p["pads"].values()]); out = []
    for s in [flip(q) for q in g.snow() + [g.star_silk()]]:
        d = s.difference(pads).buffer(-.08).buffer(.08)
        for q in getattr(d, "geoms", [d]):
            while q.interiors:                                        # 구멍을 바깥까지 얇게 잘라 없앤다
                h = q.interiors[0].centroid; q = q.difference(box(h.x - .01, h.y, h.x + .01, h.y + 40)); q = max(getattr(q, "geoms", [q]), key=lambda k: k.area)
            if q.area > .25: out.append([[round(x, 3), round(y, 3)] for x, y in q.exterior.coords[:-1]])
    silk.append(out)
strip = lambda p, l: dict(ref=p["ref"], kind=p["kind"], x=p["x"], y=p["y"], rot=p["rot"], layer=l, pads={n: [round(v, 3) for v in mid(q)] for n, q in p["pads"].values()})
drill, stitch = [], []                                                # 같은 넷의 비아가 너무 가까우면 하나만 뚫고 짧은 선으로 잇는다
for q in routes.values():
    for v in q["vias"]:
        near = next((w for n, w in drill if n == q["net"] and math.dist(v, w) < .58), None)
        if near is None: drill.append((q["net"], tuple(v)))
        elif math.dist(v, near) > .02: stitch += [dict(net=q["net"], w=.3, layer=l, pts=[list(v), list(near)]) for l in (0, 1)]
data_out = dict(N=N, parts=[strip(p, l) for l, (a, b) in enumerate(sides) for p in a + b], outline=[[x, -y] for x, y in g.outline()], height=g.HEIGHT, header=[g.RC, HY],
                tracks=[dict(net=r["net"], w=r["w"], layer=l, pts=p) for r in routes.values() for l, p in r["tracks"]] + stitch, vias=[dict(net=n, at=list(p)) for n, p in drill],
                pour=[[round(x, 3), round(y, 3)] for x, y in pour.exterior.coords[:-1]], silk=silk)
(ROOT / "02_Hardware/Electrical/Tree/layout.json").write_text(json.dumps(data_out), encoding="utf8"); sys.exit(bool(left))
