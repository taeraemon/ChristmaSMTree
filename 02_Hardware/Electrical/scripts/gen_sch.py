"""트리 보드(Tree)와 받침 보드(Base) 회로도, 전용 심볼과 풋프린트를 만든다.

KiCad에서 회로도를 직접 고친 뒤에는 다시 돌리지 말 것. 고친 내용을 덮어쓴다.
"""
import geometry as g
from check_net import ESP, LAMPS, PIN, kind
from kisch import KICAD, PROJECT, Sheet, dump, get, parse

HW = PROJECT / "02_Hardware/Electrical"
LIB = "ChristmaSMTree"
R06, C04, C06, C08 = "Resistor_SMD:R_0603_1608Metric", "Capacitor_SMD:C_0402_1005Metric", "Capacitor_SMD:C_0603_1608Metric", "Capacitor_SMD:C_0805_2012Metric"
RES = {"330": "C23138", "1k": "C21190", "2k": "C22975", "5.1k": "C23186", "10k": "C25804", "100k": "C25803", "110k": "C25805", "330k": "C23137"}          # 모두 JLCPCB 기본 부품이라 종류가 늘어도 수수료가 없다
CAP = {"10nF": (C04, "C15195"), "100nF": (C04, "C1525"), "1uF": (C06, "C15849"), "10uF": (C08, "C15850")}


def symbols():
    eff = "(effects (font (size 1.27 1.27)))"
    def sym(name, ref, w, h, pin):
        P = "".join(f'(pin {t} line (at {x} {y} {r}) (length 2.54) (name "{n}" {eff}) (number "{k}" {eff}))' for k, n, t, x, y, r in pin)
        return (f'(symbol "{name}" (pin_names (offset 0.5)) (exclude_from_sim no) (in_bom yes) (on_board yes) (property "Reference" "{ref}" (at 0 {h + 1.27} 0) {eff}) (property "Value" "{name}" (at 0 {-h - 1.27} 0) {eff})'
                f'(property "Footprint" "" (at 0 0 0) (hide yes) {eff}) (property "Datasheet" "" (at 0 0 0) (hide yes) {eff}) (property "Description" "" (at 0 0 0) (hide yes) {eff})'
                f'(symbol "{name}_0_1" (rectangle (start {-w} {h}) (end {w} {-h}) (stroke (width 0.254) (type default)) (fill (type background)))) (symbol "{name}_1_1" {P}))')
    tc = sym("TREE_JOINT", "J", 3.81, 5.08, [("1", "DIN", "passive", -6.35, 2.54, 0), ("2", "GND", "passive", -6.35, 0, 0), ("3", "VLED", "passive", -6.35, -2.54, 0), ("4", "GND", "passive", 6.35, 0, 180)])
    tp = sym("TP4056", "U", 7.62, 6.35, [("4", "VCC", "power_in", -10.16, 3.81, 0), ("8", "CE", "input", -10.16, 1.27, 0), ("1", "TEMP", "input", -10.16, -1.27, 0), ("2", "PROG", "passive", -10.16, -3.81, 0), ("5", "BAT", "power_out", 10.16, 3.81, 180),
                                         ("7", "~{CHRG}", "open_collector", 10.16, 0, 180), ("6", "~{STDBY}", "open_collector", 10.16, -2.54, 180), ("3", "GND", "power_in", -2.54, -8.89, 90), ("9", "EP", "passive", 2.54, -8.89, 90)])
    ft = sym("FET_8205", "Q", 5.08, 5.08, [("1", "S1", "passive", -7.62, 2.54, 0), ("6", "G1", "input", -7.62, -2.54, 0), ("3", "S2", "passive", 7.62, 2.54, 180), ("4", "G2", "input", 7.62, -2.54, 180), ("2", "D", "passive", -2.54, -7.62, 90), ("5", "D", "passive", 2.54, -7.62, 90)])
    (HW / f"{LIB}.kicad_sym").write_text(f'(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor") (generator_version "9.0")\n{tc}\n{tp}\n{ft}\n)\n', encoding="utf8", newline="\n")


