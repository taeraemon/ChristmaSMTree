"""꼭대기 별 덮개. 똑같은 반쪽 두 개를 앞뒤로 맞대고, 함께 찍는 딸깍 핀 네 개로 눌러 잇는다. print_parts.py가 부른다.

별 모양 막을 부풀린 면(포아송 방정식)이라 가장자리는 얇고 가운데가 도톰하다. 안은 비어 있어서 별 보드와 꼭대기 캡이 들어가고,
아래쪽 목걸이가 별 보드의 두 다리 밑을 받쳐서 위로 빠지지 않는다.
"""
import pathlib, sys; sys.path.append(str(pathlib.Path(__file__).resolve().parents[3] / "03_Software/tools")); import paths  # 다른 폴더의 모듈
import json, math, pathlib, tempfile
import numpy as np, trimesh
from manifold3d import CrossSection, Manifold, Mesh
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import Point, Polygon, box

from skimage.measure import marching_cubes
import geometry as g

CZ, DEPTH, WALL, STEP = 147.0, 15.2, 1.3, .35                        # 별의 가운데 높이, 반쪽의 두께, 벽, 격자
TIPS, NOTCH, LOW = (22.5, 23.0, 24.0), 14.0, 16.0                    # 꼭지까지 거리(위, 팔, 다리), 오목한 데, 맨 아래 오목한 데
PINS = ((-9.5, 7.0), (9.5, 7.0), (-10.0, -3.5), (10.0, -3.5))          # 핀 자리. 깊이 7 mm가 넘고 별 보드와 캡을 비켜 가는 곳
# 딸깍 핀: 양 끝이 두 갈래이고 끝에 턱이 있다. 구멍은 입구 쪽이 좁고 속이 넓어서, 좁은 목(LIP)을 지난 턱이 벌어지며 걸린다.
# 턱의 뒤가 45도라서 벌리면 빠지고, 갈래가 벌어지려는 힘이 두 반쪽을 서로 당긴다. 45도 면의 가운데가 목에 닿게 해서
# 구멍이나 핀이 0.1 mm쯤 크거나 작게 나와도 걸린다. 핀 두께는 0.2 + 0.16 x 12 로 레이어에 딱 맞춘다.
LIP, SEAT, ROOF = 4.6, 5.3, 6.3                          # 맞닿는 면에서 목의 끝, 넓은 속의 끝, 45도 지붕의 끝. 지붕은 핀 끝의 빗면을 따라간다
NECK_W, ROOM_W, SLOT_H = 3.4, 4.5, 2.5                   # 목의 폭, 속의 폭, 구멍의 높이
PIN_LEN, PIN_W, PIN_T, ARM, BARB = 12.0, 3.0, 2.12, .86, 3.95      # 핀의 길이, 폭, 두께, 갈래의 폭(두 줄), 턱끼리의 폭
WEB, FIL = .65, .3                                        # 두 갈래를 잇는 가운데 목의 절반 길이, 그 모서리를 따낸 크기. 더 줄이면 갈래가 가운데에서 한 줄만 남는다
CAP_TOP = 2.35                                                        # 별 보드의 꼭대기에서 캡의 꼭대기까지
COLLAR = (134.2, 137.0)                                              # 목걸이의 높이. 별 보드의 다리는 137.5부터 벌어진다


def outline():
    r = [TIPS[0], NOTCH, TIPS[1], NOTCH, TIPS[2], LOW, TIPS[2], NOTCH, TIPS[1], NOTCH]
    p = Polygon([(a * math.sin(math.radians(36 * i)), a * math.cos(math.radians(36 * i))) for i, a in enumerate(r)])
    return p.buffer(-2, 32).buffer(2, 32).buffer(1, 32).buffer(-1, 32)


