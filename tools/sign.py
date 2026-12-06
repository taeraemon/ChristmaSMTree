"""만든 사람의 사인. 필기체 글꼴(Brush Script)에서 글자 모양을 꺼내 PCB 실크와 3D 출력물이 같이 쓴다."""
import functools
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

NAME, FONT = "Taeraemon", "C:/Windows/Fonts/BRUSHSCI.TTF"


@functools.lru_cache(None)
def shape(text=NAME, width=20.0, font=FONT):
    """가운데가 (0, 0)이고 폭이 width인 글자 모양 (위가 +y)."""
    rings = [Polygon(p) for p in TextPath((0, 0), text, size=100, prop=FontProperties(fname=font)).to_polygons() if len(p) > 3]; s = Polygon()
    for r in sorted((r.buffer(0) for r in rings), key=lambda r: -r.area): s = s.difference(r) if s.contains(r.representative_point()) else unary_union([s, r])          # 안쪽 고리는 구멍
    x0, y0, x1, y1 = s.bounds; k = width / (x1 - x0); return affinity.scale(affinity.translate(s, -(x0 + x1) / 2, -(y0 + y1) / 2), k, k, origin=(0, 0)).simplify(width / 2500)


def slit(s):
    """구멍이 있는 조각을 바깥까지 얇게 잘라 구멍 없는 다각형으로 (KiCad 실크용)."""
    out = []
    for q in getattr(s, "geoms", [s]):
        todo = [q]
        while todo:
            q = todo.pop()
            if not q.interiors: out.append([[round(x, 3), round(y, 3)] for x, y in q.exterior.coords[:-1]]); continue
            c = q.interiors[0].representative_point() if hasattr(q.interiors[0], "representative_point") else Polygon(q.interiors[0]).representative_point(); d = q.difference(box(c.x - .01, c.y, c.x + .01, c.y + 60)); todo += [p for p in getattr(d, "geoms", [d]) if p.area > 1e-4]
    return out
