"""route.py가 만든 02_Hardware/Electrical/Tree/layout.json을 KiCad PCB로 옮긴다. KiCad에 들어 있는 파이썬으로 돌린다.

그냥 부르면 날개 한 장(02_Hardware/Electrical/Tree/Tree.kicad_pcb), --panel 파일.json으로 부르면 날개 여러 장과 조립용 틀(02_Hardware/Electrical/Tree/Tree_panel.kicad_pcb)을 만든다.
패널에서 k번째 장의 부품 번호는 70k씩 커진다 (D1~D70, D71~D140, ...).
"""
import json, os, pathlib, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
from kisch import KICAD, PROJECT, netlist

PANEL = json.loads(pathlib.Path(sys.argv[sys.argv.index("--panel") + 1]).read_text()) if "--panel" in sys.argv else None
OUT = PROJECT / f"02_Hardware/Electrical/Tree/Tree{'_panel' if PANEL else ''}.kicad_pcb"
D = json.loads((PROJECT / "02_Hardware/Electrical/Tree/layout.json").read_text(encoding="utf8")); G = json.loads((PROJECT / "02_Hardware/Electrical/Tree/gold.json").read_text(encoding="utf8")); N = D["N"]
CX, CY = (30.0, 30.0) if PANEL else (100.0, 170.0)                     # 용지 위 원점. 한 장일 때는 중심축, z = 0
UNITS = PANEL["units"] if PANEL else [[0, 0, 0]]                       # [x, y, 180도 돌림]
mm = pcbnew.FromMM; LAYER = (pcbnew.F_Cu, pcbnew.B_Cu); V2 = lambda x, y: pcbnew.VECTOR2I(mm(CX + x), mm(CY + y))
if OUT.exists(): OUT.unlink()
board = pcbnew.NewBoard(str(OUT)); ds = board.GetDesignSettings()
ds.m_TrackMinWidth = mm(0.15); ds.m_ViasMinSize = mm(0.5); ds.m_MinThroughDrill = mm(0.3); ds.m_CopperEdgeClearance = mm(0.3); ds.m_HoleToHoleMin = mm(0.25); ds.m_MinResolvedSpokes = 1
nc = ds.m_NetSettings.GetDefaultNetclass(); nc.SetClearance(mm(0.15)); nc.SetTrackWidth(mm(0.2)); nc.SetViaDiameter(mm(0.5)); nc.SetViaDrill(mm(0.3))
nets, comps = netlist("Tree"); pad_net = {p: n for n, s in nets.items() for p in s}; kind = {p["ref"]: p["kind"] for p in D["parts"]}; DIN = {"S": 3, "B": 4}


def text(t, x, y, layer, size, w):
    q = pcbnew.PCB_TEXT(board); q.SetText(t); q.SetPosition(V2(x, y)); q.SetLayer(layer); q.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); q.SetTextThickness(mm(w)); q.SetMirrored(layer == pcbnew.B_SilkS); board.Add(q)


def model(f, c):
    """LCSC 번호가 같은 3D 모양(models.py)이 있으면 그것으로 바꾼다."""
    if c and (PROJECT / f"02_Hardware/Electrical/ChristmaSMTree.3dshapes/{c}.step").exists(): m = pcbnew.FP_3DMODEL(); m.m_Filename = f"${{KIPRJMOD}}/../ChristmaSMTree.3dshapes/{c}.step"; f.Models().clear(); f.Models().push_back(m)


def poly(pts, layer, w=0):
    c = pcbnew.SHAPE_LINE_CHAIN(); [c.Append(p) for p in pts]; c.SetClosed(True); s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_POLY); s.SetPolyShape(pcbnew.SHAPE_POLY_SET(c)); s.SetLayer(layer); s.SetFilled(True); s.SetWidth(w); board.Add(s)


