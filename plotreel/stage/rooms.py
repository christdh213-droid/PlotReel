"""Interiors from place files (plotreel/places/*.json). Only the rooms a story uses are built, far apart from each other.

A wall between the camera and the room is hidden from the camera only, so any shot can use a longer lens while the
light stays the same.
"""
from shapes import box, light, mat, pivot
import furniture as F
from town import surface

SPREAD = 400.0                                   # distance between rooms; the director uses the same number
TURN = {'back': 0, 'left': 90, 'right': -90, 'front': 180}


def build(places, signs):
    """places: {key: spec with its 'index'}. signs: {name: text} from the story.
    Returns walls, lights [(room, object, kind, energy)] and window glass {room: material}."""
    walls, lamps, panes = [], [], {}
    for key, s in places.items():
        p = pivot('Room ' + key, (s['index'] * SPREAD, 0, 0))
        hx, hy, h = s['size'][0] / 2, s['size'][1] / 2, s['size'][2]
        glass = panes[key] = mat('CFE4F8', 1.2).copy()
        wall, trim, f = s['wall'], s.get('trim', 'F4EFE2'), s['floor']
        floor = surface(f'Floor {key}', f['color'], f['kind'], f.get('scale', 3), f.get('alt', f['color']), f['line'], .5, mortar_size=.02)
        box('Floor', (0, 0, -.25), (2 * hx, 2 * hy, .5), floor, 0, p)
        sets = {'back': (1, 1, hy, []), 'front': (1, -1, hy, []), 'left': (0, -1, hx, []), 'right': (0, 1, hx, []), 'top': (2, 1, h, [])}
        sets['top'][3].append(box('Ceiling', (0, 0, h + .25), (2 * hx + 2, 2 * hy + 2, .5), s.get('ceiling', 'F3EEE2'), 0, p))
        for side, (axis, sg, plane, parts) in sets.items():
            if axis == 2:
                continue
            q = pivot('Wall ' + side, (0, sg * hy, 0) if axis else (sg * hx, 0, 0), p, rot=(0, 0, TURN[side]))
            length = 2 * hx if axis else 2 * hy
            parts.append(box('Wall', (0, .4, h / 2), (length + (0 if axis else 1.6), .8, h), wall, 0, q))
            if s.get('dado'):
                parts += [box('Dado', (0, -.06, 2.2), (length, .12, 4.4), s['dado'], 0, q), box('Dado rail', (0, -.12, 4.5), (length, .24, .24), trim, .03, q)]
            else:
                parts.append(box('Skirting', (0, -.08, .4), (length, .16, .8), trim, 0, q))
            for item in s['items']:
                if item.get('on') == side:
                    o = pivot(item['is'], (item['at'][0], 0, item['at'][1]), q)
                    make(item, o, signs, s, glass)
                    parts += [c for c in o.children_recursive if c.type != 'EMPTY']
        for item in s['items']:
            if 'on' not in item:
                x, y, *z = item['at']
                o = pivot(item['is'], (x, y, z[0] if z else 0), p, rot=(0, 0, item.get('yaw', 0)))
                make(item, o, signs, s, glass)
                if z and z[0] > h - 5:
                    sets['top'][3].extend(c for c in o.children_recursive if c.type != 'EMPTY')
        for axis, sg, plane, parts in sets.values():
            walls.append((parts, axis, sg, sg * plane + p.location[axis]))
        k = s.get('light', {})
        ax, ay = s['at'][:2]
        lamps += [(key, light('Room wash', (0, 0, h - .6), k.get('color', 'FFF8EC'), 5.6 * hx * hy * k.get('wash', 1), min(hx, hy) * 1.5, (0, 0, 0), p), 'wash'),
                  (key, light('Room key', (ax - 7, ay - 8, h - 1.5), 'FFF2DC', 1250 * k.get('key', 1), 7, (ax, ay, 3.5), p), 'key'),
                  (key, light('Window light', (-hx + 3, ay, 9), 'E6F1FF', 1000 * k.get('window', 1), 10, (ax, ay, 3), p), 'window')]
        lamps += [(key, o, 'lamp') for o in p.children_recursive if o.type == 'LIGHT' and o.name.startswith('Lamp light')]
    return walls, [(k, o, kind, o.data.energy) for k, o, kind in lamps], panes


def make(item, p, signs, spec, glass):
    opts = {k: v for k, v in item.items() if k not in ('is', 'at', 'on', 'yaw')}
    if 'sign' in opts:                           # a story can write on named signs: "signs": {"board": "EXAM TODAY"}
        opts['sign'] = signs.get(opts['sign'], spec.get('signs', {}).get(opts['sign'], ''))
    if item['is'] == 'window':
        opts['glass'] = glass
    getattr(F, item['is'])(p, **opts)
