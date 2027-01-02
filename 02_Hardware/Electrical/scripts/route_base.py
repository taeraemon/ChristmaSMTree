"""받침 보드 자동 배선. 02_Hardware/Electrical/Base/placement.json을 읽어 02_Hardware/Electrical/Base/layout.json을 쓴다.

윗면(부품 면)은 GND, 아랫면은 VLED로 채운다. 큰 전류가 흐르는 넷은 굵은 선으로 잇고, 그 둘레를 따로 채워 더 넓힌다.
막히면 길을 막은 선을 뜯고 다시 긋는다(뜯긴 자리는 점점 비싸져서 같은 싸움을 되풀이하지 않는다).
"""
import ctypes, json, math, pathlib, subprocess, sys, tempfile, time
import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
import fplib
from kisch import PROJECT, netlist

PL = json.loads((PROJECT / "02_Hardware/Electrical/Base/placement.json").read_text(encoding="utf8"))
nets, comps = netlist("Base"); pin_net = {p: n for n, s in nets.items() for p in s}
R = PL["R"]; HEX = Polygon([(R * math.cos(math.radians(60 * k)), -R * math.sin(math.radians(60 * k))) for k in range(6)])
STEP, CLR, EDGE = .1, .16, .35
VIA, DRILL = .5, .3
CLASS = {"S": .2, "N": .25, "H": .8}                                 # 신호, 좁은 전원, 굵은 전원
HEAVY = {"VBUS", "/SYS", "/VBAT", "/CELL+", "/CELL-"}; MID = {"+3V3", "/BZ-"}
FRONT, BACK = 0, 1; POUR = {FRONT: "GND", BACK: "VLED"}
LIM = 50.0; N = round(2 * LIM / STEP) + 1
cell = lambda x, y: (min(N - 1, max(0, round((y + LIM) / STEP))), min(N - 1, max(0, round((x + LIM) / STEP))))
xy = lambda c: (round(c[1] * STEP - LIM, 3), round(c[0] * STEP - LIM, 3))
gx, gy = np.meshgrid(np.arange(N) * STEP - LIM, np.arange(N) * STEP - LIM)
HW = {"S": .1, "N": .125, "H": .4, "V": VIA / 2}

pads, keep = [], [Polygon(PL["ant"]), Polygon(PL["hole"]).buffer(.16)]                                # 패드: dict(ref, n, net, layers, shape, c)
for ref, pos in PL["place"].items():
    if "Reverse" in comps[ref][1]: keep.append(affinity.translate(affinity.rotate(box(-1.9, -1.7, 1.9, 1.7), -pos[2], origin=(0, 0)), *pos[:2]).buffer(.19))          # 랜턴 LED가 빛을 내보내는 구멍
    for q in fplib.placed(comps[ref][1], *pos)[0]:
        if not q["copper"]:
            if q["drill"]: keep.append(q["shape"].buffer(.12))        # 도금 없는 구멍. 솔더페이스트만 있는 패드는 막지 않는다
            continue
        if q["n"] == "" and ref == "U4": continue
        pads.append(dict(ref=ref, n=q["n"], net=pin_net.get(f"{ref}.{q['n']}", f"nc{len(pads)}"), layers=(0, 1) if q["thru"] else ((BACK,) if pos[3] else (FRONT,)), shape=q["shape"], c=(q["x"], q["y"])))
screw = [Point(p).buffer(PL["screw_d"] / 2 + 1.5) for p in PL["screws"]] + [Point(0, 0).buffer(PL["core_free"])] + [Point(p).buffer(PL["tool_d"] / 2 + .3) for p in PL["tool"]]
solid = unary_union(keep + screw); hard = {k: ~shapely.contains_xy(HEX.buffer(-(EDGE + w)), gx, gy) | shapely.contains_xy(solid.buffer(w + CLR), gx, gy) for k, w in HW.items()}
fixed = {(k, l): np.zeros((N, N), np.int16) for k in HW for l in (0, 1)}; moved = {(k, l): np.zeros((N, N), np.int16) for k in HW for l in (0, 1)}; hist = [np.zeros((N, N), np.float32) for _ in (0, 1)]


