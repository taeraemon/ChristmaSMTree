"""3D 프린팅 부품을 만든다: hw/Print/*.stl, *.step, 그리고 간섭 검사.

z = 0은 받침 보드 윗면, 각도는 위에서 봐서 반시계. 창문 k의 방향은 30 + 60k도.
build123d가 있는 파이썬이 필요하다. 일반 파이썬으로 부르면 2D 모양을 꺼낸 뒤 BUILD123D_PY로 다시 부른다.
"""
import json, math, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
B3D = os.environ.get("BUILD123D_PY", str(ROOT.parent / "Antares/hw/mech/.venv/Scripts/python.exe"))
DATA = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_print.json"
OUT = ROOT / "hw/Print"

if "--build" not in sys.argv:
    sys.path.insert(0, str(ROOT / "tools"))
    import geometry as g, lantern as ln, fplib, sign
    from shapely.geometry import Point, box
    from kisch import netlist
    polys = lambda s: [[list(p.exterior.coords)[:-1], [list(i.coords)[:-1] for i in p.interiors]] for p in getattr(s, "geoms", [s]) if not p.is_empty and p.area > .05]
    foot = g.HALF.intersection(box(0, 0, 60, 40))
    pl = json.loads((ROOT / "hw/Base/placement.json").read_text(encoding="utf8")); comps = netlist("Base")[1]; H = {"J1": 3.3, "U4": 3.3, "J2": 2.7, "BZ1": 3.1, "D1": 2.5, "U1": 1.8, "SW1": 1.6, "SW2": 2.1, "SW3": 2.1}
    low = [[r, list(fplib.placed(comps[r][1], *p)[1].convex_hull.exterior.coords)[:-1], H.get(r, 1.4)] for r, p in pl["place"].items() if not (r[0] == "J" and r not in H)]
    L = g.leds(); caps = iter(g.caps(L)); orn = [[r, z, g.CAP_D[next(caps)]] for r, z, k in L if k == "B"]; neck_z = g.TOP - 2.8                          # 별 바로 밑의 가장 가는 목
    neck = math.hypot(g.HALF.intersection(box(0, neck_z - 1.6, 60, neck_z + 1.6)).bounds[2], g.T / 2)
    DATA.write_text(json.dumps(dict(foot=polys(foot.buffer(.3).simplify(.02))[0][0], half=polys(g.HALF.simplify(.03))[0][0], T=g.T, RC=g.RC, socket_h=g.SOCKET_H, head_y=g.HEAD_Y, hole=pl["hole"], screw=pl["screws"], screw_r=43.8, pcb_r=pl["R"], low=low, plugs=pl["plugs"], orn=orn, cap_d=g.CAP_D, caps=g.caps(L),
                                    neck_z=neck_z, neck_r=neck, W=ln.W, H=ln.H, panels=[{k: polys(p[k]) for k in p} for p in ln.panels()], lift=g.FOOT[1], core=dict(edge=g.EDGE_CORE, top=g.CORE_TOP, r=g.CORE_R, z0=g.Z0), sign=dict(plate=polys(sign.shape(width=37.0)), back=polys(sign.shape(width=36.0).buffer(.05)), foot=polys(sign.shape(width=48.0).buffer(.06)), year=polys(sign.shape('2026', 14.0).buffer(.06))))))
    import cv2, numpy as np                                           # 휴대폰 연결용 QR (Wi-Fi 이름과 비밀번호)
    e = cv2.QRCodeEncoder_create(); qr = e.encode("WIFI:T:WPA;S:ChristmaSMTree;P:merryxmas;;"); ys, xs = np.where(qr == 0); qr = qr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; M = 1.15; n = len(qr)
    big = cv2.copyMakeBorder(cv2.resize(qr, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST), 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255); assert cv2.QRCodeDetector().detectAndDecode(big)[0].startswith("WIFI:T:WPA;S:ChristmaSMTree"), "QR을 다시 읽지 못함"
    from shapely.ops import unary_union
    dots = unary_union([box((x - n / 2) * M, (n / 2 - y - 1) * M, (x + 1 - n / 2) * M, (n / 2 - y) * M) for y in range(n) for x in range(n) if qr[y, x] == 0]).buffer(.03, join_style=2)
    d = json.loads(DATA.read_text()); d["qr"] = polys(dots); d["qr_w"] = n * M; DATA.write_text(json.dumps(d))
    ORN = [[.62, .006, .006], [.80, .30, .015], [.010, .30, .03]]; name = {}                  # 렌더용 색과 LED 자리
    for j in range(6):
        for s in (1, -1):
            for q in range(len(orn)): name[f"ornament{j}{s}{q}"] = ORN[((2 * j + (s < 0)) * 2 + q) % 3]
    G = json.loads((ROOT / "hw/Tree/gold.json").read_text(encoding="utf8"))
    (DATA.parent / "christmasmtree_leds.json").write_text(json.dumps(dict(orn=name, small=[[r, z, z > g.TOP + 1] for r, z, k in L if k == "S"], big=[[r, z] for r, z, k in L if k == "B"], half=polys(g.HALF.simplify(.02)), pins=g.PIN_R, z0=g.Z0, head_back=g.HEAD_BACK, head_y=g.HEAD_Y, rc=g.RC, silk=[[[[[x, -y] for x, y in q], []] for q in s["silk"]] for s in G["side"]], gold=[[[[[x, -y] for x, y in q], []] for q in s["poly"]] + [[[[x + G["bead_d"] / 2 * math.cos(a * math.pi / 10), -y + G["bead_d"] / 2 * math.sin(a * math.pi / 10)] for a in range(20)], []] for x, y in s["bead"]] for s in G["side"]], panels=[{k: polys(p[k]) for k in p} for p in ln.panels()], W=ln.W, H=ln.H, T=g.T)))
    code = subprocess.run([B3D, __file__, "--build", *sys.argv[1:]]).returncode
    import trimesh                                                    # 구의 꼭지에서 생기는 넓이 0짜리 삼각형을 지우고, 물이 새지 않는지 본다
    for f in sorted(OUT.glob("*.stl")):
        m = trimesh.load(f); m.update_faces(m.nondegenerate_faces()); m.merge_vertices(); m.remove_unreferenced_vertices(); m.export(f)
        if not m.is_watertight: print("구멍 난 모형", f.name); code = 1
    sys.exit(code)

