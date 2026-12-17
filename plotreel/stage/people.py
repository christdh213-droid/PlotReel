"""Characters as settings: two builds, five heights, eight hair styles, eight outfits, a few accessories.

make(spec) returns a rig: joints that acting.py poses. Body parts are soft tubes, not blocks. Every colour comes
from the settings, so a new character needs no code. Units: a standing adult is about 5 units tall at size 1.

Joint layout (all builds): hips 1.72 above the floor, neck 1.63 above the hips, arms 2 x .738, legs .784 + .768.
"""
from math import copysign
import bpy
import shapes
from shapes import box, ball, pivot, obj, mat, mesh, rgb, sin, cos, pi, INK
import faces

HEIGHTS = {'small': .80, 'child': .90, 'teen': 1.02, 'adult': 1.18, 'tall': 1.28}
BUILD = {'a': dict(chest=1.30, depth=.74, arm=.46, hip=.335, leg=.54), 'b': dict(chest=1.14, depth=.68, arm=.42, hip=.305, leg=.50)}
HAIR = ('short', 'spiky', 'curly', 'bob', 'long', 'bun', 'ponytail', 'buzz', 'bald')
OUTFITS = ('sweater', 'hoodie', 'shirt', 'coat', 'suit', 'uniform', 'apron', 'dress')
WEAR = ('glasses', 'cap', 'beanie', 'backpack', 'scarf', 'headphones', 'bow')


def soft(color):
    """Matte fabric: no plastic highlight, a soft sheen at glancing angles."""
    key = ('cloth', color)
    if key not in shapes.materials:
        m = shapes.materials[key] = mat(color).copy()
        m.name = 'Cloth-' + color
        sh = m.node_tree.nodes.get('Principled BSDF')
        for k, v in {'Roughness': .88, 'Specular IOR Level': .12, 'Sheen Weight': .22, 'Sheen Roughness': .45}.items():
            sh.inputs[k].default_value = v
    return shapes.materials[key]


def shade(color, f):
    """Lighter (f > 1) or darker version of a hex colour."""
    return ''.join(f'{max(0, min(255, round(int(color[i:i + 2], 16) * f))):02X}' for i in (0, 2, 4))


# ------------------------------------------------------------------ geometry
def signed(x, p):
    return copysign(abs(x) ** p, x)


def tube(name, rings, color, parent, power=.6, n=24, pos=(0, 0, 0)):
    """Smooth column of rounded-square rings: (z, half width, half depth, y offset)."""
    vs = [(w * signed(sin(2 * pi * j / n), power), y - d * signed(cos(2 * pi * j / n), power), z) for z, w, d, y in rings for j in range(n)]
    k = len(rings)
    fs = [[n * i + j, n * i + (j + 1) % n, n * (i + 1) + (j + 1) % n, n * (i + 1) + j] for i in range(k - 1) for j in range(n)]
    fs += [list(reversed(range(n))), list(range(n * (k - 1), n * k))]
    o = mesh(name, vs, fs, color, parent, smooth=True)
    o.location = pos
    return o


def pill(name, w, d, z0, z1, color, parent, r=.1, power=.55, n=20, pos=(0, 0, 0)):
    """A tube with rounded ends, from z0 up to z1. w and d are full widths."""
    r = min(r, abs(z1 - z0) / 2.01, w / 2.5, d / 2.5)
    arc = [(r * (1 - cos(a)), r * (1 - sin(a))) for a in (0, pi / 6, pi / 3, pi / 2)]
    low = [(z0 + up, w / 2 - cut, d / 2 - cut, 0) for up, cut in arc]
    return tube(name, low + [(z0 + z1 - z, a, b, 0) for z, a, b, _ in reversed(low)], color, parent, power, n, pos)


