"""문서 docs/ChristmaSMTree.tex의 자동 부분을 지금 파일에 맞게 고치고 PDF를 만든다. 문서는 그 tex 하나뿐이고, 글은 거기서 바로 고친다.

자동 부분은 tex 안에서 '%@ 종류 인자' 줄과 '%@ end' 줄 사이이다. 그 사이는 손으로 고쳐도 다시 쓰인다. 종류는 아래 AUTO에 있다.
사진의 이름표는 '%@ pic 사진|폭 mm|글자 폭 mm|열쇠>오른쪽 글|열쇠<왼쪽 글|...' 이고, 열쇠는 sim/labels.json의 자리 이름이거나 사진 속 자리 'x,y'(0~1)이다.
LaTeX 찌꺼기는 임시 폴더에만 생긴다. python tools/doc.py [쪽 그림을 둘 폴더]
"""
import json, math, pathlib, re, shutil, subprocess, sys, tempfile
import geometry as g, lantern as ln
from kisch import KICAD, PROJECT

DOC, SIM = PROJECT / "docs/ChristmaSMTree.tex", PROJECT / "sim"; load = lambda f: json.loads((PROJECT / f).read_text(encoding="utf8"))
n = lambda v: ("%.2f" % v).rstrip("0").rstrip(".") if abs(v) > 5e-3 else "0"; P = lambda q: "--".join(f"({n(x)},{n(y)})" for x, y in q) + "--cycle"; LEDS = g.leds()


