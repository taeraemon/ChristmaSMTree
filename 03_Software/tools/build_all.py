"""모양(geometry.py)이나 랜턴 그림(lantern.py)을 바꾼 뒤 전부 다시 만든다. 문제가 있으면 그 자리에서 멈춘다.

회로도 -> 연결 검사 -> ERC -> 트리와 받침의 자동 배치, 배선 -> 은장식 -> PCB -> DRC -> 전류 길 저항 -> 3D 출력 부품, 간섭과 조립 검사
-> 미리보기 -> 펌웨어 표와 효과 시험 -> 날개 패널 -> 주문 파일 -> 비용(지금 가격) -> 문서. 15분쯤 걸린다. KiCad에서 직접 고친 내용은 덮어쓴다.
중간부터 다시 돌리려면 --from 파일이름 (예: --from print_parts.py)을 붙인다.
--plates를 붙이면 3D 출력판까지(Bambu Studio, 몇 분 더), --pictures를 붙이면 문서 그림까지(Blender, 10분쯤 더) 만든다.
"""
import pathlib, sys; sys.path.append(str(pathlib.Path(__file__).resolve().parents[2] / "03_Software/tools")); import paths  # 다른 폴더의 모듈
import collections, json, os, pathlib, subprocess, sys, tempfile
from kisch import KICAD, PROJECT

os.environ.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf8"); sys.stdout.reconfigure(encoding="utf8")
CLI, KPY = str(KICAD / "bin/kicad-cli.exe"), KICAD / "bin/python.exe"


SKIP = [sys.argv[sys.argv.index("--from") + 1]] if "--from" in sys.argv else []


def run(name, *args, exe=sys.executable):
    if SKIP:
        if name != SKIP[0]: return
        SKIP.clear()
    print("==", name, *args, flush=True); r = subprocess.run([str(exe), str(next(d / name for d in paths.SCRIPTS if (d / name).exists())), *args], cwd=PROJECT, capture_output=True, text=True, encoding="utf8", errors="replace"); out = [l for l in (r.stdout + r.stderr).splitlines() if "duplicate image handler" not in l]
    print("\n".join("   " + l for l in (out if r.returncode else out[-8:])), flush=True)
    if r.returncode: sys.exit(f"{name}에서 멈춤")


def check(what, *args):
    if SKIP: return
    f = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_check.json"; subprocess.run([CLI, *args, "--severity-all", "--format", "json", "-o", str(f), str(PROJECT / what)], capture_output=True, check=True); d = json.loads(f.read_text(encoding="utf8")); f.unlink()
    v = [x for s in d.get("sheets", []) for x in s["violations"]] + [x for k in ("violations", "unconnected_items", "schematic_parity") for x in d.get(k, [])]; print("==", what, args[1].upper(), "문제", len(v), dict(collections.Counter(x["type"] for x in v)) or "", flush=True)
    for x in v[:8]: print("   ", x["type"], x["description"][:100], [(i["description"][:50], i["pos"]) for i in x["items"]])
    if v: sys.exit("검사에서 멈춤")


if __name__ == "__main__":
    for n in ("geometry.py", "songs.py", "models.py", "gen_sch.py", "check_net.py"): run(n)
    for b in ("Tree", "Base"): check(f"02_Hardware/Electrical/{b}/{b}.kicad_sch", "sch", "erc")
    run("route.py"); run("gold.py"); check("02_Hardware/Electrical/Tree/Tree.kicad_pcb", "pcb", "drc", "--schematic-parity")
    run("place_base.py"); run("route_base.py"); run("gen_base_pcb.py", exe=KPY); check("02_Hardware/Electrical/Base/Base.kicad_pcb", "pcb", "drc", "--schematic-parity"); run("check_power.py")
    run("print_parts.py", "--glb"); run("assembly_check.py"); run("build_preview.py"); run("gen_fw.py")
    exe = pathlib.Path(tempfile.gettempdir()) / "christmasmtree_host.exe"; subprocess.run(["g++", "-O2", "-std=c++17", "-I", str(PROJECT / "03_Software/firmware/src"), str(PROJECT / "03_Software/firmware/test/host.cpp"), "-o", str(exe)], check=True); r = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf8"); print("== 효과 시험\n" + r.stdout); exe.unlink(); assert r.returncode == 0
    run("panel.py"); check("02_Hardware/Electrical/Tree/Tree_panel.kicad_pcb", "pcb", "drc"); run("fab.py"); run("cost.py")
    for o in ("plates", "pictures"):
        if f"--{o}" in sys.argv: run(f"{o}.py")
    run("doc.py")
    print("전부 통과. 펌웨어는 fw에서 pio run")