def shell(name, color, head, puff, edge, n=36, top=.70, thick=.10):
    """Hair or a hat: a surface just outside the skull, from a lower edge (a function of the angle, 0 = front) to the crown."""
    W, D = .62 + puff, .585 + puff
    top += puff * .8
    cols = []
    for j in range(n):
        a = 2 * pi * j / n
        z0 = edge(a if a <= pi else a - 2 * pi)
        sx, cy = signed(sin(a), .8), signed(cos(a), .8)
        row = [((W - thick) * sx, .02 - (D - thick) * cy, z0 + .03), (W * sx, .02 - D * cy, z0)]
        for k in range(1, 8):
            f = k / 8
            z = z0 + (top - z0) * f
            q = max(0, (z - .22) / (top - .22))
            s = (1 - q ** 2.6) ** .46 if q > 0 else 1
            row.append((W * s * sx, .02 - D * s * cy, z))
        row.append((.06 * sx, .02 - .06 * cy, top))
        cols.append(row)
    k = len(cols[0])
    vs = [v for c in cols for v in c]
    fs = [[k * j + i, k * ((j + 1) % n) + i, k * ((j + 1) % n) + i + 1, k * j + i + 1] for j in range(n) for i in range(k - 1)]
    fs.append([k * j + k - 1 for j in range(n)])
    return mesh(name, vs, fs, color, head, smooth=True)


def tuft(color, head, a, b, w, bend=(0, 0, 0), name='Lock'):
    """A soft tapered lock from a to b."""
    from mathutils import Vector
    a, b, c = Vector(a), Vector(b), (Vector(a) + Vector(b)) / 2 + Vector(bend)
    pts = [a * (1 - t) ** 2 + c * 2 * t * (1 - t) + b * t * t for t in (0, .25, .5, .75, 1)]
    rings = []
    for i, p in enumerate(pts):
        axis = (pts[min(i + 1, 4)] - pts[max(i - 1, 0)]).normalized()
        side = axis.cross(Vector((0, -1, .2))).normalized()
        out = side.cross(axis)
        r = w * (.8, 1, .86, .55, .06)[i]
        rings.append([p + side * r * cos(2 * pi * j / 10) + out * r * .55 * sin(2 * pi * j / 10) for j in range(10)])
    fs = [[10 * i + j, 10 * i + (j + 1) % 10, 10 * (i + 1) + (j + 1) % 10, 10 * (i + 1) + j] for i in range(4) for j in range(10)]
    return mesh(name, [v for r in rings for v in r], fs + [list(range(10))], color, head, smooth=True)


def between(a, front, side, back):
    """Hairline height at angle a from three heights."""
    a = abs(a)
    ease = lambda x: x * x * (3 - 2 * x)
    if a < .85:
        return front
    if a < 1.45:
        return front + (side - front) * ease((a - .85) / .6)
    return side + (back - side) * ease(min(1, (a - 1.45) / 1.1))