from build123d import (Align, Axis, Box, Compound, Cone, Cylinder, Edge, Face, FontStyle, Plane, Pos, RegularPolygon, Rot, Solid, Sphere, Text, Vector, Wire, chamfer, export_step, export_stl, extrude, fillet, make_face, revolve)
D = json.loads(DATA.read_text()); OUT.mkdir(parents=True, exist_ok=True)
C30 = math.cos(math.radians(30)); MIN = (Align.CENTER, Align.CENTER, Align.MIN)
USB_K, SW_K, BTN_K, ESP_K, BAT_K = 4, 3, 0, 1, 5; USB_Z, SW_Z, BTN_Z = 1.65, .75, 1.05          # 커넥터, 스위치 레버, 버튼의 가운데 높이 (받침 보드 윗면에서)


def hexa(ap, z0, z1): return Pos(0, 0, z0) * extrude(RegularPolygon(ap / C30, 6, rotation=0), z1 - z0)          # 변까지 거리 ap
def ring(ao, ai, z0, z1): return hexa(ao, z0, z1) - hexa(ai, z0 - 1, z1 + 1)
def side(k, u, v=0, z=0): return Rot(0, 0, 30 + 60 * k) * Pos(u, v, z)                                         # 창문 k의 좌표: x 바깥쪽, y 반시계
def corner(k, r, z=0): return Rot(0, 0, 60 * k) * Pos(r, 0, z)
def poly(pts, holes=()):
    f = Face(Wire.make_polygon([(x, y, 0) for x, y in pts], close=True), [Wire.make_polygon([(x, y, 0) for x, y in h], close=True) for h in holes]); return f if f.normal_at().Z > 0 else -f
def prism(ps, z0, h): return [Pos(0, 0, z0) * extrude(poly(a, b), h) for a, b in ps]
def cyl(r, z0, z1): return Pos(0, 0, z0) * Cylinder(r, z1 - z0, align=MIN)


# ---------- 화분 틀과 안쪽
WO, WI, WT, WB = 46.5, 41.9, -6.2, -37.5          # 벽 바깥, 안쪽(변까지), 위, 아래
PA, PT, PW, PH = 44.2, 1.9, 46.5, 28.6            # 그림 창 홈: 가운데 위치, 두께, 폭, 높이
POST, TAP = 4.2, 1.35                             # 나사 기둥 반지름, M3가 파고드는 구멍 반지름
SCREWS, PLINTH_SCREWS, LT = (0, 3, 4, 5), (0, 2, 4), -1.95          # LT: 반사통 꼭대기


def pot():
    b = ring(WO, WI, WB, WT) + hexa(WI + .5, WB, WB + 2.4)
    for k in range(6): b += corner(k, D["screw_r"]) * cyl(POST, WB, -1.6)
    for k in range(6):
        b -= side(k, (WI + WO) / 2, 0, -34.0) * Box(WO - WI + .6, 45.0, 40, align=MIN)
        b -= side(k, PA, 0, -35.2) * Box(PT, PW, 40, align=MIN)
        b -= corner(k, D["screw_r"]) * cyl(TAP, -15.6, 0); b -= corner(k, D["screw_r"]) * cyl(TAP, WB - 1, WB + 14)
    return b - cyl(15, WB - 1, WB + 5)                                            # 배터리 전선이 올라오는 구멍. 홀더 옆으로 점퍼핀 몸통(2.6 mm)이 지나간다


def liner():
    """흰 반사통. 안쪽 육각 통, 바닥 고리, 모서리 칸막이. 받침 보드 아랫면에는 부품이 없어서 보드 바로 밑까지 올라온다."""
    z0 = WB + 2.4; b = ring(30, 28.8, z0, LT) + ring(WI - .35, 28.8, z0, z0 + .8)
    for k in range(6): b += corner(k, 0) * Pos(36.6, 0, z0) * Box(6.4, 1.2, LT - z0, align=MIN)
    for k in range(6): b -= corner(k, D["screw_r"]) * cyl(POST + .35, z0 - 1, 0)
    b += cyl(6.2, z0, -1.75) - cyl(3.5, -6.2, 0)                                    # 날개를 눌러 꽂을 때 받침 보드 가운데를 받친다. 가운데는 중심 기둥 나사 머리 자리
    for k in (1, 3, 5): b += corner(k, 0) * Pos(17.2, 0, z0) * Box(34.2, 1.6, 12, align=MIN)     # 케이블은 기둥살 사이로 지나간다
    return b


W1, W2, N1 = .52, 1.64, .84                        # 흰 바탕 높이, 전체 높이, 이름판 바탕 높이
def panel(k):
    """그림 창. 흰 바탕 0.52(달 0.36), 그 위에 검은 그림자. 눕혀서 찍고 0.52 mm에서 필라멘트를 바꾼다. 두께는 모두 레이어 높이(0.2 + 0.16씩)에 맞춘다."""
    w, h = PW - .5, PH - .2; ox, oy = (w - D["W"]) / 2, 1.2; p = D["panels"][k]; art = lambda n, z, t: [Pos(ox, oy, 0) * s for s in prism(p[n], z, t)]
    white = Pos(w / 2, h / 2, 0) * Box(w, h, W1, align=MIN)
    for s in art("bright", .36, .3): white -= s
    frame = Pos(w / 2, h / 2, W1) * Box(w, h, W2 - W1, align=MIN) - Pos(ox, oy, .4) * Pos(D["W"] / 2, D["H"] / 2, 0) * Box(D["W"], D["H"], 2, align=MIN)
    black = frame
    for s in art("dark", W1, W2 - W1): black += s
    for s in art("nose", -.1, 2): white -= s; black -= s
    return white, black


