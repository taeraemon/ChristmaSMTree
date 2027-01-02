"""출력할 부품을 개수대로 판 위에 늘어놓아 3mf를 만들고, Bambu Studio로 슬라이스해 시간과 무게를 잰다.

hw/Print/plates는 1세트, hw/Print/plates_5sets는 5세트를 한꺼번에 찍는 판, hw/Print/plates_upgrade는 v1.0으로 만든 트리를 지금 모양으로 바꿀 때 찍는 판이다. Bambu Studio에서 3mf를 열고 필라멘트 색만 맞춘 뒤 출력하면 된다.
두 색 판에는 색을 바꾸는 높이가 들어 있다. 프린터는 P1S(0.4 노즐), 품질은 0.16 mm, PLA Basic, 베드는 Textured PEI 기준이다. 결과는 plates.json에도 적는다.
python tools/plates.py [1, 5, 0(바꿔 끼우는 판)] [판 이름 ...]
"""
import io, json, pathlib, re, shutil, subprocess, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, trimesh
import slice_test as S

WALLS = dict(compatible_printers=["Bambu Lab P1S 0.4 nozzle"], wall_loops="3")          # 중심 기둥이 튼튼하게 벽을 세 겹으로
S.save("process", "0.16mm Optimal @BBL X1C", **WALLS); TREE = S.TMP / "tree.json"; shutil.copy(S.P, S.TMP / "plain.json"); S.save("process", "0.16mm Optimal @BBL X1C", **WALLS, enable_support="1", support_type="tree(auto)", support_on_build_plate_only="1"); shutil.move(S.P, TREE); shutil.move(S.TMP / "plain.json", S.P)          # 별 덮개만 속에 나무 모양 서포트

OUT = {1: S.ROOT / "hw/Print/plates", 5: S.ROOT / "hw/Print/plates_5sets", 0: S.ROOT / "hw/Print/plates_upgrade"}; BED, GAP = 250.0, 3.0; RGB = {"빨강": "#C8102E", "흰색": "#FFFFFF", "금색": "#D9A441", "검정": "#000000"}
# 이름: (필라멘트들, 색을 바꾸는 높이, 1세트에 드는 {부품: 개수}, 여분 {부품: 개수}, 서포트)
PLATES = {
    "1_red": (["빨강"], None, dict(pot=1, nose=1, gift1=2), {}, False),
    "2_white": (["흰색"], None, dict(plinth=1, snow=1, liner=1, lid=1, core=1, gift3=2), dict(core=1), False),
    "3_gold": (["금색"], None, dict(rim=1, plug=6, knob=1, cap=1, gift2=2, usb_cup=1), dict(plug=1, knob=1, cap=1), False),          # 작은 것은 잃어버릴 것을 생각해 하나씩 더
    "4_windows": (["흰색", "검정"], .52, dict(window1=1, window2=1, window3=1, window4=1, window5=1, window6=1, tag=1), {}, False),
    "5_nameplates": (["빨강", "금색"], .84, dict(plate1=1, plate2=1, plate3=1, keys=1, power=1, usb=1), {}, False),
    "6_star": (["흰색"], None, dict(star=2, starpin=4), dict(starpin=2), True),
}
UPGRADE = {**PLATES, "1_red": (["빨강"], None, dict(gift1=2), {}, False), "2_white": (["흰색"], None, dict(snow=1, gift3=2), {}, False)}; del UPGRADE["4_windows"]          # 화분, 받침단, 창문, 반사통, 중심 기둥은 그대로 쓴다


def pack(items, depth=BED - 10):
    """큰 것부터 줄을 채워 놓는다(선반 채우기). 프린터 왼쪽 앞 모서리의 금지 자리를 피해 뒤에서부터 놓는다."""
    items = sorted(items, key=lambda m: -m.extents[1]); rows, cur, w = [], [], 0
    for m in items:
        if cur and w + m.extents[0] > BED - 10: rows.append(cur); cur, w = [], 0
        cur.append(m); w += m.extents[0] + GAP
    rows.append(cur); H = sum(max(m.extents[1] for m in r) + GAP for r in rows) - GAP; y = 128 + H / 2; out = []
    if H > depth: return None
    for r in rows:
        h = max(m.extents[1] for m in r); x = 128 - (sum(m.extents[0] + GAP for m in r) - GAP) / 2
        for m in r: m = m.copy(); m.apply_translation([x - m.bounds[0][0], y - h / 2 - (m.bounds[0][1] + m.bounds[1][1]) / 2, -m.bounds[0][2]]); out.append(m); x += m.extents[0] + GAP
        y -= h + GAP
    return None if any(m.bounds[0][0] < 20 and m.bounds[0][1] < 30 for m in out) else out          # 왼쪽 앞 모서리(18 x 28 mm)에는 놓을 수 없다


def split(parts, depth=BED - 10):
    """부품을 판마다 나눈다. 큰 것부터 넣고 넘치면 다음 판."""
    M = {p: trimesh.load(S.ROOT / f"hw/Print/{p}.stl") for p in parts}; todo = sorted((p for p, n in parts.items() for _ in range(n)), key=lambda p: -M[p].extents[0] * M[p].extents[1]); out = []
    while todo:
        cur = []; rest = []
        for p in todo:
            if (not rest or M[p].extents[1] < 60) and pack([M[q] for q in cur + [p]], depth): cur.append(p)
            else: rest.append(p)
        assert cur, "판보다 큰 부품"; out.append((pack([M[q] for q in cur], depth), {p: cur.count(p) for p in parts if p in cur})); todo = rest
    return out