# ------------------------------------------------------------------ hair
def hair(head, style, color, hat):
    c, light, dark = mat(color), mat(shade(color, 1.25)), mat(shade(color, .8))
    line = lambda f, s, b: lambda a: between(a, f, s, b)
    crown = lambda puff, *h, **kw: shell('Crown', c, head, puff, line(*h), **kw)
    if style == 'bald':
        return
    if style == 'buzz':
        crown(.034, .36, .10, -.22, thick=.05)
    elif style == 'short':
        crown(.075, .37, .02, -.40)
        if not hat:
            for i, (x, dx) in enumerate(((-.40, -.12), (-.18, -.15), (.06, -.17), (.30, -.16))):
                tuft((c, light, c, dark)[i], head, (x + .16, -.46, .70), (x + dx, -.655, .26 + .05 * (i % 2)), .17, (0, -.14, .07))
    elif style == 'spiky':
        crown(.06, .38, .02, -.36)
        if not hat:
            for i in range(13):
                a = -2.5 + 5.0 * i / 12
                tuft((c, light, dark)[i % 3], head, (.34 * sin(a), -.30 * cos(a), .62), (.66 * sin(a), -.60 * cos(a) - .05, .93 - .10 * abs(a) + .06 * (i % 2)), .19)
            for x in (-.34, -.06, .24):
                tuft(light, head, (x + .1, -.45, .68), (x - .06, -.66, .30), .15, (0, -.1, .05))
    elif style == 'curly':
        crown(.05, .36, .02, -.36)
        for i in range(0 if hat else 34):
            t = (i + .5) / 34
            z, a = 1 - 1.15 * t, i * 2.39996
            r = (1 - z * z) ** .5
            x, y = r * sin(a), r * cos(a)
            if z < .36 and y > .2 and abs(x) < .72:
                continue
            ball('Lock', (.60 * x, .04 - .56 * y, .16 + .60 * z), (.36 + .05 * (i % 3),) * 3, (c, light, dark)[i % 3], head)
    elif style == 'bob':
        crown(.10, .25, -.50, -.56, thick=.14)
    elif style == 'long':
        crown(.09, .33, -.34, -.60)
        tube('Crown', [(-1.75, .34, .10, .60), (-1.65, .46, .15, .60), (-1.0, .58, .20, .56), (-.35, .66, .26, .44), (.1, .60, .20, .40)], c, head, .7)
        for s in (-1, 1):
            tuft(light, head, (s * .56, -.28, .46), (s * .60, -.44, -.98), .15, (s * .16, -.06, 0))
        if not hat:
            tuft(light, head, (.12, -.50, .68), (-.50, -.60, .22), .18, (-.02, -.16, .12))
            tuft(c, head, (.12, -.50, .68), (.54, -.56, .26), .16, (.06, -.16, .10))
    elif style in ('bun', 'ponytail'):
        crown(.06, .40, .04, -.34)
        if not hat:
            tuft(light, head, (.20, -.50, .70), (-.46, -.60, .34), .17, (-.02, -.16, .10))
        if style == 'bun':
            ball('Lock', (0, .34, .80 if not hat else .2), (.52, .50, .46), light, head)
        else:
            tuft(c, head, (0, .52, .50), (0, 1.02, -.86), .24, (0, .42, .10))
            ball('Lock', (0, .60, .48), (.22, .18, .22), dark, head)