def footprints():
    """날개의 수 핀헤더, 받침의 암 소켓, 배터리 홀더의 핀을 옆에서 꽂는 소켓, 옆으로 누르는 버튼, 부저."""
    d = HW / f"{LIB}.pretty"; d.mkdir(parents=True, exist_ok=True); [f.unlink() for f in d.glob("*.kicad_mod")]
    head = lambda n, t, a="smd": (f'(footprint "{n}" (version 20240108) (generator "pcbnew") (layer "F.Cu")\n  (descr "{t}")\n  (attr {a})\n'
                                  f'  (fp_text reference "REF**" (at 0 -8) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n  (fp_text value "{n}" (at 0 8) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n')
    ln = lambda a, b, c, e, w, l: f'  (fp_line (start {a} {b}) (end {c} {e}) (stroke (width {w}) (type solid)) (layer "{l}"))\n'
    rect = lambda a, b, c, e, w, l: ln(a, b, c, b, w, l) + ln(c, b, c, e, w, l) + ln(c, e, a, e, w, l) + ln(a, e, a, b, w, l)
    pad = lambda n, x, y, w, h: f'  (pad "{n}" smd rect (at {x:g} {y:g}) (size {w} {h}) (layers "F.Cu" "F.Mask" "F.Paste"))\n'
    put = lambda n, desc, body: (d / f"{n}.kicad_mod").write_text(head(n, desc) + body + ")\n", encoding="utf8", newline="\n")
    X = [round((i - 1.5) * g.PITCH, 3) for i in range(4)]
    # 원점은 패드 줄의 가운데. 몸통 아랫면이 +y로 6.48, 핀은 그 밖으로 6 mm 나온다. 몸통 아랫면을 보드 끝에 맞춘다
    put("Header_1x04_SMD_Side", "KH-2.54PH-1X4P-L13.5-WT, right angle SMD pin header, mating pins point to +y", "".join(pad(i + 1, x, 0, 1.02, 3.2) for i, x in enumerate(X)) + rect(-5.08, 3.98, 5.08, 6.48, .1, "F.Fab") + rect(-5.3, -1.85, 5.3, 6.5, .05, "F.CrtYd"))
    # 암 소켓. 다리가 좌우 번갈아 나오는데 제품마다 어느 쪽부터인지 달라서, 핀마다 양쪽에 패드를 둔다
    put("Socket_1x04_SMD_H8.5", "PM2.54-1x4PLT-H8.5-R, vertical SMD pin socket 8.5 mm. Pads on both sides of every pin, so either lead stagger fits", "".join(pad(i + 1, x, s * 1.75, 1.02, 2.5) for i, x in enumerate(X) for s in (-1, 1)) + rect(-5.1, -1.25, 5.1, 1.25, .1, "F.Fab") + rect(-5.35, -3.25, 5.35, 3.25, .05, "F.CrtYd"))
    # 눕힌 암 소켓. 원점은 패드 줄의 가운데, 입구는 -y 쪽 11.05
    put("Socket_1x04_SMD_Side", "HX PM2.54-1x4P WT, right angle SMD pin socket 2.5 mm high, opening towards -y", "".join(pad(i + 1, x, 0, 1.02, 3.0) for i, x in enumerate(X)) + rect(-5.08, -11.05, 5.08, -2.55, .1, "F.Fab") + rect(-5.35, -11.1, 5.35, 1.65, .05, "F.CrtYd") + ln(-5.2, -11.05, -5.2, -2.45, .12, "F.SilkS") + ln(5.2, -11.05, 5.2, -2.45, .12, "F.SilkS"))
    # 옆으로 누르는 버튼. 1, 2가 접점이고 3, 4는 고정용. 버튼은 -y 쪽
    sw = "".join(pad(n, x, y, .6, 1.1) for n, x, y in ((1, -1.7, .85), (2, 1.7, .85), (3, 2.3, -.85), (4, -2.3, -.85)))
    sw += "".join(f'  (pad "" np_thru_hole circle (at {x} -0.5) (size 0.65 0.65) (drill 0.65) (layers "*.Cu" "*.Mask"))\n' for x in (-.85, .85))
    put("SW_Side_TSA002A3512A02", "BZCN TSA002A3512A02 side push tactile switch, pads 1 and 2 are the contacts, 3 and 4 mechanical", sw + rect(-2.4, -1.3, 2.4, .9, .1, "F.Fab") + rect(-.95, -2.6, .95, -1.3, .1, "F.Fab") + rect(-2.85, -2.8, 2.85, 1.65, .05, "F.CrtYd") + ln(-1.1, .95, 1.1, .95, .12, "F.SilkS"))
    put("Buzzer_MLT-8530", "MLT-8530 passive magnetic SMD buzzer. 1 is plus, 2 is minus, 3 and 4 only hold it", "".join(pad(n, x, y, 2.4, 2.4) for n, x, y in ((1, -3.6, 3.6), (2, 3.6, 3.6), (3, 3.6, -3.6), (4, -3.6, -3.6))) + rect(-4.25, -4.25, 4.25, 4.25, .1, "F.Fab") + rect(-5.05, -5.05, 5.05, 5.05, .05, "F.CrtYd") + ln(-2.1, 4.35, 2.1, 4.35, .12, "F.SilkS") + ln(-2.1, -4.35, 2.1, -4.35, .12, "F.SilkS"))


