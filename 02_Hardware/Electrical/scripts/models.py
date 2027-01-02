"""KiCad에 3D 모양이 없거나 실물과 다른 부품의 모양을 만든다: 02_Hardware/Electrical/ChristmaSMTree.3dshapes/*.step.

이름은 LCSC 번호이다. gen_tree_pcb.py와 gen_base_pcb.py가 같은 번호의 부품에 붙인다. 좌표는 풋프린트와 같고 y는 위쪽(KiCad와 반대), z = 0이 보드 면.
build123d가 있는 파이썬이 필요하다. 일반 파이썬으로 부르면 print_parts.py와 같은 파이썬으로 다시 부른다.
"""
import os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]; OUT = ROOT / "02_Hardware/Electrical/ChristmaSMTree.3dshapes"
B3D = os.environ.get("BUILD123D_PY", str(ROOT.parent / "Antares/02_Hardware/Mechanical/.venv/Scripts/python.exe"))
if "--build" not in sys.argv: sys.exit(subprocess.run([B3D, __file__, "--build"]).returncode)

from build123d import Align, Axis, Box, Color, Compound, Cylinder, Plane, Pos, RectangleRounded, Rot, Text, chamfer, export_step, extrude, fillet

BLACK, WHITE, SILVER, GOLD, BEIGE, LENS, INK, CHIP, GREY = (.045, .045, .05), (.93, .93, .90), (.74, .75, .77), (.90, .68, .28), (.86, .80, .66), (.97, .90, .62), (.24, .24, .25), (.10, .10, .12), (.62, .63, .65)
MIN = (Align.CENTER, Align.CENTER, Align.MIN)
def b(x0, x1, y0, y1, z0, z1): return Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)
def c(x, y, r, z0, z1): return Pos(x, y, z0) * Cylinder(r, z1 - z0, align=MIN)
def tx(s, x, y, size, z, h=.02, rot=0): return [Pos(x, y, z) * Rot(0, 0, rot) * extrude(f, h) for f in Text(s, font_size=size, font="Arial", align=(Align.CENTER, Align.CENTER)).faces()]


def save(name, parts):
    """parts: [(모양 또는 모양 목록, 색)]"""
    out = []
    for s, col in parts:
        for q in (s if isinstance(s, list) else [s]): q.color = Color(*col); out.append(q)
    export_step(Compound(label=name, children=out), str(OUT / f"{name}.step")); print(name, len(out))


def led(name, w, d, h, r, tabs, mark=()):
    body = b(-w / 2, w / 2, -d / 2, d / 2, .02, h); body = body if mark else chamfer(body.edges().filter_by(Axis.Z).sort_by(lambda e: e.center().X - e.center().Y)[-1:], .12 * w)          # 큰 LED는 3번(GND) 모서리가 깎여 있고, 작은 LED는 1번과 2번 사이에 초록 표시가 있다(데이터시트)
    well = c(0, 0, r, h - .35 * h, h + 1) if r > 1 else b(-r, r, -r, r, h - .3, h + 1); lens = c(0, 0, r, h - .35 * h, h - .03) if r > 1 else b(-r, r, -r, r, h - .3, h - .02); k = w / 5; z = h - .02
    dies = [b(-.55 * k, .55 * k, -1.2 * k, -.3 * k, z, z + .015)]; rgb = [(b(x * k - .22 * k, x * k + .22 * k, .5 * k, .95 * k, z, z + .015), col) for x, col in ((-.9, (.75, .12, .10)), (0, (.15, .60, .20)), (.9, (.15, .25, .75)))]
    save(name, [(body - well, WHITE), (lens, LENS), (dies, CHIP), *rgb, ([b(*t) for t in tabs], SILVER), *[(b(*t), (.10, .65, .20)) for t in mark]])


