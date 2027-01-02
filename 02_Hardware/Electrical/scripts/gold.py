"""트리 보드의 은장식: 별 테두리, 가지 아랫단의 테, 가지마다 늘어뜨린 은구슬 줄.

구리를 드러내면 표면 처리(무연 HASL)의 주석이 덮여 은색이 된다. 돈이 더 들지 않는 장식이다.
아무 데도 이어지지 않은 구리라서 만져도 괜찮다. 배선이 끝난 뒤 빈자리에만 놓는다. 결과는 02_Hardware/Electrical/Tree/gold.json.
"""
import json, math, pathlib, subprocess, sys, tempfile
import numpy as np, shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union
import geometry as g, sign
from kisch import KICAD
from shapely import affinity

ROOT = pathlib.Path(__file__).resolve().parents[3]
GAP, BEAD, PITCH, DOT = .20, 1.15, 1.95, .28                                    # 다른 구리와의 간격, 구슬 지름, 구슬 간격, LED 방향 점의 반지름
BODY = {"S": (2.3, 2.3), "B": (5.7, 5.5), "C": (1.5, .9), "K": (2.8, 1.7)}
flip = lambda p: shapely.transform(p, lambda q: q * [1, -1])


def swags():
    """가지마다 늘어뜨릴 수 있는 곡선들. 중심 쪽 높이, 바깥 끝, 처진 정도를 바꿔 본다."""
    for (R, z), (nr, nz) in g.BOUGHS:
        c = []
        for u in np.arange(.12, .80, .04):
            for e, v in ((3.2, 2.6), (3.2, 4.2), (.30 * R, 5.5), (.45 * R, 9)):
                for sag in (.06, .12, .18, .24):
                    a, b = np.array([2.95, z + u * (nz - z) + 1]), np.array([R - e, z + v]); w = b[0] - a[0]
                    if w < 5 or b[1] > a[1] + 1: continue
                    m = (a + b) / 2 + [0, -sag * w * 1.6]; s = np.linspace(0, 1, 60)[:, None]; c.append(LineString((1 - s) ** 2 * a + 2 * s * (1 - s) * m + s ** 2 * b))
        yield c