def raster(shape, w):
    s = shape.buffer(w + CLR - 1e-6); a, b = cell(*s.bounds[:2]), cell(*s.bounds[2:]); r = (slice(a[0], b[0] + 1), slice(a[1], b[1] + 1)); return r, shapely.contains_xy(s, gx[r], gy[r])


def stamp(layer_set, shape, where, sign=1):
    for k, w in HW.items():
        r, m = raster(shape, w)
        for l in layer_set: where[k, l][r] += sign * m


for p in pads: p["wide"] = p["shape"].buffer(.2) if len(p["layers"]) == 2 and p["ref"][0] == "J" and p["net"] in POUR.values() else p["shape"]; stamp(p["layers"], p["wide"], fixed)      # 슬롯 핀 둘레는 채운 구리가 닿을 자리를 남긴다
hard["V"] |= shapely.contains_xy(unary_union([Point(p["c"]).buffer(.80) if len(p["layers"]) == 2 else p["shape"].buffer(VIA / 2 + .11) for p in pads]), gx, gy)                  # 관통 핀 구멍 바로 옆과 부품 패드 안에는 비아를 뚫지 않는다(방열 패드만 예외)
by_net = {}
for p in pads: by_net.setdefault(p["net"], []).append(p)
routes = {n: [] for n in by_net}                                     # 넷 -> [dict(tracks, vias, items)]


def free(net, k, win):
    """[층] -> (고정물만 본 빈칸, 다른 선까지 본 빈칸)"""
    out = []; wb = box(*win).buffer(1)
    for l in (0, 1):
        f = fixed[k, l].copy(); m = moved[k, l].copy()
        for p in by_net[net]:
            if l in p["layers"] and p["shape"].intersects(wb): r, q = raster(p["wide"], HW[k]); f[r] -= q
        for rt in routes[net]:
            if rt.get("ghost"): continue                                # 채운 구리는 막는 것으로 치지 않는다
            for ls, s in rt["items"]:
                if l in ls and s.intersects(wb): r, q = raster(s, HW[k]); (f if rt.get("fixed") else m)[r] -= q
        a = (f <= 0) & ~hard[k]; out.append((a, a & (m <= 0)))
    return out


def build():
    src = pathlib.Path(__file__).with_name("search.cpp"); dll = pathlib.Path(tempfile.gettempdir()) / f"christmasmtree_search_{int(src.stat().st_mtime)}.dll"
    if not dll.exists(): subprocess.run(["g++", "-O2", "-std=c++17", "-shared", "-static", "-o", str(dll), str(src)], check=True)
    return ctypes.CDLL(str(dll)).search


CORE = build(); OUT = np.zeros(3 * 40000, np.int32); ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)


TAX = np.zeros((2, N, N), np.float32)                                # 늘 더하는 통행료: 충전기 뒷면은 방열 구리로 비워 둔다
HEAT = next(Point(*PL["place"]["U1"][:2]) for _ in (0,)).buffer(6.5, 24); TAX[BACK][shapely.contains_xy(HEAT, gx, gy)] = 6


