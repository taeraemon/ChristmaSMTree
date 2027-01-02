"""날개의 조립용 패널: 날개 6장(나무 한 그루)을 위아래로 엇갈려 한 판에 담고, 둘레를 2 mm 파내 사각 틀에 작은 다리로 붙인다. 다리는 구멍이 뚫려 있어 조립 뒤에 뗀다.

모양을 계산해 gen_tree_pcb.py --panel에 넘기면 02_Hardware/Electrical/Tree/Tree_panel.kicad_pcb가 생긴다. 받침 보드는 틀 없이 낱장으로 주문하므로 패널이 없다.
"""
import json, math, os, pathlib, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kisch import KICAD, PROJECT
TMP = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_panel.json"

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import nearest_points, unary_union
import geometry as g

GAP, RAIL, TAB, APART = 2.0, 5.0, 5.2, 7.0                             # 보드 둘레 홈, 바깥 틀, 다리 폭(JLCPCB는 구멍 뚫은 다리를 5 mm 이상으로 하라고 한다), 보드 사이
BITE = (.32, .20)                                                     # 구멍 중심이 보드 밖으로 나간 거리(떼면 이만큼 자국이 남는다): 가지 끝, 기둥 홈에 들어가는 가장자리와 발. 홈의 여유가 0.3이라 안쪽은 바짝 뚫는다
END, PINS, COPPER = 9.5, 6.0, .8                                                   # 위아래 틀의 폭, 보드 끝 밖으로 나온 헤더 핀의 길이, 다리와 구리 선 사이. 핀이 판 끝에서 5 mm 넘게 떨어져야 컨베이어에 걸리지 않는다


def place_tabs(solid, at, parts, web, ban, copper):
    """at: 다리를 놓을 가장자리 근처의 점들. 부품(특히 커패시터)이나 구리 선이 가까우면 떼어 낼 때 금이 갈 수 있어 가장자리를 따라 옮긴다. web은 다리가 붙을 틀, ban은 다리 자국이 남으면 안 되는 곳."""
    e = solid.exterior; far = unary_union(parts); cu = unary_union(copper); out = []
    for j, p in enumerate(at):
        s0 = e.project(Point(p)); c = []
        for d in np.arange(-14, 14.1, .25):
            q, a, b = (e.interpolate((s0 + d + k) % e.length) for k in (0, -2.6, 2.6)); straight = a.distance(b) / 5.2; ends = [e.interpolate((s0 + d + k) % e.length) for k in (-2.5, 0, 2.5)]; near = min(far.distance(k) for k in ends); ok = all(web.distance(k) < GAP + .15 and ban.distance(k) > .5 for k in ends) and cu.distance(LineString(ends)) > COPPER
            c.append((min(near, 4.2) - .03 * abs(d) - 12 * max(0, .97 - straight) - 50 * (not ok), q.x, q.y, near))          # 다리 양 끝 구멍까지 잰다
        c = max(c)
        if c[3] > 1.8 and c[0] > 0 and all(math.dist(c[1:3], q[:2]) > 9 for q in out): out.append((c[1], c[2], c[3], BITE[j >= len(at) - 4]))          # 어디로 옮겨도 부품이 가까우면 그 다리는 없앤다
    return out


