"""조립 검사: 부품을 설명서의 순서대로 실제로 움직여 보며 걸리는 데가 없는지, 스위치와 버튼이 보드의 부품에 닿고 움직이는지 본다.

print_parts.py --glb가 남긴 모형을 쓴다. 다 끼운 상태의 간섭은 print_parts.py가 보고, 여기서는 끼우는 길과 눌리는 거리를 본다.
"""
import pathlib, sys; sys.path.append(str(pathlib.Path(__file__).resolve().parents[3] / "03_Software/tools")); import paths  # 다른 폴더의 모듈
import json, math, pathlib, sys, tempfile
import numpy as np, trimesh
from manifold3d import Manifold, Mesh
import geometry as g

TMP = pathlib.Path(tempfile.gettempdir()); bad = 0
def solid(v, t):
    for digits in (4, 3, 2):                                          # 같은 점을 합치고, 점이 겹쳐 사라진 삼각형만 버린다
        m = trimesh.Trimesh(np.array(v, float).reshape(-1, 3), np.array(t).reshape(-1, 3), process=False); m.merge_vertices(digits_vertex=digits); f = m.faces; m.update_faces((f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])); s = Manifold(Mesh(m.vertices.astype(np.float32), m.faces.astype(np.uint32)))
        if s.status().name == "NoError": return s
P = {}
for f in ("asm", "elec"):
    for p in json.loads((TMP / f"christmasmtree_{f}.json").read_text()):
        P[p["name"]] = solid(p["v"], p["t"])
        if P[p["name"]] is None: print("   닫히지 않은 모형", p["name"]); bad += 1
face = lambda k: np.array([math.cos(math.radians(30 + 60 * k)), math.sin(math.radians(30 + 60 * k)), 0]); along = lambda k: np.array([-face(k)[1], face(k)[0], 0]); up = np.array([0, 0, 1.0])
box = lambda x, y, z, lo: Manifold.cube((x, y, z)).translate(lo)
L = g.leds(); wing = {}
for i in range(6):                                                    # 날개 한 장: 보드, 헤더, 양면의 LED
    s = P[f"트리 {i}"] + P[f"헤더 {i}"]; led = Manifold()
    for r, z, k in L:
        a, h = (1.1, .9) if k == "S" else (2.5, 1.7)
        led += box(2 * a, g.T + 2 * h, 2 * a, (r - a, -g.T / 2 - h, z - a))
    wing[i] = s + led.rotate((0, 0, 60 * i))
# J1은 자리 넓이로 잡은 상자다. C타입 속통이 감싸는 입(보드 끝 밖으로 나온 부분)은 실물 크기로 본다: 8.94 x 3.26, 끝은 반지름 43.25
_a = math.degrees(math.atan2(*face(4)[1::-1])); _mouth = (box(.5, 5.68, 3.26, (42.8, -2.84, 0)) + Manifold.cylinder(.5, 1.63, circular_segments=48).rotate((0, 90, 0)).translate((42.8, -2.84, 1.63)) + Manifold.cylinder(.5, 1.63, circular_segments=48).rotate((0, 90, 0)).translate((42.8, 2.84, 1.63))).rotate((0, 0, _a))
P["J1"] = P["J1"] - box(5, 20, 8, (42.85, -10, -2)).rotate((0, 0, _a)) + _mouth
SW, BTN = 3, 0; names = [n for n in P if not n.startswith(("트리", "헤더"))]; pick = lambda *a: [n for n in names if n.startswith(a)]
BOARD = pick("받침", "소켓", "SW", "레버", "단추", "플러그", "기둥", "J", "U", "BZ", "D", "R", "C", "Q", "L"); INSIDE = pick("pot", "liner", "window", "plinth")


