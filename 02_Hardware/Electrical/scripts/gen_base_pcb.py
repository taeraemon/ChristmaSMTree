"""place_base.py와 route_base.py의 결과를 KiCad PCB(02_Hardware/Electrical/Base/Base.kicad_pcb)로 옮긴다. KiCad에 들어 있는 파이썬으로 돌린다."""
import json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from kisch import KICAD, PROJECT, netlist

OUT = PROJECT / "02_Hardware/Electrical/Base/Base.kicad_pcb"
PL = json.loads((PROJECT / "02_Hardware/Electrical/Base/placement.json").read_text(encoding="utf8")); D = json.loads((PROJECT / "02_Hardware/Electrical/Base/layout.json").read_text(encoding="utf8"))
CX, CY = 100.0, 100.0; mm = pcbnew.FromMM; LY = (pcbnew.F_Cu, pcbnew.B_Cu); P = lambda x, y: pcbnew.VECTOR2I(mm(CX + x), mm(CY + y))
MPN = {}
if OUT.exists(): OUT.unlink()
board = pcbnew.NewBoard(str(OUT)); ds = board.GetDesignSettings()
ds.m_TrackMinWidth = mm(.15); ds.m_ViasMinSize = mm(.5); ds.m_MinThroughDrill = mm(.3); ds.m_CopperEdgeClearance = mm(.3); ds.m_HoleToHoleMin = mm(.25); ds.m_MinResolvedSpokes = 1; ds.m_HoleClearance = mm(.2)
nc = ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(.15)); nc.SetTrackWidth(mm(.2)); nc.SetViaDiameter(mm(.5)); nc.SetViaDrill(mm(.3))
nets, comps = netlist("Base"); code = {}
for n in nets: code[n] = pcbnew.NETINFO_ITEM(board, n); board.Add(code[n])
pad_net = {p: n for n, s in nets.items() for p in s}


def line(a, b, layer=pcbnew.Edge_Cuts, w=.1):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(layer); s.SetWidth(mm(w)); board.Add(s)


def model(f, c):
    """LCSC 번호가 같은 3D 모양(models.py)이 있으면 그것으로 바꾼다."""
    if c and (PROJECT / f"02_Hardware/Electrical/ChristmaSMTree.3dshapes/{c}.step").exists(): m = pcbnew.FP_3DMODEL(); m.m_Filename = f"${{KIPRJMOD}}/../ChristmaSMTree.3dshapes/{c}.step"; f.Models().clear(); f.Models().push_back(m)


def text(t, x, y, layer, size=1.0, w=.15, rot=0):
    q = pcbnew.PCB_TEXT(board); q.SetText(t); q.SetPosition(P(x, y)); q.SetLayer(layer); q.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); q.SetTextThickness(mm(w)); q.SetMirrored(layer == pcbnew.B_SilkS); q.SetTextAngleDegrees(rot); board.Add(q)


R = PL["R"]; hx = [(R * math.cos(math.radians(60 * k)), -R * math.sin(math.radians(60 * k))) for k in range(6)]
for a, b in zip(hx, hx[1:] + hx[:1]): line(a, b)
def rounded(p, r=1.0):                                                 # 모서리를 둥글린 네모 구멍 (라우터 날 반지름 0.5 이상)
    go = lambda c, q, d: tuple(round(c[k] + (q[k] - c[k]) / math.dist(c, q) * d, 4) for k in (0, 1)); A = [go(c, p[i - 1], r) for i, c in enumerate(p)]; B = [go(c, p[(i + 1) % 4], r) for i, c in enumerate(p)]          # 모서리마다 호의 시작과 끝
    for i, c in enumerate(p):
        m = tuple(c[k] + (A[i][k] + B[i][k] - 2 * c[k]) * (1 - math.sqrt(.5)) for k in (0, 1)); q = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC); q.SetArcGeometry(P(*A[i]), P(*m), P(*B[i])); q.SetLayer(pcbnew.Edge_Cuts); q.SetWidth(mm(.1)); board.Add(q); line(B[i], A[(i + 1) % 4])


