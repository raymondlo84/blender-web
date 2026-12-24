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
M["trolley"] = mat("Trolley Green", (0.16, 0.62, 0.30), rough=0.45)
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
Z0, Z1 = 0.35, 2.60   # band shell: "2026" at 0.50-1.10, band at 1.30-2.40 (photo layout)
decal_prof = [(r_at(Z0 + i * (Z1 - Z0) / 44.0) + 0.05, Z0 + i * (Z1 - Z0) / 44.0) for i in range(45)]
decal = revolve("Print Band", decal_prof, N=96, uv=True, smooth=True)
decal.data.materials.append(M["decal"])
decal.visible_shadow = False

# ---------------------------------------------------------------- interior: snow fill
# Photo-fact-checked layout (settles the video's conflicting reads): band LOW
# (z 1.30-2.40) hugging the base curve, "2026" below it, and the whole diorama
# ABOVE the band — the photo shows scene elements "above the band", so the train
# reads complete with zero occlusion. Snow: molded drift filling the lower bulb,
# flat-domed surface at z~2.3 ("snow fills the bottom of the sphere", f_011).
snow_prof = [(0.0, 0.0)]
snow_prof += [(max(0.0, r_at(z) - 0.06), z) for z in [0.05 + i * (1.90 - 0.05) / 28.0 for i in range(29)]]
snow_prof += [(2.70, 2.00), (2.62, 2.10), (2.45, 2.18), (2.10, 2.25), (1.20, 2.29), (0.0, 2.30)]
snow = revolve("Snow Fill", snow_prof, N=72, smooth=True)
snow.data.materials.append(M["snow"])
for k, (mx, my) in enumerate([(1.5, 0.7), (-1.6, -0.5), (0.3, -1.7)]):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5, segments=20, ring_count=12, location=(mx, my, 2.26))
    mnd = bpy.context.object
    mnd.scale = (1, 1, 0.35)
    finish(mnd, f"Snow Mound {k+1}", M["snow"], smooth=True)

# ---------------------------------------------------------------- interior: trolley (2.2x scale)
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

trolley = box("Trolley Body", (0, 0, 3.21), (2.2, 1.05, 0.62), M["trolley"])
bv = trolley.modifiers.new("Bevel", 'BEVEL'); bv.width = 0.09; bv.segments = 3

# fact-check additions (f_011 "white/cream band", f_040 "red trim + rear stack")
M["cream"] = mat("Cream", (0.92, 0.88, 0.78), rough=0.5)
box("Trolley Cream Band L", (0, -0.545, 3.21), (2.1, 0.04, 0.14), M["cream"])
box("Trolley Cream Band R", (0, 0.545, 3.21), (2.1, 0.04, 0.14), M["cream"])
box("Trolley Red Trim", (0, 0, 3.535), (2.24, 1.09, 0.06), M["wheel"])
cyl("Trolley Stack", 0.09, 0.42, (-0.85, -0.30, 3.73), M["wheel"], verts=12)
cyl("Trolley Stack Cap", 0.125, 0.07, (-0.85, -0.30, 3.975), M["wheel"], verts=12)

cyl("Axle", 0.055, 1.35, (0, 0, 2.70), M["axle"], rot=(math.pi / 2, 0, 0))
box("Axle Bracket L", (0, -0.20, 2.775), (0.10, 0.06, 0.24), M["axle"])
box("Axle Bracket R", (0, 0.20, 2.775), (0.10, 0.06, 0.24), M["axle"])
for wx in (-0.85, 0.85):
    for wy in (-0.60, 0.60):
        tag = f"{'F' if wx < 0 else 'R'}{'L' if wy < 0 else 'R'}"
        tor(f"Wheel Rim {tag}", 0.34, 0.065, (wx, wy, 2.70), M["wheel"], rot=(math.pi / 2, 0, 0))
        cyl(f"Wheel Hub {tag}", 0.10, 0.14, (wx, wy, 2.70), M["hub"], rot=(math.pi / 2, 0, 0), verts=12)
        for k in range(6):
            a = k * math.pi / 3.0
            d = Vector((math.cos(a), 0, math.sin(a)))
            sp = cyl(f"Wheel Spoke {tag}{k}", 0.027, 0.62, (wx, wy, 2.70), M["hub"], verts=8)
            sp.rotation_mode = 'QUATERNION'
            sp.rotation_quaternion = d.to_track_quat('Z', 'Y')

