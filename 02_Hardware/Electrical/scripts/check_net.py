"""회로도를 넷리스트로 내보내 의도한 연결과 하나씩 대조한다. ERC가 못 잡는 '잘못 이은 선'을 찾는다."""
import collections, re, sys
import geometry as g
from kisch import KICAD, PROJECT, netlist

L = g.leds(); N = len(L)
# LED 핀: 종류 -> (VDD, DOUT, VSS, DIN)
PIN = {"S": (4, 1, 2, 3), "B": (1, 2, 3, 4), "L": (1, 2, 3, 4)}
LAMPS = 12
# ESP32-C3-WROOM-02 핀: 신호 -> (모듈 핀, GPIO). 받침 배치에서 선이 짧아지도록 골랐다.
# 부팅 때 IO2, IO8, IO9가 높아야 해서 풀업이 달린 버튼 둘과 부저만 둔다(전원이 꺼진 LED는 핀을 0 V로 끌어내려서 안 된다). 전압은 IO0~4에서만 잰다. 잠을 깨우는 MODE는 IO0~5여야 한다
ESP = {"LED1": (10, 10), "LED2": (11, 20), "LED3": (12, 21), "LED4": (15, 3), "LED5": (4, 5), "LED6": (6, 7), "LED7": (5, 6), "VSENSE": (18, 0), "VBUS_S": (17, 1), "BTN_MODE": (16, 2), "BTN_FX": (8, 9), "LED_ON": (3, 4), "BUZZ": (7, 8), "USB_D-": (13, 18), "USB_D+": (14, 19), "EN": (2, None)}


def check(board, exact, member):
    nets, comps = netlist(board); where = {p: n for n, s in nets.items() for p in s}; bad = []
    for group in exact:
        group = set(group.split()) if isinstance(group, str) else set(group)
        got = nets.get(where.get(next(iter(group))), set())
        if got != group: bad.append(("exact", sorted(group), sorted(got)))
    for name, ps in member.items():
        if nets.get(name) != set(ps): bad.append(("member", name, sorted(set(ps) ^ nets.get(name, set()))[:12]))
    for ref, (val, fp, lcsc) in comps.items():
        lib, _, nm = fp.partition(":"); d = PROJECT / "02_Hardware/Electrical" if lib == "ChristmaSMTree" else KICAD / "share/kicad/footprints"
        f = d / f"{lib}.pretty" / f"{nm}.kicad_mod"
        if not f.exists(): bad.append(("no footprint", ref, fp)); continue
        pads = set(re.findall(r'\(pad "([^"]+)"', f.read_text(encoding="utf8"))); used = {p.split(".")[1] for p in where if p.split(".")[0] == ref}
        if used - pads: bad.append(("pin without pad", ref, used - pads))
    print(f"{board}: parts {len(comps)}, nets {len(nets)}, problems {len(bad)}")
    for b in bad: print("  ", b)
    return not bad


def kind(k):
    """트리 보드 LED 번호(1부터)의 종류. 앞면(1~N)과 뒷면(N+1~2N)이 똑같이 아래에서 별로 올라간다."""
    return L[(k - 1) % N][2]


def tree():
    ex = [["J1.1", f"D1.{PIN[kind(1)][3]}", f"D{N + 1}.{PIN[kind(N + 1)][3]}"]] + [[f"D{k}.{PIN[kind(k)][1]}", f"D{k+1}.{PIN[kind(k+1)][3]}"] for k in range(1, 2 * N) if k != N]          # 데이터는 앞면과 뒷면의 첫 LED로 갈라진다
    mem = {net: jp + [p for k in range(1, 2 * N + 1) for p in (f"D{k}.{PIN[kind(k)][dp]}", f"C{k}.{cp}")] for net, jp, dp, cp in (("VLED", ["J1.3"], 0, 1), ("GND", ["J1.2", "J1.4"], 2, 2))}
    assert kind(1) == kind(N + 1) == "S", "첫 LED는 3.3 V 신호를 바로 알아듣는 작은 LED여야 한다"
    return check("Tree", ex, mem)


