"""문서 세 개(01_Documents/src/*.tex)의 자동 부분을 지금 파일에 맞게 고치고 PDF를 만든다. 글은 tex에서 바로 고친다.

자동 부분은 tex 안에서 '%@ 종류 인자' 줄과 '%@ end' 줄 사이이다. 그 사이는 손으로 고쳐도 다시 쓰인다. 종류는 아래 AUTO에 있다.
사진의 이름표는 '%@ pic 사진|폭 mm|글자 폭 mm|열쇠>오른쪽 글|열쇠<왼쪽 글|...' 이고, 열쇠는 01_Documents/src/figures/labels.json의 자리 이름이거나 사진 속 자리 'x,y'(0~1)이다.
LaTeX 찌꺼기는 임시 폴더에만 생긴다. python 01_Documents/src/scripts/doc.py [쪽 그림을 둘 폴더]
"""
import pathlib, sys; sys.path.append(str(pathlib.Path(__file__).resolve().parents[3] / "03_Software/tools")); import paths  # 다른 폴더의 모듈
import concurrent.futures, json, math, pathlib, re, shutil, subprocess, sys, tempfile
import geometry as g, lantern as ln
from kisch import KICAD, PROJECT

DOCS, SIM = [PROJECT / f"01_Documents/src/{k}.tex" for k in ("01_ChristmaSMTree", "02_ChristmaSMTree_Production", "03_ChristmaSMTree_Assembly")], PROJECT / "01_Documents/src/figures"; load = lambda f: json.loads((PROJECT / f).read_text(encoding="utf8"))
n = lambda v: ("%.2f" % v).rstrip("0").rstrip(".") if abs(v) > 5e-3 else "0"; P = lambda q: "--".join(f"({n(x)},{n(y)})" for x, y in q) + "--cycle"; LEDS = g.leds()


# ---------- 이름표가 붙은 사진
def lines(s, tw):
    """낱말 단위로 줄을 바꿨을 때의 줄 수."""
    k, x = 1, 0
    for w in re.sub(r"\\[a-zA-Z]+|[{}$]", "", s).split():
        a = sum(1.0 if ord(c) > 0x2000 else .52 for c in w) * 2.95; k, x = (k + 1, a) if x and x + 1.2 + a > tw - 1 else (k, x + 1.2 * (x > 0) + a)
    return k


def spread(L, tw, h, big=1):
    """위에서부터 줄 세운 이름표가 겹치지 않게 조금씩 밀어낸다."""
    hs = [3.6 * big * lines(q[2], tw / big) + 1.8 for q in L]; y = [q[1] for q in L]
    for _ in range(400):
        mv = 0
        for i in range(len(y) - 1):
            d = y[i] - y[i + 1] - (hs[i] + hs[i + 1]) / 2
            if d < -.01: y[i] -= d / 2; y[i + 1] += d / 2; mv = 1
        if y and y[0] + hs[0] / 2 > 1: y[0] = 1 - hs[0] / 2; mv = 1
        if y and y[-1] - hs[-1] / 2 < -h - 1: y[-1] = -h - 1 + hs[-1] / 2
        if not mv: break
    return y


def pic(arg):
    f = arg.split("|"); name, w, tw = f[0], float(f[1]), float(f[2]); lab = load("01_Documents/src/figures/labels.json")[name]; W, H = lab["size"]; h = w * H / W; side = {"<": [], ">": []}
    for q in f[3:]:
        a = re.match(r"([^<>]+)([<>])(.*)", q, re.S); key = a[1].strip(); x, y = map(float, key.split(",")) if "," in key else lab["pts"][key]; side[a[2]].append([x * w, -y * h, a[3].strip()])
    out = ["\\begin{tikzpicture}[x=1mm,y=1mm,font=\\footnotesize]", f"\\node[anchor=north west,inner sep=0] at (0,0) {{\\includegraphics[width={n(w)}mm]{{figures/{name}.jpg}}}};"]
    for s, L in side.items():
        L.sort(key=lambda q: -q[1])
        for (px, py, txt), yy in zip(L, spread(L, tw, h)):
            X = -3 if s == "<" else w + 3; out.append(f"\\draw[berry!80,line width=.35pt] ({n(X)},{n(yy)})--({n(px)},{n(py)});\\fill[berry] ({n(px)},{n(py)}) circle (.65);\\node[anchor={'east' if s == '<' else 'west'},inner sep=.6mm,text width={n(tw)}mm,align={'right' if s == '<' else 'left'}] at ({n(X)},{n(yy)}) {{{txt}}};")
    return out + ["\\end{tikzpicture}"]


