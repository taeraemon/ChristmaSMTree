"""3D 프린팅 부품을 만든다: 02_Hardware/Mechanical/print/*.stl, *.step, 그리고 간섭 검사.

z = 0은 받침 보드 윗면, 각도는 위에서 봐서 반시계. 창문 k의 방향은 30 + 60k도.
build123d가 있는 파이썬이 필요하다. 일반 파이썬으로 부르면 2D 모양을 꺼낸 뒤 BUILD123D_PY로 다시 부른다.
"""
import json, math, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
B3D = os.environ.get("BUILD123D_PY", str(ROOT.parent / "Antares/02_Hardware/Mechanical/.venv/Scripts/python.exe"))
DATA = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_print.json"
OUT = ROOT / "02_Hardware/Mechanical/print"

if "--build" not in sys.argv:
    sys.path.insert(0, str(ROOT / "03_Software/tools")); import paths
    import geometry as g, lantern as ln, fplib, sign
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely import affinity
    from shapely.ops import unary_union
    from kisch import netlist
    polys = lambda s: [[list(p.exterior.coords)[:-1], [list(i.coords)[:-1] for i in p.interiors]] for p in getattr(s, "geoms", [s]) if not p.is_empty and p.area > .05]
    foot = g.HALF.intersection(box(0, 0, 60, 40))
    pl = json.loads((ROOT / "02_Hardware/Electrical/Base/placement.json").read_text(encoding="utf8")); comps = netlist("Base")[1]; H = {"J1": 3.3, "U4": 3.3, "J2": 2.7, "BZ1": 3.1, "D1": 2.5, "U1": 1.8, "SW1": 1.6, "SW2": 2.1, "SW3": 2.1}
    low = [[r, list(fplib.placed(comps[r][1], *p)[1].convex_hull.exterior.coords)[:-1], H.get(r, 1.4)] for r, p in pl["place"].items() if not (r[0] == "J" and r not in H)]
    L = g.leds(); big = [[r, z] for r, z, k in L if k == "B"]
    # 눈언덕의 속: 날개가 내려오는 홈, 그 사이의 빈 칸. 칸은 여섯 개가 똑같고, 천장은 반 mm씩 좁아지는 45도 계단이라 서포트 없이 찍힌다
    sp = lambda s, a: affinity.rotate(s, a, origin=(0, 0)); hexg = lambda ap, rot=0: sp(Polygon([(ap / math.cos(math.pi / 6) * math.cos(math.radians(60 * k)), ap / math.cos(math.pi / 6) * math.sin(math.radians(60 * k))) for k in range(6)]), rot)
    slot = box(0, -1.1, 22.4, 1.1).union(box(g.RC - 5.45, -g.HEAD_Y - 1.7, g.RC + 5.45, 0)); wall = slot.buffer(1.6, join_style=2).union(box(0, -2.2, 60, 2.2)); lug = Point(43.8, 0).buffer(9.0, 48)
    room = hexg(37.7).intersection(Polygon([(0, 0), (80, 0), (80 * math.cos(math.pi / 3), 80 * math.sin(math.pi / 3))])); room = room.difference(unary_union([wall, sp(wall, 60), lug, sp(lug, 60), hexg(9.45, 30)])).buffer(-1).buffer(1)
    vault = [[2.1, 3.5, polys(room)]] + [[5.5 + .5 * i, .51, polys(room.buffer(-.5 * (i + 1), join_style=2))] for i in range(12) if not room.buffer(-.5 * (i + 1)).is_empty]
    tip = g.HALF.intersection(box(0, 151.9, 60, 170))                  # 꼭대기 캡이 씌워지는 별의 맨 위 꼭지
    DATA.write_text(json.dumps(dict(foot=polys(foot.buffer(.3).simplify(.02))[0][0], half=polys(g.HALF.simplify(.03))[0][0], T=g.T, RC=g.RC, socket_h=g.SOCKET_H, head_y=g.HEAD_Y, hole=pl["hole"], screw=pl["screws"], screw_r=43.8, pcb_r=pl["R"], low=low, plugs=pl["plugs"], slot=polys(slot)[0][0], vault=vault, tip=polys(tip.buffer(.25))[0][0], tip_in=polys(tip.buffer(1.1))[0][0], tip_z=tip.bounds[3],
                                    W=ln.W, H=ln.H, panels=[{k: polys(p[k]) for k in p} for p in ln.panels()], lift=g.FOOT[1], core=dict(edge=g.EDGE_CORE, top=g.CORE_TOP, r=g.CORE_R, z0=g.Z0), sign=dict(plate=polys(sign.shape(width=37.0)), back=polys(sign.shape(width=36.0).buffer(.05)), foot=polys(sign.shape(width=48.0).buffer(.06)), year=polys(sign.shape('2026', 14.0).buffer(.06))))))
    import cv2, numpy as np                                           # 휴대폰 연결용 QR (Wi-Fi 이름과 비밀번호)
    e = cv2.QRCodeEncoder_create(); qr = e.encode("WIFI:T:WPA;S:ChristmaSMTree;P:merryxmas;;"); ys, xs = np.where(qr == 0); qr = qr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; M = 1.15; n = len(qr)
    im = cv2.copyMakeBorder(cv2.resize(qr, None, fx=10, fy=10, interpolation=cv2.INTER_NEAREST), 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255); assert cv2.QRCodeDetector().detectAndDecode(im)[0].startswith("WIFI:T:WPA;S:ChristmaSMTree"), "QR을 다시 읽지 못함"
    dots = unary_union([box((x - n / 2) * M, (n / 2 - y - 1) * M, (x + 1 - n / 2) * M, (n / 2 - y) * M) for y in range(n) for x in range(n) if qr[y, x] == 0]).buffer(.03, join_style=2)
    d = json.loads(DATA.read_text()); d["qr"] = polys(dots); d["qr_w"] = n * M; DATA.write_text(json.dumps(d))
    HUE = [[.62, .006, .006], [.80, .30, .015], [.010, .30, .03]]; name = {f"{j}{s}{q}": HUE[((2 * j + (s < 0)) * 2 + q) % 3] for j in range(6) for s in (1, -1) for q in range(len(big))}                  # 렌더용 큰 LED의 색과 자리
    G = json.loads((ROOT / "02_Hardware/Electrical/Tree/gold.json").read_text(encoding="utf8"))
    (DATA.parent / "christmasmtree_leds.json").write_text(json.dumps(dict(hue=name, small=[[r, z, z > g.TOP + 1] for r, z, k in L if k == "S"], big=big, half=polys(g.HALF.simplify(.02)), pins=g.PIN_R, z0=g.Z0, head_back=g.HEAD_BACK, head_y=g.HEAD_Y, rc=g.RC, silk=[[[[[x, -y] for x, y in q], []] for q in s["silk"]] for s in G["side"]], gold=[[[[[x, -y] for x, y in q], []] for q in s["poly"]] + [[[[x + G["bead_d"] / 2 * math.cos(a * math.pi / 10), -y + G["bead_d"] / 2 * math.sin(a * math.pi / 10)] for a in range(20)], []] for x, y in s["bead"]] for s in G["side"]], panels=[{k: polys(p[k]) for k in p} for p in ln.panels()], W=ln.W, H=ln.H, T=g.T)))
    code = subprocess.run([B3D, __file__, "--build", *sys.argv[1:]]).returncode
    if not code: import star; star.add(OUT)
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


