"""The town: districts, streets, shops, civic buildings, sky and night lamps. Positions come from townplan.py."""
import math
import random
from math import sin, cos, pi, radians as rad
import bpy
import bmesh
from mathutils import Vector
import shapes
from shapes import box, ball, disc, obj, rgb, mat, pivot
import townplan as T

PROTOS = {}
NIGHT = False
FONT = None
SIGNS = {}                         # a story may rename shops and buildings: {'BAKERY': 'LAST STOP CAFE'}


# ---------------------------------------------------------------- materials
def _shader(m):
    return m.node_tree.nodes.get('Principled BSDF')


def surface(name, base, kind, size=4.0, alt=None, mortar=None, rough=.6, plane='xy', mortar_size=.04):
    """Procedural ground and wall materials in object space (tiles, bricks, planks, noise)."""
    key = ('surface', name, NIGHT)
    if key in shapes.materials:
        return shapes.materials[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = _shader(m)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Specular IOR Level'].default_value = .18
    coord = nt.nodes.new('ShaderNodeTexCoord')
    mapping = nt.nodes.new('ShaderNodeMapping')
    nt.links.new(coord.outputs['Object'], mapping.inputs['Vector'])
    if plane == 'xz':
        mapping.inputs['Rotation'].default_value = (rad(90), 0, 0)
    elif plane == 'yz':
        mapping.inputs['Rotation'].default_value = (rad(90), 0, rad(90))
    m.diffuse_color = (*rgb(base), 1)
    if kind in ('tiles', 'bricks', 'planks'):
        tex = nt.nodes.new('ShaderNodeTexBrick')
        tex.offset = 0 if kind == 'tiles' else .5
        tex.inputs['Color1'].default_value = (*rgb(base), 1)
        tex.inputs['Color2'].default_value = (*rgb(alt or base), 1)
        tex.inputs['Mortar'].default_value = (*rgb(mortar or '7D8084'), 1)
        tex.inputs['Scale'].default_value = 1 / size
        tex.inputs['Mortar Size'].default_value = mortar_size
        tex.inputs['Bias'].default_value = 0
        tex.inputs['Brick Width'].default_value = 1 if kind == 'tiles' else (.5 if kind == 'bricks' else 4)
        tex.inputs['Row Height'].default_value = 1 if kind == 'tiles' else (.25 if kind == 'bricks' else 1)
        nt.links.new(mapping.outputs['Vector'], tex.inputs['Vector'])
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    else:  # noise: grass, asphalt, water
        tex = nt.nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = 1 / size
        tex.inputs['Detail'].default_value = 3
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = .35
        ramp.color_ramp.elements[1].position = .7
        ramp.color_ramp.elements[0].color = (*rgb(base), 1)
        ramp.color_ramp.elements[1].color = (*rgb(alt or base), 1)
        nt.links.new(mapping.outputs['Vector'], tex.inputs['Vector'])
        nt.links.new(tex.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    shapes.materials[key] = m
    return m


def gloss(color, rough=.12, glow=0, glow_color=None):
    key = ('gloss', color, rough, glow, glow_color)
    if key in shapes.materials:
        return shapes.materials[key]
    m = bpy.data.materials.new('gloss-' + color)
    m.use_nodes = True
    b = _shader(m)
    m.diffuse_color = (*rgb(color), 1)
    b.inputs['Base Color'].default_value = m.diffuse_color
    b.inputs['Roughness'].default_value = rough
    b.inputs['Specular IOR Level'].default_value = .5
    if glow:
        b.inputs['Emission Color'].default_value = (*rgb(glow_color or color), 1)
        b.inputs['Emission Strength'].default_value = glow
    shapes.materials[key] = m
    return m


def beam_mat():
    """Translucent additive light cone."""
    key = ('beam',)
    if key in shapes.materials:
        return shapes.materials[key]
    m = bpy.data.materials.new('Light cone')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    add = nt.nodes.new('ShaderNodeAddShader')
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*rgb('EEEAFF'), 1)
    # Fade towards the silhouette, so the cone has no hard edge that could cut across a face.
    edge = nt.nodes.new('ShaderNodeLayerWeight')
    inner = nt.nodes.new('ShaderNodeMath')
    inner.operation, inner.inputs[0].default_value = 'SUBTRACT', 1
    fade = nt.nodes.new('ShaderNodeMath')
    fade.operation, fade.inputs[1].default_value = 'POWER', 1.5
    level = nt.nodes.new('ShaderNodeMath')
    level.operation, level.inputs[1].default_value = 'MULTIPLY', .13
    nt.links.new(edge.outputs['Facing'], inner.inputs[1])
    nt.links.new(inner.outputs[0], fade.inputs[0])
    nt.links.new(fade.outputs[0], level.inputs[0])
    nt.links.new(level.outputs[0], em.inputs['Strength'])
    nt.links.new(tr.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    m.cycles.emission_sampling = 'NONE'
    m.surface_render_method = 'BLENDED'
    shapes.materials[key] = m
    return m


def glass():
    return gloss('3A3226', .25, .1, 'FFB85A') if NIGHT else gloss('7FA8C9', .08)


# ---------------------------------------------------------------- mesh helpers
def mesh_obj(name, verts, faces, material, parent=None, pos=(0, 0, 0), rot=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    me.materials.append(material if isinstance(material, bpy.types.Material) else mat(material))
    return obj(name, me, pos, parent, rot)


def prism(name, profile, depth, color, parent=None, pos=(0, 0, 0), rot=(0, 0, 0)):
    """Extrude a 2D (x,z) profile along y from -depth/2 to +depth/2."""
    n = len(profile)
    verts = [(x, -depth / 2, z) for x, z in profile] + [(x, depth / 2, z) for x, z in profile]
    faces = [list(range(n))[::-1], list(range(n, 2 * n))]
    faces += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    return mesh_obj(name, verts, faces, color, parent, pos, rot)


def cone(name, pos, r1, r2, h, material, parent=None, segments=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=segments, radius1=r1, radius2=r2, depth=h)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return obj(name, me, pos, parent)


def ico(name, pos, size, color, parent=None, level=1):
    key = ('ico', level, round(size, 2), color)
    me = shapes.meshes.get(key)
    if me is None:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=level, radius=size / 2)
        me = shapes.meshes[key] = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat(color))
    return obj(name, me, pos, parent)


def text(name, body, pos, size, color, parent=None, rot=(90, 0, 0), extrude=.15, glow=0):
    global FONT
    if FONT is None:
        import pathlib
        f = pathlib.Path(__file__).resolve().parents[1] / 'assets' / 'LilitaOne-Regular.ttf'
        FONT = bpy.data.fonts.load(str(f)) if f.exists() else None
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = SIGNS.get(body, body)
    if FONT:
        cu.font = FONT
    cu.size = size * min(1, 1.15 * max(6, len(body)) / max(1, len(cu.body)))
    cu.extrude = extrude
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.materials.append(mat(color, glow))
    return obj(name, cu, pos, parent, rot)


# ---------------------------------------------------------------- instancing
def proto(key, build):
    """Build once into a hidden collection; place() instances it."""
    if key in PROTOS:
        return PROTOS[key]
    c = bpy.data.collections.new('Proto ' + str(key))
    old = shapes.coll
    shapes.coll = c
    try:
        build()
    finally:
        shapes.coll = old
    PROTOS[key] = c
    return c


def place(c, pos, yaw=0.0, scale=1.0):
    o = bpy.data.objects.new(c.name, None)
    o.instance_type = 'COLLECTION'
    o.instance_collection = c
    shapes.coll.objects.link(o)
    o.location = pos
    o.rotation_euler = (0, 0, rad(yaw))
    o.scale = (scale,) * 3
    return o


# ---------------------------------------------------------------- props
def tree_proto(kind):
    greens = [('4E9A2F', '6CBF3C', '3C7F27'), ('5BA832', '7FCB47', '468C2B'),
              ('3F8A3A', '62B04A', '2F6F2E'), ('6FAE2E', '93CC46', '5A9426')][kind]

    def build():
        p = pivot('Tree')
        box('Trunk', (0, 0, 5), (1.5, 1.5, 10), '6B4A33', .2, p)
        rng = random.Random(kind * 13 + 5)
        clusters = [(0, 0, 13.5, 11)] + [(rng.uniform(-4.5, 4.5), rng.uniform(-4.5, 4.5), rng.uniform(10.5, 15.5),
                                          rng.uniform(6.5, 8.5)) for _ in range(5)]
        for j, (x, y, z, s) in enumerate(clusters):
            ico('Leaves', (x, y, z), s, greens[j % 3], p, 1)
        if kind == 2:   # tall poplar variant
            ico('Crown', (0, 0, 19), 7, greens[1], p, 1)
    return proto(('tree', kind, NIGHT), build)


def tree(x, y, h=22, kind=0, z=0.0):
    return place(tree_proto(kind), (x, y, z), (x * 37 + y * 11) % 360, h / 20)


def car_proto(color, kind):
    def build():
        p = pivot('Car')
        L = 15 if kind == 'pickup' else 13.5
        box('Body', (0, 0, 2.6), (6.6, L, 2.6), gloss(color, .25), .45, p)
        cab_y, cab_l = (-1.8, 6.2) if kind == 'pickup' else (.4, 7.4)
        box('Cabin', (0, cab_y, 5.0), (6.0, cab_l, 2.6), gloss(color, .25), .5, p)
        for s in (-1, 1):
            box('Window', (s * 3.02, cab_y, 5.05), (.1, cab_l - 1.2, 1.8), gloss('1E2A36', .05), .05, p)
        box('Windscreen', (0, cab_y - cab_l / 2 - .02, 5.05), (5.2, .1, 1.9), gloss('1E2A36', .05), .05, p)
        box('Rear screen', (0, cab_y + cab_l / 2 + .02, 5.05), (5.2, .1, 1.7), gloss('1E2A36', .05), .05, p)
        if kind == 'pickup':
            box('Bed', (0, 4.2, 3.8), (6.2, 6.0, .3), '2A2E33', .05, p)
        for sx in (-1, 1):
            for sy in (-1, 1):
                disc('Wheel', (sx * 3.1, sy * (L / 2 - 2.6), 1.35), 2.7, 1.2, '1C1C1E', p, r=(0, 90, 0), n=20)
                disc('Hub', (sx * 3.72, sy * (L / 2 - 2.6), 1.35), 1.2, .1, 'BFC4CA', p, r=(0, 90, 0), n=12)
        for sx in (-1, 1):
            box('Headlight', (sx * 2.2, -L / 2 - .02, 3.0), (1.2, .2, .6), 'FFF6D8', .1, p, g=.25)
            box('Taillight', (sx * 2.4, L / 2 + .02, 3.0), (1.0, .2, .5), 'D7261E', .1, p, g=1.5 if NIGHT else .2)
        box('Bumper', (0, -L / 2 - .1, 1.9), (6.4, .5, .7), '5A5F66', .2, p)
        box('Bumper', (0, L / 2 + .1, 1.9), (6.4, .5, .7), '5A5F66', .2, p)
    return proto(('car', color, kind, NIGHT), build)


def lamp_proto(kind):
    def build():
        p = pivot('Lamp')
        if kind == 'classic':
            disc('Base', (0, 0, .8), 1.6, 1.6, '263241', p, r=(0, 0, 0), n=10)
            disc('Pole', (0, 0, 8), .55, 14, '263241', p, r=(0, 0, 0), n=10)
            box('Lantern', (0, 0, 16.2), (1.9, 1.9, 2.6), 'FFE6A8', .2, p, g=6 if NIGHT else .4)
            box('Cap', (0, 0, 17.8), (2.5, 2.5, .6), '263241', .15, p)
        else:
            disc('Pole', (0, 0, 11), .7, 22, '6D737A', p, r=(0, 0, 0), n=10)
            box('Arm', (0, -3.2, 21.6), (.5, 6.8, .5), '6D737A', .15, p)
            box('Head', (0, -6.6, 21.4), (1.8, 3.2, .7), '5B6168', .2, p)
            box('Lens', (0, -6.6, 21.0), (1.4, 2.6, .12), 'FFF1CF', .05, p, g=9 if NIGHT else .2)
    return proto(('lamp', kind, NIGHT), build)


def street_lamp(x, y, yaw, kind='cobra', lights=None):
    place(lamp_proto(kind), (x, y, T.KERB), yaw)
    if NIGHT and lights is not None:
        a = rad(yaw)
        hx, hy, hz = (x, y, 16.2 + T.KERB) if kind == 'classic' else \
            (x + 6.6 * sin(a), y - 6.6 * cos(a), 20.6 + T.KERB)
        lights.append((hx, hy, hz, kind))


def bench_proto():
    def build():
        p = pivot('Bench')
        for k in range(3):
            box('Slat', (0, -.6 + k * .95, T.BENCH_SEAT - .2), (8.6, .8, .32), 'A0632E', .08, p)
        for k in range(2):
            box('Back slat', (0, 1.45, T.BENCH_SEAT + 1.0 + k * 1.1), (8.6, .3, .75), 'A0632E', .08, p, r=(-10, 0, 0))
        for s in (-1, 1):
            box('Leg', (s * 3.6, .1, (T.BENCH_SEAT - .3) / 2), (.45, 2.6, T.BENCH_SEAT - .3), '2E3440', .06, p)
            box('Arm rest', (s * 4.1, .1, T.BENCH_SEAT + .9), (.35, 2.6, .3), '2E3440', .06, p)
    return proto(('bench',), build)


def hedge(x, y, w, d=3.2, h=3.4, z=0.0):
    box('Hedge', (x, y, z + h / 2), (w, d, h), '7CCB34', .5)


def fence(x0, x1, y, color='F4F4EF', z=0.0):
    n = max(2, int((x1 - x0) / 1.6))
    for k in range(n + 1):
        box('Picket', (x0 + (x1 - x0) * k / n, y, z + 1.9), (.5, .3, 3.8), color, .05)
    for h in (1.2, 3.0):
        box('Rail', ((x0 + x1) / 2, y + .25, z + h), (x1 - x0, .25, .35), color, .03)


# ---------------------------------------------------------------- ground and streets
def ground():
    grass = surface('Grass', '63AE3C', 'noise', 18, '78C24A', rough=.9)
    box('Ground', (0, 0, -.68), (T.FAR * 2.4, T.FAR * 2.4, 1.2), grass, 0)
    asphalt = surface('Asphalt', '5E626A', 'noise', 3, '666A72', rough=.85)
    paving = surface('Paving', 'C4C5C2', 'tiles', 3.0, 'BBBDBA', '8F9294', rough=.8, mortar_size=.03)
    kerb = 'DADCDA'
    for name, axis, off, s, e in T.STREETS:
        if axis == 'y' and e < T.CORE:
            e_road = e + T.WALK          # a T-junction street runs on through the pavement to the cross road
        else:
            e_road = e
        length = e_road - s + (T.ROAD if axis == 'x' else 0)
        mid = (s + e_road) / 2
        if axis == 'x':
            box('Road', (mid, off, -.15), (length, T.ROAD, .3), asphalt, 0)
        else:
            box('Road', (off, mid, -.14), (T.ROAD, length, .28), asphalt, 0)
        # Pavement segments between junctions, raised by the kerb. A side street that does not
        # reach this pavement (Oak Avenue stops at Main Street) leaves it unbroken.
        for side in (1, -1):
            band = off + side * (T.ROAD / 2 + T.WALK / 2)
            cuts = sorted(o2 for n2, a2, o2, s2, e2 in T.STREETS
                          if a2 != axis and s < o2 < e and s2 - T.HALF <= band <= e2 + T.HALF)
            bounds = [s - (T.HALF if axis == 'y' else 0)] + [v for c in cuts for v in (c - T.HALF, c + T.HALF)] + [e]
            for a, b in zip(bounds[::2], bounds[1::2]):
                d = side * (T.ROAD / 2 + T.WALK / 2)
                if axis == 'x':
                    box('Pavement', ((a + b) / 2, off + d, T.KERB / 2), (b - a, T.WALK, T.KERB), paving, .05)
                    box('Kerb', ((a + b) / 2, off + side * (T.ROAD / 2 + .3), T.KERB / 2 + .02), (b - a, .6, T.KERB + .04), kerb, .08)
                else:
                    box('Pavement', (off + d, (a + b) / 2, T.KERB / 2), (T.WALK, b - a, T.KERB), paving, .05)
                    box('Kerb', (off + side * (T.ROAD / 2 + .3), (a + b) / 2, T.KERB / 2 + .02), (.6, b - a, T.KERB + .04), kerb, .08)
        # Lane markings
        dash = 'F2C640'
        t = s + 8
        while t < e - 8:
            if not any(abs(t - c) < T.HALF + 4 for c in (-T.GRID, 0.0, T.GRID)):
                if axis == 'x':
                    box('Lane mark', (t, off, .02), (7, .7, .04), dash, 0)
                else:
                    box('Lane mark', (off, t, .02), (.7, 7, .04), dash, 0)
            t += 16
    # Junction corners: pavement squares and zebra crossings
    for _, _, x, y in T.intersections():
        for sx in (-1, 1):
            for sy in (-1, 1):
                if (x, y) == (0.0, 0.0) and sy == 1:
                    continue
                box('Corner', (x + sx * (T.ROAD / 2 + T.WALK / 2), y + sy * (T.ROAD / 2 + T.WALK / 2), T.KERB / 2),
                    (T.WALK, T.WALK, T.KERB), paving, .05)
        # Zebra crossings just outside the junction box, striped across each road.
        for k in range(7):
            o = -T.ROAD / 2 + 3 + k * 4
            for sgn in (-1, 1):
                box('Zebra', (x + sgn * (T.ROAD / 2 + 4.5), y + o, .03), (6, 2.2, .05), 'F5F5F0', 0)
                if not ((x, y) == (0.0, 0.0) and sgn == 1):
                    box('Zebra', (x + o, y + sgn * (T.ROAD / 2 + 4.5), .03), (2.2, 6, .05), 'F5F5F0', 0)


# ---------------------------------------------------------------- buildings
def lot(h, lx, ly):
    """World x, y of a point given in a house's local frame (x along the front, -y toward the street)."""
    a = rad(h['face'])
    return h['x'] + lx * cos(a) - ly * sin(a), h['y'] + lx * sin(a) + ly * cos(a)


def civic(c):
    """Library or fire station on the plaza's flank: brick, columns or bay doors, name board."""
    p = pivot(c['name'].title(), (c['x'], c['y'], 0), rot=(0, 0, c['face']))
    W, D = c['width'], c['depth']
    H = 2 * T.STOREY + 4
    fire = c['kind'] == 'fire'
    wall = surface('Brick civic ' + c['kind'], 'B4533E' if fire else 'C9B48E', 'bricks', 3.2,
                   'A84B37' if fire else 'BFA983', 'E2D5C2', .85, 'xz', .06)
    trim = 'F4EFE4'
    box('Civic body', (0, D / 2, H / 2), (W, D, H), wall, .15, p)
    box('Civic cornice', (0, D / 2 - .5, H + .6), (W + 2, D + 2, 1.4), trim, .15, p)
    box('Civic parapet', (0, D / 2, H + 1.8), (W - 2, D - 2, 1.2), wall, .1, p)
    if fire:
        for k in (-1, 0, 1):
            x = k * 24
            box('Bay frame', (x, -.2, 8), (19, .6, 16), trim, .1, p)
            box('Bay door', (x, -.45, 7.6), (16.6, .3, 15), 'D84236', .05, p)
            for j in range(5):
                box('Bay glass', (x - 6.4 + j * 3.2, -.62, 12), (2.6, .1, 2.6), glass(), 0, p)
            box('Apron', (x, -9, .06), (17, 18, .12), 'BEBFBF', 0, p)
        for k in range(8):
            x = -W / 2 + 6 + k * (W - 12) / 7
            box('Upper window', (x, -.3, 21), (5, .5, 6), glass(), .05, p)
            box('Upper frame', (x, -.15, 21), (6, .4, 7), trim, .05, p)
        text('Civic name', c['name'], (0, -.7, 17.4), 3.2, 'F4EFE4', p)
        disc('Siren', (W / 2 - 6, -1, 26.5), 2.4, 1.2, 'D84236', p, g=.4)
    else:
        box('Portico floor', (0, -6, .8), (40, 12, 1.6), 'D8CDB9', .1, p)
        for k in range(6):
            x = -17 + k * 6.8
            disc('Column', (x, -9.5, 1.6 + 10), 2.6, 20, trim, p, r=(0, 0, 0), n=16)
        box('Entablature', (0, -6, 23.2), (42, 13, 3), trim, .15, p)
        prism('Pediment', [(-21.5, 0), (21.5, 0), (0, 7)], 13, trim, p, (0, -6, 24.7))
        text('Civic name', c['name'], (0, -12.7, 23.2), 2.6, '2E3D52', p)
        box('Library door', (0, -.3, 7), (8, .6, 12), gloss('5B3324', .35), .1, p)
        for k in range(10):
            x = -W / 2 + 5 + k * (W - 10) / 9
            if abs(x) < 24:
                continue
            for z in (7, 19):
                box('Tall window', (x, -.3, z), (4.6, .5, 8), glass(), .05, p)
                box('Window frame', (x, -.15, z), (5.6, .4, 9), trim, .05, p)
        for s in (-1, 1):
            box('Book return', (s * 28, -10, 2.6), (3, 2.2, 5.2), '2F5DA8', .3, p)
    return p


def house(h):
    w = h['width']
    two = h['kind'] == 'two'
    wall_h = 2 * T.STOREY + 2 if two else T.STOREY + 2.5
    depth = 30.0
    p = pivot('House', (h['x'], h['y'], 0), rot=(0, 0, h['face']))
    trim = 'F7F5EE'
    box('Foundation', (0, depth / 2, .8), (w + .6, depth + .6, 1.6), '8E8F93', .1, p)
    box('Walls', (0, depth / 2, 1.6 + wall_h / 2), (w, depth, wall_h), h['wall'], .15, p)
    for s in (-1, 1):
        box('Corner board', (s * (w / 2 - .2), -.15, 1.6 + wall_h / 2), (.8, .5, wall_h), trim, .05, p)
    top = 1.6 + wall_h
    pitch = rad(30)
    rise = (depth / 2 + 2.2) * math.tan(pitch)
    # Gables and roof slabs (ridge runs along x)
    for side_x in (-1, 1):
        prism('Gable', [(-depth / 2, 0), (depth / 2, 0), (0, rise - .6)], .6, h['wall'], p,
              (side_x * (w / 2 - .3), depth / 2, top), (0, 0, 90))
    slab = math.hypot(depth / 2 + 2.2, rise) + .4
    for s in (-1, 1):
        box('Roof', (0, depth / 2 + s * (depth / 4 + 1.1), top + rise / 2 - .2), (w + 3, slab, .9), h['roof'], .12, p,
            r=(-s * math.degrees(pitch), 0, 0))     # eaves fall toward the walls
    box('Ridge', (0, depth / 2, top + rise - .1), (w + 3.2, 1.3, .8), h['roof'], .2, p)
    box('Chimney', (w / 4, depth / 2 + 5, top + rise * .7), (3, 3, rise + 2), 'A1573F', .1, p)
    # Front: door, windows, porch
    door_x = -w / 4 if h['kind'] == 'garage' else 0
    box('Door', (door_x, -.15, 1.6 + 4.1), (4.4, .6, 8.2), h['roof'], .1, p)
    box('Door frame', (door_x, -.05, 1.6 + 4.3), (5.6, .4, 8.9), trim, .1, p)
    box('Knob', (door_x + 1.4, -.55, 1.6 + 4), (.4, .3, .4), 'E6B53A', .1, p)
    box('Step', (door_x, -2.2, .7), (7, 4, 1.4), 'B8BABC', .1, p)
    box('Porch roof', (door_x, -2.6, 1.6 + 9.4), (8, 5.4, .6), trim, .1, p)
    xs = [x for x in (-w / 2 + 5.5, w / 2 - 5.5, -w / 2 + 12, w / 2 - 12) if abs(x - door_x) > 6.5]
    if h['kind'] == 'garage':
        xs = [w / 2 - 6]
    floors = (1.6 + 5.2, 1.6 + T.STOREY + 6.2) if two else (1.6 + 5.6,)
    for z in floors:
        for x in xs[:3]:
            box('Window frame', (x, -.1, z), (5.6, .5, 5.6), trim, .08, p)
            box('Pane', (x, -.32, z), (4.6, .2, 4.6), glass(), .02, p)
            box('Mullion', (x, -.45, z), (.3, .1, 4.6), trim, 0, p)
            box('Sill', (x, -.6, z - 3), (6.4, 1, .45), trim, .05, p)
            for s in (-1, 1):
                box('Shutter', (x + s * 3.6, -.25, z), (1.4, .3, 5.4), h['roof'], .06, p)
    if h['kind'] == 'garage':
        gx = w / 2 + 9
        box('Garage', (gx, depth / 2 - 4, 1.6 + 6.5), (18, depth - 8, 13), h['wall'], .15, p)
        box('Garage roof', (gx, depth / 2 - 4, 1.6 + 13.4), (19, depth - 7, .9), h['roof'], .1, p)
        box('Garage door', (gx, -.2 + 4 - 4, 1.6 + 4.8), (14, .5, 9.4), 'EDEDE8', .1, p)
        for k in range(4):
            box('Panel line', (gx, -.5, 1.6 + 1.5 + k * 2.3), (14, .1, .2), 'C9CACC', 0, p)
        box('Driveway', (gx, -10, .05), (15, 20, .12), 'B9BBBD', 0, p)
    box('Path', (door_x, -11, .05), (4.6, 18, .12), 'C9C2B6', 0, p)
    # Yard: hedges, fence, mailbox, tree
    front = -18.0
    if h['hedge']:
        for s in (-1, 1):
            hx = s * (w / 2 - 2)
            box('Hedge', (hx - s * 4, front + 1.6, 1.7), (w / 2 - 6, 3.2, 3.4), '7CCB34', .5, p)
    if h['fence']:
        for s in (-1, 1):
            a, b = (door_x + 3.5, w / 2 + 6) if s == 1 else (-w / 2 - 6, door_x - 3.5)
            n = max(2, int((b - a) / 1.6))
            for k in range(n + 1):
                box('Picket', (a + (b - a) * k / n, front - 1.4, 1.9), (.5, .3, 3.8), 'F4F4EF', .05, p)
            for hh in (1.2, 3.0):
                box('Rail', ((a + b) / 2, front - 1.1, hh), (b - a, .25, .35), 'F4F4EF', .03, p)
    box('Mailbox post', (door_x + 4.5, front - 3, 2), (.5, .5, 4), '5B4636', .05, p)
    box('Mailbox', (door_x + 4.5, front - 3, 4.4), (1.4, 2.4, 1.4), '2D5DA8', .4, p)
    tx, ty = lot(h, (w / 2 + 4) * (-1 if h['kind'] == 'garage' else 1), -8)
    place(tree_proto(int(abs(h['x'] + h['y'])) % 4), (tx, ty, 0), (h['x'] + h['y']) % 360, 1.05)
    return p


def shop(s):
    w, floors = s['width'], s['floors']
    p = pivot('Shop', (s['x'], s['y'], T.KERB), rot=(0, 0, s['face']))
    trim = 'F4EFE4'
    height = 14 + (floors - 1) * T.STOREY
    wall = surface('Brick-' + s['wall'], s['wall'], 'bricks', 3.2, s['wall'], 'D9D2C4', .85, 'xz', .06) \
        if s['wall'] in ('B5553F', '8C5A44', 'C77B5A') else s['wall']
    box('Shop body', (0, s.get('depth', 40) / 2, height / 2), (w, s.get('depth', 40), height), wall, .1, p)
    box('Cornice', (0, -.4, height + .5), (w + 1.6, 2.2, 1.4), trim, .15, p)
    box('Parapet', (0, s.get('depth', 40) / 2, height + 1.6), (w, s.get('depth', 40), 1.4), wall, .1, p)
    for k in (-1, 1):
        box('Pilaster', (k * (w / 2 - .6), -.4, height / 2), (1.4, 1, height), trim, .1, p)
    # Shop window, door, awning, sign
    box('Display frame', (0, -.2, 6.2), (w - 4, .6, 10.2), '2B2F36', .08, p)
    box('Display', (-3, -.45, 6.4), (w - 12, .2, 8.6), glass(), .02, p)
    box('Shop door', (w / 2 - 6, -.45, 4.6), (4.6, .3, 8.6), gloss('3A4048', .3), .05, p)
    box('Door glass', (w / 2 - 6, -.62, 5.4), (3.2, .1, 5.4), glass(), .02, p)
    stripes = int(w / 3)
    for j in range(stripes):
        c = s['awning'] if j % 2 == 0 else 'F7F3EA'
        box('Awning', (-w / 2 + 1.5 + j * (w - 3) / (stripes - 1 if stripes > 1 else 1), -3.2, 12.6), ((w - 3) / stripes + .05, 6.2, .3),
            c, .02, p, r=(-22, 0, 0))
    box('Valance', (0, -6.1, 11.3), (w - 2.8, .2, 1.1), s['awning'], .02, p)
    box('Sign board', (0, -.6, 15.6 if floors > 1 else 13.4), (min(w - 6, 30), .6, 3.6), '22303F', .15, p)
    text('Sign', s['name'], (0, -1.0, 15.6 if floors > 1 else 13.4), 2.6, 'FFE7A3', p, glow=1.1 if NIGHT else .25)
    for f in range(1, floors):
        z = 14 + (f - .5) * T.STOREY
        n = max(2, int(w / 11))
        for j in range(n):
            x = -w / 2 + w * (j + .5) / n
            box('Upper frame', (x, -.15, z), (5.4, .5, 7.4), trim, .08, p)
            box('Upper pane', (x, -.38, z), (4.4, .2, 6.4), glass(), .02, p)
            box('Upper sill', (x, -.6, z - 3.9), (6.2, .9, .45), trim, .05, p)
    return p


def city_hall():
    c = T.CITY_HALL
    p = pivot('City hall', (c['x'], c['front'], 0))
    stone, trim, roof = 'EBDDC4', 'FBF6EA', '41566E'
    W, D, H = c['width'], c['depth'], c['height']
    wall = surface('Ashlar', stone, 'bricks', 6, 'E3D4B8', 'CDBB9C', .85, 'xz', .03)
    box('Podium', (0, D / 2, 1.5), (W + 6, D + 6, 3), 'C9BFAE', .1, p)
    box('Main block', (0, D / 2, 3 + H / 2), (W, D, H), wall, .2, p)
    box('Cornice', (0, D / 2 - .4, 3 + H + .8), (W + 3, D + 3, 1.6), trim, .2, p)
    box('Roof', (0, D / 2, 3 + H + 3), (W - 4, D - 4, 3.6), roof, .3, p)
    for k in range(10):
        x = -W / 2 + 10 + k * (W - 20) / 9
        if abs(x) < 34:
            continue
        for z in (3 + 7.5, 3 + 7.5 + 14):
            box('Tall window frame', (x, -.2, z), (6.2, .6, 10.4), trim, .1, p)
            box('Tall pane', (x, -.5, z), (5, .2, 9.2), glass(), .02, p)
            box('Pediment cap', (x, -.6, z + 5.8), (7.2, 1.2, .8), trim, .1, p)
    # Portico: columns, entablature, pediment, name
    port_w = 64
    box('Portico floor', (0, -6, 3.6), (port_w + 6, 16, 1.2), 'D8CDB9', .1, p)
    for k in range(8):
        x = -port_w / 2 + 2 + k * (port_w - 4) / 7
        disc('Column', (x, -10, 4.2 + 12.5), 3.6, 25, trim, p, r=(0, 0, 0), n=16)
        box('Capital', (x, -10, 4.2 + 25.4), (4.8, 4.8, 1.2), trim, .1, p)
        box('Plinth', (x, -10, 4.7), (4.6, 4.6, 1), trim, .1, p)
    box('Entablature', (0, -6, 4.2 + 27.6), (port_w + 4, 16, 3.6), trim, .15, p)
    text('City hall name', 'CITY HALL', (0, -14.2, 4.2 + 27.6), 3.0, '2E3D52', p)
    prism('Pediment', [(-port_w / 2 - 2, 0), (port_w / 2 + 2, 0), (0, 11)], 16, trim, p, (0, -6, 4.2 + 29.4))
    prism('Pediment roof', [(-port_w / 2 - 3, 0), (port_w / 2 + 3, 0), (0, 11.8)], 17, roof, p, (0, -5.5, 4.2 + 29.6))
    box('Great door', (0, -.3, 3 + 9), (12, 1, 18), gloss('5B3324', .35), .2, p)
    box('Door arch', (0, -.1, 3 + 9.6), (15, .8, 19.4), trim, .2, p)
    # Clock tower and dome
    box('Tower', (0, D / 2, 3 + H + 14), (22, 22, 28), wall, .2, p)
    box('Tower cornice', (0, D / 2, 3 + H + 28.6), (25, 25, 1.6), trim, .15, p)
    for face in range(4):
        a = face * 90
        fx, fy = sin(rad(a)) * 11.3, -cos(rad(a)) * 11.3
        disc('Clock face', (fx, D / 2 + fy, 3 + H + 18), 13, .6, 'FFF8E6', p, g=1.4 if NIGHT else .1, r=(90, 0, a))
        disc('Clock rim', (fx * 1.001, D / 2 + fy * 1.001, 3 + H + 18), 14.4, .4, roof, p, r=(90, 0, a))
        for hand, ang, length in (('Hour hand', -60, 3.6), ('Minute hand', 30, 5.2)):
            hx = sin(rad(ang)) * length / 2
            box(hand, (fx * 1.06 + cos(rad(a)) * hx, D / 2 + fy * 1.06 + sin(rad(a)) * hx, 3 + H + 18 + cos(rad(ang)) * length / 2),
                (.6, .2, length), '23303F', 0, p, r=(0, ang, a))
    disc('Drum', (0, D / 2, 3 + H + 33), 18, 8, trim, p, r=(0, 0, 0), n=24)
    dome = ball('Dome', (0, D / 2, 3 + H + 37), (19, 19, 16), gloss('4F7FA8', .3), p)
    disc('Lantern', (0, D / 2, 3 + H + 46.5), 4, 5, trim, p, r=(0, 0, 0), n=12)
    disc('Flagpole', (0, D / 2, 3 + H + 54), .4, 12, 'D5D8DC', p, r=(0, 0, 0), n=8)
    box('Flag', (2.6, D / 2, 3 + H + 58.4), (5, .15, 3.2), 'D64541', 0, p)
    # Steps across the front
    s0, s1 = c['steps']
    n = 6
    for k in range(n):
        box('Step', (0, (s0 - c['front']) + (n - k) * (s1 - s0) / n - 2, (k + .5) * 4.2 / n), (port_w + 14, (s1 - s0) / n + 1.2 + (n - k) * .1, 4.2 / n), 'DCD3C3', .05, p)
    for s in (-1, 1):
        disc('Flag pole', (s * 46, -14, 15), .5, 30, 'D5D8DC', p, r=(0, 0, 0), n=8)
        box('Banner', (s * 46 + 2.6, -14, 27), (5, .15, 3.4), '2F5DA8' if s < 0 else 'E3B23C', 0, p)
    if NIGHT:
        # Architectural floodlights wash the facade, portico and tower from below.
        for k in range(-3, 4):
            x = k * 26
            shapes.light('Floodlight', (x, -26, 1.5), 'FFC2B0', 5200, 3, (x * .9, 0, 20), p)
        shapes.light('Tower flood', (0, -30, 2), 'FF9EC8', 16000, 4, (0, D / 2, 3 + H + 20), p)
    return p


def school():
    c = T.SCHOOL
    p = pivot('School', (c['x'], c['front'], 0))
    W, D = c['width'], c['depth']
    brick = surface('School brick', 'B4533E', 'bricks', 3.2, 'A84B37', 'E2D5C2', .85, 'xz', .06)
    box('School block', (0, D / 2, T.STOREY + 1), (W, D, 2 * T.STOREY + 2), brick, .15, p)
    box('School cornice', (0, D / 2, 2 * T.STOREY + 2.6), (W + 2, D + 2, 1.4), 'F4EFE4', .1, p)
    for f in range(2):
        for k in range(12):
            x = -W / 2 + 8 + k * (W - 16) / 11
            if abs(x) < 12:
                continue
            z = 7 + f * T.STOREY
            box('Window frame', (x, -.15, z), (7, .5, 6.4), 'F4EFE4', .08, p)
            box('Pane', (x, -.38, z), (6, .2, 5.4), glass(), .02, p)
    box('Entrance', (0, -2, 9), (20, 6, 18), 'F4EFE4', .2, p)
    box('School doors', (0, -5.1, 5.2), (10, .4, 9.6), gloss('2F5DA8', .3), .1, p)
    text('School sign', 'SCHOOL', (0, -5.3, 14.6), 3.4, '2F5DA8', p)
    disc('Flagpole', (-30, -20, 18), .5, 36, 'D5D8DC', p, r=(0, 0, 0), n=8)
    box('Flag', (-27.4, -20, 33.4), (5, .15, 3.2), '3B7DD8', 0, p)
    yard = surface('Court', 'C7684A', 'noise', 8, 'BD6145', rough=.9)
    box('Court', (60, -45, .08), (60, 40, .16), yard, 0, p)
    for x in (32, 88):
        disc('Hoop pole', (x, -45, 6), .5, 12, '6D737A', p, r=(0, 0, 0), n=8)
        box('Backboard', (x + (2 if x < 60 else -2), -45, 12.5), (.3, 6, 4), 'F4F4F4', .05, p)
    for k in range(-4, 5):
        box('Court line', (60 + k * 6.5, -45, .18), (.3, 40, .02), 'F5F5F0', 0, p)
    return p


def plaza():
    x0, y0, x1, y1 = T.PLAZA
    stone = surface('Plaza stone', 'D9D2C3', 'tiles', 7, 'D0C8B8', '9E978A', .8, mortar_size=.025)
    box('Plaza', ((x0 + x1) / 2, (y0 + y1) / 2, .25), (x1 - x0, y1 - y0, .5), stone, .05)
    band = surface('Plaza band', 'B9AE9A', 'tiles', 3.5, 'AFA48F', '8A8274', .8)
    box('Promenade', (0, (y0 + y1) / 2, .27), (18, y1 - y0, .52), band, .05)
    fx, fy, fr = T.FOUNTAIN
    water = gloss('3FA7D6', .04)
    disc('Basin rim', (fx, fy, 1.4), fr * 2, 2.8, 'CFC6B5', None, r=(0, 0, 0), n=8)
    disc('Basin water', (fx, fy, 2.6), fr * 2 - 3, .4, water, None, r=(0, 0, 0), n=8)
    disc('Pedestal', (fx, fy, 6), 6, 8, 'CFC6B5', None, r=(0, 0, 0), n=8)
    disc('Upper bowl', (fx, fy, 10.2), 16, 1.4, 'CFC6B5', None, r=(0, 0, 0), n=8)
    disc('Upper water', (fx, fy, 10.85), 13.6, .3, water, None, r=(0, 0, 0), n=8)
    disc('Spout', (fx, fy, 13), 2, 4, 'CFC6B5', None, r=(0, 0, 0), n=8)
    ball('Finial', (fx, fy, 15.6), (2.6, 2.6, 2.6), 'E5C46A')
    for k in range(10):
        a = k * pi / 5
        ball('Spray', (fx + 5.5 * sin(a), fy + 5.5 * cos(a), 7.5), (1.2, 1.2, 4.6), gloss('BFE8FF', .05))
    benches, lamps_, trees = T.plaza_furniture()
    for b in benches:
        place(bench_proto(), (b['x'], b['y'], .5), b['yaw'])
    for t in trees:
        box('Planter', (t['x'], t['y'], 1.6), (9, 9, 2.6), 'B9AE9A', .2)
        box('Soil', (t['x'], t['y'], 2.95), (8, 8, .2), '5A3F2B', 0)
        tree(t['x'], t['y'], t['h'], t['kind'], 2.9)
    for x in (-118, 118):
        for y in range(int(y0) + 14, int(y1) - 10, 14):
            box('Flower bed', (x, y, .9), (8, 10, 1.4), '6A4A35', .2)
            for j in range(5):
                ball('Flowers', (x - 2.6 + j * 1.3, y + (j % 2) * 2 - 1, 2.0), (2.2, 2.2, 1.6), ['E84F6E', 'F2C14E', 'F28AB2', 'FFFFFF', 'B05FD3'][j])
    return lamps_


def park():
    px, py, pr = T.POND
    water = gloss('3B9BD0', .05)
    disc('Pond rim', (px, py, .3), pr * 2 + 4, .8, 'B8B1A3', None, r=(0, 0, 0), n=40)
    disc('Pond', (px, py, .62), pr * 2, .3, water, None, r=(0, 0, 0), n=40)
    path = surface('Park path', 'D9C9A6', 'noise', 4, 'CDBD98', rough=.9)
    for k in range(36):
        a = k * pi / 18
        r = pr + 9
        box('Path', (px + r * sin(a), py + r * cos(a), T.PATH_Z / 2), (9.5, 7, T.PATH_Z), path, 0, None, (0, 0, -math.degrees(a)))
    x0, y0, x1, y1 = T.DISTRICTS['park']
    box('Path', ((x0 + px - pr) / 2, 70, .08), (px - pr - x0, 7, .16), path, 0)
    box('Path', (px, (y0 + py - pr) / 2, .08), (7, py - pr - y0, .16), path, 0)
    benches, trees = T.park_features()
    for b in benches:
        place(bench_proto(), (b['x'], b['y'], 0), b['yaw'])
    for t in trees:
        tree(t['x'], t['y'], t['h'], t['kind'])
    gx, gy = T.GAZEBO
    disc('Gazebo floor', (gx, gy, .8), 26, 1.6, 'E9E2D2', None, r=(0, 0, 0), n=8)
    for k in range(8):
        a = k * pi / 4
        disc('Gazebo post', (gx + 11.5 * sin(a), gy + 11.5 * cos(a), 7.6), .9, 12, 'FFFFFF', None, r=(0, 0, 0), n=8)
    cone('Gazebo roof', (gx, gy, 16.6), 15.5, 1.2, 6.4, mat('C9524A'), None, 8)
    lx, ly = T.PLAYGROUND
    box('Play sand', (lx, ly, .1), (44, 34, .2), 'E8D19A', 0)
    box('Slide tower', (lx - 10, ly, 5), (6, 6, 10), 'E5493C', .3)
    box('Slide', (lx - 1, ly, 5), (14, 3.4, .5), 'F2C14E', .2, None, (0, 36, 0))
    for s in (-1, 1):
        box('Swing post', (lx + 12, ly + s * 7, 6), (.7, .7, 12), '2F5DA8', .1, None, (s * 12, 0, 0))
    box('Swing beam', (lx + 12, ly, 11.8), (.8, 16, .8), '2F5DA8', .1)
    for k in (-3, 3):
        box('Swing seat', (lx + 12, ly + k, 3.4), (2.4, 1.2, .3), 'E5493C', .05)
    return [dict(x=px + (pr + 18) * sin(k * pi / 3), y=py + (pr + 18) * cos(k * pi / 3), yaw=0.0, kind='classic') for k in range(6)]


# ---------------------------------------------------------------- the far town and sky
def house_proto(v):
    def build():
        h = dict(x=0.0, y=0.0, face=0.0, width=36.0, kind='two' if v % 3 == 0 else 'ranch',
                 wall=T.PALETTE_HOUSE[v % len(T.PALETTE_HOUSE)], roof=T.PALETTE_ROOF[v % len(T.PALETTE_ROOF)],
                 fence=False, hedge=v % 2 == 0, car=False, street=0, side=1)
        house(h)
    return proto(('house', v, NIGHT), build)


def far_town():
    """Rows of instanced houses and trees from the core edge out to FAR, then hills."""
    rng = random.Random(9)
    asphalt = surface('Asphalt', '474B52', 'noise', 3, '50545B', rough=.85)
    edge = T.CORE + 60
    for y in range(int(-T.FAR + 120), int(T.FAR), 150):
        if abs(y) < edge:       # keep the far grid out of the town core
            for sx in (-1, 1):
                box('Far road', (sx * (edge + T.FAR * 1.1) / 2, y, -.12), (T.FAR * 1.1 - edge, 24, .25), asphalt, 0)
        else:
            box('Far road', (0, y, -.12), (T.FAR * 2.2, 24, .25), asphalt, 0)
    for y in range(int(-T.FAR + 120), int(T.FAR), 150):
        for side in (1, -1):
            x = -T.FAR + 40
            while x < T.FAR - 40:
                inside = abs(x) < T.CORE + 60 and abs(y) < T.CORE + 60
                if not inside:
                    v = rng.randrange(8)
                    place(house_proto(v), (x, y + side * 40, 0), 0 if side == 1 else 180, 1.0)
                    if rng.random() < .7:
                        place(tree_proto(rng.randrange(4)), (x + 26, y + side * 52, 0), rng.uniform(0, 360), rng.uniform(1, 1.3))
                x += rng.uniform(58, 80)
    for k in range(30):
        a = k * 2 * pi / 30
        r = T.FAR + rng.uniform(250, 500)
        ball('Hill', (r * sin(a), r * cos(a), -30), (rng.uniform(500, 900), rng.uniform(500, 900), rng.uniform(160, 260)),
             surface('Far grass', '6FA850', 'noise', 60, '7FB85C', rough=1))
    for k in range(18):
        a = k * 2 * pi / 18 + .1
        r = T.FAR + 1500
        ball('Mountain', (r * sin(a), r * cos(a), -80), (1400, 1400, rng.uniform(500, 800)), mat('8FA9C6'))


def clouds(rng):
    if NIGHT:
        return                                      # against a dark sky they only read as smudges
    m = mat('FFFFFF', .3)
    # Big fair-weather cumulus: a flat base tucked under the puffs (same white, shaded by the sun
    # from above, no grey rim) and a second tier piled on top.
    for k in range(44):
        a = rng.uniform(0, 2 * pi)
        r = rng.uniform(900, 3200)
        cx, cy, cz = r * sin(a), r * cos(a), rng.uniform(260, 620) * (r / 2000) ** .5
        p = pivot('Cloud', (cx, cy, cz), rot=(0, 0, math.degrees(a)))
        span = rng.uniform(160, 380)
        ball('Cloud base', (0, 0, span * .06), (span * 1.2, span * .55, span * .14), m, p)
        n = rng.randrange(7, 12)
        for j in range(n):
            x = (j / (n - 1) - .5) * span * 1.4 + rng.uniform(-.12, .12) * span
            s = (.55 + .45 * (1 - abs(x) / (span * .8))) * rng.uniform(.75, 1.0) * span * .7
            ball('Puff', (x, rng.uniform(-span * .15, span * .15), s * .42),
                 (s * 1.25, s * 1.05, s), m, p)
        for j in range(rng.randrange(2, 5)):
            x = rng.uniform(-.35, .35) * span
            s = rng.uniform(.38, .55) * span
            ball('Puff top', (x, rng.uniform(-span * .08, span * .08), span * .34 + s * .3),
                 (s * 1.15, s, s * .95), m, p)


def practicals(lights):
    """Spot lights and visible cones for night street lamps."""
    cone_m = beam_mat()
    for x, y, z, kind in lights:
        data = bpy.data.lights.new('Street light', 'SPOT')
        data.energy = 14000 if kind == 'cobra' else 4000
        data.color = rgb('F3EEFF') if kind == 'cobra' else rgb('FFD9A0')
        data.spot_size = rad(110)
        data.spot_blend = .35
        data.shadow_soft_size = 1.2
        o = obj('Street light', data, (x, y, z - .6))
        o.rotation_euler = (0, 0, 0)    # spot points down -Z by default
        if kind == 'cobra':
            cone('Light cone', (x, y, (z - .6) / 2), 13, 1.1, z - .6, cone_m)


# ---------------------------------------------------------------- entry point
def build(night=False, signs=None):
    """Build the whole town into the current stage collection. Returns the sun object."""
    global NIGHT, FONT
    NIGHT = night
    SIGNS.clear()
    SIGNS.update(signs or {})
    FONT = None
    PROTOS.clear()
    rng = random.Random(3)
    ground()
    for h in T.houses():
        house(h)
        if h['car']:
            gx, gy = lot(h, h['width'] / 2 + 9, -10)
            place(car_proto(['D94032', '2F6FB5', 'F2F2F2', '222831', 'E6B33A'][int(abs(h['x'] + h['y'])) % 5], 'sedan'),
                  (gx, gy, 0), h['face'])
    for s in T.shops():
        shop(s)
    city_hall()
    school()
    for c in T.CIVIC:
        civic(c)
    lights = []
    for L in plaza() + park():
        place(lamp_proto('classic'), (L['x'], L['y'], .5), 0)
        if night:
            lights.append((L['x'], L['y'], 16.7, 'classic'))
    for L in T.lamps():
        street_lamp(L['x'], L['y'], L['yaw'], L['kind'], lights)
    for t in T.street_trees():
        z = T.KERB
        if t['y'] and abs(abs(t['y']) % T.GRID - (T.ROAD / 2 + 3.4)) < .1:
            box('Tree pit', (t['x'], t['y'], z + .05), (5, 5, .12), '5A3F2B', 0)
        tree(t['x'], t['y'], t['h'], t['kind'], z)
    for c in T.cars():
        place(car_proto(c['color'], c['kind']), (c['x'], c['y'], 0), c['yaw'])
    for b in T.bus_stops():
        p = pivot('Bus stop', (b['x'], b['y'], T.KERB), rot=(0, 0, b['yaw']))
        box('Shelter roof', (0, 0, 10), (14, 6, .5), '2F5DA8', .1, p)
        box('Shelter back', (0, 2.8, 5), (14, .3, 9.6), gloss('A9C7DD', .05), .05, p)
        for s in (-1, 1):
            box('Shelter post', (s * 6.8, 2.6, 5), (.5, .5, 10), '6D737A', .05, p)
        place(bench_proto(), (b['x'], b['y'] + (1.2 if b['yaw'] == 0 else -1.2), T.KERB), b['yaw'])
    far_town()
    clouds(rng)
    if night:
        practicals(lights)
    sun = bpy.data.lights.new('Sun', 'SUN')
    sun.energy = .55 if night else 3.6
    sun.color = rgb('A99CFF') if night else rgb('FFF2DD')
    sun.angle = rad(1.4 if not night else 4)
    # Day: sun in the south-south-west, so the south-facing street fronts are lit.
    o = obj('Daylight', sun, (0, 0, 100), rot=(32, 0, -15) if not night else (40, 0, 200))   # day sun high in the south-south-west: front-lights cameras looking north or east
    return o
