#!/usr/bin/env python3
"""make_ornament.py — headless bpy generator: "Happy Holidays 2026" glass bell ornament.

Reconstruction of the retail photo/video reference:
  clear teardrop/onion blown-glass body, red velvet ribbon bow at the neck with
  hanger loop threaded through the mouth + two V-cut tails over the shoulders,
  full-wrap green print band "HAPPY HOLIDAYS" (red serif) with "2026" (green)
  below it, and an interior diorama: snow fill, green trolley with red spoked
  wheels, Santa-hat figure, gifts + sack, three lanterns hung from a wire
  (green cage / red square / oil lamp), poinsettia clusters.

Run headless:
  blender --background --python tools/make_ornament.py -- [--render hero|side|close|all|none]
        [--export] [--samples N] [--res WxH] [--test]

Renders use Cycles with real transmission glass; the GLB export swaps in the
project's proven alpha-blend glass (single shell) for the web viewer.
Textures: run tools/make_ornament_textures.py first (system python3 + PIL).
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

# ---------------------------------------------------------------- args
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
RENDER = arg("--render", "hero")
DO_EXPORT = "--export" in argv or "--render" not in argv
SAMPLES = int(arg("--samples", 512))
RES = (1200, 1600)
if arg("--res"):
    w, h = arg("--res").split("x"); RES = (int(w), int(h))
TEST = "--test" in argv

ROOT = os.path.expanduser("~/projects/blender-web")
TEX = os.path.join(ROOT, "public/textures/ornament_decal.png")
OUT_GLB = os.path.join(ROOT, "public/models/ornament.glb")
SHOTS = os.path.expanduser("~/.hermes/profiles/raymond/cache/scratch/orn")
os.makedirs(SHOTS, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
COLL = bpy.context.collection

# ---------------------------------------------------------------- material helper
def set_in(node, names, val):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = val
            return True
    return False

def mat(name, base, metallic=0.0, rough=0.5, emissive=None, strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1.0)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    if emissive is not None:
        b.inputs["Emission Color"].default_value = (*emissive, 1.0)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = 'BLEND'
    return m

def finish(obj, name, material, smooth=False):
    obj.name = name
    obj.data.materials.append(material)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj

# ---------------------------------------------------------------- glass profile (onion/bell)
CTRL = [
    (0.00, 0.00), (0.55, 0.18), (1.30, 0.52), (2.05, 1.02), (2.68, 1.62),
    (3.02, 2.30), (3.18, 3.00), (3.12, 3.75), (2.86, 4.45), (2.44, 5.10),
    (1.86, 5.75), (1.24, 6.35), (0.78, 6.85), (0.56, 7.20), (0.52, 7.45),
    (0.58, 7.68), (0.72, 7.86), (0.76, 7.92),
]
def catmull_open(pts, per=9):
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for s in range(len(pts) - 1):
        p0, p1, p2, p3 = P[s], P[s + 1], P[s + 2], P[s + 3]
        last = (s == len(pts) - 2)
        for k in range(per + 1 if last else per):
            t = k / per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out

PROF = [(max(0.0, p.x), p.y) for p in catmull_open([Vector((r, z, 0)) for r, z in CTRL], per=9)]

def r_at(z):
    if z <= PROF[0][1]: return PROF[0][0]
    if z >= PROF[-1][1]: return PROF[-1][0]
    for i in range(len(PROF) - 1):
        z0, z1 = PROF[i][1], PROF[i + 1][1]
        if z0 <= z <= z1:
            t = (z - z0) / (z1 - z0) if z1 > z0 else 0.0
            return PROF[i][0] + (PROF[i + 1][0] - PROF[i][0]) * t
    return PROF[-1][0]

# ---------------------------------------------------------------- revolution mesh builder
def revolve(name, prof, N=96, uv=False, smooth=True):
    verts, faces, rings = [], [], []
    for (r, z) in prof:
        if r < 1e-6:
            rings.append(('p', len(verts))); verts.append((0.0, 0.0, z))
        else:
            i0 = len(verts)
            for i in range(N + 1):
                th = 2.0 * math.pi * i / N
                verts.append((r * math.cos(th), r * math.sin(th), z))
            rings.append(('r', i0))
    for (ta, ia), (tb, ib) in zip(rings[:-1], rings[1:]):
        if ta == 'p':
            for i in range(N): faces.append((ia, ib + i, ib + i + 1))
        elif tb == 'p':
            for i in range(N): faces.append((ib, ia + i, ia + i + 1))
        else:
            for i in range(N): faces.append((ia + i, ib + i, ib + i + 1, ia + i + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate(); me.update()
    obj = bpy.data.objects.new(name, me)
    COLL.objects.link(obj)
    if uv:
        z0, z1 = prof[0][1], prof[-1][1]
        vmap = {}; k = 0
        for (r, z) in prof:
            if r < 1e-6:
                vmap[k] = (0.5, (z - z0) / (z1 - z0)); k += 1
            else:
                for i in range(N + 1):
                    vmap[k] = (i / N, (z - z0) / (z1 - z0)); k += 1
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                uvl.data[li].uv = vmap[me.loops[li].vertex_index]
    if smooth:
        for p in me.polygons: p.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    return obj

# ---------------------------------------------------------------- ribbon strip builder
def catmull_closed(pts, per=10):
    n = len(pts); out = []
    for s in range(n):
        p0, p1, p2, p3 = pts[(s - 1) % n], pts[s], pts[(s + 1) % n], pts[(s + 2) % n]
        for k in range(per):
            t = k / per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out

def ribbon_strip(name, pts, width, thick, normal_fn, material=None, notch=False, notch_depth=0.13, cap_start=True):
    """Sweep a rectangular cross-section along pts; normal_fn(i,P,T) = flat-face normal."""
    n = len(pts)
    Ts = []
    for i in range(n):
        t = (pts[1] - pts[0]) if i == 0 else (pts[-1] - pts[-2]) if i == n - 1 else (pts[i + 1] - pts[i - 1])
        Ts.append(t.normalized())
    verts, faces, Ns = [], [], []
    hw, ht = width / 2.0, thick / 2.0
    for i, P in enumerate(pts):
        T = Ts[i]
        Nv = normal_fn(i, P, T).normalized()
        Nv = Nv - T * Nv.dot(T)
        if Nv.length < 1e-6:
            for cand in (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))):
                Nv = cand - T * cand.dot(T)
                if Nv.length > 1e-6: break
        Nv.normalize(); Ns.append(Nv)
        Wv = Nv.cross(T).normalized()
        A = P + Wv * hw + Nv * ht; B = P - Wv * hw + Nv * ht
        C = P - Wv * hw - Nv * ht; D = P + Wv * hw - Nv * ht
        verts.extend([tuple(A), tuple(B), tuple(C), tuple(D)])
    for i in range(n - 1):
        b0, b1 = i * 4, (i + 1) * 4
        faces.append((b0 + 0, b0 + 1, b1 + 1, b1 + 0))
        faces.append((b0 + 1, b0 + 2, b1 + 2, b1 + 1))
        faces.append((b0 + 2, b0 + 3, b1 + 3, b1 + 2))
        faces.append((b0 + 3, b0 + 0, b1 + 0, b1 + 3))
    if cap_start:
        faces.append((0, 3, 2, 1))
    if notch:
        P, T, Nv = pts[-1], Ts[-1], Ns[-1]
        Mp = P - T * notch_depth + Nv * ht
        Mm = P - T * notch_depth - Nv * ht
        i0 = (n - 1) * 4
        im = len(verts); verts.extend([tuple(Mp), tuple(Mm)])
        faces.append((i0 + 0, im, i0 + 1))          # top face V
        faces.append((i0 + 3, im + 1, i0 + 2))      # bottom face V
        faces.append((i0 + 0, im, im + 1, i0 + 3))  # +W notch wall
        faces.append((i0 + 1, i0 + 2, im + 1, im))  # -W notch wall
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate(); me.update()
    obj = bpy.data.objects.new(name, me)
    COLL.objects.link(obj)
    if material:
        me.materials.append(material)
    for p in me.polygons: p.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    return obj

# ---------------------------------------------------------------- materials
M = {}
M["glass"] = mat("Glass Body", (1.0, 1.0, 1.0), rough=0.015)
_gb = M["glass"].node_tree.nodes["Principled BSDF"]
set_in(_gb, ["Transmission Weight", "Transmission"], 1.0)
set_in(_gb, ["IOR"], 1.45)
M["glass_web"] = mat("Glass Web", (0.90, 0.94, 1.0), rough=0.05, alpha=0.16)

M["velvet"] = mat("Ribbon Velvet", (0.38, 0.015, 0.04), rough=0.75)
_vb = M["velvet"].node_tree.nodes["Principled BSDF"]
set_in(_vb, ["Sheen Weight", "Sheen"], 0.25)
# fine velvet grain (Cycles only — bump does not export to glTF)
_vnt = M["velvet"].node_tree
_vn = _vnt.nodes.new("ShaderNodeTexNoise")
_vn.inputs["Scale"].default_value = 90.0
_vn.inputs["Detail"].default_value = 6.0
_vbump = _vnt.nodes.new("ShaderNodeBump")
_vbump.inputs["Strength"].default_value = 0.12
_vbump.inputs["Distance"].default_value = 0.02
_vnt.links.new(_vn.outputs["Fac"], _vbump.inputs["Height"])
_vnt.links.new(_vbump.outputs["Normal"], _vb.inputs["Normal"])

# decal material with the printed texture
M["decal"] = bpy.data.materials.new("Print Band")
M["decal"].use_nodes = True
_nt = M["decal"].node_tree
_b = _nt.nodes["Principled BSDF"]
_tex = _nt.nodes.new("ShaderNodeTexImage")
_tex.image = bpy.data.images.load(TEX)
_tex.location = (-420, 0)
_nt.links.new(_tex.outputs["Color"], _b.inputs["Base Color"])
_nt.links.new(_tex.outputs["Alpha"], _b.inputs["Alpha"])
_b.inputs["Roughness"].default_value = 0.4
M["decal"].blend_method = 'BLEND'
M["decal"].use_backface_culling = True

M["snow"] = mat("Snow", (0.95, 0.96, 0.975), rough=0.55)
M["trolley"] = mat("Trolley Green", (0.12, 0.52, 0.24), rough=0.45)
M["wheel"] = mat("Wheel Red", (0.58, 0.07, 0.08), rough=0.4)
M["hub"] = mat("Hub White", (0.92, 0.92, 0.90), rough=0.35)
M["axle"] = mat("Axle", (0.16, 0.16, 0.17), metallic=0.6, rough=0.4)
M["gift_red"] = mat("Gift Red", (0.62, 0.08, 0.10), rough=0.5)
M["gift_green"] = mat("Gift Green", (0.10, 0.42, 0.20), rough=0.5)
M["ribbon_gold"] = mat("Ribbon Gold", (0.85, 0.66, 0.22), metallic=0.7, rough=0.3)
M["ribbon_white"] = mat("Ribbon White", (0.92, 0.92, 0.90), rough=0.4)
M["sack"] = mat("Sack Red", (0.58, 0.07, 0.09), rough=0.62)
M["coat"] = mat("Coat Red", (0.68, 0.10, 0.12), rough=0.55)
M["black"] = mat("Black Gloss", (0.045, 0.04, 0.04), rough=0.35)
M["tan"] = mat("Tan", (0.90, 0.80, 0.66), rough=0.5)
M["teal"] = mat("Teal Metal", (0.10, 0.44, 0.38), metallic=0.45, rough=0.38)
M["lred"] = mat("Lantern Red", (0.60, 0.07, 0.09), rough=0.4)
M["lwhite"] = mat("Lantern White", (0.93, 0.92, 0.88), rough=0.28)
M["flame_o"] = mat("Flame Orange", (1.0, 0.55, 0.15), rough=0.4, emissive=(1.0, 0.55, 0.18), strength=2.0)
M["flame_r"] = mat("Flame Red", (1.0, 0.30, 0.12), rough=0.4, emissive=(1.0, 0.30, 0.12), strength=1.8)
M["hook"] = mat("Hook", (0.12, 0.11, 0.11), metallic=0.5, rough=0.45)
M["gold"] = mat("Poinsettia Gold", (0.85, 0.65, 0.15), rough=0.4)
M["petal"] = mat("Poinsettia Petal", (0.68, 0.08, 0.10), rough=0.5)
M["leaf"] = mat("Leaf Green", (0.10, 0.40, 0.18), rough=0.5)
M["wire"] = mat("Wire", (0.10, 0.09, 0.09), rough=0.5)

# ---------------------------------------------------------------- glass body
glass = revolve("Glass Body", PROF, N=96, smooth=True)
glass.data.materials.append(M["glass"])
glass.visible_shadow = False   # caustics off → glass would otherwise shadow the whole diorama
sol = glass.modifiers.new("Solidify", 'SOLIDIFY')
sol.thickness = 0.045
sol.offset = -1.0
sol.use_rim = True

# ---------------------------------------------------------------- printed decal shell (band + 2026)
Z0, Z1 = 0.55, 3.35
decal_prof = [(r_at(Z0 + i * (Z1 - Z0) / 44.0) + 0.05, Z0 + i * (Z1 - Z0) / 44.0) for i in range(45)]
decal = revolve("Print Band", decal_prof, N=96, uv=True, smooth=True)
decal.data.materials.append(M["decal"])
decal.visible_shadow = False

# ---------------------------------------------------------------- interior: snow fill following the inner wall
snow_prof = [(0.0, 0.0)]
snow_prof += [(max(0.0, r_at(z) - 0.055), z) for z in [0.05 + i * (0.80 - 0.05) / 23.0 for i in range(24)]]
snow_prof += [(max(0.0, r_at(0.85) - 0.055), 0.85), (0.0, 0.85)]
snow = revolve("Snow Fill", snow_prof, N=72, smooth=True)
snow.data.materials.append(M["snow"])
for k, (mx, my) in enumerate([(0.55, 0.28), (-0.62, -0.18), (0.05, -0.62)]):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.26, segments=20, ring_count=12, location=(mx, my, 0.85))
    mnd = bpy.context.object
    mnd.scale = (1, 1, 0.38)
    finish(mnd, f"Snow Mound {k+1}", M["snow"], smooth=True)

# ---------------------------------------------------------------- interior: trolley
def cyl(name, r, h, loc, material, rot=(0, 0, 0), verts=16):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object
    return finish(o, name, material, smooth=True)

def sph(name, r, loc, material, scale=(1, 1, 1), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=20, ring_count=14, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = scale
    return finish(o, name, material, smooth=True)

def box(name, loc, scale, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = scale
    return finish(o, name, material)

def tor(name, R, r, loc, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot,
                                     major_segments=28, minor_segments=10)
    return finish(bpy.context.object, name, material, smooth=True)

trolley = box("Trolley Body", (0, 0, 1.27), (0.62, 0.30, 0.18), M["trolley"])
bv = trolley.modifiers.new("Bevel", 'BEVEL'); bv.width = 0.045; bv.segments = 3

cyl("Axle", 0.028, 0.78, (0, 0, 1.04), M["axle"], rot=(math.pi / 2, 0, 0))
for wx in (-0.44, 0.44):
    for wy in (-0.36, 0.36):
        tag = f"{'F' if wx < 0 else 'R'}{'L' if wy < 0 else 'R'}"
        tor(f"Wheel Rim {tag}", 0.165, 0.035, (wx, wy, 1.04), M["wheel"], rot=(math.pi / 2, 0, 0))
        cyl(f"Wheel Hub {tag}", 0.05, 0.07, (wx, wy, 1.04), M["hub"], rot=(math.pi / 2, 0, 0), verts=12)
        for k in range(6):
            a = k * math.pi / 3.0
            d = Vector((math.cos(a), 0, math.sin(a)))
            sp = cyl(f"Wheel Spoke {tag}{k}", 0.013, 0.30, (wx, wy, 1.04), M["hub"], verts=8)
            sp.rotation_mode = 'QUATERNION'
            sp.rotation_quaternion = d.to_track_quat('Z', 'Y')

# gifts (body top = 1.36; cube scale = full dimensions)
box("Gift Red", (-0.40, 0.05, 1.415), (0.13, 0.13, 0.11), M["gift_red"], rot=(0, 0, 0.4))
box("Gift Red Ribbon A", (-0.40, 0.05, 1.42), (0.135, 0.028, 0.115), M["ribbon_gold"], rot=(0, 0, 0.4))
box("Gift Red Ribbon B", (-0.40, 0.05, 1.42), (0.028, 0.135, 0.115), M["ribbon_gold"], rot=(0, 0, 0.4))
box("Gift Green", (0.16, -0.16, 1.40), (0.09, 0.09, 0.08), M["gift_green"], rot=(0, 0, -0.3))
box("Gift Green Ribbon", (0.16, -0.16, 1.405), (0.095, 0.022, 0.085), M["ribbon_white"], rot=(0, 0, -0.3))

# sack
sph("Sack", 0.15, (0.38, 0.04, 1.50), M["sack"], scale=(1, 0.85, 1.05))
tor("Sack Neck", 0.05, 0.018, (0.38, 0.04, 1.625), mat("Sack Neck Dark", (0.42, 0.05, 0.06), rough=0.6))

# figure: Santa-hat mouse driver (stands on body top 1.36)
fx = 0.0
cyl("Figure Torso", 0.115, 0.16, (fx, 0.0, 1.44), M["coat"], verts=16)
sph("Figure Head", 0.09, (fx, 0.0, 1.60), M["black"])
sph("Figure Ear L", 0.058, (fx - 0.105, 0.0, 1.705), M["black"])   # above the brim line so they read
sph("Figure Ear R", 0.058, (fx + 0.105, 0.0, 1.705), M["black"])
sph("Figure Muzzle", 0.05, (fx, -0.068, 1.585), M["tan"], scale=(1, 0.7, 0.75))
for sgn, tag in ((-1, "L"), (1, "R")):
    arm = cyl(f"Figure Arm {tag}", 0.026, 0.15, (fx + sgn * 0.115, 0.0, 1.44), M["coat"], verts=10)
    arm.rotation_euler = (0, sgn * 0.9, 0)
    sph(f"Figure Mitten {tag}", 0.034, (fx + sgn * 0.173, 0.0, 1.383), M["ribbon_white"])
bpy.ops.mesh.primitive_cone_add(radius1=0.105, radius2=0.012, depth=0.18,
                                location=(fx, 0.01, 1.735), rotation=(-0.31, 0, 0), vertices=16)
finish(bpy.context.object, "Figure Hat", M["coat"], smooth=True)
tor("Figure Hat Brim", 0.088, 0.026, (fx, 0.01, 1.665), M["ribbon_white"], rot=(-0.31, 0, 0))
sph("Figure Pompom", 0.038, (fx, 0.038, 1.821), M["ribbon_white"])

# ---------------------------------------------------------------- interior: wire + three lanterns
wire_ctrl = [Vector((-2.30, 0.12, 5.05)), Vector((-1.15, 0.0, 4.90)), Vector((0.0, -0.08, 4.85)),
             Vector((1.15, 0.0, 4.90)), Vector((2.30, 0.12, 5.05))]
wire_pts = catmull_open(wire_ctrl, per=12)
cu = bpy.data.curves.new("WireCurve", 'CURVE')
cu.dimensions = '3D'
sp = cu.splines.new('POLY')
sp.points.add(len(wire_pts) - 1)
for i, P in enumerate(wire_pts):
    sp.points[i].co = (P.x, P.y, P.z, 1)
cu.bevel_depth = 0.014
cu.bevel_resolution = 2
cu.use_fill_caps = True
wobj = bpy.data.objects.new("WireCurve", cu)
COLL.objects.link(wobj)
deps = bpy.context.evaluated_depsgraph_get()
wme = bpy.data.meshes.new_from_object(wobj.evaluated_get(deps))
wire = bpy.data.objects.new("Interior Wire", wme)
COLL.objects.link(wire)
wire.data.materials.append(M["wire"])
bpy.data.objects.remove(wobj)

# lantern 1 — teal cage lantern (x=-1.25)
LX, LY = -1.25, 0.02
cyl("L1 Hook", 0.012, 0.33, (LX, LY, 4.735), M["hook"], verts=8)
sph("L1 Dome", 0.185, (LX, LY, 4.44), M["teal"], scale=(1, 1, 0.72))
for k in range(6):
    a = k * math.pi / 3.0
    cyl(f"L1 Bar {k}", 0.011, 0.40, (LX + 0.15 * math.cos(a), LY + 0.15 * math.sin(a), 4.12), M["teal"], verts=8)
tor("L1 Ring Top", 0.155, 0.013, (LX, LY, 4.26), M["teal"])
tor("L1 Ring Bottom", 0.155, 0.013, (LX, LY, 3.98), M["teal"])
cyl("L1 Base", 0.165, 0.05, (LX, LY, 3.90), M["teal"], verts=20)
sph("L1 Base Finial", 0.03, (LX, LY, 3.86), M["teal"])
cyl("L1 Candle", 0.05, 0.12, (LX, LY, 4.05), M["lwhite"], verts=12)
sph("L1 Flame", 0.025, (LX, LY, 4.13), M["flame_o"], scale=(1, 1, 1.5))

# lantern 2 — red square lantern (x=0.05)
LX, LY = 0.05, -0.02
cyl("L2 Hook", 0.012, 0.28, (LX, LY, 4.72), M["hook"], verts=8)
box("L2 Top Plate", (LX, LY, 4.545), (0.19, 0.19, 0.022), M["lred"])
box("L2 Body", (LX, LY, 4.38), (0.165, 0.165, 0.30), M["lred"])
box("L2 Bottom Plate", (LX, LY, 4.215), (0.19, 0.19, 0.022), M["lred"])
tor("L2 Handle", 0.085, 0.013, (LX, LY, 4.62), M["leaf"], rot=(math.pi / 2, 0, 0))
cyl("L2 White Panel", 0.06, 0.018, (LX, LY - 0.082, 4.38), M["lwhite"], rot=(math.pi / 2, 0, 0), verts=24)

# lantern 3 — oil lamp (x=1.30)
LX, LY = 1.30, 0.0
cyl("L3 Hook", 0.012, 0.26, (LX, LY, 4.73), M["hook"], verts=8)
tor("L3 Ring", 0.05, 0.011, (LX, LY, 4.64), M["lred"], rot=(math.pi / 2, 0, 0))
bpy.ops.mesh.primitive_cone_add(radius1=0.075, radius2=0.02, depth=0.09,
                                location=(LX, LY, 4.565), vertices=16)
finish(bpy.context.object, "L3 Cap", M["lred"], smooth=True)
sph("L3 Body", 0.155, (LX, LY, 4.40), M["lwhite"], scale=(1, 0.85, 1.12))
cyl("L3 Base", 0.10, 0.055, (LX, LY, 4.245), M["lred"], verts=16)
sph("L3 Flame", 0.042, (LX, LY - 0.135, 4.42), M["flame_r"], scale=(1, 0.45, 1.55))

# ---------------------------------------------------------------- interior: poinsettias
for cx, cy in ((1.05, -0.40), (-1.10, 0.35)):
    for k in range(5):
        a = k * 2 * math.pi / 5.0
        p = sph(f"Poinsettia Petal {cx:.1f}_{k}", 0.05,
                (cx + 0.065 * math.cos(a), cy + 0.065 * math.sin(a), 0.875),
                M["petal"], scale=(1.5, 0.75, 0.32), rot=(0, 0, a))
    sph(f"Poinsettia Center {cx:.1f}", 0.032, (cx, cy, 0.885), M["gold"])
    for k in range(3):
        a = k * 2 * math.pi / 3.0 + 0.5
        sph(f"Poinsettia Leaf {cx:.1f}_{k}", 0.045,
            (cx + 0.085 * math.cos(a), cy + 0.085 * math.sin(a), 0.86),
            M["leaf"], scale=(1.7, 0.8, 0.3), rot=(0, 0, a))

# ---------------------------------------------------------------- ribbon: wrap, knot, bow, hanger, tails
wrap_prof = [(r_at(z) + 0.055, z) for z in [6.92 + i * (7.47 - 6.92) / 10.0 for i in range(11)]]
wrap = revolve("Ribbon Neck Wrap", wrap_prof, N=64, smooth=True)
wrap.data.materials.append(M["velvet"])

KNOT = Vector((0, -0.62, 7.18))
sph("Ribbon Knot", 0.175, KNOT, M["velvet"], scale=(1.5, 1.0, 1.05))

# bow loops (flat faces front/back, in the XZ plane at the knot)
for sgn, tag in ((-1, "L"), (1, "R")):
    rel = [Vector((0, 0, 0)), Vector((sgn * 0.34, 0.06, 0.30)), Vector((sgn * 0.78, 0.05, 0.26)),
           Vector((sgn * 0.98, 0.0, -0.02)), Vector((sgn * 0.72, -0.05, -0.24)),
           Vector((sgn * 0.28, -0.03, -0.18))]
    pts = [KNOT + p for p in catmull_closed(rel, per=12)]
    ribbon_strip(f"Ribbon Bow Loop {tag}", pts, 0.46, 0.04,
                 lambda i, P, T: Vector((0, 1, 0)), material=M["velvet"], cap_start=False)

# hanger loop: thin arch rising from the knot, threaded over the mouth, tilted 25 deg
C = Vector((0, 0, 7.50)); R = 0.62
u = Vector((math.sin(math.radians(65)), math.cos(math.radians(65)), 0))
v = Vector((0, 0, 1))
hpts = []
for k in range(49):
    a = math.radians(190 - k * (200.0 / 48.0))
    hpts.append(C + u * (R * math.cos(a)) + v * (R * math.sin(a)))
ribbon_strip("Ribbon Hanger Loop", hpts, 0.30, 0.04,
             lambda i, P, T: Vector((u.y, -u.x, 0)), material=M["velvet"], cap_start=True)

# tails draping over the shoulders, V-cut ends
def tail(name, zt, th0, th1, z1):
    n = 40
    pts = []
    for i in range(n):
        t = i / (n - 1.0)
        z = zt + (z1 - zt) * t
        th = math.radians(th0 + (th1 - th0) * t)
        r = r_at(z) + 0.10
        pts.append(Vector((r * math.cos(th), r * math.sin(th), z)))
    ribbon_strip(name, pts, 0.42, 0.045,
                 lambda i, P, T: Vector((P.x, P.y, 0)).normalized(),
                 material=M["velvet"], notch=True, notch_depth=0.14)

tail("Ribbon Tail L", 7.00, 252, 235, 4.60)
tail("Ribbon Tail R", 7.00, 286, 298, 5.30)

# ---------------------------------------------------------------- lights, world, camera
def aim(obj, loc, target):
    obj.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = d.to_track_quat('-Z', 'Y')

def area(name, loc, target, size, power, color=(1, 1, 1), size_y=None):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.shape = 'RECTANGLE' if size_y else 'SQUARE'
    ld.size = size
    if size_y: ld.size_y = size_y
    ld.energy = power
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    COLL.objects.link(o)
    aim(o, loc, target)
    return o

area("Key", (-8, -10, 12), (0, 0, 4.2), 7, 300, (1.0, 0.96, 0.90))
area("Fill", (9, -7, 5.5), (0, 0, 4.0), 9, 110, (0.85, 0.90, 1.0))
area("Rim", (3, 9, 10), (0, 0, 4.5), 5, 200, (1, 1, 1), size_y=10)
area("Kicker", (0, -6, 0.3), (0, 0, 2.5), 4, 40, (1.0, 0.9, 0.8))

# interior practicals: warm accent points inside the glass. Energies are tiny on
# purpose — at cm scale, 0.5-unit distances make even a few watts ~100x the key.
pd = bpy.data.lights.new("Interior Practical", 'POINT')
pd.energy = 5
pd.color = (1.0, 0.88, 0.72)
pd.shadow_soft_size = 0.35
po = bpy.data.objects.new("Interior Practical", pd)
COLL.objects.link(po)
po.location = (0, 0.25, 5.35)   # above the lantern wire, ~1 unit from the lanterns
po.visible_glossy = False       # no mirror blob on the front glass

pd2 = bpy.data.lights.new("Interior Fill Low", 'POINT')
pd2.energy = 1.5
pd2.color = (1.0, 0.92, 0.80)
pd2.shadow_soft_size = 0.30
po2 = bpy.data.objects.new("Interior Fill Low", pd2)
COLL.objects.link(po2)
po2.location = (0, -1.1, 2.0)   # ~1.1 from the hat — key-level fill, no hot spot
po2.visible_glossy = False

w = bpy.data.worlds.new("World")
scene.world = w
w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.012, 0.015, 0.022, 1.0)
bg.inputs[1].default_value = 1.0

cam_d = bpy.data.cameras.new("Cam")
cam_d.sensor_width = 36
cam = bpy.data.objects.new("Cam", cam_d)
COLL.objects.link(cam)
scene.camera = cam

# ---------------------------------------------------------------- cycles setup
scene.render.engine = 'CYCLES'
c = scene.cycles
c.samples = 64 if TEST else SAMPLES
c.use_adaptive_sampling = True
c.adaptive_threshold = 0.015
try:
    _den = [i.identifier for i in c.bl_rna.properties['denoiser'].enum_items]
    print("available denoisers:", _den)
    if _den:
        c.denoiser = 'OPENIMAGEDENOISE' if 'OPENIMAGEDENOISE' in _den else _den[0]
        c.use_denoising = True
    else:
        c.use_denoising = False
        print("no denoiser available — raising samples instead")
except Exception as e:
    c.use_denoising = False
    print("denoise unavailable:", e)
c.max_bounces = 16
c.transmission_bounces = 16
c.transparent_max_bounces = 32
c.glossy_bounces = 8
c.diffuse_bounces = 4
c.caustics_reflective = False
c.caustics_refractive = True   # key light must bend through the glass to reach the diorama

try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    gpu_found = False
    if "--gpu" in argv:  # CUDA kernel compile fails on GB10/Blender 4.0 — opt-in only
        for dt in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = dt
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dt]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dt)
                    c.device = 'GPU'
                    gpu_found = True
                    print("CYCLES GPU:", dt, [d.name for d in gpus])
                    break
            except Exception as e:
                print("cycles device", dt, "failed:", e)
    if not gpu_found:
        c.device = 'CPU'
        print("CYCLES CPU render (20-core)")
except Exception as e:
    c.device = 'CPU'
    print("cycles prefs failed:", e)

try:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
except Exception as e:
    print("view transform:", e)
scene.view_settings.exposure = 0.55

scene.render.film_transparent = False
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100

# ---------------------------------------------------------------- render
def do_render(tag, loc, target, lens, res=None):
    if res:
        scene.render.resolution_x, scene.render.resolution_y = res
    cam_d.lens = lens
    aim(cam, loc, target)
    path = os.path.join(SHOTS, f"orn_{tag}.png")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path, os.path.getsize(path), "bytes")

SHOTS_CFG = {
    "hero":  ((0, -14.8, 5.0), (0, 0, 4.30), 62),
    "side":  ((9.8, 9.8, 5.2), (0, 0, 4.20), 62),
    # low camera: sight-line to the trolley must pass under the opaque band (z<1.95)
    "close": ((0, -8.6, 1.75), (0, 0, 1.55), 80),
}
if "--hide" in argv:
    # diagnostic: hide objects whose name matches any comma-separated pattern
    for o in bpy.data.objects:
        if any(p.lower() in o.name.lower() for p in arg("--hide").split(",")):
            o.hide_render = True
            print("HID:", o.name)
if "--debug" in argv:
    # interior inspection: hide glass + decal, flat straight-on views
    glass.hide_render = True
    decal.hide_render = True
    c.samples = 64
    do_render("debug_interior", (0, -6.5, 1.6), (0, 0, 1.5), 70, res=(900, 900))
    do_render("debug_lanterns", (0, -7.5, 4.4), (0, 0, 4.3), 70, res=(1200, 500))
elif TEST:
    do_render("test", *SHOTS_CFG["hero"], res=(600, 800))
elif RENDER == "all":
    for tag in ("hero", "side", "close"):
        do_render(tag, *SHOTS_CFG[tag])
elif RENDER in SHOTS_CFG:
    do_render(RENDER, *SHOTS_CFG[RENDER])

# ---------------------------------------------------------------- GLB export (alpha glass for web)
if DO_EXPORT:
    glass.data.materials[0] = M["glass_web"]
    for mmod in glass.modifiers:
        mmod.show_render = False
        mmod.show_viewport = False
    for o in bpy.data.objects:
        o.select_set(o.type == 'MESH')
    bpy.context.view_layer.objects.active = glass
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    def export():
        bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format='GLB',
                                  export_apply=True, export_yup=True, use_selection=True)
    try:
        export()
    except Exception as e:
        print("direct export failed (%s); enabling io_scene_gltf2..." % e)
        bpy.ops.preferences.addon_enable(module="io_scene_gltf2")
        export()
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in meshes)
    print("meshes:", len(meshes), "| polygons:", tris)
    print("EXPORTED OK:", OUT_GLB, os.path.getsize(OUT_GLB), "bytes")
else:
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(len(o.data.polygons) for o in meshes)
    print("meshes:", len(meshes), "| polygons:", tris)
    print("EXPORT skipped")