def esp_module():
    """ESP32-C3-WROOM-02 풋프린트. KiCad 것은 안테나 둘레 15 mm까지 금지 구역이라 모듈 크기의 코트야드만 남긴다. 안테나 쪽은 gen_base_pcb.py가 구리를 비운다. 방열 패드 속 비아는 배선기가 따로 뚫는다."""
    t = parse((KICAD / "share/kicad/footprints/RF_Module.pretty/ESP32-C3-WROOM-02.kicad_mod").read_text(encoding="utf8")); t[1] = '"ESP32-C3-WROOM-02"'
    t = [x for x in t if not (isinstance(x, list) and (x[0] in ("zone", "model") or (x[0] == "pad" and x[2] == "thru_hole") or (x[0].startswith("fp_") and ("CrtYd" in dump(x) or "SilkS" in dump(x)))))]
    L = lambda a, b, c, d, l, w: parse(f'(fp_line (start {a} {b}) (end {c} {d}) (stroke (width {w}) (type solid)) (layer "{l}"))')
    for a, b, c, d in ((-9.75, -13.3, 9.75, -13.3), (9.75, -13.3, 9.75, 7.15), (9.75, 7.15, -9.75, 7.15), (-9.75, 7.15, -9.75, -13.3)): t.append(L(a, b, c, d, "F.CrtYd", .05))
    for a, b, c, d in ((-9.1, 7.05, 9.1, 7.05), (-9.1, 7.05, -9.1, 6.7), (9.1, 7.05, 9.1, 6.7)): t.append(L(a, b, c, d, "F.SilkS", .12))
    (HW / f"{LIB}.pretty/ESP32-C3-WROOM-02.kicad_mod").write_text(dump(t) + "\n", encoding="utf8", newline="\n")


def plain_parts():
    """트리 보드용 LED와 0402 커패시터: KiCad 풋프린트에서 실크를 뺀다. 3D 모양은 models.py가 만들고 보드를 그릴 때 붙는다."""
    d = HW / f"{LIB}.pretty"
    for lib, src, dst in (("LED_SMD", "LED_WS2812B-2020_PLCC4_2.0x2.0mm", "LED_0807_2.0x1.8mm"), ("LED_SMD", "LED_WS2812B_PLCC4_5.0x5.0mm_P3.2mm", "LED_5050"), ("LED_SMD", "LED_SK6812MINI-E_3.2x2.8mm_P1.5mm_ReverseMount", "LED_Reverse_3.2x2.8mm"), ("Capacitor_SMD", "C_0402_1005Metric", "C_0402"), ("Connector_USB", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "USB_C_TYPE-C-31-M-12")):
        t = parse((KICAD / f"share/kicad/footprints/{lib}.pretty/{src}.kicad_mod").read_text(encoding="utf8")); t[1] = f'"{dst}"'
        silk = lambda x: isinstance(x, list) and x[0] in ("fp_text", "fp_line", "fp_poly", "fp_circle", "fp_arc", "fp_rect") and '"F.SilkS"' in dump(x)
        t = [x for x in t if not silk(x) and not (isinstance(x, list) and x[0] == "model" and dst != "C_0402")]
        if dst == "LED_0807_2.0x1.8mm":                                  # 2020과 다리 순서가 같고 몸이 조금 작다. 패드를 데이터시트 자리로 옮긴다
            for q in get(t, "pad"): a = get(q, "at")[0]; a[1], a[2] = (f"{v / abs(v) * m:g}" for v, m in ((float(a[1]), .80), (float(a[2]), .48))); get(q, "size")[0][1:] = ["0.7", "0.66"]
        if dst.startswith("USB_C"):                                      # 고정 다리 네 개에도 솔더페이스트를 발라 기계로 납땜되게 한다
            for q in get(t, "pad"):
                if q[1] == '"SH"': get(q, "layers")[0].append('"F.Paste"')
        if dst == "LED_Reverse_3.2x2.8mm":                               # 구멍은 gen_base_pcb.py가 조금 크게 뚫는다. 패드를 구멍에서 떼고 EA형 다리(바깥 끝 2.71)에 맞춘다
            t = [x for x in t if not (isinstance(x, list) and "Edge.Cuts" in dump(x))]
            for q in get(t, "pad"): a = get(q, "at")[0]; a[1] = "2.74" if float(a[1]) > 0 else "-2.74"; get(q, "size")[0][1:] = ["1.0", "0.82"]
        (d / f"{dst}.kicad_mod").write_text(dump(t) + "\n", encoding="utf8", newline="\n")


# S 꼬마전구, B 오너먼트: 둘 다 같은 계열 칩(0.3/0.9 us, 4.5 kHz)이라 한 줄에 섞어 이어도 된다. L 랜턴: 뒤집어 붙여 구멍으로 아래를 비춘다
LED = {"S": ("LED:WS2812B-2020", "XL-0807", "LED_0807_2.0x1.8mm", "C41413181", "XL-0807RGBC-2812B-S"), "B": ("LED:WS2812B", "GL5050", "LED_5050", "C51933368", "GL5050RGB01H-W"), "L": ("LED:WS2812B", "SK6812MINI-EA", "LED_Reverse_3.2x2.8mm", "C5378731", "SK6812MINI-EA")}