# ---------- 조립 설명서: 쓰는 부품 상자와 단계 그림, 부품표
ICON = dict(plinth=("받침단", "1", "흰색"), pot=("화분 틀", "1", "빨강"), liner=("반사통", "1", "흰색"), core=("중심 기둥", "1", "흰색. 여분이 하나 더 나온다"), snow=("눈언덕", "1", "흰색"), rim=("금테", "1", "금색"), windows=("그림 창", "6", "흰색 바탕에 검은 그림"), nose=("루돌프 코", "1", "빨강"),
            power=("ON/OFF 판", "1", "빨강에 금색 글자"), keys=("MODE/EFFECT 판", "1", "빨강에 금색 글자"), usbcup=("C타입 속통", "1", "금색. 바닥 있는 쪽이 안"), usb=("C타입 앞판", "1", "빨강에 금색 글자"), knob=("스위치 손잡이", "1", "금색. 갈래가 있는 쪽이 안"), plates=("이름판", "3", "빨강에 금색 글자"), plug=("금색 구슬", "6", "금색"), gifts=("선물 상자", "6", "빨강 2, 금색 2, 흰색 2"), cap=("꼭대기 캡", "1", "금색"), star=("별 덮개 반쪽", "2", "흰색. 둘이 같은 모양"), lid=("배터리 뚜껑", "1", "흰색"),
            wing=("날개 보드", "6", "부품이 붙어서 온다"), base=("받침 보드", "1", "부품이 붙어서 온다"), holder=("18650 홀더", "1", "선 끝에 핀이 달린 것"), cell=("18650 셀", "1", "보호 회로 없는 65 mm"), bolt=("M3 × 10 렌치볼트", "9", "머리 지름 5.5 mm"), pin=("딸깍 핀", "4", "흰색. 여분이 더 나온다"), foot=("고무발", "6", "지름 8 mm. 없어도 된다"), key=("육각렌치 2.5 mm", "1", ""))
size = lambda k, w, h: (lambda s: (s[0] * min(w / s[0], h / s[1]), s[1] * min(w / s[0], h / s[1])))(load("01_Documents/src/figures/labels.json")[k]["size"])
def image(k, x, y, w, h): a, b = size(k, w, h); return f"\\node[inner sep=0] at ({n(x)},{n(y)}) {{\\includegraphics[width={n(a)}mm,height={n(b)}mm]{{figures/{k}.jpg}}}};"


