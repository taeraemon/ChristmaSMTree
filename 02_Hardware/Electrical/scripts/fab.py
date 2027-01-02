"""JLCPCB 주문 파일을 만든다: 02_Hardware/Electrical/<보드>/fab/에 거버 zip, BOM csv, CPL(좌표) csv. 날개는 panel.py가 만든 6장짜리 판, 받침은 낱장이다.

JLCPCB는 부품 방향을 자기네 도면(EasyEDA) 기준으로 읽으므로, 부품마다 EasyEDA 패드와 KiCad 패드를 겹쳐 보고 각도와 중심 차이를 더한다.
EasyEDA 도면은 공개 API에서 받아 scripts/easyeda.json에 패드 좌표만 저장해 둔다(한 번 받으면 인터넷이 없어도 된다).
"""
import collections, csv, itertools, json, math, pathlib, re, shutil, subprocess, sys, zipfile
import fplib
from kisch import KICAD, PROJECT, netlist

CLI = str(KICAD / "bin/kicad-cli.exe"); CACHE = pathlib.Path(__file__).with_name("easyeda.json"); DB = json.loads(CACHE.read_text(encoding="utf8")) if CACHE.exists() else {}


def easyeda(c):
    if c not in DB:
        r = subprocess.run(["curl", "-s", "-m", "40", f"https://easyeda.com/api/products/{c}/components?version=6.4.19.5"], capture_output=True, check=True).stdout; d = json.loads(r)["result"]; h = d["packageDetail"]["dataStr"]; ox, oy = float(h["head"]["x"]), float(h["head"]["y"])
        p = [(f[8], round(.254 * (float(f[2]) - ox), 3), round(.254 * (float(f[3]) - oy), 3)) for f in (s.split("~") for s in h["shape"] if s.startswith("PAD~"))]; DB[c] = dict(title=d["title"], pads=p); CACHE.write_text(json.dumps(DB, indent=0, ensure_ascii=False), encoding="utf8")
    return DB[c]


PCB = dict(Tree="Tree_panel", Base="Base")
# 패드 번호가 서로 다른 부품: KiCad 번호 -> EasyEDA 번호
def alias(fp, c, n):
    if c == "C431541" and n == "SH": return "4"
    if c in ("C2286", "C2297"): return {"1": "2", "2": "1"}[n]                   # 빨간 LED는 EasyEDA에서 1번이 +극, KiCad는 1번이 -극
    if c == "C165948": return {"SH": None}.get(n, n)
    if c == "C46061768": return str(5 - int(n))                         # 배터리 소켓은 EasyEDA에서 입구가 반대쪽이고 번호도 반대쪽부터이다
    return n


# 패드가 한 줄뿐인 부품은 거꾸로 놓아도 패드가 맞는다. 몸통이 같은 쪽인지 EasyEDA 도면을 눈으로 본 것만 여기에 적는다(반대면 alias에서 번호를 뒤집는다)
ROW = {"C20610213", "C46061768", "C55218895", "C165948"}
# 보드 구멍에 들어가는 플라스틱 핀이 있는 부품은 패드가 아니라 그 구멍에 맞춘다: 중심을 더 옮길 거리(mm)
PEG = {"C165948": -.177, "C431541": .225}