def led(s, ref, k, x, y):
    """k: S 작은 LED, B 큰 LED, L 랜턴. (VDD, DOUT, VSS, DIN) 핀 위치를 돌려준다."""
    sym, val, fp, lcsc, mpn = LED[k]
    d = s.place(sym, ref, val, x, y, fp=f"{LIB}:{fp}", lcsc=lcsc, mpn=mpn, refat=(5.08, -6.35), hideval=True)
    return [d[str(p)] for p in PIN[k]]


def tree():
    L = g.leds(); n = len(L); s = Sheet("Tree", "A1", "Wing board, six identical wings make one tree")
    s.text(f"Wing board: two chains of {n} LEDs share one data signal. D1-D{n} climb the front face, D{n + 1}-D{2 * n} the back face, so a dead LED never darkens both faces.", 20.32, 20.32, 2)
    s.text("Small LEDs = fairy lights, 5050 LEDs = ornaments with a printed dome. The pin header J1 plugs into a socket on the base board.", 20.32, 25.4, 2)
    x0 = 25.4; V, G = "VLED", "GND"; s.box(x0 - 7.62, 33.02, x0 + 386.08, 297.18, "WING")
    j = s.place(f"{LIB}:TREE_JOINT", "J1", "PIN HEADER", x0 + 25.4, 53.34, fp=f"{LIB}:Header_1x04_SMD_Side", lcsc="C20610213", mpn="KH-2.54PH-1X4P-L13.5-WT", refat=(0, -6.35), valat=(0, 7.62))
    s.stub(j["1"], "DATA", -7.62); s.wire(j["3"], (x0 + 11.43, 55.88)); s.pwr(V, (x0 + 11.43, 55.88), 90)
    s.wire(j["2"], (x0 + 15.24, 53.34)); s.pwr(G, (x0 + 15.24, 53.34), 270); s.wire(j["4"], (x0 + 36.83, 53.34)); s.pwr(G, (x0 + 36.83, 53.34))
    [(s.pwr(v, (x0 + a, 50.8)), s.wire((x0 + a, 50.8), (x0 + a + 10.16, 50.8)), s.flag((x0 + a + 10.16, 50.8))) for v, a in ((V, 71.12), (G, 96.52))]
    cols = 17
    for i in range(2 * n):
        row, col = divmod(i, cols); k = i + 1; x, y = x0 + 12.7 + 21.59 * col, 81.28 + 33.02 * row
        vdd, dout, vss, din = led(s, f"D{k}", kind(k), x, y); s.pwr(V, vdd); s.pwr(G, vss)
        if i in (0, n): s.stub(din, "DATA", -2.54)
        elif col == 0: s.stub(din, f"N{i}", -2.54)
        if i in (n - 1, 2 * n - 1): s.nc(dout)
        elif col == cols - 1: s.stub(dout, f"N{i + 1}", 2.54)
        else: s.wire(dout, (x + 21.59 - 7.62, y))
    for i in range(2 * n):
        row, col = divmod(i, 33); k = i + 1; x, y = x0 + 6.35 + 11.43 * col, 231.14 + 22.86 * row
        c = s.place("Device:C", f"C{k}", "100nF", x, y, fp=f"{LIB}:C_0402", lcsc="C1525", refat=(1.27, -2.54), valat=(1.27, 2.54), just="left", size=1)
        for p in (c["1"], c["2"]):
            if col < 32 and i < 2 * n - 1: s.wire(p, (p[0] + 11.43, p[1]))
            if 0 < col < 32 and i < 2 * n - 1: s.junction(*p)
        if col == 0: s.pwr(V, c["1"]); s.pwr(G, c["2"])
    s.text("Decoupling: Cn belongs to Dn, place next to its VDD pin", x0, 217.17, 1.5)
    s.write(HW / "Tree"); return s


