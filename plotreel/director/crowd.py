"""Deterministic background crowds for the town. Pure Python: no bpy.

populate() places extras for one shot: walkers on the pavement
lanes, chatting pairs or trios, bench sitters and single standers, spread through
the camera's view.

Conventions follow stage/townplan.py: units u, +x east, +y north, z up, and a
character with yaw t (degrees) faces (sin t, -cos t). Cameras follow
stage/world.py: inside a cut the rig moves from->to with f = .42k + .58*smooth(k),
the eye orbits the aim by f*arc degrees, h is the frame height at the aim distance
and the frame is 9:16 portrait. Normalized frame coordinates run -1..1 from left to
right (sx) and from bottom to top (sy); depth is measured along the view axis.
"""
import math
import random
import sys
from pathlib import Path
from .vocabulary import CROWD

import townplan as town
from clockwork import sample as _ease_track, glide as _line_track, world_time as _world_time
_townplan = town           # populate()/check() take a town= flag that shadows the name

# Hard rules
MIN_GAP = 2.8            # centre to centre, any two bodies (ground plane)
GROUP_GAP = 3.0          # members of one pair or trio
PATH_CLEAR = 3.5         # extras from any point of a principal's path
EYE_CLEAR = 7.0          # nobody this close to the camera eye
OCCLUSION = .15          # largest share of a principal's frame box an extra in front may cover
# Spawning and distribution
VISIBLE_SHARE = .4       # extras must be in frame for this share of the shot
FRAME_MARGIN = .1        # inset of the frame (fraction of the half extent) for "in frame"
SAMPLES = 33             # shot samples (>= 24); gaps also use closest approach between samples
BANDS = (('near', 8.0, 22.0), ('mid', 22.0, 60.0), ('far', 60.0, 250.0))
MAX_DEPTH = BANDS[-1][2]
# Bodies
BODY_W = 2.4             # a person with arms, at scale 1
BODY_H = 5.1
CHEST = .62              # share of the standing height used as the "is this person in frame" point
SIT_LOWER = 1.36         # stage/acting.py lowers a sitting root by this * scale
FLOOR_Z = 0.0            # pavement / plaza height used for standing extras
ASPECT = 9 / 16
NEAR = .1
KID = (.82, .95)
ADULT = (1.12, 1.25)
WALK_SPEED = (2.6, 3.6)  # u/s per unit of scale
PAIR_GAP = 3.4
LANE_HEADWAY = 6.0       # populate: same-lane walkers keep this far apart (no lockstep queues)
LANE_CAP = 2             # populate: at most this many walkers per lane in one shot
HIDDEN = .5              # populate: an extra behind a principal may be covered at most this much
STYLES = CROWD
MIX = {'walk': .5, 'pair': .25, 'sit': .15, 'stand': .1}
PRINCIPAL_SCALE = {}
EXTRA_SCALE = .9         # default size
PLACE_RADIUS = 150.0     # a PLACES key restricts spawns to centre +- this
STATIC_PAD = 1.0         # standing people keep this far from obstacle rectangles
KERB_PAD = .8            # and from the road edge
REF_TIMES = (.2, .5, .8)


# ---------------------------------------------------------------- time and tracks

def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _numeric_keys(track):
    """Unresolved cue times ('word:x', 'fx:y') become evenly spaced between known keys."""
    if not isinstance(track, list) or not track or not isinstance(track[0], list):
        return track
    times = [float(k[0]) if _is_num(k[0]) else None for k in track]
    if None not in times:
        return track
    i, n = 0, len(times)
    while i < n:
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < n and times[j] is None:
            j += 1
        lo = times[i - 1] if i else 0.0
        hi = times[j] if j < n else 1.0
        for m in range(i, j):
            times[m] = lo + (hi - lo) * (m - i + 1) / (j - i + 1)
        i = j
    return [[t, k[1]] for t, k in zip(times, track)]


def position(spec, u):
    """World position of an actor or extra spec at local time u (glide = linear)."""
    v = _numeric_keys(spec['pos'])
    p = (_line_track if spec.get('glide') else _ease_track)(v, u)
    return float(p[0]), float(p[1]), float(p[2])


def _local(stage, spec, u):
    if spec.get('free') or not stage or not stage.get('time'):
        return u
    if not all(_is_num(x) for row in stage['time'] for x in row):
        return u
    return _world_time(stage, u)


def _shown(spec, u):
    a, b = spec.get('visible', [0, 1])
    return a <= u <= b


def _times(n=SAMPLES):
    n = max(2, int(n))
    return [k / (n - 1) for k in range(n)]


# ---------------------------------------------------------------- camera

class _View:
    __slots__ = ('ex', 'ey', 'ez', 'rx', 'ry', 'rz', 'ux', 'uy', 'uz', 'fx', 'fy', 'fz', 'th', 'tw', 'hx', 'hy')


def _basis(ex, ey, ez, ax, ay, az, h, roll):
    v = _View()
    fx, fy, fz = ax - ex, ay - ey, az - ez
    dist = math.sqrt(fx * fx + fy * fy + fz * fz) or 1e-9
    fx, fy, fz = fx / dist, fy / dist, fz / dist
    rx, ry, rz = fy, -fx, 0.0                 # forward x world up
    n = math.hypot(rx, ry)
    if n < 1e-9:
        rx, ry, n = 1.0, 0.0, 1.0
    rx, ry = rx / n, ry / n
    ux, uy, uz = ry * fz - rz * fy, rz * fx - rx * fz, rx * fy - ry * fx
    v.hx, v.hy = rx, ry                       # horizontal right, for body billboards
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        rx, ry, rz, ux, uy, uz = (rx * c + ux * s, ry * c + uy * s, rz * c + uz * s,
                                  -rx * s + ux * c, -ry * s + uy * c, -rz * s + uz * c)
    v.ex, v.ey, v.ez = ex, ey, ez
    v.rx, v.ry, v.rz = rx, ry, rz
    v.ux, v.uy, v.uz = ux, uy, uz
    v.fx, v.fy, v.fz = fx, fy, fz
    v.th = h / (2 * dist)
    v.tw = v.th * ASPECT
    return v