rounded(PL["hole"])
for ref, (x, y, rot, back) in PL["place"].items():                     # 랜턴 LED의 빛이 아래로 나가는 구멍 (몸통 3.2 x 2.8. 파는 기계가 0.2 mm 어긋나도 모서리가 안 걸리게 3.8 x 3.4)
    if "Reverse" in comps[ref][1]: a = math.radians(rot); rounded([(x + u * math.cos(a) + v * math.sin(a), y - u * math.sin(a) + v * math.cos(a)) for u, v in ((-1.9, -1.7), (1.9, -1.7), (1.9, 1.7), (-1.9, 1.7))], .5)
for i, (p, dia) in enumerate([(q, PL["screw_d"]) for q in PL["screws"]] + [((0, 0), PL["core_d"])] + [(q, PL["tool_d"]) for q in PL["tool"]]):
    f = pcbnew.FOOTPRINT(board); f.SetReference(f"H{i+1}"); f.SetValue("M3"); f.SetPosition(P(*p)); f.Reference().SetVisible(False); f.Value().SetVisible(False); f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY); board.Add(f)
    q = pcbnew.PAD(f); q.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); q.SetShape(pcbnew.PAD_SHAPE_CIRCLE); q.SetSize(pcbnew.VECTOR2I(mm(dia), mm(dia))); q.SetDrillSize(pcbnew.VECTOR2I(mm(dia), mm(dia))); q.SetLayerSet(q.UnplatedHoleMask()); q.SetPosition(P(*p)); f.Add(q)
    if dia < 2: q.SetLocalSolderMaskMargin(mm(.148)); f.SetValue("TOOL")          # JLCPCB가 정한 크기: 도금 없는 1.152 mm, 솔더마스크는 0.148 mm 크게
def keepout(poly):
    z = pcbnew.ZONE(board); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetLayerSet(pcbnew.LSET.AllCuMask(2)); o = z.Outline(); o.NewOutline()
    for x, y in poly: o.Append(mm(CX + x), mm(CY + y))
    board.Add(z)


for x, y in PL["screws"]: keepout([(x + 3.0 * math.cos(a * math.pi / 12), y + 3.0 * math.sin(a * math.pi / 12)) for a in range(24)])     # 나사 머리 자리
keepout([(PL["core_free"] * math.cos(a * math.pi / 12), PL["core_free"] * math.sin(a * math.pi / 12)) for a in range(24)])          # 중심 기둥 나사
for x, y in PL["tool"]: keepout([(x + (PL["tool_d"] / 2 + .3) * math.cos(a * math.pi / 12), y + (PL["tool_d"] / 2 + .3) * math.sin(a * math.pi / 12)) for a in range(24)])
def around(p, d=.31):                                                  # 네모 구멍 둘레를 d만큼 비운다. 배선기처럼 모서리는 둥글게
    out = []
    for i, q in enumerate(p):
        s, e = (math.atan2(*reversed([(r[k] - o[k]) for k in (0, 1)])) for r, o in ((q, p[(i + 1) % 4]), (q, p[i - 1]))); e = s + (e - s + math.pi) % (2 * math.pi) - math.pi; out += [(q[0] + d * math.cos(s + (e - s) * t / 6), q[1] + d * math.sin(s + (e - s) * t / 6)) for t in range(7)]
    keepout(out)


for ref, (x, y, rot, back) in PL["place"].items():
    if "Reverse" in comps[ref][1]: a = math.radians(rot); around([(x + u * math.cos(a) + v * math.sin(a), y - u * math.sin(a) + v * math.cos(a)) for u, v in ((-1.9, -1.7), (1.9, -1.7), (1.9, 1.7), (-1.9, 1.7))])          # 랜턴 구멍 둘레
around(PL["hole"])                                                     # 전선 구멍 둘레
keepout(PL["ant"][:-1])                                               # 안테나 둘레
mpn, holes = {}, []
for s in (PROJECT / "02_Hardware/Electrical/Base/Base.kicad_sch").read_text(encoding="utf8").split("(symbol (lib_id")[1:]:
    a, b = re.search(r'property "Reference" "([^"]+)"', s), re.search(r'property "MPN" "([^"]+)"', s)
    if a and b: mpn[a[1]] = b[1]
