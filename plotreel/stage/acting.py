"""Character performance. Stateless: every value is a function of shot time, in any frame order.

What it does:
- feet planted in world space (footwork.py) with two-link legs, so nothing slides or sinks;
- gestures driven by a damped spring: a small wind-up, arrival, slight overshoot, settle; elbows trail
  shoulders and the torso and head answer the arms;
- breathing, weight shifts and blinks on everyone, all small;
- `gaze`: eyes go first, then the head, then a little of the torso;
- expressions that blend over about four frames.

Keep it quiet: one clear action per beat. Strong faces and two-arm gestures are for real events.
"""
from math import sin, cos, pi, sqrt, exp, atan2, acos, hypot, radians as rad, degrees
from mathutils import Matrix, Quaternion, Vector, Euler
from clockwork import sample, glide
from shapes import box, pivot
import faces
import footwork

THIGH, SHIN, BONE = .784, .768, .738
LOCOMOTION = ('walk', 'run', 'sprint', 'stumble')
CONTACT = ('reach', 'hold', 'point', 'tap')
RIGID = ('fall', 'skid', 'flung')
AIMED = ('punch', 'heave')          # blows with a "hit" time


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def bump(x):
    return sin(pi * x) ** 2 if 0 < x < 1 else 0.0


def spring(x):
    """Step response that first arrives near x = 1, overshoots about 7 % and settles."""
    if x <= 0:
        return 0.0
    z, w = .65, 2.95
    d = w * sqrt(1 - z * z)
    return 1 - exp(-z * w * x) * (cos(d * x) + z / sqrt(1 - z * z) * sin(d * x))


def envelope(t, length, attack=.3, release=.36, first=False, last=False):
    """Gesture weight at t seconds: wind-up, arrive, settle, release, settle."""
    attack, release = min(attack, .45 * length), min(release, .45 * length)
    a = 1.0 if first else spring((t - .22 * attack) / attack) - .09 * bump(t / (.5 * attack))
    b = 0.0 if last else spring((t - (length - release)) / release)
    return a * (1 - b)


def along(keys, x):
    """Eased value of [(x, value), ...] at x."""
    if x <= keys[0][0]:
        return keys[0][1]
    for (a, p), (b, q) in zip(keys, keys[1:]):
        if x < b:
            return p + (q - p) * ease((x - a) / (b - a))
    return keys[-1][1]


# Sitting down: dip, spring up and back onto the seat, settle. Getting up: lean, slide off the edge, land, straighten.
# go = along the floor to the seat, over = up to seat height, push = arms (+ forward for balance, - back to the seat).
SIT = dict(go=[(.2, 0), (.74, 1)], over=[(.24, 0), (.62, 1)], crouch=[(0, 0), (.25, .34), (.5, -.14), (.64, -.16), (.82, .07), (1, 0)],
           lean=[(0, 0), (.26, 20), (.6, 12), (.84, 9), (1, 3)], legs=[(.4, 0), (.82, 1)],
           push=[(0, 0), (.25, .7), (.45, 0), (.6, -.5), (.86, 0)])
RISE = dict(go=[(.12, 1), (.62, 0)], over=[(.4, 1), (.7, 0)], crouch=[(0, 0), (.2, 0), (.4, -.08), (.72, .36), (1, 0)],
            lean=[(0, 3), (.28, 20), (.7, 17), (1, 0)], legs=[(.2, 1), (.62, 0)],
            push=[(0, 0), (.2, -.45), (.45, 0), (.62, .55), (1, 0)])


def turned(a, b, f):
    """Slerp that may go slightly past either end."""
    d = a.inverted() @ b
    if d.w < 0:
        d.negate()
    axis, angle = d.to_axis_angle()
    return a @ Quaternion(axis, angle * f)


def frame_of(*nodes):
    m = Matrix.Identity(4)
    for o in nodes:
        m = m @ Matrix.LocRotScale(o.location, o.rotation_euler, o.scale)
    return m


# ------------------------------------------------------------------ arms
def solve(shoulder, s, hand, pole=None):
    """Shoulder rotation and elbow angle that put the hand at a torso-space point."""
    v = Vector(hand) - shoulder
    if v.length > 1.468:
        v = v.normalized() * 1.468
    d = max(.3, v.length)
    axis = v.normalized()
    n = Vector(pole or (s * .93, .34, -.65))
    n = n - axis * n.dot(axis)
    n.normalize()
    r = sqrt(max(1e-5, BONE * BONE - .25 * d * d))
    first = (axis * (d * .5) + n * r).normalized()
    second = (axis * (d * .5) - n * r).normalized()
    z = -first
    y = -(second - first * first.dot(second)).normalized()
    return Matrix((y.cross(z), y, z)).transposed().to_quaternion(), -first.angle(second)