def _rig(seg, k):
    """One cut at progress k (0..1) through it, moved as stage/world.py moves it."""
    k = min(1.0, max(0.0, k))
    f = .42 * k + .58 * k * k * (3 - 2 * k)
    a = seg['from']
    b = seg.get('to', a)
    raw = [p + (q - p) * f for p, q in zip(a, b)]
    h = 5.0 / seg['avatar_fraction'] if seg.get('avatar_fraction') else raw[6]
    ex, ey, ez, ax, ay, az = raw[:6]
    arc = math.radians(f * seg.get('arc', 0))
    if arc:
        dx, dy = ex - ax, ey - ay
        c, s = math.cos(arc), math.sin(arc)
        ex, ey = ax + c * dx - s * dy, ay + s * dx + c * dy
    r0, r1 = seg.get('roll', [0, 0])
    return _basis(ex, ey, ez, ax, ay, az, h, math.radians(r0 + (r1 - r0) * f))


def _cuts(camera):
    ats = _numeric_keys([[c.get('at', 0), i] for i, c in enumerate(camera)])
    return [float(t) for t, _ in ats]


def camera_at(camera, u, _ats=None):
    """View of a stage camera list at shot fraction u, honouring cuts."""
    ats = _ats or _cuts(camera)
    k = 0
    for i, a in enumerate(ats):
        if a <= u:
            k = i
    end = ats[k + 1] if k + 1 < len(ats) else 1.0
    return _rig(camera[k], (u - ats[k]) / max(1e-5, end - ats[k]))


def _project(v, x, y, z):
    dx, dy, dz = x - v.ex, y - v.ey, z - v.ez
    d = dx * v.fx + dy * v.fy + dz * v.fz
    if d <= 1e-6:
        return math.inf, math.inf, d
    return ((dx * v.rx + dy * v.ry + dz * v.rz) / (d * v.tw),
            (dx * v.ux + dy * v.uy + dz * v.uz) / (d * v.th), d)


def _box(v, x, y, z0, z1, w):
    hw = w / 2
    pts = [_project(v, x + sx * hw * v.hx, y + sx * hw * v.hy, z) for sx in (-1, 1) for z in (z0, z1)]
    if any(p[2] <= NEAR for p in pts):
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    _, _, depth = _project(v, x, y, (z0 + z1) / 2)
    return min(xs), min(ys), max(xs), max(ys), depth


def _overlap(front, back):
    """Share of back's in-frame box that front's box covers."""
    bx0, by0, bx1, by1 = max(-1, back[0]), max(-1, back[1]), min(1, back[2]), min(1, back[3])
    area = (bx1 - bx0) * (by1 - by0)
    if bx1 <= bx0 or by1 <= by0 or area <= 0:
        return 0.0
    ix = min(bx1, front[2]) - max(bx0, front[0])
    iy = min(by1, front[3]) - max(by0, front[1])
    return 0.0 if ix <= 0 or iy <= 0 else ix * iy / area


# ---------------------------------------------------------------- the town

_GRID = None
_CELL = 16.0


def _keepouts():
    """Keep-outs townplan.obstacles() does not list: bus shelters, pond, gazebo, playground, park trees."""
    rects = [(b['x'] - 7, b['y'] - 3.5, b['x'] + 7, b['y'] + 3.5) for b in town.bus_stops()]
    circles = [(town.POND[0], town.POND[1], town.POND[2] + 3), (town.GAZEBO[0], town.GAZEBO[1], 16.0),
               (town.PLAYGROUND[0], town.PLAYGROUND[1], 30.0)]
    circles += [(t['x'], t['y'], 4.0) for t in town.park_features()[1]]
    return rects, circles


def _grid():
    global _GRID
    if _GRID is None:
        extra, circles = _keepouts()
        rects = [tuple(float(c) for c in r) for r in town.obstacles()] + extra
        cells = {}
        for i, (x0, y0, x1, y1) in enumerate(rects):
            for cx in range(math.floor(x0 / _CELL), math.floor(x1 / _CELL) + 1):
                for cy in range(math.floor(y0 / _CELL), math.floor(y1 / _CELL) + 1):
                    cells.setdefault((cx, cy), []).append(i)
        _GRID = rects, cells, circles
    return _GRID


def blocked(x, y, pad=0.0):
    """Inside a townplan obstacle rectangle (grown by pad) or one of the extra keep-outs."""
    rects, cells, circles = _grid()
    seen = set()
    for cx in range(math.floor((x - pad) / _CELL), math.floor((x + pad) / _CELL) + 1):
        for cy in range(math.floor((y - pad) / _CELL), math.floor((y + pad) / _CELL) + 1):
            for i in cells.get((cx, cy), ()):
                if i in seen:
                    continue
                seen.add(i)
                x0, y0, x1, y1 = rects[i]
                if x0 - pad <= x <= x1 + pad and y0 - pad <= y <= y1 + pad:
                    return True
    px0, py0, px1, py1 = town.DISTRICTS['park']
    if px0 - 60 <= x <= px1 + 60 and py0 - 60 <= y <= py1 + 60:
        for cx, cy, r in circles:
            if math.hypot(x - cx, y - cy) < r + pad:
                return True
    return False


def on_road(x, y, pad=0.0):
    """On a carriageway (kerb to kerb, grown by pad)."""
    half = town.ROAD / 2 + pad
    for _, axis, off, s, e in town.STREETS:
        along, lat = (x, y - off) if axis == 'x' else (y, x - off)
        if s - pad <= along <= e + pad and abs(lat) < half:
            return True
    return False


def pavement_at(x, y):
    """(street name, axis, offset, side, |lateral|) of the pavement under (x, y), or None."""
    for name, axis, off, s, e in town.STREETS:
        along, lat = (x, y - off) if axis == 'x' else (y, x - off)
        if s - town.HALF <= along <= e + town.HALF and town.ROAD / 2 <= abs(lat) <= town.HALF:
            return name, axis, off, 1 if lat > 0 else -1, abs(lat)
    return None


