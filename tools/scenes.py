"""문서에 넣는 그림을 Blender로 그린다: 배경이 투명한 png와 이름표 자리 labels.json. pictures.py가 불러 sim/*.jpg로 다듬는다.

보드는 KiCad에서 내보낸 실제 모형(부품, 구리, 글자 포함)이고, 3D 출력물은 print_parts.py --glb가 조립해 놓은 모형이다.
좌표는 mm, z = 0은 받침 보드 윗면. 앞(산타 창문)이 +y이다.
"""
import json, math, pathlib, sys, tempfile
import bpy, bmesh
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

arg = sys.argv[sys.argv.index("--") + 1:]; OUT, GLB = pathlib.Path(arg[0]), pathlib.Path(arg[1]); TMP = pathlib.Path(tempfile.gettempdir())
PACK = {p["name"]: p for p in json.loads((TMP / "christmasmtree_asm.json").read_text())}; D = json.loads((TMP / "christmasmtree_leds.json").read_text()); S, T = .01, D["T"]
COL = dict(red=((.50, .016, .022), .45, 0), white=((.60, .61, .64), .6, 0), liner=((.70, .70, .70), .6, 0), rim=((.80, .50, .13), .33, .7), core=((.68, .69, .72), .55, 0), battery=((.02, .12, .48), .35, 0), steel=((.62, .63, .65), .3, .9), black=((.025, .025, .03), .45, 0), blue=((.03, .16, .55), .45, 0), ball=((.95, .95, .93), .25, 0),
           snow=((.70, .75, .81), .75, 0), orn=((.93, .93, .91), .35, 0), glue=((.70, .86, 1), .08, 0), window=((.80, .84, .90), .6, 0), table=((.92, .92, .93), .7, 0), arrow=((.90, .10, .05), .5, 0), grey=((.34, .36, .39), .5, 0), gift0=((.42, .015, .02), .5, 0), gift1=((.02, .16, .06), .5, 0), gift2=((.70, .62, .50), .5, 0),
           wr=((.75, .03, .03), .5, 0), wk=((.03, .03, .03), .5, 0), wb=((.03, .15, .65), .5, 0), wp=((.85, .35, .45), .5, 0), wy=((.90, .65, .05), .5, 0), wo=((.90, .28, .03), .5, 0), film=((.88, .80, .60), .5, 0), plastic=((.88, .86, .80), .5, 0), fr4=((.45, .47, .28), .7, 0))
SHOP = {"plinth": "white", "lid": "white", "battery0": "black", "core": "core", "pot": "red", "liner": "liner", "rim": "rim", "snow": "snow", "clamp": "rim", "plug": "rim", "neck": "rim", "button": "rim", "switch": "rim", "battery": "battery", "window": "window", "plate1r": "red", "plate2r": "red", "plate3r": "red", "plate": "rim"}
LABELS = {}


def reset():
    global sc, MAT, MESH
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; MAT = {}; MESH = {}


def mat(n):
    if n not in MAT:
        c, r, m = COL[n]; q = bpy.data.materials.new(n); q.use_nodes = True; b = q.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = m; MAT[n] = q
    return MAT[n]


def glow(n, c, e):
    if n not in MAT:
        q = bpy.data.materials.new(n); q.use_nodes = True; b = q.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = e; MAT[n] = q
    return MAT[n]


def mesh(name, v, t, m, M=Matrix()):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(S * c for c in p) for p in v], [], t); me.update(); me.materials.append(mat(m) if isinstance(m, str) else m); me.polygons.foreach_set("use_smooth", [m in ("orn", "ball")] * len(me.polygons)); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.matrix_world = M; return o


def pack(name, off=(0, 0, 0), m=None, M=None):
    p = PACK[name]; m = m or (f"gift{int(name[4]) % 3}" if name.startswith("gift") else "orn" if name.startswith("orn") else next(v for k, v in SHOP.items() if name.startswith(k)))
    return mesh(name, [p["v"][i:i + 3] for i in range(0, len(p["v"]), 3)], [p["t"][i:i + 3] for i in range(0, len(p["t"]), 3)], m, (M or Matrix()) if M is not None else Matrix.Translation(Vector(off) * S))


def box(m, x0, x1, y0, y1, z0, z1, M=Matrix()): v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]; return mesh("b", v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, M)


def cylinder(m, r, a, b, M=Matrix(), n=48, r2=None):
    """a에서 b까지 (mm)."""
    a, b = Vector(a), Vector(b); Q = (b - a).to_track_quat("Z", "Y").to_matrix(); L = (b - a).length; r2 = r if r2 is None else r2; v = [tuple(a + Q @ Vector((q * math.cos(i * math.tau / n), q * math.sin(i * math.tau / n), z))) for q, z in ((r, 0), (r2, L)) for i in range(n)]
    o = mesh("cyl", v, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))], m, M)
    for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    return o


