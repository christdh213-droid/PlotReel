"""Props. Small things are built around the point where a hand holds them; ground things stand on z 0. Fronts face -y.

Every builder gets (pivot, colour, text writer). write(width, height, z, y, ink) puts the story's text on the thing;
a story may change that text during a film, so each version is built once and shown when needed.
"""
from functools import partial
from shapes import box, ball, disc, light, mat, pivot, sin, cos
from furniture import text

PAPER = 'F8F1DE'


def note(p, c, write):
    box('Paper', (0, 0, 0), (1.30, .035, 1.0), c, .01, p)
    write(1.14, .82, 0, -.03, '23262E')


def letter(p, c, write):
    box('Envelope', (0, 0, 0), (1.4, .06, .95), c, .02, p)
    for s in (-1, 1):
        box('Flap', (s * .33, -.035, .17), (.80, .02, .06), '8A6E50', 0, p, r=(0, s * 34, 0))
    disc('Seal', (0, -.05, .0), .26, .05, 'B5402F', p, n=18)
    write(1.1, .20, -.30, -.04, '3A3038')


def phone(p, c, write):
    box('Phone', (0, 0, 0), (.80, .12, 1.45), '17191F', .09, p)
    box('Phone glass', (0, -.066, 0), (.70, .01, 1.28), mat(c, .75), .02, p)
    write(.62, .9, .05, -.08, '14202E')


def ticket(p, c, write):
    box('Ticket', (0, 0, 0), (1.35, .03, .72), c, .01, p)
    box('Ticket band', (0, -.02, .28), (1.35, .02, .12), 'B5402F', 0, p)
    write(1.15, .34, -.06, -.03, '23262E')


def photo(p, c, write, look=None):
    """A picture of one person: the one the story names with "of", or a stranger."""
    who = {'skin': 'EBC1A0', 'hair_color': '3A2419', 'top': '3F6FA0', 'accent': 'E3C04A', 'wear': [], **(look or {})}
    box('Photo card', (0, 0, 0), (1.15, .03, 1.25), 'FBF8F0', .01, p)
    box('Photo', (0, -.02, .12), (.96, .02, .84), c, 0, p)
    box('Shoulders', (0, -.034, -.17), (.56, .02, .26), who['top'], .04, p)
    box('Face', (0, -.04, .16), (.36, .02, .36), who['skin'], .05, p)
    box('Fringe', (0, -.05, .33), (.40, .02, .12), who['hair_color'], .03, p)
    for s in (-1, 1):
        box('Eye', (s * .085, -.054, .17), (.045, .01, .07), '15161A', 0, p)
    box('Smile', (0, -.054, .06), (.13, .01, .022), '15161A', 0, p)
    if 'scarf' in who['wear']:
        box('Photo scarf', (0, -.05, -.06), (.40, .02, .10), who['accent'], .03, p)
        box('Photo scarf', (.10, -.055, -.18), (.10, .02, .20), who['accent'], .02, p)
    write(1.0, .20, -.47, -.03, '3A3038')


def book(p, c, write):
    box('Pages', (.02, .02, 0), (.92, .24, 1.24), 'F4EAD2', .01, p)
    for y in (-.13, .17):
        box('Cover', (0, y, 0), (1.0, .05, 1.32), c, .02, p)
    box('Spine', (-.49, .02, 0), (.05, .34, 1.32), c, .02, p)
    write(.84, .30, .12, -.17, 'F6E7B8')


def key(p, c, write):
    disc('Key bow', (0, 0, .42), .52, .10, mat(c), p, n=20)
    disc('Key hole', (0, -.005, .42), .24, .12, '2B2620', p, n=16)
    box('Key stem', (0, 0, -.12), (.11, .10, .86), c, .02, p)
    for z in (-.50, -.32):
        box('Key tooth', (.14, 0, z), (.22, .08, .10), c, .01, p)


def parcel(p, c, write):
    box('Parcel', (0, 0, 0), (1.15, 1.0, .95), c, .04, p)
    box('Ribbon', (0, 0, 0), (.16, 1.03, .98), 'B5402F', .01, p)
    box('Ribbon', (0, 0, 0), (1.18, .16, .98), 'B5402F', .01, p)
    write(.95, .26, .0, -.53, 'FFF8E8')


def bag(p, c, write):
    box('Bag', (0, 0, -.45), (1.15, .50, 1.0), c, .12, p)
    for s in (-1, 1):
        box('Bag handle', (s * .25, 0, .18), (.07, .10, .36), c, .02, p)
    box('Bag handle', (0, 0, .34), (.56, .10, .08), c, .02, p)
    write(.95, .26, -.45, -.28, 'FFF8E8')


def cup(p, c, write):
    disc('Cup', (0, 0, 0), .56, .72, c, p, r=(0, 0, 0), n=20)
    disc('Cup lid', (0, 0, .38), .60, .08, 'F4EFE2', p, r=(0, 0, 0), n=20)