def zone(x, y):
    """'pavement', 'plaza', 'park' or None (roads, buildings, lawns)."""
    if on_road(x, y):
        return None
    x0, y0, x1, y1 = town.PLAZA
    if x0 <= x <= x1 and y0 <= y <= y1:
        return 'plaza'
    x0, y0, x1, y1 = town.DISTRICTS['park']
    if x0 <= x <= x1 and y0 <= y <= y1:
        return 'park'
    return 'pavement' if pavement_at(x, y) else None


def sit_z(seat_top, style, scale, girls=None):
    """Height to store for a seated extra so that the rig rests on the seat."""
    return seat_top


def _area_rect(area):
    if area is None:
        return None
    if isinstance(area, str):
        if area in town.PLACES:
            cx, cy = town.PLACES[area]['center']
            return cx - PLACE_RADIUS, cy - PLACE_RADIUS, cx + PLACE_RADIUS, cy + PLACE_RADIUS
        if area in town.DISTRICTS:
            x0, y0, x1, y1 = town.DISTRICTS[area]
            g = town.HALF                     # include the pavements around the block
            return x0 - g, y0 - g, x1 + g, y1 + g
        raise ValueError('Unknown crowd area ' + area)
    x0, y0, x1, y1 = (float(v) for v in area)
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


_LANES = None


def _lanes():
    """townplan.lanes() with a one-way direction each (keep right) and along-axis bounds."""
    global _LANES
    if _LANES is None:
        streets = {s[0]: s for s in town.STREETS}
        py = (town.PLAZA[1] + town.PLAZA[3]) / 2
        out = []
        for i, L in enumerate(town.lanes()):
            (ax, ay), (bx, by) = L['a'], L['b']
            horiz = abs(by - ay) < abs(bx - ax)
            lat = ay if horiz else ax
            if L['side'] == 0:
                sign = (1 if lat < py else -1) if horiz else (1 if lat > 0 else -1)
            else:
                off = streets[L['street']][2]
                centre = off + L['side'] * (town.ROAD / 2 + town.WALK / 2)
                sign = (1 if lat < centre else -1) if horiz else (1 if lat > centre else -1)
            lo, hi = (min(ax, bx), max(ax, bx)) if horiz else (min(ay, by), max(ay, by))
            if L['side'] == 0:
                jitter = 1.2
            else:
                spacing = 4.5 if L['street'] == 'Main Street' else 5.5
                jitter = max(0.0, min(.7, (spacing - 4.0) / 2))
            out.append(dict(index=i, street=L['street'], side=L['side'], horiz=horiz, lat=lat,
                            sign=sign, lo=lo, hi=hi, jitter=jitter))
        _LANES = out
    return _LANES


def _lane_point(lane, s, jitter=0.0):
    return (s, lane['lat'] + jitter) if lane['horiz'] else (lane['lat'] + jitter, s)


_SPOTS = None


def _stand_spots():
    """Places a single person waits: shop windows, beside lamp posts, plaza trees, the pond edge."""
    global _SPOTS
    if _SPOTS is None:
        spots = []
        for s in town.shops():
            y = s['y'] - s['side'] * 2.4      # facade is about half a unit beyond the pavement
            yaw = 180.0 if s['side'] == 1 else 0.0
            x = s['x'] - s['width'] / 2 + 3
            while x <= s['x'] + s['width'] / 2 - 3:
                spots.append((x, y, yaw))
                x += 6
        for L in town.lamps():
            street = next(st for st in town.STREETS if st[0] == L['street'])
            axis, off = street[1], street[2]
            for o in (-2.9, 2.9):
                if axis == 'x':
                    side = 1 if L['y'] > off else -1
                    spots.append((L['x'] + o, L['y'], 0.0 if side == 1 else 180.0))
                else:
                    side = 1 if L['x'] > off else -1
                    spots.append((L['x'], L['y'] + o, -90.0 if side == 1 else 90.0))
        fx, fy, _ = town.FOUNTAIN
        for t in town.plaza_furniture()[2]:
            for k in range(4):
                a = math.radians(45 + 90 * k)
                x, y = t['x'] + 6.6 * math.cos(a), t['y'] + 6.6 * math.sin(a)
                spots.append((x, y, _yaw_to(fx - x, fy - y)))
        px, py, pr = town.POND
        for k in range(24):
            a = math.radians(15 * k)
            x, y = px + (pr + 7) * math.cos(a), py + (pr + 7) * math.sin(a)
            spots.append((x, y, _yaw_to(px - x, py - y)))
        _SPOTS = spots
    return _SPOTS


# ---------------------------------------------------------------- bodies

def _yaw_to(dx, dy):
    """Yaw (degrees) that faces the direction (dx, dy)."""
    return math.degrees(math.atan2(dx, -dy))


def _norm_yaw(a):
    a = (a + 180.0) % 360.0 - 180.0
    return 180.0 if a == -180.0 else a


class _Body:
    __slots__ = ('name', 'role', 'scale', 'pts', 'sit', 'group', 'activity', 'moving', 'spec', 'style', 'seat')

    def __init__(self, name, role, scale, pts, sit=False, group=None, activity=None, spec=None):
        self.name, self.role, self.scale, self.pts = name, role, scale, pts
        self.sit, self.group, self.activity, self.spec = sit, group, activity, spec
        here = [p for p in pts if p is not None]
        self.moving = bool(here) and max(math.hypot(p[0] - here[0][0], p[1] - here[0][1]) for p in here) > 1.0
        self.style = spec.get('style') if spec else None
        self.seat = None

    def extent(self, p):
        if self.sit:
            return FLOOR_Z, p[2] + (BODY_H - SIT_LOWER) * self.scale
        return p[2], p[2] + BODY_H * self.scale

    def chest(self, p):
        z0, z1 = self.extent(p)
        return (z1 - 1.5 * self.scale) if self.sit else z0 + CHEST * (z1 - z0)

    def box(self, v, k):
        p = self.pts[k]
        if p is None:
            return None
        z0, z1 = self.extent(p)
        return _box(v, p[0], p[1], z0, z1, BODY_W * self.scale)


def _sample_spec(spec, stage, times):
    pts = []
    for u in times:
        lu = _local(stage, spec, u)
        pts.append(position(spec, lu) if _shown(spec, lu) else None)
    return pts


