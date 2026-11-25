"""Blender script: assemble LO-002 / LO-003 / LO-004 / LO-005 into the system arrangement and render it.

Run through tools/manual/build_images.py, or by hand:
  blender -b --python tools/manual/render_assembly.py -- <glb_dir> <out_dir> <leds.json> [view ...]
Views: hero, night (lit LEDs, dark), exploded, top. MANUAL_QUICK=1 renders small previews.

Coordinates (all mm, Blender Z up, world origin = tree centre on the baseplate top surface):
- KiCad GLB import gives X = x, Y = -y, board body Z 0..1.6 (metres).
- Plate: tree centre is midway between its two leg slots, KiCad (210, 100). Plate top at Z = 0.
- Tree boards stand on the plate at KiCad y = 180 (base edge), centre line x = 150.
  Board B plane runs along u = (1, 1)/sqrt2 with its front facing v = (1, -1)/sqrt2;
  board A plane runs along v with its front facing -u. Derived from plate J2 (135 deg) and the JP1 joint.
- Controller stands upright in plate J1: its J1 pin 1 (KiCad 123.4) sits on plate J1 pin 1 (147.97),
  top face towards -Y (the viewer), bottom edge about 4.4 mm above the plate (receptacle height).
"""
import json
import math
import os
import sys

import bpy
import mathutils

argv = sys.argv[sys.argv.index('--') + 1:]
GLB, OUT, LEDS = argv[0], argv[1], argv[2]
VIEWS = argv[3:] or ['hero', 'night', 'exploded', 'top']
QUICK = os.environ.get('MANUAL_QUICK')

R = 1 / math.sqrt(2)
U = (R, R, 0.0)
V = (R, -R, 0.0)
NU = (-R, -R, 0.0)
EZ = (0.0, 0.0, 1.0)


def mat(cx, cy, cz, t):
    """Columns = images of the imported X, Y, Z axes; t = translation in mm."""
    m = mathutils.Matrix.Identity(4)
    for i in range(3):
        m[i][0], m[i][1], m[i][2], m[i][3] = cx[i], cy[i], cz[i], t[i] / 1000.0
    return m


def tree(w, n, lift=0.0):
    t = [-150 * w[i] + 180 * EZ[i] - 0.8 * n[i] for i in range(3)]
    t[2] += lift
    return mat(w, EZ, n, t)


def placements(explode):
    e = 1.0 if explode else 0.0
    return {
        'plate': mat((1, 0, 0), (0, 1, 0), (0, 0, 1), (-210, 100, -1.6)),
        'controller': mat((1, 0, 0), (0, 0, 1), (0, -1, 0), (-185.43, -4.15, 170.7 + 45 * e)),
        'tree_b': tree(U, V, lift=40 * e),
        'tree_a': tree(V, NU, lift=100 * e),
    }


def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def fix_materials():
    """KiCad writes sRGB colours that glTF reads as linear; convert, and give parts sensible finishes."""
    for m in bpy.data.materials:
        if not m.use_nodes or m.get('fixed'):
            continue
        b = m.node_tree.nodes.get('Principled BSDF')
        if not b:
            continue
        m['fixed'] = 1
        col = list(b.inputs['Base Color'].default_value)
        alpha = b.inputs['Alpha'].default_value
        metal = b.inputs['Metallic'].default_value
        rough = b.inputs['Roughness'].default_value
        lin = [srgb_to_lin(c) for c in col[:3]]
        b.inputs['Base Color'].default_value = (*lin, 1.0)
        if abs(col[0] - 0.08) < 0.02 and abs(col[1] - 0.2) < 0.02 and alpha < 0.95:      # solder mask
            b.inputs['Base Color'].default_value = (0.010, 0.085, 0.030, 1)
            b.inputs['Roughness'].default_value = 0.32
            b.inputs['Alpha'].default_value = 0.95
            b.inputs['Coat Weight'].default_value = 0.2
        elif col[0] > 0.95 and col[1] > 0.95 and alpha < 0.95:                                # silkscreen
            b.inputs['Base Color'].default_value = (0.86, 0.87, 0.85, 1)
            b.inputs['Roughness'].default_value = 0.7
            b.inputs['Alpha'].default_value = 1.0
        elif metal > 0.5 and rough > 0.9:                                                     # part bodies
            grey = abs(col[0] - col[1]) < 0.05 and abs(col[1] - col[2]) < 0.08
            light = sum(col[:3]) / 3 > 0.55
            if grey and light or col[0] > 0.6 and col[2] < 0.45:                              # tin / gold leads
                b.inputs['Metallic'].default_value = 1.0
                b.inputs['Roughness'].default_value = 0.3
            else:
                b.inputs['Metallic'].default_value = 0.0
                b.inputs['Roughness'].default_value = 0.45
        elif metal > 0.5:                                                                     # copper / ENIG
            b.inputs['Roughness'].default_value = 0.28