# Hand positions in torso space for side +1; x mirrors with the side. Optional second value: elbow pole.
HANDS = {
    'talk': ((.80, -.94, .72), None), 'explain': ((1.08, -.94, .84), None),
    'shrug': ((1.50, -.66, .92), (.45, .3, -.85)), 'startle': ((1.16, -.90, 1.02), None),
    'gasp': ((.22, -.98, 1.62), None), 'think': ((.34, -.82, 1.24), None), 'rest_across': ((.04, -.86, .74), None),
    'cross_over': ((.02, -.76, .52), None), 'cross_under': ((.12, -.66, .34), None),
    'hips': ((1.10, -.26, .18), (1, .5, .1)), 'phone': ((.46, -1.02, 1.06), None),
    'facepalm': ((.16, -.93, 1.98), None), 'scratch': ((1.04, -.34, 2.28), (1, .2, 0)),
    'clasp': ((.28, -.90, .56), None), 'tidy': ((.46, -.84, 1.20), None), 'wave': ((1.46, -.46, 2.20), (.9, .1, -.5)),
    'cheer': ((1.36, -.30, 2.52), (.9, .1, -.3)), 'arms_wide': ((1.96, -.70, 1.36), (.5, .2, -.8)),
    'fume': ((1.24, -.22, -.06), (.9, .4, 0)), 'throw': ((1.62, -.78, 1.74), None),
    'snap': ((.72, -1.08, 1.62), None), 'count': ((.60, -1.06, 1.42), None), 'wag': ((.62, -1.10, 1.56), None),
    'plead': ((.34, -1.08, 1.16), None), 'hug': ((.56, -1.18, 1.16), None), 'brace': ((.92, -1.38, 1.20), None),
    'sneak': ((.82, -.92, 1.16), None), 'flinch': ((.50, -.98, 1.72), None), 'balance': ((2.34, -.10, 1.18), None),
    'fall': ((2.0, -.30, 2.20), None),
    # Fights. guard: loose fists at chest height. cock: fist back beside the ribs. blow: full extension.
    'guard': ((.52, -.88, 1.16), (.9, .2, -.7)), 'cock': ((1.22, .34, .98), (.6, 1, .25)), 'blow': ((.30, -1.50, 1.26), (.8, .2, -.6)),
    'lift': ((.74, -.30, 2.74), (1, .1, 0)), 'hurl': ((.62, -1.36, 1.50), (.9, .2, -.5)), 'parry': ((.30, -1.14, 1.50), None),
    'trail': ((.95, -1.16, 1.50), (.8, .2, -.6)),
}


class Pose:
    """Accumulates joint channels; _write() puts them on the rig."""

    def __init__(self, r):
        self.side = r['hip']
        half = r['half']
        self.shoulder = {s: Vector((s * half, 0, 1.315)) for s in (-1, 1)}
        self.arm = {s: [Euler((rad(1.5), rad(-s * 3.2), 0)).to_quaternion(), rad(-9)] for s in (-1, 1)}
        self.shrug = {-1: 0.0, 1: 0.0}                       # shoulder height
        self.torso, self.head, self.hip = [0.0] * 3, [0.0] * 3, [0.0] * 3
        self.chest = 0.0
        self.legs = {}                                       # side -> (hip angle, knee angle, weight), replaces the planted leg
        self.hop = 0.0
        self.aloft = 0.0                                     # 0..1, how far a sitting person has left the footprints

    def swing(self, s, pitch, out, elbow, f=1.0, twist=0.0):
        self.to(s, (Euler((rad(pitch), rad(-s * out), rad(s * twist))).to_quaternion(), rad(elbow)), f)

    def hand(self, s, where, f, late=None, shift=(0, 0, 0)):
        p, pole = HANDS[where] if isinstance(where, str) else (where, None)
        p = (s * (p[0] + shift[0]), p[1] + shift[1], p[2] + shift[2])
        if pole:
            pole = (s * pole[0], pole[1], pole[2])
        self.to(s, solve(self.shoulder[s], s, p, pole), f, late)

    def to(self, s, goal, f, late=None):
        q, e = self.arm[s]
        self.arm[s] = [turned(q, goal[0], f), min(rad(-1), e + (goal[1] - e) * (f if late is None else late))]


# ------------------------------------------------------------------ timing
def clock(w):
    return max(1, w.job['count'] - 1) / w.job['fps']          # seconds per unit of shot time


def short_way(yaw):
    """Keyed yaw where 179 to -179 is a 2 degree turn. Whole spins (360 or more) are left as authored."""
    if not isinstance(yaw, list):
        return yaw
    out = [list(yaw[0])]
    for t, a in yaw[1:]:
        d = a - yaw[len(out) - 1][1]
        if 180 < abs(d) < 360:
            d -= 360 if d > 0 else -360
        out.append([t, out[-1][1] + d])
    return out


def plan_for(w, name, spec, size):
    if getattr(w, 'plan_job', None) is not w.job:
        w.plan_job, w.plans = w.job, {}
    if name not in w.plans:
        n = w.job['count']
        follow = glide if spec.get('glide') else sample
        us = [i / max(1, n - 1) for i in range(n)]
        yaw = short_way(spec.get('yaw', 0))
        acts = spec.get('actions', [])

        def style(u):
            on = [a['kind'] for a in acts if a.get('start', 0) <= u <= a.get('end', 1)]
            if 'sneak' in on:
                return 'sneak'
            return next((k for k in ('sprint', 'run') if k in on), 'walk')
        seed = spec.get('phase', sum(map(ord, str(name))) * .17)
        w.plans[name] = footwork.Plan([list(follow(spec['pos'], u)) for u in us],
                                      [float(sample(yaw, u)) for u in us],
                                      w.job['fps'], size, style, seed, bool(spec.get('glide')))
    return w.plans[name]


def holds(x):
    """A sine squashed into pauses at both ends."""
    return (1 if x > 0 else -1) * ease((abs(x) - .25) / .6)