def fig(arg, W=128, H=58, TW=27, BOX=8):
    """한 단계의 그림. 쓰는 부품과 개수는 글 위에, 양옆에 이름표가 붙은 그림은 \\StepPic에 넣어 오른쪽에 둔다."""
    name, parts, *labs = arg.split("|"); lab = load("01_Documents/src/figures/labels.json")[name]; out = []; x = 1.5
    for q in filter(None, parts.split(",")):
        k, _, c = q.partition("*"); a, _ = size(f"icon_{k}", 13, BOX - 2); out.append(image(f"icon_{k}", x + a / 2, BOX / 2, 13, BOX - 2)); x += a + 1
        out.append(f"\\node[anchor=west,inner sep=0,font=\\bfseries] at ({n(x)},{n(BOX / 2)}) {{{'×' + (c or '1') if k != 'key' else ''}}};"); x += 6.5 if k != "key" else .5
    if parts: out = ["\\begin{tikzpicture}[x=1mm,y=1mm]", f"\\draw[partline,line width=.6pt,rounded corners=1mm] (0,0) rectangle ({n(x)},{BOX});"] + out + ["\\end{tikzpicture}\\par"]
    out += ["\\StepPic{\\begin{tikzpicture}[x=1mm,y=1mm,font=\\small]", f"\\path[use as bounding box] (0,0) rectangle ({W},{-H});"]
    side = {"<": [], ">": []}; cut = [re.match(r"([^<>]+)([<>])(.*)", q, re.S) for q in labs]; L = any(c[2] == "<" for c in cut); R = any(c[2] == ">" for c in cut); room = TW - 3
    for _ in range(2):                                                # 이름표가 가리키는 자리를 덮으면 그림을 그만큼 좁힌다
        w, h = size(name, W - room * (L + R), H); x0 = (room if L else 0) + (W - room * (L + R) - w) / 2; hit = any(x0 + lab["pts"][c[1].strip()][0] * w < TW + 2 if c[2] == "<" else x0 + lab["pts"][c[1].strip()][0] * w > W - TW - 2 for c in cut); room += 9 * hit
    top = -(H - h) / 2 if h < H * .8 else 0; out.append(image(name, x0 + w / 2, top - h / 2, w, h))
    for c in cut: a, b = lab["pts"][c[1].strip()]; side[c[2]].append([x0 + a * w, top - b * h, c[3].strip()])
    for s, Q in side.items():
        Q.sort(key=lambda q: -q[1]); l = s == "<"; X = TW if l else W - TW
        for (px, py, txt), y in zip(Q, spread(Q, TW, H, 1.13)):
            out.append(f"\\draw[white,line width=1.3pt] ({n(X)},{n(y)})--({n(px)},{n(py)});\\draw[berry,line width=.5pt] ({n(X)},{n(y)})--({n(px)},{n(py)});\\filldraw[fill=berry,draw=white,line width=.4pt] ({n(px)},{n(py)}) circle (.85);\\node[anchor={'east' if l else 'west'},inner sep=.7mm,text width={TW - 1}mm,align={'right' if l else 'left'},fill=white,fill opacity=.82,text opacity=1,rounded corners=.6mm] at ({n(X)},{n(y)}) {{{txt}}};")
    return out + ["\\end{tikzpicture}}"]


def words(s):
    """띄어쓰기에서만 줄이 바뀌게 한다."""
    return " ".join(f"\\mbox{{{w}}}" for w in s.split())


