"""문서에 넣는 그림을 모두 만든다: 01_Documents/src/figures/*.jpg와 01_Documents/src/figures/labels.json. print_parts.py --glb를 먼저 돌린다.

보드를 KiCad에서 3D 모형으로 내보내고, Blender로 scenes.py를 돌린 뒤, 흰 배경에 붙이고 여백을 잘라 낸다.
python 01_Documents/src/scripts/pictures.py [그림 이름 ...]
"""
import pathlib, sys; sys.path.append(str(pathlib.Path(__file__).resolve().parents[3] / "03_Software/tools")); import paths  # 다른 폴더의 모듈
import json, os, pathlib, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image
from kisch import KICAD, PROJECT

BLENDER = os.environ.get("BLENDER", "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"); TMP = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_pictures"; SIM = PROJECT / "01_Documents/src/figures"
ORIGIN = dict(Tree="100x170mm", Base="100x100mm", Tree_panel="131.2x117.0mm")


def merge(f):
    """수만 조각으로 나뉜 보드 모형을 색깔별로 합친다(Blender가 조각 하나하나 읽으면 너무 느리다)."""
    import trimesh
    s = trimesh.load(f); by = {}
    for n in s.graph.nodes_geometry: M, g = s.graph[n]; m = s.geometry[g]; c = m.visual.material.baseColorFactor; c = tuple(int(v) for v in c[:3]) if c is not None else (255, 255, 255); by.setdefault(c, []).append((trimesh.transformations.transform_points(m.vertices, M), m.faces))
    out = {}
    for c, L in by.items(): k = "_".join(map(str, c)); off = np.cumsum([0] + [len(v) for v, _ in L]); out["v" + k] = np.vstack([v for v, _ in L])[:, [0, 2, 1]] * [1000, -1000, 1000]; out["f" + k] = np.vstack([q + o for (_, q), o in zip(L, off)])          # glTF는 y가 위쪽이라 z를 위로 돌린다
    np.savez(f.with_suffix(".npz"), **out); f.unlink(); print(f"   {f.stem}: 조각 {len(s.geometry)}개 -> 색 {len(by)}가지, 삼각형 {sum(len(v) for k, v in out.items() if k[0] == 'f')}개", flush=True)


def boards():
    for n, o in ORIGIN.items():
        src, dst = PROJECT / f"02_Hardware/Electrical/{n.split('_')[0]}/{n}.kicad_pcb", TMP / f"{n}.glb"
        if dst.with_suffix(".npz").exists() and dst.with_suffix(".npz").stat().st_mtime > src.stat().st_mtime: continue
        subprocess.run([str(KICAD / "bin/kicad-cli.exe"), "pcb", "export", "glb", "--force", "--user-origin", o, "--include-tracks", "--include-pads", "--include-zones", "--include-silkscreen", "--include-soldermask", "-o", str(dst), str(src)], check=True, capture_output=True); merge(dst)
    shutil.copy(PROJECT / "02_Hardware/Electrical/Base/placement.json", TMP); shutil.copy(PROJECT / "02_Hardware/Electrical/Tree/gold.json", TMP)


def finish(f, L):
    im = Image.open(f); n = f.stem; info = L.pop(n, dict(pts={}))
    if im.mode == "RGBA" and np.asarray(im)[..., 3].min() < 250:
        px = np.array(im).astype(float); a = px[..., 3]; shade = (px[..., :3].max(-1) < 12) & (a < 250); ys, xs = np.where((a > 60) & ~shade | (a > 110)); gy, gx = np.mgrid[:im.height, :im.width]          # 바닥 그림자는 옅게, 가장자리로 갈수록 사라지게
        pad = .05 * max(im.size); far = np.maximum.reduce([xs.min() - gx, gx - xs.max(), ys.min() - gy, gy - ys.max(), np.zeros_like(gx)]); edge = np.minimum.reduce([gx, gy, im.width - 1 - gx, im.height - 1 - gy]); a[shade] = (a * .55 * np.clip(1 - far / pad, 0, 1) * np.clip(edge / (.03 * max(im.size)), 0, 1))[shade]; im = Image.fromarray(px.astype(np.uint8), "RGBA"); a = px[..., 3]; ys, xs = np.where(a > 12); m = round(.015 * max(im.size)); x0, y0, x1, y1 = max(0, xs.min() - m), max(0, ys.min() - m), min(im.width, xs.max() + m), min(im.height, ys.max() + m)
        w = Image.new("RGB", im.size, "white"); w.paste(im, mask=im.getchannel("A")); w = w.crop((x0, y0, x1, y1)); info["pts"] = {k: [round((p[0] * im.width - x0) / w.width, 4), round((p[1] * im.height - y0) / w.height, 4)] for k, p in info["pts"].items()}
    else: w = im.convert("RGB")
    w.save(SIM / f"{n}.jpg", quality=88, optimize=True); L[n] = dict(size=list(w.size), pts=info["pts"]); print(f"   {n}.jpg {w.width} x {w.height}", flush=True)


if __name__ == "__main__":
    TMP.mkdir(exist_ok=True); SIM.mkdir(exist_ok=True); boards(); n = min(4, len(sys.argv) - 1 or 4); outs = [TMP / f"png{i}" for i in range(n)]; jobs = []          # Blender 몇 개가 그림을 나눠 그린다
    for i, out in enumerate(outs): shutil.rmtree(out, ignore_errors=True); out.mkdir(); jobs.append(subprocess.Popen([BLENDER, "-b", "-P", str(pathlib.Path(__file__).with_name("scenes.py")), "--", str(out), str(TMP), f"{i}/{n}", *sys.argv[1:]], stdout=open(out / "log.txt", "w"), stderr=subprocess.STDOUT))
    [j.wait() for j in jobs]; logs = [(out / "log.txt").read_text(encoding="utf8", errors="replace") for out in outs]; f = SIM / "labels.json"; L = json.loads(f.read_text(encoding="utf8")) if f.exists() else {}
    for out in outs:
        q = out / "labels.json"; L.update(json.loads(q.read_text()) if q.exists() else {}); [finish(p, L) for p in sorted(out.glob("*.png"))]
    L = {k: v for k, v in L.items() if (SIM / f"{k}.jpg").exists()}; f.write_text(json.dumps(L, indent=0), encoding="utf8")
    for g in logs:
        if "Traceback" in g: sys.exit(g[g.index("Traceback"):][:3000])