def frame(solids, at, parts, ban, copper):
    """보드 여러 장을 한 틀에 붙인다. at과 parts는 보드마다 하나씩."""
    al = unary_union(solids); x0, y0, x1, y1 = al.bounds; m, w = GAP + RAIL, GAP + END; R = box(x0 - m, y0 - w, x1 + m, y1 + w); hole = unary_union([s.buffer(GAP, 12) for s in solids]); web = R.difference(hole).buffer(-.6).buffer(.6); tabs, holes, n = [], [], []
    for solid, a0, pa, no, cu in zip(solids, at, parts, ban, copper):
        T = place_tabs(solid, a0, pa, web, no, cu); n.append(len(T)); assert len(T) >= 6, ("다리가 너무 적음", len(T))
        for x, y, near, bite in T:
            e = solid.exterior; s = e.project(Point(x, y)); q = e.interpolate(s); a, b = e.interpolate((s - .6) % e.length), e.interpolate((s + .6) % e.length); d = np.array([b.x - a.x, b.y - a.y]); d /= np.hypot(*d); v = np.array([d[1], -d[0]])
            if solid.contains(Point(q.x + v[0] * .3, q.y + v[1] * .3)): v = -v
            c = np.array([q.x, q.y]); tabs.append(Polygon([c + d * TAB / 2 - v * .6, c - d * TAB / 2 - v * .6, c - d * TAB / 2 + v * (GAP + .8), c + d * TAB / 2 + v * (GAP + .8)]))
            e2 = solid.buffer(bite, 16).exterior; s2 = e2.project(Point(c + v * bite))
            for k in range(7): u = e2.interpolate((s2 + (k - 3) * .82) % e2.length); holes.append((round(u.x, 3), round(u.y, 3), .5))
        print(f"   다리 {len(T)}개, 부품까지 {min(q[2] for q in T):.1f} mm 이상")
    S = shapely.set_precision(unary_union([web, al] + tabs).buffer(-.05).buffer(.05).simplify(.004), .001); big = max(getattr(S, "geoms", [S]), key=lambda q: q.area); assert S.area - big.area < .01 * S.area, "틀에서 떨어진 조각이 있음"
    for s, k in zip(solids, n): assert s.difference(big.buffer(.02)).area < .05 and big.intersection(s.buffer(GAP - .1)).difference(s.buffer(.02)).area < k * TAB * GAP * 1.05, "보드 모양이 틀어짐"
    i, f = RAIL / 2, 3.85; fid = [(x0 - m + f, y0 - w + 8), (x1 + m - f, y0 - w + 8), (x0 - m + f, y1 + w - 8), (x1 + m - f, y1 + w - 14)]; tool = [(x0 - m + i, y0 - w + 14), (x1 + m - i, y0 - w + 14), (x0 - m + i, y1 + w - 14)]
    print(f"   패널 {R.bounds[2] - R.bounds[0]:.1f} x {R.bounds[3] - R.bounds[1]:.1f} mm"); rings = [[[round(a, 3), round(b, 3)] for a, b in r.coords[:-1]] for r in [big.exterior, *big.interiors]]
    return dict(rings=rings, holes=holes + [(round(x, 3), round(y, 3), 2.0) for x, y in tool], fid=[(round(x, 3), round(y, 3)) for x, y in fid], label=((x0 + x1) / 2, y1 + w - i), size=[round(R.bounds[2] - R.bounds[0], 1), round(R.bounds[3] - R.bounds[1], 1)])


def nest(W):
    """날개를 하나씩 180도 돌려 가며 나란히 놓는다: 위아래로 어긋난 양과 간격을 찾아 판이 가장 작게."""
    flip = lambda s: affinity.scale(s, -1, -1, origin=(0, 0)); w = W.bounds[2] - W.bounds[0]; best = None

    def pitch(a, b, dy):                                              # b를 오른쪽에서 밀어 붙일 때 APART를 지키는 가장 작은 x
        lo, hi = -60.0, 120.0; b = affinity.translate(b, 0, dy); step = np.arange(hi, lo, -1.0); x = next(x for x in step if a.distance(affinity.translate(b, x, 0)) < APART); lo, hi = x, x + 1
        for _ in range(12): q = (lo + hi) / 2; lo, hi = (lo, q) if a.distance(affinity.translate(b, q, 0)) >= APART else (q, hi)
        return hi
    H = W.bounds[3] - W.bounds[1]
    for dy in np.arange(-24, 25, 2):                                  # 돌린 날개의 가운데가 바로 선 날개의 가운데보다 dy만큼 아래
        base = W.bounds[1] + W.bounds[3] + dy; a, b = pitch(W, flip(W), base), pitch(flip(W), W, -base); U = []; x = 0
        for k in range(6): U.append((x, base if k % 2 else 0.0, k % 2)); x += b if k % 2 else a
        S = [affinity.translate(flip(W) if t else W, x, y) for x, y, t in U]; q = unary_union(S).bounds; A = (q[2] - q[0] + 2 * (GAP + RAIL)) * (q[3] - q[1] + 2 * (GAP + END))
        if best is None or A < best[0]: best = (A, U, S)
    U, S = best[1:]; q = unary_union(S).bounds; m, e = GAP + RAIL, GAP + END; return [[round(x - q[0] + m, 3), round(y - q[1] + e, 3), t] for x, y, t in U], [affinity.translate(s, -q[0] + m, -q[1] + e) for s in S]