for ref, (x, y, rot, back) in PL["place"].items():
    val, fp, lcsc = comps[ref]; lib, name = fp.split(":"); d = PROJECT / "02_Hardware/Electrical" if lib == "ChristmaSMTree" else KICAD / "share/kicad/footprints"
    f = pcbnew.FootprintLoad(str(d / f"{lib}.pretty"), name); f.SetReference(ref); f.SetValue(val); f.SetFPID(pcbnew.LIB_ID(lib, name)); board.Add(f); f.SetPosition(P(x, y))
    if back: f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    f.SetOrientationDegrees(rot)
    for q in f.Pads():
        n = pad_net.get(f"{ref}.{q.GetNumber()}")
        if n: q.SetNet(code[n])
        if q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD: q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL if name.startswith("C_0402") else pcbnew.ZONE_CONNECTION_FULL)          # 가장 작은 커패시터는 살로만 잇는다. 한쪽이 먼저 녹아 일어서지 않게
        if q.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH: holes.append((pcbnew.ToMM(q.GetPosition().x) - CX, pcbnew.ToMM(q.GetPosition().y) - CY, pcbnew.ToMM(q.GetDrillSize().x) / 2 + .25))
    for a, b in (("LCSC", lcsc), ("MPN", mpn.get(ref))):
        if b: f.SetField(a, b); f.GetField(a).SetVisible(False)
    model(f, lcsc); f.Value().SetVisible(False); f.Reference().SetTextSize(pcbnew.VECTOR2I(mm(.8), mm(.8))); f.Reference().SetTextThickness(mm(.12)); f.Reference().SetVisible(False)
for x, y, r in holes: keepout([(x + r * math.cos(a * math.pi / 12), y + r * math.sin(a * math.pi / 12)) for a in range(24)])
for t in D["tracks"]:
    for a, b in zip(t["pts"], t["pts"][1:]):
        if math.dist(a, b) < 1e-4: continue
        q = pcbnew.PCB_TRACK(board); q.SetStart(P(*a)); q.SetEnd(P(*b)); q.SetLayer(LY[t["layer"]]); q.SetWidth(mm(t["w"])); q.SetNet(code[t["net"]]); board.Add(q)
for v in D["vias"]:
    q = pcbnew.PCB_VIA(board); q.SetPosition(P(*v["at"])); q.SetDrill(mm(.3)); q.SetWidth(mm(.5)); q.SetNet(code[v["net"]]); board.Add(q)


def zone(net, layer, poly, pri, full):
    z = pcbnew.ZONE(board); z.SetLayer(LY[layer]); z.SetNet(code[net]); o = z.Outline(); o.NewOutline()
    for x, y in poly: o.Append(mm(CX + x), mm(CY + y))
    z.SetAssignedPriority(pri); z.SetLocalClearance(mm(.15)); z.SetMinThickness(mm(.15)); z.SetThermalReliefGap(mm(.2)); z.SetThermalReliefSpokeWidth(mm(.35)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); board.Add(z)


