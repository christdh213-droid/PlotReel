"""Lights that only touch the performers, so faces and clothes read in any place.

Film sets do this with bounce boards and flags; here it is light linking. Every frame the lights are
re-aimed from the camera: a soft key slightly above the lens on the sun or lamp side, and a rim from behind.
The key and fill cast no shadows (they stand in for large soft sources), so they never add a second shadow
on the ground. The mood of a scene sets their level and colour.
"""
from math import radians as rad, sin, cos
import bpy
from mathutils import Vector
from shapes import obj, rgb

# (colour, energy). Suns: energy is W/m2, like the daylight sun (3.6). Two lights only: every extra sampled light
# costs noise at preview sample counts, and the sky already works as fill.
RIGS = {
    'day':   dict(key=('FFF8F0', 1.0), rim=('FFF6E6', .9)),
    'night': dict(key=('FFF2E6', 1.05), rim=('AFC0FF', 1.25)),
    'hall':  dict(key=('FFF0DC', .65), rim=('FFE6C4', .7)),
}
# Direction from the subject to each light, relative to the camera: (degrees to the side, degrees up).
PLACE = {'key': (30, 22), 'rim': (158, 38)}


def setup(w, kind):
    w.troupe = bpy.data.collections.new('Performers')
    w.face_lights, w.light_rig = [], kind
    for role, (color, energy) in RIGS[kind].items():
        data = bpy.data.lights.new('Performer ' + role, 'SUN')
        data.energy, data.color, data.angle = energy, rgb(color), rad(20)
        data.use_shadow = role == 'rim'
        o = obj('Performer ' + role, data, (0, 0, 60))
        o.light_linking.receiver_collection = w.troupe
        w.face_lights.append((o, role, energy))
    spare_faces(w)


def spare_faces(w):
    """Hair does not shadow faces from the daylight or street lamps. Heads still cast their own shadow."""
    c = w.hair = bpy.data.collections.new('Hair, no face shadow')
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and not o.hide_render and not o.name.startswith('Performer'):
            o.light_linking.blocker_collection = c


def enlist(w, r):
    """Link a rig's meshes into the performers' light group. Cheap to repeat: only new parts are added."""
    parts = [o for o in r['root'].children_recursive if o.type in ('MESH', 'CURVE')]
    if r.get('enlisted') == len(parts):
        return
    r['enlisted'] = len(parts)
    c = w.troupe
    for o in parts:
        if o.name not in c.objects:
            c.objects.link(o)
        if o.name.partition('.')[0] in ('Lock', 'Crown') and o.name not in w.hair.objects:
            w.hair.objects.link(o)
            for link in w.hair.collection_objects:
                link.light_linking.link_state = 'EXCLUDE'


def aim(w, level, tint):
    for r in [*w.cast.values(), *w.residents]:
        enlist(w, r)
    view = w.cam.matrix_basis.to_quaternion() @ Vector((0, 0, 1))      # towards the camera
    flat = Vector((view.x, view.y, 0))
    flat = flat.normalized() if flat.length > .01 else Vector((0, -1, 0))
    right = Vector((-flat.y, flat.x, 0))                              # camera right
    lead = 1
    for o, role, energy in w.face_lights:
        side, up = PLACE[role]
        a = rad(side * lead)
        d = (flat * cos(a) + right * sin(a)) * cos(rad(up)) + Vector((0, 0, sin(rad(up))))
        o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()        # a sun shines along its local -Z
        o.data.energy = energy * level
        base = rgb(RIGS[w.light_rig][role][0])
        o.data.color = [a * (.45 + .55 * b) for a, b in zip(base, tint)]