# ---------- 금색 테두리. 날개보다 먼저 씌운다. 버튼판과 스위치는 다 씌운 뒤에 바깥에서 끼운다
RO, RT, RB, SEAT = 49.2, 9.5, -9.0, 2.1           # SEAT: 눈언덕의 귀가 얹히는 턱. 볼트가 귀, 턱, 받침 보드, 화분 기둥을 차례로 눌러 한꺼번에 잡는다
EDGE = 42.87                                      # 받침 보드의 변까지 거리


def rim():
    b = hexa(RO, RB, RT) - hexa(46.75, RB - 1, WT + .15) - hexa(43.5, WT + .14, 0) - hexa(41.0, -20, RT + 1)
    b = chamfer(b.edges().filter_by(Plane.XY).group_by(Axis.Z)[-1], 1.0)
    for k in range(6):
        b -= corner(k, D["screw_r"]) * cyl(8.3, SEAT, RT + 1)
        for v in (-17.5, 17.5): b += side(k, 0, v) * Plane.XZ.offset(-1.5).location * extrude(poly([(EDGE + .12, 0), (EDGE + .12, -3.4), (43.6, -5.4), (43.6, 0)]), 3)          # 받침 보드의 변에 바로 닿아 자리를 잡는 갈비. 버튼과 스위치가 어긋나지 않게 한다
    b -= side(USB_K, 46, 0, USB_Z) * Box(14, 20.0, 9.2)                        # USB 포트의 속통 자리. 겉은 앞판이 가린다
    b -= side(USB_K, 44.0, 0, RB - 1) * Box(2.0, 11.4, 11, align=MIN)           # 금테를 내릴 때 USB 커넥터 끝이 지나가는 홈
    b -= side(ESP_K, 42.0, 0, -.5) * Box(3.4, 19.8, 4.2, align=MIN)            # ESP32 모듈의 안테나 끝
    for k in (*PLATE, BTN_K, SW_K, USB_K):                                     # 판 자리. 양 끝의 작은 갈비가 판을 꽉 문다
        h, zc = (USB_H, USB_ZC) if k == USB_K else (PLATE_H, PLATE_Z)
        b -= side(k, RO - PLATE_IN, 0, zc - h / 2 - .15) * Pos(0, -PLATE_W / 2 - .15, 0) * Box(3, PLATE_W + .3, h + .3, align=(Align.MIN,) * 3)
        for s in (-1, 1): b += side(k, RO - .55, s * (PLATE_W / 2 + .24), zc - 3) * Cylinder(.3, 6, align=MIN)
    at = lambda k, u0, u1, v0, v1, z0, z1: side(k, (u0 + u1) / 2, (v0 + v1) / 2, z0) * Box(u1 - u0, v1 - v0, z1 - z0, align=MIN); OUTER = RO - PLATE_IN + .01
    b -= at(BTN_K, 40.3, 43.7, -7.3, 7.3, -.5, 2.7) + at(BTN_K, OUTER - .9, OUTER, -22.8, 22.8, PLATE_Z + KEY[0] - .4, PLATE_Z + KEY[1] + .4)                                        # 단추 몸통이 지나가는 자리와 버튼 혀가 눌려 들어가는 자리
    for v in (-3.6, 3.6): b -= at(BTN_K, 43.5, OUTER, v - 1.95, v + 1.95, 0, 2.95)                                                                                                # 누름 막대
    b -= at(SW_K, 40.9, 43.7, -4.7, 4.7, -.5, 2.9) + at(SW_K, 43.4, 46.4, -3.95, 3.95, -1.8, 2.8) + at(SW_K, 46.3, OUTER, -6.5, 6.5, -1.8, 2.8)                                   # 스위치 손잡이: 레버를 무는 갈래, 목, 날개판
    for k, vs in ((BTN_K, PIN_V), (SW_K, PIN_V), (USB_K, USB_PIN_V)):
        for v in vs: b -= side(k, OUTER - 4.6, v, PLATE_Z + PIN_Y) * Rot(0, 90, 0) * Cylinder(1.45, 4.7, align=MIN)
    return b