def base():
    s = Sheet("Base", "A2", "ESP32-C3, 18650 charger, LED power switch, lantern ring. All parts on the top side")
    r = lambda ref, v, x, y, a, b: s.v2("Device:R", ref, v, x, y, a, b, fp=R06, lcsc=RES[v])
    c = lambda ref, v, x, y, a, b="GND": s.v2("Device:C", ref, v, x, y, a, b, fp=CAP[v][0], lcsc=CAP[v][1])
    def fet(ref, part, x, y, G, S, D):                                   # 이름이 '='로 시작하면 이름표, 아니면 전원 기호
        lc = {"AO3401A": "C15127", "AO3400A": "C20917", "BSS138": "C7420339"}[part]; q = s.place(f"Transistor_FET:{part}", ref, part, x, y, fp="Package_TO_SOT_SMD:SOT-23", lcsc=lc, mpn=part, refat=(5.08, -1.27), valat=(5.08, 1.27), just="left")
        for p, n, dx in (("1", G, -2.54), ("2", S, 5.08), ("3", D, 5.08)):
            if n[0] == "=": s.stub(q[p], n[1:], dx)
            else: a, b = q[p]; s.wire((a, b), (a + dx, b)); s.pwr(n, (a + dx, b), 270 if dx < 0 and n == "GND" else 90 if dx < 0 else 0)
    # ---- USB-C
    s.box(15.24, 15.24, 137.16, 96.52, "USB-C (charge + firmware)")
    J = s.place("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "TYPE-C-31-M-12", 40.64, 48.26, fp=f"{LIB}:USB_C_TYPE-C-31-M-12", lcsc="C165948", refat=(-8.89, -20.32), valat=(5.08, -20.32))
    s.wire(J["A4"], (73.66, 33.02)); s.pwr("VBUS", (66.04, 33.02)); s.junction(66.04, 33.02); s.flag((73.66, 33.02))
    s.stub(J["A5"], "CC1", 5.08); s.stub(J["B5"], "CC2", 5.08)
    for a, b, n in (("A7", "B7", "USB_D-"), ("A6", "B6", "USB_D+")):
        x, y1, y2 = J[a][0], *sorted((J[a][1], J[b][1])); s.wire((x, y1), (x + 2.54, y1), (x + 2.54, y2), (x, y2)); s.wire((x + 2.54, y2), (x + 5.08, y2)); s.junction(x + 2.54, y2); s.label(n, x + 5.08, y2)
    s.nc(J["A8"]); s.nc(J["B8"])
    s.wire(J["SH"], (33.02, 76.2), (40.64, 76.2)); s.wire(J["A1"], (40.64, 76.2)); s.wire((40.64, 76.2), (50.8, 76.2)); s.junction(40.64, 76.2); s.pwr("GND", (40.64, 76.2)); s.flag((50.8, 76.2))
    r("R1", "5.1k", 76.2, 48.26, "=CC1", "GND"); r("R2", "5.1k", 91.44, 48.26, "=CC2", "GND"); c("C1", "10uF", 109.22, 48.26, "VBUS"); r("R3", "1k", 124.46, 48.26, "VBUS", "GND")
    E = s.place("Power_Protection:SRV05-4", "U5", "SRV05-4A", 101.6, 76.2, fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C20615829", mpn="SRV05-4A", refat=(8.89, -10.16), valat=(10.16, 10.16))
    s.nc(E["5"]); s.pwr("GND", E["2"]); s.stub(E["1"], "USB_D-", -2.54); s.stub(E["3"], "USB_D+", -2.54); s.stub(E["4"], "CC1", 2.54); s.stub(E["6"], "CC2", 2.54)
    s.v2("Device:D_Zener", "D17", "SMF6.0A", 127, 76.2, "VBUS", "GND", r=270, ends=("1", "2"), refat=(3.81, -1.27), valat=(3.81, 1.27), just="left", fp="Diode_SMD:D_SMF", lcsc="C19077499", mpn="SMF6.0A")
    s.text("U5 pin 5 stays open: tied to VBUS it would pull CC below 0.8 V and 3 A chargers would not start", 20.32, 93.98, 1.27)
    # ---- charger
    s.box(142.24, 15.24, 279.4, 96.52, "CHARGER + LOAD SHARING")
    U = s.place(f"{LIB}:TP4056", "U1", "TP4056", 180.34, 45.72, fp="Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm", lcsc="C16581", mpn="TP4056-42-ESOP8", refat=(0, -8.89), valat=(7.62, 10.16))
    x, y = U["4"]; s.wire((x, y), (x - 7.62, y)); s.pwr("VBUS", (x - 7.62, y)); s.wire(U["8"], (x - 5.08, y + 2.54), (x - 5.08, y)); s.junction(x - 5.08, y)
    x, y = U["1"]; s.wire((x, y), (x - 2.54, y)); s.pwr("GND", (x - 2.54, y), 270); s.stub(U["2"], "PROG", -5.08); s.pwr("GND", U["3"]); s.pwr("GND", U["9"]); s.stub(U["6"], "STDBY", 5.08); s.stub(U["7"], "CHRG", 5.08); s.stub(U["5"], "VBAT", 5.08)
    r("R4", "2k", 157.48, 68.58, "=PROG", "GND"); c("C3", "10uF", 210.82, 68.58, "=VBAT")
    r("R8", "1k", 228.6, 33.02, "VBUS", "=A_CHRG"); s.v2("Device:LED", "D2", "RED", 228.6, 53.34, "=A_CHRG", "=CHRG", r=90, ends=("2", "1"), refat=(3.81, -1.27), valat=(3.81, 1.27), just="right", fp="LED_SMD:LED_0603_1608Metric", lcsc="C2286")
    r("R26", "1k", 241.3, 33.02, "VBUS", "=A_FULL"); s.v2("Device:LED", "D16", "GREEN", 241.3, 53.34, "=A_FULL", "=STDBY", r=90, ends=("2", "1"), refat=(3.81, -1.27), valat=(3.81, 1.27), just="right", fp="LED_SMD:LED_0805_2012Metric", lcsc="C2297")
    s.v2("Device:D_Schottky", "D1", "SS34", 256.54, 35.56, "VBUS", "=SYS", r=90, ends=("2", "1"), refat=(3.81, -1.27), valat=(3.81, 1.27), just="right", fp="Diode_SMD:D_SMA", lcsc="C8678", mpn="SS34")
    fet("Q2", "AO3401A", 248.92, 71.12, "VBUS", "=SYS", "=VBAT")
    s.text("Charge 1100/R4 = 0.55 A. Red D2: charging, green D16: full", 147.32, 90.17, 1.27); s.text("With USB in, the load runs from D1 and Q2 is off. R3 pulls the gate of Q2 low quickly when USB is unplugged", 147.32, 93.98, 1.27)
    # ---- battery
    s.box(284.48, 15.24, 406.4, 96.52, "18650 CELL + BATTERY PROTECTION")
    B = s.place("Connector_Generic:Conn_01x04", "J2", "18650 HOLDER", 299.72, 43.18, 180, fp=f"{LIB}:Socket_1x04_SMD_Side", lcsc="C46061768", mpn="HX PM2.54-1x4P WT", refat=(0, -7.62), valat=(0, 6.35))
    s.stub(B["2"], "CELL+", 5.08); s.stub(B["3"], "CELL-", 5.08); s.nc(B["1"]); s.nc(B["4"])          # 바깥 두 칸은 비운다. 같은 극을 두 칸씩 이으면 두 핀을 한쪽에 꽂았을 때 셀이 바로 합선된다
    fet("Q1", "AO3401A", 327.66, 33.02, "=Q1G", "=VBAT", "=CELL+"); fet("Q8", "AO3400A", 327.66, 50.8, "=Q8G", "=CELL-", "=Q8D"); r("R27", "330k", 347.98, 43.18, "=VBAT", "=Q1G"); r("R28", "330k", 360.68, 43.18, "=CELL+", "=VBAT"); r("R29", "330k", 370.84, 43.18, "=CELL+", "=Q8G"); r("R30", "10k", 347.98, 60.96, "=Q1G", "=Q8D"); r("R31", "330k", 360.68, 60.96, "=Q8G", "=CELL-")
    s.text("Q8 connects the cell only when it is the right way round and above about 2 V. R28 wakes a tripped pack, R30 is for a failed Q1", 289.56, 90.17, 1.27)
    P = s.place("Battery_Management:DW01A", "U2", "DW01A", 304.8, 73.66, fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C351410", mpn="DW01A", refat=(-5.08, -6.35), valat=(5.08, -6.35)); s.stub(P["5"], "DW_VCC", -2.54); s.stub(P["6"], "CELL-", -2.54); s.stub(P["2"], "DW_CS", 2.54); s.nc(P["4"])
    for p, n, d in (("1", "DW_OD", -1), ("3", "DW_OC", 1)): x, y = P[p]; s.wire((x, y), (x, y + 2.54), (x + d * 2.54, y + 2.54)); s.label(n, x + d * 2.54, y + 2.54, 0 if d > 0 else 180)
    F = s.place(f"{LIB}:FET_8205", "Q7", "HJ8205", 345.44, 73.66, fp="Package_TO_SOT_SMD:SOT-23-6", lcsc="C20069150", mpn="HJ8205", refat=(-2.54, -6.35), valat=(5.08, -6.35)); s.stub(F["1"], "CELL-", -2.54); s.stub(F["6"], "DW_OD", -2.54); s.stub(F["4"], "DW_OC", 2.54); x, y = F["3"]; s.wire((x, y), (x + 5.08, y)); s.pwr("GND", (x + 5.08, y), 180); (x, y), (x2, _) = F["2"], F["5"]; s.wire((x, y), (x, y + 2.54), (x2, y + 2.54)); s.wire((x2, y + 2.54), (x2, y)); s.label("CELL_D", x, y + 2.54)
    r("R7", "330", 368.3, 73.66, "=VBAT", "=DW_VCC"); s.v2("Device:C", "C2", "100nF", 381, 73.66, "=DW_VCC", "=CELL-", fp=CAP["100nF"][0], lcsc=CAP["100nF"][1]); r("R25", "1k", 393.7, 73.66, "=DW_CS", "GND")
    s.text("U2 and Q7 cut the cell off below 2.5 V, above 4.3 V and on a short, so a bare cell in a holder is fine", 289.56, 93.98, 1.27)
    c("C4", "10uF", 383.54, 43.18, "=SYS"); c("C5", "10uF", 394.97, 43.18, "=SYS"); s.flag((375.92, 58.42)); s.wire((375.92, 58.42), (381, 58.42)); s.label("SYS", 381, 58.42); s.flag((396.24, 58.42)); s.wire((396.24, 58.42), (401.32, 58.42)); s.label("CELL-", 401.32, 58.42); s.flag((289.56, 58.42)); s.wire((289.56, 58.42), (294.64, 58.42)); s.label("DW_VCC", 294.64, 58.42)
    # ---- switch + 3V3 + LED rail
    s.box(142.24, 101.6, 279.4, 157.48, "POWER SWITCH + 3.3 V + LED RAIL")
    K = s.place("Switch:SW_SPDT", "SW1", "ON/OFF", 162.56, 119.38, fp="Button_Switch_SMD:SW_SPDT_Shouhan_MSK12C02", lcsc="C431541", mpn="MSK12C02-HB", refat=(0, -5.08), valat=(0, 6.35))
    s.stub(K["2"], "EN33", -2.54); s.stub(K["1"], "SYS", 2.54); x, y = K["3"]; s.wire((x, y), (x + 2.54, y)); s.pwr("GND", (x + 2.54, y))
    V = s.place("Regulator_Linear:AP2112K-3.3", "U3", "AP2112K-3.3", 200.66, 121.92, fp="Package_TO_SOT_SMD:SOT-23-5", lcsc="C51118", refat=(0, -6.35), valat=(8.89, 8.89))
    s.stub(V["1"], "SYS", -2.54); s.stub(V["3"], "EN33", -2.54); s.pwr("GND", V["2"]); s.nc(V["4"]); x, y = V["5"]; s.wire((x, y), (x + 5.08, y)); s.pwr("+3V3", (x + 5.08, y))
    c("C6", "10uF", 157.48, 142.24, "=SYS"); c("C7", "10uF", 175.26, 142.24, "+3V3")
    fet("Q3", "AO3401A", 248.92, 121.92, "=GATE", "=SYS", "VLED"); s.flag((269.24, 116.84)); x = 256.54; s.wire((256.54, 116.84), (269.24, 116.84)); s.junction(256.54, 116.84)
    r("R11", "100k", 223.52, 119.38, "=SYS", "=GATE"); c("C8", "100nF", 190.5, 142.24, "=SYS", "=GATE"); r("R12", "10k", 205.74, 142.24, "=GATE", "=GATE_D"); fet("Q4", "AO3400A", 226.06, 142.24, "=LED_ON", "GND", "=GATE_D"); r("R9", "100k", 243.84, 142.24, "=LED_ON", "GND"); c("C9", "10uF", 256.54, 142.24, "VLED"); c("C26", "10uF", 269.24, 142.24, "VLED")
    s.text("The LED chips draw 0.17 A even when dark, so the ESP32 turns their rail off with Q3", 147.32, 156.21, 1.27)
    # ---- MCU
    s.box(15.24, 101.6, 137.16, 223.52, "ESP32-C3")
    M = s.place("RF_Module:ESP32-C3-WROOM-02", "U4", "ESP32-C3-WROOM-02-N4", 58.42, 144.78, fp=f"{LIB}:ESP32-C3-WROOM-02", lcsc="C2934560", mpn="ESP32-C3-WROOM-02-N4", refat=(8.89, -24.13), valat=(17.78, 24.13))
    s.pwr("+3V3", M["1"]); s.pwr("GND", M["9"]); use = {str(p): n for n, (p, _) in ESP.items()}
    for k, p in M.items():
        if k in ("1", "9", "19"): continue
        s.stub(p, use[k], -2.54 if p[0] < 58.42 else 2.54)
    r("R13", "10k", 96.52, 119.38, "+3V3", "=EN"); c("C10", "1uF", 111.76, 119.38, "=EN"); c("C12", "100nF", 96.52, 147.32, "+3V3"); c("C11", "10uF", 111.76, 147.32, "+3V3")
    r("R14", "330k", 27.94, 182.88, "=VBAT", "=VSENSE"); r("R15", "330k", 27.94, 208.28, "=VSENSE", "GND"); c("C25", "10nF", 45.72, 208.28, "=VSENSE"); r("R23", "100k", 63.5, 182.88, "VBUS", "=VBUS_S"); r("R24", "110k", 63.5, 208.28, "=VBUS_S", "GND"); c("C27", "100nF", 81.28, 208.28, "=VBUS_S")
    r("R5", "10k", 99.06, 182.88, "+3V3", "=BTN_MODE"); r("R6", "10k", 114.3, 182.88, "+3V3", "=BTN_FX")
    s.text("Boot straps IO2, IO8 (buzzer, R10) and IO9 must be high", 88.9, 208.28, 1.27)
    # ---- buttons
    s.box(142.24, 162.56, 279.4, 223.52, "BUTTONS, BUZZER, LANTERN LEVEL SHIFTER")
    for i, (n, v) in enumerate((("BTN_MODE", "MODE"), ("BTN_FX", "EFFECT/BOOT"))):
        y = 177.8 + 15.24 * i; b = s.place("Switch:SW_Push", f"SW{i + 2}", v, 160.02, y, fp=f"{LIB}:SW_Side_TSA002A3512A02", lcsc="C2888932", mpn="TSA002A3512A02", refat=(-5.08, -2.54), valat=(0, 3.81))
        s.stub(b["1"], n, -2.54); s.wire(b["2"], (b["2"][0] + 5.08, y)); s.pwr("GND", (b["2"][0] + 5.08, y))
    Z = s.place("Device:Buzzer", "BZ1", "MLT-8530", 200.66, 180.34, fp=f"{LIB}:Buzzer_MLT-8530", lcsc="C94599", mpn="MLT-8530", refat=(5.08, -1.27), valat=(8.89, 1.27)); s.pwr("VLED", Z["1"]); x, y = Z["2"]; s.wire((x, y), (x, y + 2.54), (x + 2.54, y + 2.54)); s.label("BZ-", x + 2.54, y + 2.54)
    s.v2("Device:D", "D15", "1N4148W", 187.96, 200.66, "VLED", "=BZ-", r=270, ends=("1", "2"), refat=(3.81, -1.27), valat=(3.81, 1.27), just="right", fp="Diode_SMD:D_SOD-123", lcsc="C81598", mpn="1N4148W")
    fet("Q6", "AO3400A", 213.36, 203.2, "=BUZZ", "GND", "=BZ-"); r("R10", "100k", 233.68, 203.2, "+3V3", "=BUZZ")
    fet("Q5", "BSS138", 246.38, 180.34, "+3V3", "=LED7", "=LAMP"); r("R22", "1k", 269.24, 182.88, "VLED", "=LAMP")
    # ---- tree joints
    s.box(284.48, 101.6, 406.4, 223.52, "TREE JOINTS (one data line per wing, any wing fits any socket)")
    for i in range(6):
        x, y = 345.44, 119.38 + 17.78 * i
        j = s.place(f"{LIB}:TREE_JOINT", f"J{i + 3}", f"{i * 60} deg", x + 30.48, y, fp=f"{LIB}:Socket_1x04_SMD_H8.5", lcsc="C55218895", mpn="PM2.54-1x4PLT-H8.5-R", refat=(7.62, -3.81), valat=(8.89, 3.81))
        x, y = j["2"]; s.wire((x, y), (x - 10.16, y)); s.pwr("GND", (x - 10.16, y), 270); x, y = j["3"]; s.wire((x, y), (x - 5.08, y)); s.pwr("VLED", (x - 5.08, y), 90); x, y = j["4"]; s.wire((x, y), (x + 2.54, y)); s.pwr("GND", (x + 2.54, y), 90)
        R = s.place("Device:R", f"R{i + 16}", "330", 309.88, j["1"][1], 90, fp=R06, lcsc=RES["330"], refat=(0, -2.54), valat=(0, 2.54))
        s.stub(R["1"], f"LED{i + 1}", -2.54); s.stub(R["2"], f"DATA{i + 1}", 2.54); s.stub(j["1"], f"DATA{i + 1}", -2.54)
    # ---- lantern
    s.box(15.24, 228.6, 279.4, 342.9, "LANTERN RING (reverse mount, two LEDs behind each window, counter-clockwise from D3)")
    for i in range(LAMPS):
        row, col = divmod(i, 6); x, y = 40.64 + 26.67 * col, 254 + 33.02 * row
        vdd, dout, vss, din = led(s, f"D{i + 3}", "L", x, y); s.pwr("VLED", vdd); s.pwr("GND", vss)
        if i == 0: s.stub(din, "LAMP", -2.54)
        if i == 6: s.stub(din, "LAMP6", -2.54)
        if i == LAMPS - 1: s.nc(dout)
        elif col == 5: s.stub(dout, "LAMP6", 2.54)
        else: s.wire(dout, (x + 26.67 - 7.62, y))
        q = s.place("Device:C", f"C{i + 13}", "100nF", 30.48 + 13.97 * i, 325.12, fp=C04, lcsc="C1525", refat=(1.27, -2.54), valat=(1.27, 2.54), just="left", size=1)
        for p in (q["1"], q["2"]):
            if i < LAMPS - 1: s.wire(p, (p[0] + 13.97, p[1]))
            if 0 < i < LAMPS - 1: s.junction(*p)
        if i == 0: s.pwr("VLED", q["1"]); s.pwr("GND", q["2"])
    s.write(HW / "Base"); return s


if __name__ == "__main__":
    HW.mkdir(exist_ok=True); symbols(); footprints(); esp_module(); plain_parts()
    print("Tree", len(tree().items), "Base", len(base().items))