def search(net, k, starts, goals, win, via=12, soft=0, drop=None, near=()):
    """시작 칸들에서 목표 칸까지. soft>0이면 다른 선 위도 그 값을 내고 지나간다. drop: 채운 구리로 내려가는 비아를 뚫고 끝내는 값."""
    F = free(net, k, win); V = free(net, "V", win); ix = 0 if soft else 1; ok = [F[l][ix] for l in (0, 1)]; hit = [F[l][0] & ~F[l][1] for l in (0, 1)]
    if near:                                                          # 패드 근처는 좁은 선으로 들어갈 수 있다
        S = free(net, "N", win); d = np.zeros((N, N), bool)
        for c in near: q = round(1.3 / STEP); d[max(0, c[0] - q):c[0] + q + 1, max(0, c[1] - q):c[1] + q + 1] = True
        ok = [ok[l] | (S[l][ix] & d) for l in (0, 1)]; hit = [hit[l] | (S[l][0] & ~S[l][1] & d) for l in (0, 1)]
    vok = V[0][ix] & V[1][ix]; vhit = (V[0][0] & ~V[0][1]) | (V[1][0] & ~V[1][1]); (a0, b0), (a1, b1) = cell(*win[:2]), cell(*win[2:])
    for x, y in {v for rt in routes[net] for v in rt["vias"]}: c = cell(x, y); q = round(.8 / STEP); vok[max(0, c[0] - q):c[0] + q + 1, max(0, c[1] - q):c[1] + q + 1] = False
    G = np.zeros((2, N, N), np.uint8)
    for l, c in goals: G[l][c] = 1
    st = np.array([(l, *c) for l, c in starts], np.int32).ravel().copy(); O = np.ascontiguousarray(np.stack(ok).astype(np.uint8)); T = np.ascontiguousarray(np.stack(hit).astype(np.uint8)); X = np.ascontiguousarray(np.stack(hist).astype(np.float32)); v8, h8 = vok.astype(np.uint8), vhit.astype(np.uint8)
    for _ in range(12):
        m = CORE(N, ptr(O), ptr(T), ptr(v8), ptr(h8), ptr(X), ptr(TAX), ptr(st), len(starts), ptr(G), a0, b0, a1, b1, ctypes.c_float(via), ctypes.c_float(soft), ctypes.c_float(-1 if drop is None else drop), ptr(OUT), 40000)
        assert m >= 0; path = [(int(OUT[3 * q]), (int(OUT[3 * q + 1]), int(OUT[3 * q + 2]))) for q in range(m)]
        vs = [b[1] for a, b in zip(path, path[1:]) if a[0] != b[0]]; close = [b for a, b in zip(vs, vs[1:]) if max(abs(a[0] - b[0]), abs(a[1] - b[1])) < .8 / STEP]
        if not close: return path or None
        for c in close: v8[max(0, c[0] - 3):c[0] + 4, max(0, c[1] - 3):c[1] + 4] = 0      # 구멍이 겹치는 비아 쌍은 다시 찾는다
    return None


def commit(net, k, path, a, b, near=()):
    runs, vias, run = [], [], [path[0]]
    for p, q in zip(path, path[1:]):
        if p[0] != q[0]: runs.append(run); vias.append(xy(q[1])); run = [q] if q[0] >= 0 else []
        else: run.append(q)
    if run: runs.append(run)
    tr = []; r = 1.3
    for i, rn in enumerate(runs):
        pts = [xy(c) for _, c in rn]
        if i == 0 and a: pts = [a] + pts
        if i == len(runs) - 1 and b and path[-1][0] >= 0: pts = pts + [b]
        thin = lambda p: k != "H" or any(max(abs(p[0] - xy(c)[0]), abs(p[1] - xy(c)[1])) <= r + .05 for c in near)
        j = 0
        while j < len(pts) - 1:                                       # 같은 굵기로 이어지는 구간씩
            t = thin(pts[j]) or thin(pts[j + 1]); e = j + 1
            while e < len(pts) - 1 and (thin(pts[e]) or thin(pts[e + 1])) == t: e += 1
            s = pts[j:e + 1]; kp = [s[0]]
            for p, q in zip(s[1:], s[2:]):
                if abs((p[0] - kp[-1][0]) * (q[1] - p[1]) - (p[1] - kp[-1][1]) * (q[0] - p[0])) > 1e-6: kp.append(p)
            kp.append(s[-1]); tr.append((rn[0][0], CLASS["N"] if (k == "H" and t) else CLASS[k], kp)); j = e
    items = [((l,), LineString(p).buffer(w / 2, 4)) for l, w, p in tr] + [((0, 1), Point(p).buffer(VIA / 2, 8)) for p in vias]
    for ls, s in items: stamp(ls, s, moved)
    rt = dict(tracks=tr, vias=vias, items=items); routes[net].append(rt); return rt


def rip(net):
    for rt in routes[net]:
        for ls, s in rt["items"]:
            stamp(ls, s, moved, -1)
            for l in ls: r, m = raster(s, .1); hist[l][r] += 2.0 * m
    routes[net] = []