# ------------------------------------------------------------------ pose
def pose(w, r, spec, u, t, phase, name):
    """Pose one rig. Returns contact tasks (rig, side, action, alpha) for the IK pass."""
    size = r['root'].scale.z
    span = clock(w)
    frame = u * max(1, w.job['count'] - 1)
    plan = plan_for(w, name, spec, size)
    step = plan.at(frame)
    P = Pose(r)
    tasks = []
    ph = spec.get('phase', phase)
    walk = step['weight']
    still = 1 - walk
    calm = spec.get('breath', 1)
    acts = spec.get('actions', [])
    seated = babble = show_phone = 0.0

    # Everyone breathes and shifts weight a little. The planted legs turn the sway into a real lean.
    P.chest += .010 * calm * sin(1.9 * t + ph)
    for s in (-1, 1):
        P.shrug[s] += .010 * calm * sin(1.9 * t + ph - .5)
    sway = sin(.83 * t + 1.7 * ph) * still * calm
    P.hip[0] += .05 * sway
    P.torso[1] -= rad(1.1) * sway
    P.head[1] += rad(.9) * sway
    P.head[2] += rad(1.6) * sin(.57 * t + 2.3 * ph) * still * calm
    P.head[0] += rad(.8) * sin(.71 * t + 1.1 * ph) * still * calm

    # Locomotion: the upper body answers the step clock.
    if walk > 0:
        running = step['style'] in ('run', 'sprint')
        sneaking = step['style'] == 'sneak'
        a = step['angle']
        lead = -sin(a) * step['along']
        late = -sin(a - .38) * step['along']
        pace = min(1.15, .55 + .16 * step['speed'])
        reach = 40 if running else 10 if sneaking else 21 * pace
        for s in (-1, 1):
            elbow = -86 - 10 * s * late if running else -12 - 8 * max(0, -s * late)
            P.swing(s, (6 if running else 1) + s * reach * late, 5 if running else 3.5, elbow, walk)
        P.torso[2] += rad(8 if running else 4.5) * lead * walk
        P.torso[0] += rad(11 if running else 2.2) * walk
        P.torso[1] += rad(1.6) * cos(a) * walk
        P.head[2] -= rad(6 if running else 3.6) * lead * walk
        P.head[0] -= rad(7 if running else 1.2) * walk
        P.hip[0] += .045 * cos(a) * walk
        P.hip[2] -= step['drop']
    P.torso[0] += rad(min(9, .55 * abs(plan.push(frame, 2.5))))      # the torso carries on through a stop

    look = sample(spec.get('look', [0, 0, 0]), u)
    before = sample(spec.get('look', [0, 0, 0]), max(0, u - .08 / span))
    P.head[0] += rad(look[0])
    P.head[1] += rad(look[2])
    P.head[2] += rad(look[1])
    P.torso[2] += rad(before[1]) * .12
    P.torso[0] += rad(sample(spec.get('lean', 0), u))

    for a in acts:
        kind = a['kind']
        s = a.get('side', 1)
        start, end = a.get('start', 0), a.get('end', 1)
        if kind in ('walk', 'run', 'sprint'):
            continue
        first, last = start <= 0, end >= 1 or a.get('hold', False)
        tau, length = (u - start) * span, max(.04, (end - start) * span)
        if tau < 0 or (not last and tau > length + .5):
            continue
        amount = sample(a.get('amount', 1), u)
        quick = 1 / max(.3, a.get('rate', 1))
        slow = kind in CONTACT or kind in ('sit', 'kneel', 'crouch', 'stoop')
        A, R = ((.46, .42) if slow else (.30, .36))
        A, R = A * quick, R * quick
        e = amount * envelope(tau, length, A, R, first, last)
        l = amount * envelope(tau - .045, length, A, R, first, last)      # elbows trail
        h = amount * envelope(tau - .07, length, A, R, first, last)       # head and torso trail further
        q = max(0.0, min(1.0, tau / length))
        beat = tau * a.get('rate', 1)
        both = (-1, 1)

        if kind in ('support', 'embrace'):
            f = max(0, min(1, e))
            tasks += [(r, 0, a, f)] if kind == 'support' else [(r, j, a, f) for j in both]
        elif kind in ('guard', 'stagger'):
            if kind == 'guard':
                for j in both:
                    P.hand(j, 'guard', e, l, (0, -.14 if j == s else .06, .05 * sin(2.4 * t + j)))
                P.hip[2] -= (.10 + .02 * sin(4.8 * t)) * e
                P.torso[0] += rad(7 * h)
                P.torso[2] += rad(14 * s * h)
                P.head[2] -= rad(12 * s * h)
            else:                                               # a hit that lands: the head goes first
                k = amount * bump((tau - .02) / .42)
                P.torso[0] -= rad(16 * k)
                P.head[0] -= rad(15 * amount * bump(tau / .34))
                P.torso[2] += rad(12 * s * k)
                P.hip[1] += .16 * k
                for j in both:
                    P.hand(j, 'balance', .55 * k)
        elif kind in AIMED:
            blow(P, a, kind, s, u, span, start, end, last, amount, tasks, r)
        elif kind == 'flurry':
            # Alternating blows, `rate` a second. A deflect with the same start and rate answers each one.
            k = tau * a.get('rate', 4)
            for j in both:
                f = jab(k, j)
                P.hand(j, 'guard', e * (1 - f))
                P.hand(j, 'blow', e * f, None, (-.10, 0, .18 * sin(2.1 * floor_(k))))
            P.torso[2] += rad(26 * (jab(k, -1) - jab(k, 1))) * e
            P.torso[0] += rad(13 * e)
            P.hip[2] -= .12 * e
            P.head[2] -= rad(20 * (jab(k, -1) - jab(k, 1))) * e
        elif kind == 'deflect':
            # One relaxed hand turns each blow aside, left then right, with a small flick.
            k = tau * a.get('rate', 4)
            n = floor_(k + .12)
            f = ease((k + .12 - n) / .34)
            x0, x1 = (-.34 if n % 2 else .62), (.62 if n % 2 else -.34)
            P.hand(s, 'parry', e, l, (x0 + (x1 - x0) * f, -.10 * bump((k + .12 - n) / .5), .22 * sin(2.1 * n) * f))
            P.torso[2] += rad(5 * (1 if n % 2 else -1) * f * s) * e
        elif kind == 'flung':
            # Folded round the blow: hips lead, arms, legs and head trail behind.
            for j in both:
                P.hand(j, 'trail', e, None, (.06 * sin(23 * t + j), 0, .10 * sin(19 * t + 2 * j)))
                P.legs[j] = (rad(-62 + 9 * j + 5 * sin(21 * t + j)), rad(16), min(1, e))
            P.torso[0] += rad(30 * e)
            P.head[0] += rad(16 * e)
        elif kind in CONTACT:
            f = max(0.0, min(1.0, e))
            if kind == 'tap':
                f *= 1 - ease((q - .52) / .4)
            b = dict(a)
            if isinstance(a['target'], list) and isinstance(a['target'][0], list):
                b['target'] = sample(a['target'], u)
            tasks.append((r, s, b, f))
            P.torso[2] -= rad(5 * s * e)
            P.shrug[s] += .05 * e
        elif kind == 'grip':
            # Hand held at a torso-space point (offset), so it travels with the body.
            P.to(s, solve(P.shoulder[s], s, a.get('offset', (s * .24, -1.0, .78)), a.get('pole')), e, l)
        elif kind == 'sit' and 'offset' in a:
            # Sit down from a standing mark and get up again. offset = the seat from that mark, body axes:
            # [sideways, behind, seat height above the floor]. Feet keep their marks until they leave the ground.
            (bx, by, top), move = [v / size for v in a['offset']], min(.95 * quick, .45 * length)
            down = 1.0 if first else tau / move
            up = 0.0 if last else (tau - (length - move)) / (move * .95)
            way = SIT if up <= 0 else RISE
            go, crouch, over, lean, g, push = (along(way[k], down if up <= 0 else up) for k in ('go', 'crouch', 'over', 'lean', 'legs', 'push'))
            P.hip[0] += bx * go
            P.hip[1] += by * go
            P.hip[2] += (top - 1.36) * over - crouch
            P.torso[0] += rad(lean)
            P.head[0] -= rad(lean * .55)
            P.aloft = max(P.aloft, g, go)
            for j in both:
                P.legs[j] = (rad(-90), rad(64 + 5 * g * sin(1.1 * t + ph + j)), g)
                P.swing(j, -27, 3, -38, g * (1 - abs(push)), -8)
                P.swing(j, -42 if push > 0 else 30, 8, -22, abs(push))
        elif kind == 'sit':
            seated = max(seated, e)
            for j in both:
                P.legs[j] = (rad(-90), rad(64 + 5 * sin(1.1 * t + ph + j)), min(1, e))
                P.swing(j, -27, 3, -38, e, -8)
            P.hip[2] -= 1.36 * e
            P.torso[0] += rad(3 * e)
            if 0 < e < 1:
                P.hip[2] += .22 * bump(e)
                P.torso[0] += rad(16) * bump(e)
        elif kind == 'kneel':
            for j in both:
                hip, knee = (-83, 81) if j == s else (-4, 96)
                P.legs[j] = (rad(hip), rad(knee), min(1, e))
            P.hip[2] -= .878 * e
            P.torso[0] += rad(6 * e)
        elif kind == 'crouch':
            P.hip[2] -= .52 * e
            P.hip[1] += .10 * e
            P.torso[0] += rad(22 * e)
            P.head[0] -= rad(14 * e)
        elif kind == 'stoop':                                   # reach the ground: deep knees, folded torso
            P.hip[2] -= .88 * e
            P.hip[1] += .30 * e
            P.torso[0] += rad(50 * l)
            P.head[0] -= rad(26 * h)
            for j in both:
                P.swing(j, -46, 6, -20, e)
        elif kind == 'talk':
            # Small one-hand beats in a speech rhythm; the other hand stays down.
            k = beat * 1.25 + ph
            accent = max(0, sin(2 * pi * k * .62)) ** 2
            f = .45 + .55 * ease(.5 + .9 * sin(2 * pi * k * .23 + .8))
            P.hand(s, 'talk', e * f, l * f, (.10 * sin(k * 2.1), 0, .16 * accent))
            P.head[0] += rad(3.2 * accent * h)
            P.head[2] += rad(2.5 * sin(k * 1.7) * h)
            P.torso[0] += rad(2.0 * h)
            babble = max(babble, e)
        elif kind == 'explain':
            k = beat * 1.1
            for j in both:
                P.hand(j, 'explain', e, l, (.12 * bump((k % 1.0) / .7), 0, .10 * bump(((k + .06 * j) % 1.0) / .7)))
            P.torso[0] += rad(3 * h)
            babble = max(babble, e)
        elif kind == 'chat':
            # Background pairs take turns: side 1 starts talking while side -1 listens and nods.
            k = (t * .31 * a.get('rate', 1) + (0 if s == 1 else .5)) % 1
            says = ease((k - .04) / .10) * (1 - ease((k - .44) / .10))
            c = t * 1.3 + ph
            P.hand(1 if sin(ph * 5) > 0 else -1, 'talk', says * .9 * e, None, (.1 * sin(c * 2), 0, .16 * max(0, sin(c * 3.9)) ** 2))
            P.head[0] += rad(3.5 * says * max(0, sin(c * 3.9)) ** 2 * e)
            P.head[0] += rad(6 * (1 - says) * bump((k - .62) / .16) * e)
            babble = max(babble, says * e)
        elif kind == 'shrug':
            for j in both:
                P.hand(j, 'shrug', .92 * e, .92 * l)
                P.shrug[j] += .12 * e
            P.head[1] += rad(7 * s * h)
            P.head[0] += rad(3 * h)
        elif kind in ('startle', 'react'):
            # Dip, recoil, then ease down to a guarded stance.
            k = amount * (1.0 if kind == 'startle' else .55)
            settle = 1 - .45 * ease((tau - .45) / .6)
            hit = k * (bump(tau / .16) if not first else 0)
            go = k * spring((tau - .09) / .17) * (1 - (0 if last else spring((tau - length + .4) / .4)))
            P.hip[2] -= .10 * hit
            P.hop += .16 * k * bump((tau - .10) / .24)
            P.torso[0] += rad(7 * hit - 13 * go * settle)
            P.head[0] += rad(6 * hit - 5 * go * settle)
            P.hip[1] += .10 * go * settle
            for j in both:
                P.hand(j, 'startle', min(1.08, go * (.62 + .38 * settle)), None, (.04 * j * s, 0, .16 - .5 * (1 - settle)))
                P.shrug[j] += .09 * go * settle
        elif kind == 'flinch':
            for j in both:
                P.hand(j, 'flinch', e, l)
                P.shrug[j] += .08 * e
            P.head[0] += rad(13 * h)
            P.torso[0] -= rad(9 * h)
            P.head[2] += rad(16 * s * h)
        elif kind == 'fume':
            shake = sin(tau * 41) * .5 + sin(tau * 57) * .5
            for j in both:
                P.hand(j, 'fume', e, l, (0, .012 * shake, 0))
                P.shrug[j] += .085 * e
            P.torso[0] += rad(8 * h)
            P.head[0] += rad(4 * h + .6 * shake * e)
        elif kind == 'throw_hands':
            # Frustration: hands fly up, then slap down.
            up = amount * spring((tau - .05) / .22) * (1 - ease((tau - .42) / .13))
            slap = amount * bump((tau - .50) / .30)
            for j in both:
                P.hand(j, 'throw', up)
                P.shrug[j] += .09 * up - .03 * slap
            P.head[0] += rad(9 * slap - 10 * up)
            P.torso[0] += rad(6 * slap - 5 * up)
            P.hip[2] -= .05 * slap
        elif kind == 'look_around':
            # Look one way, hold, look the other way, hold. Head leads, shoulders trail.
            c = (0, -1, -1, 1, 1, 0)
            ks = (0, .16, .40, .62, .86, 1)

            def track(x):
                x = max(0, min(1, x))
                i = next((i for i in range(5) if x <= ks[i + 1]), 4)
                return c[i] + (c[i + 1] - c[i]) * ease((x - ks[i]) / (ks[i + 1] - ks[i]))
            P.head[2] += rad(40 * s * track(q)) * amount
            P.torso[2] += rad(9 * s * track(q - .08 / length)) * amount
            P.head[0] += rad(3 * h)
            P.hip[0] += .05 * s * track(q - .12 / length) * amount
        elif kind in ('snap', 'count', 'wave', 'wag', 'tidy'):
            d = {'snap': (0, 0, -.26 * exp(-((q - .4) / .07) ** 2)),
                 'count': (0, 0, .10 * bump((beat * 1.6) % 1)),
                 'wave': (.20 * sin(2 * pi * 1.7 * beat), 0, .03 * cos(4 * pi * 1.7 * beat)),
                 'wag': (.14 * sin(2 * pi * 2 * beat), 0, 0),
                 'tidy': (.05 * sin(2 * pi * 1.1 * beat), 0, .08 * sin(2 * pi * .9 * beat))}[kind]
            P.hand(s, kind, e, l, d)
            P.shrug[s] += .05 * e
            P.torso[1] -= rad(2 * s * e)
            if kind == 'wave':
                P.head[1] -= rad(4 * s * h)
        elif kind == 'brace':
            for j in both:
                P.hand(j, 'brace', e, l)
            P.torso[0] -= rad(5 * e)
            P.hip[1] += .12 * e
        elif kind == 'tug':
            # Wind up towards the rope, then lean back on the heels; about one pull a second.
            k = (beat * .95) % 1
            pull = ease((k - .16) / .24) * (1 - ease((k - .62) / .3))
            give = bump(k / .18)
            P.hip[1] += (.06 + .17 * pull - .05 * give) * e
            P.hip[2] -= (.12 + .07 * pull) * e
            P.torso[0] += rad((-5 - 13 * pull + 7 * give) * e)
            P.head[0] += rad((4 + 5 * pull) * e)
            for j in both:
                P.hand(j, (.20, -1.10 + .24 * pull - .06 * give, .74) if j == s else (.16, -.92 + .22 * pull, .56), e, l)
        elif kind in ('balance', 'fall', 'skid', 'hug', 'plead', 'clasp', 'clap', 'cheer', 'arms_wide', 'gasp', 'sneak', 'hips'):
            for j in both:
                where, d = {'skid': 'balance', 'clap': 'clasp'}.get(kind, kind), (0, 0, 0)
                if kind == 'clap':
                    d = (.20 * (.5 + .5 * sin(2 * pi * 3.0 * beat)), -.12, .56)
                elif kind == 'cheer':
                    d = (.06 * sin(2 * pi * 1.5 * beat), 0, -.16 * (.5 - .5 * cos(2 * pi * 1.5 * beat)))
                elif kind == 'balance':
                    d = (0, 0, .22 * j * sin(2 * pi * .9 * beat))
                elif kind == 'sneak':
                    d = (0, 0, .05 * j * sin(step['angle']) * walk)
                P.hand(j, where, e, l, d)
            if kind == 'cheer':
                P.hop += .14 * max(0, sin(2 * pi * 1.5 * beat)) * e
                P.head[0] -= rad(8 * h)
            elif kind == 'arms_wide':
                P.head[0] -= rad(4 * h)
                P.torso[0] -= rad(5 * h)
                P.chest += .02 * e
            elif kind == 'sneak':
                P.torso[0] += rad(14 * e)
                P.head[0] -= rad(8 * h)
                P.hip[2] -= .12 * e * still
            elif kind == 'gasp':
                for j in both:
                    P.shrug[j] += .05 * e
                P.torso[0] -= rad(4 * h)
            elif kind == 'hips':
                P.torso[0] -= rad(2 * h)
                P.hip[0] += .05 * s * h
            elif kind == 'skid':
                P.torso[0] -= rad(21 * e)
            elif kind == 'fall':
                P.legs[1], P.legs[-1] = (-.55, .3, e), (.1, .74, e)
        elif kind == 'cross':
            P.hand(s, 'cross_over', e, l)
            P.hand(-s, 'cross_under', e, l)
            P.torso[0] -= rad(2.5 * h)
        elif kind in ('think', 'facepalm', 'phone', 'scratch'):
            rub = (.05 * sin(2 * pi * 1.8 * beat), 0, .05 * cos(2 * pi * 1.8 * beat)) if kind == 'scratch' else (0, 0, 0)
            P.hand(s, kind, e, l, rub)
            if kind == 'think':
                P.hand(-s, 'rest_across', e, l)
                P.head[0] += rad(4 * h)
                P.head[1] -= rad(5 * s * h)
            elif kind == 'facepalm':
                P.head[0] += rad(17 * h)
                P.torso[0] += rad(7 * h)
            elif kind == 'scratch':
                P.head[1] += rad(7 * s * h)
                P.head[0] += rad(3 * h)
            else:
                P.head[0] += rad(17 * h)
                P.head[2] += rad(9 * s * h)
                show_phone = max(show_phone, e)
                handset(r, s)
        elif kind == 'nod':
            n = min(3, max(1, round(length / .42)))
            P.head[0] += rad(11 * amount * sum(bump((tau - i * .40) / .42) * .72 ** i for i in range(n)))
        elif kind == 'shake':
            fade = envelope(tau, length, .12, .3, first, last)
            P.head[2] += rad(15 * amount * fade * sin(2 * pi * 1.55 * beat) * (1 - .35 * q))
            P.head[0] += rad(2 * fade)
        elif kind == 'roll_eyes':
            P.head[0] -= rad(12 * bump(q) * amount)
            P.head[1] += rad(9 * bump(q) * amount)
        elif kind == 'gulp':
            P.head[0] += rad(5 * bump(q) * amount)
            P.chest += .05 * bump(q) * amount
        elif kind == 'yawn':
            P.head[0] -= rad(20 * bump(q) * amount)
        elif kind in ('laugh', 'cry', 'shiver', 'tremble'):
            hz, dz, tip = {'laugh': (3.1, .035, -5), 'cry': (2.2, .025, 12), 'shiver': (9, .008, 5), 'tremble': (8, .006, 3)}[kind]
            P.chest += dz * abs(sin(pi * hz * beat)) * e
            P.head[0] += rad((tip + 2.2 * sin(2 * pi * hz * beat)) * e)
            for j in both:
                P.shrug[j] += dz * 1.2 * abs(sin(pi * hz * beat - .4)) * e
        elif kind == 'stumble':
            P.torso[0] += rad(17 * bump(q))
            P.torso[1] += rad(9 * bump(q))
            P.hip[2] -= .12 * bump(q)
        elif kind == 'speak':
            babble = max(babble, e)
        elif kind == 'idle':
            # Background waiting: an unhurried glance to each side and a bigger weight shift.
            P.head[2] += rad(22 * holds(sin(.46 * t + 2.9 * ph))) * e * still
            P.hip[0] += .05 * sin(.4 * t + ph) * e * still
        else:
            raise ValueError(kind)
    if 'phone' in r:
        r['phone'].scale = (1, 1, 1) if show_phone > .2 else (.001,) * 3

    loose = any(a['kind'] in RIGID and a.get('start', 0) <= u <= a.get('end', 1) for a in acts)
    _write(r, P, plan, step, frame, rad(sample(spec.get('roll', 0), u)), size, planted=seated < .999 and not loose,
           tumble=rad(sample(spec.get('tumble', 0), u)))
    r['performance'] = dict(name=name, frame=frame, spec=spec, u=u, t=t, phase=ph, babble=max(0, min(1, babble)), span=span)
    return tasks


