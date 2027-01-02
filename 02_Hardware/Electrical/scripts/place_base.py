"""받침 보드 부품 배치. 큰 부품은 여기서 자리를 정하고, 작은 부품은 선이 짧아지도록 빈 곳을 채운다.

부품은 모두 윗면에 있다. 한 면만, 모두 SMD라서 가장 싼 조립(Economic)으로 주문할 수 있다. 랜턴 LED는 뒤집어 붙여 보드의 구멍으로 아래를 비춘다.
자리는 (창문 번호 k, u, v)로 쓴다. 창문 k의 방향은 30 + 60k도, u는 바깥쪽, v는 반시계 방향. 화면 좌표의 y는 아래쪽.
"""
import json, math, sys
import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep
import fplib, geometry as g, sign
from check_net import LAMPS
from kisch import PROJECT, netlist

R = 49.5                                   # 육각 보드의 꼭짓점 반지름
AP = R * math.cos(math.radians(30))        # 변까지 거리
HEX = Polygon([(R * math.cos(math.radians(60 * k)), -R * math.sin(math.radians(60 * k))) for k in range(6)])
SCREW_R, SCREW_D = 43.8, 3.2               # M3 나사 구멍 (꼭짓점마다)
phi = lambda k: 30 + 60 * k


def sec(k, u, v):
    a = math.radians(phi(k)); return round(u * math.cos(a) - v * math.sin(a), 3), round(-(u * math.sin(a) + v * math.cos(a)), 3)


SCREWS = [(round(SCREW_R * math.cos(math.radians(60 * k)), 3), round(-SCREW_R * math.sin(math.radians(60 * k)), 3)) for k in range(6)]
TOOL, TOOL_D = [(-36.5, 0), (36.5, 0)], 1.152                          # 조립 기계가 보드를 잡는 구멍. JLCPCB가 아무 데나 뚫지 않게 우리가 넣고, 주문할 때 Tooling holes를 Added by Customer로 고른다
norm = lambda a: round((a + 180) % 360 - 180, 3)
def wing(k, r, off): a = math.radians(60 * k); return round(r * math.cos(a) - off * math.sin(a), 3), round(-(r * math.sin(a) + off * math.cos(a)), 3)          # 날개 k의 면에서 반시계로 off만큼
FIX = {f"J{k + 3}": (*wing(k, g.RC, -g.HEAD_Y), 60 * k, False) for k in range(6)}          # 날개의 핀헤더는 앞면(시계 방향 쪽)에 있다
USB_K, SW_K, BTN_K, ESP_K, BAT_K, BUZ_K = 4, 3, 0, 1, 5, 2; CORE_D, CORE_FREE = 3.2, 3.6          # 중심 기둥을 잡는 M3 나사 구멍과 나사 머리 자리
OUT, IN = -90, 90                                                  # 풋프린트의 위쪽(-y)이 바깥을 보는 각, 안쪽을 보는 각
FIX["U4"] = (*sec(ESP_K, 29.3, 0), phi(ESP_K) + OUT, False)       # 안테나가 보드 끝
FIX["J1"] = (*sec(USB_K, 39.6, 0), phi(USB_K) + IN, False)
FIX["U1"] = (*sec(USB_K, 22.0, -2.0), phi(USB_K) + OUT, False)
FIX["SW1"] = (*sec(SW_K, 40.1, 0), phi(SW_K) + IN, False)
FIX["SW2"] = (*sec(BTN_K, 40.2, -3.6), phi(BTN_K) + OUT, False)
FIX["SW3"] = (*sec(BTN_K, 40.2, 3.6), phi(BTN_K) + OUT, False)
BV = -2.4; CABLE = (BAT_K, 12.8, -2.0, 4.8, 5.2)                    # 배터리 전선이 올라오는 구멍: 가운데 u, v와 크기. 점퍼핀(2.6 x 2.6)이 하나씩 지나간다
FIX["J2"] = (*sec(BAT_K, 39.0, BV), phi(BAT_K) + IN, False)       # 입구가 구멍 쪽을 본다. 입구는 u = 27.95
FIX["BZ1"] = (*sec(BUZ_K, 31.5, 0), phi(BUZ_K) + OUT, False)
FIX["D2"] = (*sec(USB_K, 40.2, -7.6), phi(USB_K), False); FIX["D16"] = (*sec(USB_K, 40.2, 7.6), phi(USB_K), False)         # 충전 표시등(빨강)과 다 찼다는 표시등(초록)은 USB 구멍 옆으로 보인다
LAMP = {ESP_K: (32.6, 12.0)}                                        # 안테나 옆은 안쪽으로 당긴다
lamps = [(k, u, s * v) for k in range(6) for u, v in [LAMP.get(k, (35.5, 13.0))] for s in (-1, 1)]