OUT.mkdir(parents=True, exist_ok=True); [f.unlink() for f in OUT.glob("*.*")]
led("C41413181", 2.0, 1.8, .8, .62, [(s * .85 - .12, s * .85 + .12, y - .33, y + .33, 0, .28) for s in (-1, 1) for y in (-.48, .48)], [(-1.02, -.86, -.15, .15, .02, .82)])
led("C51933368", 5.0, 5.0, 1.6, 2.0, [(s * 2.6 - .12, s * 2.6 + .12, y - .5, y + .5, 0, .9) for s in (-1, 1) for y in (-1.65, 1.65)])
# 랜턴 LED: 보드 구멍에 뒤집어 넣는다. 빛이 -z로 나간다. 1번(VDD)이 왼쪽 아래
body = b(-1.6, 1.6, -1.4, 1.4, -.4, 1.35); legs = [b(min(s * 1.6, s * 2.71), max(s * 1.6, s * 2.71), y - .34, y + .34, .02, .2) for s in (-1, 1) for y in (-.75, .75)]; legs[3] = chamfer(legs[3].edges().filter_by(Axis.Z).sort_by(lambda e: e.center().X + e.center().Y)[-1:], .4)          # 3번(GND) 다리의 끝이 비스듬하다
save("C5378731", [(body - c(0, 0, 1.2, -1, -.1), WHITE), (c(0, 0, 1.2, -.36, -.1), LENS), (legs + [b(min(s * 1.55, s * 2.0), max(s * 1.55, s * 2.0), y - .34, y + .34, .1, .65) for s in (-1, 1) for y in (-.75, .75)], SILVER)])
# ESP32-C3-WROOM-02: 검은 보드 위의 은색 깡통. 안테나가 +y
can = fillet(b(-8.2, 8.2, -6.3, 6.6, .8, 3.1).edges().filter_by(Axis.Z), .6); can = chamfer(can.edges().group_by(Axis.Z)[-1], .15)
ant = [b(-7.6 + 2.4 * i, -7.6 + 2.4 * i + .5, 8.0, 12.2, .8, .83) for i in range(7)] + [b(-7.6 + 2.4 * i, -7.6 + 2.4 * i + 2.9, (11.7 if i % 2 == 0 else 8.0), (12.2 if i % 2 == 0 else 8.5), .8, .83) for i in range(6)]
save("C2934560", [(b(-9, 9, -6.9, 13.1, 0, .8), BLACK), (can, SILVER), (ant, (.55, .38, .20)), (tx("ESP32-C3", 0, 1.6, 1.9, 3.1) + tx("WROOM-02", 0, -1.0, 1.9, 3.1) + tx("ESPRESSIF", 0, -3.9, 1.4, 3.1), INK)])
# 날개의 수 핀헤더와 받침의 암 소켓
X4 = [2.54 * (i - 1.5) for i in range(4)]; w = .32
save("C20610213", [([chamfer(b(x - 1.27, x + 1.27, -6.48, -3.98, .02, 2.5).edges().filter_by(Axis.Y), .4) for x in X4], BLACK), ([b(x - w, x + w, -12.48, -2.2, 1.25 - w, 1.25 + w) + b(x - w, x + w, -2.84, -2.2, .02, 1.25 + w) + b(x - w, x + w, -2.84, .82, .02, 2 * w) for x in X4], GOLD)])
save("C55218895", [(b(-5.1, 5.1, -1.25, 1.25, .3, 8.8) - [b(x - .5, x + .5, -.5, .5, 2.0, 9) for x in X4], BLACK), ([b(x - .45, x + .45, -.45, .45, 2.0, 2.05) for x in X4] + [b(x - .32, x + .32, min(0, s * 2.35), max(0, s * 2.35), .02, .3) for x, s in zip(X4, (1, -1, 1, -1))], GOLD)])
# USB-C. 입구가 -y
z = 1.63; ro = lambda w, h, r, y0, y1: Pos(0, 0, z) * Plane.XZ.offset(-y1).location * extrude(RectangleRounded(w, h, r), y1 - y0)
shell = ro(8.94, 3.2, 1.55, -3.65, 3.65) - ro(8.34, 2.6, 1.25, -5, 3.2)
save("C165948", [(shell, SILVER), (b(-3.35, 3.35, -2.9, 3.2, z - .35, z + .35), BLACK), ([b(-2.9 + .5 * i, -2.65 + .5 * i, -2.7, 2, z + .35, z + .38) for i in range(12)], GOLD), ([b(-.15 + x, .15 + x, 3.5, 4.5, 0, .2) for x in (-3.25, -2.45, -1.75, -1.25, -.75, -.25, .25, .75, 1.25, 1.75, 2.45, 3.25)], SILVER), ([b(s * 4.35 - .12, s * 4.35 + .12, y - .5, y + .5, -1.0, 1.2) for s in (-1, 1) for y in (3.13, -1.05)], SILVER)])


