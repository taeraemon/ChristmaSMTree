"""트리 날개 보드의 모양과 LED 자리. 3D 미리보기, 회로도, PCB, 문서가 모두 이 값을 쓴다.

같은 날개 보드 6장을 중심 기둥의 홈에 60도마다 하나씩 꽂으면 나무가 된다.
좌표는 mm. r = 중심축에서 바깥쪽, z = 받침 보드 윗면에서 위쪽. KiCad에서는 x = +-r, y = -z.
"""
import math, random
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union

T = 1.6                     # 보드 두께
FIT = 0.15                  # 홈 한쪽 여유
EDGE = round(T / 2 / math.tan(math.radians(30)) + FIT, 2)          # 안쪽 가장자리의 r. 여섯 장이 축 둘레에서 서로 닿지 않는 최솟값 + 여유
EDGE_CORE, CORE_TOP, CORE_R = 2.6, 74.0, 3.9                         # 기둥 홈에 들어가는 아래쪽 가장자리의 r, 기둥 꼭대기 높이, 기둥 바깥 반지름
# 받침과 잇는 핀헤더 4핀. 날개 앞면에 눕혀 붙인 수 헤더(KH-2.54PH-1X4P-L13.5-WT)를 받침 윗면의 암 소켓(몸통 8.5 mm, 다리까지 8.8 mm)에 위에서 꽂는다
RC = 15.5                   # 핀헤더 중심의 r. 1번 핀이 안쪽
PITCH, SOCKET_H = 2.54, 8.8
Z0 = 9.2                    # 날개 아래 끝의 높이. 소켓이 0.2 높게 와도 닿지 않아서, 세게 눌러도 힘이 납땜이 아니라 중심 기둥에 걸린다
HEAD_BACK = 6.48            # 헤더 몸통 아랫면(보드 끝과 맞춘다)에서 패드 중심까지
HEAD_Y = T / 2 + 1.25       # 보드 가운데 면에서 핀 중심까지. 앞면 쪽
PIN_NET = ["DIN", "GND", "VLED", "GND"]                                  # 1~4번 핀
PIN_R = [round(RC + (i - 1.5) * PITCH, 3) for i in range(4)]
FOOT = (22.0, 18.2)         # 눈언덕 밑에 숨는 발: r, 윗면 높이
LIFT = 12.5                 # 핀헤더와 눈언덕 높이만큼 나무를 들어 올린 양
TRUNK = 6.5                 # 보이는 줄기 반폭
TOP, TOP_R = 126.0 + LIFT, 4.2        # 나무 꼭대기 (별 바로 아래 목)
STAR = (134.5 + LIFT, 12.6, 5.9)       # 별: 중심 z, 바깥 반지름, 안쪽 반지름
HEIGHT = STAR[0] + STAR[1]
# 가지: 끝 (r, z), 그 위쪽 곡선이 시작하는 목 (r, z). 아래에서 위로
BOUGHS = [((r, z + LIFT), (a, b + LIFT)) for (r, z), (a, b) in [((46.0, 16.5), (19.5, 45.5)), ((39.0, 41.0), (16.5, 68.0)), ((31.5, 63.5), (13.0, 88.0)),
          ((24.0, 83.5), (9.5, 106.0)), ((16.5, 101.5), (TOP_R, 126.0))]]
# 오너먼트(5050 LED) 자리
BIG = [(r, z + LIFT) for r, z in [(33.5, 21.0), (17.0, 33.0), (27.0, 45.5), (10.5, 56.0), (20.5, 68.0), (9.8, 77.5), (13.8, 88.0)]]
CAP_D = [10.4, 9.0, 7.6]      # v1.0에서 큰 LED에 씌우던 동그란 덮개의 지름. 덮개는 없앴지만 날개 보드의 은장식(gold.py)이 이 자리를 비켜 그려져 있어 값을 남긴다
STARS = [(5.6, 135.6 + LIFT)]   # 별 속 LED
SEED = 7                   # 꼬마전구를 흩뿌리는 난수. 배선이 깨끗하게 풀리는 값을 골랐다
SMALL = 28                  # 반쪽 한 면의 꼬마전구(2020 LED) 수


