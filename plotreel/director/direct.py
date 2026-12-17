"""The automatic director: a checked story plus the length of every spoken line become staged shots.

Rules here decide marks, timing, acting, gaze and cameras. There is no code for any particular story. Every cut gets
several ranked cameras; the renderer looks at the real set and keeps the best one that can see the faces.
"""
import copy, math, random
from math import sin, cos, atan2, degrees, radians, hypot
from . import cinema, crowd
from .vocabulary import PLACES, THINGS, FEELINGS, VERBS, HEIGHTS, CROWD, A
import townplan as T

ROOM_GAP = 400.0                                     # stage/rooms.py builds room number n at x = n * 400
SEAT = .85                                           # seat height of the chairs and benches the director brings in
SIT = [0, 2.5, SEAT]                                 # the seat seen from a standing mark: sideways, behind, up
TABLE = 2.0                                          # height of the small table that holds things nobody carries
STAND = [(-1.85, 0), (1.85, 0), (.15, 2.7), (-4.5, 1.9), (4.6, 2.2)]
FRONT = STAND[:2]
LENS = {'wide': 24, 'two': 34, 'over': 34, 'close': 50, 'low': 24, 'high': 28, 'detail': 50}
SIZE = {'wide': .45, 'two': .62, 'over': .85, 'close': 1.18, 'low': .62, 'high': .50}      # body height as a share of the frame
CAPTION = -.36                                       # faces stay above this line of the frame


class _Town:
    """The town layout, worked out once: otherwise it is rebuilt for every camera that is tried."""
    def __getattr__(self, name):
        value = getattr(T, name)
        if callable(value) and name in ('street_trees', 'lamps', 'houses', 'shops', 'plaza_furniture', 'park_features', 'bus_stops'):
            kept = value()
            value = lambda: kept
        setattr(self, name, value)
        return value


TOWN = _Town()


def facing(a, b):
    return degrees(atan2(b[0] - a[0], -(b[1] - a[1])))


def turn(a, b):
    return (b - a + 180) % 360 - 180


class Place:
    """Local coordinates of a place: u to the right, v away from the camera."""
    def __init__(self, key, rooms):
        d = PLACES[key]
        x, y, z = d['at']
        self.key, self.town, self.h, self.life, self.box = key, d['set'] == 'town', d['heading'], d.get('crowd', 0), d['camera']
        self.at = (x + (0 if self.town else rooms[key] * ROOM_GAP), y, z)
        self.side = 10 if self.town else min(10, d['size'][0] / 2 - abs(x) - 2)
        a = radians(self.h)
        self.f, self.r = (sin(a), cos(a)), (cos(a), -sin(a))

    def world(self, u, v, z=0.0):
        return [round(self.at[0] + u * self.r[0] + v * self.f[0], 3), round(self.at[1] + u * self.r[1] + v * self.f[1], 3), round(self.at[2] + z, 3)]

    def local(self, x, y):
        dx, dy = x - self.at[0], y - self.at[1]
        return dx * self.r[0] + dy * self.r[1], dx * self.f[0] + dy * self.f[1]


class Body:
    """One person during one scene: where they are and what they are doing between beats."""
    def __init__(self, name, spec):
        self.name, self.size = name, HEIGHTS[spec['height']]
        self.here, self.walks, self.sitting, self.uv, self.feel = False, False, False, None, 'calm'

    def head(self):
        return 4.45 * self.size + (SEAT - 1.36 * self.size if self.sitting else 0)


