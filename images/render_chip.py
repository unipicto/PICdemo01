"""3D view of the chip with its light paths, from the layout (images/export_chip.py). Blender, EEVEE:

    blender -b --factory-startup -P images/render_chip.py -- <out> [still|frames] [width] [height] [frames]

still: one picture at <out>.png. frames: <out>0001.png ... for the video, one loop of the light pulses.
Both write <out>_labels.json: where each block appears in the picture, for images/chip_post.py (glow, labels).

Drawn from the GDS: waveguides (widened, see export_chip.py), trenches, metal, gain sections, the icons of
the PDK's black boxes. Heights are not from the process (not published for the demo PDK): substrate 350 µm,
waveguide 3 µm, metal 2 µm, chosen so the picture reads. Light colours are a code, not the wavelength:
1550 nm is invisible. Amber: transmitter light, steady through laser and booster, pulsed after the modulator.
Cyan: received light, into the demultiplexer, then one colour per photodiode.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(args[0]) if args else os.path.join(HERE, "_build", "chip")
MODE = args[1] if len(args) > 1 else "still"
W, H = (int(args[2]), int(args[3])) if len(args) > 3 else (1920, 1080)
FRAMES = int(args[4]) if len(args) > 4 else 96
FPS = 24
PERIOD, SPEED = 0.16, 0.48            # pulse spacing (mm) and speed (mm per second of video): one loop = 1/3 s x 3 pulses
D = json.load(open(os.path.join(HERE, "_build", "chip_layers.json")))
X0, Y0 = 3.35, 1.30                   # die centre, mm

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def mesh(name, pieces, z0, z1, mat):
    """Extrude convex polygons (µm) from z0 to z1 (mm) into one object."""
    bm = bmesh.new()
    for poly in pieces:
        if len(poly) < 3:
            continue
        bottom = [bm.verts.new((x / 1000 - X0, y / 1000 - Y0, z0)) for x, y in poly]
        top = [bm.verts.new((x / 1000 - X0, y / 1000 - Y0, z1)) for x, y in poly]
        try:
            bm.faces.new(top)
            bm.faces.new(list(reversed(bottom)))
            n = len(poly)
            for i in range(n):
                bm.faces.new((bottom[i], bottom[(i + 1) % n], top[(i + 1) % n], top[i]))
        except ValueError:                    # a degenerate piece; skip it
            pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    o.data.materials.append(mat)
    return o


def principled(name, color, metallic=0.0, rough=0.5):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Roughness"].default_value = rough
    return m


def light_material(name, color, strength, pulsed=0, low=0.15, glass=False):
    """Emission; pulsed = +1 or -1 moves square pulses along +x or -x, 0 is steady. glass: additive, see-through (beams)."""
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    if glass:
        add = nt.nodes.new("ShaderNodeAddShader")
        nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs[0], add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs[0])
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    if not pulsed:
        em.inputs["Strength"].default_value = strength
        return m
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    t = nt.nodes.new("ShaderNodeValue")
    t.name = "time"
    phase = nt.nodes.new("ShaderNodeMath"); phase.operation = "MULTIPLY_ADD"      # x * dir/PERIOD + t
    phase.inputs[1].default_value = -pulsed / PERIOD
    nt.links.new(sep.outputs["X"], phase.inputs[0]); nt.links.new(t.outputs[0], phase.inputs[2])
    frac = nt.nodes.new("ShaderNodeMath"); frac.operation = "FRACT"
    nt.links.new(phase.outputs[0], frac.inputs[0])
    on = nt.nodes.new("ShaderNodeMath"); on.operation = "LESS_THAN"; on.inputs[1].default_value = 0.45
    nt.links.new(frac.outputs[0], on.inputs[0])
    level = nt.nodes.new("ShaderNodeMapRange")
    level.inputs["To Min"].default_value, level.inputs["To Max"].default_value = low * strength, strength
    nt.links.new(on.outputs[0], level.inputs["Value"])
    nt.links.new(level.outputs[0], em.inputs["Strength"])
    m["pulsed"] = True
    return m


# --- which light path a piece belongs to, by where its centre lies (µm) -------------------------------------
PD_Y = [870, 1040, 1210, 1380]                       # the four receiver photodiodes (export: blocks)
CH = [(1.0, 0.25, 0.25), (1.0, 0.85, 0.2), (0.3, 1.0, 0.4), (0.35, 0.55, 1.0)]
AMBER, CYAN, WHITE = (1.0, 0.55, 0.12), (0.2, 0.85, 1.0), (0.85, 0.95, 1.0)


def path(cx, cy):
    if cx < 1083 and cy > 780:
        return "rx_ch%d" % min(range(4), key=lambda k: abs(PD_Y[k] - cy))
    if cx < 1470 and cy > 1440:
        return "rx_awg"
    if cx > 5600 and cy < 1050:
        return "test"                                # alignment loop (ports at 675 and 925) and the test structures
    if cy < 1000 or cx > 4569 and cy < 1300:
        return "tx1_cw" if cx < 4569 else "tx1_mod"      # transmitter 1 leaves through the port at 1175
    if cy > 1600:
        return "tx2_cw" if cx < 5969 else "tx2_mod"
    return "rx_in"


LIGHT = {
    "tx1_cw": light_material("tx1_cw", AMBER, 6), "tx1_mod": light_material("tx1_mod", AMBER, 9, +1),
    "tx2_cw": light_material("tx2_cw", AMBER, 6), "tx2_mod": light_material("tx2_mod", AMBER, 9, +1),
    "rx_in": light_material("rx_in", CYAN, 7, -1), "rx_awg": light_material("rx_awg", WHITE, 5),
    "test": light_material("test", (0.6, 0.62, 0.7), 0.6),
    **{"rx_ch%d" % k: light_material("rx_ch%d" % k, CH[k], 8, -1, low=0.3) for k in range(4)},
}
groups = {}
for poly in D["waveguide"] + D["device"]:
    cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
    groups.setdefault(path(cx, cy), []).append(poly)
for name, pieces in groups.items():
    mesh("light_" + name, pieces, 0.0, 0.003, LIGHT[name])

# substrate (InP), trenches, gain sections, metal
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -0.175))
die = bpy.context.object
die.scale = (6.7, 2.6, 0.35)
die.data.materials.append(principled("InP", (0.05, 0.05, 0.065), metallic=0.55, rough=0.22))
mesh("trench", D["trench"], -0.0005, 0.0002, principled("trench", (0.01, 0.01, 0.012), rough=0.6))
gain = light_material("gain", (1.0, 0.18, 0.05), 2.5)
mesh("active", D["active"], 0.0, 0.0035, gain)
mesh("metal", D["metal"], 0.0, 0.002, principled("gold", (1.0, 0.72, 0.36), metallic=0.8, rough=0.42))

# beams at the east facet: two transmitter outputs leaving, the receiver input arriving
FACET = 6.7 - X0
for y_um, color, d in ((1175, AMBER, +1), (1675, AMBER, +1), (1425, CYAN, -1)):    # inp_blocks.py PORT_Y
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.004, radius2=0.06, depth=1.6,
                                    location=(FACET + 0.8, y_um / 1000 - Y0, 0.0015), rotation=(0, math.pi / 2, 0))
    beam = bpy.context.object
    beam.data.materials.append(light_material("beam", color, 0.3, d, low=0.15, glass=True))

# floor, dim world, one key light: the light paths carry the picture
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.351))
bpy.context.object.data.materials.append(principled("floor", (0.012, 0.014, 0.018), rough=0.9))
world = bpy.data.worlds.new("dark")
scene.world = world
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.022, 0.028, 1)   # something for the metal to reflect
for name, energy, loc in (("key", 1400, (-4, -6, 7)), ("rim", 600, (6, 5, 3)), ("top", 300, (1, 2, 9))):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy, ld.size = energy, 4
    lo = bpy.data.objects.new(name, ld); scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 50
cam = bpy.data.objects.new("cam", cam_d)
scene.collection.objects.link(cam)
target = Vector((1.05, 0.15, 0.0))
cam.location = target + 1.1 * Vector((3.3, -8.6, 6.3))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

# time: the pulse phase, keyframed linearly so the loop closes (SPEED x duration is a whole number of periods)
duration = FRAMES / FPS
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
for m in bpy.data.materials:
    if m.get("pulsed"):
        t = m.node_tree.nodes["time"].outputs[0]
        t.default_value = 0.0; t.keyframe_insert("default_value", frame=1)
        t.default_value = SPEED * duration / PERIOD; t.keyframe_insert("default_value", frame=FRAMES + 1)

for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        continue
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.fps = FPS
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.frame_start, scene.frame_end = 1, FRAMES

# where each block is in the picture, for the labels
LABELS = {"dbr_laser": "laser", "soa_sh": "booster", "mzi": "modulator", "awg1x4": "demultiplexer"}
spots = []
for name, x0, y0, x1, y1 in D["blocks"]:
    key = next((k for k in LABELS if name.startswith(k)), None)
    if key:
        label = LABELS[key] if key == "awg1x4" else "receive amplifier" if 1200 < y0 < 1500 else "%s %d" % (LABELS[key], 1 if y0 < 1000 else 2)
        spots.append((label, (x0 + x1) / 2, (y0 + y1) / 2))
spots += [("photodiodes", 715, 1125), ("TX1 out", 6700 + 700, 1175), ("RX in", 6700 + 700, 1425), ("TX2 out", 6700 + 700, 1675)]
bpy.context.view_layer.update()                     # the camera's matrix, for the projection below
labels = []
for text, x, y in spots:
    p = world_to_camera_view(scene, cam, Vector((x / 1000 - X0, y / 1000 - Y0, 0.003)))
    labels.append({"text": text, "x": p.x * W, "y": (1 - p.y) * H})
json.dump({"width": W, "height": H, "labels": labels}, open(OUT + "_labels.json", "w"))



def render(suffix):
    if MODE == "frames":
        scene.render.filepath = OUT + suffix
        bpy.ops.render.render(animation=True)
    else:
        scene.frame_set(FRAMES // 3)
        scene.render.filepath = OUT + suffix + ".png"
        bpy.ops.render.render(write_still=True)


render("")
# the same picture with only the light: the source of the glow in chip_post.py, so metal and floor do not bloom
for m in bpy.data.materials:
    b = m.node_tree.nodes.get("Principled BSDF")
    if b:
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
        b.inputs["Metallic"].default_value, b.inputs["Roughness"].default_value = 0.0, 1.0
for o in scene.objects:
    if o.type == "LIGHT":
        o.hide_render = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
render("_light")
print("OK:", OUT, scene.render.engine)