save("C46061768", [(b(-5.08, 5.08, 2.55, 11.05, .05, 2.55) - [b(x - .5, x + .5, 9.0, 12, .8, 1.8) for x in X4], BLACK), ([b(x - .5, x + .5, 8.95, 9.0, .8, 1.8) for x in X4], GREY), ([b(x - .32, x + .32, -.65, 1.0, .02, .42) + b(x - .32, x + .32, 1.0, 2.6, .5, .9) for x in X4], GOLD)])          # 배터리 홀더의 점퍼핀을 꽂는다. 입구가 +y
save("C431541", [(b(-3.35, 3.35, -1.4, 1.4, .05, 1.4), SILVER), (b(.15, 1.45, -2.85, -1.35, .23, 1.25), BLACK), ([b(x - .2, x + .2, 1.3, 2.4, 0, .15) for x in (-2.25, .75, 2.25)] + [b(s * 3.65 - .35, s * 3.65 + .35, y - .25, y + .25, 0, .15) for s in (-1, 1) for y in (-1.1, 1.1)], SILVER)])
save("C2888932", [(b(-2.4, 2.4, -.9, 1.3, .05, 2.0), SILVER), (b(-.95, .95, 1.3, 2.6, .62, 1.45), WHITE), ([b(s * 1.7 - .25, s * 1.7 + .25, -1.35, -.8, 0, .2) for s in (-1, 1)] + [b(s * 2.45 - .2, s * 2.45 + .2, .5, 1.2, 0, .2) for s in (-1, 1)], SILVER)])
# 충전기 (SOP-8)
def sop(name, w, l, n, label, span, pitch=1.27):
    body = chamfer(b(-w / 2, w / 2, -l / 2, l / 2, .12, 1.55).edges().group_by(Axis.Z)[-1], .18); ys = [pitch * (i - (n - 1) / 2) for i in range(n)]; legs = []
    for s in (-1, 1):
        for y in ys: legs += [b(min(s * (w / 2 - .05), s * (w / 2 + .35)), max(s * (w / 2 - .05), s * (w / 2 + .35)), y - .2, y + .2, .7, .92), b(min(s * (w / 2 + .15), s * (w / 2 + .35)), max(s * (w / 2 + .15), s * (w / 2 + .35)), y - .2, y + .2, .05, .9), b(min(s * (w / 2 + .2), s * span / 2), max(s * (w / 2 + .2), s * span / 2), y - .2, y + .2, .02, .22)]
    save(name, [(body, BLACK), (legs, SILVER), ([c(-w / 2 + .6, l / 2 - .6, .25, 1.55, 1.56)] + tx(label, .1, 0, .26 * w, 1.55, rot=90), (.80, .80, .80))])


sop("C16581", 3.9, 4.9, 4, "TP4056", 6.0)
save("C94599", [(chamfer(b(-4.25, 4.25, -4.25, 4.25, .1, 3.0).edges().group_by(Axis.Z)[-1], .2) - b(-1, 1, 3.6, 5, 1.0, 2.2), BLACK), (tx("+", -2.9, -2.9, 1.6, 3.0), (.8, .8, .8)), ([b(min(s * 2.9, s * 4.4), max(s * 2.9, s * 4.4), min(q * 2.9, q * 4.4), max(q * 2.9, q * 4.4), 0, .15) for s in (-1, 1) for q in (-1, 1)], SILVER)])          # 부저. 소리 구멍이 +y
