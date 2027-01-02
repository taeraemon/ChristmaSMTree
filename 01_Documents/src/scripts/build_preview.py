"""geometry.py와 lantern.py의 모양을 넣어 01_Documents/src/tree_preview.html을 만든다. 브라우저에서 바로 열린다(인터넷 필요 없음)."""
import pathlib, sys; sys.path.append(str(pathlib.Path(__file__).resolve().parents[3] / "03_Software/tools")); import paths  # 다른 폴더의 모듈
import json, pathlib
import shapely
from shapely.geometry import Point, Polygon
import geometry as g, lantern as ln, songs

root = pathlib.Path(__file__).resolve().parent


def tris(polys):
    out = []
    for p in polys:
        for t in shapely.constrained_delaunay_triangles(p).geoms: out += [round(v, 3) for xy in t.exterior.coords[:3] for v in xy]
    return out


gold = json.loads((paths.ROOT / "02_Hardware/Electrical/Tree/gold.json").read_text(encoding="utf8")); up = lambda q: Polygon([(x, -y) for x, y in q]).buffer(0)
side = [dict(silk=tris([r for q in s["silk"] for r in shapely.get_parts(up(q))]), gold=tris([r for q in s["poly"] for r in shapely.get_parts(up(q))] + [Point(x, -y).buffer(gold["bead_d"] / 2, 4) for x, y in s["bead"]])) for s in gold["side"]]
data = dict(T=g.T, TOP=g.TOP, HEIGHT=g.HEIGHT, half=g.outline(), leds=g.leds(), tris=tris([g.HALF]), side=side, songs=[dict(name=n, len=L, notes=[[round(a * 1000), p, v, m] for a, p, v, m in ev]) for n, ev, L in songs.SONGS],
            LW=ln.W, LH=ln.H, panels=[{k: ln.rings(v) for k, v in p.items()} for p in ln.panels()])
mesh = paths.ROOT / "02_Hardware/Mechanical/print/mesh.json"; data["mesh"] = json.loads(mesh.read_text()) if mesh.exists() else []
def block(n, c, u0, u1, w, z0, z1):                                    # USB 구멍 속: 네모 상자 하나 (뒤쪽 -y 방향)
    v = [(x, -y, z) for x in (-w / 2, w / 2) for y in (u0, u1) for z in (z0, z1)]; q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]; return dict(n=n, c=c, v=[round(k, 2) for p in v for k in p], t=[i for a, b, c_, d in q for i in (a, b, c_, a, c_, d)])


data["mesh"] += [block("usb", (.55, .56, .58), 36, 43.2, 8.9, .05, 3.25), block("usbhole", (.01, .01, .012), 43.1, 43.3, 7.4, .55, 2.75), block("inside", (.015, .05, .025), 35, 36, 30, -3, 8)]
html = (root / "preview_template.html").read_text(encoding="utf8").replace("/*GEOMETRY*/null", json.dumps(data, separators=(",", ":")))
out = paths.ROOT / "01_Documents/src/tree_preview.html"; out.parent.mkdir(exist_ok=True); out.write_text(html, encoding="utf8", newline="\n"); print("wrote", out, len(html) // 1024, "KB")
