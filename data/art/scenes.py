"""Renders the storefront category pictures. blender -b -P scenes.py -- OUT_DIR SIZE SAMPLES name..."""
import math
import sys
from math import cos, pi, sin

import bmesh
import bpy
from mathutils import Vector

OUT, SIZE, SAMPLES, *NAMES = sys.argv[sys.argv.index("--") + 1:]
SIZE, SAMPLES = int(SIZE), int(SAMPLES)
GRAPHITE, CYAN, LIGHT, BRASS = "#101820", "#06b6d4", "#dfe7ee", "#d4a13a"
GOLD = "#b98a3c"
parent = None  # new objects attach to this empty


def rgb(value):
    parts = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts) + (1,)


def mat(color, rough=0.4, metal=0.0, emit=0.0, layers=0.0, noise=0.0, grid=0.0, **extra):
    m = bpy.data.materials.new("m")
    m.use_nodes = True
    nodes, links = m.node_tree.nodes, m.node_tree.links
    b = nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = rgb(color)
        b.inputs["Emission Strength"].default_value = emit
    for key, value in extra.items():
        b.inputs[key.replace("_", " ")].default_value = value
    m["warm"] = color in (BRASS, GOLD)
    coord = nodes.new("ShaderNodeTexCoord")
    if layers:  # printed layer lines
        wave = nodes.new("ShaderNodeTexWave")
        wave.bands_direction = "Z"
        wave.inputs["Scale"].default_value = layers
        links.new(coord.outputs["Object"], wave.inputs["Vector"])
        height = wave.outputs["Fac"]
    if noise:
        tex = nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise
        links.new(coord.outputs["Object"], tex.inputs["Vector"])
        height = tex.outputs[0]
    if layers or noise:
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.35
        bump.inputs["Distance"].default_value = 0.012
        links.new(height, bump.inputs["Height"])
        links.new(bump.outputs["Normal"], b.inputs["Normal"])
    if grid:  # glowing cyan lines in X and Y (and Z for upright parts)
        total = None
        for axis in "XYZ":
            wave = nodes.new("ShaderNodeTexWave")
            wave.bands_direction = axis
            wave.inputs["Scale"].default_value = grid
            links.new(coord.outputs["Object"], wave.inputs["Vector"])
            line = nodes.new("ShaderNodeMath")
            line.operation = "GREATER_THAN"
            line.inputs[1].default_value = 0.985
            links.new(wave.outputs["Fac"], line.inputs[0])
            if total is None:
                total = line.outputs[0]
            else:
                add = nodes.new("ShaderNodeMath")
                add.operation = "MAXIMUM"
                links.new(total, add.inputs[0])
                links.new(line.outputs[0], add.inputs[1])
                total = add.outputs[0]
        strength = nodes.new("ShaderNodeMath")
        strength.operation = "MULTIPLY"
        strength.inputs[1].default_value = emit or 1.5
        links.new(total, strength.inputs[0])
        b.inputs["Emission Color"].default_value = rgb(CYAN)
        links.new(strength.outputs[0], b.inputs["Emission Strength"])
    return m


