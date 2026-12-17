"""The film set inside Blender: builds places, people and things once, then poses any frame of any shot.

Nothing here knows a story. A shot is a dictionary from the director: actors, extras, props, camera, mood, effects.
Every frame is a pure function of (shot, frame number), so frames can be rendered in any order and on several copies.
"""
from math import sin, pi, exp, radians as rad, cos
import bpy
from mathutils import Vector
import shapes
from shapes import obj, rgb, pivot, light
import acting, faces, people, relight, rooms, things, town
from clockwork import sample, glide
from kinetics import mat as matrix, spacing, place_hand, protected_reach

AWAY = -400.0                                    # where people and things wait while a shot does not use them
# Light of a scene. rooms: wash, key, window and lamp levels, their colour, window glass; town: sun and sky.
MOODS = {
    'day':     dict(wash=1.0, key=1.0, window=1.0, lamp=.5, tint='FFFFFF', warm='FFFFFF', glass=('CFE4F8', 1.2), face=1.15, ambient=('FFF4DC', .42), sun=(3.6, 'FFF2DD', (32, 0, -15)), sky=('D6E8F8', '2F7EDB', .80)),
    'evening': dict(wash=.52, key=.80, window=1.5, lamp=1.3, tint='FFDDBC', warm='FFE2C2', glass=('FFB066', 1.3), face=1.0, ambient=('FFE0C4', .28), sun=(3.0, 'FFB070', (66, 0, -50)), sky=('FFC48A', '6C6FB4', .55)),
    'night':   dict(wash=.36, key=1.05, window=.7, lamp=3.0, tint='8FA6F0', warm='FFD9A8', glass=('22376A', .9), face=.95, ambient=('8296D0', .30), sun=(1.0, 'A9B4FF', (40, 0, 200)), sky=('5A5F92', '1A2148', 1.15)),
    'dark':    dict(wash=.26, key=1.15, window=.7, lamp=4.5, tint='8FA6EE', warm='E6D6C4', glass=('20335E', .8), face=1.15, ambient=('7C92CC', .40), sun=(.7, '93A4F0', (40, 0, 200)), sky=('343A6A', '10163A', .9)),
    'alarm':   dict(wash=.34, key=.95, window=.3, lamp=.8, tint='FF6A55', warm='FFB09A', glass=('1B2A4E', .7), face=.85, ambient=('D08A88', .26), sun=(.9, 'FF8A78', (40, 0, 200)), sky=('6A4258', '201A3C', .95)),
}


