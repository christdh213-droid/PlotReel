"""Faces: every part is a small parametric ink shape, so expressions blend over a few frames, lids and gaze
work, and lip sync opens the same mouth that smiles. Everything here is plain numbers; acting.py decides when.

Head-local coordinates: face plane about y = -HEAD_D, eyes at z 0, mouth at z -0.30, characters look to -y.
"""
from math import pi, sin, cos, sqrt, copysign, radians as rad
from shapes import box, ball, pivot, mat, mesh, INK as BLACK

HEAD_W, HEAD_D, ROUND = .62, .585, .80        # half width, half depth, corner roundness (1 = oval, lower = squarer)
EYE_X = .205

# Defaults of every channel. eye: capsule openness. lid / low: how much of the eye the upper / lower lid
# covers (0-1). tilt: lid angle in degrees, + = outer end down (worried), - = inner end down (angry).
# lift: brow height. slope: brow angle, + worried, - angry. asym: extra lift of one brow (+ = +x side).
# wide: half mouth width. curve: + smile. open: mouth opening. round: 0 = D-shaped, 1 = oval.
# teeth: share of the opening showing teeth. skew: one mouth corner up. arc: 1 = closed smiling eyes.
REST = dict(eye=1.0, lid=0.0, low=0.0, tilt=0.0, lift=0.0, slope=0.0, asym=0.0,
            wide=.165, curve=.55, open=0.0, round=0.0, teeth=0.0, skew=0.0, arc=0.0, special=None)


def _f(**kw):
    return {**REST, **kw}


# Restrained by design: everyday faces move brows and lids a little. Open mouths are for real events.
FACE = {
    'neutral':    _f(),
    'silent':     _f(curve=.08, wide=.15),
    'curious':    _f(eye=1.05, lift=.03, slope=3, asym=.035, curve=.45, wide=.15),
    'happy':      _f(eye=.97, low=.16, lift=.018, slope=2, curve=1.25, wide=.185),
    'warm':       _f(eye=.95, low=.1, lift=.012, slope=5, curve=1.0, wide=.175),
    'content':    _f(arc=1, lift=.015, slope=4, curve=1.05, wide=.17),
    'excited':    _f(eye=1.1, lift=.05, slope=2, curve=1.2, wide=.19, open=.115, teeth=.34),
    'grin':       _f(eye=1.0, low=.12, lift=.022, slope=2, curve=1.15, wide=.19, open=.085, teeth=.46),
    'laugh':      _f(arc=1, lift=.03, slope=4, curve=1.2, wide=.19, open=.13, teeth=.3),
    'proud':      _f(eye=.95, lid=.14, lift=.02, slope=-2, curve=1.2, wide=.18),
    'smug':       _f(lid=.36, low=.08, lift=.0, slope=-3, asym=.045, curve=.55, wide=.15, skew=.75),
    'mischief':   _f(lid=.26, low=.2, tilt=-9, lift=-.006, slope=-9, asym=.03, curve=1.0, wide=.18, skew=.5),
    'relief':     _f(eye=.9, lid=.18, lift=.012, slope=9, curve=.95, wide=.17),
    'sad_smile':  _f(eye=.92, lid=.14, tilt=10, lift=.006, slope=14, curve=.6, wide=.15),
    'sad':        _f(eye=.95, lid=.24, tilt=16, lift=.004, slope=19, curve=-.75, wide=.14),
    'weary':      _f(eye=.92, lid=.42, tilt=6, lift=-.012, slope=8, curve=-.1, wide=.14),
    'sleepy':     _f(eye=.9, lid=.66, lift=-.015, slope=3, curve=.1, wide=.13),
    'confused':   _f(eye=1.0, lift=.016, slope=5, asym=.062, curve=-.28, wide=.125, skew=.35),
    'suspicious': _f(lid=.4, low=.22, tilt=-5, lift=-.018, slope=-9, asym=.034, curve=-.22, wide=.13),
    'stern':      _f(lid=.24, tilt=-10, lift=-.02, slope=-15, curve=-.45, wide=.14),
    'determined': _f(lid=.2, tilt=-10, lift=-.018, slope=-13, curve=-.08, wide=.15),
    'angry':      _f(eye=1.0, lid=.3, low=.1, tilt=-18, lift=-.03, slope=-23, curve=-.7, wide=.15),
    'furious':    _f(eye=1.04, lid=.26, tilt=-20, lift=-.034, slope=-26, curve=-.5, wide=.165, open=.085, teeth=1.0),
    'urgent':     _f(eye=1.05, lift=.0, slope=-8, curve=-.1, wide=.135, open=.1, round=.5),
    'pained':     _f(lid=.45, low=.2, tilt=14, lift=-.008, slope=20, curve=-.6, wide=.15, open=.05, teeth=1.0),
    'surprise':   _f(eye=1.12, lift=.055, slope=2, curve=0, wide=.085, open=.12, round=1),
    'shocked':    _f(eye=1.17, lift=.07, slope=9, curve=-.1, wide=.105, open=.19, round=1),
    'fear':       _f(eye=1.12, lift=.045, slope=20, curve=-.55, wide=.13, open=.06, teeth=.7, round=.2),
    'terrified':  _f(eye=1.17, lift=.065, slope=24, curve=-.35, wide=.13, open=.2, round=.8, teeth=.16),
    'scream':     _f(eye=1.12, lift=.06, slope=18, curve=-.3, wide=.135, open=.25, round=.8, teeth=.14),
    'dazed':      _f(lift=.02, slope=8, asym=.03, curve=0, wide=.14, special='x'),
    'menace':     _f(lid=.2, lift=-.03, slope=-22, curve=.7, wide=.16, skew=.7, special='glow'),
}
COLS = 28
EYE_W, EYE_R, EYE_L = .0680, .0560, .0400     # half width, cap height, straight half length