def pillow():
    """바깥 면과 안쪽 면. 두 면 모두 가운데 면에 대칭인 온전한 덩어리로 낸다."""
    o = outline(); x0, y0, x1, y1 = o.bounds; m = 1.4; xs = np.arange(x0 - m, x1 + m, STEP); ys = np.arange(y0 - m, y1 + m, STEP); X, Y = np.meshgrid(xs, ys, indexing="ij"); inside = contains_xy(o, X, Y)
    S = cKDTree(np.array(o.exterior.segmentize(.02).coords)).query(np.c_[X.ravel(), Y.ravel()])[0].reshape(X.shape); S[~inside] *= -1; n = inside.sum(); idx = -np.ones(X.shape, int); idx[inside] = np.arange(n); I, J = np.where(inside); s0 = S[I, J]; me = np.arange(n)
    arm = {d: np.where(idx[I + d[0], J + d[1]] >= 0, 1.0, np.clip(s0 / (s0 - S[I + d[0], J + d[1]]), .02, 1)) for d in ((1, 0), (-1, 0), (0, 1), (0, -1))}          # 가장자리까지의 거리를 그대로 써서 윤곽이 계단지지 않는다
    rows, cols, vals = [], [], []
    for d, a in arm.items():
        c = 2 / (a * (a + arm[(-d[0], -d[1])])); q = idx[I + d[0], J + d[1]]; ok = q >= 0; rows += [me, me[ok]]; cols += [me, q[ok]]; vals += [c, -c[ok]]
    U = np.zeros(X.shape); U[inside] = spsolve(coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (n, n)).tocsr(), np.full(n, STEP ** 2)); U /= U.max(); num, den = np.zeros(X.shape), np.zeros(X.shape)
    for d in arm: A, B = I + d[0], J + d[1]; k = ~inside[A, B]; np.add.at(num, (A[k], B[k]), U[I[k], J[k]] * S[A[k], B[k]] / s0[k].clip(.02)); np.add.at(den, (A[k], B[k]), 1)
    U = np.where(inside, U, np.where(den > 0, num / den.clip(1), S * .05)).clip(-1, 1)
    ts = np.arange(-DEPTH - 1.43, DEPTH + 1.5, STEP); F = U[:, :, None] - (ts[None, None, :] / DEPTH) ** 2; org = np.array([xs[0], ys[0], ts[0]])
    def mesh(f):
        v, t, *_ = marching_cubes(f, 0.0, spacing=(STEP,) * 3, gradient_direction="ascent"); q = trimesh.Trimesh(v + org, t); q.merge_vertices(); q.fix_normals(); s = Manifold(Mesh(q.vertices.astype(np.float32), q.faces.astype(np.uint32))); assert s.status().name == "NoError" and s.volume() > 0, s.status(); return s, q
    out, q = mesh(F); pts = np.stack(np.meshgrid(xs, ys, ts, indexing="ij"), -1).reshape(-1, 3); ins = F.ravel() > 0; tree = cKDTree(q.vertices); D = np.empty(len(pts)); D[ins] = tree.query(pts[ins], workers=4)[0]; D[~ins] = -tree.query(pts[~ins], workers=4, distance_upper_bound=3)[0].clip(0, 3)
    return out, mesh(D.reshape(F.shape) - WALL)[0]


def socket():
    """반쪽에 파는 핀 구멍. 가운데가 원점이고 z가 맞닿는 면에서 안쪽."""
    slab = lambda w, h, z: [(sx * w / 2, sy * h / 2, z) for sx in (-1, 1) for sy in (-1, 1)]
    part = lambda a, b: Manifold.hull_points(slab(*a) + slab(*b))
    mouth = part((NECK_W + .9, SLOT_H + .9, -.5), (NECK_W + .9, SLOT_H + .9, 0)) + part((NECK_W + .8, SLOT_H + .8, 0), (NECK_W, SLOT_H, .45))
    neck = part((NECK_W, SLOT_H, -.5), (NECK_W, SLOT_H, LIP)); room = part((ROOM_W, SLOT_H, LIP), (ROOM_W, SLOT_H, SEAT))
    roof = part((ROOM_W, SLOT_H, SEAT), (ROOM_W - 2 * (ROOF - SEAT), SLOT_H, ROOF))          # 지붕을 45도로 해서 속에 서포트가 생기지 않는다
    return mouth + neck + room + roof


def snap_pin():
    """눕혀서 찍는 핀. x가 길이, y가 폭, z가 두께."""
    h, w, b = PIN_LEN / 2, PIN_W / 2, BARB / 2; catch = LIP + .25; g0 = PIN_W / 2 - ARM          # 갈래 사이 틈의 절반
    up = [(WEB, g0 - FIL), (WEB + FIL, g0), (h, g0), (h, w - .35), (catch + .1, b), (catch, b), (catch - (b - w), w), (-catch + (b - w), w), (-catch, b), (-catch - .1, b), (-h, w - .35), (-h, g0), (-WEB - FIL, g0), (-WEB, g0 - FIL)]
    ring = up + [(x, -y) for x, y in up[::-1]]
    return Manifold.extrude(CrossSection([ring]), PIN_T)


def pins():
    """조립한 자리의 핀 네 개 (나무 좌표)."""
    one = snap_pin().translate((0, 0, -PIN_T / 2)).rotate((0, 0, 90))
    return [one.translate((x, 0, CZ + y)) for x, y in PINS]