def coin(p, c, write):
    disc('Coin', (0, 0, 0), .60, .08, c, p, n=24)
    write(.42, .34, 0, -.06, '5A3F16')


def watch(p, c, write):
    disc('Watch', (0, 0, 0), .86, .16, c, p, n=26)
    disc('Dial', (0, -.05, 0), .70, .12, 'FBF8F0', p, n=26)
    box('Hand', (0, -.12, .12), (.05, .02, .26), '15161A', 0, p)
    box('Hand', (.09, -.12, 0), (.20, .02, .05), '15161A', 0, p)
    disc('Crown', (0, 0, .50), .16, .16, c, p, r=(0, 0, 0), n=10)


def torch(p, c, write):
    disc('Torch', (0, 0, 0), .28, .9, c, p, n=14)
    disc('Torch head', (0, -.56, 0), .46, .26, '23262B', p, n=18)
    disc('Torch glass', (0, -.70, 0), .38, .03, mat('FFF3C4', 5), p, n=18)
    light('Torch light', (0, -1.1, 0), 'FFF0C8', 160, .3, None, p)


def orb(p, c, write):
    ball('Orb', (0, 0, 0), (.72, .72, .72), mat(c, 2.4), p)
    light('Orb light', (0, -.2, .1), c, 120, .5, None, p)


# ------------------------------------------------------------------ ground things
def dog(p, c, write):
    body = pivot('Dog body', (0, 0, .95), p)
    dark = '6B4A34'
    box('Dog trunk', (0, 0, 0), (.84, 1.5, .80), c, .24, body)
    box('Dog collar', (0, -.66, .34), (.66, .20, .52), 'B5402F', .08, body)
    head = pivot('Dog head', (0, -.92, .55), body)
    ball('Dog skull', (0, 0, 0), (.92, .84, .82), c, head)
    box('Dog muzzle', (0, -.46, -.12), (.46, .44, .34), 'F6EEDD', .14, head)
    ball('Dog nose', (0, -.68, -.02), (.20, .14, .16), '1C1A1C', head)
    for s in (-1, 1):
        ball('Dog eye', (s * .21, -.38, .10), (.13, .07, .16), '15161A', head)
        box('Dog ear', (s * .42, .04, .10), (.18, .34, .60), dark, .08, head, r=(0, s * 12, 0))
        for y in (-.5, .52):
            box('Dog leg', (s * .26, y, -.62), (.26, .28, .66), c, .10, body)
    box('Dog tail', (0, .82, .36), (.18, .18, .62), c, .07, body, r=(-24, 0, 0))


def bench(p, c, write):
    import town
    for k in range(3):
        box('Slat', (0, -.6 + k * .95, 1.85), (8.6, .8, .32), c, .08, p)
    for k in range(2):
        box('Back slat', (0, 1.45, 3.05 + k * 1.1), (8.6, .3, .75), c, .08, p, r=(-10, 0, 0))
    for s in (-1, 1):
        box('Leg', (s * 3.6, .1, .875), (.45, 2.6, 1.75), '2E3440', .06, p)


def crate(p, c, write):
    box('Crate', (0, 0, .85), (2.4, 1.8, 1.7), c, .04, p)
    for z in (.2, .85, 1.5):
        box('Crate slat', (0, -.93, z), (2.5, .08, .36), 'C9A06A', .02, p)
    write(2.1, .5, .85, -1.0, '3A2A1C')


def suitcase(p, c, write):
    box('Suitcase', (0, 0, 1.05), (2.2, .85, 1.7), c, .16, p)
    for s in (-1, 1):
        box('Case strap', (s * .62, 0, 1.05), (.18, .88, 1.73), '3A2A1C', .03, p)
    box('Case handle', (0, 0, 2.02), (.7, .18, .16), '3A2A1C', .05, p)
    write(1.0, .34, 1.05, -.45, 'FFF8E8')


def machine(p, c, write):
    """A strange machine with a lit display."""
    box('Machine', (0, 0, 1.9), (2.8, 1.9, 3.8), c, .14, p)
    box('Machine display', (0, -.97, 2.75), (2.2, .08, 1.0), mat('16323C', .2), .03, p)
    for k in range(4):
        ball('Machine light', (-.75 + .5 * k, -.98, 1.75), (.24, .12, .24), mat(('D9604C', 'F2C14E', '5FC79A', '5B8FC7')[k], 1.4), p)
    box('Machine slot', (0, -.98, 1.0), (1.2, .08, .30), '15161A', .02, p)
    for s in (-1, 1):
        disc('Machine pipe', (s * .8, 0, 4.1), .34, .7, '8C6A52', p, r=(0, 0, 0), n=14)
    write(2.0, .62, 2.75, -1.04, '9FF0DC')


def standing_sign(p, c, write):
    box('Sign post', (0, .12, 1.4), (.22, .22, 2.8), '6B4A34', .03, p)
    box('Sign foot', (0, .12, .08), (1.5, 1.1, .16), '6B4A34', .03, p)
    box('Sign plate', (0, -.04, 2.75), (3.2, .16, 1.9), c, .06, p)
    write(2.9, .80, 2.75, -.15, '23262E')