def slide(what, move, fixed, d, far, slack=.06, fine=3):
    """move를 d 방향으로 far만큼 뺀 자리에서 제자리까지 밀어 넣으며 겹침을 본다. 끝 3 mm는 0.25씩, 그 앞은 1 mm씩."""
    global bad; m = move if isinstance(move, Manifold) else Manifold.batch_boolean([P[n] for n in move], __import__("manifold3d").OpType.Add); worst = (0, 0, "")
    for s in [*np.arange(0, fine, .25), *np.arange(fine, far, 1.0)]:
        q = m.translate(d * s); b = q.bounding_box()
        for n in fixed:
            o = n[1] if isinstance(n, tuple) else P[n]; c = o.bounding_box()
            if any(b[i] >= c[i + 3] - .01 or c[i] >= b[i + 3] - .01 for i in range(3)): continue
            v = (q ^ o).volume()
            if v > worst[0]: worst = (v, s, n[0] if isinstance(n, tuple) else n)
    ok = worst[0] <= slack; bad += not ok; print(f"   {'좋음' if ok else '걸림'}  {what:34s} 가장 많이 겹칠 때 {worst[0]:.2f} mm3{'' if worst[0] < .01 else f' ({worst[1]:.2f} mm 앞, {worst[2]})'}", flush=True)


def gap(a, b, d, far=4.0):
    """a를 d 방향으로 밀 때 b에 닿기까지의 거리."""
    lo, hi = 0.0, far
    if (a.translate(d * far) ^ b).volume() < 1e-4 and not any((a.translate(d * x) ^ b).volume() > 1e-4 for x in np.arange(0, far, .2)): return math.inf
    x = next(x for x in np.arange(0, far + .01, .05) if (a.translate(d * x) ^ b).volume() > 1e-4); return max(0, x - .025)


def expect(what, v, lo, hi):
    global bad; ok = lo <= v <= hi; bad += not ok; print(f"   {'좋음' if ok else '틀림'}  {what:34s} {v:.2f} mm (있어야 할 범위 {lo}~{hi})")


print("다 끼운 상태의 겹침"); R = [*names, *[n for n in P if n.startswith(("트리", "헤더"))]]; B = {n: P[n].bounding_box() for n in R}; part = [n for n in names if n not in BOARD or n in ("plug",)]
MADE = [n for n in names if n.startswith(("pot", "liner", "rim", "plinth", "lid", "core", "snow", "cap", "window", "gift", "plug", "keys", "power", "usb", "knob", "plate", "battery", "star"))]; n_ov = 0
press = lambda a, b: (a == "rim" and b in ("keysg", "powerg", "usbg", "usbc", "plate1r", "plate2r", "plate3r")) or (a == "snow" and b.startswith(("plug", "gift")))          # 가는 갈비가 눌리며 물리는 짝
for i, a in enumerate(MADE):
    for b in MADE[i + 1:] + [n for n in R if n not in MADE]:
        if any(B[a][c] >= B[b][c + 3] - .01 or B[b][c] >= B[a][c + 3] - .01 for c in range(3)): continue
        v = (P[a] ^ P[b]).volume(); n_ov += 1
        if v > (.7 if press(a, b) or press(b, a) else .06): bad += 1; q = (P[a] ^ P[b]).bounding_box(); print(f"   겹침 {a} / {b}: {v:.2f} mm3, 자리 {np.round(q, 1).tolist()}")
for a in [n for n in names if n.startswith("플러그")]:
    for b in BOARD:
        if b != a.split()[1] and not b.startswith("플러그") and (P[a] ^ P[b]).volume() > .06: bad += 1; print("   겹침", a, b)
print(f"   맞닿는 짝 {n_ov}개를 봄")