def plate(m, polys, M, h):
    """2D 다각형을 M의 xy평면에 두께 h로."""
    cu = bpy.data.curves.new("p", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = h / 2 * S
    for a, holes in polys:
        for r in [a] + holes:
            s = cu.splines.new("POLY"); s.points.add(len(r) - 1); s.use_cyclic_u = True
            for q, (x, y) in zip(s.points, r): q.co = (x * S, y * S, 0, 1)
    cu.materials.append(mat(m) if isinstance(m, str) else m); o = bpy.data.objects.new("p", cu); sc.collection.objects.link(o); o.matrix_world = M; return o


def pcb(name, M, tint=None):
    """KiCad 보드 모형. 처음 부를 때 한 덩어리로 합치고 재질을 손본다. 원점: 날개는 중심축과 z = 0, 받침은 가운데와 윗면."""
    if name not in MESH:
        d = np.load(GLB / f"{name}.npz"); keys = [k[1:] for k in d.files if k[0] == "v"]; n = np.cumsum([0] + [len(d["v" + k]) for k in keys]); v = np.vstack([d["v" + k] for k in keys]) - (0, 0, 1.55 if name.startswith("Base") else .755); f = np.vstack([d["f" + k] + o for k, o in zip(keys, n)]); me = bpy.data.meshes.new(name); me.vertices.add(len(v)); me.vertices.foreach_set("co", (v * S).astype(np.float32).ravel()); me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 3, dtype=np.int32)); me.update(calc_edges=True); me.polygons.foreach_set("material_index", np.repeat(np.arange(len(keys)), [len(d["f" + k]) for k in keys]).astype(np.int32))
        for k in keys:
            c = [int(q) / 255 for q in k.split("_")]; q = bpy.data.materials.new(k); q.use_nodes = True; b = q.node_tree.nodes["Principled BSDF"]; lin = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]; rough, metal, alpha = .42, 0, 1
            if max(c) - min(c) > .3 and c[2] < .05 and c[0] > .6 or k in ("127_127_127", "128_128_128"): lin, rough, metal = (.78, .80, .83), .26, 1                                            # 드러난 구리를 덮은 주석(무연 HASL)
            elif c[1] > c[0] * 1.8 and c[1] > c[2] * 1.2 and c[1] < .3 and k != "5_81_8": lin, rough, alpha = (.004, .085, .028), .32, .90                                          # 초록 마스크
            elif abs(c[0] - .42) < .06 and abs(c[1] - .45) < .06 and c[2] < .4: lin, rough = (.16, .17, .07), .7                                                                              # 보드 속
            elif min(c) > .95: rough = .6                                                                                                                                                  # 흰 글자
            elif max(c) - min(c) < .06 and .68 < c[0] < .90 or .75 < c[0] < .97 and .2 < c[2] < .75 and c[0] - c[2] > .25: metal, rough = .95, .32                                                # 은색과 금색 금속
            b.inputs["Base Color"].default_value = (*lin, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Alpha"].default_value = alpha; me.materials.append(q)
        me.validate(); MESH[name] = me
    o = bpy.data.objects.new(name, MESH[name]); sc.collection.objects.link(o); o.matrix_world = M; return o


def frame(j, s=1, d=0, up=0, out=0):
    """날개 j의 면 좌표계: x = 바깥쪽, y = 위, z = 면에서 나오는 쪽 (s = -1이면 앞면, 1이면 뒷면)."""
    a = math.radians(60 * j); u, n = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)); p = (n * s * d + Vector((0, 0, up)) + u * out) * S; return Matrix(((u.x, 0, n.x * s, p.x), (u.y, 0, n.y * s, p.y), (0, 1, 0, p.z), (0, 0, 0, 1)))


def wing(j, up=0, caps=False, skip=None, out=0):
    """날개 j. 보드의 앞면(F)은 시계 방향 쪽(-n)을 본다."""
    a = math.radians(60 * j); u, n = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)); p = (Vector((0, 0, up)) + u * out) * S; pcb("Tree", Matrix(((u.x, 0, -n.x, p.x), (u.y, 0, -n.y, p.y), (0, 1, 0, p.z), (0, 0, 0, 1))))
    if caps:
        for s in (1, -1):
            for q in range(len(D["big"])):
                if (j, s, q) != skip: pack(f"ornament{j}{s}{q}", u * out + Vector((0, 0, up)))


def base(up=0): pcb("Base", Matrix.Translation((0, 0, up * S)))


def windows(up=0, out=0, only=range(6), lit=False):
    for k in only:
        a = math.radians(30 + 60 * k); u, w = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)); d = u * out + Vector((0, 0, up)); pack(f"window{k + 1}", d, glow("sky", (.10, .20, .62), 1.3) if lit else None); o = (u * 45.1 + w * (-D["W"] / 2) + Vector((0, 0, -33.95)) + d) * S; F = lambda h: Matrix(((w.x, 0, u.x, o.x + u.x * h * S), (w.y, 0, u.y, o.y + u.y * h * S), (0, 1, 0, o.z), (0, 0, 0, 1)))
        plate("black", D["panels"][k]["dark"], F(0), .1)
        if D["panels"][k]["nose"]: plate(glow("nose", (1, .01, .005), 10) if lit else "wr", D["panels"][k]["nose"], F(.1), .1)
        if lit and D["panels"][k]["bright"]: plate(glow("moon", (1, .78, .42), 3.5), D["panels"][k]["bright"], F(.02), .1)


def cell(off=(0, 0, 0)):
    """알맹이 18650 하나. 왼쪽이 -극."""
    M = Matrix.Translation((Vector(off) + Vector((0, 0, -48.7))) * S); return [cylinder("battery", 9.3, (-31.3, 0, 0), (32.6, 0, 0), M), cylinder("steel", 8.7, (-31.5, 0, 0), (-31.3, 0, 0), M), cylinder("film", 8.9, (32.6, 0, 0), (32.8, 0, 0), M), cylinder("steel", 3.2, (32.8, 0, 0), (33.6, 0, 0), M)]


def holder(off=(0, 0, 0)):
    """엎어 놓은 한 칸짜리 홀더와 -극 용수철."""
    o = Vector(off); wire("steel", [o + Vector((-36.2 + .075 * i, 4.2 * math.cos(i * .45), -48.7 + 4.2 * math.sin(i * .45))) for i in range(64)], .4); box("steel", 34.9, 35.2, -4, 4, -52, -45, Matrix.Translation(o * S)); return pack("battery0", off)


def battery(off=(0, 0, 0)): holder(off); cell(off)