def icons(arg, C=9, W=184, H=40):
    """부품표."""
    out = ["\\begin{tikzpicture}[x=1mm,y=1mm,font=\\footnotesize]"]; w = W / C
    for i, k in enumerate(arg.split("|")):
        x, y = (i % C + .5) * w, -(i // C) * H; nm, c, note = ICON[k]; a, b = x - w / 2 + .8 * (i % C > 0), x + w / 2 - .8 * (i % C < C - 1)
        out += [f"\\draw[partline,line width=.5pt,rounded corners=1mm] ({n(a)},{n(y)}) rectangle ({n(b)},{n(y - H + 1.6)});", image(f"icon_{k}", x, y - 9, w - 5, 14), f"\\node[anchor=north,inner sep=0,align=center,text width={n(w - 1.4)}mm] at ({n(x)},{n(y - 17)}) {{{{\\bfseries {words(nm)} × {c}}}\\\\[.3mm]\\color{{doc@gray}}{words(note)}}};"]
    return out + ["\\end{tikzpicture}"]


# ---------- 랜턴 그림과 배터리 눈금
def dark(q, x0, y0, k="dark", c="black"):
    rs = ln.rings(q[k].simplify(.06)) if not q[k].is_empty else []; return [f"\\fill[{c},even odd rule] " + " ".join(P([(x + x0, y + y0) for x, y in r]) for r in rs) + ";"] if rs else []


def lantern(_):
    out, pn = ["\\begin{tikzpicture}[x=.6mm,y=.6mm]"], ln.panels()
    for i, q in enumerate(pn[1:] + pn[:1]): x0 = i * 46.2; out += [f"\\fill[sky] ({n(x0)},0) rectangle ({n(x0 + ln.W)},{n(ln.H)});"] + dark(q, x0, 0, "bright", "moon") + dark(q, x0, 0, "dark", "black!92") + dark(q, x0, 0, "nose", "red")
    return out + ["\\end{tikzpicture}"]


def gauge(_):
    """앞에서 왼쪽부터 창문 0, 1, 2이고 창마다 LED가 두 개라 여섯 칸이다."""
    out = ["\\begin{tikzpicture}[x=.275mm,y=.275mm]"]
    for q, (pct, c) in enumerate(((100, "gg"), (55, "gg"), (30, "ga"), (5, "gr"))):
        X, Y = q * 158, 0
        for k, p in enumerate(ln.panels()[:3]):
            v = [min(1, max(0, pct / 100 * 6 - j)) for j in (2 * k, 2 * k + 1)]; v[0] = 1 if k == 0 else v[0]; x = X + k * 47.5; l, r = (f"{c}!{round(100 * a)}!dim" for a in v); a, b, e = x + ln.W * .3, x + ln.W * .7, x + ln.W
            out += [f"\\fill[{l}] ({n(x)},{n(Y)}) rectangle ({n(a)},{n(Y + ln.H)}); \\fill[{r}] ({n(b)},{n(Y)}) rectangle ({n(e)},{n(Y + ln.H)});", f"\\shade[left color={l},right color={r}] ({n(a - .1)},{n(Y)}) rectangle ({n(b + .1)},{n(Y + ln.H)});"] + dark(p, x, Y)
        out.append(f"\\node[anchor=north,font=\\footnotesize] at ({n(X + 47.5 + ln.W / 2)},{n(Y - .5)}) {{{pct}\\,\\%}};")
    return out + ["\\end{tikzpicture}"]


# ---------- 날개 그림: LED가 이어지는 순서
outline = lambda f=lambda x: x: P([(f(x), y) for x, y in list(g.HALF.simplify(.04).exterior.coords)[:-1]])
def header(f=lambda x: x, c=("star!80!black",) * 4): return [f"\\fill[{k}] ({n(f(r) - .4)},{n(g.Z0 - 6)}) rectangle ({n(f(r) + .4)},{n(g.Z0)});" for r, k in zip(g.PIN_R, c)] + [f"\\fill[black!85] ({n(f(g.RC - 5.08))},{n(g.Z0)}) rectangle ({n(f(g.RC + 5.08))},{n(g.Z0 + 2.5)});"]


def chain(_):
    """왼쪽이 앞면, 오른쪽이 뒤집어 본 뒷면."""
    out = ["\\begin{tikzpicture}[x=.50mm,y=.50mm,font=\\scriptsize]"]; E = 116
    for s, f in enumerate((lambda x: x, lambda x: E - x)):
        out.append(f"\\fill[tree!88!black] {outline(f)};"); out += header(f, ("sig", "black!70", "berry", "black!70")) if s == 0 else []; Q = [(f(x), z, k) for x, z, k in LEDS]
        out.append("\\draw[white,line width=.7pt] " + "--".join(f"({n(x)},{n(y)})" for x, y, _ in Q) + ";")
        for a, b in list(zip(Q, Q[1:]))[1::3]: d = math.dist(a[:2], b[:2]); u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); out.append(f"\\draw[white,line width=.7pt,-{{Stealth[length=1.6mm,width=1.5mm]}}] ({n(m[0])},{n(m[1])})--({n(m[0] + 1.5 * u[0])},{n(m[1] + 1.5 * u[1])});")
        out += [f"\\fill[{'star' if k == 'B' else 'star!35'}] ({n(x)},{n(y)}) circle ({2.1 if k == 'B' else 1.1});" for x, y, k in Q]; N = len(Q)
        for t, (x, y, _) in ((f"D{s * N + 1}", Q[0]), (f"D{(s + 1) * N}", Q[-1])): out.append(f"\\draw[black!60,line width=.4pt] ({n(x)},{n(y)})--({n(f(-8))},{n(y)}) node[anchor={'east' if s == 0 else 'west'},inner sep=.6mm,black] {{\\textbf{{{t}}}}};")
    r = g.PIN_R; out.insert(2, f"\\draw[sig!55,line width=1pt] ({n(r[0])},{n(g.Z0)})--({n(LEDS[0][0])},{n(LEDS[0][1])});")
    return out + [f"\\draw[sig,line width=1pt,-{{Stealth[length=2.4mm]}}] ({n(LEDS[0][0])},{n(LEDS[0][1])}) to[bend right=14] node[below=1mm,pos=.56,fill=white,inner sep=.5mm] {{같은 데이터가 비아를 타고 뒷면으로도 간다}} ({n(E - LEDS[0][0])},{n(LEDS[0][1])});", "\\node[font=\\footnotesize] at (22,-12) {앞면: 아래에서 별로}; " + f"\\node[font=\\footnotesize] at ({E - 22},-12) {{뒷면: 아래에서 별로}};",
                  f"\\draw[sig,line width=.5pt] ({n(r[0])},{n(g.Z0 - 6)})--({n(r[0])},0)--(-2,0) node[anchor=east,inner sep=.5mm] {{\\textbf{{1}} 데이터}};", f"\\node[anchor=west] at ({n(r[3] + 2)},{n(g.Z0 - 4)}) {{\\textbf{{2, 4}} GND, \\textcolor{{berry}}{{\\textbf{{3}} VLED}}}};", "\\end{tikzpicture}"]


