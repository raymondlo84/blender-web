"""make_snow_globe.py — "Journey Home for the Holidays" snow globe (Kinkade-style homage).

Run headless:  blender --background --python tools/make_snow_globe.py
Exports public/models/snow-globe.glb

Layout (Blender Z-up; glTF export flips to Y-up automatically):
  oval wood base + gold plaque → snow mound → glass globe (village inside)
  → silver compass-star topper; track ellipse + two tunnel portals on the base;
  fence, stream, snowman, figures, pines; green/red train (animated web-side).
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler, noise

random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
COLL = bpy.context.collection
print("== snow globe build start ==")

# ---------- helpers ----------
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

def link(obj):
    COLL.objects.link(obj)
    return obj

def finish(obj, name, material, smooth=False):
    obj.name = name
    if material is not None:
        obj.data.materials.append(material)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj

def ellipsoid(name, loc, scale, material, segs=32, rings=16, disp=0.0, seed=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=segs, ring_count=rings, location=loc)
    o = bpy.context.object
    o.scale = scale
    if disp > 0:
        bm = bmesh.new(); bm.from_mesh(o.data)
        off = Vector((seed * 9.1, seed * 4.7, seed * 2.3))
        for v in bm.verts:
            n = noise.noise(v.co * 1.8 + off)
            v.co *= 1.0 + disp * n
        bm.to_mesh(o.data); bm.free()
    return finish(o, name, material, smooth=True)

def box(name, loc, scale, material, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = scale
    return finish(o, name, material)

def cyl(name, loc, scale, material, rot=(0, 0, 0), verts=24):
    bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=1, vertices=verts, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = scale
    return finish(o, name, material, smooth=True)

def gable_roof(name, loc, w, d, h, material):
    """Triangular-prism gable roof centered at loc (eave plane z = loc.z)."""
    bm = bmesh.new()
    hw, hd = w / 2, d / 2
    A = bm.verts.new((-hw, -hd, 0)); B = bm.verts.new((hw, -hd, 0))
    C = bm.verts.new((hw, hd, 0));   D = bm.verts.new((-hw, hd, 0))
    E = bm.verts.new((0, -hd, h));   F = bm.verts.new((0, hd, h))
    bm.faces.new((A, B, E)); bm.faces.new((C, D, F))
    bm.faces.new((A, E, F, D)); bm.faces.new((B, C, F, E))
    bm.normal_update()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me))
    o.location = loc
    return finish(o, name, material)

def join_objects(objs, name):
    """Merge several meshes into one object (keeps materials as slots)."""
    ctx = {"active_object": objs[0], "selected_editable_objects": objs, "object": objs[0]}
    with bpy.context.temp_override(**ctx):
        bpy.ops.object.join()
    joined = bpy.context.object
    joined.name = name
    return joined

def merge_bm(name, material, builder):
    """builder(bm) fills a bmesh; returns one object."""
    bm = bmesh.new()
    builder(bm)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me))
    return finish(o, name, material)

# ---------- materials ----------
M = {
    "wood":      mat("Dark Wood", (0.23, 0.11, 0.07), rough=0.28),
    "wood_lite": mat("Fence Wood", (0.55, 0.40, 0.24), rough=0.75),
    "gold":      mat("Gold", (0.85, 0.65, 0.22), metallic=0.9, rough=0.5),
    "silver":    mat("Silver", (0.85, 0.87, 0.92), metallic=1.0, rough=0.16,
                     emissive=(0.30, 0.33, 0.40), strength=0.5),
    "snow":      mat("Snow", (0.86, 0.89, 0.95), rough=0.72),
    "ice":       mat("Ice", (0.58, 0.76, 0.94), rough=0.08),
    "glass":     mat("Glass", (0.85, 0.92, 1.0), rough=0.04, alpha=0.13),
    "pine":      mat("Pine Green", (0.05, 0.20, 0.08), rough=0.8),
    "church":    mat("Church Walls", (0.87, 0.76, 0.52), rough=0.6),
    "slate":     mat("Slate Roof", (0.16, 0.18, 0.24), rough=0.55),
    "cottage":   mat("Cottage Walls", (0.90, 0.80, 0.55), rough=0.6),
    "housewall": mat("House Walls", (0.92, 0.92, 0.90), rough=0.6),
    "teal":      mat("Teal Trim", (0.16, 0.52, 0.52), rough=0.45),
    "greenroof": mat("Green Roof", (0.13, 0.34, 0.20), rough=0.55),
    "losetw":    mat("Lodge Walls", (0.62, 0.45, 0.30), rough=0.65),
    "glow":      mat("Window Glow", (1.0, 0.85, 0.55), rough=0.4,
                     emissive=(1.0, 0.70, 0.32), strength=1.35),
    "bulb":      mat("String Light", (1.0, 0.85, 0.6), rough=0.4,
                     emissive=(1.0, 0.75, 0.42), strength=2.0),
    "train_g":   mat("Train Green", (0.14, 0.45, 0.18), rough=0.4),
    "train_r":   mat("Train Red", (0.72, 0.12, 0.12), rough=0.4),
    "black":     mat("Iron Black", (0.07, 0.07, 0.08), rough=0.5),
    "stone":     mat("Tunnel Stone", (0.55, 0.46, 0.35), rough=0.85),
    "dark":      mat("Tunnel Dark", (0.09, 0.08, 0.075), rough=0.95),
    "flake":     mat("Globe Snow Flakes", (0.95, 0.96, 1.0), rough=0.6),
    "coat_brown": mat("Coat Brown", (0.55, 0.38, 0.22), rough=0.8),
    "coat_blue":  mat("Coat Blue", (0.30, 0.50, 0.80), rough=0.8),
    "skin":      mat("Skin", (0.85, 0.65, 0.50), rough=0.7),
    "red":       mat("Red", (0.65, 0.10, 0.10), rough=0.6),
    "plaque_txt": mat("Plaque Text", (0.05, 0.04, 0.02), metallic=0.0, rough=0.5),
}

# ---------- base (oval plinth) ----------
BASE_TOP = 0.58
cyl("Base Lower", (0, 0, 0.15), (3.20, 2.20, 0.30), M["wood"], verts=64)
cyl("Base Gold Bead", (0, 0, 0.305), (3.10, 2.10, 0.025), M["gold"], verts=64)
cyl("Base Upper", (0, 0, 0.44), (3.02, 2.02, 0.28), M["wood"], verts=64)

# plaque + text (front face, +Y)
box("Plaque", (0, 1.99, 0.44), (1.95, 0.06, 0.46), M["gold"])
for sx in (-0.90, 0.90):
    cyl("Plaque Screw", (sx, 2.025, 0.44), (0.014, 0.014, 0.03), M["plaque_txt"], rot=(math.pi/2, 0, 0), verts=12)

def plaque_text(body, size, z):
    cu = bpy.data.curves.new("txt", 'FONT')
    cu.body = body
    cu.size = size
    cu.align_x = 'CENTER'
    cu.extrude = 0.006
    o = link(bpy.data.objects.new("PlaqueText", cu))
    o.location = (0, 2.028, z)
    o.rotation_euler = (math.pi / 2, 0, math.pi)   # faces +Y, reads correctly from front
    deps = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(deps))
    baked = link(bpy.data.objects.new("Plaque Text", me))
    baked.location = o.location
    baked.rotation_euler = o.rotation_euler
    baked.data.materials.append(M["plaque_txt"])
    bpy.data.objects.remove(o)
    return baked

plaque_text("Thomas Kinkade", 0.16, 0.52)
plaque_text("Journey Home For The Holidays", 0.10, 0.34)

# ---------- snow mound + shoulders ----------
MOUND_C = (0.0, -0.05, 0.62); MOUND_R = (2.30, 1.35, 0.80)
def mound_z(x, y):
    dx = (x - MOUND_C[0]) / MOUND_R[0]; dy = (y - MOUND_C[1]) / MOUND_R[1]
    q = 1 - dx*dx - dy*dy
    return BASE_TOP if q <= 0 else MOUND_C[2] + MOUND_R[2] * math.sqrt(q)

ellipsoid("Snow Mound", MOUND_C, MOUND_R, M["snow"], segs=48, rings=24, disp=0.045, seed=3.1)
ellipsoid("Mound Shoulder L", (-1.80, 0.10, 0.58), (0.55, 0.55, 0.55), M["snow"], segs=24, rings=12, disp=0.06, seed=5.2)
ellipsoid("Mound Shoulder R", (1.80, 0.10, 0.58), (0.55, 0.55, 0.55), M["snow"], segs=24, rings=12, disp=0.06, seed=8.7)

# ---------- railroad track (ellipse) + tunnels ----------
TR = dict(cx=0.0, cy=0.15, rx=2.50, rz=1.65, z=0.615)
def ellipse_curve(name, rx, rz, z, bevel, material, res=2):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); N = 96; sp.points.add(N - 1)
    for i in range(N):
        th = i / N * 2 * math.pi
        sp.points[i].co = (TR['cx'] + rx * math.cos(th), TR['cy'] + rz * math.sin(th), z, 1)
    cu.bevel_depth = bevel; cu.bevel_resolution = res; cu.use_fill_caps = True
    o = link(bpy.data.objects.new(name, cu))
    o.data.materials.append(material)
    return o

bed = ellipse_curve("Track Bed", TR['rx'], TR['rz'], 0.60, 0.055, mat("Track Bed Mat", (0.10, 0.09, 0.085), rough=0.9))
bed.scale = (1, 1, 0.5)
rail_mat = mat("Rail Silver", (0.34, 0.35, 0.37), metallic=0.0, rough=0.9)
ellipse_curve("Rail Inner", TR['rx'] - 0.05, TR['rz'] - 0.05, 0.648, 0.014, rail_mat)
ellipse_curve("Rail Outer", TR['rx'] + 0.05, TR['rz'] + 0.05, 0.648, 0.014, rail_mat)

# sleepers merged
def sleepers(bm):
    for i in range(56):
        th = i / 56 * 2 * math.pi
        x = TR['cx'] + TR['rx'] * math.cos(th); y = TR['cy'] + TR['rz'] * math.sin(th)
        rot = Euler((0, 0, th)).to_matrix().to_4x4()
        m = Matrix.Translation((x, y, 0.612)) @ rot @ Matrix.Diagonal((0.17, 0.055, 0.03, 1))
        bmesh.ops.create_cube(bm, size=1, matrix=m)
merge_bm("Track Sleepers", mat("Sleeper Wood", (0.22, 0.15, 0.10), rough=0.85), sleepers)

# ---------- tunnels: deep dark bore following the track + stone portal arches ----------
# A long dark bore the train disappears into (not a stub), framed by stone arches.
# Kept trim so it stays on the base — the track runs right at the base edge.
TUN_BORE_R = 0.40   # dark passage radius — clears the 0.977 loco stack with margin

def _tunnel_tube(name, th0, th1, radius, material):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'
    sp = cu.splines.new('POLY'); N = 48; sp.points.add(N)
    for i in range(N + 1):
        th = th0 + (th1 - th0) * i / N
        sp.points[i].co = (TR['cx'] + TR['rx'] * math.cos(th),
                           TR['cy'] + TR['rz'] * math.sin(th), TR['z'], 1)
    cu.bevel_depth = radius; cu.bevel_resolution = 12; cu.use_fill_caps = False
    o = link(bpy.data.objects.new(name, cu))
    o.data.materials.append(material)
    return o

def tunnel_arch(th, name="Tunnel Arch"):
    """Stone portal arch (torus, lower half buried) framing the tunnel mouth."""
    px, py = TR['cx'] + TR['rx'] * math.cos(th), TR['cy'] + TR['rz'] * math.sin(th)
    tan = Vector((-TR['rx'] * math.sin(th), TR['rz'] * math.cos(th), 0)).normalized()
    bpy.ops.mesh.primitive_torus_add(major_radius=0.46, minor_radius=0.055,
                                     location=(px, py, TR['z']),
                                     major_segments=32, minor_segments=12)
    arch = finish(bpy.context.object, name, M["stone"], smooth=True)
    arch.rotation_mode = 'QUATERNION'
    arch.rotation_quaternion = tan.to_track_quat('Z', 'Y')
    return arch, Vector((px, py)), tan

# right tunnel 10°→60°, left tunnel 130°→180° (train travels toward increasing θ)
R0, R1 = math.radians(10), math.radians(60)
L0, L1 = math.radians(130), math.radians(180)
_tunnel_tube("Tunnel Bore", R0, R1, TUN_BORE_R, M["dark"])
_tunnel_tube("Tunnel Bore", L0, L1, TUN_BORE_R, M["dark"])
# portal arch at both ends of each tunnel
tunnel_arch(R0); tunnel_arch(R1); tunnel_arch(L1)
archL, pL, tanL = tunnel_arch(L0)   # left entrance — wreath goes here

# wreath + bow on the left entrance arch
wz = TR['z'] + 0.46 + 0.05
wx, wy = pL.x + tanL.x * 0.05, pL.y + tanL.y * 0.05
bpy.ops.mesh.primitive_torus_add(major_radius=0.09, minor_radius=0.028, location=(wx, wy, wz),
                                 rotation=(math.pi / 2, 0, math.atan2(tanL.y, tanL.x) + math.pi / 2),
                                 major_segments=24, minor_segments=10)
finish(bpy.context.object, "Wreath", M["pine"], smooth=True)
box("Bow", (wx, wy, wz + 0.10), (0.09, 0.034, 0.05), M["red"])

# ---------- fence along the mound's front edge ----------
def fence(bm):
    xs = [(-1.0 + i * 0.3333) for i in range(7)]
    tops = []
    for x in xs:
        y = 1.18 - 0.08 * (x / 1.0) ** 2
        z = mound_z(x, y)
        m = Matrix.Translation((x, y, z + 0.11)) @ Matrix.Diagonal((0.045, 0.045, 0.22, 1))
        bmesh.ops.create_cube(bm, size=1, matrix=m)
        tops.append((x, y, z))
    for i in range(len(tops) - 1):
        x0, y0, z0 = tops[i]; x1, y1, z1 = tops[i + 1]
        for rz in (0.075, 0.165):
            mid = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2 + rz)
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            m = (Matrix.Translation(mid) @ Euler((0, 0, ang)).to_matrix().to_4x4()
                 @ Matrix.Diagonal((L, 0.03, 0.03, 1)))
            bmesh.ops.create_cube(bm, size=1, matrix=m)
merge_bm("Fence", M["wood_lite"], fence)

# ---------- frozen stream (winding glossy ice ribbon down the front slope) ----------
stream_pts = [(0.40, -0.50), (0.18, -0.10), (-0.08, 0.32), (0.10, 0.72), (0.26, 1.08)]
def stream(bm):
    for i in range(len(stream_pts) - 1):
        (x0, y0), (x1, y1) = stream_pts[i], stream_pts[i + 1]
        for s in range(3):
            t = s / 3.0
            x = x0 + (x1 - x0) * t; y = y0 + (y1 - y0) * t
            z = mound_z(x, y) + 0.02
            ang = math.atan2(y1 - y0, x1 - x0)
            m = (Matrix.Translation((x, y, z)) @ Euler((0, 0, ang)).to_matrix().to_4x4()
                 @ Matrix.Diagonal((0.62, 0.36, 0.12, 1)))
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.5, matrix=m)
merge_bm("Frozen Stream", M["ice"], stream)
for p in bpy.data.objects["Frozen Stream"].data.polygons:
    p.use_smooth = True

# ---------- pines (all foliage + all snow caps merged) ----------
def pine_at(bm_green, bm_snow, x, y, h, z=None):
    z = mound_z(x, y) - 0.02 if z is None else z
    tiers = 3
    for k in range(tiers):
        fr = k / tiers
        r = h * (0.30 - 0.075 * k)
        th = h * 0.42
        cz = z + h * (0.18 + 0.27 * k)
        m = Matrix.Translation((x, y, cz + th / 2)) @ Matrix.Diagonal((r, r, th, 1))
        bmesh.ops.create_cone(bm_green, cap_ends=True, cap_tris=False, segments=10,
                              radius1=1.0, radius2=0.0, depth=1.0, matrix=m)
        # snow cap: slightly wider, short cone at tier top
        m2 = Matrix.Translation((x, y, cz + th * 0.72)) @ Matrix.Diagonal((r * 0.8, r * 0.8, th * 0.5, 1))
        bmesh.ops.create_cone(bm_snow, cap_ends=True, cap_tris=False, segments=10,
                              radius1=1.0, radius2=0.0, depth=1.0, matrix=m2)
    mtr = Matrix.Translation((x, y, z + 0.05)) @ Matrix.Diagonal((h * 0.06, h * 0.06, 0.14, 1))
    bmesh.ops.create_cone(bm_green, cap_ends=True, cap_tris=False, segments=8,
                          radius1=1.0, radius2=1.0, depth=1.0, matrix=mtr)

bm_g, bm_s = bmesh.new(), bmesh.new()
# outside: left cluster, front row, right group, portal tree
for (x, y, h) in [(-1.80, 0.15, 1.05), (-1.50, -0.55, 1.15),
                  (1.80, 0.10, 1.00), (1.50, -0.60, 1.10),
                  (-0.95, 0.55, 0.50), (0.95, 0.45, 0.50),
                  (-1.10, -0.90, 0.68), (1.10, -0.90, 0.68)]:
    pine_at(bm_g, bm_s, x, y, h)
me = bpy.data.meshes.new("pines_g"); bm_g.to_mesh(me); bm_g.free()
o = link(bpy.data.objects.new("Pines Foliage", me)); finish(o, "Pines Foliage", M["pine"])
me = bpy.data.meshes.new("pines_s"); bm_s.to_mesh(me); bm_s.free()
o = link(bpy.data.objects.new("Pines Snow", me)); finish(o, "Pines Snow", M["snow"])

# ---------- figures: snowman, children, sled rider, dog ----------
def sphere(name, loc, r, material, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=16, ring_count=12, location=loc)
    o = bpy.context.object; o.scale = scale
    return finish(o, name, material, smooth=True)

sx, sy = 0.55, 0.95
sz = mound_z(sx, sy)
sphere("Snowman Base", (sx, sy, sz + 0.12), 0.13, M["snow"])
sphere("Snowman Mid", (sx, sy, sz + 0.30), 0.095, M["snow"])
sphere("Snowman Head", (sx, sy, sz + 0.43), 0.065, M["snow"])
cyl("Snowman Hat", (sx, sy, sz + 0.52), (0.055, 0.055, 0.075), M["black"], verts=16)
cyl("Snowman Hat Brim", (sx, sy, sz + 0.485), (0.085, 0.085, 0.014), M["black"], verts=16)
bpy.ops.mesh.primitive_torus_add(major_radius=0.072, minor_radius=0.02, location=(sx, sy, sz + 0.365),
                                 major_segments=20, minor_segments=8)
finish(bpy.context.object, "Snowman Scarf", M["red"], smooth=True)
bpy.ops.mesh.primitive_cone_add(radius1=0.016, radius2=0, depth=0.07, location=(sx, sy + 0.075, sz + 0.43),
                                rotation=(-math.pi / 2, 0, 0), vertices=10)
finish(bpy.context.object, "Snowman Nose", mat("Carrot", (0.9, 0.45, 0.1), rough=0.6))
for sgn in (-1, 1):
    cyl("Snowman Arm", (sx + sgn * 0.13, sy, sz + 0.34), (0.011, 0.011, 0.10), M["coat_blue"],
        rot=(0, sgn * 1.1, 0), verts=8)

# child in blue by the stream
cx, cy = 0.18, 1.02
cz = mound_z(cx, cy)
cyl("Child Body", (cx, cy, cz + 0.115), (0.058, 0.058, 0.115), M["coat_blue"], verts=12)
sphere("Child Head", (cx, cy, cz + 0.27), 0.055, M["skin"])
cyl("Child Hat", (cx, cy, cz + 0.315), (0.058, 0.058, 0.025), M["red"], verts=12)

# figure in brown coat + green hat with candy cane, dog at feet
bx, by = 0.95, 0.78
bz = mound_z(bx, by)
cyl("Visitor Body", (bx, by, bz + 0.14), (0.065, 0.065, 0.14), M["coat_brown"], verts=12)
sphere("Visitor Head", (bx, by, bz + 0.32), 0.058, M["skin"])
cyl("Visitor Hat", (bx, by, bz + 0.37), (0.065, 0.065, 0.035), M["greenroof"], verts=12)
cyl("Candy Cane", (bx + 0.115, by + 0.02, bz + 0.25), (0.015, 0.015, 0.14), M["red"], verts=8)
sphere("Dog", (bx + 0.13, by - 0.13, bz + 0.055), 0.055, M["coat_brown"], scale=(1.5, 1.0, 0.9))

# person on a red sled, left slope
ux, uy = -1.35, 0.55
uz = mound_z(ux, uy)
box("Sled", (ux, uy, uz + 0.04), (0.12, 0.30, 0.03), M["red"], rot=(0.12, 0, 0.5))
cyl("Sled Rider", (ux, uy - 0.02, uz + 0.14), (0.055, 0.055, 0.10), M["coat_blue"], rot=(0.5, 0, 0.5), verts=12)
sphere("Sled Rider Head", (ux + 0.025, uy + 0.015, uz + 0.26), 0.05, M["skin"])

# ---------- glass globe + village inside ----------
GLOBE_C = (0.0, -0.55, 2.70); GLOBE_R = 2.05
glass = bpy.ops.mesh.primitive_uv_sphere_add(radius=GLOBE_R, segments=64, ring_count=40, location=GLOBE_C)
glass = finish(bpy.context.object, "Glass Globe", M["glass"], smooth=True)

FLOOR_C = (0.0, -0.55, 1.30); FLOOR_R = (1.45, 1.40, 0.60)
def floor_z(x, y):
    dx = (x - FLOOR_C[0]) / FLOOR_R[0]; dy = (y - FLOOR_C[1]) / FLOOR_R[1]
    q = 1 - dx*dx - dy*dy
    return FLOOR_C[2] + FLOOR_R[2] * math.sqrt(q) if q > 0 else FLOOR_C[2]

ellipsoid("Village Floor", (0, -0.55, 1.30), (1.45, 1.40, 0.60), M["snow"], segs=40, rings=20, disp=0.03, seed=11.0)
ellipsoid("Church Hill", (0, -1.15, 1.80), (0.62, 0.55, 0.42), M["snow"], segs=24, rings=12, disp=0.04, seed=2.2)

glow_boxes = []  # collect window meshes for merge per building

# --- church on the hill ---
chz = 2.16
box("Church Nave", (0, -1.15, chz + 0.20), (0.44, 0.62, 0.40), M["church"])
gable_roof("Church Roof", (0, -1.15, chz + 0.40), 0.50, 0.68, 0.24, M["slate"])
gable_roof("Church Roof Snow", (0, -1.15, chz + 0.43), 0.44, 0.62, 0.16, M["snow"])
box("Church Tower", (0, -0.78, chz + 0.45), (0.22, 0.22, 0.62), M["church"])
bpy.ops.mesh.primitive_cone_add(radius1=0.16, radius2=0, depth=0.62, location=(0, -0.78, chz + 1.05), vertices=4)
spire = finish(bpy.context.object, "Church Spire", M["slate"])
spire.rotation_euler = (0, 0, math.pi / 4)
box("Church Door", (0, -0.835, chz + 0.10), (0.10, 0.02, 0.18), M["wood"])
# church windows (emissive, merged)
def church_windows(bm):
    spots = [(-0.225, -1.28, chz + 0.22), (-0.225, -1.02, chz + 0.22), (0.225, -1.28, chz + 0.22),
             (0.225, -1.02, chz + 0.22), (0, -0.665, chz + 0.52), (0, -0.895, chz + 0.52)]
    for (x, y, z) in spots:
        m = Matrix.Translation((x, y, z)) @ Matrix.Diagonal((0.02, 0.10, 0.15, 1))
        bmesh.ops.create_cube(bm, size=1, matrix=m)
merge_bm("Church Windows", M["glow"], church_windows)

# --- yellow-cream cottage, front-left ---
kx, ky = -0.85, 0.15
kz = floor_z(kx, ky) - 0.02
box("Cottage Walls", (kx, ky, kz + 0.17), (0.52, 0.42, 0.34), M["cottage"])
gable_roof("Cottage Roof", (kx, ky, kz + 0.34), 0.60, 0.50, 0.20, M["snow"])
box("Cottage Porch", (kx, ky + 0.26, kz + 0.06), (0.30, 0.14, 0.05), M["wood_lite"])
box("Cottage Door", (kx, ky + 0.215, kz + 0.12), (0.09, 0.02, 0.16), M["wood"])
def cottage_windows(bm):
    for (x, y, z, sx_, sz_) in [(kx - 0.14, ky + 0.215, kz + 0.20, 0.10, 0.11),
                                 (kx + 0.14, ky + 0.215, kz + 0.20, 0.10, 0.11),
                                 (kx + 0.265, ky, kz + 0.20, 0.11, 0.11)]:
        m = Matrix.Translation((x, y, z)) @ Matrix.Diagonal((sx_, 0.02, sz_, 1))
        bmesh.ops.create_cube(bm, size=1, matrix=m)
merge_bm("Cottage Windows", M["glow"], cottage_windows)
box("Cottage Chimney", (kx - 0.15, ky - 0.08, kz + 0.48), (0.07, 0.07, 0.16), M["stone"])

# --- white house with teal trim + green gambrel roof, front-right ---
hx, hy = 0.85, 0.05
hz = floor_z(hx, hy) - 0.02
box("House Walls", (hx, hy, hz + 0.24), (0.50, 0.46, 0.48), M["housewall"])
gable_roof("House Roof Lower", (hx, hy, hz + 0.48), 0.58, 0.54, 0.14, M["greenroof"])
gable_roof("House Roof Upper", (hx, hy, hz + 0.62), 0.40, 0.54, 0.16, M["greenroof"])
gable_roof("House Roof Snow", (hx, hy, hz + 0.74), 0.30, 0.48, 0.10, M["snow"])
box("House Dormer", (hx, hy + 0.20, hz + 0.60), (0.14, 0.12, 0.12), M["housewall"])
box("House Trim", (hx, hy + 0.235, hz + 0.47), (0.52, 0.02, 0.03), M["teal"])
box("House Door", (hx, hy + 0.235, hz + 0.10), (0.10, 0.02, 0.18), M["teal"])
def house_windows(bm):
    for (x, y, z, w, h) in [(hx - 0.13, hy + 0.235, hz + 0.32, 0.10, 0.12),
                             (hx + 0.13, hy + 0.235, hz + 0.32, 0.10, 0.12),
                             (hx - 0.13, hy + 0.235, hz + 0.12, 0.10, 0.12),
                             (hx + 0.13, hy + 0.235, hz + 0.12, 0.10, 0.12),
                             (hx, hy + 0.265, hz + 0.60, 0.08, 0.08)]:
        m = Matrix.Translation((x, y, z)) @ Matrix.Diagonal((w, 0.02, h, 1))
        bmesh.ops.create_cube(bm, size=1, matrix=m)
merge_bm("House Windows", M["glow"], house_windows)

# --- small lodge, back-right ---
lx, ly = 1.05, -1.05
lz = floor_z(lx, ly) - 0.02
box("Lodge Walls", (lx, ly, lz + 0.12), (0.36, 0.32, 0.24), M["losetw"])
gable_roof("Lodge Roof", (lx, ly, lz + 0.24), 0.44, 0.40, 0.15, M["snow"])
def lodge_windows(bm):
    m = Matrix.Translation((lx, ly + 0.165, lz + 0.13)) @ Matrix.Diagonal((0.09, 0.02, 0.09, 1))
    bmesh.ops.create_cube(bm, size=1, matrix=m)
merge_bm("Lodge Windows", M["glow"], lodge_windows)

# --- indoor pines (merged into the outdoor pine meshes) ---
bm_g2, bm_s2 = bmesh.new(), bmesh.new()
for (x, y, h) in [(-1.15, -0.75, 0.55), (1.20, -0.60, 0.65), (-0.30, -1.30, 0.50),
                  (0.45, -1.35, 0.60), (-1.25, 0.35, 0.42), (1.30, 0.55, 0.45)]:
    pine_at(bm_g2, bm_s2, x, y, h, z=floor_z(x, y) - 0.02)
me = bpy.data.meshes.new("ipines_g"); bm_g2.to_mesh(me); bm_g2.free()
o = link(bpy.data.objects.new("Indoor Pines", me)); finish(o, "Indoor Pines", M["pine"])
me = bpy.data.meshes.new("ipines_s"); bm_s2.to_mesh(me); bm_s2.free()
o = link(bpy.data.objects.new("Indoor Pines Snow", me)); finish(o, "Indoor Pines Snow", M["snow"])

# --- string lights inside the globe (merged emissive spheres) ---
def string_lights(bm):
    spots = [(-0.85, 0.42, kz + 0.40), (-1.05, 0.05, kz + 0.36), (-0.62, 0.30, kz + 0.44),
             (0.85, 0.32, hz + 0.78), (1.10, 0.0, hz + 0.70), (0.60, 0.22, hz + 0.74),
             (0, -0.60, chz + 1.05), (-0.2, -0.9, chz + 0.7), (0.2, -1.4, chz + 0.6),
             (-1.15, -0.75, floor_z(-1.15, -0.75) + 0.5), (1.20, -0.60, floor_z(1.20, -0.60) + 0.6),
             (-0.30, -1.30, floor_z(-0.30, -1.30) + 0.45), (1.05, -0.85, lz + 0.35),
             (0.3, 0.6, 2.6), (-0.4, 0.7, 2.5), (0.0, 0.3, 3.0), (0.5, -0.2, 2.9), (-0.6, -0.3, 2.8)]
    for (x, y, z) in spots:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.024, matrix=Matrix.Translation((x, y, z)))
merge_bm("String Lights", M["bulb"], string_lights)

# --- swirling snow inside the globe (vertex-color seeds for the web shader) ---
def globe_snow(bm):
    # Per-flake seed/phase stamped on EVERY vertex of a flake, so the swirl shader
    # translates each flake rigidly. (A per-vertex position hash would alias across a
    # flake's ~0.03 radius and tear it into an angular shard-cloud.)
    seed_layer = bm.verts.layers.float.new("seed")
    phase_layer = bm.verts.layers.float.new("phase")
    for i in range(110):
        z = random.uniform(2.0, 4.30)
        rmax = min(1.70, math.sqrt(max(0.05, GLOBE_R**2 - (z - GLOBE_C[2])**2)) - 0.18)
        r = rmax * math.sqrt(random.random())
        th = random.random() * 2 * math.pi
        x = GLOBE_C[0] + r * math.cos(th); y = GLOBE_C[1] + r * math.sin(th)
        seed = random.random()
        phase = random.random()
        m = Matrix.Translation((x, y, z))
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=random.uniform(0.020, 0.038), matrix=m)
        for v in res['verts']:
            v[seed_layer] = seed
            v[phase_layer] = phase
merge_bm("Globe Snow", M["flake"], globe_snow)
for p in bpy.data.objects["Globe Snow"].data.polygons:
    p.use_smooth = True
# COLOR_0 carries the per-flake seed (R) + phase (G) to the swirl shader.
# Narrow near-white band: vertexColors multiplies into the diffuse, so full-range
# values would tint the flakes. Shader decodes: seed=(r-0.86)/0.14, phase=(g-0.88)/0.12
gs = bpy.data.objects["Globe Snow"]
colattr = gs.data.color_attributes.new(name="Color", type='BYTE_COLOR', domain='POINT')
try:
    gs.data.color_attributes.active_render = colattr
except Exception:
    pass
seedlayer = gs.data.attributes["seed"]
phaselayer = gs.data.attributes["phase"]
for i, v in enumerate(gs.data.vertices):
    s = seedlayer.data[i].value
    ph = phaselayer.data[i].value
    colattr.data[i].color = (0.86 + 0.14 * s, 0.88 + 0.12 * ph, 0.92 + 0.08 * s, 1.0)

# ---------- topper: domed finial + silver compass star ----------
ellipsoid("Topper Finial", (0, -0.55, 4.78), (0.17, 0.17, 0.11), M["silver"], segs=24, rings=12)
def compass_star(bm):
    center = Vector((0, 0, 0))
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.075, matrix=Matrix.Translation(center))
    for plane in (0, 1):  # 0 = XZ (faces Y), 1 = YZ (faces X)
        for i in range(8):
            a = i * math.pi / 4
            L = 0.34 if i % 2 == 0 else 0.20
            d = Vector((math.cos(a), 0, math.sin(a))) if plane == 0 else Vector((0, math.cos(a), math.sin(a)))
            quat = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
            m = Matrix.Translation(d * (L / 2 + 0.03)) @ quat @ Matrix.Diagonal((1, 1, 1, 1))
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=4,
                                  radius1=0.042, radius2=0.0, depth=1.0,
                                  matrix=m @ Matrix.Diagonal((1, 1, L, 1)))
star_me = bpy.data.meshes.new("Star"); star_bm = bmesh.new()
compass_star(star_bm); star_bm.to_mesh(star_me); star_bm.free()
star = link(bpy.data.objects.new("Star Topper", star_me))
star.location = (0, -0.55, 5.06)
finish(star, "Star Topper", M["silver"])

# ---------- train (empties + parts; animated web-side along the track ellipse) ----------
def train_group(name, builder):
    e = link(bpy.data.objects.new(name, None))
    e.empty_display_size = 0.1
    e.location = (0, 0, 0)
    parts = []
    ctx = {"active_object": None, "selected_editable_objects": [], "object": None}
    before = set(bpy.data.objects)
    builder()
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    for o in new:
        o.parent = e
        parts.append(o)
    return e, parts

def build_loco():
    cyl("Loco Boiler", (0.10, 0, 0.115), (0.075, 0.075, 0.30), M["train_g"], rot=(0, math.pi / 2, 0), verts=20)
    cyl("Loco Stack", (0.20, 0, 0.235), (0.028, 0.028, 0.09), M["black"], verts=14)
    cyl("Loco Stack Ring", (0.20, 0, 0.195), (0.038, 0.038, 0.022), M["gold"], verts=14)
    cyl("Loco Steam Dome", (0.08, 0, 0.20), (0.035, 0.035, 0.05), M["gold"], verts=14)
    box("Loco Cab", (-0.10, 0, 0.15), (0.15, 0.16, 0.16), M["train_g"])
    box("Loco Cab Roof", (-0.10, 0, 0.24), (0.19, 0.20, 0.025), M["black"])
    box("Loco Cowcatcher", (0.28, 0, 0.055), (0.06, 0.13, 0.07), M["train_r"])
    for rx in (0.02, 0.19):
        cyl("Loco Gold Band", (rx, 0, 0.115), (0.078, 0.078, 0.014), M["gold"], rot=(0, math.pi / 2, 0), verts=20)
    for wx in (-0.02, 0.09, 0.20):
        for wy in (-0.085, 0.085):
            cyl("Loco Wheel", (wx, wy, 0.048), (0.045, 0.045, 0.02), M["black"], rot=(math.pi / 2, 0, 0), verts=14)
    box("Loco Cab Window", (-0.10, 0.083, 0.17), (0.07, 0.01, 0.06), M["glow"])
    box("Loco Cab Window L", (-0.10, -0.083, 0.17), (0.07, 0.01, 0.06), M["glow"])

def build_tender():
    box("Tender Body", (0, 0, 0.10), (0.22, 0.15, 0.12), M["train_g"])
    box("Tender Coal", (0, 0, 0.165), (0.17, 0.11, 0.035), M["black"])
    for wy in (-0.078, 0.078):
        cyl("Tender Snowflake", (0, wy, 0.10), (0.035, 0.035, 0.006), mat("Snowflake White", (0.95, 0.95, 0.97), rough=0.4), rot=(math.pi / 2, 0, 0), verts=12)
    for wx in (-0.06, 0.06):
        for wy in (-0.075, 0.075):
            cyl("Tender Wheel", (wx, wy, 0.042), (0.038, 0.038, 0.018), M["black"], rot=(math.pi / 2, 0, 0), verts=12)

def build_car(idx):
    x0 = 0.0  # centred in its group; spacing along the track comes from TRAIN_OFFSETS (web-side)
    box(f"Car{idx} Body", (x0, 0, 0.115), (0.30, 0.14, 0.115), M["train_r"])
    box(f"Car{idx} Roof", (x0, 0, 0.185), (0.32, 0.16, 0.03), M["train_g"])
    for wx in (x0 - 0.10, x0 + 0.10):
        for wy in (-0.07, 0.07):
            cyl(f"Car{idx} Wheel", (wx, wy, 0.042), (0.036, 0.036, 0.016), M["black"], rot=(math.pi / 2, 0, 0), verts=12)
    for wy in (-0.072, 0.072):
        for k in (-1, 0, 1):
            box(f"Car{idx} Window", (x0 + k * 0.09, wy, 0.13), (0.055, 0.008, 0.05), M["glow"])

train_group("Train Locomotive", build_loco)
train_group("Train Tender", build_tender)
train_group("Train Car 1", lambda: build_car(1))
train_group("Train Car 2", lambda: build_car(2))

# ---------- export ----------
out = os.path.expanduser("~/projects/blender-web/public/models/snow-globe.glb")
os.makedirs(os.path.dirname(out), exist_ok=True)

def export():
    bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_yup=True)

try:
    export()
except Exception as e:
    print("direct export failed (%s); enabling io_scene_gltf2..." % e)
    bpy.ops.preferences.addon_enable(module="io_scene_gltf2")
    export()

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
tris = sum(len(o.data.polygons) for o in meshes)
print("meshes:", len(meshes), "| polygons:", tris)
print("EXPORTED OK:", out, os.path.getsize(out), "bytes")