def cells(shape, l):
    """모양 안쪽의 칸들. 얇은 선은 가운데 칸이라도 돌려준다."""
    a, b = cell(*shape.bounds[:2]), cell(*shape.bounds[2:]); r = (slice(a[0], b[0] + 1), slice(a[1], b[1] + 1)); iy, ix = np.nonzero(shapely.contains_xy(shape.buffer(-.04), gx[r], gy[r]))
    return {(l, (int(y) + a[0], int(x) + a[1])) for y, x in zip(iy, ix)} or {(l, cell(*shape.representative_point().coords[0]))}


def groups(net):
    """이미 이어진 패드끼리 묶는다."""
    ps = by_net[net]; par = list(range(len(ps))); sh = [(set(p["layers"]), p["shape"]) for p in ps]
    for rt in routes[net]: sh += [(set(ls), s) for ls, s in rt["items"]]
    par = list(range(len(sh)))
    def f(i):
        while par[i] != i: i = par[i]
        return i
    for i in range(len(sh)):
        for j in range(i):
            if sh[i][0] & sh[j][0] and f(i) != f(j) and sh[i][1].intersects(sh[j][1]): par[f(i)] = f(j)
    out = {}
    for i in range(len(sh)): out.setdefault(f(i), []).append(sh[i])
    return list(out.values())


def window(ss, m): b = unary_union([s for _, s in ss]).bounds; return max(-LIM, b[0] - m), max(-LIM, b[1] - m), min(LIM, b[2] + m), min(LIM, b[3] + m)


def route(net, soft=0):
    """넷 전체를 잇는다. 성공하면 True."""
    k = "H" if net in HEAVY else "N" if net in MID else "S"
    while True:
        gs = groups(net)
        if len(gs) < 2: return True
        gs.sort(key=len); done = False
        for a in gs[:-1]:
            rest = [s for q in gs if q is not a for s in q]; ca = unary_union([s for _, s in a]); near = min(rest, key=lambda s: s[1].distance(ca)); goals = set().union(*(cells(s, l) for ls, s in rest for l in ls)); starts = set().union(*(cells(s, l) for ls, s in a for l in ls))
            for m in (5, 14, 60):
                win = window(a + [near], m); ends = [cell(*s.centroid.coords[0]) for _, s in a[:4]] + [cell(*p["shape"].centroid.coords[0]) for p in by_net[net]] if k == "H" else ()
                path = search(net, k, starts, goals, win, soft=soft, near=ends)
                if path: commit(net, k, path, None, None, ends); done = True; break
            if done: break
        if not done: return False


def drops(net, layer):
    """채운 구리와 다른 면에 있는 패드에서 비아를 내린다."""
    for p in by_net[net]:
        if len(p["layers"]) == 2 or p["layers"] == (layer,) or p.get("ok"): continue
        l = p["layers"][0]; st = cells(p["shape"], l); n = {("Q3", "3"): 5, ("C9", "1"): 3}.get((p["ref"], p["n"]), 2 if p["shape"].area > 1.2 else 1)      # 전원 스위치는 비아를 많이
        for _ in range(n):
            path = None
            for m in (2.5, 7): path = path or search(net, "N", st, set(), window([(0, p["shape"])], m), drop=3)
            if path: commit(net, "N", path, p["c"] if path[0][1] == cell(*p["c"]) else None, None)
            elif _ == 0: return p
    return None


# 충전기 방열 패드의 비아는 처음부터 자리를 잡아 둔다
u1 = next(p for p in pads if p["ref"] == "U1" and p["n"] == "9")["c"]; ep = [(round(u1[0] + a, 3), round(u1[1] + b, 3)) for a in (-.75, .75) for b in (-.75, .75)]
routes["GND"].append(dict(tracks=[], vias=ep, items=[((0, 1), Point(p).buffer(VIA / 2, 8)) for p in ep]))
for ls, s in routes["GND"][0]["items"]: stamp(ls, s, fixed)
routes["GND"][0]["fixed"] = True
T0 = time.time(); bad = drops("VLED", BACK); print("VLED 비아", "됨" if not bad else bad["ref"], f"{time.time() - T0:.0f}s", flush=True)
order = sorted((n for n in by_net if n not in POUR.values() and len(by_net[n]) > 1 and not n.startswith("nc")), key=lambda n: (n not in HEAVY, n not in ("/USB_D+", "/USB_D-"), unary_union([p["shape"] for p in by_net[n]]).length * 0 + math.dist(*[unary_union([p["shape"] for p in by_net[n]]).bounds[i:i + 2] for i in (0, 2)])))
rips = 0