def leads(up=0, plug=0, which=(-1, 1)):
    """홀더의 전선이 화분 가운데를 지나 받침 보드의 구멍으로 올라와 J2에 꽂힌 모습. up은 보드를 든 높이, plug는 점퍼핀을 뺀 거리, which는 그릴 전선(-1이 빨강)."""
    for s, m, x in [q for q in ((-1, "wr", 37.3), (1, "wk", -38.1)) if q[0] in which]:               # 빨강(+)이 v가 작은 쪽
        v = -2.4 + 1.27 * s; h = Vector(sec(5, 11.6, -2.4 + .8 * s)); e = Vector(sec(5, 13.9 - plug, v, up + 1.45)); k = 1 if x > 0 else -1; wire(m, [(x, -8.8, -40.4), (x + 2.6 * k, -8.9, -40.4), (x + 1.5 * k, -13, -40.2), (x * .6, -13.2, -40), (4 + 5 * k, -13, -39.6), (5 + 3 * k, -10, -33), (h.x, h.y, -20), (h.x, h.y, up - 6), (h.x, h.y, up + 1.2), tuple(Vector(sec(5, 11.2 - plug, v, up + 3.4))), tuple(e)], .62)
        M = Matrix.Translation(Vector(sec(5, 20.9 - plug, v, up + 1.45)) * S) @ Matrix.Rotation(math.radians(330), 4, "Z"); box("black", -7, 7, -1.2, 1.2, -1.2, 1.2, M); box("steel", 7, 13, -.32, .32, -.32, .32, M); box(m, -7.6, -6.9, -.6, .6, -.6, .6, M)


def wire(m, pts, r=.6):
    cu = bpy.data.curves.new("w", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r * S; s = cu.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True; s.order_u = 4
    for q, p in zip(s.points, pts): q.co = (*(c * S for c in p), 1)
    cu.materials.append(mat(m)); sc.collection.objects.link(bpy.data.objects.new("w", cu))


def arrow(p, length=16, r=1.3, d=(0, 0, -1)):
    """p에서 d 방향으로 길이 length인 화살표 (mm)."""
    z = Vector(d).normalized(); e = Vector(p) + z * (length - 4.5 * r); cylinder("arrow", r, p, e); cylinder("arrow", 2.6 * r, e, Vector(p) + z * length, r2=.02)


def bolt(p, up=False):
    """M3 x 10 렌치볼트. p는 머리 밑면의 가운데, up이면 아래에서 위로 박힌다."""
    d = 1 if up else -1; x, y, z = p; cylinder("steel", 1.5, p, (x, y, z + 10 * d)); cylinder("steel", 2.75, p, (x, y, z - 3 * d)); cylinder("black", 1.45, (x, y, z - 2.9 * d), (x, y, z - 3.04 * d), n=6)


LIDB = (0, 18.6, -58.3); RIM, FOOT = (0, 3, 4, 5), (0, 2, 4); post = lambda k, z: (43.8 * math.cos(math.radians(60 * k)), 43.8 * math.sin(math.radians(60 * k)), z)          # 금테와 받침단을 조이는 모서리


def cut(objs, x0=0):
    """x > x0인 쪽을 잘라 낸다. 잘린 면도 채운다."""
    k = box("white", x0, 400, -400, 400, -400, 400); k.hide_render = True
    for o in objs:
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=.002 * S); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free(); m = o.modifiers.new("cut", "BOOLEAN"); m.object = k; m.operation = "DIFFERENCE"; m.solver = "EXACT"


def slice_pcb(o, x0):
    """보드 모형은 조각이 많아 그냥 잘라 낸다(잘린 면을 채우지 않는다)."""
    o.data = o.data.copy(); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(x0 * S, 0, 0), plane_no=(1, 0, 0), clear_outer=True); bm.to_mesh(o.data); bm.free()


def gpu():
    pr = bpy.context.preferences.addons["cycles"].preferences
    for t in ("OPTIX", "CUDA"):
        try: pr.compute_device_type = t; pr.get_devices(); [setattr(d, "use", True) for d in pr.devices]; sc.cycles.device = "GPU"; break
        except Exception: pass


def shoot(name, cam, aim, lens=60, size=(1300, 1000), floor=None, labels=None, ortho=None, up="Y", bg=(.95, .955, .965), power=1.0, samples=128, dark=False):
    """labels: {열쇠: (x, y, z)}. 사진 속 자리(왼쪽 위가 0, 0)를 labels.json에 남긴다."""
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.02, .024, .045, 1) if dark else (*bg, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9 if dark else .72
    A, C = Vector(aim) * S, Vector(cam) * S; f = (A - C).normalized(); rt = f.cross(Vector((0, 0, 1))); rt = rt.normalized() if rt.length > .01 else Vector((1, 0, 0)); u = rt.cross(f); dist = (A - C).length
    for a, b, d, e, sz in ((.9, 1.0, -.2, 1.0, 1.0), (-1.1, .5, -.3, .45, 1.0), (.1, .9, 1.2, .5, 1.0)):                                     # 카메라 기준 오른쪽 위, 왼쪽, 뒤쪽 위
        l = bpy.data.lights.new("a", "AREA"); l.energy = e * power * 13 * dist * dist * (.25 if dark else 1); l.size = sz * dist * .9; o = bpy.data.objects.new("a", l); sc.collection.objects.link(o); o.location = A + (rt * a + u * b + f * d) * dist; o.rotation_euler = (A - o.location).to_track_quat("-Z", "Y").to_euler()
    if floor is not None: bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, floor * S)); bpy.context.object.is_shadow_catcher = True
    c = bpy.data.cameras.new("c"); c.lens = lens; c.clip_start = .01; c.clip_end = 200; o = bpy.data.objects.new("c", c); sc.collection.objects.link(o); sc.camera = o; o.location = C; o.rotation_euler = f.to_track_quat("-Z", up).to_euler()
    if ortho: c.type = "ORTHO"; c.ortho_scale = ortho * S
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = size
    gpu()
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy" if dark else "AgX - Medium High Contrast"; sc.view_settings.exposure = 0 if dark else .3; sc.render.film_transparent = not dark; sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"; sc.render.filepath = str(OUT / f"{name}.png"); bpy.context.view_layer.update(); L = {}
    for k, p in (labels or {}).items(): q = world_to_camera_view(sc, o, Vector(p) * S); L[k] = [round(q.x, 4), round(1 - q.y, 4)]
    LABELS[name] = dict(size=list(size), pts=L); bpy.ops.render.render(write_still=True); print("SCENE", name, flush=True)