def _is_sitting(spec):
    return any(a.get('kind') == 'sit' for a in spec.get('actions', []))


# ---------------------------------------------------------------- pairwise measures


def _too_close(pa, pb, limit):
    n = len(pa)
    lim2 = limit * limit
    for k in range(n):
        a, b = pa[k], pb[k]
        if a is None or b is None:
            continue
        rx, ry = a[0] - b[0], a[1] - b[1]
        if rx * rx + ry * ry < lim2:
            return True
        if k + 1 < n:
            a2, b2 = pa[k + 1], pb[k + 1]
            if a2 is None or b2 is None:
                continue
            dx, dy = (a2[0] - b2[0]) - rx, (a2[1] - b2[1]) - ry
            dd = dx * dx + dy * dy
            if dd > 1e-12:
                s = -(rx * dx + ry * dy) / dd
                if 0 < s < 1:
                    qx, qy = rx + s * dx, ry + s * dy
                    if qx * qx + qy * qy < lim2:
                        return True
    return False


def _path(pts):
    """Polyline segments ((x0, y0), (x1, y1)) through a body's sampled positions."""
    here = [(p[0], p[1]) for p in pts if p is not None]
    if not here:
        return []
    segs = [(a, b) for a, b in zip(here, here[1:]) if a != b]
    return segs or [(here[0], here[0])]


def _seg_dist(x, y, seg):
    (ax, ay), (bx, by) = seg
    dx, dy = bx - ax, by - ay
    dd = dx * dx + dy * dy
    s = 0.0 if dd < 1e-12 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / dd))
    return math.hypot(x - ax - s * dx, y - ay - s * dy)


def _path_gap(pts, segs, times):
    best, at = math.inf, None
    for p, u in zip(pts, times):
        if p is None:
            continue
        for seg in segs:
            d = _seg_dist(p[0], p[1], seg)
            if d < best:
                best, at = d, u
    return best, at


def _eye_gap(body, views, times):
    best, at = math.inf, None
    for k, v in enumerate(views):
        p = body.pts[k]
        if p is None:
            continue
        z0, z1 = body.extent(p)
        z = min(max(v.ez, z0), z1)
        d = math.sqrt((p[0] - v.ex) ** 2 + (p[1] - v.ey) ** 2 + (z - v.ez) ** 2)
        if d < best:
            best, at = d, times[k]
    return best, at