FILM = .2                                         # 아래를 보는 볼트 머리 자리의 구멍을 막는 얇은 막. 공중에 뜨는 첫 층이 곧게 걸쳐지게 하고, 볼트를 밀면 뚫린다
PLATE, PLATE_W, PLATE_H, PLATE_IN, PLATE_Z = {1: "Merry Christmas", 2: None, 5: "ChristmaSMTree"}, 51.0, 10.6, 1.0, -.6          # None은 만든 사람의 사인
USB_H, USB_ZC, USB_PIN_V, LAMP_Z = 12.4, .3, (-20.0, 20.0), .4          # C타입 앞판: 높이, 가운데 높이, 핀 자리, 충전 표시등의 높이. 플러그 구멍이 들어가게 다른 판보다 조금 높다(아래 끝은 같다)
USB_BACK, USB_FLOOR, USB_WALL, USB_MOUTH = 43.1, 43.46, .84, (9.8, 4.1)    # 속통: 바닥 뒷면과 윗면의 반지름, 벽 두께(두 줄), 뚫린 자리. 커넥터 입(8.94 x 3.26)은 43.25, 다 꽂은 플러그 머리는 43.7, 보드 끝은 42.87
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


# ---------- 바깥에서 끼우는 버튼판과 스위치판. 이름판과 크기가 같고, 글자가 보이는 앞면을 바닥에 대고 찍는다. 빨강 0.84 뒤에 금색
KEY, PIN_V, PIN_Y, FACE = (-1.7, 3.5), (-20.0, 0, 20.0), -3.75, N1 + .8          # 버튼 혀의 아래와 위, 눌러 끼우는 핀의 자리, 판 두께. 좌표는 판의 가운데에서 x 오른쪽, y 위, z 바깥쪽


def word(s, x, w, h, y=0):
    size = 12.0
    while True:
        tx = Text(s, font_size=size, font="Cooper Black", align=(Align.CENTER, Align.CENTER)); bb = tx.bounding_box().size
        if bb.X < w and bb.Y < h: return [Pos(x, y, .8) * extrude(f, 1) for f in tx.faces()]
        size -= .1


def face(words, holes, h=None, pins=None, pin_y=None):
    """빨간 앞판과 금색 뒤판. 글자는 빨강을 뚫어 뒤의 금색이 보인다."""
    h = h or PLATE_H; pins = pins or PIN_V; pin_y = PIN_Y if pin_y is None else pin_y
    blank = lambda z, t: Pos(0, 0, z) * fillet(Box(PLATE_W, h, t, align=MIN).edges().filter_by(Axis.Z), 1.6); red, gold = blank(.8, N1), blank(0, .8)
    for s in words: red -= s
    for s in holes: red -= s; gold -= s
    for v in pins: p = Pos(v, pin_y, .1) * Rot(180, 0, 0) * (Cylinder(1.4, 3.6, align=MIN) + Pos(0, 0, 3.6) * Cone(1.4, 1.0, .5, align=MIN)); gold += p
    return red, gold


def buttons():
    """MODE와 EFFECT. 판에 혀 두 개가 달려 있고, 혀 뒤의 막대가 금테를 지나 보드의 단추 끝 0.3 mm 앞까지 간다. 따로 끼우는 버튼이 없다."""
    bx = lambda x0, x1, y0, y1: Pos((x0 + x1) / 2, (y0 + y1) / 2, -1) * Box(x1 - x0, y1 - y0, 4, align=MIN); g0, g1 = KEY[0] - .6, KEY[1] + .6; ym = sum(KEY) / 2
    red, gold = face(word("MODE", -8.6, 14.4, 3.9, ym) + word("EFFECT", 8.6, 14.4, 3.9, ym), [bx(-22.5, 22.5, g0, KEY[0]), bx(-22.5, 22.5, KEY[1], g1), bx(-.6, .6, g0, g1)])
    for s in (-1, 1):
        gold -= Pos(s * 19.5, ym, -1) * Box(6, KEY[1] - KEY[0], 1.8, align=MIN)                                                        # 휘는 목은 빨강 0.84만 남긴다
        gold += Pos(s * 3.6, 2.05, .1) * Rot(180, 0, 0) * chamfer(Box(3.0, 2.1, RO - PLATE_IN - TIP + .1, align=MIN).edges().group_by(Axis.Z)[-1], .3)
    return red, gold