# ------------------------------------------------------------------ the rig
def torso(body, b, c, outfit):
    w, d = b['chest'] / 2, b['depth'] / 2
    top, trim, accent = soft(c['top']), soft(shade(c['top'], .82)), soft(c['accent'])
    tube('Top', [(-.11, w * .88, d * .93, 0), (-.06, w * .94, d, 0), (.10, w * .94, d, 0), (.55, w * .94, d, 0), (1.1, w, d, 0), (1.36, w * .95, d * .98, 0),
                 (1.46, w * .80, d * .90, 0), (1.50, w * .60, d * .72, 0)], top, body)
    skirt = None
    if outfit in ('coat', 'dress'):                  # a separate part, so it can give way to the legs (see swing_cloth)
        long, flare = {'coat': (-.80, 1.22), 'dress': (-.70, 1.36)}[outfit]
        skirt = pivot('Skirt', parent=body)
        tube('Skirt', [(long - .05, w * flare * .97, d * 1.10 * flare, 0), (long, w * flare, d * 1.14 * flare, 0), (-.05, w * .98, d * 1.05, 0), (.10, w * .96, d * 1.03, 0), (.20, w * .93, d * .98, 0)], top, skirt)
    if outfit in ('sweater', 'hoodie'):
        tube('Hem', [(-.10, w * .93, d * .98, 0), (-.06, w * .97, d * 1.03, 0), (.06, w * .97, d * 1.03, 0), (.09, w * .94, d, 0)], trim, body)
    if outfit == 'sweater':
        tube('Band', [(.80, w * .96, d * .98, 0), (.82, w * 1.008, d * 1.02, 0), (1.0, w * 1.012, d * 1.02, 0), (1.02, w * .97, d * .98, 0)], accent, body)
    if outfit == 'hoodie':
        tube('Hood', [(1.22, w * .46, .12, .34), (1.30, w * .74, .24, .36), (1.50, w * .78, .27, .34), (1.62, w * .60, .20, .30)], trim, body)
        box('Pocket', (0, -d * 1.0, .34), (w * 1.1, .08, .40), trim, .03, body)
        for s in (-1, 1):
            pill('Cord', .05, .05, .86, 1.36, accent, body, .02, pos=(s * .17, -d - .02, 0))
    if outfit in ('shirt', 'uniform', 'suit', 'coat', 'apron'):
        shirt = accent if outfit == 'suit' else top
        for s in (-1, 1):
            box('Collar', (s * .17, -d * .80, 1.46), (.34, .12, .15), shirt, .03, body, r=(0, s * 16, s * 22))
    if outfit in ('shirt', 'coat', 'uniform'):
        for k in range(4):
            ball('Button', (0, -d - .012, 1.22 - .30 * k), (.07, .04, .07), accent if outfit != 'shirt' else 'F4F1E8', body)
    if outfit in ('suit', 'coat'):
        for s in (-1, 1):
            box('Lapel', (s * .20, -d * .985, 1.14), (.22, .06, .58), trim, .02, body, r=(0, s * 14, 0))
    if outfit == 'suit':
        box('Shirt', (0, -d * .97, 1.20), (.26, .06, .46), 'F4F1E8', .01, body)
        box('Tie', (0, -d - .022, 1.08), (.12, .04, .56), accent, .02, body)
    if outfit == 'uniform':
        tube('Belt', [(.02, w * .96, d * 1.02, 0), (.04, w * .99, d * 1.05, 0), (.16, w * .99, d * 1.05, 0), (.18, w * .96, d * 1.02, 0)], '23262B', body)
        box('Badge', (.30, -d - .01, 1.12), (.18, .05, .22), 'E3B23C', .03, body)
        for s in (-1, 1):
            box('Shoulder tab', (s * w * .74, 0, 1.47), (.30, .34, .06), accent, .02, body)
    if outfit == 'apron':
        box('Apron', (0, -d - .02, .56), (w * 1.35, .05, 1.36), accent, .02, body)
        box('Apron pocket', (0, -d - .05, .40), (w * .7, .04, .30), soft(shade(c['accent'], .85)), .02, body)
    return skirt


def swing_cloth(r):
    """Open a coat or dress around walking legs and fold it up on a seat."""
    if r['skirt']:
        a = max(abs(r['legs'][s][0].rotation_euler.x) for s in (-1, 1))
        sit = min(1, max(0, (a - .9) / .5))
        r['skirt'].scale = 1, 1 + 1.1 * min(1, a / .8) * (1 - .6 * sit), 1 - .62 * sit