sec = lambda k, u, v=0, z=0: (u * math.cos(math.radians(30 + 60 * k)) - v * math.sin(math.radians(30 + 60 * k)), u * math.sin(math.radians(30 + 60 * k)) + v * math.cos(math.radians(30 + 60 * k)), z)
PL = json.loads((GLB / "placement.json").read_text())["place"]; at = lambda r, z=2.0: (PL[r][0], -PL[r][1], z)          # 받침 보드 부품의 자리
wp = lambda j, r, z, d=0: (r * math.cos(math.radians(60 * j)) - d * math.sin(math.radians(60 * j)), r * math.sin(math.radians(60 * j)) + d * math.cos(math.radians(60 * j)), z)


# ---------- 보드
def wing_front():
    pcb("Tree", Matrix()); small = min(D["small"], key=lambda q: math.dist(q[:2], (33, 60))); big = D["big"]
    shoot("wing_front", (24, 78, 420), (24, 78, 0), size=(640, 1900), ortho=162, labels=dict(star=(5.6, 148, 2), big=(*big[2][:2], 2), small=(small[0], small[1], 1), trim=(9, 59, 1), sign=(10, 74, 1), snow=(29.4, 39.8, 1), head=(15.5, 10, 2), pins=(11.7, 4.5, 2), edge=(2.6, 45, 1)), up="Y", bg=(1, 1, 1))


def wing_back():
    pcb("Tree", Matrix()); shoot("wing_back", (24, 78, -420), (24, 78, 0), size=(640, 1900), ortho=162, up="Y", bg=(1, 1, 1))


def wing_close():
    pcb("Tree", Matrix()); shoot("wing_close", (64, -12, 92), (22, 40, 0), 62, (1500, 1000), labels=dict(big=(*D["big"][1][:2], 2)), up="Y", bg=(1, 1, 1))


GOLD = json.loads((GLB / "gold.json").read_text(encoding="utf8"))["side"]
def autograph(l): P = [q for s in GOLD[l]["sign"] for q in s]; x, y = zip(*P); return (min(x) + max(x)) / 2, -(min(y) + max(y)) / 2          # 사인의 가운데. 배선을 다시 하면 자리가 옮겨진다


def sign_front(): x, y = autograph(0); pcb("Tree", Matrix()); shoot("sign_front", (x + 3, y - 26, 54), (x + .5, y, 0), 78, (1200, 840), up="Y", bg=(1, 1, 1))
def sign_back(): x, y = autograph(1); pcb("Tree", Matrix()); shoot("sign_back", (x - 3, y + 26, -54), (x + .5, y, 0), 78, (1200, 840), up="Y", bg=(1, 1, 1))
def sign_base(): pcb("Base", Matrix.Rotation(math.pi, 4, "X")); shoot("sign_base", (6, 108, 92), (0, 25, 0), 78, (1200, 840), floor=0, bg=(1, 1, 1))
def sign_plate(): whole(); shoot("sign_plate", sec(2, 185, -26, 26), sec(2, 49, 0, -3), 78, (1200, 840), floor=-61.7, bg=(1, 1, 1))
def sign_plinth(): whole(); shoot("sign_plinth", sec(4, 190, 26, -14), sec(4, 44.5, 0, -47), 78, (1200, 840), floor=-61.7, bg=(1, 1, 1))
def sign_lid(): whole(); shoot("sign_lid", (-10, 60, -215), (-2, 2, -61.5), 78, (1200, 840), up="Y", bg=(1, 1, 1))


def base_top():
    """부품이 모두 있는 면을 바로 위에서."""
    pcb("Base", Matrix()); L = {r: at(r) for r in ("U4", "J1", "J2", "U1", "BZ1", "SW1", "SW2", "SW3", "U3", "D2", "D16", "D1", "U2", "U5", "Q1", "Q2", "Q3", "Q5", "Q6", "Q7")}; L["lamp"] = at("D12"); L["lamp2"] = at("D8"); L["core"] = (0, 0, 0); L["hole"] = sec(5, 12.8, -2.0); L["socket"] = at("J3", 8.5); L["screw"] = (43.8, 0, 0)
    shoot("base_top", (0, 0, 420), (0, 0, 0), size=(1500, 1330), ortho=106, labels=L, up="Y", bg=(1, 1, 1))


def base_iso(): base(); shoot("base_iso", (60, -190, 150), (0, 0, 2), 62, (1500, 1000), floor=-2, labels=dict(socket=wp(5, 15.5, 8.5, -2), J2=at("J2", 2.5), hole=sec(5, 12.8, -2.0), J1=at("J1", 3)), bg=(1, 1, 1))


def base_bottom(): pcb("Base", Matrix.Rotation(math.pi, 4, "X")); shoot("base_bottom", (-50, 190, 170), (0, 0, 2), 62, (1500, 1050), floor=0, labels=dict(lamp=tuple(a * b for a, b in zip(sec(1, 32.6, 13.8, -1.6), (1, -1, -1))), sign=tuple(a * b for a, b in zip(sec(4, 24.5, 0, -1.6), (1, -1, -1)))), bg=(1, 1, 1))