def bambu(args, want):
    """Bambu Studio가 일을 끝내고도 안 꺼지거나 멈출 때가 있어, 기다리다 끄고 다시 한다."""
    for _ in range(4):
        want.unlink(missing_ok=True); q = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=want.parent)
        try: q.wait(300)
        except subprocess.TimeoutExpired: q.kill(); q.wait()
        if want.exists() and zipfile.is_zipfile(want): return
    sys.exit(f"Bambu Studio가 {want.name}을 만들지 못함 (끝낸 코드 {q.returncode})")


def make(out, name, cols, change, meshes, tree):
    tmp = S.TMP / f"{out.name}_{name}"; tmp.mkdir(); stl = tmp / f"{name}.stl"; trimesh.util.concatenate(meshes).export(stl); fil = []
    for i, c in enumerate(cols): d = json.loads(open(S.F, encoding="utf8").read()); d["filament_colour"] = [RGB[c]]; f = tmp / f"fil{i}.json"; f.write_text(json.dumps(d), encoding="utf8"); fil.append(str(f))
    base = [str(S.BS / "bambu-studio.exe"), "--load-settings", f"{S.M};{TREE if tree else S.P}", "--load-filaments", ";".join(fil), "--curr-bed-type", "Textured PEI Plate", "--arrange", "0", "--orient", "0"]
    prj = tmp / f"{name}.3mf"; bambu(base + ["--export-3mf", str(prj), str(stl)], prj)
    if change:                                                        # 색을 바꾸는 높이를 넣는다
        z = zipfile.ZipFile(prj); b = io.BytesIO(); w = zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED); lay = round(change + .16, 2)
        for i in z.infolist():
            if i.filename != "Metadata/custom_gcode_per_layer.xml": w.writestr(i, z.read(i.filename))
        w.writestr("Metadata/custom_gcode_per_layer.xml", f'<?xml version="1.0" encoding="utf-8"?>\n<custom_gcodes_per_layer>\n<plate>\n<plate_info id="1"/>\n<layer top_z="{lay}" type="2" extruder="2" color="{RGB[cols[1]]}" extra="" gcode="tool_change"/>\n<mode value="MultiAsSingle"/>\n</plate>\n</custom_gcodes_per_layer>\n'); w.close(); z.close(); prj.write_bytes(b.getvalue())
    out.mkdir(exist_ok=True); shutil.copy(prj, out / f"{name}.3mf")
    cut = tmp / "sliced.3mf"; bambu([base[0], "--slice", "0", "--export-3mf", str(cut), str(prj)], cut)
    z = zipfile.ZipFile(cut); g = z.read(next(n for n in z.namelist() if n.endswith(".gcode"))).decode("utf8", "replace"); tm = re.search(r"total estimated time: ([^\n;]+)", g); w = re.search(r"total filament weight \[g\] : ([\d.,]+)", g); m = re.search(r"^T1\s*$", g, re.M); swaps = re.findall(r"; Z_HEIGHT: ([\d.]+)", g[:m.start()])[-1] if m else None
    return tm[1].strip(), w[1], swaps


if __name__ == "__main__":
    f = S.ROOT / "hw/Print/plates.json"; info = json.loads(f.read_text(encoding="utf8")) if f.exists() else {}; sets = [int(a) for a in sys.argv[1:] if a.isdigit()] or [1, 5, 0]; only = [a for a in sys.argv[1:] if not a.isdigit()]; jobs = []
    for k in sets:
        for n, (c, h, parts, extra, tree) in (PLATES if k else UPGRADE).items():
            if only and n not in only: continue
            P = split({p: q * max(k, 1) + extra.get(p, 0) * (2 if k == 5 else 1) for p, q in parts.items()}, 165 if h else BED - 10)          # 두 색 판은 색을 바꿀 때 쓰는 탑 자리를 남긴다
            jobs += [(k, n + ("" if len(P) == 1 else "_" + "abcdefgh"[i]), c, h, m, has, tree) for i, (m, has) in enumerate(P)]
    def work(j): k, name, c, h, m, has, tree = j; return j, make(OUT[k], name, c, h, m, tree)
    with ThreadPoolExecutor(3) as pool:                                # Bambu Studio 세 개를 함께 돌린다
        for (k, name, c, h, m, has, tree), (t, w, s) in pool.map(work, jobs):
            info[f"{k}/{name}"] = dict(color="+".join(c), time=t, gram=float(w.split(",")[0]) if "," not in w else sum(map(float, w.split(","))), parts=has)
            print(f"{f'{k}세트' if k else '바꿈'} {name:15s} {'+'.join(c):8s} {t:>12s} {w:>12s} g  {'두 번째 색의 첫 레이어 높이 ' + str(s) + ' mm (바탕 ' + str(h) + ' mm)' if h else ''}", flush=True)
    if not only:                                                       # 전에 이 도구가 만든 판 가운데 이제 없는 것만 치운다. 손으로 넣은 3mf는 건드리지 않는다
        for q in [q for q in info if int(q[0]) in sets and q not in {f"{j[0]}/{j[1]}" for j in jobs}]: del info[q]; (OUT[int(q[0])] / f"{q[2:]}.3mf").unlink(missing_ok=True)
    f.write_text(json.dumps(dict(sorted(info.items())), ensure_ascii=False, indent=1), encoding="utf8"); shutil.rmtree(S.TMP, ignore_errors=True)