def make(spec):
    """spec: build a/b, height, skin, hair, hair_color, outfit, top, legs, shoes, accent, wear."""
    b = BUILD[spec['build']]
    c = {'shoes': '3A3A44', **spec}
    skin, top, trim, legs, shoe = mat(c['skin']), soft(c['top']), soft(shade(c['top'], .82)), soft(c['legs']), mat(c['shoes'])
    root = pivot(spec.get('name', 'Person'))
    body = pivot('Torso', (0, 0, 1.72), root)
    skirt = torso(body, b, c, spec['outfit'])
    pill('Neck', .46, .42, 1.40, 1.72, skin, body, .03)
    neck = pivot('Nod', (0, 0, 1.629), body)
    head = pivot('Head', (0, 0, .667), neck)
    W, D = faces.HEAD_W, faces.HEAD_D
    tube('Head surface', [(-.585, W * .52, D * .52, 0), (-.565, W * .72, D * .72, 0), (-.50, W * .90, D * .90, 0), (-.42, W * .985, D * .985, 0), (-.36, W, D, 0), (.30, W, D, 0),
                          (.42, W * .97, D * .97, 0), (.52, W * .88, D * .88, 0), (.59, W * .70, D * .70, 0), (.63, W * .40, D * .40, 0)], skin, head, faces.ROUND, 36)
    for s in (-1, 1):
        ball('Ear', (s * (W + .012), .05, -.06), (.15, .24, .29), skin, head)
    ball('Nose', (0, faces.plane(0) - .028, -.125), (.125, .13, .105), mat(shade(c['skin'], .93)), head)
    wear = spec.get('wear', ())
    hat = 'cap' in wear or 'beanie' in wear
    hair(head, spec['hair'], c['hair_color'], hat)
    arms, knees = {}, {}
    half = (b['chest'] + b['arm']) / 2 - .05
    bare = spec['outfit'] == 'apron'
    for s in (-1, 1):
        a = b['arm']
        arm = pivot('Upper arm', (s * half, 0, 1.315), body)
        pill('Sleeve', a, a * 1.08, -.90, .18, top, arm, .17, .72)
        elbow = pivot('Elbow', (0, 0, -.738), arm)
        pill('Forearm', a * .90, a * .96, -.58, .16, skin if bare else top, elbow, .13, .72)
        if not bare:
            pill('Cuff', a * .97, a * 1.03, -.60, -.46, trim, elbow, .04, .72)
        hand = pivot('Fist', (0, 0, -.738), elbow)
        pill('Hand', a * .84, a * .92, -.22, .20, skin, hand, .15, .74)
        ball('Thumb', (-s * a * .26, -a * .40, -.0), (.15, .20, .22), skin, hand)
        arms[s] = (arm, elbow, hand)
        g = b['leg']
        hip = pivot('Leg', (s * b['hip'], 0, 1.718), root)
        pill('Thigh', g * 1.04, g * 1.12, -.86, .10, legs, hip, .16, .68)
        knee = pivot('Knee', (0, 0, -.784), hip)
        pill('Calf', g * .96, g * 1.04, -.72, .14, legs, knee, .12, .68)
        ankle = pivot('Ankle', (0, 0, -.768), knee)
        tube('Shoe', [(-.10, .27, .45, -.10), (-.02, .275, .455, -.10), (.06, .27, .43, -.09), (.13, .245, .34, -.04), (.19, .215, .23, .06), (.22, .19, .20, .07)], shoe, ankle, .74)
        tube('Sole', [(-.168, .265, .445, -.10), (-.15, .285, .465, -.10), (-.10, .285, .465, -.10), (-.085, .27, .45, -.10)], 'F1EDE2', ankle, .74)
        knees[s] = (hip, knee, ankle)
    if skirt:                                        # slimmer legs under a coat or dress, so they stay inside
        for s in (-1, 1):
            knees[s][0].scale = .84, .84, 1
    r = dict(root=root, body=body, neck=neck, head=head, arms=arms, legs=knees, half=half, hip=b['hip'], spec=spec, skirt=skirt)
    faces.build(r, shade(c['hair_color'], .62) if spec['hair'] != 'bald' else '3A322E')
    gear(r, wear, c, b)
    root.scale = (HEIGHTS[spec['height']],) * 3
    return r


