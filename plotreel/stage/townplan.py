"""Layout of the town: the single source of truth for positions. Pure Python, no Blender.

A standing teenager is about 5 units tall. x runs east, y runs north. Streets lie on a grid; blocks are districts.
"""
import math
import random

AVATAR = 5.12
STOREY = 12.0          # 2.35 avatars per storey (old town: 5.7)
ROAD = 30.0            # kerb to kerb, about 6 avatars
WALK = 14.0            # pavement width
KERB = 0.45            # pavement height above the road
GRID = 300.0           # street spacing
CORE = 560.0           # streets and plots run to +-CORE; distant filler beyond
FAR = 1700.0           # outer ring of instanced scenery

# Streets: name, axis ('x' = runs east-west at fixed y, 'y' = runs north-south at fixed x), offset, start, end
STREETS = [
    ('Hill Street', 'x', GRID, -CORE, CORE),
    ('Main Street', 'x', 0.0, -CORE, CORE),
    ('Maple Lane', 'x', -GRID, -CORE, CORE),
    ('Elm Street', 'y', -GRID, -CORE, CORE),
    ('Oak Avenue', 'y', 0.0, -CORE, -ROAD / 2 - WALK),   # T-junction: the plaza takes its place north of Main
    ('Park Road', 'y', GRID, -CORE, CORE),
]


def intersections():
    out = []
    for n1, a1, o1, s1, e1 in STREETS:
        if a1 != 'x':
            continue
        for n2, a2, o2, s2, e2 in STREETS:
            if a2 != 'y':
                continue
            if s1 - 1 <= o2 <= e1 + 1 and s2 - ROAD - WALK <= o1 <= e2 + ROAD + WALK:
                out.append((n1, n2, o2, o1))
    return out


# District rectangles (x0, y0, x1, y1) for zoning, crowd density and the map
HALF = ROAD / 2 + WALK
DISTRICTS = {
    'civic': (-140, HALF, 140, GRID - HALF),
    'main_west': (-GRID + HALF, HALF, -140, GRID - HALF),
    'main_east': (140, HALF, GRID - HALF, GRID - HALF),
    'park': (GRID + HALF, HALF, CORE, GRID - HALF),
    'school': (-CORE, HALF, -GRID - HALF, GRID - HALF),
    'shops_south': (-GRID + HALF, -GRID + HALF, GRID - HALF, -HALF),
    'residential': (-CORE, -CORE, CORE, -GRID + HALF),
    'hill': (-CORE, GRID + HALF, CORE, CORE),
}

# Landmarks
PLAZA = (-125.0, HALF, 125.0, 200.0)                # paved civic plaza north of Main Street
FOUNTAIN = (0.0, 112.0, 22.0)                       # x, y, basin radius
CITY_HALL = dict(x=0.0, y=232.0, width=176.0, depth=54.0, front=205.0, height=2 * STOREY + 6,
                 tower=104.0, steps=(194.0, 205.0))
# Public buildings flanking the plaza: x, y (centre of front), width, depth, face yaw, name
CIVIC = [dict(kind='library', x=-150.0, y=120.0, width=84.0, depth=52.0, face=90.0, name='LIBRARY'),
         dict(kind='fire', x=150.0, y=120.0, width=84.0, depth=52.0, face=-90.0, name='FIRE STATION')]   # fronts face the plaza
SCHOOL = dict(x=-430.0, y=170.0, width=190.0, depth=46.0, front=147.0)
POND = (440.0, 170.0, 52.0)                         # park pond x, y, radius
GAZEBO = (395.0, 75.0)
PLAYGROUND = (500.0, 65.0)

PALETTE_HOUSE = ['D8D3C8', '8FB3D9', 'E7E2D3', 'C95B4B', '9BC49A', 'F2D27A', 'B9B6C6', 'E8A87C', '6D8FB8', 'F4F1EA']
PALETTE_ROOF = ['3B3F4A', '5A4036', '33465E', '7A3B32', '4D4D4D', '2F5141']
SHOP_NAMES = ['BAKERY', 'BOOKS', 'CAFE', 'PIZZA', 'HARDWARE', 'TOYS', 'FLOWERS', 'DINER', 'CINEMA', 'GROCER',
              'BARBER', 'MUSIC', 'ARCADE', 'PHARMACY', 'ICE CREAM', 'POST OFFICE']


