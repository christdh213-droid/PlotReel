"""Camera maths. An entry is {"at", "from", "to"}: from / to = [eye x, y, z, aim x, y, z, h], where h is the frame
height at the aim distance (lens = 36 * distance / h). Frames are vertical, 9:16, so they are only 0.56 h wide.
"""
from math import sin, cos, tan, radians, hypot, atan2


def _dir(heading):
    """Unit vector a camera looks along. heading 0 = north (+y), 90 = east (+x)."""
    a = radians(heading)
    return sin(a), cos(a)


def _entry(eye, aim, lens):
    d = hypot(hypot(aim[0] - eye[0], aim[1] - eye[1]), aim[2] - eye[2])
    return [round(v, 3) for v in (*eye, *aim)] + [round(36.0 * d / lens, 3)]


def _finish(e, kind, move, amount, eye, target, L, roll):
    ex, ey, ez = eye
    tx, ty, tz = target
    if move == 'push' or move == 'pull':
        f = amount if amount is not None else (.06 if kind in ('establishing', 'aerial', 'interior') else .1)
        f = f if move == 'push' else -f
        e2 = (ex + (tx - ex) * f, ey + (ty - ey) * f, ez + (tz - ez) * f)
        e['to'] = _entry(e2, target, L)
    if roll:
        e['roll'] = roll
    return e


def shoulder(subject, over, side=1, at=0.0, back=3.4, lens=34, height=4.6, aim=3.4, third=.30, inner=.42,
             head=1.0, move='static', amount=None):
    """Over-the-shoulder shot solved so that the near head frames the face instead of covering it.

    The eye slides sideways (side +1 = right of the line from `over` to `subject`) until the near head's inner
    edge sits at `inner` of the half frame; the subject is placed `third` of the half frame to the other side.
    People closer than about 4.5 u cannot be framed this way: stand them further apart for the shot.
    """
    dx, dy = subject[0] - over[0], subject[1] - over[1]
    gap = hypot(dx, dy)
    dx, dy = dx / gap, dy / gap
    sh = 1.0 if side >= 0 else -1.0
    rx, ry = dy * sh, -dx * sh
    half = .5625 * 18 / lens                        # tangent of half the horizontal field of view
    best = None
    for k in range(1, 161):
        s = k * .05
        near, far = atan2(s, back), atan2(s, back + gap)
        axis = far + atan2(third * half, 1)         # the view turns towards the near shoulder
        edge = tan(near - axis) - head / (hypot(s, back) * cos(near - axis))
        miss = abs(edge - inner * half)
        if best is None or miss < best[0]:
            best = (miss, s, axis)
    _, s, axis = best
    eye = (over[0] - dx * back + rx * s, over[1] - dy * back + ry * s, over[2] + height)
    d = hypot(s, back + gap)
    ux, uy = dx * cos(axis) - rx * sin(axis), dy * cos(axis) - ry * sin(axis)
    target = (eye[0] + ux * d, eye[1] + uy * d, subject[2] + aim)
    return _finish({'at': at, 'from': _entry(eye, target, lens)}, 'ots', move, amount, eye, target, lens, None)


def clash(entry, town):
    """Scenery problems for a camera entry in the town: eyes inside buildings, tree canopies,
    or hugging a trunk or lamp post. Returns a list of strings (empty = clear)."""
    issues = []
    trees = town.street_trees() + town.plaza_furniture()[2] + town.park_features()[1]
    posts = town.lamps() + town.plaza_furniture()[1]
    boxes = [town.footprint(h) for h in town.houses()]
    boxes += [town.civic_footprint(c) for c in town.CIVIC]
    for s in town.shops():
        y0, y1 = sorted((s['y'], s['y'] + s['side'] * 40))
        boxes.append((s['x'] - s['width'] / 2, y0, s['x'] + s['width'] / 2, y1))
    c = town.CITY_HALL
    boxes.append((c['x'] - c['width'] / 2, c['front'], c['x'] + c['width'] / 2, c['front'] + c['depth']))
    rings = [(*town.GAZEBO, 16.0, 'gazebo'), (town.FOUNTAIN[0], town.FOUNTAIN[1], town.FOUNTAIN[2] + 3, 'fountain')]
    lx, ly = town.PLAYGROUND
    boxes_named = [((lx - 24, ly - 19, lx + 24, ly + 19), 'playground')]
    for b in town.bus_stops():
        boxes_named.append(((b['x'] - 8, b['y'] - 4, b['x'] + 8, b['y'] + 4), 'bus shelter'))
    for key in ('from', 'to'):
        if key not in entry:
            continue
        x, y, z = entry[key][:3]
        for cx, cy, r, name in rings:
            if hypot(x - cx, y - cy) < r and z < 20:
                issues.append(f'{key} eye inside the {name}')
        for (x0, y0, x1, y1), name in boxes_named:
            if x0 <= x <= x1 and y0 <= y <= y1 and z < 14:
                issues.append(f'{key} eye inside the {name}')
        for t in trees:
            d = hypot(x - t['x'], y - t['y'])
            scale = t.get('h', 20) / 20
            if d < 2.5:
                issues.append(f'{key} eye hugs a tree trunk at ({t["x"]:.0f},{t["y"]:.0f})')
            elif d < 8.5 * scale and 6 * scale < z < 21 * scale:
                issues.append(f'{key} eye inside a tree canopy at ({t["x"]:.0f},{t["y"]:.0f})')
        ax, ay, az = entry[key][3:6]
        for t in trees:
            # Sightline: a trunk or canopy between the eye and the aim point.
            vx, vy = ax - x, ay - y
            n2 = vx * vx + vy * vy or 1
            k = max(0.0, min(1.0, ((t['x'] - x) * vx + (t['y'] - y) * vy) / n2))
            if k <= 0 or k >= .97:
                continue
            px, py, pz = x + vx * k, y + vy * k, z + (az - z) * k
            d = hypot(t['x'] - px, t['y'] - py)
            scale = t.get('h', 20) / 20
            if d < 1.6 and pz < 10 * scale:
                issues.append(f'{key} sightline hits a tree trunk at ({t["x"]:.0f},{t["y"]:.0f})')
            elif d < 7.5 * scale and 7 * scale < pz < 20 * scale and k < .5:
                issues.append(f'{key} sightline passes through a canopy at ({t["x"]:.0f},{t["y"]:.0f})')
        for L in posts:
            if hypot(x - L['x'], y - L['y']) < 2.0:
                issues.append(f'{key} eye hugs a lamp post at ({L["x"]:.0f},{L["y"]:.0f})')
        for x0, y0, x1, y1 in boxes:
            if x0 <= x <= x1 and y0 <= y <= y1 and z < 40:
                issues.append(f'{key} eye inside a building footprint ({x0:.0f},{y0:.0f})-({x1:.0f},{y1:.0f}) at z {z:.0f}')
    return issues
