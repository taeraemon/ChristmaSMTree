"""받침과 트리 보드에서 큰 전류가 흐르는 길의 저항을 구한다. KiCad가 채운 구리를 0.1 mm 격자 저항망으로 풀어서 잰다.

두 단계로 돈다: KiCad 파이썬으로 구리를 꺼내고(--dump), 일반 파이썬으로 푼다.
"""
import json, math, os, pathlib, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kisch import KICAD, PROJECT
TMP = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_copper.json"

if "--dump" in sys.argv:
    import pcbnew
    n = sys.argv[sys.argv.index("--dump") + 1]; CY = dict(Base=100, Tree=170)[n]; b = pcbnew.LoadBoard(str(PROJECT / f"02_Hardware/Electrical/{n}/{n}.kicad_pcb")); mm = pcbnew.ToMM; out = {}
    def add(net, l, pts): out.setdefault(net, {}).setdefault(l, []).append(pts)
    ch = lambda o: [(mm(o.CPoint(i).x) - 100, mm(o.CPoint(i).y) - CY) for i in range(o.PointCount())]
    for z in b.Zones():
        if z.GetIsRuleArea(): continue
        l = z.GetLayer(); s = z.GetFilledPolysList(l)
        for i in range(s.OutlineCount()): add(z.GetNetname(), 0 if l == pcbnew.F_Cu else 1, [ch(s.Outline(i))] + [ch(s.Hole(i, k)) for k in range(s.HoleCount(i))])
    tr = [(t.GetNetname(), "via", mm(t.GetPosition().x) - 100, mm(t.GetPosition().y) - CY) if t.GetClass() == "PCB_VIA" else (t.GetNetname(), 0 if t.GetLayer() == pcbnew.F_Cu else 1, mm(t.GetStart().x) - 100, mm(t.GetStart().y) - CY, mm(t.GetEnd().x) - 100, mm(t.GetEnd().y) - CY, mm(t.GetWidth())) for t in b.GetTracks()]
    TMP.write_text(json.dumps(dict(poly=out, tracks=tr))); sys.exit()

import numpy as np, shapely
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import fplib
from kisch import netlist

RS, RVIA, H = .49e-3, 1.3e-3, .1                                     # 1 oz 구리 면저항(옴/칸), 비아 하나(옴), 격자(mm)
def copper(n): subprocess.run([str(KICAD / "bin/python.exe"), __file__, "--dump", n], check=True, stderr=subprocess.DEVNULL); c = json.loads(TMP.read_text()); TMP.unlink(); return c


C = copper("Base")
PL = json.loads((PROJECT / "02_Hardware/Electrical/Base/placement.json").read_text(encoding="utf8"))["place"]; comps = netlist("Base")[1]


def pad(name):
    ref, n = name.split("."); back = PL[ref][3]; return [(q["shape"], (0, 1) if q["thru"] else (1 if back else 0,)) for q in fplib.placed(comps[ref][1], *PL[ref])[0] if q["n"] == n and q["copper"]]


def resistance(net, a, b, C=C, pad=pad, mid=0, half=50, thru=True):
    """a 패드들과 b 패드들 사이 저항 (mΩ). mid: 격자의 y 중심."""
    g = np.arange(-half, half + H / 2, H); X, Y = np.meshgrid(g, g + mid); n = len(g); cu = [np.zeros((n, n), bool) for _ in (0, 1)]
    for l, ps in C["poly"].get(net, {}).items():
        for p in ps: cu[int(l)] |= shapely.contains_xy(Polygon(p[0], p[1:]).buffer(0), X, Y)
    for t in C["tracks"]:
        if t[0] == net and t[1] != "via": cu[t[1]] |= shapely.contains_xy(LineString([t[2:4], t[4:6]]).buffer(t[6] / 2), X, Y)
    for s, ls in [q for nm in a + b for q in pad(nm)]:
        for l in ls: cu[l] |= shapely.contains_xy(s, X, Y)
    idx = -np.ones((2, n, n), np.int64); m = np.stack(cu); idx[m] = np.arange(m.sum()); N = int(m.sum()); I, J, V = [], [], []
    def link(p, q, gk): I.extend([p, q, p, q]); J.extend([p, q, q, p]); V.extend([np.full(len(p), gk)] * 2 + [np.full(len(p), -gk)] * 2)
    I2, J2, V2 = [], [], []
    for l in (0, 1):
        for s0, s1 in (((slice(None, -1), slice(None)), (slice(1, None), slice(None))), ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))):
            ok = m[l][s0] & m[l][s1]; p, q = idx[l][s0][ok], idx[l][s1][ok]; k = np.full(len(p), 1 / RS); I2 += [p, q, p, q]; J2 += [p, q, q, p]; V2 += [k, k, -k, -k]
    def node(x, y, l): i, j = round((y - mid + half) / H), round((x + half) / H); return idx[l, i, j]
    vias = [(t[2], t[3]) for t in C["tracks"] if t[0] == net and t[1] == "via"] + [q["shape"].centroid.coords[0] for r in (PL if thru else ()) if r[0] == "J" for q in fplib.placed(comps[r][1], *PL[r])[0] if q["thru"] and q["copper"]]
    for x, y in vias:
        p, q = node(x, y, 0), node(x, y, 1)
        if p >= 0 and q >= 0: k = 1 / RVIA; I2 += [[p, q, p, q]]; J2 += [[p, q, q, p]]; V2 += [[k, k, -k, -k]]
    def nodes(names): return np.unique(np.concatenate([idx[l][shapely.contains_xy(s, X, Y)] for nm in names for s, ls in pad(nm) for l in ls]))
    A, B = nodes(a), nodes(b); A, B = A[A >= 0], B[B >= 0]
    for grp, e in ((A, N), (B, N + 1)): k = np.full(len(grp), 1e6); I2 += [grp, np.full(len(grp), e), grp, np.full(len(grp), e)]; J2 += [grp, np.full(len(grp), e), np.full(len(grp), e), grp]; V2 += [k, k, -k, -k]
    M = coo_matrix((np.concatenate([np.asarray(v, float) for v in V2]), (np.concatenate([np.asarray(v) for v in I2]), np.concatenate([np.asarray(v) for v in J2]))), shape=(N + 2, N + 2)).tocsr()
    from scipy.sparse.csgraph import connected_components
    lab = connected_components(M, directed=False)[1]; keep = np.nonzero(lab == lab[N])[0]
    if lab[N + 1] != lab[N]: return float("inf")
    keep = keep[keep != N + 1]; rhs = np.zeros(N + 2); rhs[N] = 1; v = np.zeros(N + 2); v[keep] = spsolve(M[keep][:, keep], rhs[keep])
    resistance.via, resistance.at = max([(abs(v[p] - v[q]) / RVIA, (round(x, 1), round(y, 1))) for x, y in vias for p, q in [(node(x, y, 0), node(x, y, 1))] if p >= 0 and q >= 0], default=(0, None)); return v[N] * 1000          # via: 1 A를 흘릴 때 비아 하나에 가장 많이 몰리는 전류