def _rng(seed):
    return random.Random(seed)


def houses():
    """Residential lots along Maple Lane (both sides) and Hill Street (both sides)."""
    out = []
    rng = _rng(11)
    for street_y, sides in ((-GRID, (1, -1)), (GRID, (1, -1))):
        for side in sides:              # +1 = north side (house faces south), -1 = south side (faces north)
            x = -CORE + 30
            while x < CORE - 30:
                if any(abs(x - ax) < HALF + 26 for ax in (-GRID, 0.0, GRID)):
                    x += 20
                    continue
                if street_y == GRID and side == -1 and -150 < x < 150:   # behind City Hall
                    x += 20
                    continue
                w = rng.choice((34.0, 38.0, 42.0))
                kind = rng.choice(('ranch', 'ranch', 'two', 'garage'))
                out.append(dict(x=x, y=street_y + side * (HALF + 20), face=180.0 if side == -1 else 0.0,
                                width=w, kind=kind, wall=rng.choice(PALETTE_HOUSE), roof=rng.choice(PALETTE_ROOF),
                                fence=rng.random() < .45, hedge=rng.random() < .7, car=rng.random() < .4,
                                street=street_y, side=side))
                x += w + rng.uniform(22, 30)
    # Houses along the north-south streets, between the east-west junction zones
    for name, axis, off, s0, e0 in STREETS:
        if axis != 'y':
            continue
        for side in (1, -1):                # +1 = east side (faces west), -1 = west side (faces east)
            y = s0 + 30
            while y < e0 - 30:
                if any(abs(y - sy) < HALF + 82 for sy in (-GRID, 0.0, GRID)):
                    y += 20
                    continue
                x = off + side * (HALF + 20)
                if (off == GRID and side == 1 and 0 < y < GRID) or (off == -GRID and side == -1 and 0 < y < GRID):
                    y += 20                 # park and school grounds
                    continue
                w = rng.choice((34.0, 38.0, 42.0))
                kind = rng.choice(('ranch', 'two', 'two', 'garage'))
                out.append(dict(x=x, y=y, face=-90.0 if side == 1 else 90.0, width=w, kind=kind,
                                wall=rng.choice(PALETTE_HOUSE), roof=rng.choice(PALETTE_ROOF),
                                fence=rng.random() < .45, hedge=rng.random() < .7, car=rng.random() < .35,
                                street=off, side=side, axis='y'))
                y += w + rng.uniform(22, 30)
    for h in out:
        h.setdefault('axis', 'x')
    # Drop lots that would sit in the park (Hill Street's south side east of Park Road). Filtering after
    # sampling keeps every other lot identical.
    k = DISTRICTS['park']
    return [h for h in out if not _overlaps(footprint(h, extra=18 if h['kind'] == 'garage' else 0), k)]