# ---------- 이름표가 붙은 사진
def lines(s, tw): v = re.sub(r"\\[a-zA-Z]+|[{}$]", "", s); k = sum(1.0 if ord(c) > 0x2000 else .52 for c in v) * 2.95; return max(1, -(-k // (tw - 1)))


def pic(arg):
    f = arg.split("|"); name, w, tw = f[0], float(f[1]), float(f[2]); lab = load("sim/labels.json")[name]; W, H = lab["size"]; h = w * H / W; side = {"<": [], ">": []}
    for q in f[3:]:
        a = re.match(r"([^<>]+)([<>])(.*)", q, re.S); key = a[1].strip(); x, y = map(float, key.split(",")) if "," in key else lab["pts"][key]; side[a[2]].append([x * w, -y * h, a[3].strip()])
    out = ["\\begin{tikzpicture}[x=1mm,y=1mm,font=\\footnotesize]", f"\\node[anchor=north west,inner sep=0] at (0,0) {{\\includegraphics[width={n(w)}mm]{{../sim/{name}.jpg}}}};"]
    for s, L in side.items():
        L.sort(key=lambda q: -q[1]); hs = [3.6 * lines(q[2], tw) + 1.8 for q in L]; y = [q[1] for q in L]
        for _ in range(400):                                          # 겹치지 않게 조금씩 밀어낸다
            mv = 0
            for i in range(len(y) - 1):
                d = y[i] - y[i + 1] - (hs[i] + hs[i + 1]) / 2
                if d < -.01: y[i] -= d / 2; y[i + 1] += d / 2; mv = 1
            if y and y[0] + hs[0] / 2 > 1: y[0] = 1 - hs[0] / 2; mv = 1
            if y and y[-1] - hs[-1] / 2 < -h - 1: y[-1] = -h - 1 + hs[-1] / 2
            if not mv: break
        for (px, py, txt), yy in zip(L, y):
            X = -3 if s == "<" else w + 3; out.append(f"\\draw[berry!80,line width=.35pt] ({n(X)},{n(yy)})--({n(px)},{n(py)});\\fill[berry] ({n(px)},{n(py)}) circle (.65);\\node[anchor={'east' if s == '<' else 'west'},inner sep=.6mm,text width={n(tw)}mm,align={'right' if s == '<' else 'left'}] at ({n(X)},{n(yy)}) {{{txt}}};")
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
    out = ["\\begin{tikzpicture}[x=.47mm,y=.47mm]"]
    for q, (pct, c) in enumerate(((100, "gg"), (55, "gg"), (30, "ga"), (5, "gr"))):
        X, Y = (q % 2) * 172, -(q // 2) * 46
        for k, p in enumerate(ln.panels()[:3]):
            v = [min(1, max(0, pct / 100 * 6 - j)) for j in (2 * k, 2 * k + 1)]; v[0] = 1 if k == 0 else v[0]; x = X + k * 47.5; l, r = (f"{c}!{round(100 * a)}!dim" for a in v); a, b, e = x + ln.W * .3, x + ln.W * .7, x + ln.W
            out += [f"\\fill[{l}] ({n(x)},{n(Y)}) rectangle ({n(a)},{n(Y + ln.H)}); \\fill[{r}] ({n(b)},{n(Y)}) rectangle ({n(e)},{n(Y + ln.H)});", f"\\shade[left color={l},right color={r}] ({n(a - .1)},{n(Y)}) rectangle ({n(b + .1)},{n(Y + ln.H)});"] + dark(p, x, Y)
        out.append(f"\\node[anchor=north,font=\\small\\bfseries] at ({n(X + 47.5 + ln.W / 2)},{n(Y - .5)}) {{{pct}\\,\\%}};")
    return out + ["\\end{tikzpicture}"]


# ---------- 날개 그림: 덮개 크기, LED가 이어지는 순서
outline = lambda f=lambda x: x: P([(f(x), y) for x, y in list(g.HALF.simplify(.04).exterior.coords)[:-1]])
def header(f=lambda x: x, c=("star!80!black",) * 4): return [f"\\fill[{k}] ({n(f(r) - .4)},{n(g.Z0 - 6)}) rectangle ({n(f(r) + .4)},{n(g.Z0)});" for r, k in zip(g.PIN_R, c)] + [f"\\fill[black!85] ({n(f(g.RC - 5.08))},{n(g.Z0)}) rectangle ({n(f(g.RC + 5.08))},{n(g.Z0 + 2.5)});"]


def caps(_):
    cap = iter(g.caps(LEDS)); b = g.HALF.bounds; out = ["\\begin{tikzpicture}[x=.62mm,y=.62mm,font=\\footnotesize]", f"\\fill[tree!85] {outline()};"] + [f"\\filldraw[fill=white,draw=black!25,line width=.1pt] {P(list(s.simplify(.04).exterior.coords)[:-1])};" for s in g.snow() + [g.star_silk()]] + header()
    for x, z, k in LEDS:
        if k != "B": out.append(f"\\filldraw[fill=star!45,draw=black!70,line width=.15pt] ({n(x - 1)},{n(z - 1)}) rectangle ({n(x + 1)},{n(z + 1)});"); continue
        i = next(cap); c = ("berry", "star", "blue!70!black")[i]; out.append(f"\\filldraw[fill={c},fill opacity=.9,draw={c}!60!black,line width=.2pt] ({n(x)},{n(z)}) circle ({n(g.CAP_D[i] / 2)});\\node[font=\\tiny\\bfseries,white,inner sep=0] at ({n(x)},{n(z)}) {{{i + 1}}};")
    return out + [f"\\draw[{{Stealth}}-{{Stealth}},gray] ({n(b[0])},0)--({n(b[2])},0) node[midway,below,black]{{{b[2] - b[0]:.1f} mm}};", f"\\draw[{{Stealth}}-{{Stealth}},gray] (50,{n(b[1])})--(50,{n(b[3])}) node[midway,right,black]{{{b[3] - b[1]:.1f} mm}};", "\\end{tikzpicture}"]


def chain(_):
    """왼쪽이 앞면, 오른쪽이 뒤집어 본 뒷면."""
    out = ["\\begin{tikzpicture}[x=.60mm,y=.60mm,font=\\scriptsize]"]; E = 116
    for s, f in enumerate((lambda x: x, lambda x: E - x)):
        out.append(f"\\fill[tree!88!black] {outline(f)};"); out += header(f, ("sig", "black!70", "berry", "black!70")) if s == 0 else []; Q = [(f(x), z, k) for x, z, k in LEDS]
        out.append("\\draw[white,line width=.7pt] " + "--".join(f"({n(x)},{n(y)})" for x, y, _ in Q) + ";")
        for a, b in list(zip(Q, Q[1:]))[1::3]: d = math.dist(a[:2], b[:2]); u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d); m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); out.append(f"\\draw[white,line width=.7pt,-{{Stealth[length=1.6mm,width=1.5mm]}}] ({n(m[0])},{n(m[1])})--({n(m[0] + 1.5 * u[0])},{n(m[1] + 1.5 * u[1])});")
        out += [f"\\fill[{'star' if k == 'B' else 'star!35'}] ({n(x)},{n(y)}) circle ({2.1 if k == 'B' else 1.1});" for x, y, k in Q]; N = len(Q)
        for t, (x, y, _) in ((f"D{s * N + 1}", Q[0]), (f"D{(s + 1) * N}", Q[-1])): out.append(f"\\draw[black!60,line width=.4pt] ({n(x)},{n(y)})--({n(f(-8))},{n(y)}) node[anchor={'east' if s == 0 else 'west'},inner sep=.6mm,black] {{\\textbf{{{t}}}}};")
    r = g.PIN_R; out.insert(2, f"\\draw[sig!55,line width=1pt] ({n(r[0])},{n(g.Z0)})--({n(LEDS[0][0])},{n(LEDS[0][1])});")
    return out + [f"\\draw[sig,line width=1pt,-{{Stealth[length=2.4mm]}}] ({n(LEDS[0][0])},{n(LEDS[0][1])}) to[bend right=14] node[below=1mm,pos=.56,fill=white,inner sep=.5mm] {{같은 데이터가 구멍(비아)을 지나 뒷면으로도 간다}} ({n(E - LEDS[0][0])},{n(LEDS[0][1])});", "\\node[font=\\small\\bfseries] at (22,-12) {앞면: 아래에서 별로}; " + f"\\node[font=\\small\\bfseries] at ({E - 22},-12) {{뒷면: 아래에서 별로}};",
                  f"\\draw[sig,line width=.5pt] ({n(r[0])},{n(g.Z0 - 6)})--({n(r[0])},0)--(-2,0) node[anchor=east,inner sep=.5mm] {{\\textbf{{1}} 데이터}};", f"\\node[anchor=west] at ({n(r[3] + 2)},{n(g.Z0 - 4)}) {{\\textbf{{2, 4}} GND, \\textcolor{{berry}}{{\\textbf{{3}} VLED}}}};", "\\end{tikzpicture}"]


# ---------- 출력판과 비용 표
KO = dict(pot="화분 틀", nose="루돌프 코", gift1="선물(빨강)", gift2="선물(금색)", gift3="선물(흰색)", plinth="받침단", lid="배터리 뚜껑", liner="반사통", snow="눈언덕", core="중심 기둥", ornament1="덮개 1", ornament2="덮개 2", ornament3="덮개 3", rim="금테", plug="구슬", clamp="누름쇠", button="버튼", switch="스위치 손잡이", neck_ring="별 고리", tag="QR 꼬리표", **{f"plate{i}": "이름판" for i in (1, 2, 3)}, **{f"window{i}": "그림 창" for i in range(1, 7)})
mins = lambda s: sum(int(v) * k for v, k in zip((re.search(rf"(\d+){u}", s) or [0, 0] for u in "hms"), (60, 1, 1 / 60)) for v in [v[1]])
hm = lambda m: f"{int(m // 60)}시간 {round(m % 60):d}분" if m >= 60 else f"{round(m)}분"
EOL, MID = r" \\", r" \midrule"; esc = lambda s: s.replace(" x ", " × "); f1 = lambda v: f"{v:.1f}"; row = lambda *a: " & ".join(a) + EOL


def plates(k):
    out, T, W = [], 0, 0
    for name, v in sorted(load("hw/Print/plates.json").items()):
        if not name.startswith(f"{k}/"): continue
        c = {}; [c.__setitem__(KO[p], c.get(KO[p], 0) + q) for p, q in v["parts"].items()]; T += mins(v["time"]); W += v["gram"]; out.append(row(f"\\texttt{{{name[2:].replace('_', chr(92) + '_')}}}", v["color"].replace("+", " → "), hm(mins(v["time"])), f"{v['gram']:.0f} g", ", ".join(f"{p} {q}" if q > 1 else p for p, q in c.items())))
    out[-1] += MID; return out + [row(r"\textbf{합계}", f"{len(out)}판", rf"\textbf{{{hm(T)}}}", rf"\textbf{{{W:.0f} g}}", "")]


def man(w): k = int(round(w, -3)); return f"약 {w / 1e4:.0f}만 원" if w >= 2e5 or k % 10000 == 0 else f"약 {f'{k // 10000}만 ' if k >= 10000 else ''}{k % 10000 // 1000}천 원"
def top(d, names):
    q = {p["c"]: p for p in d["parts"]}; s = [f"{nm} {q[c]['n']:,}개 {q[c]['sum']:.1f}" for nm, c in names]; rest = d["parts_sum"] - sum(q[c]["sum"] for _, c in names); return ", ".join(s) + (f", 나머지 {rest:.1f}" if rest > .05 else "")


def cost_boards(_):
    C = load("hw/cost.json"); T, B, S = C["Tree"], C["Base"], C["ship"]; f2 = lambda v: f"{v:.2f}"; fee = lambda d: f2(d["setup"] + d["stencil"] + d["smt"] + d["feeder"] + d["confirm"] + d["more"])
    return [row("날개 PCB", "202 × 174 mm 5판, 무연 HASL, 제조 파일 확인 1.05", f2(T["pcb"])),
            row("날개 조립", f"양면 세팅 {T['setup']:.1f} + 스텐실 {T['stencil']:.1f} + 납땜 {T['joints']:,}곳 {T['smt']:.1f} + 부품 {T['types']}종 걸기 {T['feeder']:.1f} + 배치 확인과 포장 {T['confirm'] + T['more']:.1f}", fee(T)),
            row("날개 부품", top(T, (("꼬마전구", "C41413181"), ("오너먼트 LED", "C51933368"), ("커패시터", "C1525"), ("핀헤더", "C20610213"))), f2(T["parts_sum"])),
            row("받침 PCB", "99 × 86 mm 5장, 무연 HASL, 제조 파일 확인 1.05", f2(B["pcb"])),
            row("받침 조립", f"세팅 {B['setup']:.1f} + 스텐실 {B['stencil']:.1f} + 납땜 {B['joints']:,}곳 {B['smt']:.1f} + 부품 걸기 {B['feeder']:.1f}({B['types']}종 가운데 {B['paid']}종만 유료) + 배치 확인과 질소 납땜 {B['confirm'] + B['more']:.1f}", fee(B)),
            row("받침 부품", top(B, (("ESP32", "C2934560"), ("소켓", "C55218895"), ("랜턴 LED", "C5378731"))), f2(B["parts_sum"])) + MID,
            row("LED 굽기", "습기에 약한 날개 LED를 말려서 붙인다. 주문 심사 뒤에 따로 낸다", f2(T["bake"])),
            row("소계", f"견적 화면에 나오는 값은 날개 {T['total']:.2f}, 받침 {B['total']:.2f}", f2(C["sub"])),
            row("배송", f"UPS(3–5일)로 둘을 한 상자에, 2.9 kg. S.F는 {S['SF']:.0f}, FedEx는 {S['FedEx']:.0f}, DHL은 {S['DHL']:.0f}달러", f2(S["UPS"])),
            row(r"부가세 10\%", r"150달러가 넘어서 낸다. 통관 때 품목에 따라 관세 8\%가 더 붙을 수 있다", f2(C["vat"])) + MID, row(r"\textbf{합계}", "", rf"\textbf{{{C['usd']:.0f}}}")]


def cost_buy(_):
    C = load("hw/cost.json"); out = [row(esc(b["name"]), str(b["count"]), esc(b["note"]), b["basis"], f"{b['won']:,}") for b in C["buy"] if not b.get("optional")]; out[-1] += MID
    return out + [row(r"\textbf{합계}", "", "", "", rf"\textbf{{{C['buy_won']:,}}}") + MID] + [row(b["name"], str(b["count"]), "안 사도 된다. " + esc(b["note"]), b["basis"], f"({b['won']:,})") for b in C["buy"] if b.get("optional")]


def cost_total(_):
    C = load("hw/cost.json"); return [row("보드 (배송과 부가세까지)", "약 77만 원", man(C["boards_won"]), man(C["boards_won"] / 5)), row("따로 살 것", "약 16만 원", man(C["buy_won"]), man(C["buy_won"] / 5)) + MID, row(r"\textbf{모두}", "약 93만 원", rf"\textbf{{{man(C['won'])}}}", rf"\textbf{{{man(C['won'] / 5)}}}")]


def nums(_):
    """글 속에서 쓰는 숫자."""
    C = load("hw/cost.json"); B = C["Base"]; return [f"\\def\\{k}{{{v}}}" for k, v in dict(WonAll=man(C["won"]), WonOne=man(C["won"] / 5), UsdBoards=f"{C['usd']:.0f}", BaseTypes=B["types"], BaseFree=B["types"] - B["paid"], PartsAll=f"{sum(p['n'] for d in (C['Tree'], B) for p in d['parts']) // 5:,}").items()]


AUTO = dict(pic=pic, lantern=lantern, gauge=gauge, caps=caps, chain=chain, plates=plates, cost_boards=cost_boards, cost_buy=cost_buy, cost_total=cost_total, nums=nums)


def schematic():
    """KiCad 회로도를 문서에 넣을 PDF로."""
    for b in ("Base",):
        src, dst = PROJECT / f"hw/{b}/{b}.kicad_sch", SIM / f"schematic_{b.lower()}.pdf"
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime: subprocess.run([str(KICAD / "bin/kicad-cli.exe"), "sch", "export", "pdf", "--no-background-color", "-o", str(dst), str(src)], check=True, capture_output=True)


if __name__ == "__main__":
    t = DOC.read_text(encoding="utf8"); count = [0]
    def fill(m): count[0] += 1; return f"%@ {m[1]}{' ' + m[2] if m[2] else ''}\n" + "\n".join(AUTO[m[1]](m[2])) + "\n%@ end"
    new = re.sub(r"^%@ (?!end\b)(\w+)(?: ([^\n]*))?\n.*?^%@ end$", fill, t, flags=re.S | re.M); assert len(re.findall(r"^%@ end$", new, re.M)) == count[0] == len(re.findall(r"^%@ (?!end\b)", new, re.M)), "자동 부분의 시작과 끝이 안 맞음"
    if new != t: DOC.write_text(new, encoding="utf8", newline="\n")
    schematic(); print(f"자동 부분 {count[0]}곳 {'고침' if new != t else '그대로'}")
    with tempfile.TemporaryDirectory(prefix="christmasmtree_doc") as tmp:
        for _ in range(3):
            r = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={tmp}", DOC.name], cwd=DOC.parent, capture_output=True, text=True, encoding="utf8", errors="replace")
            if r.returncode: sys.exit(r.stdout[-1800:])
        log = (pathlib.Path(tmp) / (DOC.stem + ".log")).read_text(encoding="utf8", errors="replace"); pdf = DOC.with_suffix(".pdf"); shutil.copy(pathlib.Path(tmp) / pdf.name, pdf)
    for l in re.findall(r"(?:Missing character|LaTeX Warning: Reference|Overfull \\hbox \((?:[3-9]|\d\d)[\d.]*pt)[^\n]*", log): print("  ", l[:150])
    print(f"{pdf.name}: {re.search(r'Output written on .*?[(](\d+) pages', log, re.S)[1]}쪽")
    if len(sys.argv) > 1: o = pathlib.Path(sys.argv[1]); o.mkdir(parents=True, exist_ok=True); [f.unlink() for f in o.glob("p-*.png")]; subprocess.run(["pdftoppm", "-r", "100", "-png", str(pdf), str(o / "p")], capture_output=True)