# gifts — red one rests on the snow drift at front-left; green one rides the cart
box("Gift Red", (-1.9, 0.35, 2.47), (0.55, 0.55, 0.47), M["gift_red"], rot=(0, 0, 0.4))
box("Gift Red Ribbon A", (-1.9, 0.35, 2.475), (0.57, 0.12, 0.49), M["ribbon_gold"], rot=(0, 0, 0.4))
box("Gift Red Ribbon B", (-1.9, 0.35, 2.475), (0.12, 0.57, 0.49), M["ribbon_gold"], rot=(0, 0, 0.4))
box("Gift Green", (0.55, -0.30, 3.69), (0.38, 0.38, 0.34), M["gift_green"], rot=(0, 0, -0.3))
box("Gift Green Ribbon", (0.55, -0.30, 3.695), (0.40, 0.10, 0.36), M["ribbon_white"], rot=(0, 0, -0.3))
box("Gift Green Ribbon B", (0.55, -0.30, 3.695), (0.10, 0.40, 0.36), M["ribbon_white"], rot=(0, 0, -0.3))

# sack — settles into the snow drift at front-right
sph("Sack", 0.42, (1.9, 0.2, 2.68), M["sack"], scale=(1, 0.85, 1.05))
tor("Sack Neck", 0.14, 0.05, (1.9, 0.2, 3.09), mat("Sack Neck Dark", (0.42, 0.05, 0.06), rough=0.6))

# main figure: Santa-hat mouse driver — 1.72 cm tall = 27% of bulb width (video: 25-30%)
fx = 0.0
cyl("Figure Torso", 0.24, 0.62, (fx, 0.0, 3.83), M["coat"], verts=16)
sph("Figure Head", 0.30, (fx, 0.0, 4.37), M["black"])
sph("Figure Ear L", 0.17, (fx - 0.32, 0.0, 4.49), M["black"])
sph("Figure Ear R", 0.17, (fx + 0.32, 0.0, 4.49), M["black"])
sph("Figure Muzzle", 0.16, (fx, -0.23, 4.34), M["tan"], scale=(1, 0.7, 0.75))
for sgn, tag in ((-1, "L"), (1, "R")):
    arm = cyl(f"Figure Arm {tag}", 0.085, 0.50, (fx + sgn * 0.38, 0.0, 3.85), M["coat"], verts=10)
    arm.rotation_euler = (0, -sgn * 0.9, 0)   # out-and-down, mittens at the tips
    sph(f"Figure Mitten {tag}", 0.11, (fx + sgn * 0.576, 0.0, 3.695), M["ribbon_white"])
bpy.ops.mesh.primitive_cone_add(radius1=0.33, radius2=0.04, depth=0.55,
                                location=(fx, 0.03, 4.85), rotation=(-0.31, 0, 0), vertices=16)
finish(bpy.context.object, "Figure Hat", M["coat"], smooth=True)
tor("Figure Hat Brim", 0.30, 0.085, (fx, 0.03, 4.63), M["ribbon_white"], rot=(-0.31, 0, 0))
sph("Figure Pompom", 0.125, (fx, 0.114, 5.11), M["ribbon_white"])

# second small figure in red with a red hat, behind the driver (f_011, f_014)
cyl("Figure2 Torso", 0.17, 0.42, (-0.55, 0.42, 3.73), M["sack"], verts=12)
sph("Figure2 Head", 0.15, (-0.55, 0.42, 4.03), M["tan"])
bpy.ops.mesh.primitive_cone_add(radius1=0.16, radius2=0.02, depth=0.30,
                                location=(-0.55, 0.43, 4.21), rotation=(-0.2, 0, 0), vertices=12)