def add(data, material, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, smooth=True):
    o = bpy.data.objects.new("o", data)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler, o.parent = loc, rot, parent
    data.materials.append(material)
    if bevel:
        mod = o.modifiers.new("b", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel, 5, "ANGLE"
        mod.angle_limit = math.radians(40)
    if smooth and isinstance(data, bpy.types.Mesh):
        data.shade_smooth()
        data.set_sharp_from_angle(angle=math.radians(35))
        if bevel:
            mod.harden_normals = True
    return o


def mesh(verts, faces, material, **kw):
    data = bpy.data.meshes.new("x")
    data.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(data)
    bm.free()
    return add(data, material, **kw)


def box(size, material, loc=(0, 0, 0), bevel=0.04, rot=(0, 0, 0)):
    x, y, z = (s / 2 for s in size)
    v = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh(v, f, material, loc=loc, rot=rot, bevel=bevel)


def lathe(profile, material, seg=128, closed=False, **kw):
    """Revolve (radius, z) points round Z. An open profile ends on the axis or is capped."""
    v = [(r * cos(2 * pi * s / seg), r * sin(2 * pi * s / seg), z) for s in range(seg) for r, z in profile]
    n, f = len(profile), []
    for s in range(seg):
        t = (s + 1) % seg
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            f.append((s * n + i, t * n + i, t * n + j, s * n + j))
    if not closed:
        f.append(tuple(s * n for s in range(seg)))
        f.append(tuple(s * n + n - 1 for s in range(seg)))
    return mesh(v, f, material, **kw)


def cyl(r, h, material, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.02, seg=96, r2=None):
    return lathe([(r, -h / 2), (r if r2 is None else r2, h / 2)], material, seg=seg, loc=loc, rot=rot, bevel=bevel)


def prism(outlines, h, material, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.01):
    """Flat plate from closed outlines; inner outlines are holes."""
    c = bpy.data.curves.new("c", "CURVE")
    c.dimensions, c.fill_mode, c.extrude, c.bevel_depth, c.bevel_resolution = "2D", "BOTH", h / 2 - bevel, bevel, 3
    for pts in outlines:
        s = c.splines.new("POLY")
        s.points.add(len(pts) - 1)
        for p, (x, y) in zip(s.points, pts):
            p.co = (x, y, 0, 1)
        s.use_cyclic_u = True
    return add(c, material, loc, rot)


def tube(points, r, material, cyclic=False, smooth=True, resolution=8, **kw):
    c = bpy.data.curves.new("t", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps, c.resolution_u = "3D", r, resolution, True, 24
    s = c.splines.new("NURBS" if smooth else "POLY")
    s.points.add(len(points) - 1)
    for p, co in zip(s.points, points):
        p.co = (*co, 1)
    s.use_cyclic_u = cyclic
    if smooth:
        s.order_u, s.use_endpoint_u = 3, not cyclic
    return add(c, material, **kw)


def circle(r, x=0.0, y=0.0, n=64):
    return [(x + r * cos(2 * pi * i / n), y + r * sin(2 * pi * i / n)) for i in range(n)]


def rounded(w, h, r, n=10):
    pts = []
    for cx, cy, a in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
        for i in range(n + 1):
            t = (a + i / n) * pi / 2
            pts.append((cx * (w / 2 - r) + r * cos(t), cy * (h / 2 - r) + r * sin(t)))
    return pts


def group(loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    global parent
    parent = bpy.data.objects.new("g", None)
    bpy.context.scene.collection.objects.link(parent)
    parent.location, parent.rotation_euler, parent.scale = loc, rot, (scale,) * 3
    return parent


def impeller(material, upto=1.46):
    """The turbine from the home page hero (src/lib/three/impeller.ts)."""
    hub = lambda t: 0.44 + 0.95 * (1 - t) ** 2.4
    tip = lambda t: 0.72 + 1.4 * (1 - t) ** 1.15
    last = upto / 1.46
    profile = [(0.22, 0), (2.13, 0), (2.16, 0.03), (2.16, 0.09), (2.13, 0.12)]
    profile += [(hub(i / 30), 0.13 + 1.33 * i / 30) for i in range(31) if i / 30 <= last]
    if last >= 1:
        profile += [(0.44, 1.6), (0.42, 1.62), (0.24, 1.62), (0.22, 1.6)]
    else:
        profile += [(0.22, profile[-1][1])]
    lathe(profile, material, closed=True)
    v, f, rows, cols = [], [], 40, 14
    ring = cols * 2
    for blade in range(18):
        start = len(v)
        for row in range(rows + 1):
            t = last * row / rows
            z = 0.08 + 1.38 * t
            inner, outer = hub(t) - 0.06, tip(t)
            for i in range(ring):
                front = i < cols
                s = (i if front else ring - 1 - i) / (cols - 1)
                radius = inner + (outer - inner) * s
                a = blade / 18 * 2 * pi + t * 0.85 - s * 0.5 * (1 - t * 0.4) + (-1 if front else 1) * 0.026 / radius
                v.append((cos(a) * radius, -sin(a) * radius, z))
        for row in range(rows):
            for i in range(ring):
                a, b = start + row * ring + i, start + row * ring + (i + 1) % ring
                f.append((a, b, b + ring, a + ring))
        for base in (start, start + rows * ring):
            for i in range(cols - 1):
                f.append((base + i, base + i + 1, base + ring - 2 - i, base + ring - 1 - i))
    mesh(v, f, material)


def gear(r, teeth, h, bore, material, twist=0.0, **kw):
    """Herringbone gear as a solid mesh: an outer toothed wall, a bore and two faces."""
    outline = []
    depth = 2.2 * r / teeth
    for i in range(teeth):
        for part, rr in ((-0.27, r - depth), (-0.13, r), (0.13, r), (0.27, r - depth)):
            a = (i + part) * 2 * pi / teeth
            outline.append((rr, a))
    n, v, f, steps = len(outline), [], [], 16
    for s in range(steps + 1):
        turn = twist * (1 - abs(2 * s / steps - 1))
        z = h * s / steps
        v += [(rr * cos(a + turn), rr * sin(a + turn), z) for rr, a in outline]
        v += [(bore * cos(a + turn), bore * sin(a + turn), z) for _, a in outline]
    ring = 2 * n
    for s in range(steps):
        for i in range(n):
            j = (i + 1) % n
            for o in (0, n):
                a, b = s * ring + o + i, s * ring + o + j
                f.append((a, b, b + ring, a + ring))
    for base in (0, steps * ring):
        for i in range(n):
            j = (i + 1) % n
            f.append((base + i, base + j, base + n + j, base + n + i))
    mesh(v, f, material, bevel=0.012, **kw)


def nozzle(material, **kw):
    """Brass nozzle standing on its thread, tip up."""
    lathe([(0.0, 0.0), (0.26, 0.0), (0.29, 0.04), (0.29, 0.1)]
          + [p for i in range(6) for p in ((0.33, 0.13 + i * 0.07), (0.28, 0.165 + i * 0.07))]
          + [(0.28, 0.58)], material)
    prism([circle(0.46, n=6)], 0.34, material, loc=(0, 0, 0.74), bevel=0.025)
    lathe([(0.33, 0.9), (0.33, 1.0), (0.11, 1.24), (0.1, 1.3), (0.045, 1.3), (0.045, 1.2), (0, 1.2)], material)


def light(loc, target, size, power, color="#ffffff", size_y=None):
    data = bpy.data.lights.new("l", "AREA")
    data.shape, data.size, data.size_y = "RECTANGLE", size, size_y or size
    data.energy, data.color = power, rgb(color)[:3]
    o = bpy.data.objects.new("l", data)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def stage(camera, target, lens=70, key=520, rims=420, width=SIZE, height=SIZE, shift=0.0):
    global parent
    parent = None
    # Seamless studio sweep: floor, curve and wall in one sheet.
    path = [(-14, 0), (5, 0)] + [(5 + 4 * sin(a * pi / 24), 4 - 4 * cos(a * pi / 24)) for a in range(1, 13)] + [(9, 20)]
    v = [(x, y, z) for x in (-30, 30) for y, z in path]
    n = len(path)
    floor = mesh(v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], mat("#1a2733", 0.6))
    light((-5, -5, 7.5), target, 3.5, key)
    subject = bpy.data.collections.new("subject")
    for o in [o for o in bpy.context.scene.objects if o.type in ("MESH", "CURVE") and o is not floor]:
        if not any(m.get("warm") for m in o.data.materials):
            subject.objects.link(o)
    for x in (-6.5, 6.5):
        light((x, 3.2, 3), target, 1.2, rims, CYAN, 5).light_linking.receiver_collection = subject
    light((5, -7, 2.5), target, 4, key * 0.3, LIGHT)
    light((-2.5, 4.4, 6.5), target, 5, key * 0.22, LIGHT, 1.2)
    light((0, 1.5, 8), target, 3, key * 0.4, LIGHT)
    cam = bpy.data.cameras.new("c")
    cam.lens, cam.shift_x = lens, shift
    cam.dof.use_dof = True
    cam.dof.focus_distance = (Vector(target) - Vector(camera)).length * 0.97
    cam.dof.aperture_fstop = 1.4 if width != height else 2.8
    o = bpy.data.objects.new("c", cam)
    s = bpy.context.scene
    s.collection.objects.link(o)
    o.location = camera
    o.rotation_euler = (Vector(target) - Vector(camera)).to_track_quat("-Z", "Y").to_euler()
    s.camera = o
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = rgb("#1c2a36")
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    s.render.engine = "CYCLES"
    s.cycles.samples, s.cycles.use_denoising = SAMPLES, True
    s.cycles.max_bounces, s.cycles.transparent_max_bounces = 8, 8
    s.cycles.sample_clamp_indirect = 6
    s.render.resolution_x, s.render.resolution_y = width, height
    s.view_settings.view_transform = "Khronos PBR Neutral"
    s.render.image_settings.file_format = "PNG"


def plastic(color, rough=0.38, **kw):
    return mat(color, rough, Coat_Weight=0.15, **kw)


DARK, STEEL = "#2b3742", "#c9d2da"


def printers():
    body, trim, metal = plastic(DARK, 0.42), plastic("#141c24", 0.35), mat(STEEL, 0.25, 1)
    glass = mat("#ffffff", 0.02, Transmission_Weight=1.0, IOR=1.02)
    glow, screen = mat("#e8fbff", emit=9), mat(CYAN, emit=2.2)
    group(rot=(0, 0, math.radians(0)))
    W, D, H = 2.7, 2.5, 3.0
    for x in (-0.95, 0.95):
        for y in (-0.85, 0.85):
            cyl(0.14, 0.1, trim, (x, y, 0.05))
    box((W, D, 0.42), body, (0, 0, 0.31), 0.09)
    box((W, D, 0.5), body, (0, 0, H - 0.25), 0.09)
    box((W - 0.1, 0.1, H - 0.5), trim, (0, D / 2 - 0.06, H / 2), 0.02)
    for side in (-1, 1):
        box((0.1, D - 0.3, H - 0.6), body, (side * (W / 2 - 0.06), 0, H / 2), 0.02)
        for y in (-1, 1):
            box((0.17, 0.17, H - 0.5), body, (side * (W / 2 - 0.085), y * (D / 2 - 0.085), H / 2), 0.06)
    # Door
    box((W - 0.36, 0.03, H - 1.0), glass, (0, -D / 2 + 0.05, 1.51), 0.0)
    prism([rounded(W - 0.34, H - 0.94, 0.08), rounded(W - 0.5, H - 1.1, 0.06)], 0.05, trim,
          (0, -D / 2 + 0.03, 1.51), (pi / 2, 0, 0), 0.015)
    box((0.07, 0.1, 0.55), metal, (0.98, -D / 2 - 0.04, 1.5), 0.03)
    # Control panel
    box((1.0, 0.06, 0.3), trim, (-0.6, -D / 2 - 0.005, H - 0.25), 0.025)
    box((0.86, 0.02, 0.2), screen, (-0.6, -D / 2 - 0.04, H - 0.25), 0.008)
    cyl(0.085, 0.07, metal, (0.95, -D / 2 - 0.02, H - 0.25), (pi / 2, 0, 0))
    box((1.0, 0.02, 0.025), screen, (0, -D / 2 - 0.004, 0.31), 0.005)
    # Inside
    for x in (-0.9, 0.9):
        cyl(0.035, 2.0, metal, (x, 0.85, 1.5))
    box((1.95, 1.8, 0.07), trim, (0, 0, 0.92), 0.02)
    box((1.85, 1.7, 0.03), mat("#1d2a35", 0.5, grid=1.6, emit=0.5), (0, 0, 0.97), 0.01)
    for y in (-0.1, 0.1):
        cyl(0.03, 2.3, metal, (0, y - 0.1, 2.02), (0, pi / 2, 0))
    box((0.5, 0.42, 0.55), trim, (0.15, -0.2, 2.0), 0.07)
    tube([(0.15 + 0.14 * cos(a * pi / 16), -0.42, 2.03 + 0.14 * sin(a * pi / 16)) for a in range(32)], 0.014, screen, True)
    cyl(0.09, 0.14, mat(BRASS, 0.25, 1), (0.15, -0.2, 1.66), r2=0.09)
    cyl(0.03, 0.08, mat(BRASS, 0.25, 1), (0.15, -0.2, 1.56), r2=0.08, bevel=0)
    box((1.9, 0.05, 0.03), glow, (0, -0.95, 2.47), 0.005)
    box((0.03, 1.5, 0.03), glow, (-1.15, 0, 2.47), 0.005)
    group((0.15, -0.2, 0.985), scale=0.34)
    impeller(plastic(CYAN, 0.4, layers=14))
    inner = light((0, -0.3, 2.44), (0, -0.2, 0), 1.6, 34, "#eefcff")
    inner.data.size_y = 1.2
    stage((-4.4, -8.7, 4.2), (0, 0, 1.46), 73, key=950, rims=260)


def scanners():
    body, trim = plastic(DARK, 0.45), plastic("#0c1218", 0.15)
    lens, ring = mat("#0a1622", 0.03, 0.2, Coat_Weight=1.0), mat(CYAN, emit=5)
    group((-0.75, 0.15, 0), (0, 0, math.radians(38)), 1.0)
    # Dock
    lathe([(0, 0), (0.78, 0), (0.82, 0.04), (0.8, 0.14), (0.62, 0.2), (0, 0.2)], body)
    tube([(0.7 * cos(a * pi / 24), 0.7 * sin(a * pi / 24), 0.185) for a in range(48)], 0.014, ring, True)
    # Handle and head, leaning towards the part
    box((0.46, 0.56, 1.35), body, (0, 0.06, 0.85), 0.17, (math.radians(-6), 0, 0))
    box((0.4, 0.5, 0.5), plastic("#1a242d", 0.8, noise=60), (0, 0.04, 0.72), 0.16, (math.radians(-6), 0, 0))
    box((0.16, 0.06, 0.26), mat(CYAN, 0.35), (0, -0.21, 1.2), 0.025, (math.radians(-6), 0, 0))
    box((2.05, 0.66, 0.86), body, (0, -0.02, 1.95), 0.2)
    box((1.86, 0.06, 0.66), trim, (0, -0.35, 1.95), 0.028)
    for x in (-0.66, 0.66):
        lathe([(0.25, 0), (0.25, 0.09), (0.2, 0.1), (0.19, 0.05), (0, 0.05)], mat("#39444e", 0.25, 1),
              loc=(x, -0.37, 1.95), rot=(pi / 2, 0, 0))
        lathe([(0.19, 0), (0.17, 0.035), (0.1, 0.065), (0, 0.075)], lens, loc=(x, -0.41, 1.95), rot=(pi / 2, 0, 0))
        tube([(x + 0.265 * cos(a * pi / 24), -0.395, 1.95 + 0.265 * sin(a * pi / 24)) for a in range(48)], 0.012, ring, True)
    lathe([(0.14, 0), (0.14, 0.05), (0, 0.05)], mat("#bff6ff", emit=6), loc=(0, -0.37, 1.95), rot=(pi / 2, 0, 0))
    for i in range(4):
        box((0.09, 0.02, 0.03), ring, (-0.18 + i * 0.12, -0.02, 2.385), 0.005)
    # Part being scanned, on a turntable
    group((1.25, -0.75, 0))
    lathe([(0, 0), (0.95, 0), (0.98, 0.03), (0.98, 0.12), (0.95, 0.15), (0, 0.15)], plastic("#1b252f", 0.4))
    group((1.25, -0.75, 0.152), (0, 0, 0.35))
    lathe([(0.2, 0), (0.78, 0), (0.78, 0.2), (0.76, 0.22), (0.45, 0.22), (0.42, 0.25), (0.36, 0.85), (0.34, 0.87), (0.2, 0.87)],
          mat("#b4bfc9", 0.5, grid=2.6, emit=2.6), closed=True, bevel=0.012)
    for i in range(6):
        a = i * pi / 3
        cyl(0.065, 0.02, plastic("#0c1218"), (0.61 * cos(a), 0.61 * sin(a), 0.214), bevel=0)
    light((-0.1, -0.6, 2.0), (1.25, -0.75, 0.3), 0.3, 26, CYAN)
    stage((-0.7, -9.6, 3.9), (0.33, -0.1, 1.15), 78, key=800, rims=300)


def spool(color, loc, rot):
    group(loc, rot)
    shell, n = plastic("#1a232c", 0.35), 22
    holes = [circle(0.17, 0.66 * cos(i * pi / 3), 0.66 * sin(i * pi / 3)) for i in range(6)]
    for z in (-0.4, 0.4):
        prism([circle(1.08, n=160), circle(0.28), *holes], 0.07, shell, (0, 0, z), bevel=0.015)
    lathe([(0.28, -0.4), (0.42, -0.4), (0.42, 0.4), (0.28, 0.4)], shell, closed=True)
    r, profile = 0.365 / n, [(0.4, -0.364)]
    for i in range(n):
        for k in range(1, 8):
            a = pi * k / 8
            profile.append((0.9 + 0.022 * (i % 3 == 1) + r * 1.2 * sin(a), -0.364 + (2 * i + 1) * r * 0.995 - r * cos(a)))
    profile.append((0.4, 0.364))
    wound = mat(color, 0.28, Coat_Weight=0.4, Subsurface_Weight=0.1, Subsurface_Scale=0.05)
    lathe(profile, wound, seg=200, closed=True)
    return wound


def filaments():
    spool("#10161c", (1.12, 1.15, 0.44), (0, 0, 0.3))
    spool("#e6ebf0", (1.02, 1.1, 1.32), (0, 0, 0.1))
    wound = spool(CYAN, (-0.62, -0.25, 1.08), (pi / 2, 0.0, math.radians(38)))
    group()
    tube([(-1.35, -0.7, 0.3), (-1.0, -1.3, 0.02), (-0.2, -1.75, 0.03), (0.7, -1.65, 0.03), (1.0, -1.1, 0.03),
          (0.55, -0.85, 0.05), (0.35, -1.3, 0.06), (1.0, -1.6, 0.03), (1.7, -1.35, 0.03)], 0.02, wound)
    stage((-2.2, -9.4, 4.4), (0.2, 0, 0.95), 84, key=900, rims=300)


def resins():
    group((-0.75, 0.2, 0))
    bottle = plastic("#151d26", 0.3)
    lathe([(0, 0), (0.72, 0), (0.8, 0.06), (0.8, 1.95), (0.76, 2.1), (0.6, 2.24), (0.36, 2.32), (0.33, 2.36), (0.33, 2.5), (0, 2.5)], bottle)
    lathe([(0.803, 0.42), (0.812, 0.43), (0.812, 1.62), (0.803, 1.63)], mat("#e9eef2", 0.5), closed=True)
    lathe([(0.812, 0.6), (0.818, 0.605), (0.818, 0.86), (0.812, 0.865)], mat(CYAN, 0.45), closed=True)
    cyl(0.42, 0.4, mat(CYAN, 0.4), (0, 0, 2.62), bevel=0.04)
    for i in range(36):
        a = i * pi / 18
        cyl(0.018, 0.32, mat("#0596b0", 0.4) if i == 0 else bpy.data.materials[-1], (0.42 * cos(a), 0.42 * sin(a), 2.61), bevel=0, seg=10)
    # Translucent lattice ball with a solid core
    clear = mat("#37d3ea", 0.08, Transmission_Weight=0.75, IOR=1.45, Subsurface_Weight=0.2, Subsurface_Scale=0.1)
    group((1.05, -0.55, 0.86))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.8)
    data = bpy.data.meshes.new("ball")
    bm.to_mesh(data)
    bm.free()
    ball = add(data, clear, rot=(0.3, 0.2, 0))
    wire = ball.modifiers.new("w", "WIREFRAME")
    wire.thickness, wire.use_even_offset = 0.065, False
    sub = ball.modifiers.new("s", "SUBSURF")
    sub.levels = sub.render_levels = 2
    lathe([(0.33 * sin(pi * i / 32), -0.33 * cos(pi * i / 32)) for i in range(33)], clear, loc=(0, 0, -0.06))
    lathe([(0, -0.86), (0.42, -0.86), (0.4, -0.8), (0.12, -0.74), (0.08, -0.36), (0, -0.36)], clear)
    stage((-1.4, -9.4, 3.7), (0.17, 0, 1.33), 80, key=800, rims=320)


def accessories():
    metal, grip, dark = mat(STEEL, 0.22, 1), plastic(CYAN, 0.45), plastic("#1a232c", 0.5)
    # Textured build plate leaning at the back
    group((0.1, 1.2, 1.13), (math.radians(68), 0, math.radians(-12)))
    gold = mat(GOLD, 0.45, 0.8, noise=90)
    # One sheet with the wide, shallow grip lip of a flexible plate, and a small print left on it
    sheet = rounded(3.0, 2.4, 0.14)
    lip = [(1.1, 1.2), (1.02, 1.3), (0.96, 1.33), (-0.96, 1.33), (-1.02, 1.3), (-1.1, 1.2)]
    prism([sheet[:11] + lip + sheet[11:]], 0.05, gold, bevel=0.01)
    group((0.1, 1.2, 1.13), (math.radians(68), 0, math.radians(-12)))
    gear(0.62, 18, 0.16, 0.2, plastic(CYAN, 0.4, layers=14), loc=(0, 0.12, 0.026))
    # Scraper
    group((-1.05, -0.5, 0.12), (0, 0, math.radians(24)), 1.12)
    prism([rounded(0.34, 1.25, 0.15)], 0.2, grip, (0, -0.35, 0), bevel=0.07)
    prism([rounded(0.2, 0.7, 0.09)], 0.215, dark, (0, -0.38, 0), bevel=0.03)
    prism([[(-0.12, 0.2), (0.12, 0.2), (0.13, 0.5), (0.42, 0.75), (0.42, 1.2), (-0.42, 1.2), (-0.42, 0.75), (-0.13, 0.5)]],
          0.03, metal, (0, 0, -0.03), bevel=0.006)
    # Flush cutters
    group((0.42, -0.6, 0.13), (0, 0, math.radians(-14)), 1.08)
    for side in (-1, 1):
        tube([(side * 0.05, 0.15, 0), (side * 0.2, -0.05, 0), (side * 0.36, -0.45, 0), (side * 0.36, -0.9, 0), (side * 0.22, -1.25, 0)], 0.095, grip)
        prism([[(0, 0.12), (side * 0.2, 0.1), (side * 0.2, 0.45), (side * 0.12, 0.75), (side * 0.012, 0.98), (side * 0.012, 0.5)]],
              0.16, metal, bevel=0.015)
    cyl(0.17, 0.2, metal, (0, 0.2, 0))
    cyl(0.07, 0.23, dark, (0, 0.2, 0))
    # Hex keys
    for i, (r, length) in enumerate(((0.035, 1.0), (0.045, 1.2), (0.058, 1.4))):
        group((1.3 + i * 0.27, -1.75 + i * 0.1, r * 1.3), (0, 0, math.radians(-8)), 1.3)
        bend = [(0.0, 0, 0)] + [(0, length - 0.16, 0)] + [(0.16 - 0.16 * cos(a), length - 0.16 + 0.16 * sin(a), 0) for a in (0.3, 0.6, 0.9, 1.2, 1.5)] + [(0.36, length, 0)]
        tube(bend, r, mat("#dfe5ea", 0.4, 0.9), smooth=False, resolution=1)
    stage((-1.5, -8.9, 5.6), (0.2, -0.05, 0.86), 74, key=780, rims=260)


def spare_parts():
    brass, metal, dark = mat(BRASS, 0.2, 1), mat(STEEL, 0.25, 1), plastic("#1a232c", 0.4)
    group((-0.75, -1.0, 0), (0, 0, 0.3), 0.95)
    nozzle(brass)
    # Hotend: finned heatsink, heat break, heater block and nozzle, hanging points down on a stand-off
    group((0.45, 0.25, 0))
    fins = [(0.0, 1.35), (0.3, 1.35)]
    for i in range(9):
        z = 1.35 + i * 0.145
        fins += [(0.56, z), (0.56, z + 0.06), (0.3, z + 0.06), (0.3, z + 0.145)]
    lathe(fins + [(0.36, 2.66), (0.36, 2.8), (0.26, 2.8), (0.26, 2.9), (0.36, 2.9), (0.36, 3.0), (0, 3.0)], mat("#8fa0ae", 0.28, 1))
    cyl(0.1, 0.4, metal, (0, 0, 1.2))
    box((0.95, 0.66, 0.46), mat("#b9c3cb", 0.35, 1), (0.08, 0, 0.82), 0.03)
    cyl(0.1, 0.02, dark, (0.36, -0.335, 0.82), (pi / 2, 0, 0))
    cyl(0.055, 0.04, metal, (-0.22, -0.335, 0.9), (pi / 2, 0, 0))
    prism([circle(0.27, n=6)], 0.18, brass, (0, 0, 0.5), bevel=0.015)
    lathe([(0.2, 0.41), (0.2, 0.34), (0.05, 0.2), (0, 0.2)], brass)
    lathe([(0, 0), (0.4, 0), (0.42, 0.03), (0.42, 0.15), (0.38, 0.19), (0, 0.19)], dark)
    for y, color in ((-0.1, "#b3262d"), (0.08, "#b3262d")):
        tube([(0.5, y, 0.84), (0.85, y, 0.8), (1.15, y - 0.1, 0.4), (1.5, y - 0.2, 0.05), (2.1, y - 0.1, 0.04)], 0.035, mat(color, 0.5))
    # Fan leaning at the left
    group((-0.95, 0.85, 0.86), (math.radians(78), 0, math.radians(20)))
    corners = [circle(0.07, x * 0.68, y * 0.68) for x in (-1, 1) for y in (-1, 1)]
    prism([rounded(1.65, 1.65, 0.16), circle(0.74, n=120), *corners], 0.4, dark, bevel=0.02)
    cyl(0.27, 0.36, plastic("#202b35", 0.35), (0, 0, 0.0))
    cyl(0.2, 0.01, mat(CYAN, 0.4), (0, 0, 0.183), bevel=0)
    v, f, blade = [], [], plastic("#2c3945", 0.35)
    for b in range(9):
        base = len(v)
        for i in range(9):
            r = 0.25 + 0.46 * i / 8
            for k in range(7):
                a = b * 2 * pi / 9 + (k / 6 - 0.5) * 0.62 + 0.28 * i / 8
                v.append((r * cos(a), r * sin(a), 0.14 - 0.28 * k / 6))
        f += [(base + i * 7 + k, base + i * 7 + k + 1, base + i * 7 + k + 8, base + i * 7 + k + 7) for i in range(8) for k in range(6)]
    mesh(v, f, blade).modifiers.new("s", "SOLIDIFY").thickness = 0.025
    # Toothed belt loop and pulley
    group((0.95, -1.15, 0.0), (0, 0, math.radians(14)))
    path, L, R = [], 0.75, 0.36
    per = [(x, -R, 0, -1) for x in [(-L + 2 * L * i / 60) for i in range(60)]]
    per += [(L + R * cos(a), R * sin(a), cos(a), sin(a)) for a in [(-pi / 2 + pi * i / 44) for i in range(44)]]
    per += [(L - 2 * L * i / 60, R, 0, 1) for i in range(60)]
    per += [(-L - R * cos(a), R * sin(a) * -1, -cos(a), -sin(a)) for a in [(-pi / 2 + pi * i / 44) for i in range(44)]]
    outer = [(x + nx * 0.03, y + ny * 0.03) for x, y, nx, ny in per]
    inner = [(x - nx * (0.06 if i % 4 < 2 else 0.01), y - ny * (0.06 if i % 4 < 2 else 0.01)) for i, (x, y, nx, ny) in enumerate(per)]
    prism([outer, inner], 0.3, plastic("#11181f", 0.6), (0, 0, 0.16), bevel=0.004)
    gear(0.3, 18, 0.34, 0.1, metal, loc=(0.75, 0, 0.02))
    for z in (0.0, 0.34):
        prism([circle(0.4), circle(0.1)], 0.05, metal, (0.75, 0, z + 0.025), bevel=0.01)
    stage((-1.6, -9.4, 4.2), (0.2, -0.05, 1.24), 76, key=820, rims=300)


def services():
    group((-0.62, -0.75, 0), (0, 0, 0.2), 0.66)
    impeller(plastic(CYAN, 0.38, layers=9))
    grey = plastic("#c3ccd4", 0.5, layers=7)
    # Herringbone gear pair, standing on edge of a printed frame
    group((1.15, 0.75, 0.0))
    box((2.0, 0.7, 0.16), plastic("#97a3ae", 0.5, layers=7), (0, 0.1, 0.08), 0.04)
    group((0.78, 0.68, 1.12), (pi / 2, 0, 0))
    gear(0.95, 26, 0.5, 0.2, grey, 0.16)
    for i in range(5):
        a = i * 2 * pi / 5
        cyl(0.15, 0.01, plastic("#5c6873", 0.6), (0.55 * cos(a), 0.55 * sin(a), 0.502), bevel=0)
    cyl(0.19, 0.8, mat(STEEL, 0.25, 1), (0, 0, 0.25))
    group((1.98, 0.68, 0.72), (pi / 2, 0, 0))
    gear(0.46, 12, 0.5, 0.14, plastic(CYAN, 0.4, layers=7), -0.33, rot=(0, 0, 0.1))
    cyl(0.13, 0.8, mat(STEEL, 0.25, 1), (0, 0, 0.25))
    # Bracket
    black = plastic("#1b242d", 0.5, layers=7)
    group((-1.25, 1.1, 0), (0, 0, math.radians(24)))
    prism([rounded(1.5, 1.2, 0.2), circle(0.12, -0.45, -0.3), circle(0.12, 0.45, -0.3)], 0.2, black, (0, 0, 0.1), bevel=0.02)
    prism([rounded(1.5, 2.1, 0.3), circle(0.36, 0, 0.42, 96), circle(0.1, -0.5, 0.78), circle(0.1, 0.5, 0.78)], 0.2, black, (0, 0.5, 1.05), (pi / 2, 0, 0), 0.02)
    for x in (-0.62, 0.62):
        prism([[(-0.55, 0.0), (0.45, 0.0), (0.45, 1.0)]], 0.12, black, (x, 0, 0.2), (pi / 2, 0, pi / 2), 0.015)
    stage((-1.2, -9.6, 4.3), (0.15, 0, 0.98), 74, key=780, rims=300)


def share():
    group()
    box((9, 9, 0.2), plastic("#1a2631", 0.35), (0, 0.5, -0.1), 0.03)
    strong, weak = mat(CYAN, emit=0.8), mat("#0a6f82", emit=0.25)
    for i in range(-11, 12):
        m = strong if i % 4 == 0 else weak
        box((0.012, 9, 0.004), m, (i * 0.4, 0.5, 0.003), 0)
        box((9, 0.012, 0.004), m, (0, 0.5 + i * 0.4, 0.003), 0)
    impeller(plastic(CYAN, 0.36, layers=9, Emission_Color=rgb(CYAN), Emission_Strength=0.08), upto=1.0)
    metal, brass, body = mat(STEEL, 0.2, 1), mat(BRASS, 0.22, 1), plastic(DARK, 0.35)
    tip = (0.62, -0.68, 1.06)
    group(tip)
    lathe([(0.0, 0.0), (0.05, 0.0), (0.22, 0.26), (0.22, 0.36), (0, 0.36)], brass)
    prism([circle(0.3, n=6)], 0.22, brass, (0, 0, 0.46), bevel=0.02)
    box((0.95, 0.75, 0.36), metal, (0, 0, 0.76), 0.03)
    box((1.35, 1.0, 1.9), body, (0, 0, 2.0), 0.12)
    tube([(0.38 * cos(a * pi / 24), -0.51, 1.6 + 0.38 * sin(a * pi / 24)) for a in range(48)], 0.035, mat(CYAN, emit=4), True)
    for z in (1.4, 2.0):
        cyl(0.07, 16, metal, (0, 0.62, z), (0, pi / 2, 0))
    lathe([(0.05 * sin(pi * i / 12), -0.05 * cos(pi * i / 12)) for i in range(13)], mat("#ffb45e", emit=30), loc=(0, 0, -0.02))
    lamp = bpy.data.lights.new("heat", "POINT")
    lamp.energy, lamp.color, lamp.shadow_soft_size = 9, (1, 0.8, 0.62), 0.08
    heat = bpy.data.objects.new("heat", lamp)
    bpy.context.scene.collection.objects.link(heat)
    heat.location = (tip[0], tip[1] - 0.25, tip[2] + 0.05)
    stage((-1.6, -10.4, 4.0), (0, 0, 1.12), 46, key=620, rims=420, width=1200, height=630, shift=-0.21)


SCENES = {
    "3d-printers": printers, "3d-scanners": scanners, "filaments": filaments, "resins": resins,
    "accessories": accessories, "spare-parts": spare_parts, "3d-printing-services": services, "og-base": share,
}
for name in NAMES or SCENES:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parent = None
    SCENES[name]()
    scene = bpy.context.scene
    if name == "og-base" and SIZE < 600:
        scene.render.resolution_percentage = 50
    scene.render.filepath = f"{OUT}/{name}.png"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name, flush=True)
