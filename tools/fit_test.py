"""주문 전에 손으로 끼워 보는 시험 출력물: hw/Print/fit_test/wing.stl, base.stl (기둥은 hw/Print/core.stl을 같이 쓴다).

wing은 실물과 같은 모양과 두께(1.6 mm)의 날개에 핀헤더 몸통까지 붙인 것이고, base는 크기와 나사 구멍, 소켓 여섯 개의 자리와 높이를 흉내 낸 받침 보드이다. 먼저 찍은 1세트의 화분에 얹어 조립과 나사 조이기를 미리 해 본다.
날개는 곧게 내려 꽂히므로, 부품까지 포함해 제 60도 칸을 벗어나지 않으면 어떤 순서로 꽂아도 서로 닿지 않는다. 그것도 여기서 계산한다.
"""
import json, math, pathlib, sys
import trimesh
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
import geometry as g

OUT = pathlib.Path(__file__).resolve().parent.parent / "hw/Print/fit_test"
ext = lambda s, h, z=0: trimesh.util.concatenate([trimesh.creation.extrude_polygon(p, h).apply_translation((0, 0, z)) for p in getattr(s, "geoms", [s])])


def base():
    """받침 보드와 같은 육각판에 소켓 모양 여섯 개. 화분에 얹고 나사까지 조여 볼 수 있게 크기와 나사 구멍이 실물과 같다."""
    pl = json.loads((OUT.parent.parent / "Base/placement.json").read_text(encoding="utf8")); hx = Polygon([(pl["R"] * math.cos(math.radians(60 * k)), pl["R"] * math.sin(math.radians(60 * k))) for k in range(6)]).difference(unary_union([Point(q).buffer(1.6, 32) for q in [(0, 0)] + pl["screws"]]))
    sock = unary_union([affinity.rotate(box(g.RC - 5.1, -g.HEAD_Y - 1.25, g.RC + 5.1, -g.HEAD_Y + 1.25), 60 * k, origin=(0, 0)) for k in range(6)]); return trimesh.boolean.union([ext(hx, 1.6, -1.6), ext(sock, g.SOCKET_H + .5, -.5)])


def wing():
    h = box(g.RC - 5.08, g.Z0, g.RC + 5.08, g.Z0 + 2.5); return trimesh.boolean.union([ext(g.HALF, g.T), ext(h, 2.6, g.T - .1)])


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); [f.unlink() for f in OUT.glob("*.stl")]; bad = 0; wing().export(OUT / "wing.stl"); base().export(OUT / "base.stl")
    for f in sorted(OUT.glob("*.stl")): q = trimesh.load(f); ok = q.is_watertight; bad += not ok; print(f"   {f.name:12s} {' x '.join(f'{v:.1f}' for v in q.extents)} mm {'' if ok else '구멍 난 모형'}")
    L = g.leds(); caps = iter(g.caps(L)); room = lambda r, h: r * math.sin(math.radians(30)) - h * math.cos(math.radians(30)); m = dict(보드=room(g.EDGE, g.T / 2))          # 칸의 경계면까지 남는 거리
    for r, z, k in L: h = (1.1, .9) if k == "S" else (2.5, 1.7); m["LED"] = min(m.get("LED", 9), room(r - h[0], g.T / 2 + h[1])); m["덮개"] = min(m.get("덮개", 9), room(r, g.T / 2) - g.CAP_D[next(caps)] / 2 if k == "B" else 9)
    print("   옆 칸 경계까지 남는 거리(mm):", {k: round(v, 2) for k, v in m.items()}); sys.exit(bool(bad or min(m.values()) < .05))