TIP = 42.80 + .30                                 # 누름 막대의 끝. 단추 끝은 가운데에서 42.80, 눌리는 거리는 0.2(0.1~0.3)
def power():
    """ON / OFF. 가운데 창으로 손잡이가 나오고, 손잡이의 날개판을 뒤에서 가둔다."""
    return face(word("ON", -14.2, 12, 5.6, .9) + word("OFF", 14.2, 14, 5.6, .9), [Pos(0, 1.1, -1) * Box(6.8, 4.5, 4, align=MIN)])


def pill(w, t, y, z, h):
    """가로 w, 세로 t인 알약 모양. z에서 h만큼 세운다."""
    return Pos(0, y, z) * (Box(w - t, t, h, align=MIN) + Pos(-(w - t) / 2, 0, 0) * Cylinder(t / 2, h, align=MIN) + Pos((w - t) / 2, 0, 0) * Cylinder(t / 2, h, align=MIN))


def usb_plate():
    """C타입 포트 앞판. 가운데는 플러그 머리(규격 최대 12.35 x 6.5)만 지나가는 알약 구멍, 빨강을 더 넓게 따서 금색 테가 보인다. 양옆의 작은 구멍으로 충전 표시등이 보인다."""
    y = USB_Z - USB_ZC; lamps = [Pos(s * 8.4, LAMP_Z - USB_ZC, -1) * Cylinder(1.2, 4, align=MIN) for s in (-1, 1)]
    red, gold = face(word("CHG", -16.6, 11, 5.6, .2) + word("FULL", 16.6, 11, 5.6, .2), [pill(12.8, 6.8, y, -1, 4), *lamps], h=USB_H, pins=USB_PIN_V, pin_y=PLATE_Z + PIN_Y - USB_ZC)
    return red - pill(14.0, 8.0, y, .8, 4), gold


def usb_cup():
    """앞판 구멍 뒤에 넣는 속통. 커넥터 입만 남기고 바닥을 막아 보드가 안 보인다. 바닥을 베드에 대고 찍어 다리도 돌출도 없다.
    x는 가로, y는 위(커넥터 가운데가 0), z는 바닥 뒷면에서 바깥쪽. 위쪽 두 귀가 좌우를, 위아래 갈비가 앞뒤 흔들림을 잡는다."""
    L = RO - PLATE_IN - .2 - USB_BACK; w, t = 12.8 + 2 * USB_WALL, 6.8 + 2 * USB_WALL; (mw, mt) = USB_MOUTH
    b = pill(w, t, 0, 0, L)                                             # 앞판, 보드, 금테와 0.2 mm 넘게 띄운다. 금테 자리의 천장이 조금 처져도 들어간다
    for s in (-1, 1): b += Pos(s * (w / 2 - .6 + 9.8) / 2, 2.3, 0) * Box(9.8 - w / 2 + .6, 3.0, 1.0, align=MIN)
    for x in (-2.4, 2.4):                                               # 갈비만 눌리며 문다. 아래 끝은 45도라 걸리지 않고 들어간다
        for y in (-1, 1): b += Pos(x, y * (t / 2 - .05), .8) * (Cone(.05, .45, .4, align=MIN) + Pos(0, 0, .4) * Cylinder(.45, L - 1.6, align=MIN))
    return b - pill(12.8, 6.8, 0, USB_FLOOR - USB_BACK, L) - pill(mw, mt, 0, -1, 3)


def knob():
    """전원 스위치 손잡이. x는 가운데에서 바깥쪽. 갈래가 레버(폭 1.3, 두께 1.0, 보드 위 0.23~1.25)를 위와 양옆에서 문다. 스위치가 1.6 mm 움직이고 손잡이는 2.4 mm까지 갈 수 있다."""
    bx = lambda x0, x1, w, z0, z1: Pos((x0 + x1) / 2, 0, z0) * Box(x1 - x0, w, z1 - z0, align=MIN); z0, z1 = -1.6, 2.6
    grip = chamfer(bx(47.9, 51.4, 4.4, z0, z1).edges().group_by(Axis.X)[-1], .5)
    b = grip + bx(46.45, 48.05, 10.4, z0, z1) + bx(43.25, 46.5, 5.2, z0, z1) + bx(41.9, 43.3, 5.2, .3, z1)
    b -= Pos(0, 0, .2) * extrude(poly([(41.8, -1.35), (42.4, -.78), (43.3, -.78), (43.3, .78), (42.4, .78), (41.8, 1.35)]), 1.3)                # 입구를 벌려 레버를 찾아 들어간다
    for y in (-1.1, 0, 1.1): b -= Pos(51.5, y, z0 - 1) * Cylinder(.35, 7, align=MIN)                                                               # 손톱이 걸리는 골
    return b