def bez(p0, p1, p2, p3, n=24):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = map(np.array, (p0, p1, p2, p3))
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3).tolist()


def star_shape():
    c, a, b = STAR; return Polygon([((a if i % 2 == 0 else b) * math.sin(i * math.pi / 5), c + (a if i % 2 == 0 else b) * math.cos(i * math.pi / 5)) for i in range(10)])


def _half():
    """오른쪽 반쪽. 가지 윗면은 안으로 휘어 끝이 들리고, 아랫면은 눈 무게로 처진 물결 모양이다."""
    parts = [box(0, Z0, FOOT[0], FOOT[1])]
    parts.append(Polygon([(0, FOOT[1] - 1), (FOOT[0] - 6, FOOT[1] - 1)] + bez((FOOT[0] - 6, FOOT[1]), (9, FOOT[1] + .2), (TRUNK, FOOT[1] + 1), (TRUNK, FOOT[1] + 5)) + [(TRUNK, 30 + LIFT), (0, 30 + LIFT)]))
    for i, ((R, z), (nr, nz)) in enumerate(BOUGHS):
        L = R - nr
        up = bez((nr, nz), (nr + .16 * L, z + .50 * (nz - z)), (R - .46 * L, z + 5.2), (R, z + 4.6))
        inner = TRUNK if i == 0 else BOUGHS[i - 1][1][0] - 1.5
        k = max(2, round((R - inner) / 9.5)); xs = np.linspace(R - .6, inner, k + 1); low = []
        for a, b in zip(xs, xs[1:]):                                  # 아랫면 물결. 안쪽으로 갈수록 조금 올라간다
            za, zb = (z + 1.2 + 2.6 * ((R - q) / (R - inner)) for q in (a, b)); w = a - b
            low += [(a - w * t, za + (zb - za) * t - (.30 * w) * math.sin(math.pi * t) ** .8) for t in np.linspace(0, 1, 14)[(0 if not low else 1):]]
        parts.append(Polygon([(0, nz)] + up + low + [(0, low[-1][1])]).buffer(0))
    p = unary_union(parts)
    body = p.intersection(box(-1, -5, 60, TOP))
    soft = body.buffer(.9, 16).buffer(-1.8, 16).buffer(.9, 16)          # 안쪽 모서리 0.9 mm, 튀어나온 끝도 둥글게 (라우터 날)
    soft = soft.union(star_shape().intersection(box(0, TOP - 4, 60, HEIGHT)).union(box(0, TOP - 2, TOP_R, TOP + 4))).buffer(.7, 16).buffer(-1.4, 16).buffer(.7, 16)
    d = EDGE_CORE - EDGE; inner = Polygon([(EDGE_CORE, -10), (60, -10), (60, HEIGHT + 1), (EDGE, HEIGHT + 1), (EDGE, CORE_TOP + d), (EDGE_CORE, CORE_TOP)]); return soft.intersection(inner).simplify(.02)


HALF = _half()


def outline():
    """오른쪽 반쪽의 꼭짓점 (r, z)."""
    return [(round(x, 3), round(y, 3)) for x, y in HALF.exterior.coords[:-1]]


def bough_edges():
    """눈이 쌓이는 가지 윗면의 선들."""
    out = []
    for (R, z), (nr, nz) in BOUGHS:
        L = R - nr; out.append(LineString(bez((nr, nz), (nr + .16 * L, z + .50 * (nz - z)), (R - .46 * L, z + 5.2), (R, z + 4.6), 60)))
    return out


def snow(seed=7):
    """가지 윗면에 소복이 쌓인 눈 (흰 실크). 크기가 다른 동그라미를 이어 만든다."""
    rnd = random.Random(seed); blobs = []
    for e in bough_edges():
        d = e.length * .30
        while d < e.length:
            k = d / e.length; p = e.interpolate(d); r = (1.0 + 1.5 * k) * rnd.uniform(.75, 1.15)
            blobs.append(Point(p.x, p.y - .2).buffer(r, 12)); d += r * 1.05
    s = unary_union(blobs).difference(box(0, TOP - 4, 60, HEIGHT))
    s = s.intersection(HALF.buffer(-.35)).buffer(-.15).buffer(.15)
    return [q for q in getattr(s, "geoms", [s]) if q.area > .6]