finish(bpy.context.object, "Figure2 Hat", M["sack"], smooth=True)

# ---------------------------------------------------------------- printed lantern row
# Fact-check (photo: "flat graphic decals" on a printed string; f_014 "illustrations",
# f_040 "printed icons", f_024 "illustrated motifs"): the lanterns are PRINTED on the
# glass, not 3D objects — second decal shell on the shoulder with a PIL-drawn icon row.
TEX_LAN = os.path.join(ROOT, "public/textures/ornament_lanterns.png")
LZ0, LZ1 = 5.35, 6.35   # near the neck, above the diorama (f_014: "above the banner, near the neck")
lant_prof = [(r_at(LZ0 + i * (LZ1 - LZ0) / 20.0) + 0.05, LZ0 + i * (LZ1 - LZ0) / 20.0)
             for i in range(21)]
lant = revolve("Lantern Row", lant_prof, N=96, uv=True, smooth=True)
M["lant"] = bpy.data.materials.new("Lantern Row Print")
M["lant"].use_nodes = True
_nt2 = M["lant"].node_tree
_b2 = _nt2.nodes["Principled BSDF"]
_tex2 = _nt2.nodes.new("ShaderNodeTexImage")
_tex2.image = bpy.data.images.load(TEX_LAN)
_tex2.location = (-420, 0)
_nt2.links.new(_tex2.outputs["Color"], _b2.inputs["Base Color"])
_nt2.links.new(_tex2.outputs["Alpha"], _b2.inputs["Alpha"])
_b2.inputs["Roughness"].default_value = 0.4
M["lant"].blend_method = 'BLEND'
M["lant"].use_backface_culling = True
lant.data.materials.append(M["lant"])
lant.visible_shadow = False

# ---------------------------------------------------------------- interior: poinsettias (1.8x, on the snow drift)
for cx, cy in ((1.95, -0.85), (-1.9, -1.15)):
    for k in range(5):
        a = k * 2 * math.pi / 5.0
        p = sph(f"Poinsettia Petal {cx:.1f}_{k}", 0.09,
                (cx + 0.117 * math.cos(a), cy + 0.117 * math.sin(a), 2.30),
                M["petal"], scale=(1.5, 0.75, 0.32), rot=(0, 0, a))
    sph(f"Poinsettia Center {cx:.1f}", 0.058, (cx, cy, 2.32), M["gold"])
    for k in range(3):
        a = k * 2 * math.pi / 3.0 + 0.5
        sph(f"Poinsettia Leaf {cx:.1f}_{k}", 0.081,
            (cx + 0.153 * math.cos(a), cy + 0.153 * math.sin(a), 2.28),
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

# interior fill: one gentle warm point in front of the diorama (the scene sits
# above the band now, so the key light reaches it directly through the glass)
pd2 = bpy.data.lights.new("Interior Fill", 'POINT')
pd2.energy = 2.5
pd2.color = (1.0, 0.92, 0.80)
pd2.shadow_soft_size = 0.30
po2 = bpy.data.objects.new("Interior Fill", pd2)
COLL.objects.link(po2)
po2.location = (1.3, -1.5, 2.0)   # off the camera→stripe mirror ray (no center glare disc)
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
    # Low angles: sight-line to the trolley (z 0.85-1.95) must cross the glass BELOW
    # the opaque band (z 1.95-3.15) — high cameras hide the train behind the band.
    # Matches the retail photo's "low angle looking up" too.
    "hero":  ((0, -14.5, 1.75), (0, 0, 3.80), 54),
    "side":  ((9.8, 9.8, 3.4), (0, 0, 4.10), 58),
    # pulled back to frame the whole scene: band low, train above it, lanterns near neck
    "close": ((0, -11.5, 2.6), (0, 0, 3.7), 62),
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