# ---------- 출력판과 비용 표
KO = dict(pot="화분 틀", nose="루돌프 코", gift1="선물(빨강)", gift2="선물(금색)", gift3="선물(흰색)", plinth="받침단", lid="배터리 뚜껑", liner="반사통", snow="눈언덕", core="중심 기둥", rim="금테", plug="구슬", knob="스위치 손잡이", cap="꼭대기 캡", keys="MODE/EFFECT 판", usb="C타입 앞판", usb_cup="C타입 속통", starpin="딸깍 핀", power="ON/OFF 판", star="별 덮개 반쪽", tag="QR 꼬리표", **{f"plate{i}": "이름판" for i in (1, 2, 3)}, **{f"window{i}": "그림 창" for i in range(1, 7)})
mins = lambda s: sum(int(v) * k for v, k in zip((re.search(rf"(\d+){u}", s) or [0, 0] for u in "hms"), (60, 1, 1 / 60)) for v in [v[1]])
hm = lambda m: f"{int(m // 60)}시간 {round(m % 60):d}분" if m >= 60 else f"{round(m)}분"
EOL, MID = r" \\\RR", r"\TR"; keep = lambda R: [r.replace("\\RR", "\\RK", 1) if i in (0, len(R) - 2) else r for i, r in enumerate(R)]; esc = lambda s: s.replace(" x ", " × "); f1 = lambda v: f"{v:.1f}"; row = lambda *a: " & ".join(a) + EOL


def plates(k):
    out, T, W = [], 0, 0
    for name, v in sorted(load("02_Hardware/Mechanical/print/plates.json").items()):
        if not name.startswith(f"{k}/"): continue
        c = {}; [c.__setitem__(KO[p], c.get(KO[p], 0) + q) for p, q in v["parts"].items()]; T += mins(v["time"]); W += v["gram"]; out.append(row(f"\\texttt{{{name[2:].replace('_', chr(92) + '_')}}}", v["color"].replace("+", " → "), hm(mins(v["time"])), f"{v['gram']:.0f} g", ", ".join(f"{p} {q}" if q > 1 else p for p, q in c.items())))
    out[-1] += MID; return out + [row(r"\textbf{합계}", f"{len(out)}판", rf"\textbf{{{hm(T)}}}", rf"\textbf{{{W:.0f} g}}", "")]