print("끼우는 길")
slide("반사통을 위에서", ["liner"], ["pot"], up, 40); slide("그림 창 여섯 장을 위에서", pick("window"), ["pot", "liner"], up, 34)
slide("받침 보드를 위에서", ["받침 보드", "core"], ["pot", "liner", *pick("window")], up, 20)
slide("금테를 위에서", ["rim"], [*INSIDE, *BOARD, "core"], up, 24)
slide("눈언덕을 위에서", ["snow"], [*BOARD, "core", "rim"], up, 80, fine=12)
for k in range(6): slide(f"금색 구슬 {k}", [f"plug{k}"], ["snow"], up, 8, .7) if k < 1 else None
slide("선물 세 가지", ["gift0", "gift1", "gift2"], ["snow"], up, 8, .9)
lever = lambda v: P["레버"].translate(along(SW) * (v + .8)); knob = lambda v: P["knob"].translate(along(SW) * (v + .8))
for v, n in ((-.8, "켬"), (.8, "끔")): slide(f"스위치 손잡이를 밖에서 ({n})", knob(v), ["rim", "snow", "받침 보드", "SW1", ("레버", lever(v))], face(SW), 10); slide(f"ON/OFF 판을 밖에서 ({n})", ["powerr", "powerg"], ["rim", "snow", "받침 보드", "SW1", ("손잡이", knob(v))], face(SW), 10, .3)
slide("MODE/EFFECT 판을 밖에서", ["keysr", "keysg"], ["rim", "snow", "받침 보드", "SW2", "SW3", "단추 SW2", "단추 SW3"], face(BTN), 10, .3)
slide("C타입 속통을 밖에서", ["usbc"], ["rim", "받침 보드", "J1"], face(4), 10, .6)
slide("C타입 앞판을 밖에서", ["usbr", "usbg"], ["rim", "받침 보드", "usbc"], face(4), 10, .3)
for i, k in enumerate((1, 2, 5)): slide(f"이름판 {i + 1}을 밖에서", [f"plate{i + 1}r", f"plate{i + 1}g"], ["rim"], face(k), 6, .3)
rest = [*pick("core", "snow", "rim", "gift", "plug", "knob", "keys", "power"), "받침 보드"]
for i in range(6): slide(f"날개 {i + 1}을 위에서", wing[i], rest + ([(f"날개 {j + 1}", wing[j]) for j in range(i)]), up, 75, fine=12)
slide("꼭대기 캡을 위에서", ["cap"], [(f"날개 {i + 1}", wing[i]) for i in range(6)], up, 12)
tree = [(f"날개 {i + 1}", wing[i]) for i in range(6)]
for s, n in ((0, "앞"), (1, "뒤")): slide(f"별 덮개 {n}쪽을 옆에서", [f"star{s}"], [*tree, "cap"], np.array([0, 1 - 2 * s, 0]), 25)
slide("별 덮개 앞뒤 맞대기", ["star0"], ["star1"], np.array([0, 1, 0]), 2)
for n, d, lo, hi in (("위로", up, 0, 1.0), ("아래로", -up, 0, 1.5)):          # 덮개가 씌워진 채로 들썩이는 거리
    q = P["star0"] + P["star1"]; expect(f"별 덮개가 {n} 들썩이는 거리", min(gap(q, w, d) for w in [P["cap"], *wing.values()]), lo, hi)

print("스위치와 버튼")
inward = -face(BTN); keys = P["keysr"] + P["keysg"]; a = along(BTN)
for n, s, v in (("MODE", "SW2", -3.6), ("EFFECT", "SW3", 3.6)):
    c = face(BTN) * 44; post = keys ^ box(40, 3.4, 20, (20, v - 1.7, -6)).rotate((0, 0, 30 + 60 * BTN)) ^ box(47.9 - 30, 20, 20, (30, -10, -6)).rotate((0, 0, 30 + 60 * BTN))          # 누름 막대만
    expect(f"{n} 막대 끝에서 단추까지", gap(post, P["단추 " + s], inward), .2, .4); rim_stop = gap(post, P["rim"], inward); body = gap(post, P[s], inward); expect(f"{n} 막대가 다른 데 닿기 전까지", min(rim_stop, body), .75, 9)
for s, n in ((1, "오른쪽"), (-1, "왼쪽")):
    k0 = knob(0); w = min(gap(k0, P["rim"], along(SW) * s), gap(k0, P["powerr"] + P["powerg"], along(SW) * s), gap(k0, P["SW1"], along(SW) * s)); expect(f"손잡이가 가운데에서 {n}으로 갈 수 있는 거리", w, .95, 1.6)
    expect(f"손잡이가 레버를 {n}으로 밀기 전의 헛걸음", gap(k0, lever(0), along(SW) * s), .05, .3)
out = gap(knob(0), P["powerr"] + P["powerg"], face(SW)); expect("손잡이가 밖으로 빠지려 할 때의 틈", out, 0, .6); lv = P["레버"].bounding_box(); e = knob(-.8) ^ P["레버"].hull().scale((1, 1, 1)); expect("손잡이와 레버가 겹치는 부피(없어야 함)", e.volume(), 0, .02)
d = face(SW); probe = lambda x: knob(-.8).translate(d * (-.0)) ; reach = max(float(np.dot(p, d)) for p in P["레버"].to_mesh().vert_properties[:, :3]); mouth = min(float(np.dot(p, d)) for p in knob(-.8).to_mesh().vert_properties[:, :3]); expect("손잡이 갈래가 레버를 물고 있는 길이", reach - mouth, .8, 1.5)
print("걸리는 곳", bad); sys.exit(bool(bad))