def solve(todo):
    """남은 넷을 다 이을 때까지. 막히면 길을 막은 선을 뜯는다."""
    global rips
    while todo and time.time() - T0 < float(sys.argv[1] if len(sys.argv) > 1 else 500):
        n = todo.pop(0)
        if route(n): continue
        rip(n); rips += 1
        if not route(n, soft=8 + rips * .3): print("막힘", n); todo.append(n); continue
        todo = clear(n, routes[n]) + [m for m in todo]
    return [n for n in order if len(groups(n)) > 1]


def clear(n, rts):
    """방금 그은 선과 부딪히는 넷을 뜯고 그 목록을 돌려준다."""
    mine = {l: unary_union([s for rt in rts for ls, s in rt["items"] if l in ls]).buffer(CLR - .01) for l in (0, 1)}
    hitn = [m for m in order if m != n and any(mine[l].intersects(s) for rt in routes[m] for ls, s in rt["items"] for l in ls)]
    for m in hitn: rip(m)
    for r0 in [r for r in routes["GND"] if n != "GND" and not r.get("fixed") and not r.get("ghost") and any(mine[l].intersects(s) for ls, s in r["items"] for l in ls)]: [stamp(ls, s, moved, -1) for ls, s in r0["items"]]; routes["GND"].remove(r0)          # 끊긴 조각을 잇던 선은 join_pour가 다시 놓는다
    if any(mine[l].intersects(s) for rt in routes["VLED"] if not rt.get("late") for ls, s in rt["items"] for l in ls): rip("VLED"); drops("VLED", BACK)
    return hitn


def late(net, rt): rt["late"] = True; routes[net].append(rt) if rt not in routes[net] else None


def fatten(nets=sorted(HEAVY)):
    """큰 전류가 흐르는 넷: 좁은 선은 들어가는 만큼 넓히고, 비아마다 옆에 하나를 더 뚫는다(하나가 잘못돼도 끊기지 않게)."""
    for n in nets:
        other = [unary_union([p["shape"] for p in pads if p["net"] != n and l in p["layers"]] + [s for m in routes if m != n for rt in routes[m] if not rt.get("ghost") for ls, s in rt["items"] if l in ls] + [Polygon(f["poly"]) for f in fat if n in POUR.values() and f["net"] != n and f["layer"] == l] + [solid]) for l in (0, 1)]; brd = HEX.buffer(-EDGE); ok = lambda s, l: brd.contains(s) and s.distance(other[l]) >= CLR - 1e-6
        for rt in list(routes[n]):
            if rt.get("twin") or rt.get("ghost") or (n in POUR.values() and not (rt.get("late") and rt["tracks"])): continue          # 채운 면은 조각을 잇는 선만
            new = []
            for l, w, q in rt["tracks"]:
                for W in (.8, .65, .5, .4):
                    if W <= w: break
                    if ok(LineString(q).buffer(W / 2, 4), l): w = W; break
                new.append((l, w, q))
            if new != rt["tracks"]:
                [stamp(ls, s, moved, -1) for ls, s in rt["items"]]; rt["tracks"] = new; rt["items"] = [((l,), LineString(q).buffer(w / 2, 4)) for l, w, q in new] + [((0, 1), Point(v).buffer(VIA / 2, 8)) for v in rt["vias"]]; [stamp(ls, s, moved) for ls, s in rt["items"]]
            for v in list(rt["vias"]):
                cu = [unary_union([s for r in routes[n] for ls, s in r["items"] if l in ls]).buffer(.02) for l in (0, 1)]
                if any(0 < math.dist(v, u) < 2.5 and all(q.contains(LineString([v, u])) for q in cu) for k in routes[n] for u in k["vias"]): continue          # 두 면에서 다 이어진 짝이 이미 있다
                for d in (.65, .75, .9, 1.1, 1.3, 1.6, 2.0):
                    c = [(round(v[0] + d * math.cos(a * math.pi / 8), 2), round(v[1] + d * math.sin(a * math.pi / 8), 2)) for a in range(16)]
                    c = [u for u in c if not hard["V"][cell(*u)] and all(ok(Point(u).buffer(VIA / 2, 8), l) and ok(LineString([v, u]).buffer(.2, 4), l) for l in (0, 1)) and all(math.dist(u, k) > .6 for m in routes for q in routes[m] for k in q["vias"])]
                    if c: u = c[0]; tr = [(l, .4, [v, u]) for l in (0, 1)]; it = [((l,), LineString(q).buffer(w / 2, 4)) for l, w, q in tr] + [((0, 1), Point(u).buffer(VIA / 2, 8))]; [stamp(ls, s, moved) for ls, s in it]; routes[n].append(dict(tracks=tr, vias=[u], items=it, twin=True, late=n in POUR.values())); break