def man(w): k = int(round(w, -3)); return f"약 {w / 1e4:.0f}만 원" if w >= 2e5 or k % 10000 == 0 else f"약 {f'{k // 10000}만 ' if k >= 10000 else ''}{k % 10000 // 1000}천 원"
def top(d, names):
    q = {p["c"]: p for p in d["parts"]}; s = [f"{nm} {q[c]['n']:,}개 {q[c]['sum']:.1f}" for nm, c in names]; rest = d["parts_sum"] - sum(q[c]["sum"] for _, c in names); return ", ".join(s) + (f", 나머지 {rest:.1f}" if rest > .05 else "")


def cost_boards(_):
    C = load("02_Hardware/Electrical/cost.json"); T, B, S = C["Tree"], C["Base"], C["ship"]; f2 = lambda v: f"{v:.2f}"; fee = lambda d: f2(d["setup"] + d["stencil"] + d["smt"] + d["feeder"] + d["confirm"] + d["more"])
    return [row("날개 PCB", "202 × 174 mm 5판, 무연 HASL, 제조 파일 확인 1.05", f2(T["pcb"])),
            row("날개 조립", f"양면 세팅 {T['setup']:.1f} + 스텐실 {T['stencil']:.1f} + 납땜 {T['joints']:,}곳 {T['smt']:.1f} + 부품 {T['types']}종 수수료 {T['feeder']:.1f} + 배치 확인, 포장 {T['confirm'] + T['more']:.1f}", fee(T)),
            row("날개 부품", top(T, (("꼬마전구", "C41413181"), ("오너먼트 LED", "C51933368"), ("커패시터", "C1525"), ("핀헤더", "C20610213"))), f2(T["parts_sum"])),
            row("받침 PCB", "99 × 86 mm 5장, 무연 HASL, 제조 파일 확인 1.05", f2(B["pcb"])),
            row("받침 조립", f"세팅 {B['setup']:.1f} + 스텐실 {B['stencil']:.1f} + 납땜 {B['joints']:,}곳 {B['smt']:.1f} + 부품 수수료 {B['feeder']:.1f}({B['types']}종 가운데 {B['paid']}종) + 배치 확인, 질소 납땜 {B['confirm'] + B['more']:.1f}", fee(B)),
            row("받침 부품", top(B, (("ESP32", "C2934560"), ("소켓", "C55218895"), ("랜턴 LED", "C5378731"))), f2(B["parts_sum"])) + MID,
            row("LED 굽기", "심사가 끝난 뒤 따로 청구", f2(T["bake"])),
            row("소계", f"견적 화면에는 날개 {T['total']:.2f}, 받침 {B['total']:.2f}", f2(C["sub"])),
            row("배송", f"UPS. 두 주문을 합쳐 2.9 kg. S.F는 {S['SF']:.0f}, FedEx는 {S['FedEx']:.0f}, DHL은 {S['DHL']:.0f}달러", f2(S["UPS"])),
            row(r"부가세 10\%", r"150달러를 넘어서 붙는다. 품목에 따라 관세 8\%가 더 붙을 수 있다", f2(C["vat"])) + MID, row(r"\textbf{합계}", "", rf"\textbf{{{C['usd']:.0f}}}")]


def cost_buy(_):
    C = load("02_Hardware/Electrical/cost.json"); out = [row(esc(b["name"]), str(b["count"]), esc(b["note"]), b["basis"], f"{b['won']:,}") for b in C["buy"] if not b.get("optional")]; out[-1] += MID
    return out + [row(r"\textbf{합계}", "", "", "", rf"\textbf{{{C['buy_won']:,}}}") + MID] + [row(b["name"], str(b["count"]), "선택. " + esc(b["note"]), b["basis"], f"({b['won']:,})") for b in C["buy"] if b.get("optional")]


def cost_total(_):
    C = load("02_Hardware/Electrical/cost.json"); return [row("보드 (배송, 부가세 포함)", "약 77만 원", man(C["boards_won"]), man(C["boards_won"] / 5)), row("별도 구매", "약 16만 원", man(C["buy_won"]), man(C["buy_won"] / 5)) + MID, row(r"\textbf{합계}", "약 93만 원", rf"\textbf{{{man(C['won'])}}}", rf"\textbf{{{man(C['won'] / 5)}}}")]


