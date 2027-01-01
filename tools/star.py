"""꼭대기 별 덮개. 똑같은 반쪽 두 개를 앞뒤로 맞대고, 1.75 mm 필라멘트 토막 세 개로 눌러 잇는다. print_parts.py가 부른다.

별 모양 막을 부풀린 면(포아송 방정식)이라 가장자리는 얇고 가운데가 도톰하다. 안은 비어 있어서 별 보드와 꼭대기 캡이 들어가고,
아래쪽 목걸이가 별 보드의 두 다리 밑을 받쳐서 위로 빠지지 않는다.
"""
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
PINS, PIN_R, PIN_L = ((0, 15.7), (-11, -15.9), (11, -15.9)), .975, 4.3          # 필라멘트 토막 자리, 구멍 반지름과 깊이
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


def build():
    """앞쪽 반쪽 (y > 0, 나무 좌표). 뒤쪽은 이것을 180도 돌린 것이다."""
    out, inn = pillow(); cube = lambda x0, x1, y0, y1, z0, z1: Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0)); width = lambda z: g.HALF.intersection(box(0, z - .3, 60, z + .3)).bounds[2]
    up = lambda s: s.rotate((90, 0, 0)).scale((1, -1, 1)).translate((0, 0, CZ)); z0, z1 = COLLAR; top = max(z for r, z in g.HALF.exterior.coords) + CAP_TOP; boss = Manifold(); hole = Manifold()
    for x, y in PINS:
        boss += Manifold.cylinder(40, 2.9, 2.9, 48).translate((x, y, 0)); hole += Manifold.cylinder(PIN_L + .5, PIN_R, PIN_R, 32).translate((x, y, -.5)) + Manifold.cylinder(.8, PIN_R + .55, PIN_R, 32).translate((x, y, -.01))
    O = up(out); b = up(out - inn) + (O ^ (up(boss) + cube(-4, 4, -1, 4.5, top + .2, 190) + cube(-9, 9, -1, 30, z0, z1)))          # 필라멘트 기둥, 캡이 들썩이지 않게 위에서 누르는 턱, 목걸이
    b -= cube(-3.5, 3.5, -2, 5.1, z0 - 1, z1 + 1) + cube(-5.5, 5.5, -2, 1.15, z0 - 1, z1 + 1)                                              # 목걸이의 속. 별 보드의 목은 지나가고 그 위의 다리는 걸린다
    b -= Manifold.cylinder(z0 - 124 + .01, width(124) + .9, width(z0) + .9, 64).translate((0, 0, 124)) + up(hole)                          # 나무가 들어오는 아래 구멍
    return max((b ^ cube(-60, 60, 0, 60, 100, 200)).decompose(), key=lambda s: s.volume()).simplify(.015)


def tm(s): m = s.to_mesh(); return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=True)


def add(out):
    """hw/Print/star.stl(찍는 방향: 맞닿는 면이 바닥)과, 조립 그림과 검사에 쓰는 앞뒤 두 쪽을 더한다."""
    tmp = pathlib.Path(tempfile.gettempdir()); s = build(); m = tm(s); assert m.is_watertight, "별 덮개가 닫히지 않음"; bed = m.copy(); bed.apply_transform([[1, 0, 0, 0], [0, 0, -1, CZ], [0, 1, 0, 0], [0, 0, 0, 1]]); bed.export(out / "star.stl")
    info = json.loads((out / "parts.json").read_text(encoding="utf8")); info["star"] = dict(color="star", count=2, cm3=round(s.volume() / 1000, 2), size=[round(float(v), 1) for v in bed.extents]); (out / "parts.json").write_text(json.dumps(info, indent=1), encoding="utf8")
    both = [("star0", m), ("star1", tm(s.rotate((0, 0, 180))))]; f = tmp / "christmasmtree_asm.json"
    if f.exists(): d = [p for p in json.loads(f.read_text()) if not p["name"].startswith("star")]; f.write_text(json.dumps(d + [dict(name=n, c=(.95, .82, .45), v=q.vertices.round(4).ravel().tolist(), t=q.faces.ravel().tolist()) for n, q in both]))
    f = out / "mesh.json"; d = [p for p in json.loads(f.read_text()) if not p["n"].startswith("star")]; q = s.simplify(.08)          # 미리보기용 성긴 모형
    f.write_text(json.dumps(d + [dict(n=f"star{i}", c=(.95, .80, .42), v=w.vertices.round(2).ravel().tolist(), t=w.faces.ravel().tolist()) for i, w in enumerate((tm(q), tm(q.rotate((0, 0, 180)))))], separators=(",", ":"))); print(f"star               2개   {' x '.join(f'{v:.1f}' for v in bed.extents)} mm  {s.volume() / 1000:.1f} cm3")


if __name__ == "__main__": add(pathlib.Path(__file__).resolve().parent.parent / "hw/Print")