def floor_(x):
    return int(x // 1)


def jab(k, side):
    """0..1 extension of one fist in a flurry: even beats are +1, odd beats -1. Fast out, slower back."""
    out = 0.0
    n = floor_(k)
    for beat in (n - 1, n, n + 1):
        if beat >= 0 and (1 if beat % 2 == 0 else -1) == side:
            x = k - beat
            out = max(out, ease((x + .34) / .34) if x < 0 else 1 - ease((x - .10) / .62))
    return out


def blow(P, a, kind, s, u, span, start, end, last, amount, tasks, r):
    """A punch or a two-handed throw that lands exactly at its `hit` time.

    The wind-up fills the time before the hit and keeps creeping backwards; the strike itself takes two or three
    frames and is led by the hips; the body carries on through, holds, then recovers."""
    hit = a['hit']
    before, after = (u - hit) * span, (end - hit) * span          # seconds
    load = max(.12, (hit - start) * span - .11)                   # seconds of wind-up
    x = before + .11 + load                                       # seconds since the start
    back = ease(x / min(load, .42)) * (.86 + .14 * min(1, max(0, x / load)))
    if start <= 0:
        back = .86 + .14 * min(1, max(0, x / load))               # the shot opens on the loaded fist
    go = ease((before + .11) / .11)                               # arm
    lead = ease((before + .16) / .13)                             # hips and shoulders go first
    over = exp(-max(0, before) * 7) * sin(min(pi, max(0, before) * 16))
    rest = 1 if last else 1 - ease((before - (after - .42)) / .42)
    w_, g, t_ = amount * back * (1 - go) * rest, amount * go * rest, amount * back * (1 - lead) * rest
    c = amount * lead * rest
    if kind == 'heave':
        for j in (-1, 1):
            P.hand(j, 'lift', amount * back * rest * (1 - go))
            P.hand(j, 'hurl', g)
        P.torso[0] += rad(-20 * t_ + (26 + 8 * over) * c)
        P.head[0] += rad(8 * t_ - 12 * c)
        P.hip[2] -= .10 * t_ + .14 * c
        P.hip[1] += .14 * t_ - .26 * c
        return
    P.hand(-s, 'guard', amount * max(back, go) * rest, None, (0, .10 * c, 0))
    P.hand(s, 'cock', w_)
    P.hand(s, 'blow', g)
    P.torso[2] += rad(s * (-44 * t_ + (34 + 9 * over) * c))
    P.torso[0] += rad(-7 * t_ + (15 + 6 * over) * c)
    P.head[2] -= rad(s * (-36 * t_ + 28 * c))
    P.hip[2] -= .15 * t_ + .20 * c
    P.hip[1] += .20 * t_ - .34 * c
    if 'target' in a and g > 0:
        b = dict(a)
        if isinstance(a['target'], list) and isinstance(a['target'][0], list):
            b['target'] = sample(a['target'], u)
        tasks.append((r, s, b, max(0.0, min(1.0, g))))


def handset(r, s):
    if 'phone' not in r:
        p = r['phone'] = pivot('Phone', (-.1 * s, -.16, .30), r['arms'][s][2], rot=(58, 0, 0))
        box('Handset', (0, 0, 0), (.34, .06, .62), '15171C', .03, p)
        box('Screen', (0, .035, 0), (.29, .01, .54), '5E8CC0', 0, p, g=.5)


# ------------------------------------------------------------------ rig output
def _write(r, P, plan, step, frame, roll, size, planted, tumble=0.0):
    root, body, neck = r['root'], r['body'], r['neck']
    x, y, z = plan.place(frame)
    yaw = rad(plan.heading(frame))
    feet = step['feet']
    if planted and P.hop < .02 and P.aloft < .02:
        # Lower the pelvis until both standing legs can reach their footprints.
        limit = 9.0
        for s, f in feet.items():
            if f['planted']:
                a, b = s * P.side + P.hip[0], P.hip[1]
                dx = (f['x'] - x) / size - (cos(yaw) * a - sin(yaw) * b)
                dy = (f['y'] - y) / size - (sin(yaw) * a + cos(yaw) * b)
                limit = min(limit, sqrt(max(.2, 1.546 ** 2 - dx * dx - dy * dy)) + footwork.ANKLE + rise(f['pitch'])
                            + (f['z'] - z) / size - footwork.HIP)
        P.hip[2] = min(P.hip[2], limit)
    ox = cos(yaw) * P.hip[0] - sin(yaw) * P.hip[1]
    oy = sin(yaw) * P.hip[0] + cos(yaw) * P.hip[1]
    root.location = (x + ox * size, y + oy * size, z + (P.hip[2] + P.hop) * size)
    root.rotation_euler = (0, roll, yaw)
    if tumble:
        # Pitch the whole body about the hips (+ = over backwards), for falls and flights. `pos` stays below the hips.
        root.rotation_euler = (-tumble, roll, yaw)
        middle = Vector((0, 0, 1.75 * size))
        root.location += middle - root.rotation_euler.to_matrix() @ middle
    body.location = (0, 0, 1.72 + P.chest)
    body.rotation_euler = P.torso
    neck.rotation_euler = P.head
    for s in (-1, 1):
        arm, elbow, hand = r['arms'][s]
        arm.location = P.shoulder[s] + Vector((0, 0, P.shrug[s]))
        arm.rotation_euler = P.arm[s][0].to_euler()
        elbow.rotation_euler = (P.arm[s][1], 0, 0)
        hand.rotation_euler = (0, 0, 0)
    inverse = frame_of(root).inverted()
    spin = root.rotation_euler.to_quaternion().inverted()
    for s in (-1, 1):
        hip, knee, ankle = r['legs'][s]
        f = feet[s]
        if planted:
            # Roll over the toe (pitch up) or the heel (pitch down) instead of through the floor.
            p, a = rad(f['pitch']), rad(f['yaw'])
            pivot_ = .50 if p > 0 else -.32
            back = pivot_ * cos(p) - footwork.ANKLE * sin(p) - pivot_
            goal = Vector((f['x'] - sin(a) * back * size, f['y'] + cos(a) * back * size,
                           f['z'] + (footwork.ANKLE + rise(f['pitch']) + f['lift'] + P.hop) * size))
            q1, k1 = leg(inverse @ goal - hip.location, a - yaw)
            sole = spin @ Quaternion((0, 0, 1), a) @ Quaternion((1, 0, 0), p)
        else:
            q1, k1, sole = Quaternion(), rad(2), Quaternion((0, 0, 1), rad(5 * s))
        if s in P.legs:
            a1, a2, g = P.legs[s]
            g = max(0, min(1, g))
            q1 = turned(q1, Quaternion((1, 0, 0), a1), g)
            k1 += (a2 - k1) * g
            sole = turned(sole, Quaternion((1, 0, 0), a1 + a2 + rad(12)), g)
        hip.rotation_euler = q1.to_euler()
        knee.rotation_euler = (k1, 0, 0)
        ankle.rotation_euler = ((q1 @ Quaternion((1, 0, 0), k1)).inverted() @ sole).to_euler()


def rise(pitch):
    """Extra ankle height when a flat foot rolls over its toe or heel."""
    p = rad(abs(pitch))
    return footwork.ANKLE * (cos(p) - 1) + (.50 if pitch > 0 else .32) * sin(p)


def leg(v, yaw):
    """Hip rotation and knee angle that put the ankle at v (hip space). The knee bends forwards."""
    yaw = max(-.6, min(.6, (yaw + pi) % (2 * pi) - pi))
    c, s = cos(-yaw), sin(-yaw)
    v = Vector((c * v.x - s * v.y, s * v.x + c * v.y, v.z))
    d = max(.45, min(THIGH + SHIN - .002, v.length))
    knee = acos(max(-1, min(1, (d * d - THIGH ** 2 - SHIN ** 2) / (2 * THIGH * SHIN))))
    side = atan2(-v.x, -v.z)
    chain = atan2(SHIN * sin(knee), THIGH + SHIN * cos(knee))
    pitch = atan2(v.y, hypot(v.x, v.z)) - chain
    return Euler((pitch, side, yaw)).to_quaternion(), knee


# ------------------------------------------------------------------ attention and face
def direct(w, r, seek):
    """Second pass, once every body is placed: gaze, blink and expression."""
    info = r.get('performance')
    if not info:
        return
    spec, u, t, span, ph = info['spec'], info['u'], info['t'], info['span'], info['phase']
    eyes = [0.0, 0.0]
    flick = 0.0
    gaze = spec.get('gaze')
    if gaze is not None:
        keys = gaze if isinstance(gaze, list) and gaze and isinstance(gaze[0], list) else [[0, gaze]]
        inverse = frame_of(r['root'], r['body']).inverted()
        eye_line = Vector((0, 0, 1.629 + .6))

        def aim(key):
            if key in (None, 'ahead'):
                return Vector((0, 0))
            v = inverse @ seek(key) - eye_line
            return Vector((degrees(atan2(v.x, -v.y)), -degrees(atan2(v.z, hypot(v.x, v.y)))))
        k = max([i for i, g in enumerate(keys) if g[0] <= u + 1e-9], default=0)
        now = aim(keys[k][1])
        was = aim(keys[k - 1][1]) if k else now
        since = (u - keys[k][0]) * span if k else 9
        far = abs(now.x - was.x)
        head = was.lerp(now, 1) if since > 3 else was + (now - was) * arrive((since - .05) / (.20 + .0022 * far))
        eye = was.lerp(now, ease(since / .09))
        yaw = max(-64, min(64, head.x * .84))
        # Eyes do most of a downward glance: tipping the head hides the face behind the fringe.
        pitch = max(-30, head.y * .8) if head.y < 0 else min(15, head.y * .5)
        r['neck'].rotation_euler.z += rad(yaw * .88)
        r['neck'].rotation_euler.x += rad(pitch)
        r['body'].rotation_euler.z += rad(yaw * .12)
        eyes = [max(-1, min(1, (eye.x - yaw) / 30)), max(-1, min(1, (pitch - eye.y) / 24))]
        if k and far > 22:
            flick = bump((since - .01) / .17)
    face = expression(spec, u, span)
    if spec.get('blink', True):
        flick = max(flick, blink(t, ph))
    face['eye'] *= 1 - .95 * flick
    # Mouth: lip sync when the audio drives this character, light generic chatter when they talk on screen.
    track = w.job.get('mouth')
    if spec.get('speech') and track:
        speak(face, *track[min(len(track) - 1, round(t * w.job['fps']))], 1)
    elif info['babble'] > .02:
        c = t + ph
        a = max(0, .55 * sin(c * 19) + .45 * sin(c * 12.1 + 1) + .15)
        speak(face, a, 1 + .15 * sin(c * 7), .5 + .5 * sin(c * 9), info['babble'])
    faces.apply(r, face, (.050 * eyes[0], .030 * eyes[1]))


def arrive(x):
    """Head turns: slow out, quick middle, a touch past the target, settle."""
    return 0.0 if x <= 0 else ease(x) + .045 * bump((x - .75) / .9)


def speak(face, opening, width, rounded, f):
    a = opening * f
    face['open'] = max(face['open'] * (1 - .5 * f), .135 * a)
    face['wide'] *= 1 - f * .24 * a * (1 if rounded > .55 else .2) + .05 * f * (width - 1)
    face['round'] = max(face['round'], rounded * .8 * f)
    face['curve'] *= 1 - .4 * a
    if a > .3 and rounded < .6:
        face['teeth'] = max(face['teeth'], .22)


def blink(t, ph):
    """Irregular blinks every 2 to 4 seconds, different for everyone."""
    at = .55 + (ph * 1.37) % 1.9
    k = 0
    while at < t + .2:
        if at <= t < at + .19:
            x = (t - at) / .19
            return ease(x / .34) if x < .34 else 1 - ease((x - .42) / .58)
        k += 1
        at += 2.0 + 2.2 * (.5 + .5 * sin(k * 12.9898 + ph * 78.233))
    return 0.0


BROW = ('lift', 'slope', 'asym', 'lid', 'low', 'tilt', 'eye', 'arc')


def expression(spec, u, span):
    """Blended face channels. Brows and lids lead, the mouth follows about two frames later."""
    face = spec.get('face', 'neutral')
    if isinstance(face, str):
        return dict(faces.FACE[face])
    k = max([i for i, f in enumerate(face) if f[0] <= u + 1e-9], default=0)
    now = faces.FACE[face[k][1]]
    if not k:
        return dict(now)
    was = faces.FACE[face[k - 1][1]]
    since = (u - face[k][0]) * span
    if since > 1:
        return dict(now)
    a = faces.blend(was, now, spring((since + .02) / .13))
    b = faces.blend(was, now, spring((since - .05) / .15))
    out = {key: (a if key in BROW else b)[key] for key in a}
    for key in ('open', 'teeth', 'round', 'lid', 'low', 'arc'):
        out[key] = max(0.0, out[key])
    return out
