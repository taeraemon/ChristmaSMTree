"""화분 여섯 면의 그림자 그림 (mm). 안쪽 LED가 차례로 켜지면 루돌프, 순록, 산타 썰매가 지나간다.

3D 프린팅에서는 하늘 부분을 얇게, 그림자 부분을 두껍게 뽑는다. 선은 노즐 0.4 mm로 뽑히도록 0.9 mm 이상.
"""
import math
from shapely import affinity as af
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union as U

W, H = 45.0, 25.0


def ell(x, y, a, b, rot=0): return af.translate(af.rotate(af.scale(Point(0, 0).buffer(1, 16), a, b), rot, origin=(0, 0)), x, y)
def ln(w, *p): return LineString(p).buffer(w / 2, 8)
def arc(w, cx, cy, r, a0, a1): return ln(w, *[(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / 20)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / 20))) for i in range(21)])


def deer(x, y, s=1.0, flip=False):
    p = [ell(0, 9, 5.6, 2.5, 4), ell(3.6, 9.8, 2.6, 2.6), ell(-4, 9.1, 2.3, 2.4), Polygon([(3.2, 10.5), (5.9, 8.8), (8.6, 14.6), (6.6, 16.0)]), ell(8.8, 15.4, 2.5, 1.25, -18), ell(6.1, 16.6, 1.3, .55, 150),
         ln(1.15, (4.6, 8.4), (8.4, 6.6), (7.6, 3.4)), ln(1.1, (3.4, 8), (6.4, 4.4), (9.2, 3.2)), ln(1.2, (-4.6, 8.4), (-7.0, 5.2), (-10.2, 4.2)), ln(1.1, (-3.6, 8), (-5.0, 4.2), (-8.0, 2.0)), ell(-6.3, 10.9, 1.3, .7, 130),
         ln(.95, (7.3, 16.2), (6.6, 18.6), (4.4, 20.8)), ln(.9, (6.6, 18.5), (7.4, 21.2)), ln(.9, (5.8, 19.5), (3.6, 19.3)), ln(.95, (8.1, 16.3), (9.0, 18.7), (8.8, 21.4)), ln(.9, (9.0, 18.6), (10.8, 20.2))]
    q = af.scale(U(p), -s if flip else s, s, origin=(0, 0)); return af.translate(q, x, y)


def santa(x, y, s=1.0):
    body = Polygon([(-11, 6), (-12.4, 12.5), (-11.2, 14.6), (-9.4, 12.2), (-6.5, 9.6), (3.5, 9.2), (6.2, 11.0), (7.6, 13.6), (9.4, 13.2), (9.0, 9.0), (6.0, 5.4), (-6, 4.6)]).buffer(.5)
    p = [body, ln(1.1, (-12, 1.6), (8.5, 1.6), (11.6, 3.0), (12.6, 5.6), (11.2, 7.2)), ln(1, (-7, 2), (-6, 5)), ln(1, (4, 2), (4, 5.5)),
         ell(-7.6, 14.2, 4.3, 4.6, 12), ln(1.2, (-8.6, 18.0), (-9.6, 20.2)),                      # 선물 자루
         ell(.2, 12.8, 3.7, 4.4), ell(1.3, 18.0, 2.2, 2.2), ell(2.4, 16.6, 1.9, 1.7),                # 몸, 머리, 수염
         Polygon([(-1.4, 18.8), (3.4, 19.6), (1.2, 22.6), (-3.2, 22.4)]).buffer(.3), ell(-3.9, 21.6, 1.05, 1.05), ln(1.3, (2.4, 14.4), (6.2, 14.0), (8.4, 14.8))]
    return af.translate(af.scale(U(p), s, s, origin=(0, 0)), x, y)


def pine(x, y, h):
    w = h * .32; t = [Polygon([(x - w * k, y + h * a), (x + w * k, y + h * a), (x, y + h * b)]) for k, a, b in ((1, .12, .55), (.8, .36, .78), (.58, .60, 1.0))]
    return U(t + [box(x - h * .05, y - 1, x + h * .05, y + h * .2)])


def house(x, y, w, h, win=((.3, .32), (.7, .32)), chim=True):
    p = U([box(x, y - 2, x + w, y + h), Polygon([(x - 1, y + h), (x + w + 1, y + h), (x + w / 2, y + h + w * .55)])] + ([box(x + w * .72, y + h, x + w * .72 + 1.5, y + h + w * .5)] if chim else []))
    return p.difference(U([box(x + w * a - .95, y + h * b, x + w * a + .95, y + h * b + 2.3) for a, b in win]))