nets, comps = netlist("Base")
pin_net = {p: n for n, s in nets.items() for p in s}
fp = {r: comps[r][1] for r in comps}


def pads_of(ref, pos):
    ps, c = fplib.placed(fp[ref], *pos); return ps, c


# 랜턴 LED: 데이터가 반시계로 돌 때 선이 짧은 방향
SCREW_FREE = [Point(p).buffer(5.5) for p in SCREWS]                # 금테의 나사 기둥이 윗면을 누르는 자리
WALL = [Polygon([wing(k, 22.6, -1.9), wing(k, 41, -1.9), wing(k, 41, 1.9), wing(k, 22.6, 1.9)]) for k in range(6)]          # 눈언덕 조각의 옆벽이 서는 자리
prev = None
for i, (k, u, v) in enumerate(lamps):
    best = None
    for rot in (phi(k) - 90, phi(k) + 90, phi(k), phi(k) + 180):
        pos = (*sec(k, u, v), rot, False); ps, cy = pads_of(f"D{i + 3}", pos); p = {q["n"]: (q["x"], q["y"]) for q in ps}; nx = sec(*lamps[(i + 1) % LAMPS])
        if any(cy.intersects(s) for s in SCREW_FREE + WALL) or cy.distance(pads_of("U4", FIX["U4"])[1]) < .3: continue
        c = (math.dist(prev, p["4"]) if prev else 0) + math.dist(p["2"], nx)
        if best is None or c < best[0]: best = (c, pos, p["2"])
    FIX[f"D{i + 3}"] = best[1]; prev = best[2]

# ---------- 막힌 곳 (윗면)
ANT = affinity.rotate(box(-13, -44.0, 13, -36.2), -(phi(ESP_K) - 90), origin=(0, 0))          # 안테나 근처는 구리와 부품을 두지 않는다
poly = lambda k, u0, u1, v0, v1: Polygon([sec(k, u0, v0), sec(k, u0, v1), sec(k, u1, v1), sec(k, u1, v0)])
HOLE = poly(CABLE[0], CABLE[1] - CABLE[3] / 2, CABLE[1] + CABLE[3] / 2, CABLE[2] - CABLE[4] / 2, CABLE[2] + CABLE[4] / 2)
solid = SCREW_FREE + [Point(0, 0).buffer(8.9), HOLE.buffer(.6)] + [Point(p).buffer(1.2) for p in TOOL]           # 가운데는 중심 기둥의 발이 선다
solid += WALL
solid += [poly(k, 38.8, 41, s * 10.4, s * 24) for k in range(6) for s in (-1, 1)]          # 눈언덕의 바깥벽
solid += [poly(BAT_K, 22.6, 27.8, min(a, b), max(a, b)) for s in (-1, 1) for a, b in [(BV + s * 2.9, BV + s * 7.2)]]          # 배터리 +, - 글자 자리
# 플러그가 꽂히는 길: 커넥터 입구에서 가운데 쪽으로. (커넥터, 창문 번호, 입구의 u, 가운데 v, 길이, 폭)
PLUGS = [("J2", BAT_K, 27.95, BV, 15.0, 5.8)]          # 점퍼핀의 검은 몸통은 14 mm
solid += [poly(k, u - n, u, v - w / 2, v + w / 2) for _, k, u, v, n, w in PLUGS]
court = {r: pads_of(r, pos)[1] for r, pos in FIX.items()}
inside = prep(HEX.buffer(-(AP - 40.6)))                                # 금테의 턱이 덮는 자리에는 작은 부품을 두지 않는다