def standing_door(p, c, write):
    """A door in its frame with nothing behind it."""
    for s in (-1, 1):
        box('Frame', (s * 2.0, 0, 3.4), (.36, .6, 6.8), 'F4EFE2', .05, p)
    box('Frame', (0, 0, 6.7), (4.36, .6, .40), 'F4EFE2', .05, p)
    box('Door leaf', (0, 0, 3.3), (3.6, .24, 6.4), c, .05, p)
    for z in (4.7, 1.9):
        box('Leaf panel', (0, -.14, z), (2.5, .06, 2.0), c, .06, p)
    ball('Door knob', (1.35, -.3, 3.1), (.34, .34, .34), 'E3B23C', p)
    write(2.6, .60, 5.95, -.16, 'F6E7B8')


def mirror(p, c, write):
    box('Mirror frame', (0, 0, 3.1), (3.2, .24, 6.0), c, .10, p)
    box('Mirror glass', (0, -.14, 3.1), (2.7, .04, 5.4), mat('A9C3D2', .25), .02, p)
    box('Mirror shine', (-.4, -.17, 3.5), (.16, .01, 3.2), 'E4F0F6', 0, p, r=(0, 18, 0))
    box('Mirror shine', (.0, -.17, 3.3), (.07, .01, 2.8), 'E4F0F6', 0, p, r=(0, 18, 0))


def seat(p, c, write):
    """Brought in by the director. Its top matches director/direct.py SEAT: people sit with their hips at 1.2."""
    box('Seat', (0, 0, .86), (2.1, 1.9, .22), c, .08, p)
    box('Seat back', (0, .95, 2.0), (2.0, .2, 1.3), c, .08, p)
    for s in (-1, 1):
        box('Seat leg', (s * .85, 0, .38), (.18, 1.6, .76), '8A919B', .03, p)
        box('Seat post', (s * .85, .95, 1.2), (.16, .16, 1.0), '8A919B', .03, p)


def table(p, c, write):
    """A small table, top at 2.0."""
    disc('Table top', (0, 0, 1.91), 1.5, .18, c, p, r=(0, 0, 0), n=28)
    disc('Table leg', (0, 0, .95), .22, 1.8, '6B4A34', p, r=(0, 0, 0), n=12)
    disc('Table foot', (0, 0, .06), 1.0, .12, '6B4A34', p, r=(0, 0, 0), n=24)


MAKE = dict(seat=seat, table=table, note=note, letter=letter, phone=phone, ticket=ticket, photo=photo, book=book, key=key, parcel=parcel, bag=bag, cup=cup, coin=coin, watch=watch, torch=torch, orb=orb,
            dog=dog, bench=bench, crate=crate, suitcase=suitcase, machine=machine, sign=standing_sign, door=standing_door, mirror=mirror)


def wrap(body, width, size):
    """Break a line where the letters can be largest inside width x size."""
    words = body.split()
    best = [body], 0
    for n in range(1, min(4, len(words)) + 1):
        lines, goal = [[]], len(body) / n
        for w in words:
            if lines[-1] and len(lines) < n and len(' '.join(lines[-1] + [w])) > goal + 1.5:
                lines.append([])
            lines[-1].append(w)
        rows = [' '.join(x) for x in lines]
        letter = min(width / max(map(len, rows)) / .62, size / len(rows) / 1.2)
        if letter > best[1] * 1.08:
            best = rows, letter
    return best


def build(specs, looks={}):
    """specs: {name: {"is", "color", "texts": [every version of its text]}}. Returns {name: {root, versions}}."""
    out = {}
    for name, s in specs.items():
        root = pivot('Thing ' + name)
        make = partial(photo, look=looks.get(s.get('of'))) if s['is'] == 'photo' else MAKE[s['is']]
        versions = {}
        for body in s.get('texts', []):
            holder = versions[body] = pivot('Text', parent=root)

            def write(width, size, z, y, ink, body=body, holder=holder):
                if not body.strip():
                    return
                q = pivot('Line', (0, 0, z), holder)
                rows, s = wrap(body, width, size)
                for k, row in enumerate(rows):
                    text('Lettering', row, (0, y, ((len(rows) - 1) / 2 - k) * s * 1.2), s, ink, q, extrude=.002)
            if body == s['texts'][0]:
                make(root, s['color'], write)
            else:                                            # later versions: only the writing is new
                keep = set(root.children_recursive)
                spare = pivot('Spare')
                make(spare, s['color'], write)
                for o in [spare, *spare.children_recursive]:
                    if o not in keep:
                        o.hide_render = True
                        for c in list(o.users_collection):
                            c.objects.unlink(o)
        if not s.get('texts'):
            make(root, s['color'], lambda *a, **k: None)
        out[name] = dict(root=root, versions=versions)
    return out