def panels():
    """JLCPCB가 보내 주는 모습."""
    pcb("Tree_panel", Matrix.Translation((-.62, 0, 0))); pcb("Base", Matrix.Translation((1.02, .46, .02))); pcb("Base", Matrix.Translation((1.02, -.52, .10)) @ Matrix.Rotation(math.pi, 4, "Y")); shoot("panels", (0, -520, 640), (4, -8, 0), 68, (1900, 1300), floor=-6, bg=(1, 1, 1), labels=dict(tree=(-62, 0, 2), top=(102, 46, 8), bottom=(102, -52, 8)))


# ---------- 다 된 모습
def electronics(up=0): base(up); [wing(j, up) for j in range(6)]


def soldered(): pack("core"); electronics(); shoot("soldered", (150, -400, 190), (0, 0, 68), 74, (1200, 1500), floor=-9, labels=dict(wing=wp(4, 30, 60), core=(0, -3, 24), head=wp(5, 15.5, 10, -3.3), socket=wp(5, 15.5, 5, -3.3), base=(0, -42.8, -.8), esp=sec(1, 32, 0, 3)), bg=(1, 1, 1))


def whole(rotate=True, lit=False):
    for n in PACK:
        if n.startswith(("받침", "소켓", "헤더", "트리", "window", "battery")): continue
        pack(n)
    windows(lit=lit); electronics(); [bolt(post(k, -41.5), True) for k in FOOT]; bolt(LIDB, True)


def views():
    for n, az, el in (("front", 90, 8), ("right", 30, 8), ("back", 270, 8), ("left", 150, 8), ("iso", 62, 28)):
        reset(); whole(); a, e = math.radians(az), math.radians(el); d = 640; shoot(f"view_{n}", (d * math.cos(e) * math.cos(a), d * math.cos(e) * math.sin(a), 48 + d * math.sin(e)), (0, 0, 48), 82, (900, 1500), floor=-61.7, bg=(1, 1, 1), labels=dict(star=(0, 0, 147), neck=(0, 0, 135.7), santa=sec(1, 45, 8, -20), usb=sec(4, 49, 0, 1.7), btn=sec(0, 49, 0, 1), sw=sec(3, 49, 0, .8), flake=sec(1, 44.5, 0, -49), plate=sec(1, 49, 14, -.6), sign=sec(2, 49, 0, -.6), sign2=sec(4, 44.5, 0, -49), plate3=sec(5, 49, 0, -.6), snow=sec(1, 24, 0, 19), gift=sec(1, 28, 0, 22), plug=(45 * math.cos(math.radians(az - 30)), 45 * math.sin(math.radians(az - 30)), 12), sign3=sec(2, 49, 12, -.6)))
    reset(); whole(); shoot("view_top", (0, 1, 700), (0, 0, 0), size=(1200, 1200), ortho=126, up="Y", floor=-61.7, bg=(1, 1, 1))
    reset(); whole(); shoot("view_bottom", (0, 1, -700), (0, 0, 0), size=(1200, 1200), ortho=126, up="Y", bg=(1, 1, 1), labels=dict(foot=sec(0, 39, 0, -61), screw=(43.8, 0, -61), sign=(0, 9, -61)))


def exploded():
    pack("plinth", (0, 0, -40)); holder((0, 0, -8)); cell((0, 0, -66)); pack("lid", (0, 0, -84)); bolt((0, 18.6, -160), True); pack("pot", (0, 0, 14)); windows(14, 26); pack("liner", (0, 0, 56)); base(82); pack("core", (0, 0, 100))
    for j in range(6): wing(j, 128, True, None, 22)
    for k in range(6): a = math.radians(60 * k + 30); pack(f"snow{k}", (34 * math.cos(a), 34 * math.sin(a), 98)); pack(f"gift{k}", (34 * math.cos(a), 34 * math.sin(a), 112))
    for n in ("rim", "button0", "button1", "switch", "plate1r", "plate1g", "plate2r", "plate2g", "plate3r", "plate3g"): pack(n, (0, 0, 330))
    for k in range(6): pack(f"clamp{k}", (0, 0, 352)); pack(f"plug{k}", (0, 0, 392))
    [bolt(post(k, 376)) for k in RIM]; [bolt(post(k, -112), True) for k in FOOT]; bolt((0, 0, 68), True)
    for i in (0, 1): pack(f"neck{i}", (0, 0, 172))
    shoot("exploded", (330, 1180, 420), (0, 0, 122), 72, (1400, 2400), bg=(1, 1, 1), labels=dict(plinth=(46, 5, -90), holder=(33, 0, -50), cell=(20, 0, -114), lid=(30, 8, -145), pot=(46, 10, -5), window=sec(0, 71, 0, -5), liner=(26, 10, 46), base=(48, 0, 81), core=(3.5, 0, 150), wing=wp(0, 55, 190), orn=wp(0, D["big"][0][0] + 22, D["big"][0][1] + 128, 5), snow=sec(0, 58, 0, 112), rim=(49, 5, 334), plate=sec(1, 49, 0, 329), clamp=(43.8, 0, 360), bolt=(43.8, 0, 377), plug=(43.8, 0, 404), bolt2=(43.8, 0, -113), neck=(5, 0, 308), button=sec(0, 46, 3, 331)))