def _visibility(body, views, margin=FRAME_MARGIN):
    """(share of the shot with the chest point in frame, median depth while present)."""
    inside, depths = 0, []
    for k, v in enumerate(views):
        p = body.pts[k]
        if p is None:
            continue
        sx, sy, d = _project(v, p[0], p[1], body.chest(p))
        depths.append(d)
        if d > NEAR and abs(sx) <= 1 - margin and abs(sy) <= 1 - margin:
            inside += 1
    depths.sort()
    return inside / len(views), (depths[len(depths) // 2] if depths else None)


def _occlusion(extra, principal, views, times):
    """Worst share of the principal's box covered by the extra while the extra is nearer."""
    worst, at = 0.0, None
    for k, v in enumerate(views):
        if extra.pts[k] is None or principal.pts[k] is None:
            continue
        fb, bb = extra.box(v, k), principal.box(v, k)
        if fb is None or bb is None or fb[4] >= bb[4]:
            continue
        share = _overlap(fb, bb)
        if share > worst:
            worst, at = share, times[k]
    return worst, at


def band_of(depth):
    if depth is None:
        return 'outside'
    for name, lo, hi in BANDS:
        if lo <= depth < hi:
            return name
    return 'outside'


# ---------------------------------------------------------------- check


def _kind(scale):
    if KID[0] - .005 <= scale <= KID[1] + .005:
        return 'kid'
    if ADULT[0] - .005 <= scale <= ADULT[1] + .005:
        return 'adult'
    return 'other'


# ---------------------------------------------------------------- populate

class _Context:
    """Everything a candidate is tested against."""

    def __init__(self, camera, principals, seconds, area, avoid, samples, town_ground=True):
        self.camera = camera
        self.town = town_ground
        self.seconds = float(seconds)
        self.times = _times(samples)
        ats = _cuts(camera)
        self.views = [camera_at(camera, u, ats) for u in self.times]
        self.ref = {u: camera_at(camera, u, ats) for u in REF_TIMES}
        self.cast = [_Body(n, 'principal', PRINCIPAL_SCALE.get(n, 1.0), _sample_spec(s, None, self.times),
                           _is_sitting(s), spec=s) for n, s in (principals or {}).items()]
        self.paths = [_path(b.pts) for b in self.cast]
        self.area = _area_rect(area)
        self.keep_rects, self.keep_circles, self.others = [], [], []
        for item in avoid or []:
            if isinstance(item, dict):
                self.others.append(_Body('avoid', 'extra', float(item.get('scale', EXTRA_SCALE)),
                                         _sample_spec(item, None, self.times), _is_sitting(item), spec=item))
            elif len(item) == 4:
                x0, y0, x1, y1 = item
                self.keep_rects.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
            elif len(item) == 3:
                self.keep_circles.append(tuple(item))
            elif len(item) == 2:
                self.keep_circles.append((item[0], item[1], PATH_CLEAR))
            else:
                raise ValueError('avoid items are actor specs, (x0,y0,x1,y1), (x,y,r) or (x,y)')
        self.placed = []


    def floor(self, x, y):
        """Standing height: the town's real surface (raised pavements, plaza), else FLOOR_Z."""
        return round(_townplan.ground_z(x, y), 3) if self.town else FLOOR_Z

    def kept_out(self, x, y):
        if self.area and not (self.area[0] <= x <= self.area[2] and self.area[1] <= y <= self.area[3]):
            return True
        if any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in self.keep_rects):
            return True
        return any(math.hypot(x - cx, y - cy) < r for cx, cy, r in self.keep_circles)

    def ground_ok(self, body):
        """Town placement: walkable, off the road, clear of obstacles (sitters are on their bench)."""
        pts = [p for p in body.pts if p is not None]
        mid = body.pts[len(body.pts) // 2] or pts[0]
        if not self.town:           # interiors: only the area and the avoid keep-outs apply
            return not any(self.kept_out(p[0], p[1]) for p in pts)
        if body.moving:
            if self.kept_out(mid[0], mid[1]):
                return False
            for p in pts:
                if on_road(p[0], p[1]) or blocked(p[0], p[1]) or zone(p[0], p[1]) is None:
                    return False
                if any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for x0, y0, x1, y1 in self.keep_rects):
                    return False
            return True
        x, y = mid[0], mid[1]
        if self.kept_out(x, y) or on_road(x, y, 0 if body.sit else KERB_PAD):
            return False
        if body.sit:
            return True
        return zone(x, y) is not None and not blocked(x, y, STATIC_PAD)

    def admit(self, members, strict=True):
        """All hard rules plus the visibility rule for a candidate group. strict adds the
        soft preferences (not mostly hidden behind a principal)."""
        for m in members:
            if not self.ground_ok(m):
                return False
            if _eye_gap(m, self.views, self.times)[0] < EYE_CLEAR:
                return False
            share, depth = _visibility(m, self.views)
            if share < VISIBLE_SHARE or depth is None or not BANDS[0][1] <= depth <= MAX_DEPTH:
                return False
            for segs in self.paths:
                if _path_gap(m.pts, segs, self.times)[0] < PATH_CLEAR:
                    return False
        for i, m in enumerate(members):
            for n in members[i + 1:]:
                if _too_close(m.pts, n.pts, GROUP_GAP):
                    return False
            for other in self.cast + self.others + self.placed:
                if _too_close(m.pts, other.pts, MIN_GAP):
                    return False
            for p in self.cast:
                if _occlusion(m, p, self.views, self.times)[0] > OCCLUSION:
                    return False
                if strict and _occlusion(p, m, self.views, self.times)[0] > HIDDEN:
                    return False
            if m.seat and m.seat[0] == 'lane':
                mates = [o for o in self.placed if o.seat == m.seat]
                if len(mates) >= LANE_CAP or any(_too_close(m.pts, o.pts, LANE_HEADWAY) for o in mates):
                    return False
        return True

    def depth(self, body, u=.5):
        v = camera_at(self.camera, u)
        p = position(body.spec, u)
        return _project(v, p[0], p[1], body.chest(p))[2]


def _static_pts(ctx, x, y, z):
    return [(x, y, z)] * len(ctx.times)


def _scale(rng, kind, lo=0.0, hi=9.0):
    a, b = KID if kind == 'kid' else ADULT
    a, b = max(a, lo), min(b, hi)
    return round(rng.uniform(a, b), 3) if a <= b else None


def _phase(rng):
    return round(rng.uniform(0, 2 * math.pi), 2)


def _window(rng, lo=.05, hi=.95, span=(.3, .55)):
    a = rng.uniform(lo, hi - span[0])
    b = min(hi, a + rng.uniform(*span))
    return round(a, 2), round(b, 2)


def _seed_point(ctx, rng, band):
    """A ground point whose chest-height column is in frame at a reference time, inside a depth band."""
    _, lo, hi = band
    lo = max(lo, EYE_CLEAR + 1)
    if lo >= hi:
        return None
    u = rng.choice(REF_TIMES)
    v = ctx.ref[u]
    if v.uz < .05:
        return None
    d = rng.uniform(lo, hi)
    sx = rng.uniform(-.8, .8)
    xc = sx * d * v.tw
    zt = FLOOR_Z + 3.0
    yc = (zt - v.ez - xc * v.rz - d * v.fz) / v.uz
    if abs(yc / (d * v.th)) > .9:
        return None
    x = v.ex + v.rx * xc + v.ux * yc + v.fx * d
    y = v.ey + v.ry * xc + v.uy * yc + v.fy * d
    return x, y, u


def _snap_pavement(rng, x, y):
    """Move a pavement point to the kerb-side or building-side edge, clear of the walking lanes."""
    pv = pavement_at(x, y)
    if not pv:
        return x, y, None
    _, axis, off, side, _ = pv
    lat = town.ROAD / 2 + rng.uniform(1.3, 2.2) if rng.random() < .45 else town.HALF - rng.uniform(1.6, 2.4)
    if axis == 'x':
        return x, off + side * lat, (axis, side)
    return off + side * lat, y, (axis, side)


class _Builder:
    def __init__(self, ctx, rng, styles, seats, girls=None):
        self.ctx, self.rng, self.styles, self.girls = ctx, rng, styles, girls
        self.seats = seats                  # (x, y, yaw, seat_top, bench key)
        self.bench_size = {}
        for seat in seats:
            self.bench_size[seat[4]] = self.bench_size.get(seat[4], 0) + 1
        self.taken = set()                  # seat indices in use
        self.benches_used = set()           # shared benches a stranger already sits on
        self.lane_speed = {}
        self.group = 0
        self._walk_pool = {}
        self._stand_pool = {}
        self._seat_pool = {}
        for other in ctx.others:            # extras passed in avoid= keep their seats
            p = next((q for q in other.pts if q), None)
            if other.sit and p:
                near = [i for i, st in enumerate(seats) if math.hypot(st[0] - p[0], st[1] - p[1]) < 1.0]
                for i in near[:1]:
                    self.occupy(i)

    def occupy(self, i):
        self.taken.add(i)
        key = self.seats[i][4]
        if self.bench_size[key] > 1:
            self.benches_used.add(key)

    def free(self, i):
        return i not in self.taken and self.seats[i][4] not in self.benches_used

    def pick_style(self, x, y, mates):
        """A style for a person placed now (sitters: their height depends on it)."""
        near = list(mates)
        counts = {k: 0 for k in self.styles}
        for b in self.ctx.placed:
            if b.style in counts:
                counts[b.style] += 1
                q = b.pts[len(b.pts) // 2]
                if q and math.hypot(q[0] - x, q[1] - y) < 15:
                    near.append(b.style)
        options = [k for k in self.styles if k not in near] or list(self.styles)
        low = min(counts[k] for k in options)
        return self.rng.choice([k for k in options if counts[k] == low])

    # Pools of structured places, per depth band
    def _sort(self, items, z_of):
        pools = {b[0]: [] for b in BANDS}
        views = list(self.ctx.ref.values())
        for item in items:
            x, y = item[0], item[1]
            hit = []
            for v in views:
                sx, sy, d = _project(v, x, y, z_of(item))
                if abs(sx) <= 1 - FRAME_MARGIN and abs(sy) <= 1 - FRAME_MARGIN:
                    name = band_of(d)
                    if name in pools and name not in hit:
                        hit.append(name)
                        pools[name].append(item[2])
        return pools

    def walk_pool(self, band):
        if not self._walk_pool:
            v0 = self.ctx.ref[.5]
            reach = MAX_DEPTH + 20
            points = []
            for lane in _lanes():
                (x0, y0), (x1, y1) = _lane_point(lane, lane['lo']), _lane_point(lane, lane['hi'])
                cx = min(max(v0.ex, min(x0, x1)), max(x0, x1))
                cy = min(max(v0.ey, min(y0, y1)), max(y0, y1))
                if math.hypot(cx - v0.ex, cy - v0.ey) > reach:
                    continue
                s = lane['lo']
                while s <= lane['hi']:
                    x, y = _lane_point(lane, s)
                    points.append((x, y, (lane['index'], s)))
                    s += 2.0
            self._walk_pool = self._sort(points, lambda p: FLOOR_Z + 3.0)
        return self._walk_pool[band[0]]

    def stand_pool(self, band):
        if not self._stand_pool:
            self._stand_pool = self._sort([(x, y, (x, y, yaw)) for x, y, yaw in _stand_spots()],
                                          lambda p: FLOOR_Z + 3.0)
        return self._stand_pool[band[0]]

    def seat_pool(self, band):
        if not self._seat_pool:
            seats = self.seats
            self._seat_pool = self._sort([(st[0], st[1], i) for i, st in enumerate(seats)],
                                         lambda p: seats[p[2]][3] + 1.2)
        return self._seat_pool[band[0]]

    def _body(self, spec, pts, activity, sit=False):
        b = _Body('extra', 'extra', spec['scale'], pts, sit, self.group, activity, spec)
        return b

    def walker(self, band, kind):
        rng, ctx = self.rng, self.ctx
        if not ctx.town:
            return None
        pool = self.walk_pool(band)
        if not pool:
            return None
        index, s_ref = rng.choice(pool)
        lane = _lanes()[index]
        if index not in self.lane_speed:
            self.lane_speed[index] = rng.uniform(3.05, 3.25)
        v = self.lane_speed[index]
        # Same lane, same speed; the scale keeps speed/scale inside WALK_SPEED after rounding.
        scale = _scale(rng, kind, v / (WALK_SPEED[1] - .02), v / (WALK_SPEED[0] + .02))
        if scale is None:
            return None
        u_ref = rng.uniform(.2, .8)
        travel = v * ctx.seconds
        s0 = s_ref + rng.uniform(-1, 1) - lane['sign'] * travel * u_ref
        s1 = s0 + lane['sign'] * travel
        if min(s0, s1) < lane['lo'] or max(s0, s1) > lane['hi']:
            return None
        jitter = rng.uniform(-lane['jitter'], lane['jitter'])
        self.group += 1
        (x0, y0), (x1, y1) = _lane_point(lane, s0, jitter), _lane_point(lane, s1, jitter)
        a = [round(x0, 3), round(y0, 3), ctx.floor(x0, y0)]
        b = [round(x1, 3), round(y1, 3), ctx.floor(x1, y1)]
        spec = dict(style=None, scale=scale, pos=[[0, a], [1, b]], glide=True,
                    yaw=round(_norm_yaw(_yaw_to(b[0] - a[0], b[1] - a[1])), 1),
                    face=rng.choice(('neutral', 'happy', 'content', 'neutral')),
                    actions=[dict(kind='walk', rate=round(rng.uniform(.95, 1.06), 2))], phase=_phase(rng))
        pts = [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u) for u in ctx.times]
        body = self._body(spec, pts, 'walk')
        body.seat = ('lane', index)
        return [body]

    def chat(self, band, kinds):
        rng, ctx = self.rng, self.ctx
        seed = _seed_point(ctx, rng, band)
        if not seed:
            return None
        x, y, u = seed
        where = self.floor(x, y)
        if where is None:
            return None
        n = len(kinds)
        if where == 'pavement':
            x, y, info = _snap_pavement(rng, x, y)
            if not info:
                return None
            phi = (0.0 if info[0] == 'x' else 90.0) + rng.uniform(-12, 12)
        else:
            v = ctx.ref[u]
            phi = math.degrees(math.atan2(v.hy, v.hx)) + rng.uniform(-35, 35)
        phi = math.radians(phi)
        if n == 2:
            spots = [(x - math.cos(phi) * PAIR_GAP / 2, y - math.sin(phi) * PAIR_GAP / 2),
                     (x + math.cos(phi) * PAIR_GAP / 2, y + math.sin(phi) * PAIR_GAP / 2)]
        else:
            r = PAIR_GAP / math.sqrt(3)
            spots = [(x + r * math.cos(phi + math.pi / 2 + k * 2 * math.pi / 3),
                      y + r * math.sin(phi + math.pi / 2 + k * 2 * math.pi / 3)) for k in range(n)]
        cx, cy = sum(p[0] for p in spots) / n, sum(p[1] for p in spots) / n
        beats = [('nod', None), ('laugh', None), ('idle', None)]
        rng.shuffle(beats)
        self.group += 1
        members = []
        for k, ((px, py), kind) in enumerate(zip(spots, kinds)):
            scale = _scale(rng, kind)
            beat = beats[k % 3][0]
            if k == 0 and beat == 'idle':
                beat = 'nod'
            # Conversations take turns: one talks with a hand, the other listens and nods, then they swap.
            # (Variety comes from the position, not from extra random draws, so seeded crowds keep their places.)
            actions = [dict(kind='chat', side=1 if k % 2 == 0 else -1, rate=round(.85 + abs(cx * 7.3 + cy * 3.1) % .3, 2))]
            if beat != 'idle':
                a, b = _window(rng)
                if beat == 'laugh':
                    actions.append(dict(kind='laugh', start=a, end=b))
            if n == 2:
                ox, oy = spots[1 - k]
                yaw = _yaw_to(ox - px, oy - py)
            else:
                yaw = _yaw_to(cx - px, cy - py) + rng.uniform(-10, 10)
            face = 'happy' if beat == 'laugh' else rng.choice(('happy', 'neutral', 'curious'))
            z = ctx.floor(px, py)
            spec = dict(style=None, scale=scale, pos=[round(px, 3), round(py, 3), z],
                        yaw=round(_norm_yaw(yaw), 1), face=face, actions=actions, phase=_phase(rng))
            members.append(self._body(spec, _static_pts(ctx, spec['pos'][0], spec['pos'][1], z), 'pair'))
        return members

    def floor(self, x, y):
        """Ground type for a free standing spot: town zones, or the area rectangle indoors."""
        if self.ctx.town:
            return zone(x, y)
        a = self.ctx.area
        return 'floor' if a and a[0] <= x <= a[2] and a[1] <= y <= a[3] else None

    def stander(self, band, kind):
        rng, ctx = self.rng, self.ctx
        pool = self.stand_pool(band) if ctx.town else []
        if pool and rng.random() < .7:
            x, y, yaw = rng.choice(pool)
            x += rng.uniform(-.6, .6)
        else:
            seed = _seed_point(ctx, rng, band)
            if not seed:
                return None
            x, y, u = seed
            where = self.floor(x, y)
            if where is None:
                return None
            if where == 'floor':            # indoors: watch the nearest principal, or the camera
                v = ctx.ref[u]
                marks = [q for b in ctx.cast for q in b.pts[len(b.pts) // 2:len(b.pts) // 2 + 1] if q]
                tx, ty = min(((q[0], q[1]) for q in marks), key=lambda q: math.hypot(q[0] - x, q[1] - y),
                             default=(v.ex, v.ey))
                yaw = _yaw_to(tx - x, ty - y)
            elif where == 'pavement':
                x, y, info = _snap_pavement(rng, x, y)
                pv = pavement_at(x, y)
                if not pv:
                    return None
                _, axis, off, side, _ = pv
                yaw = (0.0 if side == 1 else 180.0) if axis == 'x' else (-90.0 if side == 1 else 90.0)
            elif where == 'plaza':
                yaw = _yaw_to(town.FOUNTAIN[0] - x, town.FOUNTAIN[1] - y)
            else:
                yaw = _yaw_to(town.POND[0] - x, town.POND[1] - y)
            yaw += rng.uniform(-20, 20)
        scale = _scale(rng, kind)
        pick = rng.random()
        side = 1 if int(abs(x * 10 + y * 10)) % 2 else -1
        if pick < .22:
            actions = [dict(kind='idle')]
        elif pick < .45:
            actions = [dict(kind='phone', side=side)]
        elif pick < .58:
            actions = [dict(kind='cross', side=side), dict(kind='idle')]
        elif pick < .70:
            actions = [dict(kind='hips', side=side), dict(kind='idle')]
        elif pick < .8:
            actions = [dict(kind='look_around', side=side, start=.05, end=1)]
        else:
            a, b = _window(rng, span=(.25, .45))
            actions = [dict(kind='tidy', start=a, end=b, side=rng.choice((-1, 1)))]
        z = ctx.floor(x, y)
        spec = dict(style=None, scale=scale, pos=[round(x, 3), round(y, 3), z], yaw=round(_norm_yaw(yaw), 1),
                    face=rng.choice(('neutral', 'content', 'curious')), actions=actions, phase=_phase(rng))
        self.group += 1
        return [self._body(spec, _static_pts(ctx, spec['pos'][0], spec['pos'][1], z), 'stand')]

    def sitters(self, band, kinds):
        rng, ctx = self.rng, self.ctx
        seats = self.seats
        pool = [i for i in self.seat_pool(band) if self.free(i)]
        if not pool:
            return None
        i = rng.choice(pool)
        chosen = [i]
        if len(kinds) > 1:
            key = seats[i][4]
            mates = [j for j, st in enumerate(seats) if j != i and st[4] == key and j not in self.taken]
            if self.bench_size[key] == 1:   # single chairs: the nearest free one facing the same way
                mates = sorted((j for j, st in enumerate(seats) if j != i and self.free(j)
                                and abs(_norm_yaw(st[2] - seats[i][2])) < 20
                                and GROUP_GAP <= math.hypot(st[0] - seats[i][0], st[1] - seats[i][1]) <= 6.5),
                               key=lambda j: math.hypot(seats[j][0] - seats[i][0], seats[j][1] - seats[i][1]))
            if not mates:
                return None
            chosen.append(mates[0])
        self.group += 1
        members = []
        face = rng.choice(('content', 'happy', 'neutral', 'sleepy'))
        mates = []
        for j, kind in zip(chosen, kinds):
            x, y, yaw, top, _ = seats[j]
            scale = _scale(rng, kind)
            style = self.pick_style(x, y, mates)
            mates.append(style)
            z = round(sit_z(top, style, scale, self.girls), 3)
            spec = dict(style=style, scale=scale, pos=[round(x, 3), round(y, 3), z], yaw=round(_norm_yaw(yaw), 1),
                        face=face if len(kinds) == 1 else rng.choice(('content', 'happy')),
                        actions=[dict(kind='sit')], phase=_phase(rng))
            b = self._body(spec, _static_pts(ctx, spec['pos'][0], spec['pos'][1], z), 'sit', sit=True)
            b.seat = ('seat', j)
            members.append(b)
        return members


def _assign_styles(members, styles, rng, ctx):
    """Greedy colouring: neighbours (same group, close on the ground or on screen) differ when possible."""
    counts = {s: 0 for s in styles}
    for m in members:
        if m.style in counts:               # sitters were styled when placed
            counts[m.style] += 1
    v = ctx.ref[.5]
    marks = []
    for m in members:
        p = m.pts[len(m.pts) // 2]
        sx, sy, _ = _project(v, p[0], p[1], m.chest(p))
        marks.append((p, sx, sy))
    for i, m in enumerate(members):
        if m.style:
            continue
        p, sx, sy = marks[i]
        near = []
        for j, other in enumerate(members):
            if j == i or not other.style:
                continue
            q, tx, ty = marks[j]
            if other.group == m.group or math.hypot(p[0] - q[0], p[1] - q[1]) < 15 or \
                    (math.isfinite(sx) and math.isfinite(tx) and math.hypot(sx - tx, sy - ty) < .45):
                near.append(other.style)
        options = [s for s in styles if s not in near] or list(styles)
        low = min(counts[s] for s in options)
        m.style = rng.choice([s for s in options if counts[s] == low])
        m.spec['style'] = m.style
        counts[m.style] += 1


def populate(camera, principals, seconds, count=8, seed=0, area=None, styles=None, mix=None, avoid=None,
             seats=None, girls=None, town=None):
    """Extras for one shot, sorted far to near.

    camera: the stage camera list (cuts are honoured; usually one cut with from/to).
    principals: name -> actor spec ({'pos': ..., 'glide': ..., 'visible': ...}).
    seconds: shot duration. count: number of people (pairs and trios count each member).
    area: (x0, y0, x1, y1), a townplan PLACES key (centre +- 150 u) or a DISTRICTS name
    (block plus its pavements). styles: wardrobe names (default STYLES). mix: activity
    weights over 'walk', 'pair', 'sit', 'stand'. avoid: extra keep-outs: actor or extra
    specs (kept MIN_GAP away, e.g. extras placed earlier), rects (x0, y0, x1, y1),
    circles (x, y, r) or points (x, y) (radius PATH_CLEAR).
    seats: (x, y, yaw, seat_top[, bench_key]) places to sit, default townplan.bench_seats()
    (two seats per bench; a stranger never shares a bench). Seats without a bench key are
    single chairs (e.g. interiors.chair_seats()); neighbours may sit side by side.
    town: check walkable ground, roads and obstacles against stage/townplan.py. Default:
    on unless seats are given. Off, there are no walkers, and pairs and standers need area.
    Fewer than count people are returned when the view has no more legal room."""
    if not camera:
        raise ValueError('populate needs a stage camera list')
    if isinstance(camera, dict):
        camera = [camera]
    if seconds <= 0:
        raise ValueError('populate needs a positive shot duration')
    styles = list(styles or STYLES)
    weights = dict(MIX if mix is None else mix)
    unknown = [k for k in weights if k not in MIX]
    if unknown:
        raise ValueError('Unknown crowd activities ' + ', '.join(unknown))
    if seats is None:
        seat_list = [(x, y, yaw, top, ('bench', i // 2)) for i, (x, y, yaw, top) in enumerate(_townplan.bench_seats())]
    else:
        seat_list = [(float(st[0]), float(st[1]), float(st[2]), float(st[3]), st[4] if len(st) > 4 else ('chair', i))
                     for i, st in enumerate(seats)]
    rng = random.Random(seed)
    ctx = _Context(camera, principals, seconds, area, avoid, SAMPLES,
                   town_ground=(seats is None) if town is None else bool(town))
    build = _Builder(ctx, rng, styles, seat_list, girls)
    fails = {}
    dead = []
    per_band = {b[0]: 0 for b in BANDS}
    acts = {k: 0 for k in MIX}
    kinds = {'kid': 0, 'adult': 0}
    limit = 36

    def kind():
        if kinds['kid'] == kinds['adult']:
            return rng.choice(('kid', 'adult'))
        few = 'kid' if kinds['kid'] < kinds['adult'] else 'adult'
        return few if rng.random() < .72 else ('adult' if few == 'kid' else 'kid')

    strict = True
    for _ in range(80 * max(1, count) + 400):
        left = count - len(ctx.placed)
        if left <= 0:
            break
        live = [a for a in MIX if weights.get(a, 0) > 0 and any((a, b[0]) not in dead for b in BANDS)
                and (a != 'pair' or left >= 2)]
        if not live:
            if not strict:
                break
            strict = False          # second pass: allow people partly hidden behind a principal
            fails, dead = {}, []
            continue
        w = [weights[a] for a in live]
        used = [a for a in MIX if acts[a]]
        if len(ctx.placed) >= count / 2 and len(used) == 1 and len(live) > 1:
            w = [x * (.25 if a == used[0] else 1) for a, x in zip(live, w)]
        act = rng.choices(live, w)[0]
        bands = [b for b in BANDS if (act, b[0]) not in dead]
        low = min(per_band[b[0]] for b in bands)
        band = rng.choice([b for b in bands if per_band[b[0]] == low])
        if act == 'walk':
            group = build.walker(band, kind())
        elif act == 'stand':
            group = build.stander(band, kind())
        elif act == 'pair':
            size = 3 if left >= 3 and rng.random() < .2 else 2
            group = build.chat(band, [kind() for _ in range(size)])
        else:
            size = 2 if left >= 2 and rng.random() < .3 else 1
            group = build.sitters(band, [kind() for _ in range(size)])
        if group and all(m.spec['scale'] for m in group) and ctx.admit(group, strict):
            for m in group:
                ctx.placed.append(m)
                kinds[_kind(m.scale)] = kinds.get(_kind(m.scale), 0) + 1
                d = _visibility(m, ctx.views)[1]
                per_band[band_of(d)] = per_band.get(band_of(d), 0) + 1
                if m.seat and m.seat[0] == 'seat':
                    build.occupy(m.seat[1])
            acts[act] += len(group)
            continue
        key = (act, band[0])
        fails[key] = fails.get(key, 0) + 1
        if fails[key] >= limit and key not in dead:
            dead.append(key)
    members = ctx.placed
    if not members:
        return []
    _assign_styles(members, styles, rng, ctx)
    order = sorted(range(len(members)), key=lambda i: (-ctx.depth(members[i]), i))
    out = []
    for i in order:
        spec = members[i].spec
        out.append({k: spec[k] for k in ('style', 'scale', 'pos', 'glide', 'yaw', 'face', 'actions', 'phase')
                    if k in spec})
    return out