class World:
    def __init__(self, plan):
        """plan: set ('rooms', 'town-day' or 'town-night'), places, signs, cast, things, width, fps, samples."""
        shapes.reset()
        self.plan, self.scene = plan, bpy.context.scene
        self.kind = plan['set']
        self.cast, self.residents, self.pool, self.walls, self.lamps, self.panes, self.sun = {}, [], {}, [], [], {}, None
        self.cam = self.scene.camera = obj('Camera', bpy.data.cameras.new('Camera'), (0, 0, 0))
        self.cam.data.sensor_fit, self.cam.data.sensor_height = 'VERTICAL', 36
        self.cam.data.clip_end = 6000
        picture(self.scene, plan, self.kind)
        self.sky = heavens(self.scene, self.kind)
        if self.kind == 'rooms':
            self.walls, self.lamps, self.panes = rooms.build(plan['places'], plan.get('signs', {}))
        else:
            self.sun = town.build(self.kind == 'town-night', plan.get('signs', {}))
        relight.setup(self, {'rooms': 'hall', 'town-day': 'day', 'town-night': 'night'}[self.kind])
        for name, spec in plan['cast'].items():
            self.cast[name] = people.make(dict(spec, name=name))
        self.things = things.build(plan.get('things', {}), plan['looks'])
        self.job = None

    # -------------------------------------------------------------- one frame
    def pose(self, i):
        job, stage = self.job, self.job['stage']
        n = max(1, job['count'] - 1)
        u, t = i / n, i / job['fps']
        self.mood(stage, u, t)
        for th in self.things.values():
            th['root'].location.z = AWAY
        for name, p in stage['props'].items():
            if 'held' not in p:
                self.prop(name, p, u, t)
        self.people(stage, i, u, t)
        for name, p in stage['props'].items():
            if 'held' in p:
                self.prop(name, p, u, t)
        self.camera(stage, u, t)

    def people(self, stage, i, u, t):
        directed, tasks, active = [], [], []

        def play(r, spec, phase, name):
            a, b = spec.get('visible', [0, 1])
            if not a <= u <= b:
                return
            tasks.extend(acting.pose(self, r, spec, u, t, phase, name))
            people.swing_cloth(r)
            size = people.HEIGHTS[r['spec']['height']]
            f = min(1, max(0, (u - a) * self.span() / .12) if a > 0 else 1, max(0, (b - u) * self.span() / .12) if b < 1 else 1)
            r['root'].scale = (size * max(.02, f), size * max(.02, f), size * (1.12 - .12 * f))     # people who vanish or appear do it in three frames
            directed.append(r)
        for k, (name, r) in enumerate(self.cast.items()):
            r['root'].location.z = AWAY
            if name in stage['actors']:
                r['root'].scale = (people.HEIGHTS[r['spec']['height']],) * 3
                play(r, stage['actors'][name], 1.1 + .7 * k, name)
                active.append((r, True))
        active = [(r, m) for r, m in active if r in directed]
        spacing(active)
        for r in self.pool.values():
            r['root'].location.z = AWAY
        self.residents = []
        for k, e in enumerate(stage.get('extras', [])):
            key = k, e['style']
            if key not in self.pool:
                self.pool[key] = people.make(dict(people.CROWD[e['style']], name=f'extra{k}'))
            r = self.pool[key]
            play(r, e, 1.13 * k + .93, k)
            self.residents.append(r)
        for r in directed:
            acting.direct(self, r, self.target)
        for r, s, a, alpha in tasks:
            key = a['target']
            to = self.target(key) + Vector(a.get('offset', (0, 0, 0)))
            partner = self.cast.get(key.partition('.')[0]) if isinstance(key, str) else None
            others = [x for x, _ in active]
            f = max(0, min(1, alpha))
            if partner is not None and partner is not r:
                protected_reach(r, s, to, f, others, a.get('pole'), partner)
            else:
                place_hand(r, s, to, f, others, a.get('pole'))

    def span(self):
        return max(1, self.job['count'] - 1) / self.job['fps']

    def target(self, key):
        """World position of a point, "name", "name.handR", "name.chest" or a thing."""
        if not isinstance(key, str):
            return Vector(key)
        name, _, part = key.partition('.')
        if name in self.cast:
            return point(self.cast[name], part or 'head')
        return matrix(self.things[name]['root']).translation

    def prop(self, name, p, u, t):
        th = self.things[name]
        o = th['root']
        for body, holder in th['versions'].items():
            now = sample_step(p.get('text', next(iter(th['versions']))), u)
            for c in holder.children_recursive:
                if c.type != 'EMPTY':
                    c.hide_render = body != now
        a, b = p.get('visible', [0, 1])
        if not a <= u <= b:
            return
        size = sample(p.get('size', 1), u)
        wide = p.get('wide', 1)
        o.scale = size * wide, size * wide, size
        angles = sample(p.get('angles', [0, 0, 0]), u)
        if 'held' in p:
            who, part = p['held'].split('.')
            r = self.cast[who]
            if r['root'].location.z <= AWAY / 2:
                return
            at = point(r, part)
            yaw = r['root'].rotation_euler.z + r['body'].rotation_euler.z
            x, y, z = sample(p.get('offset', [0, 0, 0]), u)
            o.location = at + Vector((cos(yaw) * x - sin(yaw) * y, sin(yaw) * x + cos(yaw) * y, z))
            o.rotation_euler = (rad(angles[0]), rad(angles[1]), yaw + rad(angles[2]))
        else:
            o.location = sample(p['pos'], u)
            o.rotation_euler = [rad(v) for v in angles]
            if p.get('float'):
                o.location.z += .10 * sin(2.2 * t)
                o.rotation_euler.z += .16 * sin(.9 * t)

    # -------------------------------------------------------------- light
    def mood(self, stage, u, t):
        m = MOODS[stage.get('light', 'day')]
        level = 1.0
        for e in stage.get('effects', []):
            sec = (u - e['at']) * self.span()
            if sec < 0:
                continue
            if e['is'] == 'lights_out':
                level *= max(.10, 1 - sec / .10)
            elif e['is'] == 'flicker' and sec < 1.3:
                level *= .30 if sin(sec * 31) + sin(sec * 47 + 1) > .5 else 1.05
            elif e['is'] == 'flash' and sec < .5:
                level *= 1 + 3.2 * exp(-sec * 9)
        pulse = .65 + .35 * sin(t * 5.2) if stage.get('light') == 'alarm' else 1
        tint = rgb(m['tint'])
        for key, o, kind, base in self.lamps:
            o.data.energy = base * m[kind] * level * (pulse if kind != 'lamp' else 1)
            if kind != 'lamp':
                o.data.color = rgb(m['warm']) if kind == 'key' else tint
        for key, g in self.panes.items():
            c, power = m['glass']
            sh = g.node_tree.nodes['Principled BSDF']
            sh.inputs['Base Color'].default_value = sh.inputs['Emission Color'].default_value = (*rgb(c), 1)
            sh.inputs['Emission Strength'].default_value = power
        if self.kind == 'rooms':
            c, power = m['ambient']
            self.sky.inputs[0].default_value, self.sky.inputs[1].default_value = (*rgb(c), 1), power * (.35 + .65 * min(1, level))
        else:
            power, color, angles = m['sun']
            self.sun.data.energy, self.sun.data.color = power * level, rgb(color)
            self.sun.rotation_euler = [rad(a) for a in angles]
            low, high, strength = m['sky']
            ramp, bg, seen = self.sky
            ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (*rgb(low), 1), (*rgb(high), 1)
            bg.inputs[1].default_value = strength * min(1.5, level)
        self.face = m['face'] * min(1.6, max(.35, level))
        self.tint = rgb(m['warm'])

    # -------------------------------------------------------------- camera
    def camera(self, stage, u, t):
        cams = stage['camera']
        k = max(n for n, c in enumerate(cams) if c['at'] <= u + 1e-9)
        c = cams[k]
        end = cams[k + 1]['at'] if k + 1 < len(cams) else 1
        f = min(1, max(0, (u - c['at']) / max(1e-5, end - c['at'])))
        f = .42 * f + .58 * f * f * (3 - 2 * f)
        a = c['from']
        b = c.get('to', a)
        v = [x + (y - x) * f for x, y in zip(a, b)]
        eye, aim = Vector(v[:3]), Vector(v[3:6])
        for e in stage.get('effects', []):
            sec = (u - e['at']) * self.span()
            if e['is'] == 'shake' and 0 <= sec < 1.2:
                k2 = .012 * v[6] * exp(-sec * 3.2)
                eye += Vector((k2 * sin(sec * 61), 0, k2 * sin(sec * 73 + 1)))
                aim += Vector((k2 * .6 * sin(sec * 61), 0, k2 * .6 * sin(sec * 73 + 1)))
        d = aim - eye
        self.cam.location = eye
        self.cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        self.cam.data.lens = 36 * d.length / v[6]
        for parts, axis, side, plane in self.walls:
            seen = (eye[axis] - plane) * side <= -.15
            for o in parts:
                o.visible_camera = seen
        relight.aim(self, self.face, self.tint)