def plug():
    """볼트 구멍에 눌러 끼우는 금색 구슬. 기둥의 가는 갈비 세 개가 구멍을 문다."""
    b = cyl(3.15, 0, 2.8) + (Pos(0, 0, 5.0) * Rot(90, 0, 0) * Sphere(4.4) & cyl(9, 2.7, 20))
    for a in range(3): b += Rot(0, 0, 120 * a) * Pos(3.12, 0, .5) * Cylinder(.35, 2.3, align=MIN)
    return b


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
# ---------- 눈언덕. 한 덩어리이고 바닥이 평평해서 그대로 놓고 찍는다. 여섯 방향이 똑같아 아무 쪽으로나 얹는다. 날개는 얹은 뒤에 위에서 홈으로 꽂는다
SNOW, SB, HEAD_Z, BALL_Z, GIFT_R, GIFT_Z = 40.7, 2.2, 3.8, 9.75, 28.5, 17.4          # 변까지 거리, 바닥 높이, 볼트 머리가 앉는 높이, 구슬 자리, 선물 자리
def snow():
    top = [(53.0, 4.6), (47.3, 9.6), (42, 13.3), (36, 16.7), (28, 18.5), (20, 18.7), (10, 18.7), (0, 18.7)]; prof = Wire([Edge.make_line((0, 0, -2), (53, 0, -2)), Edge.make_line((53, 0, -2), (53, 0, 4.6)), Edge.make_spline([Vector(x, 0, z) for x, z in top]), Edge.make_line((0, 0, 18.7), (0, 0, -2))])
    b = hexa(SNOW, SB, 30)
    for k in range(6): b += corner(k, D["screw_r"]) * cyl(8.0, SB, 30)
    b = b & revolve(Face(prof), Axis.Z, 360); wide = Pos(0, 0, 17.75) * extrude(poly(D["slot"]), 1.4, taper=-40); cut = []          # 깎을 것을 모아서 한 번에 깎는다 (하나씩 깎으면 열 배 느리다)
    for k in range(6):
        cut += [Rot(0, 0, 60 * k) * s for z, h, ps in D["vault"] for s in prism(ps, z, h)]
        cut += [corner(k, 0) * Pos(0, 0, SB - 1) * extrude(poly(D["slot"]), 30), corner(k, 0) * wide]                                                # 날개가 내려오는 홈. 입구를 벌린다
        cut += [corner(k, 0) * Pos(13.0, 1.95, SB - 1) * Box(7.0, 2.5, 3.6, align=MIN)]                                                              # 배터리 전선이 지나가는 문. 부저 소리도 여기로 나온다
        cut += [side(k, 31.5, 0, SB - 1) * Box(20, 20.4, 2.7, align=MIN)]                                                                            # USB, 버튼, 배터리 커넥터, ESP32의 안테나가 있는 변. 부품은 3.3까지 올라온다
        cut += [corner(k, D["screw_r"]) * cyl(r, z, 30) for r, z in ((1.7, 0), (3.4, HEAD_Z), (5.2, BALL_Z))] + [side(k, GIFT_R) * cyl(8.4, GIFT_Z, 30)]
    foot = D["core"]["z0"] + .1; b -= cut + [hexa(7.75, 0, foot).rotate(Axis.Z, 30), Pos(0, 0, foot - .01) * extrude(RegularPolygon(7.75 / C30, 6, rotation=30), 3.5, taper=45), cyl(D["core"]["r"] + .35, 0, 30)]          # 기둥 발 위는 45도로 좁혀서 공중에 뜨는 천장이 없다
    for k in range(6): b += side(k, GIFT_R, 0, GIFT_Z - .5) * (Cylinder(1.85, 2.9, align=MIN) + Compound([Rot(0, 0, 120 * a) * Pos(1.8, 0, 0) * Cylinder(.3, 2.9, align=MIN) for a in range(3)]) + Pos(0, 0, 2.9) * Cone(1.85, 1.4, .5, align=MIN))           # 선물을 눌러 끼우는 꼭지
    return b


def gift(w, h, d):
    b = fillet((Pos(0, 0, 0) * Box(w, d, h, align=MIN)).edges().filter_by(Axis.Z), .6); r = w * .2
    rib = Pos(0, 0, 0) * Box(r, d + .8, h + .5, align=MIN) + Box(w + .8, r, h + .5, align=MIN)
    for s in (-1, 1): rib += Pos(s * w * .17, 0, h + .3) * Rot(0, s * 35, 0) * Box(w * .34, r * 1.1, 1.5, align=MIN)
    return b + rib - cyl(2.0, -1, 3.4)                                              # 눈의 꼭지에 눌러 끼운다