k = 1 - D["edge"] / (R * math.cos(math.radians(30)))
for l, n in D["pour"].items(): zone(n, int(l), [(x * k, y * k) for x, y in hx], 0, False)
for i, f in enumerate(sorted(D["fat"], key=lambda f: -len(f["poly"]))): zone(f["net"], f["layer"], f["poly"], i + 1, True)
# ---------- 글자
sec = lambda q, u, v: (u * math.cos(math.radians(30 + 60 * q)) - v * math.sin(math.radians(30 + 60 * q)), -(u * math.sin(math.radians(30 + 60 * q)) + v * math.cos(math.radians(30 + 60 * q))))
F, B = pcbnew.F_SilkS, pcbnew.B_SilkS
for q in PL["sign"]: c = pcbnew.SHAPE_LINE_CHAIN(); [c.Append(P(*p)) for p in q]; c.SetClosed(True); s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY); s.SetPolyShape(pcbnew.SHAPE_POLY_SET(c)); s.SetLayer(B); s.SetFilled(True); s.SetWidth(0); board.Add(s)
text("ChristmaSMTree", *sec(1, 24.5, 0), B, 2.6, .4); text("2026", *sec(4, 33.5, 0), B, 2.0, .3)
text("ON", *sec(3, 36.4, -4.2), F, 1.0, .15, -60); text("OFF", *sec(3, 36.4, 4.2), F, 1.0, .15, -60); text("MODE", *sec(0, 36.6, -4.6), F, 1.0, .15, -60); text("EFFECT", *sec(0, 36.6, 4.6), F, 1.0, .15, -60); text("BATTERY", *sec(5, 18.5, -2.4), F, 1.0, .15, 60)
q = {p.GetNumber(): p.GetPosition() for p in board.FindFootprintByReference("J2").Pads()}; a = math.radians(330); side = lambda n: (pcbnew.ToMM(q[n].x) - CX) * math.sin(a) + (pcbnew.ToMM(q[n].y) - CY) * math.cos(a)          # 배터리 소켓의 +, - 글자. side는 -v
s = 1 if side("1") > side("4") else -1                                 # 1번(+) 패드의 v가 작으면 1
for d, t, w in ((-s, "+", "RED"), (s, "-", "BLACK")): text(t, *sec(5, 23.3, -2.4 + d * 4.6), F, 1.6, .28, 60); text(w, *sec(5, 25.9, -2.4 + d * 5.1), F, 1.0, .15, 60)
# ---------- 랜턴 LED의 잘린 모서리(GND) 옆에 흰 점. 거꾸로 놓이면 눈으로 보인다
pads = [(p.GetBoundingBox(), p.GetNumber(), f.GetReference()) for f in board.GetFootprints() for p in f.Pads()]
def apart(x, y, b): return math.hypot(max(b.GetLeft() - x, 0, x - b.GetRight()), max(b.GetTop() - y, 0, y - b.GetBottom()))
for ref in PL["place"]:
    if "Reverse" not in comps[ref][1]: continue
    f = board.FindFootprintByReference(ref); c = f.GetPosition(); p = {q.GetNumber(): q.GetPosition() for q in f.Pads()}; unit = lambda a, b: ((a.x - b.x) / math.hypot(a.x - b.x, a.y - b.y), (a.y - b.y) / math.hypot(a.x - b.x, a.y - b.y)); ux, uy = unit(p["3"], p["2"]), unit(p["3"], p["4"])
    for u, v in ((2.5, 1.75), (2.9, 1.75), (3.3, 1.7), (2.5, 1.95), (2.9, 1.95)):
        x, y = (c.x + mm(u) * ux[0] + mm(v) * uy[0], c.y + mm(u) * ux[1] + mm(v) * uy[1])
        if min(apart(x, y, b) for b, _, _ in pads) > mm(.28 + .16): break
    else: raise SystemExit(f"LED 표시를 찍을 자리가 없음: {ref}")
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE); s.SetCenter(pcbnew.VECTOR2I(int(x), int(y))); s.SetRadius(mm(.28)); s.SetLayer(F); s.SetFilled(True); s.SetWidth(0); board.Add(s)
board.BuildConnectivity(); pcbnew.ZONE_FILLER(board).Fill(board.Zones()); pcbnew.SaveBoard(str(OUT), board)
mask, silk = "Green", "White"
st = (f'(stackup (layer "F.SilkS" (type "Top Silk Screen") (color "{silk}")) (layer "F.Paste" (type "Top Solder Paste")) (layer "F.Mask" (type "Top Solder Mask") (color "{mask}") (thickness 0.01)) '
      '(layer "F.Cu" (type "copper") (thickness 0.035)) (layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02)) (layer "B.Cu" (type "copper") (thickness 0.035)) '
      f'(layer "B.Mask" (type "Bottom Solder Mask") (color "{mask}") (thickness 0.01)) (layer "B.Paste" (type "Bottom Solder Paste")) (layer "B.SilkS" (type "Bottom Silk Screen") (color "{silk}")) (copper_finish "HAL lead-free") (dielectric_constraints no))')
t = OUT.read_text(encoding="utf8"); t = re.sub(r"\(setup\b", lambda m: "(setup\n\t\t" + st, t, count=1); OUT.write_text(t, encoding="utf8", newline="\n")
print("tracks", len(board.GetTracks()), "footprints", len(board.GetFootprints()), "zones", len(board.Zones()))