def copper():
    """굵은 전원 둘레 채우기와 충전기 방열 구리."""
    global fat
    fat = []
    for n in sorted(HEAVY | MID):
        for l in (0, 1):
            s = [q.buffer(2.2 if n in HEAVY else .5) for rt in routes[n] for ls, q in rt["items"] if l in ls] + [p["shape"].buffer(.6) for p in by_net[n] if l in p["layers"]]
            if not [1 for rt in routes[n] for ls, q in rt["items"] if l in ls]: continue
            z = unary_union(s).buffer(.4).buffer(-.4).intersection(HEX.buffer(-EDGE)).difference(solid.buffer(.2))
            if l == BACK: z = z.difference(HEAT)
            join = [Point(v) for rt in routes[n] for v in rt["vias"]] + [p["shape"] for p in by_net[n] if l in p["layers"]]      # 패드나 비아가 닿지 않는 조각은 버린다
            for q in getattr(z, "geoms", [z]):
                if q.area > 1 and sum(q.intersects(c) for c in join) > 1: fat.append(dict(net=n, layer=l, poly=[[round(a, 3), round(b, 3)] for a, b in q.simplify(.03).exterior.coords[:-1]]))
    q3 = next(p for p in pads if p["ref"] == "Q3" and p["n"] == "3")["shape"]      # 방열 구리가 전원 스위치에서 나가는 VLED를 막지 않게 한다
    heat = Point(u1).buffer(9, 24).intersection(HEX.buffer(-1)).difference(q3.buffer(2.8))
    heat = heat.difference(unary_union([p["shape"].buffer(.17) for p in pads if p["net"] != "GND" and BACK in p["layers"]] + [s.buffer(.17) for n in routes if n != "GND" for rt in routes[n] for ls, s in rt["items"] if BACK in ls] + [Polygon(f["poly"]).buffer(.17) for f in fat if f["layer"] == BACK] + [solid.buffer(.2)])).buffer(-.1).buffer(.1)
    heat = max(getattr(heat, "geoms", [heat]), key=lambda q: sum(q.contains(Point(p)) for p in ep) * 1e4 + q.area); V = free("GND", "V", window([(0, heat)], 1))
    for a in np.arange(-9, 9.1, .9):
        for b in np.arange(-9, 9.1, .9):
            p = (round(u1[0] + a, 2), round(u1[1] + b, 2)); c = cell(*p)
            if heat.buffer(-.35).contains(Point(p)) and V[0][1][c] and V[1][1][c] and all(math.dist(p, v) > .8 for rt in routes["GND"] for v in rt["vias"]): it = ((0, 1), Point(p).buffer(VIA / 2, 8)); stamp(*it, moved); routes["GND"].append(dict(tracks=[], vias=[p], items=[it], late=True))
    fat.append(dict(net="GND", layer=BACK, poly=[[round(a, 3), round(b, 3)] for a, b in heat.exterior.coords[:-1]])); routes["GND"].append(dict(tracks=[], vias=[], items=[((BACK,), heat.buffer(-.3))], ghost=True, late=True))