def nose(): return cyl(1.95, 0, .3) + cyl(1.25, 0, 1.6)                       # 루돌프 코. 빨강으로 찍어 뒤에서 끼운다 (코 구멍 지름 2.7)


# ---------- 금색 테두리
RO, RT, RB, SEAT = 49.2, 9.5, -9.0, 3.4


def rim():
    b = hexa(RO, RB, RT) - hexa(46.75, RB - 1, WT) - hexa(43.5, WT - .01, .2) - hexa(41.0, -20, RT + 1)
    b = chamfer(b.edges().filter_by(Plane.XY).group_by(Axis.Z)[-1], 1.0)
    for k in range(6): b -= corner(k, D["screw_r"]) * cyl(8.3, SEAT, RT + 1)                                      # 누름쇠가 걸리는 턱. 안쪽으로 튀어나온 것이 없어야 다 꽂은 나무 위로 씌울 수 있다
    b -= side(USB_K, 46, 0, USB_Z) * Box(14, 17.4, 8.2)                        # USB 플러그 손잡이까지 들어간다. 옆으로 충전 표시등이 보인다
    b -= side(USB_K, 43.9, 0, RB - 1) * Box(1.2, 10.4, 8, align=MIN)                                                                  # 금테를 내릴 때 USB 커넥터 끝이 지나가는 홈
    for v in (-3.6, 3.6): b -= side(BTN_K, 46, v, BTN_Z) * Rot(0, 90, 0) * Cylinder(1.85, 12); b -= side(BTN_K, 44.2, v, RB - 1) * Box(2.9, 6.2, BTN_Z + 2.8 - RB + 1, align=MIN)
    b -= side(BTN_K, 42.0, 0, -.5) * Box(3.4, 14.6, 3.2, align=MIN)                                                                   # 버튼 몸통 자리
    b -= side(SW_K, 46, 0, SW_Z) * Box(12, 9.8, 3.4); b -= side(SW_K, 44.1, 0, RB - 1) * Box(2.7, 17.5, SW_Z + 3.1 - RB + 1, align=MIN)
    b -= side(SW_K, RO - .7, -8.4, SW_Z) * Rot(0, 90, 0) * Cylinder(1.1, 2, align=MIN)                                               # 스위치가 켜지는 쪽(밖에서 봐서 왼쪽)의 점
    b -= side(ESP_K, 42.0, 0, -.5) * Box(3.4, 19.8, 4.2, align=MIN)                                                                   # ESP32 모듈의 안테나 끝
    for k in PLATE: b -= side(k, RO - PLATE_IN, 0, PLATE_Z - PLATE_H / 2 - .15) * Pos(0, -PLATE_W / 2 - .15, 0) * Box(3, PLATE_W + .3, PLATE_H + .3, align=(Align.MIN,) * 3)     # 이름판 자리 (구멍이 없는 면)
    return b


FILM = .2                                         # 볼트 머리 자리의 구멍을 막는 얇은 막. 공중에 뜨는 첫 층이 곧게 걸쳐지게 하고, 볼트를 밀면 뚫린다


def clamp():
    """금테를 씌운 뒤 모서리마다 얹는 누름쇠. 나사가 이것을 조이면 바깥쪽 날개가 금테의 턱을 누른다. 모서리 0(x축)에 놓인 자세. 뒤집어서 찍으므로 날개 위쪽은 45도로 이어진다."""
    at = corner(0, D["screw_r"]); b = at * cyl(5.2, SEAT + .1, RT) + (at * cyl(5.2, .3, SEAT + 1) & hexa(40.7, 0, 20)) + ((at * cyl(8.0, SEAT + .1, SEAT + 2.4) + at * Pos(0, 0, SEAT + 2.4) * Cone(8.0, 5.2, 2.8, align=MIN)) - hexa(41.2, 0, 20)); return b - at * cyl(1.7, -2, 2.4 - FILM) - at * cyl(3.4, 2.4, RT + 1)          # M3 x 10 렌치볼트(머리 지름 5.5, 높이 3)가 들어가 화분 기둥에 6 mm 박힌다


PLATE, PLATE_W, PLATE_H, PLATE_IN, PLATE_Z = {1: "Merry Christmas", 2: None, 5: "ChristmaSMTree"}, 51.0, 10.6, 1.0, -.6          # None은 만든 사람의 사인
def star(r, x, y, q=.45): return poly([(x + (r if i % 2 == 0 else r * q) * math.sin(i * math.pi / 5), y + (r if i % 2 == 0 else r * q) * math.cos(i * math.pi / 5)) for i in range(10)])
def plate(k):
    """빨간 바탕 0.84에 금색 글자 0.8. 눕혀서 찍고 0.84 mm에서 필라멘트를 바꾼다."""
    sk = lambda w, h, r: fillet(Pos(0, 0, 0) * Box(w, h, 1, align=MIN).edges().filter_by(Axis.Z), r); base = fillet(Box(PLATE_W, PLATE_H, N1, align=MIN).edges().filter_by(Axis.Z), 1.6); s = PLATE[k]
    edge = Pos(0, 0, N1) * (fillet(Box(PLATE_W, PLATE_H, .8, align=MIN).edges().filter_by(Axis.Z), 1.6) - fillet(Box(PLATE_W - 1.8, PLATE_H - 1.8, 3, align=(Align.CENTER,) * 3).edges().filter_by(Axis.Z), .8)); size = 12.0
    if s is None: return base, edge + prism(D["sign"]["plate"], N1, .8) + [Pos(0, 0, N1) * extrude(star(1.9, x, 0), .8) for x in (-21.6, 21.6)]
    while True:
        tx = Text(s, font_size=size, font="Cooper Black", align=(Align.CENTER, Align.CENTER)); bb = tx.bounding_box().size
        if bb.X < PLATE_W - 5 and bb.Y < PLATE_H - 3.4: break
        size -= .1
    top = edge + [Pos(0, 0, N1) * extrude(f, .8) for f in tx.faces()]
    return base, top