def plane(x):
    """Face surface y at head-local x."""
    return -HEAD_D * max(0.0, 1 - (min(abs(x), HEAD_W * .985) / HEAD_W) ** (2 / ROUND)) ** (ROUND / 2)


def blend(a, b, f):
    out = {k: a[k] + (b[k] - a[k]) * f for k in REST if k != 'special'}
    out['special'] = b['special'] if f >= .5 else a['special']
    return out


# ------------------------------------------------------------------ geometry
def _strip(name, color, parent):
    """Two rows of COLS vertices joined into a ribbon."""
    vs = [(0, 0, 0)] * (2 * COLS)
    faces = [[i, i + 1, COLS + i + 1, COLS + i] for i in range(COLS - 1)]
    return mesh(name, vs, faces, color, parent)


def _set(o, rows):
    flat = [c for row in rows for v in row for c in v]
    o.data.vertices.foreach_set('co', flat)
    o.data.update()


def build(r, brow=BLACK):
    """Add the face to a rig once. Safe to call repeatedly."""
    if 'face' in r:
        return r['face']
    head = r['head']
    d = dict(key=None, eyes=[], brows=[], lids=[], arcs=[], x=[], glow=[], glint=[])
    for s in (-1, 1):
        e = pivot('Eye socket', (EYE_X * s, 0, .004), head)
        d['glint'].append(ball('Glint', (0, 0, 0), (.042, .012, .048), mat('FFFFFF', .6), e))
        d['eyes'].append((s, e, _strip('Eye ink', BLACK, e), _strip('Lid line', BLACK, e), _strip('Happy ink', BLACK, e)))
        b = pivot('Brow', (EYE_X * s, plane(EYE_X) - .012, .2), head)
        box('Brow ink', (0, 0, 0), (.20, .022, .052), brow, .008, b)
        d['brows'].append((s, b))
        x = pivot('X eye', (EYE_X * s, plane(EYE_X) - .008, .004), head)
        for a in (45, -45):
            box('X ink', (0, 0, 0), (.03, .01, .19), BLACK, 0, x, r=(0, a, 0))
        g = pivot('Glow eye', (EYE_X * s, plane(EYE_X) - .008, .004), head)
        ball('Glow', (0, 0, 0), (.11, .01, .19), mat('FF2A2A', 14), g)
        d['x'].append(x)
        d['glow'].append(g)
    d['mouth'] = pivot('Mouth', (0, 0, -.297), head)
    d['ink'] = _strip('Mouth ink', BLACK, d['mouth'])
    d['tongue'] = _strip('Tongue', 'B4564E', d['mouth'])
    d['teeth'] = _strip('Teeth', 'F3F2EC', d['mouth'])
    d['bite'] = _strip('Bite line', BLACK, d['mouth'])
    r['face'] = d
    return d