def nums(_):
    """글 속에서 쓰는 숫자."""
    C = load("02_Hardware/Electrical/cost.json"); B = C["Base"]; return [f"\\def\\{k}{{{v}}}" for k, v in dict(Songs=re.search(r"int SONGS = (\d+)", (PROJECT / "03_Software/firmware/src/songs.h").read_text(encoding="utf8"))[1], WonAll=man(C["won"]), WonOne=man(C["won"] / 5), UsdBoards=f"{C['usd']:.0f}", BaseTypes=B["types"], BaseFree=B["types"] - B["paid"], PartsAll=f"{sum(p['n'] for d in (C['Tree'], B) for p in d['parts']) // 5:,}").items()]


AUTO = dict(pic=pic, fig=fig, icons=icons, lantern=lantern, gauge=gauge, chain=chain, plates=plates, cost_boards=cost_boards, cost_buy=cost_buy, cost_total=cost_total, nums=nums)
TABLES = ("plates", "cost_boards", "cost_buy", "cost_total")


def schematic():
    """KiCad 회로도를 문서에 넣을 PDF로."""
    for b in ("Base",):
        src, dst = PROJECT / f"02_Hardware/Electrical/{b}/{b}.kicad_sch", SIM / f"schematic_{b.lower()}.pdf"
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime: subprocess.run([str(KICAD / "bin/kicad-cli.exe"), "sch", "export", "pdf", "--no-background-color", "-o", str(dst), str(src)], check=True, capture_output=True)


def build(doc, png):
    t = doc.read_text(encoding="utf8"); count = [0]
    def fill(m): count[0] += 1; R = AUTO[m[1]](m[2]); return f"%@ {m[1]}{' ' + m[2] if m[2] else ''}\n" + "\n".join(keep(R) if m[1] in TABLES else R) + "\n%@ end"
    new = re.sub(r"^%@ (?!end\b)(\w+)(?: ([^\n]*))?\n.*?^%@ end$", fill, t, flags=re.S | re.M); assert len(re.findall(r"^%@ end$", new, re.M)) == count[0] == len(re.findall(r"^%@ (?!end\b)", new, re.M)), "자동 부분의 시작과 끝이 안 맞음"
    if new != t: doc.write_text(new, encoding="utf8", newline="\n")
    with tempfile.TemporaryDirectory(prefix="christmasmtree_doc") as tmp:
        for _ in range(3):
            r = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={tmp}", doc.name], cwd=doc.parent, capture_output=True, text=True, encoding="utf8", errors="replace")
            if r.returncode: return f"{doc.name}: 실패\n{r.stdout[-1800:]}"
        log = (pathlib.Path(tmp) / (doc.stem + ".log")).read_text(encoding="utf8", errors="replace"); pdf = doc.parent.parent / f"{doc.stem}.pdf"; shutil.copy(pathlib.Path(tmp) / pdf.name, pdf)
    if png: o = pathlib.Path(png) / doc.stem; o.mkdir(parents=True, exist_ok=True); [f.unlink() for f in o.glob("p-*.png")]; subprocess.run(["pdftoppm", "-r", "100", "-png", str(pdf), str(o / "p")], capture_output=True)
    return "\n".join([f"{pdf.name}: {re.search(r'Output written on .*?[(](\d+) pages', log, re.S)[1]}쪽, 자동 부분 {count[0]}곳 {'고침' if new != t else '그대로'}"] + ["   " + l[:150] for l in re.findall(r"(?:Missing character|LaTeX Warning: Reference|Overfull \\[hv]box \((?:[3-9]|\d\d)[\d.]*pt)[^\n]*", log)])


if __name__ == "__main__":
    schematic()
    with concurrent.futures.ThreadPoolExecutor() as ex: R = list(ex.map(lambda d: build(d, sys.argv[1] if len(sys.argv) > 1 else None), DOCS))
    print("\n".join(R)); sys.exit(any(": 실패" in r for r in R))
