"""make_xmas_tree.py — premium procedural Christmas tree for the blender-web pipeline.

Run headless:  blender --background --python tools/make_xmas_tree.py
Exports public/models/scene.glb (overwrites the previous demo scene).

Scene: noise-displaced pine tiers, gold star, raycast-placed ornaments and
fairy lights, tinsel garland, wrapped gifts, snow ground.
Everything interactive is named — names drive the web click HUD.
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, noise

random.seed(42)  # deterministic layout
bpy.ops.wm.read_factory_settings(use_empty=True)
COLL = bpy.context.collection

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
    obj.data.materials.append(material)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj

def surface_hit(theta, z):
    """Ray-cast inward toward the tree axis; return (point, normal) on the foliage."""
    deps = bpy.context.evaluated_depsgraph_get()
    origin = Vector((4.0 * math.cos(theta), 4.0 * math.sin(theta), z))
    direction = (Vector((0, 0, z)) - origin).normalized()
    hit, loc, nrm, idx, obj, mx = bpy.context.scene.ray_cast(deps, origin, direction, distance=12)
    return (loc, nrm) if hit else None

# ---------- pine tiers: stacked cones, noise-displaced for organic silhouettes ----------
TIERS = [  # (bottom radius, height, center z)
    (1.95, 1.35, 1.05),
    (1.66, 1.25, 1.75),
    (1.38, 1.15, 2.35),
    (1.12, 1.05, 2.90),
    (0.88, 0.95, 3.40),
    (0.66, 0.85, 3.85),
    (0.46, 0.75, 4.25),
]
N = len(TIERS)
for i, (R, h, zc) in enumerate(TIERS):
    bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=R, radius2=R * 0.14,
                                    depth=h, location=(0, 0, zc), end_fill_type='TRIFAN')
    obj = bpy.context.object
    t = i / (N - 1)  # darker at the bottom, lighter toward the sunlit top
    col = (0.020 + 0.045 * t, 0.09 + 0.20 * t, 0.035 + 0.055 * t)
    finish(obj, f"Tree · Tier {i+1}", mat(f"Pine {i+1}", col, rough=0.72), smooth=True)

    bm = bmesh.new(); bm.from_mesh(obj.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    off = Vector((i * 13.7, i * 7.3, i * 3.1))
    for v in bm.verts:
        fr = (v.co.z + h / 2) / h  # 0 at bottom rim, 1 at tip
        r = math.hypot(v.co.x, v.co.y)
        if r > 1e-6:
            n1 = noise.noise(v.co * 1.6 + off)        # broad lobes
            n2 = noise.noise(v.co * 5.5 + off * 2.0)  # fine needle clusters
            bump = (0.15 * n1 + 0.07 * n2) * (0.55 + 0.9 * (1.0 - fr))
            s = 1.0 + bump
            v.co.x *= s; v.co.y *= s
            if fr < 0.25:  # droop the rim like real branch tips
                v.co.z -= (0.25 - fr) * 0.6 * (0.5 + 0.5 * n1)
    bm.to_mesh(obj.data); bm.free()

# ---------- trunk, snow, skirt ----------
bpy.ops.mesh.primitive_cylinder_add(radius=0.17, depth=1.0, location=(0, 0, 0.45), vertices=24)
finish(bpy.context.object, "Tree · Trunk", mat("Bark", (0.14, 0.08, 0.045), rough=0.9))

bpy.ops.mesh.primitive_cylinder_add(radius=10, depth=0.12, location=(0, 0, -0.08), vertices=96)
finish(bpy.context.object, "Snow", mat("Snow", (0.09, 0.12, 0.20), rough=0.50))  # night snow: dark cool blue — warm pools come from the practicals

bpy.ops.mesh.primitive_cylinder_add(radius=2.0, depth=0.05, location=(0, 0, 0.02), vertices=64)
finish(bpy.context.object, "Tree Skirt", mat("Skirt Velvet", (0.45, 0.05, 0.08), rough=0.85))

# ---------- gold star, facing the web camera ----------
bm = bmesh.new()
pts = []
for i in range(10):
    ang = math.pi / 2 + i * math.pi / 5
    r = 0.52 if i % 2 == 0 else 0.21
    pts.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), 0.0)))
f = bm.faces.new(pts)
res = bmesh.ops.extrude_face_region(bm, geom=[f])
for g in res['geom']:
    if isinstance(g, bmesh.types.BMVert):
        g.co.z += 0.13
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
me = bpy.data.meshes.new("Star"); bm.to_mesh(me); bm.free()
star = link(bpy.data.objects.new("Star · Gold", me))
star.data.materials.append(mat("Star Gold", (1.0, 0.82, 0.35), metallic=0.9, rough=0.25,
                               emissive=(1.0, 0.62, 0.16), strength=1.8))
star.location = (0, 0, 4.88)
# web camera sits at three.js (5.5, 4.2, 8.5); glTF Y-up maps that to blender (5.5, -8.5, 4.2)
n = (Vector((5.5, -8.5, 4.2)) - star.location).normalized()
star.rotation_mode = 'QUATERNION'
star.rotation_quaternion = n.to_track_quat('Z', 'Y')

# ---------- ornaments: ray-cast onto the actual displaced foliage ----------
ORNAMENT_MATS = [
    ("Ruby",     (0.48, 0.015, 0.04), 0.10, 0.15),
    ("Gold",     (1.00, 0.76, 0.30), 1.00, 0.16),
    ("Silver",   (0.92, 0.94, 0.97), 1.00, 0.08),
    ("Emerald",  (0.05, 0.52, 0.22), 0.10, 0.12),
    ("Sapphire", (0.06, 0.18, 0.62), 0.10, 0.12),
    ("Amethyst", (0.42, 0.16, 0.58), 0.10, 0.15),
    ("Pearl",    (0.92, 0.89, 0.84), 0.35, 0.28),
    ("Onyx",     (0.05, 0.05, 0.07), 0.65, 0.18),
    ("Topaz",    (0.85, 0.52, 0.10), 0.15, 0.12),
    ("Opal",     (0.72, 0.82, 0.86), 0.10, 0.25),
    ("Jade",     (0.20, 0.55, 0.32), 0.10, 0.20),
    ("Copper",   (0.85, 0.42, 0.22), 1.00, 0.22),
]
ORN_SPOTS = [(15, 1.35), (130, 1.55), (250, 1.30), (60, 2.05), (185, 2.20), (300, 1.95),
             (30, 2.70), (150, 2.85), (270, 2.60), (90, 3.35), (210, 3.50), (330, 3.30)]
placed = 0
for (deg, z), (nm, col, met, rgh) in zip(ORN_SPOTS, ORNAMENT_MATS):
    hit = surface_hit(math.radians(deg), z)
    if not hit:
        continue
    loc, nrm = hit
    r = 0.085 + 0.028 * random.random()
    pos = loc + nrm * (r * 0.35)  # embedded deep enough to look hung, not floating
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=24, ring_count=16, location=pos)
    finish(bpy.context.object, f"Ornament · {nm}", mat(f"Orn {nm}", col, metallic=met, rough=rgh), smooth=True)
    placed += 1
print("ornaments placed:", placed)

# ---------- fairy lights: warm emissive bulbs spiraling up, merged into one mesh ----------
bm = bmesh.new()
count = 0
for k in range(70):
    t = k / 69.0
    z = 1.05 + t * 3.0
    th = t * math.pi * 2 * 3.2 + 0.7
    hit = surface_hit(th, z)
    if not hit:
        continue
    loc, nrm = hit
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.042,
                               matrix=Matrix.Translation(loc + nrm * 0.03))
    count += 1
me = bpy.data.meshes.new("FairyLights"); bm.to_mesh(me); bm.free()
lights = link(bpy.data.objects.new("Fairy Lights", me))
lights.data.materials.append(mat("Bulb Warm", (1.0, 0.75, 0.4), rough=0.4,
                                 emissive=(1.0, 0.72, 0.35), strength=4.0))
print("fairy lights:", count)

# ---------- tinsel garland: spiral curve hugging the foliage envelope ----------
ENV = [(1.0, 1.17), (1.5, 1.23), (2.0, 1.15), (2.5, 1.00), (3.0, 0.82), (3.5, 0.61), (4.0, 0.40)]
def envelope(z):
    if z <= ENV[0][0]: return ENV[0][1]
    if z >= ENV[-1][0]: return ENV[-1][1]
    for i in range(len(ENV) - 1):
        if ENV[i][0] <= z <= ENV[i + 1][0]:
            t = (z - ENV[i][0]) / (ENV[i + 1][0] - ENV[i][0])
            return ENV[i][1] + (ENV[i + 1][1] - ENV[i][1]) * t

cu = bpy.data.curves.new("GarlandCurve", 'CURVE')
cu.dimensions = '3D'
sp = cu.splines.new('POLY')
PTS = 140
sp.points.add(PTS - 1)
for i in range(PTS):
    t = i / (PTS - 1.0)
    z = 1.05 + t * 2.9
    th = t * math.pi * 2 * 3.0
    r = envelope(z)
    sp.points[i].co = (r * math.cos(th), r * math.sin(th), z, 1)
cu.bevel_depth = 0.038
cu.bevel_resolution = 3
cu.use_fill_caps = True
gobj = link(bpy.data.objects.new("Garland", cu))
gobj.data.materials.append(mat("Tinsel Gold", (0.82, 0.52, 0.10), metallic=0.55, rough=0.42))
deps = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(gobj.evaluated_get(deps))
baked = link(bpy.data.objects.new("Garland · Gold Tinsel", me))
if not me.materials:
    me.materials.append(bpy.data.materials["Tinsel Gold"])
bpy.data.objects.remove(gobj)

# ---------- wrapped gifts around the base ----------
GIFTS = [  # (name, wrap color, ribbon color, size, angle deg, radius)
    ("Crimson",  (0.55, 0.06, 0.09), (0.95, 0.75, 0.30), 0.85,  20, 2.70),
    ("Ice Blue", (0.38, 0.62, 0.88), (0.88, 0.90, 0.93), 0.62,  95, 2.50),
    ("Emerald",  (0.07, 0.42, 0.20), (0.95, 0.75, 0.30), 0.72, 160, 2.80),
    ("Violet",   (0.42, 0.22, 0.62), (0.88, 0.90, 0.93), 0.55, 235, 2.60),
    ("Kraft",    (0.66, 0.50, 0.32), (0.75, 0.12, 0.15), 0.66, 305, 2.75),
]
for gname, wcol, rcol, s, ang, rad in GIFTS:
    th = math.radians(ang)
    rot = math.radians(ang + 37)
    x, y = rad * math.cos(th), rad * math.sin(th)
    zc = -0.01 + s * 0.3  # 1cm above the snow to avoid coplanar z-fighting
    wrap = mat(f"{gname} Wrap", wcol, rough=0.55)
    rib = mat(f"{gname} Ribbon", rcol, metallic=0.85, rough=0.25)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, zc), rotation=(0, 0, rot))
    box = bpy.context.object
    box.scale = (s, s * 0.82, s * 0.6)
    finish(box, f"{gname} Gift", wrap)

    top = zc + s * 0.3
    for dims in [(s * 0.18, s * 0.86, 0.035), (s * 0.86, s * 0.18, 0.035)]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, top + 0.004), rotation=(0, 0, rot))
        st = bpy.context.object
        st.scale = dims
        finish(st, f"{gname} Gift · ribbon", rib)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.055, segments=16, ring_count=12,
                                         location=(x, y, top + 0.05))
    knot = bpy.context.object
    knot.scale = (1.5, 1.0, 0.75)
    knot.rotation_euler = (0, 0, rot)
    finish(knot, f"{gname} Gift · bow", rib, smooth=True)
    for sgn in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.05, minor_radius=0.016,
                                         location=(x + sgn * 0.05 * math.cos(rot),
                                                   y + sgn * 0.05 * math.sin(rot),
                                                   top + 0.05),
                                         rotation=(0.45, 0, rot + sgn * 0.7))
        finish(bpy.context.object, f"{gname} Gift · bow", rib, smooth=True)

# ---------- export ----------
out = os.path.expanduser("~/projects/blender-web/public/models/scene.glb")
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