def tag():
    """선물 꼬리표: 휴대폰 카메라로 찍으면 트리의 Wi-Fi에 붙는 QR. 그림 창과 같은 판에서 찍으므로 앞면이 바닥을 보게 뒤집어 둔다(흰 면의 구멍으로 검정이 보인다)."""
    w = D["qr_w"] + 8 * 1.15; h = w + 13; body = lambda z, t: fillet((Pos(0, (h - w) / 2, z) * Box(w, h, t, align=MIN)).edges().filter_by(Axis.Z), 3) - Pos(0, h - w / 2 - 4.6, z) * cyl(2, -1, 3)
    tx = Text("ChristmaSMTree", font_size=4.8, font="Cooper Black", align=(Align.CENTER, Align.CENTER)); flip = lambda s: s.mirror(Plane.YZ); a = body(0, W1)
    for s in prism(D["qr"], -.1, 1): a -= flip(s)
    for f in tx.faces(): a -= flip(Pos(0, w / 2 + 1.2, -.1) * extrude(f, 1))
    return a, body(W1, W2 - W1)


def plunger(): return Rot(0, 90, 0) * (Cylinder(2.6, 1.2, align=MIN) + Cylinder(1.65, 7.0, align=MIN))          # 버튼. 금테 밖으로 1 mm쯤 나온다
def slider():
    """전원 스위치 손잡이. 아래가 트인 갈래가 스위치 레버를 위에서 잡는다. x 바깥쪽."""
    z = lambda x, w, d, z0, h: Pos(x, 0, z0) * Box(w, d, h, align=MIN); b = z(.7, 1.4, 12.5, -1.45, 4.2) + z(3.4, 5.0, 4.4, -1.45, 2.9) + z(-.85, 1.9, 5.0, -.6, 2.2)      # 갈래는 보드 윗면보다 위에 있다
    return b - z(-1.2, 2.1, 1.8, -.7, 1.2)


def plug():
    """나사 구멍을 가리는 금색 구슬."""
    return cyl(3.25, .4, 4.4) + (Pos(0, 0, 6.7) * Rot(90, 0, 0) * Sphere(4.4) & cyl(9, 4.3, 20))


# ---------- 배터리 받침단
FL, FB = -59.1, -61.5                                                # 받침단 바닥의 윗면과 아랫면
HOLD, HX, REST = (75.6, 21.1, 18.4), -.5, -56.9                      # 18650 한 칸 홀더(Voltly VLT-BH066)의 크기, 가운데 x, 엎어 놓은 홀더의 입구가 얹히는 높이
CELL_Z = REST + HOLD[2] - 10.2                                       # 배터리 가운데 높이. 접점이 홀더 바닥에서 10.2 mm
DX0, DX1, DY, EAR, TAB = -35.3, 34.3, 10.3, 18.6, 9.0               # 바닥의 배터리 구멍(x 범위, y 절반), 뚜껑 볼트 자리의 y, 뚜껑 혀의 폭 절반


def door(grow, z, h):
    """아래가 넓게 45도로 벌어진 네모. 위로 갈수록 좁아져 뚜껑이 안으로 빠지지 않고, 세워 찍어도 공중에 뜨는 데가 없다."""
    w = Box(DX1 - DX0 + 2 * grow, 2 * (DY + grow), .01).faces().sort_by(Axis.Z)[-1]; return extrude(Pos((DX0 + DX1) / 2, 0, z - .005) * w, h, taper=45)


def plinth():
    z0, z1 = FB, WB; lip = hexa(46.5, z1 - 4.6, z1); lip = chamfer(lip.edges().filter_by(Plane.XY).group_by(Axis.Z)[0], 1.99); b = hexa(47.5, z0, z0 + 4) + hexa(44.5, z0 + 3.9, z1 - 2.6) + lip
    b = chamfer(b.edges().filter_by(Plane.XY).group_by(Axis.Z)[0], .8)
    b -= hexa(42.2, FL, z1 + 1)
    for k in PLINTH_SCREWS: b += corner(k, D["screw_r"]) * cyl(5.2, z0, z1) & hexa(46.4, z0, z1)
    for k in PLINTH_SCREWS: b -= corner(k, D["screw_r"]) * cyl(1.7, z1 - 4 + FILM, z1 + 1); b -= corner(k, D["screw_r"]) * cyl(3.4, z0 - 1, z1 - 4)
    bx = lambda x0, x1, y0, y1, za, zb: Pos((x0 + x1) / 2, (y0 + y1) / 2, za) * Box(x1 - x0, y1 - y0, zb - za, align=MIN); e0, e1 = HX - HOLD[0] / 2, HX + HOLD[0] / 2
    for s in (-1, 1):                                                                            # 홀더를 옆에서 잡는 칸막이
        for q in (-1, 1): b += bx(min(q * 14, q * 30), max(q * 14, q * 30), min(s * 10.9, s * 12.5), max(s * 10.9, s * 12.5), FL - .1, -46)
    for a, c in ((e0, -1), (e1, 1)): b += bx(min(a - c * 3.2, a + c * .4), max(a - c * 3.2, a + c * .4), -11.5, 11.5, FL - .1, REST) + bx(min(a + c * .4, a + c * 2), max(a + c * .4, a + c * 2), -8, 8, FL - .1, REST + 6)          # 홀더의 양 끝이 얹히는 턱과 끝막이
    b += Pos(0, EAR, 0) * (cyl(7.7, FL - .1, z0 + 6.5) + cyl(4.4, z0 + 6, z0 + 15)) - bx(-9, 9, 9, 14, FL + .01, z0 + 6.6)                # 뚜껑 볼트가 박히는 기둥. 뚜껑의 목이 지나가는 앞쪽은 깎아서 공중에 뜨는 벽이 없게 한다
    b -= door(2.9, z0 - .5, 2.9) + bx(DX0, DX1, -DY, DY, FL - .1, FL + 6) + Pos(0, EAR, 0) * cyl(6.1, z0 - 1, z0 + 5) + bx(-5.9, 5.9, DY - .5, EAR, z0 - 1, z0 + 5) + Pos(0, EAR, 0) * cyl(1.35, z0 + 5 + FILM, z0 + 14)
    zc = (z0 + 4 + z1 - 4.6) / 2
    for v, d in ((0, 14.2), (-11.2, 8.6), (11.2, 8.6)):
        for i in range(3):                                                                       # 앞벽에 새긴 눈송이
            arm = [Box(2, 1.5, d)] + [Pos(0, 0, t * d * .30) * Rot(t2 * 52, 0, 0) * Pos(0, 0, t * d * .10) * Box(2, 1.2, d * .23) for t in (-1, 1) for t2 in (-1, 1)] if d > 12 else [Box(2, 1.4, d)]
            for a in arm: b -= side(FRONT_K, 44.5, v, zc) * Rot(60 * i, 0, 0) * a
    for s in prism(D["sign"]["back"], 0, 2): b -= side(USB_K, 44.5 - .7, 0, zc) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location * s          # 뒷벽에 새긴 사인
    for k in range(6): b -= side(k, 39.0) * cyl(5.3, z0 - 1, z0 + .4)                             # 고무발 자리
    return b