def cutaway(name="cutaway", lit=False):
    """옆에서 반을 잘라 본 모습. 앞(산타)이 왼쪽."""
    o = [pack(n) for n in ("plinth", "pot", "liner", "rim", "lid")] + [pack(f"snow{k}") for k in range(6)] + [pack("battery0"), cylinder("battery", 9.3, (-31.3, 0, -48.7), (32.6, 0, -48.7))]; cut(o); pack("core"); bolt((0, 0, -1.6), True)
    for j in (2, 3, 4): wing(j, 0, True)
    for k in (1, 2, 3, 4): windows(only=[k], lit=lit)
    slice_pcb(pcb("Base", Matrix()), .5)
    for k in (3, 2, 4): pack(f"plug{k}"); pack(f"clamp{k}")
    for i in (0, 1): pack(f"neck{i}")
    leads(which=(1,)); lm = [sec(1, 32.6, 13.8, -1.6), sec(4, 35.5, -13, -1.6)]
    if lit:
        ray = bpy.data.materials.new("ray"); ray.use_nodes = True; b = ray.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (1, .62, .15, 1); b.inputs["Emission Color"].default_value = (1, .62, .15, 1); b.inputs["Emission Strength"].default_value = .7; b.inputs["Alpha"].default_value = .30
        for k, v in ((1, 13.8), (2, -13), (2, 13), (3, -13), (3, 13), (4, -13)):
            p = sec(k, 32.6 if k == 1 else 35.5, v, -1.75); cylinder(glow("lamp", (1, .72, .30), 16), 2.1, p, (p[0], p[1], p[2] - .12))
            if k in (1, 4):                                           # 램프에서 창으로 퍼지는 빛
                w = [sec(k, 43.0, a, z) for a, z in ((1.0 if v > 0 else -1.0, -8), (21 * (1 if v > 0 else -1), -8), (21 * (1 if v > 0 else -1), -33), (1.0 if v > 0 else -1.0, -33))]; mesh("ray", [p] + w, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)], ray)
    L = dict(wing=wp(3, 30, 60), core=(3.9, 0, 45), socket=wp(2, 15.5, 5, 2), base=(1, 20, -.8), lamp=lm[0], lamp2=lm[1], window=(0, 44.2, -22), window4=(0, -44.2, -22), liner=(0, 29.4, -25), battery=(0, 3, -48), holder=(0, 9.9, -41), lid=(0, -5, -60.5), plinth=(0, 43.4, -56), pot=(0, 44, -36), rim=(0, 46.5, 5), snow=(0, 30, 10), usb=at("J1", 2), esp=(0, 30, 2))
    shoot(name, (520, 60, 46) if not lit else (400, 60, 6), (0, 0, 26) if not lit else (0, 0, -20), 60 if not lit else 112, (1600, 2000) if not lit else (1700, 1000), bg=(1, 1, 1), labels=L, power=.8)


# ---------- 조립 순서
def step_plinth():
    """받침단에 홀더를 엎어 넣고 전선을 위로 뺀 모습. 배터리는 아직 없다."""
    pack("plinth"); pack("lid"); holder()
    for s, m, x in ((-1, "wr", 37.3), (1, "wk", -38.1)): k = 1 if x > 0 else -1; wire(m, [(x, -8.8, -40.4), (x + 3 * k, -8.9, -40.2), (x + 1.5 * k, -13.4, -39.6), (x * .55, -13.6, -38), (7 * k, -13, -32), (3 * k, -10, -20), (2.2 * k, -8, -4)], .62); box("black", 2.2 * k - 1.2, 2.2 * k + 1.2, -9.2, -6.8, -4, 10); box("steel", 2.2 * k - .32, 2.2 * k + .32, -8.32, -7.68, 10, 16)
    shoot("step_plinth", (-70, -225, 170), (0, 2, -40), 60, (1400, 1060), floor=-61.5, labels=dict(battery=(-20, 0, -38.5), wall=(-22, -12, -50), post=(43.8, 0, -38), wires=(2.2, -8, 2), black=(-2.2, -8, 0), lidpost=(0, 18.6, -46.6)), bg=(1, 1, 1))


def step_cell():
    """다 조립한 트리를 눕혀 놓고 밑에서 배터리를 넣고 뚜껑을 닫는 모습."""
    for n in ("plinth", "pot", "liner", "rim"): pack(n)
    windows(); holder(); [bolt(post(k, -41.5), True) for k in FOOT]; cell((0, 0, -34)); pack("lid", (0, 4, -52)); bolt((0, 22.6, -132), True); arrow((-46, 0, -92), 20, 1.4, (0, 0, 1)); arrow((14, 24, -134), 20, 1.4, (0, 0, 1))
    shoot("step_cell", (150, -300, -330), (0, 2, -74), 66, (1400, 1250), up="Y", labels=dict(cell=(10, -9, -83), lid=(-24, -6, -113), bolt=(0, 22.6, -134), spring=(-34, 0, -57), hook=(0, -11, -110), hole=(0, 18.6, -61)), bg=(1, 1, 1))


def step_pot(): pack("plinth"); pack("pot"); pack("liner"); windows(only=[0, 2, 3, 4, 5]); windows(32, 0, [1]); arrow((0, 62, 34), 18, 1.2); shoot("step_pot", (105, 270, 130), (0, 0, -18), 62, (1300, 1000), floor=-61.5, labels=dict(liner=(10, 26, -2), window=sec(1, 45, 0, 10), pot=sec(0, 46, 20, -10), rib=(30, 18, -4)), bg=(1, 1, 1))


def step_board():
    """받침 보드를 얹기 전에 전선을 구멍으로 빼서 위에서 꽂는 모습."""
    pack("plinth"); pack("pot"); pack("liner"); windows(); base(30); leads(30); a = math.radians(330); arrow((58, 14, 34), 18, 1.2); shoot("step_board", (210, -270, 220), (0, 0, 2), 62, (1300, 1150), floor=-61.5, labels=dict(hole=sec(5, 11, -4.2, 30), J2=sec(5, 33, -2.4, 32.6), plug=sec(5, 18, -3.7, 32.7), plug2=sec(5, 20, -1.1, 32.7), antenna=sec(1, 41, 0, 31), usb=at("J1", 33)), bg=(1, 1, 1))