# ---------- 작은 부품
POUR = {"GND", "VLED"}
NEAR = [("C1", "1", "U1", "4", 3), ("C3", "1", "U1", "5", 4), ("C12", "1", "U4", "1", 5), ("C11", "1", "U4", "1", 3), ("C10", "1", "U4", "2", 1), ("C6", "1", "U3", "1", 4), ("C7", "1", "U3", "5", 4), ("C9", "1", "Q3", "3", 2), ("C26", "1", "Q3", "3", 1), ("C4", "1", "D1", "1", 2), ("C5", "1", "Q3", "2", 2),
        ("C8", "2", "Q3", "1", 2), ("R4", "1", "U1", "2", 3), ("C25", "1", "U4", "18", 2), ("C27", "1", "U4", "17", 2), ("D15", "1", "BZ1", "1", 2), ("R3", "1", "Q2", "1", 2), ("D17", "1", "J1", "A4", 2), ("C2", "1", "U2", "5", 4), ("C2", "2", "U2", "6", 2), ("R7", "2", "U2", "5", 1)]
NEAR += [(f"C{i + 13}", "1", f"D{i + 3}", "1", 5) for i in range(LAMPS)]
NETW = {"VBUS": 2.5, "/SYS": 3, "/VBAT": 3, "/CELL+": 3, "/CELL-": 3, "/CELL_D": .5, "+3V3": .6, "/BZ-": 2, "/USB_D+": 2.5, "/USB_D-": 2.5, "/LAMP": 1.5}
ORDER = [f"C{i + 13}" for i in range(LAMPS)] + "U5 D17 D1 C1 C3 R4 Q2 R3 C4 Q1 Q7 U2 C2 R7 R25 Q8 R29 R31 R30 R27 R28 U3 C6 C7 Q3 C5 C8 C9 C26 Q4 R11 R12 R9 R1 R2 R8 R26 C12 C11 C10 R13 Q6 D15 R10 Q5 R22 R5 R6 R14 R15 C25 R23 R24 C27 R16 R17 R18 R19 R20 R21".split()
assert set(ORDER) | set(FIX) == set(comps), (set(comps) - set(ORDER) - set(FIX))
HOME = {"Q7": (BAT_K, 26.07, 9.85, 40), "U2": (BAT_K, 29.36, 7.14, 40), "C2": (BAT_K, 31.71, 9.07, 40), "R25": (BAT_K, 30.86, 4.54, 40), "Q1": (BAT_K, 21.98, -19.07, 40), "R27": (BAT_K, 18.31, -17.72, 40), "R28": (BAT_K, 23.48, -21.66, 40), "R7": (BAT_K, 20.23, -16.03, 40), "U5": (BAT_K, 16.05, -24.8, 40), "R1": (BAT_K, 19.4, -24.6, 40), "R2": (BAT_K, 15.17, -21.27, 40), "R14": (BAT_K, 2.87, -17.97, 40), "R15": (BAT_K, 3.35, -14.81, 40), "R23": (BAT_K, 7.2, -15.47, 40), "R24": (BAT_K, 6.82, -12.81, 40), "D17": (BAT_K, 15.63, -29.08, 40), "Q8": (BAT_K, 36.74, 7.36, 20), "Q2": (USB_K, 24, 9, .6), "U3": (SW_K, 31, 0, .6), "Q3": (SW_K, 20, 0, .6)}          # 있으면 좋은 자리와 끌어당기는 힘. 40으로 당긴 것은 전류 길(비아 하나에 1 A 아래)이 잘 나온 자리를 그대로 지킨다
place = dict(FIX); xy = {}


def setpads(ref): xy[ref] = {}; [xy[ref].setdefault(q["n"], []).append((q["x"], q["y"])) for q in pads_of(ref, place[ref])[0]]
for r in place: setpads(r)


def cost(ref, P):
    """이 부품을 놓았을 때 이미 놓인 부품까지의 선 길이."""
    c = 0
    for n, pts in P.items():
        net = pin_net.get(f"{ref}.{n}")
        if net is None or net in POUR: continue
        o = [q for p in nets[net] for rr, pn in [p.split(".")] if rr != ref and rr in xy for q in xy[rr].get(pn, [])]
        if o: c += NETW.get(net, 1) * min(math.dist(a, b) for a in pts for b in o)
    for a, pa, b, pb, w in NEAR:
        if a == ref and b in xy: c += w * min(math.dist(p, q) for p in P[pa] for q in xy[b][pb])
        elif b == ref and a in xy: c += w * min(math.dist(p, q) for p in P[pb] for q in xy[a][pa])
    return c