if __name__ == "__main__":
    tot, bad = 0, False
    # 소켓 하나에는 0.15 A쯤 흐르지만 다 합친 0.9 A로도 20 mV 아래인지 본다
    PATH = [("VBUS", ["J1.A4", "J1.B4", "J1.A9", "J1.B9"], ["D1.2"], 1.0, 40), ("VBUS", ["J1.A4", "J1.B4", "J1.A9", "J1.B9"], ["U1.4"], 0.6, 50), ("/CELL+", ["J2.2"], ["Q1.3"], 1.1, 15), ("/CELL-", ["J2.3"], ["Q7.1"], 1.1, 15), ("GND", ["Q7.3"], ["U4.9", "U4.19"], 0.4, 15), ("/VBAT", ["Q1.2"], ["Q2.3"], 1.1, 35), ("/VBAT", ["U1.5"], ["Q1.2"], 0.6, 50), ("/SYS", ["D1.1"], ["Q3.2"], 1.0, 20), ("/SYS", ["Q2.2"], ["Q3.2"], 1.1, 20),
            *[("VLED", ["Q3.3"], [f"J{k}.3"], 0.9, 18) for k in range(3, 9)], *[("GND", [f"J{k}.2", f"J{k}.4"], ["Q7.3"], 0.9, 20) for k in range(3, 9)], ("GND", ["U1.9"], ["J1.A1", "J1.B1", "J1.A12", "J1.B12"], .6, 15), ("GND", [f"J{k}.{n}" for k in range(3, 9) for n in (2, 4)] + ["U4.9"], ["J1.A1", "J1.B1", "J1.A12", "J1.B12"], 1.2, 15)]
    for net, a, b, i, lim in PATH:
        r = resistance(net, a, b); w = resistance.via * i; ok = r <= lim and w <= 1 and resistance.via <= .8; bad |= not ok; print(f"{net:8s} {'+'.join(a)[:14]:15s} -> {'+'.join(b):12s} {r:6.1f} mΩ, {i} A에서 {r * i:5.1f} mV, {r * i * i:5.1f} mW, 비아 하나에 {w:4.2f} A {'' if ok else '  <- 너무 큼'}")
    # ---------- 날개: 핀헤더에서 LED까지
    import geometry as g
    T = copper("Tree"); D = json.loads((PROJECT / "02_Hardware/Electrical/Tree/layout.json").read_text(encoding="utf8")); SZ = dict(S=(.7, .66), B=(1.5, .9)); ROLE = dict(S={"4": "VLED", "2": "GND"}, B={"1": "VLED", "3": "GND"})
    def led(q, net): w, h = SZ[q["kind"]] if q["rot"] % 180 == 0 else SZ[q["kind"]][::-1]; return [(box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), (q["layer"],)) for k, (x, y) in q["pads"].items() if ROLE[q["kind"]].get(str(k)) == net]
    far = [q for q in D["parts"] if q["kind"] in "SB"]; pick = [max(far, key=lambda q: -q["y"]), max(far, key=lambda q: q["x"]), max((q for q in far if q["layer"] == 1), key=lambda q: q["x"]), min(far, key=lambda q: abs(-q["y"] - 60) + q["x"])]
    for net in ("VLED", "GND"):
        hy = -(g.Z0 + g.HEAD_BACK); fing = [(box(r - .51, hy - 1.6, r + .51, hy + 1.6), (0,)) for n, r in zip(g.PIN_NET, g.PIN_R) if n == net]
        for q in pick:
            table = {"F": fing, "L": led(q, net)}; r = resistance(net, ["F"], ["L"], T, table.__getitem__, -80, 82, False); ok = r <= 40; bad |= not ok; print(f"날개 {net:5s} 핀헤더 -> {q['ref']:4s} (r {q['x']:.0f}, 높이 {-q['y']:.0f})  {r:6.1f} mΩ {'' if ok else '  <- 너무 큼'}")
    sys.exit(bad)