def _eye(d, f, gaze):
    gx, gz = gaze
    for s, socket, ink, line, arc in d['eyes']:
        x0 = EYE_X * s + gx
        socket.location = (x0, 0, .004 + gz)
        hide = f['special'] is not None
        happy = f['arc'] > .5
        op = max(.07, f['eye'] * (1 - min(1, 2 * f['arc'])))
        top, bottom = [], []
        half = (EYE_L + EYE_R) * op
        # Lid lines in eye space. tilt: outer end down when positive.
        slope = -s * sin(rad(f['tilt']))
        cover = half - 2 * half * f['lid'] if f['lid'] > .01 else 9
        under = -half + 2 * half * f['low'] if f['low'] > .01 else -9
        for i in range(COLS):
            t = -cos(pi * i / (COLS - 1))
            x = EYE_W * t
            z = (EYE_L + EYE_R * sqrt(max(0, 1 - t * t))) * op
            up, lo = min(z, cover + slope * x), max(-z, under)
            if up < lo + .008:
                up = lo = (up + lo) / 2
                up, lo = up + .004, lo - .004
            top.append((x, up))
            bottom.append((x, lo))
        y = lambda x: plane(x0 + x) - .007
        _set(ink, [[(x, y(x), z) for x, z in top], [(x, y(x), z) for x, z in bottom]])
        # A lid that covers part of the eye draws a short flat line, slightly wider than the eye.
        w = min(1, f['lid'] / .18) * (0 if op < .3 else 1)
        rows = [[], []]
        for i in range(COLS):
            t = 2 * i / (COLS - 1) - 1
            x = EYE_W * (1 + .3 * w) * t
            z = min(cover, half) + slope * x
            rows[0].append((x, y(x) - .002, z + .0075 * w))
            rows[1].append((x, y(x) - .002, z - .0075 * w))
        _set(line, rows)
        rows = [[], []]
        for i in range(COLS):
            t = 2 * i / (COLS - 1) - 1
            x, z = .078 * t, .024 - .05 * t * t
            rows[0].append((x, y(x), z + .0125))
            rows[1].append((x, y(x), z - .0125))
        _set(arc, rows)
        ink.hide_render = hide or happy
        line.hide_render = hide or happy or w < .05
        arc.hide_render = hide or not happy
        g = d['glint'][0 if s < 0 else 1]
        g.location = (.022, y(.022) - .004, min(.045 * op, cover - .03))
        g.hide_render = hide or happy or op < .45 or f['lid'] > .55
    for o in d['x']:
        o.scale = (1, 1, 1) if f['special'] == 'x' else (.001,) * 3
    for o in d['glow']:
        o.scale = (1, 1, 1) if f['special'] == 'glow' else (.001,) * 3


def _mouth(d, f):
    w, op = f['wide'], max(0.0, f['open'])
    up_share = .3 + .2 * f['round']
    edge = .0135
    top, low, mid = [], [], []
    for i in range(COLS):
        t = -cos(pi * i / (COLS - 1))
        x = w * t
        m = .052 * f['curve'] * (t * t - .35) + .05 * f['skew'] * (.35 * t + .65 * max(0, t) ** 2)
        e = sqrt(max(0, 1 - t * t))
        flat = e ** (1 if f['round'] > .5 else .55)
        cap = edge * max(.25, sqrt(max(0, 1 - t ** 8)))
        top.append((x, m + op * up_share * flat + cap))
        low.append((x, m - op * (1 - up_share) * e - cap))
        mid.append((x, m, cap))

    def put(o, a, b, depth):
        _set(o, [[(x, plane(x) - depth, z) for x, z in a], [(x, plane(x) - depth, z) for x, z in b]])
    put(d['ink'], top, low, .007)
    seen = op > .018
    share = f['teeth'] if seen else 0
    a = [(x, z - c) for (x, z), (_, _, c) in zip(top, mid)]
    floor_ = [(x, z + c) for (x, z), (_, _, c) in zip(low, mid)]
    k = range(3, COLS - 3)
    clip = lambda i: max(3, min(COLS - 4, i))
    hang = max((a[i][1] - floor_[i][1] for i in k), default=0) * share
    tooth_low = [(a[i][0], max(floor_[i][1], a[i][1] - hang) if a[i][1] > floor_[i][1] else a[i][1]) for i in range(COLS)]
    put(d['teeth'], [(a[clip(i)][0], max(a[clip(i)][1], tooth_low[clip(i)][1])) for i in range(COLS)],
        [tooth_low[clip(i)] for i in range(COLS)], .011)
    d['teeth'].hide_render = share < .05
    ty = []
    for i in range(COLS):
        j = clip(i)
        t = a[j][0] / max(1e-6, w)
        gap = max(0, a[j][1] - floor_[j][1])
        ty.append((a[j][0], floor_[j][1] + min(gap, op * .3 * max(0, 1 - 2.2 * t * t))))
    put(d['tongue'], ty, [floor_[clip(i)] for i in range(COLS)], .009)
    d['tongue'].hide_render = op < .09 or f['teeth'] > .6
    centre = [((p[0]), (p[1] + q[1]) / 2) for p, q in zip(a, floor_)]
    put(d['bite'], [(x, z + .006) for x, z in centre], [(x, z - .006) for x, z in centre], .013)
    d['bite'].hide_render = share < .85


def apply(r, f, gaze=(0, 0)):
    """Pose the face. f: a full channel dict (see REST). gaze: eye shift in head units."""
    d = build(r)
    key = (tuple(round(v, 3) if v is not None and not isinstance(v, str) else v for v in f.values()),
           round(gaze[0], 3), round(gaze[1], 3))
    if d['key'] == key:
        return
    d['key'] = key
    _eye(d, f, gaze)
    _mouth(d, f)
    for s, b in d['brows']:
        b.location.z = .205 + .95 * f['lift'] + .35 * gaze[1] + (f['asym'] if s == 1 else -.25 * f['asym'])
        b.location.x = EYE_X * s + .3 * gaze[0]
        # Rotation about y: positive raises the inner end of the +x brow (worried).
        b.rotation_euler = (0, rad(s * f['slope']), 0)
        b.scale = (1, 1, 1) if f['special'] != 'x' else (.001,) * 3