grid = [(x, y) for x in np.arange(-48, 48.1, .5) for y in np.arange(-43, 43.1, .5) if HEX.contains(Point(x, y))]
shape0 = {}
def variants(ref):
    if fp[ref] not in shape0:
        shape0[fp[ref]] = [(rot, *[(lambda ps, c: ({n: [(q["x"], q["y"]) for q in ps if q["n"] == n] for n in {q["n"] for q in ps}}, c))(*fplib.placed(fp[ref], 0, 0, rot, False))][0]) for rot in ((0, 90, 180, -90))]
    return shape0[fp[ref]]


def best(ref):
    others = [c for r, c in court.items() if r != ref and c is not None]; block = unary_union(others + solid + [ANT]); pb = prep(block.buffer(.08)); cand = []
    for rot, P, c in variants(ref):
        A = np.array([(x, y) for x, y in grid])
        for x, y in grid:
            Q = {n: [(a + x, b + y) for a, b in pts] for n, pts in P.items()}; k = cost(ref, Q)
            if ref in HOME: k += HOME[ref][3] * math.dist((x, y), sec(*HOME[ref][:3]))
            cand.append((k, x, y, rot, c))
    cand.sort(key=lambda t: t[0])
    for k, x, y, rot, c in cand:
        s = affinity.translate(c, x, y)
        if inside.contains(s) and not pb.intersects(s.buffer(.35) if ref[0] in "UQ" else s): return k, (round(x, 3), round(y, 3), rot, False), s
    raise SystemExit(f"자리가 없음: {ref}")


for turn in range(4):
    tot = 0
    for ref in ORDER:
        if turn: court.pop(ref, None); old = xy.pop(ref)
        k, pos, s = best(ref); place[ref] = pos; court[ref] = s; setpads(ref); tot += k
    print(f"배치 {turn + 1}번째: 선 길이 점수 {tot:.0f}", flush=True)
autograph = sign.slit(affinity.translate(affinity.scale(sign.shape(width=46), -1, -1, origin=(0, 0)), *sec(4, 24.5, 0)))          # 아랫면의 사인. 뒤에서 봐야 바로 읽힌다
(PROJECT / "02_Hardware/Electrical/Base").mkdir(exist_ok=True)
(PROJECT / "02_Hardware/Electrical/Base/placement.json").write_text(json.dumps(dict(place=place, screws=SCREWS, screw_d=SCREW_D, tool=TOOL, tool_d=TOOL_D, core_d=CORE_D, core_free=CORE_FREE, sign=autograph, plugs=[list(q) for q in PLUGS], cable=list(CABLE), hole=[list(q) for q in HOLE.exterior.coords[:-1]], R=R, ant=list(ANT.exterior.coords)), indent=0), encoding="utf8")
if len(sys.argv) > 1:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    f, a = plt.subplots(figsize=(15, 13)); x, y = HEX.exterior.xy; a.plot(x, y, "k")
    for r, pos in place.items():
        ps, c = pads_of(r, pos); c = court.get(r) or c
        x, y = c.exterior.xy; a.fill(x, y, color="#cfe3d6" if r in FIX else "#f2e2c0", ec="k", lw=.5)
        for q in ps:
            x, y = q["shape"].exterior.xy if q["shape"].geom_type == "Polygon" else ([], []); a.fill(x, y, color={"GND": "#2a7", "VLED": "#c33"}.get(pin_net.get(f"{r}.{q['n']}"), "#46c" if q["n"] else "#999"))
        a.text(pos[0], pos[1], r, fontsize=8, ha="center", va="center", weight="bold")
    for p in SCREWS: a.add_patch(plt.Circle(p, 1.6, color="#888"))
    for s in solid: x, y = s.exterior.xy; a.plot(x, y, color="#c84", lw=.8)
    x, y = ANT.exterior.xy; a.plot(x, y, "r--"); a.invert_yaxis(); a.set_aspect("equal"); f.savefig(sys.argv[1], dpi=80, bbox_inches="tight")