def star_silk():
    """별 전체를 흰 실크로 칠한다. 안의 LED를 금색으로 켜면 별이 빛난다."""
    return HALF.buffer(-.35).intersection(star_shape().buffer(.2))


def leds():
    """반쪽 한 면의 LED [(r, z, 'S' 또는 'B')], 데이터 순서대로 (아래에서 위로)."""
    rnd = random.Random(SEED); ok = HALF.buffer(-4.45); big = []; fit = HALF.buffer(-1.95); pts = [(q.x, q.y, "S") for q in (nearest_points(fit, Point(p))[0] for p in STARS)]
    for p in BIG:                                                      # 큰 LED와 둥근 덮개가 들어가는 가장 가까운 자리로 옮긴다
        q = nearest_points(ok, Point(p))[0]; big.append((q.x, q.y, "B"))
    inner = HALF.buffer(-2.35).intersection(box(5.4, 12 + LIFT, 60, TOP - 6))
    far = lambda p, d: all(math.dist(p, q[:2]) >= d + (1.7 if q[2] == "B" else 0) for q in pts + big)
    ring = max(getattr(inner, "geoms", [inner]), key=lambda q: q.area).exterior
    # 1) 가지 끝과 처진 아랫면을 따라 줄전구
    for i, ((R, z), _) in enumerate(BOUGHS):
        d0 = ring.project(Point(R - 3, z + 1)); d = d0; step = 0
        cand = [d0 + s * k * .5 for k in range(0, 90) for s in (1, -1)]
        for d in cand:
            p = ring.interpolate(d % ring.length)
            if z - 4 < p.y < z + 8 and p.x > 9 and far((p.x, p.y), 7.2): pts.append((p.x, p.y, "S"))
    # 2) 안쪽은 별처럼 불규칙하게 채운다
    x0, y0, x1, y1 = inner.bounds; best = None
    pool = [(rnd.uniform(x0, x1), rnd.uniform(y0, y1)) for _ in range(6000)]; pool = [p for p in pool if inner.contains(Point(p))]
    while len(pts) < SMALL:
        p = max(pool, key=lambda p: min(math.dist(p, q[:2]) - (1.7 if q[2] == "B" else 0) for q in pts + big) + .25 * rnd.random())
        if not far(p, 5.2): break
        pts.append((*p, "S"))
    return chain([(round(x, 2), round(y, 2), k) for x, y, k in pts[:SMALL] + big])


def chain(p):
    """탭에서 시작해 꼭대기에서 끝나는 짧은 길 (2-opt). 보드 밖을 지나는 이음은 벌점을 준다."""
    safe = HALF.buffer(-1.2); n = len(p); solid = [Point(q[:2]).buffer(1.9 if q[2] == "S" else 4.3) for q in p]
    cost = {}
    def c(a, b):
        if (a, b) not in cost:
            s = LineString([p[a][:2], p[b][:2]]); o = s.difference(safe).length; cost[a, b] = cost[b, a] = s.length + 6 * o + sum(10 for k, q in enumerate(solid) if k not in (a, b) and q.intersects(s))
        return cost[a, b]
    # 홈 벽 쪽 LED부터 시작한다. 바깥쪽부터 시작하면 데이터선이 줄기를 가로질러 GND를 끊는다
    start = min(range(n), key=lambda i: math.dist(p[i][:2], (3, 26 + LIFT))); end = max(range(n), key=lambda i: p[i][1])
    mid = sorted((i for i in range(n) if i not in (start, end)), key=lambda i: p[i][1]); o = [start] + mid + [end]
    M = [[c(a, b) if a != b else 0 for b in range(n)] for a in range(n)]
    total = lambda q: sum(M[a][b] for a, b in zip(q, q[1:])) + 25 * len(crossings([p[k] for k in q]))

    def improve(o):
        imp = True
        while imp:
            imp = False
            for i in range(1, n - 2):
                for j in range(i + 1, n - 1):
                    if M[o[i - 1]][o[j]] + M[o[i]][o[j + 1]] < M[o[i - 1]][o[i]] + M[o[j]][o[j + 1]] - 1e-6: o[i:j + 1] = o[i:j + 1][::-1]; imp = True
            for i in range(1, n - 1):                                 # 한 개씩 옮겨 보기
                q = o[:i] + o[i + 1:]; gain = M[o[i - 1]][o[i]] + M[o[i]][o[i + 1]] - M[o[i - 1]][o[i + 1]]
                j = min(range(1, n - 1), key=lambda j: M[q[j - 1]][o[i]] + M[o[i]][q[j]] - M[q[j - 1]][q[j]])
                if M[q[j - 1]][o[i]] + M[o[i]][q[j]] - M[q[j - 1]][q[j]] < gain - 1e-6: q.insert(j, o[i]); o = q; imp = True
        return o
    o = improve(o); best = total(o); rnd = random.Random(3)
    for _ in range(500):                                              # 길을 조금 섞었다가 다시 줄이기
        a, b, d = sorted(rnd.sample(range(1, n - 1), 3)); q = improve(o[:a] + o[b:d] + o[a:b] + o[d:]); k = total(q)
        if k < best - 1e-6: o, best = q, k
    return [p[i] for i in o]