def lid():
    """배터리 뚜껑. 혀를 먼저 걸고 볼트 하나로 조인다. 바깥 면에 사인을 새긴다."""
    z0 = FB; b = door(2.02, z0 + .1, 2.3) + Pos(0, EAR, 0) * cyl(5.3, z0 + .1, z0 + 4.9) + Pos(0, (DY + EAR) / 2, z0 + .1) * Box(10.6, EAR - DY + 2, 2.3, align=MIN)
    e = DY - .28; tongue = extrude(Plane.YZ.location * poly([(-e + 4, FL - .3), (-e + .3, FL - .3), (-e + .3, FL), (-e - 2.2, FL + 2.5), (-e - 2.2, FL + 3.3), (-e + 1.5, FL + 3.3), (-e + 4, FL + .6)]), 2 * TAB); b += Pos(-TAB, 0, 0) * tongue
    b -= Pos(0, EAR, 0) * (cyl(3.2, z0 - 1, z0 + 3.2) + cyl(1.7, z0 + 3.2 + FILM, z0 + 6)); up = Plane((0, 0, z0 + .6), x_dir=(-1, 0, 0), z_dir=(0, 0, -1)).location                     # 바깥 면의 글자 (아래에서 봐서 바로)
    for n, x in (("foot", -9.5), ("year", 25.5)):
        for s in prism(D["sign"][n], 0, 2): b -= up * Pos(x, 0, 0) * s
    return b


def core():
    """날개 6장이 모이는 중심 기둥. 받침 보드 밑에서 나사로 잡고, 홈 여섯 개로 날개를 세워 준다."""
    C = D["core"]; foot = C["z0"] - .05; b = hexa(7.55, 0, foot).rotate(Axis.Z, 30) + cyl(C["r"], foot - 1, C["top"] - .6); b = chamfer(b.edges().filter_by(Plane.XY).group_by(Axis.Z)[-1], 1.2)          # 발의 납작한 면이 소켓 여섯 개를 본다. 날개의 아래 끝이 발 위에 얹혀서, 세게 눌러도 힘이 헤더 납땜에 걸리지 않는다
    for k in range(6):
        b -= corner(k, 0) * Pos(2.3, 0, foot) * Box(9, D["T"] + .26, 90, align=(Align.MIN, Align.CENTER, Align.MIN))
        b -= corner(k, 0) * Pos(2.3, 0, 0) * Plane.YZ.location * extrude(poly([(-D["T"] / 2 - .13, C["top"] - 3.6), (D["T"] / 2 + .13, C["top"] - 3.6), (D["T"] / 2 + 1.0, C["top"]), (-D["T"] / 2 - 1.0, C["top"])]), 9)          # 입구를 넓혀 날개가 저절로 들어간다
    b -= side(BAT_K, 0, 0) * Pos(0, 1.0, 0) * (Plane.XZ.location * extrude(poly([(5, -1), (12, -1), (12, 10.2), (5, 3.2)]), 6.3))          # 배터리 홀더의 핀을 꽂을 때 몸통이 지나가는 자리. 이 홈이 J2를 보게 세운다
    return b - cyl(1.35, -1, 11)


FRONT_K = 1
# ---------- 눈언덕 (여섯 조각 같은 모양, 조각 0은 0~60도). 속이 비어 받침 보드의 부품을 덮는다
SNOW, GIFT_R, GIFT_Z, SKIN = 40.7, 28.5, 17.6, 1.8
def hill(dz, ap):
    top = [(47.3, 0, 9.6), (42, 0, 13.6), (36, 0, 17.4), (28, 0, 18.7), (14, 0, 19.6), (0, 0, 20.6)]; top = [(x, 0, z + dz) for x, _, z in top]
    prof = Wire([Edge.make_line((0, 0, -2), (47.3, 0, -2)), Edge.make_line((47.3, 0, -2), top[0]), Edge.make_spline([Vector(*q) for q in top]), Edge.make_line(top[-1], (0, 0, -2))])
    return revolve(Face(prof), Axis.Z, 360) & hexa(ap, -3, 30)


