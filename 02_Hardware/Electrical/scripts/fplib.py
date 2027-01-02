"""KiCad 풋프린트에서 패드와 코트야드 모양을 읽는다 (배치와 배선용). 좌표는 풋프린트 원점 기준 mm, y는 아래쪽."""
import functools, math
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import polygonize, unary_union
from kisch import KICAD, PROJECT, get, parse


@functools.lru_cache(None)
def read(fpid):
    lib, name = fpid.split(":"); d = PROJECT / "02_Hardware/Electrical" if lib == "ChristmaSMTree" else KICAD / "share/kicad/footprints"
    return parse((d / f"{lib}.pretty" / f"{name}.kicad_mod").read_text(encoding="utf8"))


num = lambda v: [float(x) for x in v if not isinstance(x, list) and x.replace("-", "").replace(".", "").isdigit()]


@functools.lru_cache(None)
def load(fpid):
    """(패드 목록, 코트야드). 패드: dict(n, x, y, shape, thru, copper, drill)"""
    t = read(fpid); pads, lines = [], []
    for p in get(t, "pad"):
        a = num(get(p, "at")[0][1:]); x, y, rot = a[0], a[1], a[2] if len(a) > 2 else 0; w, h = num(get(p, "size")[0][1:])[:2]; kind, shape = p[2], p[3]
        layers = [q.strip('"') for q in get(p, "layers")[0][1:]]
        if shape == "circle": s = Point(0, 0).buffer(w / 2, 12)
        elif shape == "oval":
            r = min(w, h) / 2; s = (LineString([(-w / 2 + r, 0), (w / 2 - r, 0)]) if w > h else LineString([(0, -h / 2 + r), (0, h / 2 - r)]) if h > w else Point(0, 0)).buffer(r, 12)
        elif shape == "custom":
            s = [box(-w / 2, -h / 2, w / 2, h / 2)]
            for pr in get(p, "primitives"):
                for g in get(pr, "gr_poly"): s.append(Polygon([num(q[1:]) for q in get(g, "pts")[0][1:]]))
                for g in get(pr, "gr_circle"):                        # 마이크의 고리 패드
                    c, e = num(get(g, "center")[0][1:]), num(get(g, "end")[0][1:]); r, wd = math.dist(c, e), num(get(g, "width")[0][1:])[0]; full = Point(c).buffer(r + wd / 2, 24); s.append(full if any("fill" == q[0] and "yes" in str(q) for q in g if isinstance(q, list)) else full.difference(Point(c).buffer(r - wd / 2, 24)))
            s = unary_union(s)
        else: s = box(-w / 2, -h / 2, w / 2, h / 2)
        s = affinity.translate(affinity.rotate(s, -rot, origin=(0, 0)), x, y); dr = get(p, "drill"); dr = num(dr[0][1:]) if dr else []
        cu = any("Cu" in q for q in layers)
        pads.append(dict(n=p[1].strip('"'), x=x, y=y, shape=s, thru=kind in ("thru_hole", "np_thru_hole"), copper=cu and kind != "np_thru_hole", drill=max(dr) if dr else 0))
    crt = lambda g: "CrtYd" in "".join(get(g, "layer")[0][1:]) if get(g, "layer") else False
    pt = lambda g, k: tuple(round(v, 3) for v in num(get(g, k)[0][1:])[:2])
    poly = []
    for g in get(t, "fp_line"):
        if crt(g): lines.append(LineString([pt(g, "start"), pt(g, "end")]))
    for g in get(t, "fp_arc"):
        if crt(g): lines.append(LineString([pt(g, "start"), pt(g, "mid"), pt(g, "end")]))
    for g in get(t, "fp_rect"):
        if crt(g): (a, b), (c, d) = pt(g, "start"), pt(g, "end"); poly.append(box(min(a, c), min(b, d), max(a, c), max(b, d)))
    for g in get(t, "fp_poly"):
        if crt(g): poly.append(Polygon([tuple(num(q[1:])) for q in get(g, "pts")[0][1:]]))
    for g in get(t, "fp_circle"):
        if crt(g): c, e = pt(g, "center"), pt(g, "end"); poly.append(Point(c).buffer(math.dist(c, e), 24))
    poly += list(polygonize(unary_union(lines))) if lines else []
    return pads, unary_union(poly) if poly else unary_union([p["shape"] for p in pads]).envelope


def placed(fpid, x, y, rot, back):
    """보드 좌표로 옮긴 (패드, 코트야드). 뒷면은 KiCad처럼 위아래로 뒤집은 뒤 돌린다."""
    def mv(s):
        if back: s = affinity.scale(s, 1, -1, origin=(0, 0))
        return affinity.translate(affinity.rotate(s, -rot, origin=(0, 0)), x, y)
    pads, c = load(fpid); a = math.radians(rot); out = []
    for p in pads:
        px, py = p["x"], -p["y"] if back else p["y"]
        out.append({**p, "x": x + px * math.cos(a) + py * math.sin(a), "y": y - px * math.sin(a) + py * math.cos(a), "shape": mv(p["shape"])})
    return out, mv(c)


if __name__ == "__main__":
    import sys
    for n in sys.argv[1:]:
        p, c = load(n); print(n.split(":")[1][:48].ljust(50), "court %.2f %.2f %.2f %.2f" % c.bounds, "pads", len(p))
        if len(p) < 24: print("   ", [(q["n"], round(q["x"], 2), round(q["y"], 2)) for q in p])