def cap_room(r):
    """마주 보는 면과의 가운데를 넘지 않는 최대 반지름."""
    return r * math.sin(math.radians(30)) - T / 2 * math.cos(math.radians(30)) - .25


def caps(L):
    """은장식이 비켜 갈 동그라미의 크기 번호(0 큰 것 ~ 2 작은 것). 바깥 가지일수록 크게."""
    out = []
    for r, z, k in L:
        if k != "B": continue
        i = 0 if r > 24 else 1 if r > 14 else 2
        while i < 2 and CAP_D[i] / 2 > cap_room(r): i += 1
        assert CAP_D[i] / 2 <= cap_room(r), ("마주 보는 면과 부딪힘", r, z, cap_room(r))
        out.append(i)
    return out


def crossings(q):
    """데이터 순서에서 서로 엇갈리는 이음의 수."""
    s = [LineString([a[:2], b[:2]]) for a, b in zip(q, q[1:])]; return [(i + 1, j + 1) for j in range(len(s)) for i in range(j - 1) if s[i].crosses(s[j])]


if __name__ == "__main__":
    L = leds(); n = len(L); b = HALF.bounds
    print("wing %.1f x %.1f mm, area %.0f mm2, inner edge %.2f / %.2f" % (b[2] - b[0], b[3] - b[1], HALF.area, EDGE_CORE, EDGE), "valid", HALF.is_valid, HALF.geom_type)
    print("LED per half side", n, "(small %d, big %d)" % (sum(q[2] == "S" for q in L), sum(q[2] == "B" for q in L)), "| tree", n * 12)
    print("edge: small %.2f big %.2f" % tuple(min(HALF.exterior.distance(Point(q[:2])) for q in L if q[2] == k) for k in "SB"))
    print("pitch %.2f" % min(math.dist(a[:2], q[:2]) for i, a in enumerate(L) for q in L[:i]), "| snow pieces", len(snow()))
    print("crossings", crossings(L), "| outside", [i + 1 for i, (a, b) in enumerate(zip(L, L[1:])) if not HALF.buffer(-.6).contains(LineString([a[:2], b[:2]]))])
    print("caps", caps(L))
    print("min big-big %.1f" % min(math.dist(a[:2], b[:2]) for i, a in enumerate(L) for b in L[:i] if a[2] == b[2] == "B"))
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, sys
    if len(sys.argv) > 1:
        f, a = plt.subplots(figsize=(7, 9));
        for m in (1,):
            x, y = zip(*outline()); a.fill([m * q for q in x], y, color="#1c6b3c")
            for s in snow() + [star_silk()]: x, y = s.exterior.xy; a.fill([m * q for q in x], y, color="w")
            a.plot([m * q[0] for q in L], [q[1] for q in L], "-", color="#8fd0a6", lw=.6)
            for r, z, k in L: a.add_patch(plt.Circle((m * r, z), 1.1 if k == "S" else 4.2, color="#ffc36b" if k == "S" else "#d9363e"))
        a.set_aspect("equal"); a.set_facecolor("#11151c"); f.savefig(sys.argv[1], dpi=110, bbox_inches="tight")