def between(s, gap, far=None):                                         # 0도와 60도 사이, 양쪽 면에서 gap만큼 안쪽 (far: 60도 쪽만 따로)
    half = Pos(0, 100 + gap, 0) * Box(300, 200, 100); return s & half & Rot(0, 0, 60) * Pos(0, -100 - (gap if far is None else far), 0) * Box(300, 200, 100)


def wedge():
    b = between(hill(0, SNOW) & hexa(60, .4, 40), .1); hole = between(hill(-SKIN, SNOW - 1.3), 1.6, -1)                                                    # 60도 쪽에는 옆벽을 두지 않는다. 0도 쪽을 바닥에 대고 찍을 때 공중에서 시작하고, 옆 조각의 벽이 그 틈을 막아 준다
    hole += between(hill(-SKIN, 60) & cyl(22.4, -2, 17.4), -1)                                        # 소켓과 핀헤더가 서는 안쪽은 옆벽이 없다
    hole -= Rot(0, 0, 30) * Pos(GIFT_R, 0, 0) * cyl(9.6, GIFT_Z - SKIN, 30); b -= hole                # 선물 자리 밑은 두께를 지킨다
    b -= Rot(0, 0, 30) * Pos(40, 0, -1) * Box(8, 21.0, 5.0, align=MIN)                                 # 바깥벽 밑으로 USB, 스위치, 버튼, ESP32가 지나간다
    for k in (0, 1): b -= corner(k, D["screw_r"]) * cyl(5.7, 0, 30)
    for pts in ([(-1, -3), (-1, 9.4), (5.4, 9.4), (17.8, -3)], [(20, -3), (20, 4), (29.2, 4), (36.2, -3)]): b -= Plane.YZ.location * extrude(poly(pts), 60) & hexa(60, -5, 30) - hexa(SNOW - 1.31, -6, 31)          # 금테에 가려지는 바깥벽의 아래쪽. 세워 찍을 때 45도로 자라게 비스듬히 자른다
    for a in (0, 60): b -= Rot(0, 0, a) * (Plane.XZ.offset(-1.15).location * extrude(poly(D["foot"]), 2.3))
    b -= hexa(7.95, -1, D["core"]["z0"] + .1).rotate(Axis.Z, 30) + cyl(D["core"]["r"] + .35, -1, 30)
    b = max(b.solids(), key=lambda s: s.volume)
    b -= Rot(0, 0, 30) * Pos(GIFT_R, 0, 0) * cyl(8.4, GIFT_Z, 30)                                      # 선물 상자를 붙이는 편평한 자리
    return b


def gift(w, h, d):
    b = fillet((Pos(0, 0, 0) * Box(w, d, h, align=MIN)).edges().filter_by(Axis.Z), .6); r = w * .2
    rib = Pos(0, 0, 0) * Box(r, d + .8, h + .5, align=MIN) + Box(w + .8, r, h + .5, align=MIN)
    for s in (-1, 1): rib += Pos(s * w * .17, 0, h + .3) * Rot(0, s * 35, 0) * Box(w * .34, r * 1.1, 1.5, align=MIN)
    return b + rib


def ornament(d):
    """오너먼트 덮개. 바닥이 보드에서 0.8 mm 떠서 옆 커패시터를 피하고, 5 mm LED 윗부분에 끼운다. 벽이 0.85 mm라 흰색 PLA로도 빛이 고르게 퍼진다."""
    r = d / 2; b = Rot(90, 0, 0) * Sphere(r) & cyl(r + 1, .8, r + 1); b -= Pos(0, 0, 0) * Box(5.2, 5.2, 1.75, align=MIN); inner = Rot(90, 0, 0) * Sphere(r - .85) & cyl(r, 1.7, r)
    return b - inner


def neck():
    """별 밑을 감싸는 고정 링 반쪽. 같은 것 두 개를 맞물린다."""
    r = D["neck_r"] + .2; o = r + 2.9; b = (cyl(o, -1.5, 1.5) - cyl(r, -3, 3)) & Pos(0, 20, 0) * Box(60, 40, 10); m = (r + o) / 2
    return b - Pos(-m, 0, 0) * Rot(-90, 0, 0) * Cylinder(.95, 2.6, align=MIN) + Pos(m, 0, 0) * Rot(90, 0, 0) * Pos(0, 0, -1.2) * Cylinder(.82, 3.4, align=MIN)


# ---------- 전자 부품 자리 (간섭 검사용)
def electronics():
    out = {"받침 보드": hexa(D["pcb_r"] * C30, -1.6, 0) - Pos(0, 0, -3) * extrude(poly([(x, -y) for x, y in D["hole"]]), 6)}
    for i in range(6):
        out[f"소켓 {i}"] = corner(i, D["RC"]) * Pos(0, -D["head_y"], 0) * (Box(10.2, 2.5, D["socket_h"], align=MIN) + Box(10.2, 5.4, .5, align=MIN))
        z = D["core"]["z0"]; y = D["T"] / 2; out[f"헤더 {i}"] = corner(i, D["RC"]) * (Pos(0, -y - 1.25, z) * Box(10.16, 2.5, 2.5, align=MIN) + Pos(0, -y - .75, z + 2.5) * Box(8.3, 1.5, 4.9, align=MIN))
    for r, pts, h in D["low"]: out[r] = extrude(poly([(x, -y) for x, y in pts]), h)
    for r, k, u, v, n, w in D["plugs"]: out[f"플러그 {r}"] = side(k, u - .05 - (n - 1) / 2, v, .4) * Box(n - 1, w - .6, 5.2, align=MIN)          # 플러그가 꽂히며 지나가는 자리
    out["기둥 나사"] = cyl(2.9, -4.7, -1.6)
    half = extrude(poly(D["half"]), D["T"]); b = Plane.XZ.location * Pos(0, 0, -D["T"] / 2) * half
    for i in range(6): out[f"트리 {i}"] = Rot(0, 0, 60 * i) * b
    return out