def step_pins():
    """홀더의 점퍼핀을 소켓에 꽂는 순간. 보드에 + RED, - BLACK이 적혀 있다."""
    base(); leads(0, 9)
    shoot("step_pins", sec(5, 92, 14, 74), sec(5, 23, -2.4, 0), 84, (1400, 1000), labels=dict(red=sec(5, 16, -3.7, 2.6), black=sec(5, 12, -1.1, 2.6), J2=sec(5, 33, -2.4, 2.6), plus=sec(5, 24.6, -10.4, 0), minus=sec(5, 24.4, 6.6, 0), hole=sec(5, 10.9, .1, 0)), bg=(1, 1, 1))


def step_core():
    """보드 가운데에 기둥을 세우고 밑에서 나사로 조인다."""
    base(); pack("core", (0, 0, 26)); arrow((13, 0, 60), 20, 1.1); bolt((0, 0, -23), True); arrow((9, 0, -34), 14, .9, (0, 0, 1)); shoot("step_core", (95, -280, 70), (0, 0, 32), 62, (900, 1150), labels=dict(core=(4, 0, 80), groove=(0, -3.9, 62), screw=(0, 0, -25), socket=wp(5, 15.5, 8, -2)), bg=(1, 1, 1))


CAM = (60, -420, 220)
def insert(n):
    base(); pack("core"); order = [4, 5, 3, 0, 2, 1]; [wing(j, 0, True) for j in order[:n]]; j = order[n]; wing(j, 58, True); arrow(wp(j, 24, 63, -4), 22, 1.6); arrow(wp(j, 24, 63, 4), 22, 1.6)
    shoot(f"step_wing{n + 1}", CAM, (0, 0, 100), 54, (800, 1250), floor=-9, labels=dict(hold=wp(j, 20, 73), groove=wp(j, 3, 70), socket=wp(j, 15.5, 8.5, -2)), bg=(1, 1, 1))


def edge(): base(); pack("core"); wing(0, 11.5); arrow((28, 0, 34), 15, .9); shoot("step_edge", (34, -92, 40), (14, 0, 13), 66, (1400, 950), floor=-2, labels=dict(head=(15.5, -3.3, 21.4), pins=(11.7, -2.05, 16.5), socket=(15.5, -3.3, 4.5), core=(3, -3, 30), foot=(4, -6, 4)), bg=(1, 1, 1))


def cap():
    """동그란 덮개를 LED에 씌우는 모습. 바깥 가지의 큰 덮개 하나만 떼어 놓는다."""
    q = 0; x, z = D["big"][q]; wing(0, 0, True, (0, -1, q)); pack(f"ornament0-1{q}", (0, -12, 0)); arrow((x, -28, z), 12, .5, (0, 1, 0))
    back = PACK[f"ornament0-1{q}"]; v = [Vector(back["v"][i:i + 3]) - Vector((x, -T / 2, z)) for i in range(0, len(back["v"]), 3)]; v = [(x + 13 - a.x, -16 - a.y, z + 17 + a.z) for a in v]; mesh("back", v, [back["t"][i:i + 3] for i in range(0, len(back["t"]), 3)], "orn")          # 뒷면을 보여 주는 덮개 하나 더
    shoot("step_cap", (x + 105, -165, z + 62), (x + 1, -6, z + 5), 118, (1400, 950), labels=dict(led=(x, -2.4, z), cap=(x, -16, z + 3), back=(x + 13, -16, z + 17)), bg=(1, 1, 1))


def lower(snow=True):
    for n in ("plinth", "pot", "liner", "core"): pack(n)
    windows(); base(); [wing(j, 0, True) for j in range(6)]; [pack(f"neck{i}") for i in (0, 1)]


def step_snow():
    lower(); [pack(f"snow{k}") for k in (0, 1, 2, 3, 4)]; a = math.radians(330); d = Vector((math.cos(a), math.sin(a), 0)); pack("snow5", d * 46); arrow(d * 112 + Vector((0, 0, 11)), 22, 1.5, -d); shoot("step_snow", (330, -330, 190), (10, -6, 18), 62, (1200, 1150), floor=-61.5, labels=dict(snow=tuple(d * 70 + Vector((0, 0, 14)))), bg=(1, 1, 1))


def step_rim():
    lower(); [pack(f"snow{k}") for k in range(6)]
    for n in ("rim", "button0", "button1", "switch", "plate1r", "plate1g", "plate2r", "plate2g", "plate3r", "plate3g"): pack(n, (0, 0, 42))
    for k in RIM: pack(f"clamp{k}", (0, 0, 62)); bolt(post(k, 97))
    arrow((56, -20, 40), 24, 1.5); shoot("step_rim", (150, -420, 170), (0, 0, 22), 60, (1100, 1250), floor=-61.5, labels=dict(rim=(30, -38, 46), screw=(43.8, 0, 99), clamp=(43.8, 0, 68), usb=sec(4, 49, 0, 43.7)), bg=(1, 1, 1))


def step_key():
    """금테 나사 바로 위에는 가지가 있어서, 육각렌치의 짧은 쪽을 꽂고 긴 쪽을 눕혀 돌린다."""
    lower(); [pack(f"snow{k}") for k in range(6)]; [pack(f"gift{k}") for k in range(6)]
    for n in ("rim", "button0", "button1", "switch", "plate1r", "plate1g", "plate2r", "plate2g", "plate3r", "plate3g"): pack(n)
    [pack(f"clamp{k}") for k in range(6)]; [bolt(post(k, 2.4)) for k in RIM]; a = math.radians(-28); u = Vector((math.cos(a), math.sin(a), 0)); p = Vector(post(0, 4.1)); e = p + Vector((0, 0, 16.6)); cylinder("black", 1.42, p, e - Vector((0, 0, 2.4)), n=6); q = [e + Vector((0, 0, -2.4)), e + u * .7 + Vector((0, 0, -.7)), e + u * 2.4]; [cylinder("black", 1.42, i, j, n=24) for i, j in zip(q, q[1:])]; cylinder("black", 1.42, e + u * 2.4, e + u * 56, n=6)
    shoot("step_key", (235, -245, 95), (36, -6, 22), 92, (1400, 1050), floor=-61.5, labels=dict(key=tuple(e + u * 34), bough=(43, 0, 30), clamp=(45.5, -4.5, 9.5), bolt=post(0, 5.4)), bg=(1, 1, 1))


