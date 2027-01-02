"""문서에 넣는 그림을 Blender로 그린다: 배경이 투명한 png와 이름표 자리 labels.json. pictures.py가 불러 01_Documents/src/figures/*.jpg로 다듬는다.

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
           snow=((.70, .75, .81), .75, 0), star=((.90, .87, .76), .5, 0), rubber=((.05, .05, .055), .8, 0), tape=((.95, .62, .08), .45, 0), glue=((.70, .86, 1), .08, 0), window=((.80, .84, .90), .6, 0), table=((.92, .92, .93), .7, 0), arrow=((.90, .10, .05), .5, 0), grey=((.34, .36, .39), .5, 0), gift0=((.42, .015, .02), .5, 0), gift1=((.80, .50, .13), .33, .7), gift2=((.72, .74, .78), .6, 0),
           wr=((.75, .03, .03), .5, 0), wk=((.03, .03, .03), .5, 0), wb=((.03, .15, .65), .5, 0), wp=((.85, .35, .45), .5, 0), wy=((.90, .65, .05), .5, 0), wo=((.90, .28, .03), .5, 0), film=((.88, .80, .60), .5, 0), plastic=((.88, .86, .80), .5, 0), fr4=((.45, .47, .28), .7, 0))
SHOP = {"plinth": "white", "lid": "white", "battery0": "black", "core": "core", "pot": "red", "liner": "liner", "rim": "rim", "snow": "snow", "plug": "rim", "cap": "rim", "knob": "rim", "keysr": "red", "keysg": "rim", "powerr": "red", "powerg": "rim", "usbr": "red", "usbg": "rim", "usbc": "rim", "star": "star", "battery": "battery", "window": "window", "plate1r": "red", "plate2r": "red", "plate3r": "red", "plate": "rim"}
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
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(S * c for c in p) for p in v], [], t); me.update(); me.materials.append(mat(m) if isinstance(m, str) else m); me.polygons.foreach_set("use_smooth", [m == "ball"] * len(me.polygons)); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.matrix_world = M; return o


def pack(name, off=(0, 0, 0), m=None, M=None):
    p = PACK[name]; m = m or (f"gift{int(name[4]) % 3}" if name.startswith("gift") else next(v for k, v in SHOP.items() if name.startswith(k)))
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


def wing(j, up=0, out=0):
    """날개 j. 보드의 앞면(F)은 시계 방향 쪽(-n)을 본다."""
    a = math.radians(60 * j); u, n = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)); p = (Vector((0, 0, up)) + u * out) * S; pcb("Tree", Matrix(((u.x, 0, -n.x, p.x), (u.y, 0, -n.y, p.y), (0, 1, 0, p.z), (0, 0, 0, 1))))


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
    cu = bpy.data.curves.new("w", "CURVE"); cu.dimensions = "3D"; cu.use_fill_caps = True; cu.bevel_depth = r * S; s = cu.splines.new("NURBS"); s.points.add(len(pts) - 1); s.use_endpoint_u = True; s.order_u = 4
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


def shoot(name, cam, aim, lens=60, size=(1300, 1000), floor=None, labels=None, ortho=None, up="Y", bg=(.95, .955, .965), power=1.0, samples=128, dark=False, roll=0):
    """labels: {열쇠: (x, y, z)}. 사진 속 자리(왼쪽 위가 0, 0)를 labels.json에 남긴다."""
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.02, .024, .045, 1) if dark else (*bg, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .9 if dark else .72
    A, C = Vector(aim) * S, Vector(cam) * S; f = (A - C).normalized(); rt = f.cross(Vector((0, 0, 1))); rt = rt.normalized() if rt.length > .01 else Vector((1, 0, 0)); u = rt.cross(f); dist = (A - C).length
    for a, b, d, e, sz in ((.9, 1.0, -.2, 1.0, 1.0), (-1.1, .5, -.3, .45, 1.0), (.1, .9, 1.2, .5, 1.0)):                                     # 카메라 기준 오른쪽 위, 왼쪽, 뒤쪽 위
        l = bpy.data.lights.new("a", "AREA"); l.energy = e * power * 13 * dist * dist * (.25 if dark else 1); l.size = sz * dist * .9; o = bpy.data.objects.new("a", l); sc.collection.objects.link(o); o.location = A + (rt * a + u * b + f * d) * dist; o.rotation_euler = (A - o.location).to_track_quat("-Z", "Y").to_euler()
    if floor is not None: bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, floor * S)); bpy.context.object.is_shadow_catcher = True
    c = bpy.data.cameras.new("c"); c.lens = lens; c.clip_start = .01; c.clip_end = 200; o = bpy.data.objects.new("c", c); sc.collection.objects.link(o); sc.camera = o; o.location = C; o.rotation_euler = (f.to_track_quat("-Z", up).to_matrix() @ Matrix.Rotation(math.radians(roll), 3, "Z")).to_euler()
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
        reset(); whole(); a, e = math.radians(az), math.radians(el); d = 640; shoot(f"view_{n}", (d * math.cos(e) * math.cos(a), d * math.cos(e) * math.sin(a), 48 + d * math.sin(e)), (0, 0, 48), 82, (900, 1500), floor=-61.7, bg=(1, 1, 1), labels=dict(star=(0, 0, 147), santa=sec(1, 45, 8, -20), usb=sec(4, 49, 0, 1.7), btn=sec(0, 49, 0, 1), sw=sec(3, 49, 0, .8), flake=sec(1, 44.5, 0, -49), plate=sec(1, 49, 14, -.6), sign=sec(2, 49, 0, -.6), sign2=sec(4, 44.5, 0, -49), plate3=sec(5, 49, 0, -.6), snow=sec(1, 24, 0, 19), gift=sec(1, 28, 0, 22), plug=(45 * math.cos(math.radians(az - 30)), 45 * math.sin(math.radians(az - 30)), 12), sign3=sec(2, 49, 12, -.6)))
    reset(); whole(); shoot("view_top", (0, 1, 700), (0, 0, 0), size=(1200, 1200), ortho=126, up="Y", floor=-61.7, bg=(1, 1, 1))
    reset(); whole(); shoot("view_bottom", (0, 1, -700), (0, 0, 0), size=(1200, 1200), ortho=126, up="Y", bg=(1, 1, 1), labels=dict(foot=sec(0, 39, 0, -61), screw=(43.8, 0, -61), sign=(0, 9, -61)))


def exploded():
    pack("plinth", (0, 0, -40)); holder((0, 0, -8)); cell((0, 0, -66)); pack("lid", (0, 0, -84)); bolt((0, 18.6, -160), True); pack("pot", (0, 0, 14)); windows(14, 26); pack("liner", (0, 0, 56)); base(82); pack("core", (0, 0, 104)); pack("rim", (0, 0, 128)); pack("snow", (0, 0, 152))
    for j in range(6): wing(j, 208, 22)
    for k in range(6): pack(f"gift{k}", (0, 0, 166)); pack(f"plug{k}", (0, 0, 184))
    for n, k in (("keysr", 0), ("keysg", 0), ("plate1r", 1), ("plate1g", 1), ("plate2r", 2), ("plate2g", 2), ("powerr", 3), ("powerg", 3), ("usbc", 4), ("usbr", 4), ("usbg", 4), ("plate3r", 5), ("plate3g", 5)): pack(n, sec(k, 20, 0, 128))
    pack("knob", sec(3, 9, 0, 128)); [bolt(post(k, 176)) for k in RIM]; [bolt(post(k, -112), True) for k in FOOT]; bolt((0, 0, 68), True); pack("cap", (0, 0, 226)); pack("star0", (0, 34, 232)); pack("star1", (0, -34, 232))
    shoot("exploded", (330, 1180, 420), (0, 0, 122), 72, (1400, 2400), bg=(1, 1, 1), labels=dict(plinth=(46, 5, -90), holder=(33, 0, -50), cell=(20, 0, -114), lid=(30, 8, -145), pot=(46, 10, -5), window=sec(0, 71, 0, -5), liner=(26, 10, 46), base=(48, 0, 81), core=(3.5, 0, 168), wing=wp(0, 55, 270), snow=sec(0, 38, 0, 168), rim=sec(0, 46, 20, 133), plate=sec(1, 69, 0, 128), keys=sec(0, 69, 0, 128), bolt=(43.8, 0, 177), plug=(43.8, 0, 197), gift=sec(1, 28, 0, 190), bolt2=(43.8, 0, -113), cap=(4, 0, 382), star=(12, 40, 382)))


def cutaway(name="cutaway", lit=False):
    """옆에서 반을 잘라 본 모습. 앞(산타)이 왼쪽."""
    o = [pack(n) for n in ("plinth", "pot", "liner", "rim", "lid", "snow", "cap", "star0", "star1", "usbc", "usbr", "usbg")] + [pack("battery0"), cylinder("battery", 9.3, (-31.3, 0, -48.7), (32.6, 0, -48.7))]; cut(o); pack("core"); bolt((0, 0, -1.6), True)
    for j in (2, 3, 4): wing(j)
    for k in (1, 2, 3, 4): windows(only=[k], lit=lit)
    slice_pcb(pcb("Base", Matrix()), .5)
    for k in (3, 2, 4): pack(f"plug{k}")
    for k in (2, 3): pack(f"gift{k}")
    for n in ("powerr", "powerg", "knob", "plate2r", "plate2g"): pack(n)
    leads(which=(1,)); lm = [sec(1, 32.6, 13.8, -1.6), sec(4, 35.5, -13, -1.6)]
    if lit:
        ray = bpy.data.materials.new("ray"); ray.use_nodes = True; b = ray.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (1, .62, .15, 1); b.inputs["Emission Color"].default_value = (1, .62, .15, 1); b.inputs["Emission Strength"].default_value = .7; b.inputs["Alpha"].default_value = .30
        for k, v in ((1, 13.8), (2, -13), (2, 13), (3, -13), (3, 13), (4, -13)):
            p = sec(k, 32.6 if k == 1 else 35.5, v, -1.75); cylinder(glow("lamp", (1, .72, .30), 16), 2.1, p, (p[0], p[1], p[2] - .12))
            if k in (1, 4):                                           # 램프에서 창으로 퍼지는 빛
                w = [sec(k, 43.0, a, z) for a, z in ((1.0 if v > 0 else -1.0, -8), (21 * (1 if v > 0 else -1), -8), (21 * (1 if v > 0 else -1), -33), (1.0 if v > 0 else -1.0, -33))]; mesh("ray", [p] + w, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)], ray)
    L = dict(wing=wp(3, 30, 60), core=(3.9, 0, 45), socket=wp(2, 15.5, 5, 2), base=(1, 20, -.8), lamp=lm[0], lamp2=lm[1], window=(0, 44.2, -22), window4=(0, -44.2, -22), liner=(0, 29.4, -25), battery=(0, 3, -48), holder=(0, 9.9, -41), lid=(0, -5, -60.5), plinth=(0, 43.4, -56), pot=(0, 44, -36), rim=(0, 46.5, 5), snow=(0, 30, 16), star=(0, 12, 152), cap=(0, 3, 157), usb=at("J1", 2), esp=(0, 30, 2))
    shoot(name, (520, 60, 46) if not lit else (400, 60, 6), (0, 0, 26) if not lit else (0, 0, -20), 60 if not lit else 112, (1600, 2000) if not lit else (1700, 1000), bg=(1, 1, 1), labels=L, power=.8)


# ---------- 조립 설명서의 단계 그림. 한 장에 한 동작이고, 이미 끼운 것은 제자리에, 지금 끼울 것은 떨어뜨려 화살표와 함께 그린다
STEPS = []
def step(f): STEPS.append(f); return f
def view(name, az, el, dist, aim, lens=62, size=(1500, 1100), **k): a, e = math.radians(az), math.radians(el); A = Vector(aim); shoot(name, tuple(A + Vector((dist * math.cos(e) * math.cos(a), dist * math.cos(e) * math.sin(a), dist * math.sin(e)))), aim, lens, size, bg=(1, 1, 1), samples=96, **k)
def down(x, y, z, length=20, r=1.4): arrow((x, y, z + length), length, r)
def into(k, u, v, z, length=16, r=1.1): d = Vector(sec(k, 1, 0, 0)); arrow(Vector(sec(k, u + length, v, z)), length, r, -d)          # 밖에서 안으로


def tails(off=0, top=0):
    """홀더의 두 선이 가운데로 모여 위로 올라온 모습. off는 홀더를 든 높이, top은 핀 아래 끝의 높이."""
    for m, x in (("wr", 37.3), ("wk", -38.1)):
        k = 1 if x > 0 else -1; q = 3.0 * k; wire(m, [(x, -8.8, off - 40.4), (x + 3 * k, -8.9, off - 40.2), (x + 1.5 * k, -13.4, off - 39.6), (x * .55, -13.6, off - 38.5), (8 * k, -13, off - 35), (q, -9, off - 24 + .3 * (top + 24 - off)), (q, -8, off - 24 + .6 * (top + 24 - off)), (q, -8, top)], .62)
        box("black", q - 1.2, q + 1.2, -9.2, -6.8, top - .5, top + 13.5); box("steel", q - .32, q + .32, -8.32, -7.68, top + 13.5, top + 19.5)


def hexkey(p, az, flip=1, L=56, short=18):
    """2.5 mm ㄱ자 육각렌치. p는 볼트 머리의 구멍 바닥, az는 긴 쪽이 눕는 방향, flip이 -1이면 아래에서."""
    a = math.radians(az); u = Vector((math.cos(a), math.sin(a), 0)); p = Vector(p); e = p + Vector((0, 0, short * flip)); z = Vector((0, 0, flip)); q = [p, e - z * 2.4, e - z * .7 + u * .7, e + u * 2.4, e + u * L]
    for a, b in zip(q, q[1:]): cylinder("black", 1.42, a, b, n=6)


def build(n):
    """여기까지 조립한 모습. 1 받침단과 홀더, 2 화분, 3 반사통, 4 그림 창, 5 받침 보드와 중심 기둥, 6 금테, 7 눈언덕, 8 구슬과 선물, 9 스위치와 버튼, 이름판."""
    if n >= 1: pack("plinth"); holder()
    if n >= 2: pack("pot"); [bolt(post(k, -41.5), True) for k in FOOT]
    if n >= 3: pack("liner")
    if n >= 4: windows()
    if n >= 5: base(); pack("core"); leads()
    if n >= 6: pack("rim")
    if n >= 7: pack("snow"); [bolt(post(k, 3.8)) for k in RIM]
    if n >= 8: [pack(f"{q}{k}") for k in range(6) for q in ("plug", "gift")]
    if n >= 9: [pack(q) for q in ("knob", *KEYS)]
KEYS = ("powerr", "powerg", "keysr", "keysg", "usbc", "usbr", "usbg", "plate1r", "plate1g", "plate2r", "plate2g", "plate3r", "plate3g"); FLOOR = -61.7


def usb(off=0):
    """USB-C 플러그. off는 뽑아 놓은 거리."""
    M = Matrix.Translation(Vector(sec(4, 43 + off, 0, 1.65)) * S) @ Matrix.Rotation(math.radians(270), 4, "Z"); box("steel", -6.2, 1, -4.15, 4.15, -1.2, 1.2, M); box("black", 1, 23, -5.6, 5.6, -3.1, 3.1, M); wire("black", [sec(4, 65 + off, 0, 1.65), sec(4, 80 + off, 0, 1), sec(4, 96 + off, 4, -18), sec(4, 110 + off, 16, -50), sec(4, 130 + off, 40, -59.5)], 1.7)


@step
def step_holder(): pack("plinth"); holder((0, 0, 52)); tails(52, 62); down(-24, -4, -34, 22); down(24, -4, -34, 22); view("step_holder", 250, 32, 420, (0, 0, -12), floor=FLOOR, labels=dict(mouth=(-10, -10, -3), wires=(3, -8, 68), sign=sec(4, 44.5, 0, -49), wall=(20, -12, -47), corner=(37, -9, 11.6)))


@step
def step_pot(): pack("plinth"); holder(); tails(0, 56); pack("pot", (0, 0, 56)); down(44, -12, -6, 20); down(-44, -12, -6, 20); view("step_pot", 250, 30, 470, (0, 0, 2), floor=FLOOR, labels=dict(wires=(3, -8, 66), hole=(12, -4, 20), post=post(4, -38), pot=sec(4, 46.5, 0, 50)))


@step
def step_bolts3():
    """뒤집어 놓고 아래에서 볼트 3개."""
    pack("plinth"); pack("pot"); holder(); [bolt(post(k, -94 if k else -42), True) for k in FOOT]; [arrow((*post(k, 0)[:2], -88), 18, 1.3, (0, 0, 1)) for k in FOOT if k]; hexkey(post(0, -44.2), 20, -1, 24, 60); view("step_bolts3", 250, -38, 460, (0, 0, -56), roll=180, labels=dict(bolt=post(4, -96), key=post(0, -92), cell=(0, 0, -59), hole=post(2, -61.5)))


@step
def step_liner(): build(2); tails(0, 34); pack("liner", (0, 0, 52)); down(40, -14, 2, 18); down(-40, -14, 2, 18); view("step_liner", 250, 42, 440, (0, 0, 4), floor=FLOOR, labels=dict(liner=(26, -12, 48), wires=(3, -8, 44), rib=(0, -19, 27)))


def nose_at(): P = D["panels"][3]["nose"][0][0]; x, y = [(min(q) + max(q)) / 2 for q in zip(*P)]; return x - D["W"] / 2, y - 33.95
@step
def step_nose():
    """루돌프 창의 뒷면에서 빨간 코를 밀어 넣는다."""
    pack("window4"); v, z = nose_at(); d = Vector(sec(3, 1)); cylinder("wr", 1.95, sec(3, 21.7, v, z), sec(3, 22.0, v, z)); cylinder("wr", 1.25, sec(3, 22, v, z), sec(3, 23.3, v, z)); arrow(sec(3, 26, v, z), 13, .7, d); view("step_nose", 82, 22, 190, sec(3, 36, 0, -20), 78, (1400, 950), labels=dict(nose=sec(3, 21.7, v, z + 1.5), hole=sec(3, 43.6, v, z), back=sec(3, 43.4, 14, -12)))


@step
def step_windows(): build(3); tails(0, 12); windows(38); [down(*sec(k, 43.5, 15)[:2], -9, 12, 1.0) for k in range(6)]; view("step_windows", 90, 40, 480, (0, 0, -6), size=(1600, 1200), floor=FLOOR, labels={**{f"w{k + 1}": sec(k, 44, 0, 20) for k in range(6)}, "flake": sec(1, 44.5, 0, -49), "groove": sec(1, 44.2, -22, -7)})


@step
def step_core(): base(); pack("core", (0, 0, 34)); down(13, 0, 30, 22, 1.2); view("step_core", 312, 28, 330, (0, 0, 42), size=(1300, 1200), floor=-1.7, labels=dict(core=(3, -3, 90), notch=sec(5, 7.4, .5, 38), J2=sec(5, 32, -2.4, 2.7), socket=wp(4, 15.5, 8.5, -3), groove=(2, -3.6, 72)))


@step
def step_jig(): base(); pack("core"); pack("snow", (0, 0, 46)); down(50, -14, 20, 20, 1.2); down(-46, -20, 20, 20, 1.2); view("step_jig", 290, 26, 380, (0, 0, 36), size=(1400, 1100), floor=-1.7, labels=dict(snow=sec(4, 34, 0, 60), core=(3, -3, 76), slot=wp(5, 20, 64.5)))


@step
def step_corebolt(): base(); pack("core"); pack("snow"); bolt((0, 0, -26), True); arrow((-9, 3, -28), 18, 1.1, (0, 0, 1)); hexkey((0, 0, -27.5), -20, -1, 54, 22); view("step_corebolt", 285, -42, 330, (0, 0, -12), size=(1400, 1000), roll=180, labels=dict(bolt=(0, 0, -25), key=(20, -7, -49), hole=(0, 0, -1.6), snow=sec(4, 40, 0, 6)))


@step
def step_jigoff(): base(); pack("core"); bolt((0, 0, -1.6), True); pack("snow", (0, 0, 46)); arrow((54, -14, 22), 22, 1.3, (0, 0, 1)); arrow((-50, -20, 22), 22, 1.3, (0, 0, 1)); view("step_jigoff", 290, 26, 380, (0, 0, 36), size=(1400, 1100), floor=-1.7, labels=dict(snow=sec(4, 34, 0, 60), core=(3, -3, 76)))


@step
def step_wires():
    """홀더의 두 선이 보드의 네모 구멍으로 올라왔다. 아직 꽂지 않았다."""
    build(4); base(40); pack("core", (0, 0, 40)); c, s = math.cos(math.radians(58)), math.sin(math.radians(58))
    for q, m, x in ((-1, "wr", 37.3), (1, "wk", -38.1)):
        v = -2.4 + 1.5 * q; k = 1 if x > 0 else -1; h = Vector(sec(5, 11.8, -2.4 + .8 * q)); P = lambda t: sec(5, 13.5 + c * t, v, 45 + s * t); wire(m, [(x, -8.8, -40.4), (x + 2.6 * k, -8.9, -40.4), (x + 1.5 * k, -13, -40.2), (x * .6, -13.2, -40), (4 + 5 * k, -13, -39.6), (5 + 3 * k, -10, -33), (h.x, h.y, -20), (h.x, h.y, 34), (h.x, h.y, 41), P(-1), P(.5)], .62)
        M = Matrix.Translation(Vector(P(7)) * S) @ Matrix.Rotation(math.radians(330), 4, "Z") @ Matrix.Rotation(-math.radians(58), 4, "Y"); box("black", -7, 7, -1.2, 1.2, -1.2, 1.2, M); box("steel", 7, 13, -.32, .32, -.32, .32, M)
    arrow(sec(5, 15, 5, 4), 20, 1.1, (0, 0, 1)); view("step_wires", 316, 40, 270, (7, -7, 22), size=(1500, 1150), floor=FLOOR, labels=dict(hole=sec(5, 11.4, -4.6, 40), J2=sec(5, 33, -2.4, 42.6), red=sec(5, 17.2, -3.9, 51), black=sec(5, 18.8, -.9, 53.5), usb=at("J1", 43)))


@step
def step_pins(): base(); pack("core"); leads(0, 9); d = Vector(sec(5, 1)); arrow(sec(5, 14, 3.3, 3), 12, .75, d); view("step_pins", 318, 48, 125, sec(5, 21, -2.4, 0), 70, (1500, 1050), labels=dict(red=sec(5, 14, -3.7, 2.6), black=sec(5, 11, -1.1, 2.6), J2=sec(5, 33, -2.4, 2.6), plus=sec(5, 24.6, -10.4, 0), minus=sec(5, 24.4, 6.6, 0), hole=sec(5, 10.9, .1, 0)))


@step
def step_glue():
    """B-7000으로 두 핀을 소켓에 붙이고 은색 다리를 덮는다."""
    base(); pack("core"); leads()
    for v in (-3.7, -1.1): bpy.ops.mesh.primitive_uv_sphere_add(radius=1.9 * S, location=Vector(sec(5, 27.6, v, 1.9)) * S, scale=(1, .8, .8)); bpy.context.object.data.materials.append(mat("glue")); bpy.ops.object.shade_smooth()
    for i in range(4): bpy.ops.mesh.primitive_uv_sphere_add(radius=1.5 * S, location=Vector(sec(5, 38.2, -2.4 + 2.54 * (i - 1.5), .6)) * S, scale=(1, .9, .6)); bpy.context.object.data.materials.append(mat("glue")); bpy.ops.object.shade_smooth()
    view("step_glue", 318, 48, 125, sec(5, 27, -2.4, 0), 70, (1500, 1050), labels=dict(pins=sec(5, 27.4, -2.4, 3), legs=sec(5, 38.4, -2.4, 1)))


@step
def step_board(): build(4); base(26); pack("core", (0, 0, 26)); leads(26); down(50, -14, 0, 18); down(-46, -22, 0, 18); view("step_board", 262, 32, 470, (0, 0, 12), size=(1400, 1200), floor=FLOOR, labels=dict(usb=at("J1", 29), sign=sec(4, 44.5, 0, -49), cable=(8, -12, -3), lever=sec(3, 42.5, -.8, 26.8)))


@step
def step_rim(): build(5); pack("rim", (0, 0, 46)); down(54, -16, 8, 20); down(-52, -20, 8, 20); view("step_rim", 262, 34, 480, (0, 0, 18), size=(1400, 1200), floor=FLOOR, labels=dict(rim=sec(4, 49, -22, 47), usb=sec(4, 49, 0, 47.7), conn=at("J1", 2), core=(3, -3, 72)))


@step
def step_snow(): build(6); pack("snow", (0, 0, 44)); down(54, -16, 18, 20); down(-52, -20, 18, 20); view("step_snow", 262, 34, 480, (0, 0, 20), size=(1400, 1200), floor=FLOOR, labels=dict(snow=sec(4, 34, 0, 58), hole=post(5, 54), rim=sec(4, 49, -18, 6), core=(3, -3, 74)))


@step
def step_bolts4():
    """눈언덕 구멍 여섯 개 가운데 뒤쪽과 좌우의 네 개에만."""
    build(6); pack("snow"); [bolt(post(k, 46 if k != 4 else 3.8)) for k in RIM]; [down(*post(k, 0)[:2], 16, 20, 1.2) for k in RIM if k != 4]; hexkey(post(4, 5.2), 232, 1, 56, 20); view("step_bolts4", 262, 46, 470, (0, 0, 8), size=(1500, 1150), floor=FLOOR, labels=dict(b0=post(0, 47), b3=post(3, 47), b4=post(4, 14), b5=post(5, 47), key=Vector(post(4, 25)) + Vector((-22, -28, 0)), no1=post(1, 10), no2=post(2, 10)))


@step
def step_plugs(): build(7); [pack(f"plug{k}", (0, 0, 26)) for k in range(6)]; [down(*post(k, 0)[:2], 16, 11, 1.0) for k in range(6)]; view("step_plugs", 78, 40, 470, (0, 0, 2), size=(1400, 1100), floor=FLOOR, labels=dict(plug=post(1, 38), hole=post(0, 10)))


@step
def step_gifts(): build(7); [pack(f"plug{k}") for k in range(6)]; [pack(f"gift{k}", (0, 0, 24)) for k in range(6)]; [down(*sec(k, 28.5)[:2], 22.5, 11, 1.0) for k in range(6)]; view("step_gifts", 78, 40, 470, (0, 0, 6), size=(1400, 1100), floor=FLOOR, labels=dict(gift=sec(1, 28.5, 0, 48), peg=sec(0, 28.5, 0, 19)))


@step
def step_knob(): build(8); pack("knob", sec(3, 16)); into(3, 54, 9, 1, 14, .8); view("step_knob", 222, 24, 175, sec(3, 50, 0, 0), 70, (1500, 1000), labels=dict(knob=sec(3, 66, 0, 2.6), lever=sec(3, 42.9, -.8, .8), fork=sec(3, 58.2, -2, .4)))


@step
def step_power(): build(8); pack("knob"); [pack(n, sec(3, 20)) for n in ("powerr", "powerg")]; into(3, 52, 24, 1, 16, .9); into(3, 52, -24, 1, 16, .9); view("step_power", 222, 24, 210, sec(3, 54, 0, 0), 70, (1500, 1000), labels=dict(on=sec(3, 69, -14, .5), knob=sec(3, 51, -.8, 2), pin=sec(3, 65.5, -20, -4.3), window=sec(3, 69, 3.4, 1)))


@step
def step_keys(): build(8); [pack(n) for n in ("knob", "powerr", "powerg")]; [pack(n, sec(0, 20)) for n in ("keysr", "keysg")]; into(0, 52, 24, 1, 16, .9); into(0, 52, -24, 1, 16, .9); view("step_keys", 48, 26, 210, sec(0, 54, 0, 0), 70, (1500, 1000), labels=dict(mode=sec(0, 69, -9, .3), effect=sec(0, 69, 9, .3), post=sec(0, 64, 3.6, 1.5), hole=sec(0, 48, 3.6, 1.5)))


@step
def step_usbcup(): build(8); [pack(n) for n in ("knob", "powerr", "powerg", "keysr", "keysg")]; pack("usbc", sec(4, 18)); into(4, 50, 14, 1.65, 12, .9); into(4, 50, -14, 1.65, 12, .9); view("step_usbcup", 290, 26, 200, sec(4, 54, 0, 0), 70, (1500, 1000), labels=dict(cup=sec(4, 61.2, -3, -2), ear=sec(4, 61.5, 9, 4.5), hole=sec(4, 49.2, -6.5, 4.6)))


@step
def step_usbplate(): build(8); [pack(n) for n in ("knob", "powerr", "powerg", "keysr", "keysg", "usbc")]; [pack(n, sec(4, 20)) for n in ("usbr", "usbg")]; into(4, 52, 24, 1, 16, .9); into(4, 52, -24, 1, 16, .9); view("step_usbplate", 290, 24, 210, sec(4, 54, 0, 0), 70, (1500, 1000), labels=dict(chg=sec(4, 70, -15, 1), full=sec(4, 70, 15, 1), pin=sec(4, 65.5, -20, -4.3)))


@step
def step_plates(): build(8); [pack(n) for n in ("knob", "powerr", "powerg", "keysr", "keysg", "usbc", "usbr", "usbg")]; [pack(f"plate{i + 1}{c}", sec(k, 26)) for i, k in enumerate((1, 2, 5)) for c in "rg"]; [into(k, 54, v, -.6, 16, 1.0) for k in (1, 2, 5) for v in (-22, 22)]; view("step_plates", 92, 58, 500, (0, 0, 0), size=(1500, 1250), floor=FLOOR, labels=dict(p1=sec(1, 75, 0, 0), p2=sec(2, 75, 0, 0), p3=sec(5, 75, 0, 0), santa=sec(1, 45, 0, -14)))


@step
def step_wing1(): build(9); wing(4, 44); down(*wp(4, 30, 0, -5)[:2], 36, 20, 1.5); view("step_wing1", 282, 24, 540, (0, 0, 58), size=(1300, 1500), floor=FLOOR, labels=dict(hold=wp(4, 22, 60), groove=(0, -3.9, 50), slot=wp(4, 19, 20.5), pins=wp(4, 15.5, 48)))


@step
def step_edge(): base(); pack("core"); wing(0, 11.5); down(28, 0, 19, 15, .9); shoot("step_edge", (34, -92, 40), (14, 0, 13), 66, (1400, 950), floor=-2, labels=dict(head=(15.5, -3.3, 21.4), pins=(11.7, -2.05, 16.5), socket=(15.5, -3.3, 4.5), core=(3, -3, 30), foot=(4, -6, 4)), bg=(1, 1, 1), samples=96)


@step
def step_wings(): build(9); [wing(j) for j in (4, 1, 3, 0, 2)]; wing(5, 62); down(*wp(5, 30, 0, -5)[:2], 54, 22, 1.5); view("step_wings", 282, 20, 600, (0, 0, 74), size=(1300, 1600), floor=FLOOR, labels=dict(last=wp(5, 30, 110), star=(0, 0, 148)))


def tree(): build(9); [wing(j) for j in range(6)]
@step
def step_light(): tree(); usb(26); into(4, 52, 13, 1.65, 16, 1.2); view("step_light", 292, 16, 620, (0, 0, 42), size=(1300, 1600), floor=FLOOR, labels=dict(usb=sec(4, 82, 0, 4), on=sec(3, 51, -2, 1), star=(4, -4, 148)))


@step
def step_cap(): tree(); pack("cap", (0, 0, 15)); down(9.5, 0, 158, 13, .9); view("step_cap", 300, 24, 170, (0, 0, 152), 70, (1300, 1050), labels=dict(cap=(4, -4, 171), tip=(1, -1, 155.5), star=wp(5, 9, 150.5)))


def pins(off=(0, 0, 0)): [pack(f"starpin{i}", off) for i in range(4) if f"starpin{i}" in PACK]


@step
def step_starback(): tree(); pack("cap"); pack("star1", (0, -30, 0)); pins((0, -27, 0)); arrow((22, -44, 147), 18, 1.1, (0, 1, 0)); view("step_starback", 18, 20, 260, (0, -8, 145), 66, (1400, 1100), labels=dict(half=(8, -42, 156), pin=(10, -23, 143.5), collar=(3, -32, 135.6), neck=wp(0, 4.6, 135.5)))


@step
def step_starfront(): tree(); pack("cap"); pack("star1"); pins(); pack("star0", (0, 30, 0)); arrow((24, 44, 147), 18, 1.1, (0, -1, 0)); view("step_starfront", 28, 16, 280, (0, 10, 145), 66, (1400, 1100), labels=dict(half=(12, 40, 156), pin=(9.5, 4.5, 154), back=(17, -3, 152)))


def under(n=None):
    """뒤집지 않고 눕힌 트리의 바닥. 셀 자리를 들여다본다."""
    for q in ("plinth", "pot", "liner", "rim"): pack(q)
    windows(); holder(); [bolt(post(k, -41.5), True) for k in FOOT]
LOOK = dict(size=(1500, 1150), up="Y")
@step
def step_meter():
    under()
    for m, x, y in (("wr", 34.4, 0), ("wk", -35.5, 2)): e = Vector((x - (1.5 if x > 0 else -1.5), y, -52)); q = e + Vector((-14 if x > 0 else 14, -26, -62)); cylinder("steel", .25, e, e + (q - e) * .22, r2=.9); cylinder(m, 2.6, e + (q - e) * .2, q); wire(m, [q, q + (q - e) * .25, q + (q - e) * .4 + Vector((6, -6, 4))], 1.2)
    shoot("step_meter", (40, -170, -300), (0, 0, -70), 70, bg=(1, 1, 1), samples=96, labels=dict(plus=(34.6, 0, -50), minus=(-35.5, 0, -50), red=(22, -20, -104), black=(-24, -20, -104)), **LOOK)


@step
def step_cell():
    under(); cell((0, 0, -44)); box("tape", -4, 4, -24, 10.2, -83.2, -82.9); box("tape", -4, 4, 9.9, 10.2, -102, -83); box("tape", -4, 4, -24, -23.7, -96, -83); arrow((22, 0, -128), 20, 1.4, (0, 0, 1)); arrow((-22, 0, -128), 20, 1.4, (0, 0, 1))
    shoot("step_cell", (70, -250, -290), (0, 0, -72), 66, bg=(1, 1, 1), samples=96, labels=dict(cell=(12, -9, -94), minus=(-31.5, -3, -93), plus=(33.6, 0, -93), spring=(-35, 0, -56), plate=(35, 0, -54), tape=(0, -24, -90)), **LOOK)


@step
def step_lid(): under(); cell(); pack("lid", (0, 4, -34)); bolt((0, 22.6, -112), True); arrow((-30, 4, -124), 20, 1.3, (0, 0, 1)); arrow((9, 23, -124), 18, 1.1, (0, 0, 1)); shoot("step_lid", (60, -230, -310), (0, 2, -72), 66, bg=(1, 1, 1), samples=96, labels=dict(lid=(-24, 0, -95), tongue=(0, -9, -92), slot=(0, -11, -59), bolt=(0, 22.6, -114), cell=(20, -6, -57)), **LOOK)


@step
def step_done(): tree(); pack("star0"); pack("star1"); usb(); view("step_done", 292, 14, 640, (0, 0, 46), size=(1300, 1600), floor=FLOOR, labels=dict(usb=sec(4, 60, 0, 4), lamp=sec(4, 49, 7.5, 3), on=sec(3, 51, -2, 1)))


# ---------- 부품 그림. 설명서의 '쓰는 부품' 칸에 넣는다
def icon(n):
    az, el = 62, 30
    if n == "plates": [pack(f"plate{i + 1}{c}", M=Matrix.Translation(Vector((0, 0, -13 * i)) * S) @ Matrix.Rotation(math.radians(90 - (30 + 60 * k)), 4, "Z")) for i, k in enumerate((1, 2, 5)) for c in "rg"]; az, el = 90, 8
    elif n in ("keys", "power"): k = dict(keys=0, power=3)[n]; [pack(n + c, M=Matrix.Rotation(math.radians(90 - (30 + 60 * k)), 4, "Z")) for c in "rg"]; az, el = 66, 20
    elif n == "gifts": [pack(f"gift{k}", M=Matrix.Translation(Vector((-15 * (k - 1), 0, 0)) * S) @ Matrix.Translation(-Vector(sec(k, 28.5, 0, 0)) * S)) for k in range(3)]; az, el = 78, 24
    elif n == "windows":
        for i, k in enumerate((1, 2, 3, 4, 5, 0)):
            old = set(bpy.data.objects); windows(only=(k,)); bpy.context.view_layer.update(); M = Matrix.Translation(Vector((-52 * (i % 3), 0, -34 * (i // 3))) * S) @ Matrix.Rotation(math.radians(90 - (30 + 60 * k)), 4, "Z")
            for o in set(bpy.data.objects) - old: o.matrix_world = M @ o.matrix_world
        az, el = 90, 4
    elif n == "wing": pcb("Tree", Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))); az, el = 285, 12
    elif n == "base": base(); az, el = 285, 42
    elif n == "holder": holder(); tails(0, -20); az, el = 250, -24
    elif n == "cell": cell(); az, el = 290, 22
    elif n == "bolt": bolt((0, 0, 0)); az, el = 300, 18
    elif n == "nose": cylinder("wr", 1.95, (0, 0, 0), (0, 0, .3)); cylinder("wr", 1.25, (0, 0, .3), (0, 0, 1.6)); az, el = 300, 30
    elif n == "pin": pack("starpin0"); az, el = 20, 62
    elif n in ("usb", "usbcup"): [pack(q, M=Matrix.Rotation(math.radians(-180), 4, "Z")) for q in (("usbr", "usbg") if n == "usb" else ("usbc",))]; az, el = (66, 20) if n == "usb" else (68, 26)
    elif n == "key": hexkey((0, 0, 0), 0, 1, 50); az, el = 285, 20
    elif n == "knob": pack("knob"); az, el = 62, -28                                    # 레버를 무는 갈래가 보이게 안쪽 밑에서
    elif n == "foot": cylinder("rubber", 4.9, (0, 0, 0), (0, 0, 2.2)); az, el = 300, 30
    elif n == "star": pack("star0"); az, el = 236, 14
    elif n == "cap": pack("cap"); az, el = 300, -30
    elif n == "plug": pack("plug0"); az, el = 300, 12
    elif n == "lid": pack("lid"); az, el = 285, 40
    else: pack(n)
    bpy.context.view_layer.update(); B = [o.matrix_world @ Vector(c) / S for o in sc.objects if o.type in ("MESH", "CURVE") for c in o.bound_box]; lo, hi = [Vector([f(q[i] for q in B) for i in range(3)]) for f in (min, max)]; A = (lo + hi) / 2; r = (hi - lo).length; view(f"icon_{n}", az, el, 3.2 * r, tuple(A), 85, (700, 700), power=1.05)
ICONS = ("plinth", "holder", "pot", "bolt", "liner", "nose", "windows", "core", "snow", "base", "rim", "plug", "gifts", "knob", "power", "keys", "usbcup", "usb", "plates", "wing", "cap", "star", "pin", "cell", "lid", "key", "foot")


def hero(name, az, el=9, dist=640, aim=(0, 0, 45), lens=72, size=(1100, 1500), bokeh=True, fstop=.9):
    """불 켜진 모습."""
    import random; random.seed(4); COL2 = dict(COL); COL.update(snow=((.86, .89, .95), .8, 0), red=((.30, .015, .02), .5, 0), white=((.80, .81, .83), .6, 0), rim=((.75, .47, .12), .32, .75)); hot = {}
    for n in PACK:
        if n.startswith(("받침", "소켓", "헤더", "트리", "window", "battery", "star")): continue
        pack(n)
    for n in ("star0", "star1"): pack(n, m=glow("starlit", (1, .56, .16), 1.5))
    for n, c in D["hue"].items():                                      # 큰 LED
        x, z = D["big"][int(n[-1])]; cylinder(glow("big" + str(c), c, 26), 1.9, (x, z, 0), (x, z, .06), frame(int(n[0]), int(n[1:-1]), T / 2 + 1.62))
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
              **{f.__name__: f for f in STEPS}, **{f"icon_{n}": (lambda n=n: icon(n)) for n in ICONS})
part, every = map(int, arg[2].split("/"))                          # 여러 개를 함께 돌릴 때 제 몫만 그린다
for n in (arg[3:] or list(SCENES))[part::every]: reset(); SCENES[n]()
f = OUT / "labels.json"; old = json.loads(f.read_text()) if f.exists() else {}; f.write_text(json.dumps({**old, **LABELS}))