def build():
    """앞쪽 반쪽 (y > 0, 나무 좌표). 뒤쪽은 이것을 180도 돌린 것이다."""
    out, inn = pillow(); cube = lambda x0, x1, y0, y1, z0, z1: Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0)); width = lambda z: g.HALF.intersection(box(0, z - .3, 60, z + .3)).bounds[2]
    up = lambda s: s.rotate((90, 0, 0)).scale((1, -1, 1)).translate((0, 0, CZ)); z0, z1 = COLLAR; top = max(z for r, z in g.HALF.exterior.coords) + CAP_TOP; boss = Manifold(); hole = Manifold()
    for x, y in PINS:
        boss += cube(x - ROOM_W / 2 - 1, x + ROOM_W / 2 + 1, y - SLOT_H / 2 - 1, y + SLOT_H / 2 + 1, 0, 40); hole += socket().translate((x, y, 0))
    O = up(out); b = up(out - inn) + (O ^ (up(boss) + cube(-4, 4, -1, 4.5, top + .2, 190) + cube(-9, 9, -1, 30, z0, z1)))          # 핀 기둥, 캡이 들썩이지 않게 위에서 누르는 턱, 목걸이
    b -= cube(-3.5, 3.5, -2, 5.1, z0 - 1, z1 + 1) + cube(-5.5, 5.5, -2, 1.15, z0 - 1, z1 + 1)                                              # 목걸이의 속. 별 보드의 목은 지나가고 그 위의 다리는 걸린다
    b -= Manifold.cylinder(z0 - 124 + .01, width(124) + .9, width(z0) + .9, 64).translate((0, 0, 124)) + up(hole)                          # 나무가 들어오는 아래 구멍
    return max((b ^ cube(-60, 60, 0, 60, 100, 200)).decompose(), key=lambda s: s.volume()).simplify(.015)


def tm(s): m = s.to_mesh(); return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)


def add(out):
    """02_Hardware/Mechanical/print/star.stl(찍는 방향: 맞닿는 면이 바닥)과, 조립 그림과 검사에 쓰는 앞뒤 두 쪽을 더한다."""
    tmp = pathlib.Path(tempfile.gettempdir()); s = build(); m = tm(s); assert m.is_watertight, "별 덮개가 닫히지 않음"; bed = m.copy(); bed.apply_transform([[1, 0, 0, 0], [0, 0, -1, CZ], [0, 1, 0, 0], [0, 0, 0, 1]]); bed.export(out / "star.stl")
    info = json.loads((out / "parts.json").read_text(encoding="utf8")); info["star"] = dict(color="star", count=2, cm3=round(s.volume() / 1000, 2), size=[round(float(v), 1) for v in bed.extents]); (out / "parts.json").write_text(json.dumps(info, indent=1), encoding="utf8")
    pin = tm(snap_pin()); assert pin.is_watertight, "핀이 닫히지 않음"; pin.export(out / "starpin.stl")
    info["starpin"] = dict(color="star", count=len(PINS), cm3=round(snap_pin().volume() / 1000, 2), size=[round(float(v), 1) for v in pin.bounds[1] - pin.bounds[0]]); (out / "parts.json").write_text(json.dumps(info, indent=1), encoding="utf8")
    both = [("star0", m), ("star1", tm(s.rotate((0, 0, 180))))] + [(f"starpin{i}", tm(p)) for i, p in enumerate(pins())]; f = tmp / "christmasmtree_asm.json"
    if f.exists(): d = [p for p in json.loads(f.read_text()) if not p["name"].startswith("star")]; f.write_text(json.dumps(d + [dict(name=n, c=(.95, .82, .45), v=q.vertices.round(4).ravel().tolist(), t=q.faces.ravel().tolist()) for n, q in both]))
    f = out / "mesh.json"; d = [p for p in json.loads(f.read_text()) if not p["n"].startswith("star")]; q = s.simplify(.08)          # 미리보기용 성긴 모형
    f.write_text(json.dumps(d + [dict(n=f"star{i}", c=(.95, .80, .42), v=w.vertices.round(2).ravel().tolist(), t=w.faces.ravel().tolist()) for i, w in enumerate((tm(q), tm(q.rotate((0, 0, 180)))))], separators=(",", ":"))); print(f"star               2개   {' x '.join(f'{v:.1f}' for v in bed.extents)} mm  {s.volume() / 1000:.1f} cm3")


if __name__ == "__main__": add(pathlib.Path(__file__).resolve().parents[3] / "02_Hardware/Mechanical/print")