def edge(ring):
    for a, b in zip(ring, ring[1:] + ring[:1]):
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 1e-4: s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT); s.SetStart(V2(*a)); s.SetEnd(V2(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(.1)); board.Add(s)


def wing(k, dx, dy, turn):
    """날개 한 장. 패널에서는 장마다 넷 이름이 따로다."""
    m = -1 if turn else 1; P = lambda x, y: V2(dx + m * x, dy + m * y); code = {}
    for n in nets: code[n] = pcbnew.NETINFO_ITEM(board, f"{n}_{k + 1}" if PANEL else n); board.Add(code[n])
    def net(name): return code[name if name in ("VLED", "GND") else pad_net[f"D{(q := 1 if name == 'DATA' else int(name[1:]) + 1)}.{DIN[kind[f'D{q}']]}"]]
    for p in D["parts"]:
        ref = p["ref"]; val, fp, lcsc = comps[ref]; lib, name = fp.split(":"); d = PROJECT / "02_Hardware/Electrical" if lib == "ChristmaSMTree" else KICAD / "share/kicad/footprints"
        f = pcbnew.FootprintLoad(str(d / f"{lib}.pretty"), name); f.SetReference(f"{ref[0]}{int(ref[1:]) + 2 * N * k}"); f.SetValue(val); f.SetFPID(pcbnew.LIB_ID(lib, name)); board.Add(f); f.SetPosition(P(p["x"], p["y"]))
        if p["layer"]: f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        want = {i: P(*q) for i, q in p["pads"].items()}
        for rot in (0, 90, 180, 270):                                 # 배선기가 정한 패드 자리와 맞는 방향
            f.SetOrientationDegrees(rot); got = {q.GetNumber(): q.GetPosition() for q in f.Pads()}
            if all(abs(got[i].x - w.x) + abs(got[i].y - w.y) < mm(.02) for i, w in want.items()): break
        else: raise SystemExit(f"패드 자리가 안 맞음: {ref}")
        for q in f.Pads():
            if f"{ref}.{q.GetNumber()}" in pad_net: q.SetNet(code[pad_net[f"{ref}.{q.GetNumber()}"]])
            if ref[0] == "D": q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)              # LED 패드는 구리에 통째로, 커패시터는 살 네 개로(한쪽만 먼저 녹아 일어서지 않게)
        for a, b in (("LCSC", lcsc), ("MPN", {"S": "XL-0807RGBC-2812B-S", "B": "GL5050RGB01H-W"}.get(p["kind"]))):
            if b: f.SetField(a, b); f.GetField(a).SetVisible(False)
        f.Reference().SetVisible(False); model(f, lcsc)
    for t in D["tracks"]:
        for a, b in zip(t["pts"], t["pts"][1:]): q = pcbnew.PCB_TRACK(board); q.SetStart(P(*a)); q.SetEnd(P(*b)); q.SetLayer(LAYER[t["layer"]]); q.SetWidth(mm(t["w"])); q.SetNet(net(t["net"])); board.Add(q)
    for v in D["vias"]: q = pcbnew.PCB_VIA(board); q.SetPosition(P(*v["at"])); q.SetDrill(mm(.3)); q.SetWidth(mm(.5)); q.SetNet(net(v["net"])); board.Add(q)
    val, fp, lcsc = comps["J1"]; name = fp.split(":")[1]; f = pcbnew.FootprintLoad(str(PROJECT / "02_Hardware/Electrical/ChristmaSMTree.pretty"), name); f.SetReference(f"J{k + 1}"); f.SetValue(val); f.SetFPID(pcbnew.LIB_ID("ChristmaSMTree", name)); board.Add(f); f.SetPosition(P(*D["header"])); f.SetOrientationDegrees(180 if turn else 0); f.Reference().SetVisible(False); model(f, lcsc)
    for q in f.Pads(): q.SetNet(code[pad_net[f"J1.{q.GetNumber()}"]]); q.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for a, b in (("LCSC", lcsc), ("MPN", "KH-2.54PH-1X4P-L13.5-WT")): f.SetField(a, b); f.GetField(a).SetVisible(False)
    for l, name in ((0, "GND"), (1, "VLED")):
        z = pcbnew.ZONE(board); z.SetLayer(LAYER[l]); z.SetNet(code[name]); c = z.Outline(); c.NewOutline(); [c.Append(P(x, y)) for x, y in D["pour"]]
        z.SetLocalClearance(mm(.15)); z.SetMinThickness(mm(.15)); z.SetThermalReliefGap(mm(.2)); z.SetThermalReliefSpokeWidth(mm(.3)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); board.Add(z)
        cu, mask, silk = ((pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_SilkS), (pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_SilkS))[l]
        for q in G["side"][l]["silk"] + G["side"][l].get("sign", []): poly([P(x, y) for x, y in q], silk)                          # 눈과 별, 사인 (흰 글자)
        for x, y, r in G["side"][l].get("dot", []): s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE); s.SetCenter(P(x, y)); s.SetRadius(mm(r)); s.SetLayer(silk); s.SetFilled(True); s.SetWidth(0); board.Add(s)          # LED 방향 점
        for lay in (cu, mask):                                        # 금장식: 넷이 없는 구리를 마스크 밖으로 드러낸다
            for q in G["side"][l]["poly"]: poly([P(x, y) for x, y in q], lay)
            for x, y in G["side"][l]["bead"]: s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_CIRCLE); s.SetCenter(P(x, y)); s.SetRadius(mm(G["bead_d"] / 2)); s.SetLayer(lay); s.SetFilled(True); s.SetWidth(0); board.Add(s)