def hills(seed, amp=1.1): return Polygon([(0, 0)] + [(W * i / 40, 2.2 + amp * math.sin(i / 40 * 2 * math.pi + seed) * .9) for i in range(41)] + [(W, 0)])


def panels():
    """움직이는 방향(오른쪽) 순서대로 여섯 장. dark = 그림자, bright = 아주 얇은 곳(달, 창문 빛), nose = 루돌프 코."""
    rein = lambda a, b: ln(.9, *[(a + (b - a) * i / 12, 12.6 - .8 * math.sin(math.pi * i / 12)) for i in range(13)])
    frame = box(0, 0, W, H)
    out = [
        dict(dark=[hills(0), santa(17, 2.6, .88), rein(24, W)], bright=[], nose=[]),
        dict(dark=[hills(2), deer(11, 2.6, .82), deer(32, 2.6, .82), rein(0, W)], bright=[], nose=[]),
        dict(dark=[hills(4), deer(17, 2.8, .9), rein(0, 19)], bright=[ell(37, 18.5, 3.6, 3.6).difference(ell(39, 19.6, 3.2, 3.2))], nose=[ell(17 + 11.6 * .9, 2.8 + 14.4 * .9, 1.35, 1.35)]),
        dict(dark=[hills(1), house(4, 2.4, 9, 5.5), house(25, 2.2, 11, 6.5, ((.22, .3), (.5, .3), (.78, .3))), house(16, 2.4, 6, 9.5, ((.5, .55), (.5, .12)), False),
                   Polygon([(15.4, 11.9), (22.6, 11.9), (19, 21)]), pine(40.5, 2, 12)], bright=[], nose=[]),
        dict(dark=[hills(3), pine(5, 2, 13), pine(12, 2, 17.5), pine(19, 1.8, 11), ell(31, 4.6, 3.7, 3.5), ell(31, 9.6, 2.7, 2.6), ell(31, 13.6, 2, 2), box(28.4, 14.9, 33.6, 15.9), box(29.4, 15.4, 32.6, 18.4),
                   ln(.9, (33.4, 10), (37.4, 13.2)), ln(.9, (28.6, 10), (24.8, 12.4)), pine(41, 2, 10)], bright=[], nose=[]),
        dict(dark=[hills(5), pine(4.5, 2, 15), pine(36, 2, 18), pine(41.5, 2, 12), deer(18, 1.2, .72, True)], bright=[ell(26, 18, 4.2, 4.2)], nose=[])]
    for q in out:
        q["dark"] = U(q["dark"]).intersection(frame).simplify(.03)
        for k in ("bright", "nose"): q[k] = U(q[k]).difference(q["dark"]) if q[k] and k == "bright" else U(q[k]) if q[k] else Polygon()
        q["dark"] = q["dark"].difference(q["nose"])
    return out[-1:] + out[:-1]                                        # 산타가 창문 1(USB 반대쪽, 정면)에 오게 돌린다


def rings(g):
    """SVG path용 좌표 (바깥선과 구멍)."""
    return [[[round(x, 2), round(y, 2)] for x, y in r.coords[:-1]] for p in getattr(g, "geoms", [g]) if not p.is_empty for r in [p.exterior, *p.interiors]]


if __name__ == "__main__":
    import sys, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from matplotlib.path import Path; from matplotlib.patches import PathPatch
    f, a = plt.subplots(1, 1, figsize=(18, 2.2)); a.set_facecolor("#24406e")
    for i, q in enumerate(panels()):
        for k, c in (("bright", "#fff3c4"), ("dark", "#060608"), ("nose", "#ff2a20")):
            v, cd = [], []
            for r in rings(q[k]): v += [(x + i * (W + 1.5), y) for x, y in r] + [(0, 0)]; cd += [Path.MOVETO] + [Path.LINETO] * (len(r) - 1) + [Path.CLOSEPOLY]
            if v: a.add_patch(PathPatch(Path(v, cd), fc=c, lw=0))
    a.set_xlim(0, 6 * (W + 1.5)); a.set_ylim(0, H); a.set_aspect("equal"); a.axis("off"); f.savefig(sys.argv[1], dpi=110, bbox_inches="tight", facecolor="#24406e")