def cap():
    """꼭대기 캡. 별 보드 여섯 장의 맨 위 꼭지에 위에서 눌러 씌우면, 홈 여섯 개가 60도로 벌리고 비스듬한 벽이 가운데로 모은다. 별 덮개가 위를 눌러 빠지지 않는다."""
    z0, z1 = 151.9, D["tip_z"] + .35; b = cyl(6.0, z0, z1) + Pos(0, 0, z1) * Cone(6.0, 3.6, 2.0, align=MIN); leaf = lambda p, w: Plane.XZ.offset(-w / 2).location * extrude(poly(p), w)
    for k in range(6): b -= corner(k, 0) * leaf(D["tip"], D["T"] + .4); b -= corner(k, 0) * leaf(D["tip_in"], D["T"] + 1.5) & cyl(20, z0 - 1, z0 + 1.1)          # 입구는 넓게
    return Pos(0, 0, -z0) * (b - cyl(1.9, z0 - 1, z1 - .3)), z0


# ---------- 전자 부품 자리 (간섭 검사용)
LEVER = -.8                                       # 스위치 레버의 가운데. 켜면 밖에서 봐서 왼쪽(-.8), 끄면 오른쪽(.8)
def electronics():
    out = {"받침 보드": hexa(D["pcb_r"] * C30, -1.6, 0) - Pos(0, 0, -3) * extrude(poly([(x, -y) for x, y in D["hole"]]), 6)}
    for i in range(6):
        out[f"소켓 {i}"] = corner(i, D["RC"]) * Pos(0, -D["head_y"], 0) * (Box(10.2, 2.5, D["socket_h"], align=MIN) + Box(10.2, 5.4, .5, align=MIN))
        z = D["core"]["z0"]; y = D["T"] / 2; out[f"헤더 {i}"] = corner(i, D["RC"]) * (Pos(0, -y - 1.25, z) * Box(10.16, 2.5, 2.5, align=MIN) + Pos(0, -y - .75, z + 2.5) * Box(8.3, 1.5, 4.9, align=MIN))
    sw = lambda k, u0, u1, v0, v1, z0, z1: side(k, (u0 + u1) / 2, (v0 + v1) / 2, z0) * Box(u1 - u0, v1 - v0, z1 - z0, align=MIN)
    out["SW1"] = sw(SW_K, 38.7, 41.5, -4, 4, 0, 1.5); out["레버"] = sw(SW_K, 41.4, 42.95, LEVER - .65, LEVER + .65, .23, 1.25)
    for n, v in (("SW2", -3.6), ("SW3", 3.6)): out[n] = sw(BTN_K, 39.3, 41.6, v - 2.5, v + 2.5, 0, 2.1); out["단추 " + n] = sw(BTN_K, 41.5, 42.8, v - .95, v + .95, .62, 1.5)
    for r, pts, h in D["low"]:
        if r not in out: out[r] = extrude(poly([(x, -y) for x, y in pts]), h)
    for r, k, u, v, n, w in D["plugs"]: out[f"플러그 {r}"] = side(k, u - .05 - (n - 1) / 2, v, .4) * Box(n - 1, w - .6, 4.2, align=MIN)          # 플러그가 꽂히며 지나가는 자리
    out["기둥 나사"] = cyl(2.9, -4.7, -1.6)
    half = extrude(poly(D["half"]), D["T"]); b = Plane.XZ.location * Pos(0, 0, -D["T"] / 2) * half
    for i in range(6): out[f"트리 {i}"] = Rot(0, 0, 60 * i) * b
    return out