def match(fpid, c):
    """KiCad 풋프린트를 얼마나 돌리고 옮기면 EasyEDA 도면과 겹치는지: (각도, dx, dy, 남는 오차)."""
    K = collections.defaultdict(list); E = collections.defaultdict(list)
    for p in fplib.load(fpid)[0]:
        if p["n"] and p["copper"] and alias(fpid, c, p["n"]): K[alias(fpid, c, p["n"])].append((p["x"], p["y"]))
    for n, x, y in easyeda(c)["pads"]: E[n].append((x, y))
    if c == "C55218895":                                              # 소켓은 핀마다 양쪽에 패드가 있다. EasyEDA 도면의 다리가 나온 쪽만 맞춘다
        for n in K: K[n] = [min(K[n], key=lambda q: abs(q[1] - E[n][0][1]))]
    both = [n for n in K if n in E]; assert len(both) >= 2, (fpid, c, sorted(K)[:6], sorted(E)[:6]); cen = lambda L: (sum(a for a, _ in L) / len(L), sum(b for _, b in L) / len(L)); k = [cen(K[n]) for n in both]; e = [cen(E[n]) for n in both]; best = None
    row = len(both) > 2 and min(max(v) - min(v) for v in zip(*k)) < .01; assert not row or c in ROW, (c, "패드가 한 줄인 부품은 ROW에 방향을 적을 것")
    for rot in (0, 90, 180, 270):
        a = math.radians(rot); q = [(x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)) for x, y in k]; dx, dy = cen([(b[0] - a[0], b[1] - a[1]) for a, b in zip(q, e)]); err = max(math.dist((a[0] + dx, a[1] + dy), b) for a, b in zip(q, e))
        if best is None or err < best[3] - 1e-6: best = (rot, dx, dy, err)
    return best[0], best[1], best[2] + PEG.get(c, 0), best[3]


def parts(name):
    """패널에 있는 모든 부품. 트리 판에는 같은 날개가 6장이고 k번째 장의 번호는 70k씩 크다(gen_tree_pcb.py)."""
    C = netlist(name)[1]
    if name != "Tree": return C
    n = sum(r[0] == "D" for r in C); return {f"{r[0]}{int(r[1:]) + (n if r[0] != 'J' else 1) * k}": v for k in range(6) for r, v in C.items()}


def board(name):
    out = PROJECT / f"02_Hardware/Electrical/{name}/fab"; shutil.rmtree(out, ignore_errors=True); g = out / "gerber"; g.mkdir(parents=True); pcb = str(PROJECT / f"02_Hardware/Electrical/{name}/{PCB[name]}.kicad_pcb")
    subprocess.run([CLI, "pcb", "export", "gerbers", "--layers", "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts", "--subtract-soldermask", "-o", str(g), pcb], check=True, capture_output=True)
    subprocess.run([CLI, "pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", "-o", str(g) + "/", pcb], check=True, capture_output=True)
    with zipfile.ZipFile(out / f"{name}_gerber.zip", "w", zipfile.ZIP_DEFLATED) as z: [z.write(f, f.name) for f in sorted(g.iterdir())]
    n = len(list(g.iterdir())); shutil.rmtree(g)
    pos = out / "pos.csv"; subprocess.run([CLI, "pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "-o", str(pos), pcb], check=True, capture_output=True); rows = list(csv.DictReader(pos.open(encoding="utf8"))); pos.unlink()
    comps = {r: v for r, v in parts(name).items() if v[2]}; seen, fix = {}, {}
    for ref, (val, fp, c) in comps.items(): fix[ref] = seen.setdefault((fp, c), None) or seen.__setitem__((fp, c), match(fp, c)) or seen[fp, c]
    cpl = []
    for r in rows:
        ref = r["Ref"]
        if ref not in comps: continue
        rot, dx, dy, err = fix[ref]; x, y, a, top = float(r["PosX"]), float(r["PosY"]), float(r["Rot"]), r["Side"] == "top"
        # EasyEDA 도면의 원점이 KiCad 원점과 다르면 그만큼 중심을 옮긴다
        th = math.radians(rot); ox, oy = -(dx * math.cos(th) - dy * math.sin(th)), -(dx * math.sin(th) + dy * math.cos(th)); oy = -oy                      # KiCad 좌표에서 본 EasyEDA 원점 (y 위쪽)
        t = math.radians(a)
        if top: X, Y = x + ox * math.cos(t) - oy * math.sin(t), y + ox * math.sin(t) + oy * math.cos(t); A = a - rot
        else: X, Y = x + ox * math.cos(t) + oy * math.sin(t), y + ox * math.sin(t) - oy * math.cos(t); A = 180 - (a + rot)      # JLCPCB는 뒷면 각도를 뒤에서 본 반시계 방향으로 읽는다(Bouni, KiKit, KiBot 등이 모두 이렇게 바꾼다)
        cpl.append((ref, X, Y, A % 360, "Top" if top else "Bottom"))
    with (out / f"{name}_CPL.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f); w.writerow(["Designator", "Mid X", "Mid Y", "Rotation", "Layer"]); key = lambda q: (re.sub(r"\d", "", q[0]), int(re.sub(r"\D", "", q[0]))); [w.writerow([r, f"{x:.4f}mm", f"{y:.4f}mm", f"{a:.2f}", l]) for r, x, y, a, l in sorted(cpl, key=key)]
    by = collections.defaultdict(list); [by[v[2], v[1].split(":")[1]].append(r) for r, v in comps.items()]; num = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r)))
    with (out / f"{name}_BOM.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"]); [w.writerow(["/".join(dict.fromkeys(comps[r][0] for r in sorted(rs, key=num))), ",".join(sorted(rs, key=num)), fp, c]) for (c, fp), rs in sorted(by.items(), key=lambda q: num(q[1][0]))]
    print(f"== {name}: 거버와 드릴 {n}개, 부품 {len(cpl)}개, 종류 {len({c for c, *_ in by})}개"); bad = 0
    for (fp, c), (rot, dx, dy, err) in seen.items():
        flag = err > .45; bad += flag; print(f"   {c:10s} {DB[c]['title'][:26]:27s} 각도 {rot:3d}  중심 차이 {dx:5.2f},{dy:5.2f}  패드 오차 {err:.2f} mm{'  <- 확인' if flag else ''}")
    assert len(cpl) == len(comps), set(comps) - {q[0] for q in cpl}; return bad