if __name__ == "__main__":
    BODY = dict(S=(2.3, 2.3), B=(5.7, 5.5), C=(1.5, .9)); T = []; D = json.loads((PROJECT / "02_Hardware/Electrical/Tree/layout.json").read_text(encoding="utf8"))
    for q in D["parts"]: w, h = BODY[q["kind"]] if q["rot"] % 180 == 0 else BODY[q["kind"]][::-1]; T.append(box(q["x"] - w / 2, q["y"] - h / 2, q["x"] + w / 2, q["y"] + h / 2))
    CU = [LineString(q["pts"]).buffer(q["w"] / 2) for q in D["tracks"] if q["net"] == "DATA"] + [Point(q["at"]).buffer(.25) for q in D["vias"] if q["net"] == "DATA"]          # 앞뒤 두 줄에 같이 가는 데이터선은 다리에서 0.8 mm 넘게 떨어뜨린다. 다리를 끊다 금이 가도 날개 전체가 꺼지지 않게
    W = affinity.scale(g.HALF, 1, -1, origin=(0, 0)); U, S = nest(W); at = [(r + 3, -(z + 2.4)) for (r, z), _ in g.BOUGHS] + [(14, -(g.STAR[0] + 3.9)), (g.FOOT[0], -13.5)] + [(g.EDGE_CORE, -z) for z in (20, 44, 66)]          # 안쪽 가장자리의 다리는 기둥 홈에 숨는 높이에만. 마지막 넷은 바짝 뚫는다
    put = lambda s, u: affinity.translate(affinity.scale(s, -1, -1, origin=(0, 0)) if u[2] else s, u[0], u[1]); tp = lambda p, u: (u[0] + (-p[0] if u[2] else p[0]), u[1] + (-p[1] if u[2] else p[1]))
    tree = dict(units=U, **frame(S, [[tp(p, u) for p in at] for u in U], [[put(s, u) for s in T] for u in U], [put(box(0, -170, g.EDGE + .3, -(g.CORE_TOP - 4)), u) for u in U], [[put(s, u) for s in CU] for u in U]))          # 기둥 위쪽은 날개끼리 거의 닿는 자리라 자국이 남으면 안 된다
    W6, H6 = tree["size"]; pins = [put(box(g.PIN_R[0] - .4, -g.Z0, g.PIN_R[3] + .4, -g.Z0 + PINS), u) for u in U]
    for k, q in enumerate(pins): assert min(q.bounds[1], H6 - q.bounds[3]) > 5 and all(j == k or s.distance(q) > 1 for j, s in enumerate(S)), "헤더 핀이 판 끝이나 옆 날개에 너무 가까움"
    TMP.write_text(json.dumps(tree)); r = subprocess.run([str(KICAD / "bin/python.exe"), str(pathlib.Path(__file__).with_name("gen_tree_pcb.py")), "--panel", str(TMP)]).returncode; shutil.copy(PROJECT / "02_Hardware/Electrical/Tree/Tree.kicad_pro", PROJECT / "02_Hardware/Electrical/Tree/Tree_panel.kicad_pro"); TMP.unlink(); sys.exit(r)