def hero(name, az, el=9, dist=640, aim=(0, 0, 45), lens=72, size=(1100, 1500), bokeh=True, fstop=.9):
    """불 켜진 모습."""
    import random; random.seed(4); COL2 = dict(COL); COL.update(snow=((.86, .89, .95), .8, 0), red=((.30, .015, .02), .5, 0), white=((.80, .81, .83), .6, 0), rim=((.75, .47, .12), .32, .75)); hot = {}
    for n in PACK:
        if n.startswith(("받침", "소켓", "헤더", "트리", "window", "battery", "ornament")): continue
        pack(n)
    for n, c in D["orn"].items(): pack(n, m=glow("orn" + str(c), c, 1.6))
    electronics(); windows(lit=True); W2, G2, D2 = glow("warm", (1, .42, .10), 38), glow("gold2", (1, .40, .06), 22), glow("dim", (1, .42, .10), 9)
    for j in range(6):
        for s in (1, -1):
            for x, z, star in D["small"]: r = .72; m = G2 if star else W2 if random.random() < .45 else D2; box(m, x - r, x + r, z - r, z + r, 0, .06, frame(j, s, T / 2 + .86))
    COL.update(COL2); COL["wood"] = ((.15, .075, .035), .38, 0); bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -61.5 * S)); bpy.context.object.data.materials.append(mat("wood"))
    wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.030, .020, .022, 1); wd.node_tree.nodes["Background"].inputs[1].default_value = 1.6
    a0 = math.radians(az); turn = Matrix.Rotation(a0 - math.radians(76), 4, "Z")
    for loc, e, sz, c in (((3.5, 5.5, 4.5), 330, 3, (1, .86, .70)), ((-5, -2, 3), 170, 3, (.55, .68, 1)), ((-3, 4.5, 1.2), 150, 2, (1, .75, .5))):
        l = bpy.data.lights.new("a", "AREA"); l.energy = e; l.size = sz; l.color = c; o = bpy.data.objects.new("a", l); sc.collection.objects.link(o); o.location = turn @ Vector(loc); o.rotation_euler = (Vector((0, 0, .5)) - o.location).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = lens; A = Vector(aim) * S; e = math.radians(el); d = dist * S
    co.location = A + Vector((d * math.cos(e) * math.cos(a0), d * math.cos(e) * math.sin(a0), d * math.sin(e))); f = (A - co.location).normalized(); co.rotation_euler = f.to_track_quat("-Z", "Y").to_euler(); cam.dof.use_dof = True; cam.dof.focus_distance = d - .45; cam.dof.aperture_fstop = fstop; rt = f.cross(Vector((0, 0, 1))).normalized(); up = rt.cross(f); C = [(1, .45, .12), (1, .60, .25), (1, .16, .07), (.20, .75, .28), (1, .50, .16)]
    for i in range(34 if bokeh else 0):                               # 뒤쪽에 흐린 불빛 방울
        far = random.uniform(15, 24); x, y = random.uniform(-.21, .21) * far, random.uniform(.075, .24) * far; bpy.ops.mesh.primitive_circle_add(vertices=40, radius=random.uniform(.010, .021) * far, fill_type="NGON", location=co.location + f * far + rt * x + up * y); o = bpy.context.object; o.rotation_euler = f.to_track_quat("Z", "Y").to_euler(); o.data.materials.append(glow(f"bokeh{i % 5}", C[i % 5], .32))
    sc.render.engine = "CYCLES"; sc.cycles.samples = 200; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = size; gpu(); sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"; sc.render.image_settings.file_format = "PNG"; sc.render.filepath = str(OUT / f"{name}.png"); LABELS[name] = dict(size=list(size), pts={}); bpy.ops.render.render(write_still=True); print("SCENE", name, flush=True)


SCENES = dict(hero=lambda: hero("hero", 104, 9, 560), hero_back=lambda: hero("hero_back", 222, 12, 560), hero_close=lambda: hero("hero_close", 112, 4, 330, (0, 2, -12), 72, (1500, 1050), False, 2.2), wing_front=wing_front, wing_back=wing_back, wing_close=wing_close, sign_front=sign_front, sign_back=sign_back, sign_base=sign_base, sign_plate=sign_plate, sign_plinth=sign_plinth, sign_lid=sign_lid, base_top=base_top, base_iso=base_iso, base_bottom=base_bottom, panels=panels, soldered=soldered, views=views, exploded=exploded, cutaway=cutaway, lantern=lambda: cutaway("lantern", True),
              step_plinth=step_plinth, step_pot=step_pot, step_board=step_board, step_core=step_core, insert1=lambda: insert(0), insert2=lambda: insert(2), insert3=lambda: insert(5), edge=edge, cap=cap, step_snow=step_snow, step_rim=step_rim, step_key=step_key, step_cell=step_cell, step_pins=step_pins)
for n in arg[2:] or SCENES: reset(); SCENES[n]()
f = OUT / "labels.json"; old = json.loads(f.read_text()) if f.exists() else {}; f.write_text(json.dumps({**old, **LABELS}))