def _overlaps(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 0 and min(a[3], b[3]) - max(a[1], b[1]) > 0


def footprint(h, depth=32.0, extra=0.0):
    """Axis-aligned rectangle of a lot (house plus garage side) running back from the street."""
    w = h['width'] / 2 + 2 + extra
    if h.get('axis', 'x') == 'x':
        y0, y1 = sorted((h['y'], h['y'] + h['side'] * depth))
        return (h['x'] - w, y0, h['x'] + w, y1)
    x0, x1 = sorted((h['x'], h['x'] + h['side'] * depth))
    return (x0, h['y'] - w, x1, h['y'] + w)


def shops():
    """Commercial frontage: Main Street both sides (except the civic block) and the south blocks."""
    out = []
    rng = _rng(23)
    names = list(SHOP_NAMES)
    rng.shuffle(names)
    k = 0
    for side in (1, -1):
        x = -CORE + 24
        while x < CORE - 24:
            near = any(abs(x - ax) < HALF + 24 for ax in (-GRID, GRID)) or (side == -1 and abs(x) < HALF + 24)
            civic = side == 1 and -150 < x < 150
            school_or_park = side == 1 and abs(x) > GRID + HALF
            if near or civic or school_or_park:
                x += 16
                continue
            w = rng.choice((36.0, 44.0, 52.0))
            floors = rng.choice((2, 2, 3))
            out.append(dict(x=x + w / 2, y=side * (HALF + 0.5), face=0.0 if side == 1 else 180.0, width=w,
                            depth=40.0, floors=floors, name=names[k % len(names)],
                            wall=rng.choice(['B5553F', 'D9C7A7', '8C5A44', 'E3B26B', '7F8FA6', 'C77B5A', 'EFE6D2', '6E8B6A']),
                            awning=rng.choice(['E0473C', '2E7D5B', '2F5DA8', 'E8A33D', '7B3F8C']),
                            side=side))
            k += 1
            x += w + rng.uniform(.5, 3)
    return out


def lamps():
    """Street lamps along every pavement, alternating sides, every 64 u."""
    out = []
    for name, axis, off, s, e in STREETS:
        t = s + 20
        i = 0
        while t < e - 20:
            if not any(abs(t - c) < HALF + 6 for c in (-GRID, 0.0, GRID)):
                side = 1 if i % 2 == 0 else -1
                d = ROAD / 2 + 2.2
                pos = (t, off + side * d) if axis == 'x' else (off + side * d, t)
                yaw = (180.0 if side == -1 else 0.0) if axis == 'x' else (90.0 if side == -1 else -90.0)   # arm over the road
                out.append(dict(x=pos[0], y=pos[1], yaw=yaw, kind='cobra', street=name))
            t += 64
            i += 1
    return out


def street_trees():
    out = []
    for name, axis, off, s, e in STREETS:
        t = s + 52
        while t < e - 20:
            if not any(abs(t - c) < HALF + 14 for c in (-GRID, 0.0, GRID)):
                for side in (1, -1):
                    d = ROAD / 2 + WALK - 3.2
                    if name == 'Main Street':
                        d = ROAD / 2 + 3.4
                    if name == 'Main Street' and side == 1 and abs(t) < 140:
                        continue
                    pos = (t, off + side * d) if axis == 'x' else (off + side * d, t)
                    if any(_inside(sh, pos, 1.5) for sh in shops()):
                        continue
                    out.append(dict(x=pos[0], y=pos[1], kind=int(abs(t * 7 + side * 3)) % 4,
                                    h=19 + (int(abs(t)) % 5)))
            t += 64
    return out


def _inside(sh, pos, margin=0.0):
    """Is pos inside a shop's footprint (plus margin)?"""
    x0, y0, x1, y1 = footprint(sh, depth=sh['depth'], extra=-2)
    return x0 - margin < pos[0] < x1 + margin and y0 - margin < pos[1] < y1 + margin


def plaza_furniture():
    """Benches (with seats), classic lamps, planter trees around the fountain."""
    fx, fy, fr = FOUNTAIN
    benches, lamps_, trees = [], [], []
    for k in range(8):
        a = k * math.pi / 4 + math.pi / 8
        r = fr + 30
        x, y = fx + r * math.sin(a), fy + r * math.cos(a)
        # A bench faces the fountain: its front (the -y side when unrotated) points at the centre.
        yaw = math.degrees(math.atan2(-(fx - x), (fy - y))) + 180
        benches.append(dict(x=x, y=y, yaw=yaw))
    for x in (-105, -60, 60, 105):
        for y in (45, 95, 145, 185):
            if abs(x) == 60 and 75 < y < 160:
                continue
            trees.append(dict(x=x, y=y, kind=(int(x) + int(y)) % 4, h=24))
    for x in (-82, 82):
        for y in (52, 112, 172):
            lamps_.append(dict(x=x, y=y, yaw=0.0, kind='classic'))
    return benches, lamps_, trees


def park_features():
    benches, trees = [], []
    rng = _rng(41)
    px, py, pr = POND
    for k in range(6):
        a = k * math.pi / 3 + .3
        x, y = px + (pr + 16) * math.sin(a), py + (pr + 16) * math.cos(a)
        yaw = math.degrees(math.atan2(-(px - x), (py - y))) + 180
        benches.append(dict(x=x, y=y, yaw=yaw))
    x0, y0, x1, y1 = DISTRICTS['park']
    while len(trees) < 46:
        x, y = rng.uniform(x0 + 10, x1 - 10), rng.uniform(y0 + 10, y1 - 10)
        if math.hypot(x - px, y - py) < pr + 26 or math.hypot(x - GAZEBO[0], y - GAZEBO[1]) < 26 \
                or math.hypot(x - PLAYGROUND[0], y - PLAYGROUND[1]) < 34:
            continue
        if any(math.hypot(x - t['x'], y - t['y']) < 15 for t in trees):
            continue
        trees.append(dict(x=x, y=y, kind=rng.randrange(4), h=rng.uniform(20, 30)))
    return benches, trees


def bus_stops():
    return [dict(x=-200.0 + 46, y=-(HALF - 4), yaw=180.0), dict(x=220.0, y=HALF - 4, yaw=0.0)]


def cars():
    """Parked cars along kerbs (both sides), avoiding junctions. yaw 90 = pointing east."""
    out = []
    rng = _rng(77)
    colors = ['D94032', '2F6FB5', 'F2F2F2', '222831', 'E6B33A', '4E8F4A', '9AA3AD', 'C8642E', '6B4FA0']
    for name, axis, off, s, e in STREETS:
        t = s + 30
        while t < e - 30:
            if any(abs(t - c) < HALF + 22 for c in (-GRID, 0.0, GRID)) or rng.random() < .55:
                t += rng.uniform(16, 30)
                continue
            side = rng.choice((1, -1))
            d = ROAD / 2 - 4.4
            pos = (t, off + side * d) if axis == 'x' else (off + side * d, t)
            yaw = (90.0 if side == -1 else -90.0) if axis == 'x' else (0.0 if side == 1 else 180.0)
            out.append(dict(x=pos[0], y=pos[1], yaw=yaw, color=rng.choice(colors),
                            kind='pickup' if rng.random() < .18 else 'sedan'))
            t += rng.uniform(26, 40)
    return out


# Pedestrian lanes for the crowd system: centre lines along each pavement, two per pavement
def lanes():
    """Each lane: dict(name, a=(x,y), b=(x,y), width). Walkers travel a->b or b->a."""
    out = []
    for name, axis, off, s, e in STREETS:
        segs = []
        cuts = sorted(c for c in (-GRID, 0.0, GRID) if s < c < e)
        bounds = [s] + [v for c in cuts for v in (c - HALF - 2, c + HALF + 2)] + [e]
        for a, b in zip(bounds[::2], bounds[1::2]):
            if b - a > 30:
                segs.append((a + 4, b - 4))
        for side in (1, -1):
            for k, inset in enumerate((4.0, 9.5)):
                d = ROAD / 2 + inset if name != 'Main Street' else ROAD / 2 + 6.5 + (k * 4.5)
                for a, b in segs:
                    if name == 'Main Street' and side == 1 and a > -150 and b < 150:
                        continue
                    if axis == 'x':
                        out.append(dict(street=name, side=side, a=(a, off + side * d), b=(b, off + side * d), width=4.0))
                    else:
                        out.append(dict(street=name, side=side, a=(off + side * d, a), b=(off + side * d, b), width=4.0))
    # Plaza promenades
    x0, y0, x1, y1 = PLAZA
    for x in (-40.0, 40.0):
        out.append(dict(street='Plaza', side=0, a=(x, y0 + 6), b=(x, y1 - 14), width=6.0))
    out.append(dict(street='Plaza', side=0, a=(x0 + 10, 70.0), b=(x1 - 10, 70.0), width=6.0))
    out.append(dict(street='Plaza', side=0, a=(x0 + 10, 175.0), b=(x1 - 10, 175.0), width=6.0))
    return out


def obstacles():
    """Axis-aligned keep-out rectangles (x0,y0,x1,y1) for spawning people."""
    out = []
    for h in houses():
        out.append(footprint(h))
    for c in CIVIC:
        out.append(civic_footprint(c))
    for s in shops():
        y = s['y'] + (20 if s['side'] == 1 else -20)
        out.append((s['x'] - s['width'] / 2, y - 21, s['x'] + s['width'] / 2, y + 21))
    fx, fy, fr = FOUNTAIN
    out.append((fx - fr - 3, fy - fr - 3, fx + fr + 3, fy + fr + 3))
    c = CITY_HALL
    out.append((c['x'] - c['width'] / 2, c['front'], c['x'] + c['width'] / 2, c['front'] + c['depth']))
    for L in lamps() + plaza_furniture()[1]:
        out.append((L['x'] - 1.5, L['y'] - 1.5, L['x'] + 1.5, L['y'] + 1.5))
    for t in street_trees() + plaza_furniture()[2]:
        out.append((t['x'] - 3, t['y'] - 3, t['x'] + 3, t['y'] + 3))
    for b in plaza_furniture()[0] + park_features()[0]:
        out.append((b['x'] - 6, b['y'] - 3, b['x'] + 6, b['y'] + 3))
    return out


def civic_footprint(c):
    """Rectangle of a plaza-side public building (its front faces the plaza)."""
    a = math.radians(c['face'])
    pts = [(c['x'] + lx * math.cos(a) - ly * math.sin(a), c['y'] + lx * math.sin(a) + ly * math.cos(a))
           for lx in (-c['width'] / 2, c['width'] / 2) for ly in (0.0, c['depth'])]   # same frame as city.lot()
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def bench_seats():
    """Seat positions for sitting extras: (x, y, yaw, z). Two seats per bench, 5.4 u apart."""
    seats = []
    for base, group in ((PLAZA_Z, plaza_furniture()[0]), (0.0, park_features()[0])):
        for b in group:
            a = math.radians(b['yaw'])
            for o in (-2.7, 2.7):
                seats.append((b['x'] + o * math.cos(a), b['y'] + o * math.sin(a), b['yaw'], base + BENCH_SEAT))
    return seats


BENCH_SEAT = 2.05      # seat-top height (u). Tuned so a seated kid rig's thighs rest on it.

# Places a story can name; each gives a sensible default camera and a crowd area.
PLACES = {
    'main_street': dict(center=(-60.0, 22.0), district='main_west', desc='Main Street, north pavement, looking east-west'),
    'plaza': dict(center=(0.0, 80.0), district='civic', desc='Town plaza in front of City Hall'),
    'city_hall_steps': dict(center=(0.0, 190.0), district='civic', desc='City Hall front steps'),
    'maple_lane': dict(center=(-120.0, -GRID + 22.0), district='residential', desc='Maple Lane, north pavement'),
    'park': dict(center=(440.0, 100.0), district='park', desc='Park path beside the pond'),
    'school_gate': dict(center=(-430.0, 135.0), district='school', desc='School gate'),
}


PLAZA_Z = 0.5         # plaza paving top (city.py plaza box)
PATH_Z = 0.16         # park path top (city.park)


def ground_z(x, y):
    """Height of the walkable surface at (x, y): kerbed pavements, the raised plaza, else ground level."""
    x0, y0, x1, y1 = PLAZA
    if x0 <= x <= x1 and y0 <= y <= y1:
        return PLAZA_Z
    px, py, pr = POND
    if pr + 5.5 <= math.hypot(x - px, y - py) <= pr + 12.5:
        return PATH_Z                       # park ring path (city.park)
    k0, k1 = DISTRICTS['park'][0], DISTRICTS['park'][1]
    if (66.5 <= y <= 73.5 and k0 <= x <= px - pr) or (px - 3.5 <= x <= px + 3.5 and k1 <= y <= py - pr):
        return PATH_Z                       # park spur paths
    for name, axis, off, s, e in STREETS:
        d, t = (abs(y - off), x) if axis == 'x' else (abs(x - off), y)
        if ROAD / 2 <= d <= HALF and s - HALF <= t <= e + HALF:
            return KERB
    return 0.0


def walkable_area():
    """Approximate walkable ground (pavements, plaza, park paths) in u^2, for the scale comparison."""
    total = 0.0
    for name, axis, off, s, e in STREETS:
        total += 2 * WALK * (e - s)
    x0, y0, x1, y1 = PLAZA
    total += (x1 - x0) * (y1 - y0)
    px0, py0, px1, py1 = DISTRICTS['park']
    total += .35 * (px1 - px0) * (py1 - py0)
    return total