def base():
    E = lambda n: f"U4.{ESP[n][0]}"
    ex = ["J1.A5 R1.1 U5.4", "J1.B5 R2.1 U5.6", f"J1.A7 J1.B7 U5.1 {E('USB_D-')}", f"J1.A6 J1.B6 U5.3 {E('USB_D+')}",
          "U1.2 R4.1", "U1.7 D2.1", "R8.2 D2.2", "U1.6 D16.1", "R26.2 D16.2", "D1.1 Q2.2 C4.1 C5.1 SW1.1 U3.1 C6.1 Q3.2 R11.1 C8.1", "U1.5 C3.1 Q1.2 Q2.3 R7.1 R14.1 R27.1 R28.2", "J2.2 Q1.3 R28.1 R29.1", "R29.2 Q8.1 R31.1", "J2.3 Q8.2 U2.6 Q7.1 C2.2 R31.2", "Q1.1 R30.1 R27.2", "Q8.3 R30.2", "R7.2 U2.5 C2.1", "U2.2 R25.1", "U2.1 Q7.6", "U2.3 Q7.4", "Q7.2 Q7.5", "SW1.2 U3.3",
          "Q3.1 R11.2 C8.2 R12.1", "R12.2 Q4.3", f"{E('LED_ON')} Q4.1 R9.1", f"{E('EN')} R13.2 C10.1", f"{E('VSENSE')} R14.2 R15.1 C25.1", f"{E('VBUS_S')} R23.2 R24.1 C27.1",
          f"{E('BTN_MODE')} SW2.1 R5.2", f"{E('BTN_FX')} SW3.1 R6.2", f"{E('BUZZ')} Q6.1 R10.2", "BZ1.2 Q6.3 D15.2", f"{E('LED7')} Q5.2", "Q5.3 R22.2 D3.4"]
    assert ESP["BUZZ"][1] == 8 and ESP["BTN_FX"][1] == 9 and ESP["BTN_MODE"][1] == 2 and {ESP["VSENSE"][1], ESP["VBUS_S"][1]} <= {0, 1, 3, 4} and ESP["LED_ON"][1] not in (20, 21)
    for i in range(6): ex += [f"{E(f'LED{i+1}')} R{16+i}.1", f"R{16+i}.2 J{3+i}.1"]
    ex += [f"D{k}.2 D{k+1}.4" for k in range(3, 2 + LAMPS)]
    j = [f"J{k}" for k in range(3, 9)]; lamp = range(3, 3 + LAMPS)
    return check("Base", ex, {
        "VBUS": "J1.A4 J1.A9 J1.B4 J1.B9 C1.1 R3.1 U1.4 U1.8 R8.1 D1.2 Q2.1 R23.1 R26.1 D17.1".split(),
        "VLED": "Q3.3 C9.1 C26.1 BZ1.1 D15.1 R22.1".split() + [k + ".3" for k in j] + [f"D{k}.1" for k in lamp] + [f"C{k + 10}.1" for k in lamp],
        "+3V3": "U3.5 C7.1 U4.1 R13.1 C12.1 C11.1 R5.1 R6.1 R10.1 Q5.1".split(),
        "GND": ("J1.A1 J1.A12 J1.B1 J1.B12 J1.SH R1.2 R2.2 C1.2 R3.2 U5.2 U1.1 U1.3 U1.9 R4.2 C3.2 Q7.3 R25.2 D17.2 C4.2 C5.2 SW1.3 U3.2 C6.2 C7.2 Q4.2 R9.2 C9.2 C26.2 "
                "C10.2 C11.2 C12.2 R15.2 C25.2 R24.2 C27.2 SW2.2 SW3.2 Q6.2 U4.9 U4.19").split() + [k + q for k in j for q in (".2", ".4")] + [f"D{k}.3" for k in lamp] + [f"C{k + 10}.2" for k in lamp]})


if __name__ == "__main__":
    ok = [tree(), base()]
    if "--bom" in sys.argv:
        for b in ("Tree", "Base"):
            c = collections.Counter((v, f.split(":")[1], l) for v, f, l in netlist(b)[1].values())
            print("--", b); [print("  ", n, *k) for k, n in c.items()]
    sys.exit(not all(ok))