def keep_copper(D, l, shapes, beads):
    """금장식이 채운 구리(앞면 GND, 뒷면 VLED)를 끊으면, 끊긴 곳에서 가장 가까운 조각을 뺀다."""
    net = ("GND", "VLED")[l]; pour = Polygon(D["pour"]).buffer(0); own, other, mine = [], [], []; pn = {"S": {"1": "o", "2": "GND", "3": "i", "4": "VLED"}, "B": {"1": "VLED", "2": "o", "3": "GND", "4": "i"}, "C": {"1": "VLED", "2": "GND"}, "K": {"1": "VLED", "2": "GND"}}; sz = dict(S=(.7, .66), B=(1.5, .9), C=(.56, .62), K=(1.0, 1.45))
    for q in D["tracks"]:
        if q["layer"] == l: (own if q["net"] == net else other).append(LineString(q["pts"]).buffer(q["w"] / 2))
    for q in D["vias"]: (own if q["net"] == net else other).append(Point(q["at"]).buffer(.25))
    for q in D["parts"]:
        if q["layer"] != l: continue
        w, h = sz[q["kind"]] if q["rot"] % 180 == 0 else sz[q["kind"]][::-1]
        for n, (x, y) in q["pads"].items(): (own if pn[q["kind"]][str(n)] == net else other).append(box(x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        if q["kind"] == "C": mine += [box(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for n, (x, y) in q["pads"].items() if pn[q["kind"]][str(n)] == net]
    base = pour.difference(unary_union([q.buffer(.155) for q in other])); line = flip(g.HALF.buffer(-.6)); line = max(getattr(line, "geoms", [line]), key=lambda q: q.area).exterior; chunks = []
    for s in shapes:                                                  # 긴 테두리는 3 mm 토막으로
        c = [p for p in (line.interpolate(d) for d in np.arange(0, line.length, 3.0)) if s.buffer(.3).contains(p)]
        chunks += [q for cell in shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint(c), extend_to=s.buffer(5))) for q in shapely.get_parts(cell.intersection(s)) if q.area > .01] if len(c) > 1 else [s]
    items = [(q, "c") for q in chunks] + [(p.buffer(BEAD / 2), p) for p in beads]

    ring = unary_union([q.buffer(.2, join_style=2) for q in mine]); legs = []                        # 패드와 채운 구리를 잇는 살: (살, 살 끝이 닿아야 할 구리)
    for q in mine:
        x0, y0, x1, y1 = q.bounds; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        legs += [(box(x1, cy - .15, x1 + .3, cy + .15), box(x1 + .22, cy - .14, x1 + .3, cy + .14)), (box(x0 - .3, cy - .15, x0, cy + .15), box(x0 - .3, cy - .14, x0 - .22, cy + .14)),
                 (box(cx - .15, y1, cx + .15, y1 + .3), box(cx - .14, y1 + .22, cx + .14, y1 + .3)), (box(cx - .15, y0 - .3, cx + .15, y0), box(cx - .14, y0 - .3, cx + .14, y0 - .22))]
    leg, toe = (np.array(v, object) for v in zip(*legs))

    def label(gold):
        """같은 넷의 패드, 비아, 선마다 어느 구리 덩어리에 속하는지. 패드는 KiCad처럼 가는 살 네 개로만 이어진다."""
        cut = base.difference(unary_union([q.buffer(.19) for q, _ in gold])) if gold else base; body = cut.difference(ring).buffer(-.11).buffer(.11); shapely.prepare(body); comp = shapely.get_parts(unary_union([body, *leg[shapely.contains(body, toe)]] + own)); tr = shapely.STRtree(comp); return [int(tr.query(s.representative_point(), predicate="intersects")[0]) for s in own]

    first = label([]); drop = 0
    while True:
        now = label(items); seen, broken = {}, None
        for s, f, n in zip(own, first, now):                          # 장식이 없을 때 이어져 있던 것은 그대로 이어져 있어야 한다
            if f not in seen: seen[f] = {}
            seen[f].setdefault(n, []).append(s)
        for f, m in seen.items():
            if len(m) > 1: broken = min(m.values(), key=len)[0]; break
        if broken is None: break
        k = min(range(len(items)), key=lambda k: items[k][0].distance(broken)); items.pop(k); drop += 1
    print(f"   {net} 면: 구리를 지키려고 뺀 조각 {drop}개", flush=True); return [q for q, k in items if isinstance(k, str)], [k for q, k in items if not isinstance(k, str)]


def place_sign(l, H, no):
    """사인(흰 글자)이 부품, 비아, 장식을 피해 들어갈 자리를 찾는다. 나무 아래쪽일수록, 가지를 따라 기울수록 좋다. 뒷면에서는 좌우를 뒤집어야 바로 읽힌다."""
    ok = H.buffer(-.6).difference(no); shapely.prepare(ok); best = None
    for w in (17, 15.5, 14, 12.5, 11):
        s = sign.shape(width=w); s = s if l else s                    # 좌표의 y는 아래쪽이라 위아래를 뒤집는다
        for ang in range(-40, 41, 5):
            q = affinity.scale(affinity.rotate(s, ang, origin=(0, 0)), -1 if l else 1, -1, origin=(0, 0)); hull = q.buffer(.12)
            for z in np.arange(26, 110, .5):
                for x in np.arange(6, 40, .5):
                    c = affinity.translate(hull, x, -z)
                    if ok.contains(c): k = w - .03 * z - .01 * abs(ang); best = max(best or (-9,), (k, w, ang, x, z), key=lambda b: b[0])
        if best: break
    assert best, "사인이 들어갈 자리가 없음"; _, w, ang, x, z = best; print(f"   사인: {'뒷면' if l else '앞면'} 폭 {w} mm, 자리 r {x:.0f} 높이 {z:.0f}, 기울기 {ang}도", flush=True)
    return sign.slit(affinity.translate(affinity.scale(affinity.rotate(sign.shape(width=w), ang, origin=(0, 0)), -1 if l else 1, -1, origin=(0, 0)), x, -z))


def build():
    D = json.loads((ROOT / "02_Hardware/Electrical/Tree/layout.json").read_text(encoding="utf8")); L = g.leds(); cap = iter(g.caps(L)); domes = unary_union([Point(r, -z).buffer(g.CAP_D[next(cap)] / 2 + .1) for r, z, k in L if k == "B"]); out = []
    H = flip(g.HALF); hidden = box(-5, -(g.FOOT[1] + 5), 60, 10); slot = unary_union([box(-5, -(g.CORE_TOP + 1.5), g.CORE_R + .3, 10), box(-5, -200, g.EDGE + .9, 10)])                  # 눈언덕 밑, 기둥 홈 속, 안쪽 가장자리
    for l in (0, 1):
        cu = unary_union([LineString(t["pts"]).buffer(t["w"] / 2) for t in D["tracks"] if t["layer"] == l] + [Point(v["at"]).buffer(.25) for v in D["vias"]]); parts = []
        pads = []
        for p in D["parts"]:
            if p["layer"] != l: continue
            w, h = BODY[p["kind"]] if p["rot"] % 180 == 0 else BODY[p["kind"]][::-1]; parts.append(box(p["x"] - w / 2, p["y"] - h / 2, p["x"] + w / 2, p["y"] + h / 2))
            pw = dict(S=.36, B=.76, C=.32, K=.75)[p["kind"]]; pads += [Point(q).buffer(pw, cap_style=3) for q in p["pads"].values()]
        silk = unary_union([Polygon(s).buffer(0) for s in D["silk"][l]]); solid = unary_union([cu.buffer(GAP)] + [q.buffer(.48) for q in pads] + [q.buffer(.15) for q in parts]); no = unary_union([solid, hidden, slot]); shapes = []
        star = flip(g.star_shape()).buffer(.9); body = H.difference(star)
        # 1) 별 테두리: 흰 실크 바깥쪽
        ring = H.buffer(-.35).difference(H.buffer(-1.0)).intersection(star).intersection(box(-5, -200, 60, -(g.TOP - .6))).difference(no); shapes += [q for q in getattr(ring.buffer(-.12).buffer(.12), "geoms", [ring]) if q.area > .5]
        # 2) 가지 아랫단과 줄기의 금테: 눈이 없는 가장자리만
        edge = H.buffer(-.35).difference(H.buffer(-.85)).difference(star).difference(silk.buffer(.35)).difference(no).buffer(-.12).buffer(.12); shapes += [q for q in getattr(edge, "geoms", [edge]) if q.area > .9]
        # 3) 금구슬 줄
        fixed = unary_union([no, silk.buffer(.2)] + [q.buffer(.45) for q in shapes]); behind = unary_union([domes] + parts); ok = H.buffer(-.55 - BEAD / 2); free = ok.difference(fixed.buffer(BEAD / 2)).difference(domes.buffer(BEAD / 2)); shapely.prepare(free); beads = []
        for curves in swags():
            best = None
            for s in map(flip, curves):
                n = int(s.length / PITCH)
                for d0 in np.linspace(0, s.length - n * PITCH, 4):
                    p = [s.interpolate(d0 + k * PITCH) for k in range(n + 1)]; good = [free.contains(q) for q in p]; hid = [not u and behind.buffer(.5).contains(q) for u, q in zip(good, p)]; bad = sum(not u and not h for u, h in zip(good, hid))
                    runs = sum(u and not w for u, w in zip(good, [False] + good)); score = sum(good) - 2.2 * bad - .8 * sum(hid) - 1.0 * runs
                    if sum(good) >= 3 and (best is None or score > best[0]): best = (score, [q for q, u in zip(p, good) if u])
            if best: beads += [q for q in best[1] if all(q.distance(w) > BEAD + .3 for w in beads)]
        chunks, dots = keep_copper(D, l, shapes, beads); shapes = [q for s in [unary_union(chunks).buffer(.12).buffer(-.12)] for q in getattr(s, "geoms", [s]) if q.area > .4]; beads = dots
        gold = unary_union(shapes + [p.buffer(BEAD / 2) for p in beads]).buffer(.16); white = []
        for s in D["silk"][l]:                                        # 흰 칠은 금장식에서 떨어뜨린다
            d = Polygon(s).buffer(0).difference(gold).buffer(-.08).buffer(.08); white += [[[round(x, 3), round(y, 3)] for x, y in q.exterior.coords[:-1]] for q in getattr(d, "geoms", [d]) if q.area > .25]
        autograph = place_sign(l, H, unary_union([gold, silk.buffer(.25), hidden, slot, domes] + [q.buffer(.2) for q in pads] + [q.buffer(.1) for q in parts] + [Point(v["at"]).buffer(.3) for v in D["vias"]]))
        out.append(dict(sign=autograph, poly=[[[round(x, 3), round(y, 3)] for x, y in q.simplify(.01).exterior.coords[:-1]] for q in shapes if q.geom_type == "Polygon"], bead=[[round(p.x, 3), round(p.y, 3)] for p in beads], silk=white))
    return dict(bead_d=BEAD, side=out)


def marks(d):
    """LED마다 실물에 있는 표시(작은 LED는 초록 표시가 있는 쪽, 큰 LED는 잘린 모서리) 바로 옆에 흰 점을 찍는다. 거꾸로 놓인 LED를 눈으로 잡기 위한 것이다."""
    D = json.loads((ROOT / "02_Hardware/Electrical/Tree/layout.json").read_text(encoding="utf8")); H = flip(g.HALF).buffer(-.35 - DOT); none = []
    for l, s in enumerate(d["side"]):
        pad = []
        for p in D["parts"]:
            if p["layer"] != l: continue
            w, h = dict(S=(.7, .66), B=(1.5, .9), C=(.56, .62), K=(1.0, 1.45))[p["kind"]]; w, h = (w, h) if p["rot"] % 180 == 0 else (h, w); pad += [box(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for x, y in p["pads"].values()]
        name = unary_union([Polygon(q).buffer(0) for q in s["sign"]]); no = unary_union([q.buffer(.17) for q in pad] + [Polygon(q).buffer(0).buffer(.17) for q in s["poly"]] + [Point(q).buffer(BEAD / 2 + .17) for q in s["bead"]] + [name.buffer(.2)]); dots = []
        for p in D["parts"]:
            if p["layer"] != l or p["kind"] not in "SB": continue
            c = np.array([p["x"], p["y"]]); q = {k: np.array(v) for k, v in p["pads"].items()}; unit = lambda v: v / np.hypot(*v)
            if p["kind"] == "S": u = unit((q["1"] + q["2"]) / 2 - c); v = unit(q["2"] - q["1"]); C = [(a, b) for a in (1.45, 1.6, 1.8, 2.0, 2.2) for b in (0, .15, -.15, .3, -.3, .45, -.45)]          # 1번(DOUT)과 2번(GND) 사이
            else: u = unit(q["3"] - q["2"]); v = unit(q["3"] - q["4"]); C = [(2.8, 2.7), (3.1, 2.65), (2.45, 2.95), (2.6, 3.1), (3.4, 2.6), (2.2, 3.1), (3.0, 3.0), (3.4, 2.9), (2.2, 3.4)]                                          # 3번(GND) 모서리
            at = next(((Point(c + a * u + b * v), r) for r in (DOT, .2) for a, b in C if H.contains(Point(c + a * u + b * v)) and not no.intersects(Point(c + a * u + b * v).buffer(r))), None)          # 자리가 모자라면 조금 작은 점(지름 0.4 mm)
            if at is None: none.append(p["ref"])
            else: dots.append(at)
        cut = unary_union([q.buffer(r + .25) for q, r in dots]); white = [r for q in s["silk"] for r in shapely.get_parts(Polygon(q).buffer(0).difference(cut).buffer(-.08).buffer(.08)) if r.area > .25]          # 눈 위에서는 둘레를 비워 점이 보이게
        s["silk"] = [[[round(x, 3), round(y, 3)] for x, y in r.exterior.coords[:-1]] for q in white for r in sliced(q)]; s["dot"] = [[round(q.x, 3), round(q.y, 3), r] for q, r in dots]
    print(f"   LED 방향 점 {[len(s['dot']) for s in d['side']]}개, 자리가 없어 못 찍은 LED {none}"); return d


def sliced(q):
    """구멍이 있는 모양을 구멍마다 세로로 잘라 구멍 없는 조각들로 만든다."""
    if not q.interiors: return [q]
    x = Polygon(q.interiors[0]).centroid.x; a = q.bounds; return [r for c in (box(a[0] - 1, a[1] - 1, x + .01, a[3] + 1), box(x - .01, a[1] - 1, a[2] + 1, a[3] + 1)) for p in shapely.get_parts(q.intersection(c)) if p.geom_type == "Polygon" and p.area > .01 for r in sliced(p)]


if __name__ == "__main__":
    d = build(); out = ROOT / "02_Hardware/Electrical/Tree/gold.json"
    for turn in range(40):                                            # KiCad가 실제로 채운 구리에서 끊긴 곳이 있으면 그 옆 장식을 더 뺀다
        out.write_text(json.dumps(d), encoding="utf8"); subprocess.run([str(KICAD / "bin/python.exe"), str(pathlib.Path(__file__).with_name("gen_tree_pcb.py"))], check=True, capture_output=True); f = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_gold.json"
        subprocess.run([str(KICAD / "bin/kicad-cli.exe"), "pcb", "drc", "--severity-all", "--format", "json", "-o", str(f), str(ROOT / "02_Hardware/Electrical/Tree/Tree.kicad_pcb")], check=True, capture_output=True); bad = json.loads(f.read_text(encoding="utf8"))["unconnected_items"]; f.unlink()
        if not bad: break
        for s in [s for v in bad for s in v["items"] if not s["description"].startswith(("영역", "Zone"))]:          # 영역의 좌표는 끊긴 자리가 아니라 시작점이라 쓰지 않는다
            l = 0 if "GND" in s["description"] else 1; c = Point(s["pos"]["x"] - 100, s["pos"]["y"] - 170); g0 = d["side"][l]; P = [Polygon(q) for q in g0["poly"]]
            near = min([(q.distance(c), nearest_points(q, c)[0]) for q in P] + [(Point(b).distance(c), Point(b)) for b in g0["bead"]], key=lambda q: q[0])[1]; hole = near.buffer(1.6); g0["bead"] = [b for b in g0["bead"] if not hole.contains(Point(b))]
            g0["poly"] = [[[round(x, 3), round(y, 3)] for x, y in r.exterior.coords[:-1]] for q in P for r in shapely.get_parts(q.difference(hole)) if r.area > .3]
    else: sys.exit("금장식 때문에 끊긴 구리가 남음")
    out.write_text(json.dumps(marks(d)), encoding="utf8"); subprocess.run([str(KICAD / "bin/python.exe"), str(pathlib.Path(__file__).with_name("gen_tree_pcb.py"))], check=True, capture_output=True)
    print(f"   KiCad로 확인하며 다시 뺀 횟수 {turn}"); print("금장식: 테두리 조각 %s개, 구슬 %s개 (반쪽 앞면, 뒷면)" % tuple([len(s[k]) for s in d["side"]] for k in ("poly", "bead")))
    if len(sys.argv) > 1:                                             # 그림으로 확인
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        D = json.loads((ROOT / "02_Hardware/Electrical/Tree/layout.json").read_text(encoding="utf8")); f, ax = plt.subplots(1, 2, figsize=(13, 20)); H = g.HALF
        for l, a in enumerate(ax):
            a.set_aspect("equal"); a.axis("off"); a.fill(*zip(*[(x, z) for x, z in H.exterior.coords]), color="#0c4a2c")
            for s in d["side"][l]["silk"] + d["side"][l]["sign"]: a.fill(*zip(*[(x, -y) for x, y in s]), color="white")
            for s in d["side"][l]["poly"]: a.fill(*zip(*[(x, -y) for x, y in s]), color="#e0b040")
            for x, y in d["side"][l]["bead"]: a.add_patch(plt.Circle((x, -y), BEAD / 2, color="#e0b040"))
            for x, y, r in d["side"][l]["dot"]: a.add_patch(plt.Circle((x, -y), r, color="#ff60a0"))
            for t in D["tracks"]:
                if t["layer"] == l: a.plot(*zip(*[(x, -y) for x, y in t["pts"]]), color="#1c6a42", lw=1.5)
            for p in D["parts"]:
                if p["layer"] == l: w, h = BODY[p["kind"]] if p["rot"] % 180 == 0 else BODY[p["kind"]][::-1]; a.add_patch(plt.Rectangle((p["x"] - w / 2, -p["y"] - h / 2), w, h, color="#f5f0dc" if p["kind"] in "SB" else "#a08060"))
        f.tight_layout(); f.savefig(sys.argv[1], dpi=60)
