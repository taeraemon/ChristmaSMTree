"""KiCad 회로도를 쓰는 작은 도우미. KiCad 라이브러리 심볼을 읽어 회로도 안에 넣는다."""
import copy, os, pathlib, re, subprocess, tempfile, uuid
import xml.etree.ElementTree as ET

KICAD = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Programs/KiCad/10.0"
SYMS = KICAD / "share/kicad/symbols"
PROJECT = pathlib.Path(__file__).resolve().parents[3]
VERSION, GENV = "20250610", "10.0"
TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', re.S)


def parse(t):
    st = [[]]
    for m in TOK.finditer(t):
        k = m.group()
        if k == "(": st.append([])
        elif k == ")":
            x = st.pop(); st[-1].append(x)
        else: st[-1].append(k)
    return st[0][0]


def dump(x): return x if isinstance(x, str) else "(" + " ".join(map(dump, x)) + ")"
def get(x, k): return [y for y in x if isinstance(y, list) and y[0] == k]
def num(v): return ("%.4f" % v).rstrip("0").rstrip(".") or "0"


def pins(s):
    out = []
    for u in get(s, "symbol"):
        for p in get(u, "pin"):
            a = get(p, "at")[0]
            out.append((get(p, "number")[0][1].strip('"'), float(a[1]), float(a[2])))
    return out


_files = {}
def load(lib, name):
    path = PROJECT / "02_Hardware/Electrical/ChristmaSMTree.kicad_sym" if lib == "ChristmaSMTree" else SYMS / f"{lib}.kicad_sym"
    if path not in _files: _files[path] = parse(path.read_text(encoding="utf8"))
    s = copy.deepcopy(next(s for s in get(_files[path], "symbol") if s[1] == f'"{name}"'))
    e = get(s, "extends")
    if e:
        bn = e[0][1].strip('"'); b = load(lib, bn)
        own = {p[1]: p for p in get(s, "property")}
        b = [own.pop(x[1]) if isinstance(x, list) and x[0] == "property" and x[1] in own else x for x in b]
        i = max(k for k, x in enumerate(b) if isinstance(x, list) and x[0] == "property") + 1
        b[i:i] = list(own.values())
        for u in get(b, "symbol"): u[1] = u[1].replace(bn, name)
        b[1] = f'"{name}"'; s = b
    return s


def netlist(board):
    out = pathlib.Path(tempfile.mkdtemp()) / "n.xml"
    subprocess.run([str(KICAD / "bin/kicad-cli.exe"), "sch", "export", "netlist", "--format", "kicadxml", "-o", str(out), str(PROJECT / f"02_Hardware/Electrical/{board}/{board}.kicad_sch")], check=True, capture_output=True)
    root = ET.parse(out).getroot(); out.unlink(); out.parent.rmdir()
    nets = {n.get("name"): {f'{x.get("ref")}.{x.get("pin")}' for x in n} for n in root.find("nets")}
    comps = {c.get("ref"): (c.findtext("value"), c.findtext("footprint") or "", next((f.text for f in c.iter("field") if f.get("name") == "LCSC"), None)) for c in root.find("components")}
    return nets, comps