# ------------------------------------------------------------------ cameras
def look(eye, aim, lens):
    """Project world points with a vertical 9:16 camera. Returns f(point) -> (x, y, depth) with x, y in -1..1."""
    d = [aim[k] - eye[k] for k in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    d = [v / n for v in d]
    m = hypot(d[0], d[1]) or 1
    r = [d[1] / m, -d[0] / m, 0]
    u = [r[1] * d[2], -r[0] * d[2], r[0] * d[1] - r[1] * d[0]]
    tv = 18 / lens
    th = tv * .5625

    def f(p):
        q = [p[k] - eye[k] for k in range(3)]
        z = sum(q[k] * d[k] for k in range(3))
        if z < .3:
            return 9, 9, z
        return sum(q[k] * r[k] for k in range(3)) / z / th, sum(q[k] * u[k] for k in range(3)) / z / tv, z
    return f


def cameras(place, shot, main, focus, bodies, spans, floor, before, rng, size=1.0):
    """Ranked cameras for one cut. spans: name -> [(x, y, face direction, head height) at start, middle, end of the cut]."""
    out = []
    people = [n for n in focus if n in spans]
    if shot == 'close':
        people = [main]
    mid = [spans[n][1] for n in people]
    cx, cy = sum(p[0] for p in mid) / len(mid), sum(p[1] for p in mid) / len(mid)
    top = max(p[3] for n in people for p in spans[n])
    tall = max(bodies[n].size for n in people if n in bodies) * 5.12
    for dh in (-62, -48, -34, -20, -8, 8, 20, 34, 48, 62) + ((-130, -110, -90, -75, 75, 90, 110, 130) if place.town and shot in ('close', 'over') else ()):
        h = place.h + dh
        dx, dy = cinema._dir(h)
        rx, ry = dy, -dx
        lens = LENS[shot]
        options = []
        if shot == 'over':
            other = next((n for n in people if n != main and n in bodies), None)
            if other is None:
                continue
            if dh in (-8, 8):
                a, b = spans[main][1], spans[other][1]
                if hypot(a[0] - b[0], a[1] - b[1]) < 3.0:
                    continue
                e = cinema.shoulder((a[0], a[1], floor), (b[0], b[1], floor), side=1 if dh > 0 else -1, height=min(b[3] - floor + .7, 6.2), aim=(a[3] - floor) * .86,
                                    head=1.0 * bodies[other].size, move='push', amount=.05)
                options.append((e['from'][:3], e['from'][3:6], 34, e))
        else:
            width = max(abs((p[0] - cx) * rx + (p[1] - cy) * ry) for n in people for p in spans[n][1:]) + (1.25 if shot != 'close' else 1.3) * tall / 5.12
            d = max(tall / SIZE[shot] / size * lens / 36, width / (.5625 * 18 / lens) / .86)
            for lift in {'low': (.2, 1.0), 'wide': (1.2, 2.2), 'high': (1.9, 2.3)}.get(shot, (.95, 1.35)):
                aim_z = floor + (top - floor) * {'two': .70, 'low': .72, 'wide': .55, 'high': .62}.get(shot, 1) - (.42 if shot == 'close' else 0)
                eye_z = floor + (1.0 if shot == 'low' else (top - floor) * lift)
                eye = (cx - dx * d, cy - dy * d, eye_z)
                aim = (cx, cy, aim_z)
                e = cinema._finish({'at': 0, 'from': cinema._entry(eye, aim, lens)}, shot, 'push', {'close': .08, 'wide': .08}.get(shot, .05), eye, aim, lens, None)
                options.append((eye, aim, lens, e))
        for eye, aim, lens, e in options:
            bad = 0.0
            lu, lv = place.local(eye[0], eye[1])
            x0, x1, y0, y1 = place.box
            bad += 3 * (max(0, x0 - lu, lu - x1) + max(0, y0 - lv, lv - y1))
            see = look(eye, aim, lens)
            for n in people:
                for k, (x, y, yaw, hz) in enumerate(spans[n]):
                    px, py, z = see((x, y, hz))
                    bad += 5 * max(0, abs(px) - (.70 if n == main else .86)) + 6 * max(0, (CAPTION if n != 'thing' else -.8) - py) + 5 * max(0, py - .80)
                    if n == 'thing':
                        continue
                    away = abs(turn(yaw, facing((x, y), eye)))
                    limit = (42 if shot == 'close' else 52) if n == main else 85
                    if not (shot == 'over' and n != main):
                        bad += (max(0, away - limit) / 22) ** 2 * (1 if n == main else .3)
                    for o, track in spans.items():                        # another body in front of this face
                        if o == n:
                            continue
                        ox, oy, oz = see((track[k][0], track[k][1], track[k][3] - .5))
                        if .3 < oz < z - .4:
                            r = (.95 * bodies[o].size if o in bodies else .9) / oz / (18 / lens * .5625)
                            if o == 'thing':
                                ox, oy, oz = see(track[k][:2] + (track[k][3],))
                                chest = see((x, y, hz - 1.7))
                                bad += 2.0 * max(0, 1 - abs(ox - px) / r) * (oy > chest[1])
                                continue
                            bad += 3.2 * (max(0, 1 - abs(ox - px) / r) if track[k][3] > (hz - (eye[2] - hz) * .1) - 1.4 else 0)
            got = tall / (36 * math.dist(eye, aim) / lens)
            bad += 1.2 * abs(math.log(max(.05, got) / SIZE[shot] / size))
            if place.town:
                bad += 4.0 * bool(cinema.clash(e, TOWN))
            if before and before[0] == shot and before[2] == main:
                bad += .8 + (.8 if abs(turn(before[1], h)) < 25 else 0)
            bad += .004 * abs(dh) + .12 * rng.random()
            out.append((round(bad, 3), shot, h, e))
    out.sort(key=lambda c: c[0])
    return out


# ------------------------------------------------------------------ the director
def direct(story, timeline, fps=24):
    """Stage every beat. timeline: one entry per beat with 'count' frames, 'words' and 'offset' (sound/track.py)."""
    rng = random.Random(story.get('seed', 1))
    rooms = room_numbers([story])
    specs = story.get('things', {})
    kind = {n: THINGS[s['is']] for n, s in specs.items()}
    says = {n: s.get('text', '') for n, s in specs.items()}            # what a thing says now; it may change during the story
    jobs, n, before, shown_before = [], 0, None, set()
    for s, scene in enumerate(story['scenes']):
        place = Place(scene['place'], rooms)
        light = scene.get('light', 'day')
        beats = scene['beats']
        there = scene.get('people', [])                                # on set from the start, whether they act or not
        names = list(dict.fromkeys([*(x for b in beats for x in (b['who'], b.get('to'), b.get('speaker')) if x in story['cast']), *there]))
        bodies = {k: Body(k, story['cast'][k]) for k in names}
        things = list(dict.fromkeys([*scene.get('things', []), *(x for b in beats for x in (b.get('thing'), b.get('to')) if x in specs)]))
        big = [t for t in things if kind[t]['kind'] == 'ground']
        tall = [t for t in big if kind[t]['top'] > 2.2]
        seated = scene.get('seated', [])
        sitters = [k for k in names if k in seated or any(b['who'] == k and VERBS[b['does']].get('sit') for b in beats)]
        # Entrances: whoever first appears by arriving is not there yet. Someone new who acts in a later beat walks in.
        for k in names:
            i, first = next(((i, b) for i, b in enumerate(beats) if k in (b['who'], b.get('to'), b.get('speaker'))), (0, beats[0]))
            v = VERBS[first['does']]
            new = first['who'] == k and (v.get('travel') == 'in' or v.get('pops') or (i > 0 and not v.get('travel')))
            new &= k not in there
            bodies[k].here = k in seated or k in there or (not new and first is beats[0])
            bodies[k].walks = new and k not in seated
        # Marks. People who ever sit get a seat behind their mark; the rest stand around.
        seats = dict(zip(sitters, {1: [0.0], 2: [-1.7, 1.7]}.get(len(sitters), [0.0, -2.75, 2.75])))
        if len(sitters) == 1 and len(names) > 1:
            seats = {sitters[0]: -1.6}
        spots = [(2.1, -.2), (-4.6, -1.2), (4.9, .6), (-6.2, .4)] if len(sitters) == 1 else [(-4.4, -1.6), (4.4, -1.6), (6.2, .4), (-6.2, .4)] if sitters else \
            [*FRONT, (-4.5, 1.2), (4.6, 1.4), (6.4, 2.4)] if tall else STAND
        stand = iter(spots)
        for k in names:
            bodies[k].uv = (seats[k], 0.0) if k in seats else next(stand)
            bodies[k].sitting = k in seated
        holder, pocket, away = {}, {}, set()                                        # thing -> who carries it; thing -> beat in which it first comes out
        for t in things:
            i, b = next(((i, b) for i, b in enumerate(beats, 1) if t in (b.get('to'), b.get('thing'))), (0, {}))
            v = VERBS[b.get('does', 'talks')]
            if kind[t]['kind'] == 'small' and t not in scene.get('things', []) and (v.get('give') or v.get('show')):
                pocket[t] = i
        for nb, beat in enumerate(beats, 1):
            item = timeline[n]
            span = max(1, item['count'] - 1) / fps
            who, does, to, t_ = beat['who'], beat['does'], beat.get('to'), beat.get('thing')
            v = VERBS[does]
            main = bodies[who]
            partner = to if to in bodies else None
            at = lambda sec: round(min(1, max(0, sec / span)), 5)
            pair = [k for k in (who, partner or beat.get('speaker')) if k in bodies]
            if not sitters:                                            # whoever acts in this beat stands in front
                for k in pair:
                    free = [uv for uv in FRONT if not any(bodies[o].uv == uv for o in pair)]
                    if bodies[k].uv not in FRONT and free:
                        for o in bodies.values():
                            if o.uv == free[0]:
                                o.uv = bodies[k].uv
                        bodies[k].uv = free[0]
            actors, extras, props, sounds, effects = {}, [], {}, [], []
            path = {}                                                  # name -> (from uv, to uv, t0, t1, gait)
            side = -1 if main.uv[0] <= 0 else 1
            arriving = not main.here and main.walks and not v.get('pops') and not v.get('give')
            if arriving and v.get('travel') in (None, 'across', 'back'):
                path[who] = ((side * place.side, main.uv[1] - .5), main.uv, 0, min(.62 * span, 2.2), 'walk')
            if v.get('travel') == 'in':
                path[who] = ((side * place.side, main.uv[1] - .5), main.uv, 0, min(.8 * span, 2.6), 'walk')
            elif v.get('travel') == 'out':
                path[who] = (main.uv, (side * (place.side + 1), main.uv[1] - 1.5), .2 * span, span, 'walk')
            elif v.get('travel') == 'run':
                path[who] = (main.uv, (side * (place.side + (7 if place.town else 2)), main.uv[1] - 3.0), .12 * span, span, 'run')
            elif v.get('travel') == 'across' and not arriving:
                path[who] = (main.uv, (main.uv[0] * .35, main.uv[1] - 1.2), 0, .95 * span, 'sneak')
            elif v.get('travel') == 'back' and not arriving:
                path[who] = (main.uv, (main.uv[0] + side * 1.1, main.uv[1] + .5), .25 * span, min(span, .25 * span + .8), 'walk')
            main.here = True
            for k in (partner, beat.get('speaker')):
                if k in bodies and not bodies[k].here:                 # spoken to or speaking: they must be on set
                    bodies[k].here = True
            spot = to if to in specs else t_ if t_ in specs else None
            thing_at = {}
            lying = [t for t in things if kind[t]['kind'] == 'small' and t not in holder and t not in away and nb >= pocket.get(t, 0) and not (t == t_ and (v.get('give') or v.get('show')))]
            desk = (0, -.9) if not sitters else (seats[sitters[0]] + 2.0 if len(sitters) == 1 else 0, -.6) if len(sitters) == 1 else (0, -1.6)
            for t in things:
                if kind[t]['kind'] == 'ground':
                    j = (tall if t in tall else [x for x in big if x not in tall]).index(t)
                    thing_at[t] = place.world(*(((0, 3.3), (5.2, 3.6), (-5.2, 3.6))[j] if t in tall else ((.15, -2.1) if not sitters else (3.4, -2.4), (4.4, -.6), (-4.4, -.6))[j]))
                else:
                    j = lying.index(t) if t in lying else 0
                    thing_at[t] = place.world(desk[0] + (j - (len(lying) - 1) / 2) * 1.0, desk[1], TABLE + kind[t]['half'] * kind[t]['size'])
            if lying:
                props['_table'] = dict(pos=place.world(*desk), wide=1 + .35 * (len(lying) - 1))
            for k in sitters:
                u, w = place.world(seats[k], SIT[1])[:2]
                props['_seat_' + k] = dict(pos=[u, w, place.at[2]], angles=[0, 0, -place.h])
            carried = lambda t: t in holder or (t == t_ and (v.get('show') or v.get('give')))
            tempo = 0

            def towards(k, o):
                """Where k looks to meet o: cheated a little towards the camera, so the audience keeps the face."""
                if o in path or k in path or bodies[k].sitting or not bodies[o].here:
                    return o + '.head'
                (u0, v0), (u1, v1) = bodies[k].uv, bodies[o].uv
                z = bodies[o].head() + .45 * (bodies[k].head() - bodies[o].head())
                return place.world(u1, v1 - .42 * hypot(u1 - u0, v1 - v0), z)
            for k, body in bodies.items():
                if not body.here:
                    continue
                pos = place.world(*body.uv)
                cam_yaw = -place.h
                if k == who:
                    target = partner and place.world(*bodies[partner].uv) or (thing_at.get(spot) if spot and not carried(spot) else None)
                else:
                    target = place.world(*main.uv)
                if k == who and v.get('inward'):
                    target = None
                if target and not body.sitting:
                    yaw = cam_yaw + turn(cam_yaw, facing(pos, target)) * (.66 if k in (who, partner) else .55)      # cheat towards the camera
                else:
                    yaw = cam_yaw + (10 if body.uv[0] < 0 else -10) * (0 if body.sitting else 1)
                spec = dict(pos=pos, yaw=round(yaw, 1), glide=True, phase=round(1.7 * tempo + .6, 2), actions=[])
                tempo += 1
                feel = beat.get('feeling', v['feel']) if k == who else beat.get('others_feel', v.get('backfeel', body.feel)) if k == partner or partner is None else beat.get('others_feel', body.feel)
                was = body.feel
                turnat = v['turnat'] * span if 'turnat' in v and k == who else min(.35, .2 * span) + (0 if k == who else .22)
                if v.get('gone') or v.get('pops'):
                    turnat = turnat if k == who else .55 * span
                spec['face'] = [[0, FEELINGS[was]], [at(turnat), FEELINGS[feel]]] if was != feel else FEELINGS[feel]
                body.feel = feel
                # Gaze
                if k == who and (v.get('inward') or v.get('read')):
                    spec['gaze'] = [[0, 'ahead']]
                elif k == who and partner:
                    spec['gaze'] = [[0, towards(k, partner)]]
                elif k == who and spot and not carried(spot):
                    p = thing_at[spot]
                    spec['gaze'] = [[0, 'ahead'], [at(.15 * span), [p[0], p[1], p[2] + (kind[spot]['top'] if kind[spot]['kind'] == 'ground' else 0)]]]
                elif k != who:
                    spec['gaze'] = [[0, 'ahead'], [at(.12 + .1 * tempo), towards(k, who)]]
                    if spot and does in ('discovers', 'looks', 'touches') and not carried(spot):
                        p = thing_at[spot]
                        spec['gaze'] += [[at(.45 * span), [p[0], p[1], p[2] + (kind[spot]['top'] if kind[spot]['kind'] == 'ground' else 0)]]]
                # Travel
                if k in path:
                    a, b, t0, t1, gait = path[k]
                    pa, pb = place.world(*a), place.world(*b)
                    keys = [[0, pa]] + ([[at(t0), pa]] if t0 > 0 else []) + [[at(t1), pb]] + ([[1, pb]] if at(t1) < 1 else [])
                    spec['pos'] = keys
                    if v.get('travel') != 'back' or arriving:          # walking backwards keeps the face to the danger
                        go = cam_yaw + turn(cam_yaw, facing(pa, pb)) * .85
                        final = yaw if gait == 'walk' and t1 < span else cam_yaw + turn(cam_yaw, facing(pa, pb)) * .8
                        spec['yaw'] = [[0, round(go if t0 == 0 else yaw, 1)]] + ([[at(t0 + .25), round(go, 1)]] if t0 > 0 else [[at(max(.05, t1 - .3)), round(go, 1)]]) + \
                                      ([[at(min(span, t1 + .15)), round(final, 1)]] if t0 == 0 and t1 + .15 < span else [])
                    spec['actions'].append(dict(kind=gait, start=0, end=1))
                    if v.get('travel') in ('out', 'run'):
                        spec['gaze'] = [[0, 'ahead']]
                # Acting
                if k == who:
                    moves = copy.deepcopy(v['moves'])
                    if v.get('lean'):
                        spec['lean'] = [[0, 0], [at(.3), v['lean']]]
                    if v.get('look'):
                        spec['look'] = list(v['look'])
                    if v.get('read'):
                        spec['look'] = [[0, [0, 0, 0]], [at(.3), [9, 0, 0]]]
                    if v.get('gone'):
                        spec['visible'] = [0, .52]
                    if v.get('pops'):
                        spec['visible'] = [.28, 1]
                elif k == partner:
                    moves = copy.deepcopy(v.get('back', []))
                else:
                    moves = [A('idle', 0, 1)]
                    if v.get('gone') or v.get('pops'):
                        moves = copy.deepcopy(v['back'])
                late = path[k][3] / span if k in path and arriving and v.get('travel') is None else 0
                hand = -1 if body.uv[0] < 0 else 1                      # talk with the outer hand, point with the inner one
                for m in moves:
                    if late:
                        m['start'], m['end'] = round(late + m['start'] * (1 - late), 4), round(late + m['end'] * (1 - late), 4)
                    if m['kind'] in ('talk', 'think', 'wave', 'facepalm', 'point', 'cross', 'phone', 'tidy'):
                        m['side'] = hand if m['kind'] != 'point' else -hand
                    if m['kind'] == 'point':
                        m['target'] = partner + '.head'
                    if body.sitting and m['kind'] in ('explain', 'idle', 'crouch', 'kneel', 'startle', 'react'):
                        if m['kind'] == 'idle':
                            continue
                        m['kind'] = 'talk' if m['kind'] == 'explain' else 'gasp'
                    spec['actions'].append(m)
                if k == who and v.get('touch'):
                    p = thing_at[spot]
                    h = p[2] + (min(kind[spot]['top'], 3.2) if kind[spot]['kind'] == 'ground' else 0)
                    inner = 1 if turn(yaw, facing(pos, p)) > 0 else -1
                    spec['actions'].append(dict(kind='reach', start=.15, end=1, side=inner, target=[p[0], p[1], h], hold=True))
                if v.get('rise') and k == who:
                    spec['actions'].insert(0, dict(kind='sit', start=0, end=at(.95), offset=SIT))
                elif body.sitting:
                    spec['actions'].insert(0, dict(kind='sit', start=0, end=1, hold=True, offset=SIT))
                elif v.get('sit') and k == who:
                    t0 = path[k][3] + .12 if k in path else .25
                    spec['actions'].insert(0, dict(kind='sit', start=at(t0), end=1, hold=True, offset=SIT))
                    spec['yaw'] = spec['yaw'][:-1] + [[spec['yaw'][-1][0], round(cam_yaw, 1)]] if isinstance(spec['yaw'], list) else round(cam_yaw, 1)
                if beat.get('speaker') == k:
                    spec['speech'] = True
                actors[k] = spec
            # Things
            new_text = beat.get('text')
            reveal = at((.45 if new_text else .52) * span)                                     # the cut to the thing itself

            def take(t, k):
                """k carries t from now on, and puts away what was in that hand."""
                for old in [o for o, h in holder.items() if h == k and o != t]:
                    holder.pop(old)
                    props.pop(old, None)
                    away.add(old)
                holder[t] = k
                away.discard(t)

            for t in sorted(things, key=lambda t: t == t_):             # the thing this beat is about comes last and wins
                spec = kind[t]
                if nb < pocket.get(t, 0) or (t in away and t != t_):
                    continue
                if spec['kind'] == 'ground':
                    props[t] = dict(pos=thing_at[t], angles=[0, 0, round(-place.h - (28 if specs[t]['is'] == 'dog' else 0), 1)])
                elif t_ == t and v.get('give') and partner:
                    a, b = place.world(*main.uv), place.world(*bodies[partner].uv)
                    high = lambda k: 2.75 * bodies[k].size + (SEAT - 1.36 * bodies[k].size if bodies[k].sitting else 0)
                    way = [(0, .16, high(who)), (.28, .20, high(who)), (.55, .5, (high(who) + high(partner)) / 2), (.80, .82, high(partner)), (1, .84, high(partner))]
                    front = [-place.f[0] * .75, -place.f[1] * .75]
                    track = [[f, [round(a[0] + (b[0] - a[0]) * g + front[0], 3), round(a[1] + (b[1] - a[1]) * g + front[1], 3), round(place.at[2] + z, 3)]] for f, g, z in way]
                    props[t] = dict(pos=track, angles=[0, 0, -place.h])
                    lift = [[f, [p[0], p[1], p[2] - spec['grip'][2] * 1.1]] for f, p in track]
                    inner = {k: (1 if turn(-place.h, facing(place.world(*bodies[k].uv), place.world(*bodies[o].uv))) > 0 else -1) for k, o in ((who, partner), (partner, who))}
                    actors[who]['actions'].append(dict(kind='reach', start=0, end=.66, side=inner[who], target=lift))
                    actors[partner]['actions'].append(dict(kind='reach', start=.40, end=1, side=inner[partner], target=lift, hold=True))
                    take(t, partner)
                elif t_ == t and v.get('take'):
                    p = thing_at[t]
                    k = at(.48 * span)
                    hold = place.world(main.uv[0] * .8, main.uv[1] - 1.0, 2.9 * main.size)
                    track = [[0, p], [k, p], [at(.8 * span), hold], [1, hold]]
                    props[t] = dict(pos=track, angles=[0, 0, -place.h])
                    inner = 1 if turn(-place.h, facing(place.world(*main.uv), p)) > 0 else -1
                    actors[who]['actions'].append(dict(kind='reach', start=.06, end=1, side=inner, target=[[f, [q[0], q[1], q[2] - spec['grip'][2] * .5]] for f, q in track], hold=True))
                    take(t, who)
                elif t_ == t and v.get('show'):
                    take(t, who)
                    spin = 180 if v.get('read') else 0
                    props[t] = dict(held=f'{who}.handR', offset=list(spec['grip']), angles=[0, 0, spin])
                    hold = [.42, -1.12, .74] if v.get('read') else [.75, -1.15, .62]
                    actors[who]['actions'].append(dict(kind='grip', start=.02, end=1, side=1, offset=hold, hold=True))
                elif t in holder and holder[t] in actors:
                    k = holder[t]
                    props[t] = dict(held=f'{k}.handR', offset=list(spec['grip']), angles=[0, 0, 0])
                    actors[k]['actions'] = [m for m in actors[k]['actions'] if m['kind'] not in ('explain', 'cross', 'clasp', 'cheer', 'clap', 'plead') and not (m.get('side') == 1 and m['kind'] in ('talk', 'think', 'wave', 'point', 'tidy', 'phone'))]
                    if not any(m['kind'] in ('grip', 'reach') for m in actors[k]['actions']):
                        actors[k]['actions'].append(dict(kind='grip', start=0, end=1, side=1, offset=[.5, -.98, .55], hold=True))
                elif t not in holder:
                    props[t] = dict(pos=thing_at[t], angles=[0, 0, -place.h])
                if t in props:
                    props[t].setdefault('size', spec.get('size', 1))
                    if says[t] or (t_ == t and new_text):
                        props[t]['text'] = ([[0, says[t]], [at(.45 * span + .45), new_text]] if not v.get('give') and t in shown_before else new_text) if t_ == t and new_text else says[t]
            shown_before |= {t for t in props if t in specs}
            if t_ in specs and new_text:
                says[t_] = new_text
            # A crowd on request
            for i in range(beat.get('crowd', 0)):
                row, col = divmod(i, 5)
                p = place.world((col - 2) * 2.35 + (.9 if row else 0), (5.6 if sitters else 5.2) + 2.1 * row)
                extras.append(dict(style=CROWD[(i * 5 + s) % len(CROWD)], pos=p, yaw=round(facing(p, place.world(*main.uv)), 1), face=FEELINGS[beat.get('others_feel', v.get('backfeel', 'calm'))],
                                   phase=round(1.3 * i, 2), gaze=[[0, who + '.head']], actions=[A('idle', 0, 1)] if i % 3 else [A('clap', .2, 1)] if does == 'celebrates' else []))
            if v.get('sit'):
                main.sitting = True                                    # from here on, and for this beat's framing
            if v.get('rise'):
                main.sitting = False
            # Framing
            floor = place.at[2]

            def track(k):
                body = bodies[k]

                def where(f):
                    if k in path:
                        a, b, t0, t1, _ = path[k]
                        g = min(1, max(0, (f * span - t0) / max(.01, t1 - t0)))
                        return place.world(a[0] + (b[0] - a[0]) * g, a[1] + (b[1] - a[1]) * g)
                    return place.world(body.uv[0], body.uv[1] + (SIT[1] if body.sitting else 0))
                return where
            wants = [beat['shot']] if 'shot' in beat else list(v['shots'])
            if any(t not in tall for t in big) and len(wants) > 1:
                wants = [w for w in wants if w != 'low'] or wants
            if v.get('travel') == 'in' and beat.get('speaker') == who and partner:
                wants = ['two', 'wide']
            if not partner and len(wants) > 1 and spot is None:
                wants = [w for w in wants if w != 'over'] or ['close']
            halves = [(0, 1)]
            if span > 2.5 and 'shot' not in beat and v.get('travel') != 'run' and not (v.get('gone') or v.get('pops')):
                ends = [w[1] - item['offset'] / fps for w in item['words'][:-1]]
                mid = min(ends, key=lambda t: abs(t - .5 * span), default=.5 * span)
                if 1.0 < mid < span - 1.0:
                    halves = [(0, at(mid)), (at(mid), 1)]
            if beat is beats[0] and wants[0] not in ('wide', 'detail') and (n or not beat.get('shot')):
                wants.insert(0, 'wide')                                # a new place needs to be seen first
            cuts = []
            held = spot and (spot in holder and holder[spot] in actors)
            for c, (u0, u1) in enumerate(halves):
                spans = {}
                for k in actors:
                    w = track(k)
                    yaw = actors[k]['yaw']
                    y = yaw if not isinstance(yaw, list) else yaw[-1][1]
                    seen = actors[k].get('gaze', [[0, 'ahead']])[-1][1]
                    if seen != 'ahead' and not actors[k].get('look'):
                        p = track(seen.split('.')[0])(1) if isinstance(seen, str) else seen
                        y = y + max(-62, min(62, turn(y, facing(w(1), p))))
                    ks = (u0, (u0 + u1) / 2, u1) if not (k in path and v.get('travel') in ('out', 'run')) else (u0, u0 + (u1 - u0) * .35, u0 + (u1 - u0) * .6)
                    if k in path and (v.get('travel') == 'in' or arriving):
                        ks = (max(u0, .45 * path[k][3] / span), max((u0 + u1) / 2, .8 * path[k][3] / span), u1)
                    spans[k] = [(*w(f)[:2], y, floor + bodies[k].head()) for f in ks]
                for i, e in enumerate(extras):
                    spans[f'extra{i}'] = [(e['pos'][0], e['pos'][1], e['yaw'], floor + 4.6)] * 3
                focus = [k for k in (who, partner) if k and k in actors]
                everyone = focus + [k for k in actors if k not in focus]
                speaker = beat.get('speaker')
                lead = who
                if c and partner and v.get('back') and does in ('accuses', 'discovers', 'shows', 'confesses'):
                    lead = partner                                     # second look: the reaction
                if c and speaker in actors and speaker != who:
                    lead = speaker
                ideas = wants if c == 0 else [w for w in (wants[1:] + ['close', 'two']) if w != 'wide']
                if beat.get('crowd') and c == 0 and 'shot' not in beat:
                    ideas = ['wide', *[w for w in ideas if w != 'wide']]
                ranked = []
                if spot and not partner and not carried(spot) and math.dist(thing_at[spot][:2], place.world(*main.uv)[:2]) < 8:
                    p = thing_at[spot]
                    spans['thing'] = [(p[0], p[1], -place.h, p[2] + (kind[spot]['top'] if kind[spot]['kind'] == 'ground' else 0))] * 3
                for order, shot in enumerate(dict.fromkeys(ideas)):
                    if shot == 'detail':
                        continue
                    f = (everyone if shot == 'wide' and v.get('travel') not in ('out', 'run') else focus if lead in focus else [lead, *focus]) + (['thing'] if 'thing' in spans and (shot == 'wide' or shot != 'close' and kind[spot]['kind'] == 'ground') else [])
                    got = cameras(place, shot, lead, f, bodies, spans, floor, before, rng, .72 if beat.get('crowd', 0) > 4 and shot == 'wide' else 1)
                    ranked += [(b + .55 * order, sh, h, e) for b, sh, h, e in got[:8]]
                if not ranked:
                    ranked = cameras(place, 'two', lead, [lead], bodies, spans, floor, before, rng)[:8]
                ranked.sort(key=lambda r: r[0])
                before = (ranked[0][1], ranked[0][2], lead)
                options = []
                for b, sh, h, e in ranked[:10]:
                    e = copy.deepcopy(e)
                    e['at'] = u0
                    options.append(dict(score=round(b, 3), shot=sh, entry=e))
                cuts.append(dict(lead=lead, focus=[k for k in focus if k in actors], options=options, span=[u0, u1]))
            # A thing worth seeing gets the second half of the beat, or all of it when the story asks for a detail shot
            alone = beat.get('shot') == 'detail'
            if spot and spot in props and (alone or ('shot' not in beat and span > 1.6 and (does in ('discovers', 'looks', 'shows', 'reads', 'touches') or new_text) and not v.get('give'))):
                b = bodies[holder[spot]] if held else None
                if held:
                    u, w = b.uv[0], b.uv[1] + (SIT[1] if b.sitting else 0)
                    p = place.world(u + .5 * b.size, w - 1.3 * b.size, (2.5 * b.size + kind[spot]['grip'][2]) + (SEAT - 1.36 * b.size if b.sitting else 0))
                    hgt, wide_ = 0, 1.75
                elif kind[spot]['kind'] == 'ground':
                    p, hgt, wide_ = thing_at[spot], kind[spot]['top'] * (1 if specs[spot].get('text') or new_text else .6), 2.4 + .9 * kind[spot]['top']
                else:
                    p, hgt, wide_ = thing_at[spot], 0, 1.9
                opts = []
                for dh in (-12, 14, -30, 32, 0):
                    dx, dy = cinema._dir(place.h + dh)
                    d = wide_ / (.5625 * 36 / 50)
                    aim = (p[0], p[1], p[2] + hgt - (.42 if held else .22) * wide_)          # a held thing sits high in the picture, so no face is cut in half
                    eye = (p[0] - dx * d, p[1] - dy * d, p[2] + hgt + .18 * d)
                    opts.append(dict(score=0, shot='detail', heading=place.h + dh, entry=cinema._finish({'at': 0, 'from': cinema._entry(eye, aim, 50)}, 'detail', 'push', .07, eye, aim, 50, None)))
                cut = 0 if alone else cuts[-1]['span'][0] if len(cuts) > 1 else reveal
                if alone:
                    cuts = [None]
                elif len(cuts) == 1:
                    cuts[0]['span'] = [0, cut]
                    cuts.append(None)
                for o in opts:
                    o['entry']['at'] = cut
                cuts[-1] = dict(lead=None, focus=[], options=opts, span=[cut, 1], thing=spot, point=[p[0], p[1], p[2] + hgt], held=bool(held))
                if held:                                               # for the insert a held thing turns its front to the camera
                    yaw = actors[holder[spot]]['yaw']
                    front = round(-place.h - (yaw[-1][1] if isinstance(yaw, list) else yaw), 1)
                    if 'held' in props[spot]:
                        back = [0, 0, 180] if v.get('read') else [0, 0, 0]
                        props[spot]['angles'] = [[0, back], [max(0, cut - 1e-4), back], [cut, [0, 0, front]], [1, [0, 0, front]]] if cut else [0, 0, front]
                before = ('detail', place.h, None)
            if v.get('sound'):
                sounds.append(dict(name=v['sound'], at=.02 if v['sound'] in ('feet', 'whoosh') and not v.get('gone') else .5 if v.get('gone') else .28 if v.get('pops') else .42 if 'turnat' in v else .2))
            if beat.get('effect'):
                when = .45 if item['words'] else .25
                effects.append(dict(**{'is': beat['effect']}, at=when))
                sounds.append(dict(name={'lights_out': 'clunk', 'flicker': 'tick', 'flash': 'whoosh', 'shake': 'boom'}[beat['effect']], at=when))
            stage = dict(actors=actors, camera=[c['options'][0]['entry'] for c in cuts], props=props, light=light, effects=effects)
            if extras:
                stage['extras'] = extras
            if place.town and place.life:
                keep = [dict(style='student', pos=place.world(*b.uv)) for b in bodies.values()] + [dict(style='student', pos=place.world(u, w)) for u in (-8, -4, 0, 4, 8) for w in (-3, 2, 6)]
                life = round(place.life * {'day': 1, 'evening': .8, 'night': .5}.get(light, .2))
                try:
                    stage['extras'] = extras + (crowd.populate(stage['camera'], actors, span, count=life, seed=s * 10 + 3, avoid=extras + keep, styles=list(CROWD)) if life else [])
                except ValueError:
                    pass
            jobs.append(dict(stage=stage, count=item['count'], fps=fps, mouth=item.get('shapes', []) if beat.get('speaker') else [], sounds=sounds, name=f's{s + 1:02d}b{nb:02d}', place=scene['place'],
                             set='rooms' if not place.town else 'town-night' if light in ('night', 'dark', 'alarm') else 'town-day', cuts=cuts, beat=beat))
            if beat.get('effect') == 'lights_out':
                light = 'dark'
            # What lasts into the next beat
            if v.get('travel') in ('out', 'run'):
                main.here, main.walks = False, True
            elif v.get('gone'):
                main.here, main.walks = False, False
            elif v.get('travel') in ('across', 'back') and not arriving:
                main.uv = path[who][1]
            n += 1
    return jobs


def room_numbers(stories):
    """Every room used gets a number; the renderer builds it at that spot."""
    used = dict.fromkeys(sc['place'] for st in stories for sc in st['scenes'] if PLACES[sc['place']]['set'] == 'room')
    return {k: i for i, k in enumerate(used)}