for k, u in enumerate(UNITS): wing(k, *u)
if PANEL:
    for r in PANEL["rings"]: edge(r)
    f = pcbnew.FOOTPRINT(board); f.SetReference("PANEL"); f.SetValue("rails"); f.SetPosition(V2(0, 0)); f.Reference().SetVisible(False); f.Value().SetVisible(False); f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_BOARD_ONLY); board.Add(f)
    for x, y, d in PANEL["holes"]: p = pcbnew.PAD(f); p.SetAttribute(pcbnew.PAD_ATTRIB_NPTH); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetSize(pcbnew.VECTOR2I(mm(d), mm(d))); p.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d))); p.SetLayerSet(p.UnplatedHoleMask()); p.SetPosition(V2(x, y)); f.Add(p)
    for x, y in PANEL["fid"]:
        for a, b in ((pcbnew.F_Cu, pcbnew.F_Mask), (pcbnew.B_Cu, pcbnew.B_Mask)): p = pcbnew.PAD(f); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetShape(pcbnew.PAD_SHAPE_CIRCLE); p.SetSize(pcbnew.VECTOR2I(mm(1), mm(1))); ls = pcbnew.LSET(); ls.AddLayer(a); ls.AddLayer(b); p.SetLayerSet(ls); p.SetLocalSolderMaskMargin(mm(.5)); p.SetPosition(V2(x, y)); f.Add(p)
    for l in (pcbnew.F_SilkS, pcbnew.B_SilkS): text("ChristmaSMTree wings x 6", *PANEL["label"], l, 1.5, .2)
else: edge(D["outline"])
board.BuildConnectivity()                                             # 이걸 빼면 채운 구리를 고립된 섬으로 잘못 보고 지우기도 한다
pcbnew.ZONE_FILLER(board).Fill(board.Zones()); pcbnew.SaveBoard(str(OUT), board)

# ---------- 적층과 색 (KiCad 3D 보기용)
mask, silk = "Green", "White"
st = (f'(stackup (layer "F.SilkS" (type "Top Silk Screen") (color "{silk}")) (layer "F.Paste" (type "Top Solder Paste")) (layer "F.Mask" (type "Top Solder Mask") (color "{mask}") (thickness 0.01)) '
      '(layer "F.Cu" (type "copper") (thickness 0.035)) (layer "dielectric 1" (type "core") (thickness 1.51) (material "FR4") (epsilon_r 4.5) (loss_tangent 0.02)) (layer "B.Cu" (type "copper") (thickness 0.035)) '
      f'(layer "B.Mask" (type "Bottom Solder Mask") (color "{mask}") (thickness 0.01)) (layer "B.Paste" (type "Bottom Solder Paste")) (layer "B.SilkS" (type "Bottom Silk Screen") (color "{silk}")) (copper_finish "HAL lead-free") (dielectric_constraints no))')
t = OUT.read_text(encoding="utf8"); t = re.sub(r"\(setup\b", lambda m: "(setup\n\t\t" + st, t, count=1); OUT.write_text(t, encoding="utf8", newline="\n")
print("날개", len(UNITS), "장, 선", len(board.GetTracks()), "부품", len(board.GetFootprints()))
