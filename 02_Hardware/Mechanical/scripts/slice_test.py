"""Bambu Studio로 실제 슬라이스를 돌려 출력되는지와 시간을 본다 (P1S, 0.4 노즐, PLA Basic, 0.16 mm)."""
import json, pathlib, re, shutil, subprocess, sys, tempfile, zipfile
ROOT = pathlib.Path(__file__).resolve().parents[3]; BS = pathlib.Path("C:/Program Files/Bambu Studio"); PR = BS / "resources/profiles/BBL"; TMP = pathlib.Path(tempfile.mkdtemp(prefix="slice"))


def flat(kind, name):
    """상속을 모두 풀어 한 파일로."""
    d = json.loads((PR / kind / f"{name}.json").read_text(encoding="utf8")); up = d.pop("inherits", ""); base = flat(kind, up) if up else {}; base.update(d); return base


def save(kind, name, **over): d = flat(kind, name); d.update(over); d["from"] = "system"; d["name"] = name; f = TMP / f"{kind}.json"; f.write_text(json.dumps(d), encoding="utf8"); return str(f)


M = save("machine", "Bambu Lab P1S 0.4 nozzle"); P = save("process", "0.16mm Optimal @BBL X1C", compatible_printers=["Bambu Lab P1S 0.4 nozzle"]); F = save("filament", "Bambu PLA Basic @BBL P1S 0.4 nozzle", compatible_printers=["Bambu Lab P1S 0.4 nozzle"])


def run(stl, n=1):
    out = TMP / "o.3mf"; out.unlink(missing_ok=True); r = subprocess.run([str(BS / "bambu-studio.exe"), "--load-settings", f"{M};{P}", "--load-filaments", F, "--arrange", "1", "--orient", "0", "--ensure-on-bed", "--slice", "0", "--export-3mf", str(out), str(stl)], capture_output=True, text=True, errors="replace", cwd=TMP, timeout=600)
    if not out.exists(): return None, (r.stdout + r.stderr)[-400:]
    z = zipfile.ZipFile(out); g = next((n for n in z.namelist() if n.endswith(".gcode")), None)
    if not g: return None, (r.stdout + r.stderr)[-400:]
    t = z.read(g).decode("utf8", "replace")[:6000]; tm = re.search(r"total estimated time: ([^\n;]+)", t) or re.search(r"model printing time: ([^;\n]+)", t); w = re.search(r"total filament weight \[g\] : ([\d.,]+)", t); warn = [x for x in re.findall(r"<metadata key=\"message\" value=\"([^\"]+)", z.read("Metadata/slice_info.config").decode()) ] if "Metadata/slice_info.config" in z.namelist() else []
    return (tm[1].strip() if tm else "?", w[1] if w else "?"), warn


if __name__ == "__main__":
    info = json.loads((ROOT / "02_Hardware/Mechanical/print/parts.json").read_text(encoding="utf8")); bad = 0
    for n in sys.argv[1:] or [n for n in info if not n.endswith(("_white", "_black", "_red", "_gold"))]:
        a, b = run(ROOT / f"02_Hardware/Mechanical/print/{n}.stl"); bad += a is None; print(f"{n:16s} x{info[n]['count']:<3d}", f"1개 {a[0]:>12s} {a[1]:>6s} g" if a else "실패", b if b else "", flush=True)
    shutil.rmtree(TMP, ignore_errors=True); sys.exit(bool(bad))