def emit_mat(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs[0].default_value = (*[srgb_to_lin(c / 255) for c in rgb], 1)
    em.inputs[1].default_value = strength
    nt.links.new(em.outputs[0], out.inputs[0])
    return m


def add_leds(roots, glow):
    with open(LEDS) as f:
        leds = json.load(f)
    cache = {}
    for board, items in leds.items():
        root = roots[board]
        for x, y, side, rgb, size in items:
            key = tuple(rgb)
            if key not in cache:
                cache[key] = emit_mat('led_%d_%d_%d' % key, rgb, 9.0 if glow else 3.0)
            z = (1.6 + 1.62) if side == 'F' else -1.62
            if size < 2:                                      # 0402 display LED
                z = 1.6 + 0.47 if side == 'F' else -0.47
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x / 1000, -y / 1000, z / 1000))
            c = bpy.context.active_object
            c.scale = (size / 1000, size / 1000, 0.00012)
            c.data.materials.append(cache[key])
            c.parent = root
            c.matrix_parent_inverse = mathutils.Matrix.Identity(4)
            if glow and size >= 2:
                ld = bpy.data.lights.new('pl', 'POINT')
                ld.energy = 0.035
                ld.color = [srgb_to_lin(v / 255) for v in rgb]
                ld.shadow_soft_size = 0.0015
                lo = bpy.data.objects.new('pl', ld)
                bpy.context.scene.collection.objects.link(lo)
                lo.parent = root
                lo.location = (x / 1000, -y / 1000, (z + (2.5 if side == 'F' else -2.5)) / 1000)


def load(explode, lit, glow):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    roots = {}
    for name, m in placements(explode).items():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(GLB, name + '.glb'))
        new = set(bpy.data.objects) - before
        root = bpy.data.objects.new('ROOT_' + name, None)
        bpy.context.scene.collection.objects.link(root)
        for o in new:
            if o.parent is None:
                o.parent = root
        root.matrix_world = m
        roots[name] = root
    fix_materials()
    if lit:
        bpy.context.view_layer.update()
        add_leds(roots, glow)


def setup(view):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                if any(d.type == kind for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = True
                    sc.cycles.device = 'GPU'
                    break
            except TypeError:
                pass
    except KeyError:
        pass
    sc.render.film_transparent = True
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    night = view == 'night'

    world = bpy.data.worlds.new('w')
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (0.92, 0.94, 0.97, 1) if not night else (0.35, 0.45, 0.7, 1)
    bg.inputs[1].default_value = 0.35 if not night else 0.025

    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, -0.0017))
    bpy.context.active_object.is_shadow_catcher = True

    def light(name, loc, energy, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy, ld.size, ld.color = energy, size, color
        ob = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(ob)
        ob.location = loc
        d = mathutils.Vector((-0.04, 0, 0.06)) - mathutils.Vector(loc)
        ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

    k = 0.12 if night else 1.0
    light('key', (-0.25, -0.35, 0.45), 9 * k, 0.35, (1.0, 0.97, 0.92))
    light('fill', (0.30, -0.25, 0.20), 3 * k, 0.5, (0.90, 0.95, 1.0))
    light('rim', (0.05, 0.40, 0.35), 5 * (0.5 if night else 1), 0.3, (0.8, 0.88, 1.0))

    cam_d = bpy.data.cameras.new('cam')
    cam = bpy.data.objects.new('cam', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    if view == 'top':
        cam_d.type = 'ORTHO'
        cam_d.ortho_scale = 0.136
        cam.location = (-0.0305, 0.0, 0.5)
        cam.rotation_euler = (0, 0, 0)
        sc.render.resolution_x, sc.render.resolution_y = 2200, 1080
        return
    cam_d.lens = 105
    if view == 'exploded':
        target = mathutils.Vector((-0.030, 0.0, 0.105))
        loc = mathutils.Vector((0.02, -0.74, 0.40))
        sc.render.resolution_x, sc.render.resolution_y = 1500, 2000
    else:
        target = mathutils.Vector((-0.036, 0.0, 0.062))
        loc = mathutils.Vector((-0.30, -0.52, 0.27))
        sc.render.resolution_x, sc.render.resolution_y = 1900, 1900
    cam.location = loc
    cam.rotation_euler = (target - loc).to_track_quat('-Z', 'Y').to_euler()


for view in VIEWS:
    load(explode=(view == 'exploded'), lit=view in ('hero', 'night', 'top'), glow=(view == 'night'))
    setup(view)
    if QUICK:
        bpy.context.scene.cycles.samples = 16
        bpy.context.scene.render.resolution_percentage = 30
    bpy.context.scene.render.filepath = os.path.join(OUT, 'assembly_%s.png' % view)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', view)