if __name__ == "__main__":
    parts = {}; say = lambda *a: print(*a, flush=True)
    def keep(name, s, color, n, note=""): s = s if isinstance(s, (Solid, Compound)) else Compound(children=[]) if s is None else s; parts[name] = (s, color, n, note); v = s.volume / 1000; bb = s.bounding_box().size; assert s.solids() and v > .005, f"빈 모형: {name}"; say(f"{name:16s} {n:3d}개  {bb.X:6.1f} x {bb.Y:6.1f} x {bb.Z:5.1f} mm  {v:6.1f} cm3  조각 {len(s.solids())}  {'' if s.is_valid else '모양 오류'}")
    keep("pot", pot(), "red", 1); keep("liner", liner(), "white", 1); keep("rim", rim(), "gold", 1); keep("plinth", plinth(), "white", 1); keep("lid", lid(), "white", 1); keep("core", core(), "white", 1); keep("snow", wedge(), "white", 6)
    for k in range(6): w, b = panel(k); keep(f"window{k+1}_white", w, "white", 1); keep(f"window{k+1}_black", b, "black", 1)
    for i, k in enumerate(PLATE): w, b = plate(k); keep(f"plate{i+1}_red", w, "red", 1); keep(f"plate{i+1}_gold", b, "gold", 1)
    w, b = tag(); keep("tag_white", w, "white", 1); keep("tag_black", b, "black", 1)
    keep("nose", nose(), "red", 1); keep("button", plunger(), "gold", 2); keep("switch", slider(), "gold", 1); keep("plug", plug(), "gold", 6); keep("clamp", clamp(), "gold", 6); keep("neck_ring", neck(), "gold", 2)
    cnt = [12 * D["caps"].count(i) for i in range(3)]
    for i, d in enumerate(D["cap_d"]): keep(f"ornament{i+1}", ornament(d), "clear", cnt[i])
    for i, s in enumerate(((10, 8, 10), (8.5, 10, 8.5), (11, 6.5, 8.5))): keep(f"gift{i+1}", gift(*s), "mixed", 2)
    for k in range(6): keep(f"window{k+1}", parts[f"window{k+1}_white"][0] + parts[f"window{k+1}_black"][0], "white/black", 1)
    for i in range(3): keep(f"plate{i+1}", parts[f"plate{i+1}_red"][0] + parts[f"plate{i+1}_gold"][0], "red/gold", 1)
    keep("tag", parts["tag_white"][0] + parts["tag_black"][0], "white/black", 1)
    bed = {"rim": Rot(180, 0, 0), "button": Rot(0, -90, 0), "snow": Rot(90, 0, 0), "clamp": Rot(180, 0, 0)}                                    # 찍기 좋은 방향으로 돌려 낸다 (금테와 누름쇠는 뒤집어서, 눈언덕은 옆면으로 세워서)
    for f in OUT.glob("*.stl"): f.unlink()
    for n, (s, *_ ) in parts.items(): export_stl(bed[n] * s if n in bed else s, str(OUT / f"{n}.stl"), tolerance=.02, angular_tolerance=.15)

    # ---------- 조립해 보기와 간섭 검사
    P = {n: v[0] for n, v in parts.items()}; A = {"pot": P["pot"], "liner": P["liner"], "rim": P["rim"], "plinth": P["plinth"], "lid": P["lid"], "core": P["core"]}
    for k in range(6):
        A[f"snow{k}"] = Rot(0, 0, 60 * k) * P["snow"]
        up = side(k, PA - .8, -(PW - .5) / 2, -35.1) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location; A[f"window{k+1}"] = up * Compound([P[f"window{k+1}_white"], P[f"window{k+1}_black"]]); A[f"gift{k}"] = Rot(0, 0, 60 * k + 30) * Pos(GIFT_R, 0, GIFT_Z) * P[f"gift{k % 3 + 1}"]; A[f"plug{k}"] = corner(k, D["screw_r"]) * Pos(0, 0, 5.3) * P["plug"]; A[f"clamp{k}"] = corner(k, 0) * P["clamp"]
    for i, v in enumerate((-3.6, 3.6)): A[f"button{i}"] = side(BTN_K, 43.35, v, BTN_Z) * P["button"]
    A["switch"] = side(SW_K, 43.8, 0, SW_Z) * P["switch"]
    for i, k in enumerate(PLATE):
        at = side(k, RO - PLATE_IN, 0, PLATE_Z) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location; A[f"plate{i+1}r"] = at * P[f"plate{i+1}_red"]; A[f"plate{i+1}g"] = at * P[f"plate{i+1}_gold"]
    hb = Pos(HX, 0, REST) * (Box(*HOLD, align=MIN) - Pos(0, 0, -1) * Box(HOLD[0] - 4, HOLD[1] - 2.4, HOLD[2] + .15, align=MIN) - Pos(0, 0, -1) * Box(HOLD[0] - 8, 60, 5.5, align=MIN)); A["battery0"] = hb; A["battery1"] = Pos(HX + 1.5 - 32.5, 0, CELL_Z) * Rot(0, 90, 0) * Cylinder(9.3, 65, align=MIN)          # 엎어 놓은 홀더와 배터리
    for i in (0, 1): A[f"neck{i}"] = Pos(0, 0, D["neck_z"]) * Rot(0, 0, 30 + 180 * i) * P["neck_ring"]
    for j in range(6):
        for s in (1, -1):
            for q, (r, z, d) in enumerate(D["orn"]):
                o = P[f"ornament{D['cap_d'].index(d) + 1}"]; A[f"ornament{j}{s}{q}"] = Rot(0, 0, 60 * j) * Pos(r, s * D["T"] / 2, z) * Rot(-90 * s, 0, 0) * o
    E = electronics(); box = {n: s.bounding_box() for n, s in {**A, **E}.items()}; ov = lambda a, b: all(getattr(box[a].min, c) < getattr(box[b].max, c) - .01 and getattr(box[b].min, c) < getattr(box[a].max, c) - .01 for c in "XYZ")
    bad = 0; names = list(A); allow = {("button0", "SW2"), ("button0", "SW3"), ("button1", "SW2"), ("button1", "SW3"), ("switch", "SW1")}
    for i, a in enumerate(names):
        for b in names[i + 1:] + list(E):
            if a.startswith("ornament") and not (b.startswith("ornament") or b.startswith("트리")) or not ov(a, b): continue
            if a.startswith("ornament") and b.startswith("ornament") and a[8] == b[8] and a[9:] == b[9:]: continue
            x = (A[a] if a in A else E[a]) & (A[b] if b in A else E[b]); v = sum(s.volume for s in x.solids()) if x is not None and hasattr(x, "solids") else 0
            if v > .05 and (a, b) not in allow: bad += 1; bb = x.bounding_box(); say(f"  겹침 {a} / {b}: {v:.2f} mm3, 자리 x {bb.min.X:.1f}~{bb.max.X:.1f} y {bb.min.Y:.1f}~{bb.max.Y:.1f} z {bb.min.Z:.1f}~{bb.max.Z:.1f}")
    for p in [n for n in E if n.startswith("플러그")]:                    # 플러그와 받침 보드 부품
        for n in E:
            if n == p.split()[1] or n.startswith("플러그") or not ov(p, n): continue
            x = E[p] & E[n]; v = sum(s.volume for s in x.solids()) if x is not None and hasattr(x, "solids") else 0
            if v > .05: bad += 1; say(f"  겹침 {p} / {n}: {v:.2f} mm3")
    reach = max([r * C30 + .5 * D["T"] / 2 for r, z in D["half"] if z > RT] + [(r + d / 2) * C30 + .5 * (D["T"] / 2 + d / 2) for r, z, d in D["orn"]]); ok = reach < 41.0 - .5; bad += not ok; say(f"나무에서 가장 넓은 곳 {reach:.2f}, 금테 구멍 41.0 (변까지 거리) {'씌울 수 있음' if ok else '<- 금테가 안 들어감'}")
    low = min(z for r, z in D["half"] if r > 42.3 and z > 20); key = 2.4 + 3 - 1.3 + 18 + 1; ok = low > key + 2; bad += not ok; say(f"금테 나사 바로 위의 가지 밑 {low:.1f}, 꽂은 2.5 mm 육각렌치의 짧은 쪽(18 mm) 꼭대기 {key:.1f} {'돌릴 수 있음' if ok else '<- 렌치가 가지에 걸림'}")
    say("간섭", bad, "곳")
    export_step(Compound(list(A.values())[:40]), str(OUT / "assembly.step")) if "--step" in sys.argv else None
    M = {n: s for n, s in {**A, **{k: v for k, v in E.items() if k[:2] in ("받침", "소켓", "헤더", "트리")}}.items()}
    if "--glb" in sys.argv:
        col = {"clamp": (.62, .42, .1), "plate1r": (.4, .02, .03), "plate2r": (.4, .02, .03), "plate3r": (.4, .02, .03), "plate": (.75, .5, .13), "battery0": (.05, .05, .06), "battery": (.05, .12, .30), "lid": (.8, .8, .82), "core": (.9, .92, .95), "pot": (.36, .03, .035), "liner": (.9, .9, .9), "rim": (.62, .42, .1), "plinth": (.8, .8, .82), "snow": (.9, .92, .95), "window": (.5, .55, .7), "gift": (.45, .04, .05), "plug": (.65, .45, .12), "button": (.65, .45, .12), "switch": (.65, .45, .12), "neck": (.65, .45, .12), "ornament": (.75, .1, .1), "받침": (.03, .2, .08), "소켓": (.05, .05, .06), "헤더": (.05, .05, .06), "트리": (.03, .25, .1)}
        import numpy as np; pack = []
        for n, s in M.items():
            v, t = s.tessellate(.05, .25); c = next(c for k, c in col.items() if n.startswith(k)); pack.append(dict(name=n, c=c, v=[round(q, 3) for p in v for q in (p.X, p.Y, p.Z)], t=[i for q in t for i in q]))
        (pathlib.Path(tempfile.gettempdir()) / "christmasmtree_asm.json").write_text(json.dumps(pack))
    look = {"clamp": (.60, .40, .09), "plate1r": (.36, .02, .03), "plate2r": (.36, .02, .03), "plate3r": (.36, .02, .03), "plate": (.85, .60, .18), "pot": (.30, .025, .03), "rim": (.60, .40, .09), "plinth": (.74, .76, .80), "lid": (.74, .76, .80), "core": (.80, .83, .88), "snow": (.80, .83, .88), "plug": (.65, .45, .12), "neck": (.62, .43, .10), "button": (.6, .4, .09), "switch": (.6, .4, .09)}; mesh = []
    GC = [((.42, .03, .04)), ((.05, .26, .12)), ((.70, .66, .58))]                              # 미리보기용 성긴 모형
    for n, s in A.items():
        c = next((c for k, c in look.items() if n.startswith(k)), GC[int(n[4]) % 3] if n.startswith("gift") else None)
        if c: v, t = s.tessellate(.12, .6); mesh.append(dict(n=n, c=c, v=[round(q, 2) for p in v for q in (p.X, p.Y, p.Z)], t=[i for q in t for i in q]))
    (OUT / "mesh.json").write_text(json.dumps(mesh, separators=(",", ":")))
    (OUT / "parts.json").write_text(json.dumps({n: dict(color=c, count=k, cm3=round(s.volume / 1000, 2), size=[round(getattr(s.bounding_box().size, a), 1) for a in "XYZ"]) for n, (s, c, k, _) in parts.items()}, indent=1), encoding="utf8"); sys.exit(bool(bad))