def verify(name):
    """만든 CPL로 EasyEDA 패드를 다시 놓아 보고 KiCad 보드의 실제 패드와 겹치는지 확인한다."""
    comps = parts(name); pl = {r["Designator"]: r for r in csv.DictReader((PROJECT / f"02_Hardware/Electrical/{name}/fab/{name}_CPL.csv").open(encoding="utf8"))}; txt = subprocess.run([str(KICAD / "bin/python.exe"), "-c", f"import pcbnew,json;b=pcbnew.LoadBoard(r'{PROJECT / f'02_Hardware/Electrical/{name}/{PCB[name]}.kicad_pcb'}');mm=pcbnew.ToMM;print(json.dumps({{f.GetReference():[[p.GetNumber(),mm(p.GetPosition().x),-mm(p.GetPosition().y)] for p in f.Pads() if p.GetNumber()] for f in b.GetFootprints()}}))"], capture_output=True, text=True, check=True).stdout
    B = json.loads(txt[txt.index("{"):]); worst = 0
    for ref, r in pl.items():
        c = comps[ref][2]
        X, Y, a, top = float(r["Mid X"][:-2]), float(r["Mid Y"][:-2]), math.radians(float(r["Rotation"])), r["Layer"] == "Top"; real = collections.defaultdict(list)
        for n, x, y in B[ref]:
            if alias(None, c, n): real[alias(None, c, n)].append((x, y))
        for n, x, y in DB[c]["pads"]:
            if n not in real or (c, n) == ("C2934560", "19"): continue          # ESP32의 방열 패드는 도면에서 아홉 조각이라 건너뛴다
            # 뒷면은 뒤에서 본 그림을 좌우로 뒤집은 것
            y = -y; qx, qy = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a); px, py = X + (qx if top else -qx), Y + qy; d = min(math.dist((px, py), q) for q in real[n])
            if d > worst: worst = d; w = (ref, n)
    print(f"   {name}: CPL대로 놓은 패드와 보드 패드의 최대 차이 {worst:.2f} mm ({w[0]}.{w[1]})"); return worst > .6


if __name__ == "__main__":
    bad = [board(n) for n in ("Tree", "Base")]; bad += [verify(n) for n in ("Tree", "Base")]; sys.exit(any(bad))