def join_pour():
    """선에 막혀 끊긴 GND와 VLED 조각을 본체에 잇는다. 못 이은 조각을 돌려준다."""
    ties = 0
    for l, net in list(POUR.items()) * 2:                             # 한쪽을 이으면서 뚫은 비아가 다른 쪽을 끊을 수 있어 두 번 본다
        for _ in range(60):
            cut = HEX.buffer(-EDGE).difference(solid.buffer(.2)).difference(unary_union([p["shape"].buffer(.155) for p in pads if p["net"] != net and l in p["layers"]] + [s.buffer(.155) for n in routes if n != net for rt in routes[n] for ls, s in rt["items"] if l in ls] + [Polygon(f["poly"]).buffer(.16) for f in fat if f["net"] != net and f["layer"] == l])).buffer(-.08).buffer(.08)
            main = max(getattr(cut, "geoms", [cut]), key=lambda q: q.area); gs = groups(net); ok = [any(l in ls and s.intersects(main) for ls, s in q) for q in gs]; stray = [q for q, o in zip(gs, ok) if not o]
            if not stray: break
            a = stray[0]; st = set().union(*(cells(s, ll) for ls, s in a for ll in ls)); path = None
            for soft in (0, 6):
                for m in (3, 8, 20):
                    win = window(a, m); c0, c1 = cell(*win[:2]), cell(*win[2:]); sl = (slice(c0[0], c1[0] + 1), slice(c0[1], c1[1] + 1)); iy, ix = np.nonzero(shapely.contains_xy(main.buffer(-.2), gx[sl], gy[sl]))
                    near_ok = set().union(*(cells(s, ll) for q, o in zip(gs, ok) if o for ls, s in q if s.area < 4 and s.intersects(box(*win)) for ll in ls)); path = search(net, "N", st, {(l, (int(y) + c0[0], int(x) + c0[1])) for y, x in zip(iy, ix)} | near_ok, win, via=3, soft=soft)
                    if path: break
                if path: break
            if not path: return ties, [f"{net} 조각 {[round(v, 1) for v in a[0][1].centroid.coords[0]]}"], None
            rt = commit(net, "N", path, None, None)
            if soft: return ties, [], (net, rt)
            rt["late"] = True; ties += 1
    return ties, [], None


left = solve(list(order)); print(f"넷 {len(order)}개 중 {len(order) - len(left)}개 이음, 뜯은 횟수 {rips}, {time.time() - T0:.0f}s, 남음 {left}", flush=True); fat = []
for turn in range(25):
    fatten(); copper(); ties, bad, push = join_pour()
    if not push and not bad: fatten(["GND"]); more, bad, push = join_pour(); ties += more; fatten(["VLED"])          # 채운 면을 이은 선도 넓히고 비아를 겹친 뒤, 그러다 끊긴 조각이 없는지 다시 본다
    left = left + bad
    if not push: break
    net, rt = push                                                    # 조각을 이으려고 다른 선을 밟았다: 채운 것을 거두고 밟힌 넷을 다시 긋는다
    for n in POUR.values():
        for r0 in [r for r in routes[n] if r.get("late")]:
            if not r0.get("ghost"): [stamp(ls, s, moved, -1) for ls, s in r0["items"]]
            routes[n].remove(r0)
    hit = clear(net, [rt]); print(f"  조각 때문에 다시 긋는 넷: {hit}", flush=True); left = solve(hit)
left = list(dict.fromkeys(left)); print("구리 조각 잇기", ties, "번, 비아", sum(len(rt["vias"]) for n in routes for rt in routes[n]), "| 문제", left)
out = dict(tracks=[dict(net=n, layer=l, w=w, pts=p) for n in routes for rt in routes[n] for l, w, p in rt["tracks"]], vias=[dict(net=n, at=p) for n in routes for rt in routes[n] for p in rt["vias"]], fat=fat, pour={str(l): n for l, n in POUR.items()}, edge=EDGE)
(PROJECT / "02_Hardware/Electrical/Base/layout.json").write_text(json.dumps(out), encoding="utf8"); sys.exit(bool(left))