def sample_step(v, u):
    """The value that holds at u: "text" or [[time, text], ...]."""
    if not isinstance(v, list):
        return v
    return [x for at, x in v if at <= u + 1e-9][-1]


def point(r, part):
    root = r['root']
    if part == 'head':
        node, v = r['head'], Vector((0, -.5, 0))
    elif part == 'chest':
        node, v = r['body'], Vector((0, -.4, .9))
    else:
        s = 1 if part.endswith('R') else -1
        node, v = r['arms'][s][2 if part.startswith('hand') else 0], Vector()
    while node:
        v = matrix(node) @ v
        node = node.parent
    return v


# ------------------------------------------------------------------ picture settings
def picture(scene, plan, kind):
    """EEVEE, and a light grade: haze with distance, a little contrast, bloom on bright things."""
    r = scene.render
    r.engine = 'BLENDER_EEVEE'
    r.resolution_x, r.resolution_y, r.resolution_percentage = plan['width'], plan['height'], 100
    r.fps, r.use_persistent_data = plan['fps'], True
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.compression = 'PNG', 'RGB', 1
    e = scene.eevee
    e.taa_render_samples, e.use_raytracing, e.use_shadows = plan['samples'], False, True
    scene.view_settings.view_transform, scene.view_settings.look = 'Standard', 'None'
    scene.world = bpy.data.worlds.new('World')
    scene.world.use_nodes = True
    scene.view_layers[0].use_pass_mist = True
    inside, night = kind == 'rooms', kind == 'town-night'
    mist = scene.world.mist_settings
    mist.start, mist.depth, mist.falloff = (40, 400, 'LINEAR') if inside else (140, 2600, 'QUADRATIC')
    t = bpy.data.node_groups.new('Finish', 'CompositorNodeTree')
    scene.compositing_node_group = t
    t.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    new, link = t.nodes.new, t.links.new
    src, haze, fac, gamma, sat, glare, out = new('CompositorNodeRLayers'), new('ShaderNodeMix'), new('ShaderNodeMath'), new('ShaderNodeGamma'), new('CompositorNodeHueSat'), new('CompositorNodeGlare'), new('NodeGroupOutput')
    haze.data_type = 'RGBA'
    haze.inputs[7].default_value = (*rgb('3A3548' if night else 'F2E2C8' if inside else 'C9DDF2'), 1)
    fac.operation, fac.inputs[1].default_value = 'MULTIPLY', .04 if inside else .55 if night else .62
    gamma.inputs['Gamma'].default_value = 1.10 if inside else 1.22
    sat.inputs['Saturation'].default_value = 1.0 if inside else 1.08
    glare.inputs['Type'].default_value = 'Bloom'
    glare.inputs['Threshold'].default_value, glare.inputs['Strength'].default_value, glare.inputs['Size'].default_value = (.9 if night else 1.1), (.35 if night else .2), .5
    link(src.outputs['Mist'], fac.inputs[0])
    link(fac.outputs[0], haze.inputs[0])
    link(src.outputs['Image'], haze.inputs[6])
    link(haze.outputs[2], gamma.inputs['Color'])
    link(gamma.outputs[0], sat.inputs['Image'])
    link(sat.outputs[0], glare.inputs[0])
    link(glare.outputs[0], out.inputs[0])