if __name__ == "__main__":
    import time; T0 = time.time(); parts = {}; say = lambda *a: print(f"{time.time() - T0:5.0f}초", *a, flush=True)
    def keep(name, s, color, n, note=""): s = s if isinstance(s, (Solid, Compound)) else Compound(children=[]) if s is None else s; parts[name] = (s, color, n, note); v = s.volume / 1000; bb = s.bounding_box().size; assert s.solids() and v > .005, f"빈 모형: {name}"; say(f"{name:16s} {n:3d}개  {bb.X:6.1f} x {bb.Y:6.1f} x {bb.Z:5.1f} mm  {v:6.1f} cm3  조각 {len(s.solids())}  {'' if s.is_valid else '모양 오류'}")
    keep("pot", pot(), "red", 1); keep("liner", liner(), "white", 1); keep("rim", rim(), "gold", 1); keep("plinth", plinth(), "white", 1); keep("lid", lid(), "white", 1); keep("core", core(), "white", 1); keep("snow", snow(), "white", 1)
    for k in range(6): w, b = panel(k); keep(f"window{k+1}_white", w, "white", 1); keep(f"window{k+1}_black", b, "black", 1)
    for i, k in enumerate(PLATE): w, b = plate(k); keep(f"plate{i+1}_red", w, "red", 1); keep(f"plate{i+1}_gold", b, "gold", 1)
    w, b = tag(); keep("tag_white", w, "white", 1); keep("tag_black", b, "black", 1)
    w, b = buttons(); keep("keys_red", w, "red", 1); keep("keys_gold", b, "gold", 1); w, b = power(); keep("power_red", w, "red", 1); keep("power_gold", b, "gold", 1); w, b = usb_plate(); keep("usb_red", w, "red", 1); keep("usb_gold", b, "gold", 1); top, cap_z = cap()
    keep("usb_cup", usb_cup(), "gold", 1); keep("nose", nose(), "red", 1); keep("knob", knob(), "gold", 1); keep("plug", plug(), "gold", 6); keep("cap", top, "gold", 1)
    for i, s in enumerate(((10, 8, 10), (8.5, 10, 8.5), (11, 6.5, 8.5))): keep(f"gift{i+1}", gift(*s), "mixed", 2)
    for k in range(6): keep(f"window{k+1}", parts[f"window{k+1}_white"][0] + parts[f"window{k+1}_black"][0], "white/black", 1)
    for i in range(3): keep(f"plate{i+1}", parts[f"plate{i+1}_red"][0] + parts[f"plate{i+1}_gold"][0], "red/gold", 1)
    for n in ("keys", "power", "usb"): keep(n, parts[f"{n}_red"][0] + parts[f"{n}_gold"][0], "red/gold", 1)
    keep("tag", parts["tag_white"][0] + parts["tag_black"][0], "white/black", 1)
    flip = Rot(180, 0, 0); bed = {"rim": flip, "knob": flip, "cap": flip, **{f"{n}{c}": flip for n in ("keys", "power", "usb") for c in ("", "_red", "_gold")}}                                    # 찍기 좋은 방향으로 돌려 낸다 (금테, 손잡이, 캡, 버튼판, 스위치판은 뒤집어서)
    for f in OUT.glob("*.stl"): f.unlink()
    printed = {n: v for n, v in parts.items() if n.rsplit("_", 1)[-1] not in ("white", "black", "red", "gold")}          # 색마다 나눈 조각은 조립 검사와 그림에만 쓴다
    for n, (s, *_ ) in printed.items(): export_stl(bed[n] * s if n in bed else s, str(OUT / f"{n}.stl"), tolerance=.02, angular_tolerance=.15)

    # ---------- 조립해 보기. 간섭은 assembly_check.py가 그물 모형으로 몇 초 만에 본다. 여기서는 --brep을 주면 정확한 면으로 한 번 더 본다
    P = {n: v[0] for n, v in parts.items()}; A = {"pot": P["pot"], "liner": P["liner"], "rim": P["rim"], "plinth": P["plinth"], "lid": P["lid"], "core": P["core"], "snow": P["snow"], "cap": Pos(0, 0, cap_z) * P["cap"]}
    for k in range(6):
        up = side(k, PA - .8, -(PW - .5) / 2, -35.1) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location; A[f"window{k+1}"] = up * Compound([P[f"window{k+1}_white"], P[f"window{k+1}_black"]]); A[f"gift{k}"] = Rot(0, 0, 60 * k + 30) * Pos(GIFT_R, 0, GIFT_Z) * P[f"gift{k % 3 + 1}"]; A[f"plug{k}"] = corner(k, D["screw_r"]) * Pos(0, 0, 7.0) * P["plug"]
    face_at = lambda k: side(k, RO - PLATE_IN, 0, PLATE_Z) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location
    for n, k in (("keys", BTN_K), ("power", SW_K)): A[n + "r"] = face_at(k) * P[n + "_red"]; A[n + "g"] = face_at(k) * P[n + "_gold"]
    A["knob"] = side(SW_K, 0, LEVER, 0) * P["knob"]
    at = side(USB_K, RO - PLATE_IN, 0, USB_ZC) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location; A["usbr"] = at * P["usb_red"]; A["usbg"] = at * P["usb_gold"]
    A["usbc"] = side(USB_K, USB_BACK, 0, USB_Z) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location * P["usb_cup"]
    for i, k in enumerate(PLATE):
        at = side(k, RO - PLATE_IN, 0, PLATE_Z) * Plane((0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)).location; A[f"plate{i+1}r"] = at * P[f"plate{i+1}_red"]; A[f"plate{i+1}g"] = at * P[f"plate{i+1}_gold"]
    hb = Pos(HX, 0, REST) * (Box(*HOLD, align=MIN) - Pos(0, 0, -1) * Box(HOLD[0] - 4, HOLD[1] - 2.4, HOLD[2] + .15, align=MIN) - Pos(0, 0, -1) * Box(HOLD[0] - 8, 60, 5.5, align=MIN)); A["battery0"] = hb; A["battery1"] = Pos(HX + 1.5 - 32.5, 0, CELL_Z) * Rot(0, 90, 0) * Cylinder(9.3, 65, align=MIN)          # 엎어 놓은 홀더와 배터리
    E = electronics(); box = {n: s.bounding_box() for n, s in {**A, **E}.items()}; ov = lambda a, b: all(getattr(box[a].min, c) < getattr(box[b].max, c) - .01 and getattr(box[b].min, c) < getattr(box[a].max, c) - .01 for c in "XYZ")
    bad = 0; names = list(A) if "--brep" in sys.argv else []; press = lambda a, b: a == "rim" and b in ("keysg", "powerg", "usbg", "usbc", "plate1r", "plate2r", "plate3r") or a == "snow" and b.startswith(("plug", "gift")) or b == "snow" and a.startswith("gift")          # 가는 갈비가 눌리며 물리는 짝
    for i, a in enumerate(names):
        for b in names[i + 1:] + list(E):
            if not ov(a, b): continue
            x = (A[a] if a in A else E[a]) & (A[b] if b in A else E[b]); v = sum(s.volume for s in x.solids()) if x is not None and hasattr(x, "solids") else 0
            if v > (.7 if press(a, b) else .05): bad += 1; bb = x.bounding_box(); say(f"  겹침 {a} / {b}: {v:.2f} mm3, 자리 x {bb.min.X:.1f}~{bb.max.X:.1f} y {bb.min.Y:.1f}~{bb.max.Y:.1f} z {bb.min.Z:.1f}~{bb.max.Z:.1f}")
    for p in [n for n in E if names and n.startswith("플러그")]:                    # 플러그와 받침 보드 부품
        for n in E:
            if n == p.split()[1] or n.startswith("플러그") or not ov(p, n): continue
            x = E[p] & E[n]; v = sum(s.volume for s in x.solids()) if x is not None and hasattr(x, "solids") else 0
            if v > .05: bad += 1; say(f"  겹침 {p} / {n}: {v:.2f} mm3")
    say("간섭", bad, "곳") if names else None
    export_step(Compound(list(A.values())), str(OUT / "assembly.step")) if "--step" in sys.argv else None
    M = {n: s for n, s in {**A, **{k: v for k, v in E.items() if k[:2] in ("받침", "소켓", "헤더", "트리")}}.items()}
    if "--glb" in sys.argv:
        col = {"usbr": (.4, .02, .03), "usbg": (.75, .5, .13), "usbc": (.75, .5, .13), "plate1r": (.4, .02, .03), "plate2r": (.4, .02, .03), "plate3r": (.4, .02, .03), "plate": (.75, .5, .13), "battery0": (.05, .05, .06), "battery": (.05, .12, .30), "lid": (.8, .8, .82), "core": (.9, .92, .95), "pot": (.36, .03, .035), "liner": (.9, .9, .9), "rim": (.62, .42, .1), "plinth": (.8, .8, .82), "snow": (.9, .92, .95), "keysr": (.4, .02, .03), "powerr": (.4, .02, .03), "keys": (.75, .5, .13), "power": (.75, .5, .13), "knob": (.65, .45, .12), "cap": (.65, .45, .12), "window": (.5, .55, .7), "gift": (.45, .04, .05), "plug": (.65, .45, .12), "받침": (.03, .2, .08), "소켓": (.05, .05, .06), "헤더": (.05, .05, .06), "트리": (.03, .25, .1)}
        import numpy as np; pack = []
        for n, s in M.items():
            v, t = s.tessellate(.05, .25); c = next(c for k, c in col.items() if n.startswith(k)); pack.append(dict(name=n, c=c, v=[round(q, 3) for p in v for q in (p.X, p.Y, p.Z)], t=[i for q in t for i in q]))
        (pathlib.Path(tempfile.gettempdir()) / "christmasmtree_asm.json").write_text(json.dumps(pack))
        (pathlib.Path(tempfile.gettempdir()) / "christmasmtree_elec.json").write_text(json.dumps([dict(name=n, v=[round(q, 3) for p in v for q in (p.X, p.Y, p.Z)], t=[i for q in t for i in q]) for n, s in E.items() if n not in M for v, t in [s.tessellate(.05, .25)]]))          # assembly_check.py가 쓰는 전자 부품
    look = {"plate1r": (.36, .02, .03), "plate2r": (.36, .02, .03), "plate3r": (.36, .02, .03), "plate": (.85, .60, .18), "pot": (.30, .025, .03), "rim": (.60, .40, .09), "plinth": (.74, .76, .80), "lid": (.74, .76, .80), "core": (.80, .83, .88), "snow": (.80, .83, .88), "plug": (.65, .45, .12), "cap": (.62, .43, .10), "knob": (.6, .4, .09), "keysr": (.36, .02, .03), "powerr": (.36, .02, .03), "keys": (.85, .60, .18), "power": (.85, .60, .18)}; mesh = []
    GC = [((.42, .03, .04)), ((.65, .45, .12)), ((.80, .83, .88))]                              # 미리보기용 성긴 모형
    for n, s in A.items():
        c = next((c for k, c in look.items() if n.startswith(k)), GC[int(n[4]) % 3] if n.startswith("gift") else None)
        if c: v, t = s.tessellate(.12, .6); mesh.append(dict(n=n, c=c, v=[round(q, 2) for p in v for q in (p.X, p.Y, p.Z)], t=[i for q in t for i in q]))
    (OUT / "mesh.json").write_text(json.dumps(mesh, separators=(",", ":")))
    (OUT / "parts.json").write_text(json.dumps({n: dict(color=c, count=k, cm3=round(s.volume / 1000, 2), size=[round(getattr(s.bounding_box().size, a), 1) for a in "XYZ"]) for n, (s, c, k, _) in printed.items()}, indent=1), encoding="utf8"); sys.exit(bool(bad))
