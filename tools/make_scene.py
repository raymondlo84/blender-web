"""make_scene.py — build the demo gallery and export public/models/scene.glb

Run headless:  blender --background --python make_scene.py
Every object is named: names survive into the GLB and drive the web click-interaction.
"""
import bpy, math, os

# fresh, empty scene
bpy.ops.wm.read_factory_settings(use_empty=True)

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
        try:
            b.inputs["Alpha"].default_value = alpha
            m.blend_method = 'BLEND'
        except Exception as e:
            print("alpha setup skipped:", e)
    return m

def finish(obj, name, material, smooth=False):
    obj.name = name
    obj.data.materials.append(material)
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj

# --- hero: Suzanne, levitating center-stage ---
bpy.ops.mesh.primitive_monkey_add(location=(0, 0, 1.4))
finish(bpy.context.object, "Suzanne (hero)", mat("Glazed Crimson", (0.72, 0.12, 0.10), rough=0.3), smooth=True)

# --- gallery: four named, clickable primitives around her ---
bpy.ops.mesh.primitive_cube_add(size=1.4, location=(-2.8, 1.2, 0.7))
finish(bpy.context.object, "Gold Cube", mat("Polished Gold", (1.0, 0.72, 0.22), metallic=1.0, rough=0.12))

bpy.ops.mesh.primitive_uv_sphere_add(radius=0.8, location=(2.8, 1.2, 0.8), segments=48, ring_count=24)
finish(bpy.context.object, "Chrome Sphere", mat("Chrome", (0.95, 0.95, 0.97), metallic=1.0, rough=0.05), smooth=True)

bpy.ops.mesh.primitive_cone_add(radius1=0.8, depth=1.8, location=(-2.2, -2.0, 0.9), vertices=48)
finish(bpy.context.object, "Glass Cone", mat("Frosted Glass", (0.75, 0.85, 1.0), rough=0.1, alpha=0.45), smooth=True)

bpy.ops.mesh.primitive_torus_add(major_radius=0.7, minor_radius=0.25, location=(2.2, -2.0, 0.95),
                                 rotation=(math.pi / 2, 0, 0), major_segments=48, minor_segments=24)
finish(bpy.context.object, "Neon Torus", mat("Neon Cyan", (0.05, 0.9, 1.0), rough=0.4,
                                             emissive=(0.0, 0.8, 1.0), strength=4.0), smooth=True)

# --- ground disc ---
bpy.ops.mesh.primitive_cylinder_add(radius=7, depth=0.1, location=(0, 0, -0.05), vertices=64)
finish(bpy.context.object, "Ground", mat("Slate", (0.13, 0.15, 0.2), rough=0.9))

# --- export GLB (defensive: enable the glTF addon if it isn't already) ---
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

print("EXPORTED OK:", out, os.path.getsize(out), "bytes")