def gear(r, wear, c, b):
    head, body, accent, d = r['head'], r['body'], soft(c['accent']), b['depth'] / 2
    for item in wear:
        if item == 'glasses':
            for s in (-1, 1):
                x = .205 * s
                y = faces.plane(.205) - .05
                for dx, dz, w, h in ((0, .12, .31, .03), (0, -.12, .31, .03), (.14, 0, .03, .25), (-.14, 0, .03, .25)):
                    box('Glasses', (x + dx, y, .005 + dz), (w, .035, h), '23262B', .012, head)
                box('Temple', (s * (faces.HEAD_W + .01), -.24, .03), (.03, .60, .035), '23262B', .01, head)
            box('Bridge', (0, faces.plane(0) - .04, .03), (.11, .03, .03), '23262B', .01, head)
        elif item == 'cap':
            shell('Cap', accent, head, .10, lambda a: .30 if abs(a) < 1 else .24, top=.72)
            tube('Visor', [(.27, .46, .34, -.66), (.285, .50, .38, -.66), (.31, .50, .38, -.66), (.325, .46, .34, -.66)], soft(shade(c['accent'], .85)), head, .8)
        elif item == 'beanie':
            shell('Beanie', accent, head, .11, lambda a: .30, top=.80)
            shell('Beanie band', soft(shade(c['accent'], .8)), head, .15, lambda a: .28, top=.40, thick=.12).scale = (1, 1, 1)
            ball('Bobble', (0, 0, .93), (.28, .28, .28), soft(shade(c['accent'], 1.2)), head)
        elif item == 'backpack':
            pill('Backpack', .98, .50, .16, 1.34, accent, body, .16, .6, pos=(0, d + .24, 0))
            for s in (-1, 1):
                box('Strap', (s * .36, -d - .015, .98), (.13, .06, .86), accent, .02, body)
        elif item == 'scarf':
            tube('Scarf', [(1.40, .46, .42, 0), (1.46, .58, .52, 0), (1.60, .58, .52, 0), (1.66, .46, .42, 0)], accent, body, .8)
            box('Scarf tail', (.26, -d - .06, 1.12), (.24, .09, .62), accent, .03, body, r=(0, -5, 0))
        elif item == 'headphones':
            for s in (-1, 1):
                ball('Ear cup', (s * (faces.HEAD_W + .07), .04, -.04), (.18, .34, .38), accent, head)
            n = 14
            for k in range(n):
                a = pi * (k + .5) / n
                ball('Headband', (.70 * cos(a), .04, .06 + .76 * sin(a)), (.17, .14, .17), '23262B', head)
        elif item == 'bow':
            for s in (-1, 1):
                ball('Bow', (.36 + .14 * s, -.10, .74), (.28, .13, .22), accent, head)


# ------------------------------------------------------------------ townspeople
def _p(build, height, skin, hair, hair_color, outfit, top, legs, accent, *wear):
    return dict(build=build, height=height, skin=skin, hair=hair, hair_color=hair_color, outfit=outfit, top=top, legs=legs, accent=accent, wear=list(wear))


CROWD = {
    'student': _p('a', 'teen', 'C98A5E', 'curly', '241A18', 'hoodie', 'D9604C', '34455F', 'F4E6CC', 'backpack'),
    'clerk': _p('b', 'adult', 'E9B68E', 'bob', '5A3426', 'suit', '3C5A78', '2C3A50', 'E0B95A'),
    'runner': _p('b', 'adult', '7A4A32', 'ponytail', '1A1414', 'sweater', '3FA37C', '2A323E', 'F4F4F0'),
    'baker': _p('a', 'adult', 'F0C6A0', 'short', '8A5A34', 'apron', 'F2EADC', '4E5566', 'B5503C'),
    'elder': _p('a', 'adult', 'F1CDAE', 'buzz', 'D8D6D0', 'shirt', '7C9A8E', '6A625A', 'F0E4CC', 'glasses'),
    'artist': _p('b', 'teen', 'D69A70', 'bun', '7C3F2C', 'dress', 'D9A33C', '5A3F6A', 'F6EBD8'),
    'courier': _p('a', 'adult', '5F3A28', 'short', '141010', 'uniform', '4A6FA5', '2B3347', 'E3B23C', 'cap'),
    'winter': _p('b', 'adult', 'F4D2B4', 'long', 'B98A4E', 'coat', 'A9563F', '3E4450', 'E9DCC4', 'scarf'),
    'kid': _p('a', 'small', 'E2A87C', 'spiky', '3A2419', 'sweater', '5B8FC7', '41506A', 'F2C14E'),
    'kid2': _p('b', 'child', '9A6242', 'curly', '1E1412', 'dress', 'E58BA0', '6A4A66', 'FFF2E0', 'bow'),
    'gran': _p('b', 'adult', 'EBC1A0', 'bun', 'C9C5C0', 'coat', '6D7FA8', '55505A', 'EAD9C0', 'glasses'),
    'guard': _p('a', 'tall', 'A9714C', 'buzz', '1C1614', 'uniform', '37475F', '262E3C', 'D8A93A', 'cap'),
}