class Sheet:
    def __init__(self, name, paper, comment):
        self.name, self.paper, self.comment = name, paper, comment
        self.items, self.libs, self.pin, self.n = [], {}, {}, 0
        self.ns = uuid.uuid5(uuid.NAMESPACE_DNS, "christmasmtree." + name)
        self.root = self.uid(); self.cnt = {}

    def uid(self):
        self.n += 1; return str(uuid.uuid5(self.ns, str(self.n)))

    def add(self, s): self.items.append(s)

    @staticmethod
    def grid(*v):
        for a in v: assert abs(a / 1.27 - round(a / 1.27)) < 1e-3, ("off grid", v)

    def wire(self, *pts):
        pts = [(round(a, 4), round(b, 4)) for a, b in pts]
        for (a, b), (c, d) in zip(pts, pts[1:]):
            self.grid(a, b, c, d); assert (a == c) != (b == d), pts
            self.add(f'(wire (pts (xy {num(a)} {num(b)}) (xy {num(c)} {num(d)})) (stroke (width 0) (type default)) (uuid "{self.uid()}"))')

    def junction(self, x, y): self.add(f'(junction (at {num(x)} {num(y)}) (diameter 0) (color 0 0 0 0) (uuid "{self.uid()}"))')
    def nc(self, p): self.add(f'(no_connect (at {num(p[0])} {num(p[1])}) (uuid "{self.uid()}"))')

    def label(self, t, x, y, r=0):
        self.grid(x, y)
        j = {0: "left bottom", 90: "left bottom", 180: "right bottom", 270: "right bottom"}[r]
        self.add(f'(label "{t}" (at {num(x)} {num(y)} {r}) (effects (font (size 1.27 1.27)) (justify {j})) (uuid "{self.uid()}"))')

    def stub(self, p, t, dx):
        """핀 p에서 옆으로 dx만큼 선을 빼고 이름표를 단다."""
        self.wire(p, (p[0] + dx, p[1])); self.label(t, p[0] + dx, p[1], 0 if dx > 0 else 180)

    def text(self, t, x, y, size=1.5, bold=False):
        self.add(f'(text "{t}" (exclude_from_sim no) (at {x} {y} 0) (effects (font (size {size} {size}){" (bold yes)" if bold else ""}) (justify left bottom)) (uuid "{self.uid()}"))')

    def box(self, x1, y1, x2, y2, title):
        self.add(f'(rectangle (start {x1} {y1}) (end {x2} {y2}) (stroke (width 0.2) (type dash)) (fill (type none)) (uuid "{self.uid()}"))')
        self.text(title, x1 + 2.54, y1 + 5.08, 2, True)

    def place(self, sym, ref, val, x, y, r=0, fp="", lcsc="", mpn="", refat=(0, -5.08), valat=(0, 5.08), just=None, size=1.27, bom=True, hideval=False):
        self.grid(x, y)
        if sym not in self.libs:
            s = load(*sym.split(":")); s[1] = f'"{sym}"'; self.libs[sym] = s; self.pin[sym] = pins(s)
        power = sym.startswith("power:"); tr = (360 - r) % 180
        def prop(k, v, a, b, rr=0, hide=False, j=None, sz=1.27):
            return (f'(property "{k}" "{v}" (at {num(a)} {num(b)} {rr}){" (hide yes)" if hide else ""} (effects (font (size {sz} {sz}))' + (f" (justify {j})" if j else "") + "))")
        P = [prop("Reference", ref, x + refat[0], y + refat[1], tr, power, just, size), prop("Value", val, x + valat[0], y + valat[1], tr, hideval, just, size),
             prop("Footprint", fp, x, y, 0, True), prop("Datasheet", "", x, y, 0, True), prop("Description", "", x, y, 0, True)]
        if lcsc: P.append(prop("LCSC", lcsc, x, y, 0, True))
        if mpn: P.append(prop("MPN", mpn, x, y, 0, True))
        pp = " ".join(f'(pin "{n}" (uuid "{self.uid()}"))' for n in dict.fromkeys(p[0] for p in self.pin[sym]))
        self.add(f'(symbol (lib_id "{sym}") (at {num(x)} {num(y)} {r}) (unit 1) (exclude_from_sim no) (in_bom {"yes" if bom else "no"}) (on_board yes) (dnp no) '
                 f'(uuid "{self.uid()}") {" ".join(P)} {pp} (instances (project "{self.name}" (path "/{self.root}" (reference "{ref}") (unit 1)))))')
        out = {}
        for n, a, b in self.pin[sym]:
            for _ in range(r // 90): a, b = -b, a
            out[n] = (round(x + a, 4), round(y - b, 4))
        return out

    def auto(self, k):
        self.cnt[k] = self.cnt.get(k, 0) + 1; return self.cnt[k]

    def pwr(self, net, p, r=0):
        """전원 기호. KiCad는 Value를 네트 이름으로 쓴다."""
        gnd = net.startswith("GND"); base = "GND" if gnd else net if net in ("VBUS", "+3V3") else "VCC"
        dy = 3.81 if gnd != (r == 180) else -3.81
        self.place("power:" + base, f"#PWR{self.auto('p'):03d}", net, p[0], p[1], r, valat=(-5.08, 0) if r == 270 else (0, dy))

    def flag(self, p): self.place("power:PWR_FLAG", f"#FLG{self.auto('f'):02d}", "PWR_FLAG", p[0], p[1], valat=(0, -3.81))

    def v2(self, sym, ref, val, x, y, top, bot, r=0, ends=("1", "2"), **kw):
        """세로로 놓은 2핀 부품. top/bot이 전원 이름이면 전원 기호, '='로 시작하면 이름표."""
        kw = {**dict(refat=(2.54, -1.27), valat=(2.54, 1.27), just="left"), **kw}
        p = self.place(sym, ref, val, x, y, r, **kw)
        for q, net, d in ((p[ends[0]], top, -1), (p[ends[1]], bot, 1)):
            if net.startswith("="):
                self.wire(q, (q[0], q[1] + d * 2.54), (q[0] + 2.54, q[1] + d * 2.54)); self.label(net[1:], q[0] + 2.54, q[1] + d * 2.54)
            else: self.pwr(net, q, 180 if net.startswith("GND") != (d > 0) else 0)
        return p

    def write(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        s = (f'(kicad_sch (version {VERSION}) (generator "eeschema") (generator_version "{GENV}") (uuid "{self.root}") (paper "{self.paper}")\n'
             f'(title_block (title "ChristmaSMTree {self.name}") (date "2026-12-03") (comment 1 "{self.comment}"))\n(lib_symbols\n'
             + "\n".join(dump(v) for v in self.libs.values()) + "\n)\n" + "\n".join(self.items)
             + '\n(sheet_instances (path "/" (page "1")))\n(embedded_fonts no)\n)\n')
        (folder / f"{self.name}.kicad_sch").write_text(s, encoding="utf8", newline="\n")
        pro = folder / f"{self.name}.kicad_pro"
        if not pro.exists(): pro.write_text('{\n  "meta": {"filename": "%s", "version": 3}\n}\n' % pro.name, encoding="utf8")
        uri = "${KIPRJMOD}/../ChristmaSMTree"
        (folder / "fp-lib-table").write_text(f'(fp_lib_table\n  (version 7)\n  (lib (name "ChristmaSMTree")(type "KiCad")(uri "{uri}.pretty")(options "")(descr ""))\n)\n', newline="\n")
        (folder / "sym-lib-table").write_text(f'(sym_lib_table\n  (version 7)\n  (lib (name "ChristmaSMTree")(type "KiCad")(uri "{uri}.kicad_sym")(options "")(descr ""))\n)\n', newline="\n")