def heavens(scene, kind):
    """World light. Rooms get one ambient colour; the town gets a gradient sky and a paler copy that lights it."""
    nt = scene.world.node_tree
    bg = nt.nodes['Background']
    if kind == 'rooms':
        return bg
    new, link = nt.nodes.new, nt.links.new
    coord, sep, ramp, seen, tint, path, mix = (new(n) for n in ('ShaderNodeTexCoord', 'ShaderNodeSeparateXYZ', 'ShaderNodeValToRGB', 'ShaderNodeBackground', 'ShaderNodeMix', 'ShaderNodeLightPath', 'ShaderNodeMixShader'))
    link(coord.outputs['Generated'], sep.inputs[0])
    link(sep.outputs['Z'], ramp.inputs['Fac'])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0, .45
    link(ramp.outputs['Color'], seen.inputs[0])
    tint.data_type = 'RGBA'
    tint.inputs[0].default_value = .15 if kind == 'town-night' else .55
    tint.inputs[7].default_value = (*rgb('8E90B8' if kind == 'town-night' else 'E9EDF2'), 1)
    link(ramp.outputs['Color'], tint.inputs[6])
    link(tint.outputs[2], bg.inputs[0])
    link(path.outputs['Is Camera Ray'], mix.inputs[0])
    link(bg.outputs[0], mix.inputs[1])
    link(seen.outputs[0], mix.inputs[2])
    link(mix.outputs[0], next(n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputWorld').inputs['Surface'])
    return ramp, bg, seen
