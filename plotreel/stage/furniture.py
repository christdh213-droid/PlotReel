"""Furniture for rooms. Each function builds one item around its own origin: fronts face -y, floor at z 0.

A place file names an item and where it stands: {"is": "sofa", "at": [4, 6], "yaw": 0, "color": "5B7F6B"}.
Wall items use "on": "back" / "left" / "right" / "front" and "at": [along the wall, height].
"""
import random
from shapes import box, ball, disc, light, mat, pivot, sin, cos
from town import text
from townplan import BENCH_SEAT as SEAT

WOOD, DARK, STEEL, CREAM = 'B98453', '6B4A34', '6F7782', 'F4EFE2'


def desk(p, color='D9A66B', chair='3F7FB8', **_):
    box('Desk top', (0, 0, 2.63), (4.4, 2.5, .24), color, .06, p)
    for s in (-1, 1):
        box('Desk leg', (s * 2.0, 0, 1.25), (.2, 2.1, 2.5), STEEL, .04, p)
    if chair:
        seat(p, chair, -2.9)


def seat(p, color='3F7FB8', y=0, **_):
    """A chair whose back is at -y, so the person on it looks along +y. Turn it with yaw."""
    box('Seat', (0, y, SEAT - .12), (2.4, 2.2, .24), color, .08, p)
    box('Seat back', (0, y - 1.1, SEAT + 1.2), (2.3, .2, 1.3), color, .08, p)
    for s in (-1, 1):
        box('Seat leg', (s * 1.0, y, SEAT / 2 - .1), (.18, 1.9, SEAT - .2), STEEL, .03, p)
        box('Seat post', (s * 1.0, y - 1.07, SEAT + .4), (.16, .16, 1.4), STEEL, .03, p)


def table(p, color='F4F1E8', edge='3F7FB8', width=7, depth=4, height=2.75, **_):
    box('Table top', (0, 0, height - .14), (width, depth, .28), color, .10, p)
    box('Table edge', (0, 0, height - .15), (width + .1, depth + .1, .14), edge, .05, p)
    for s in (-1, 1):
        box('Table leg', (s * (width / 2 - .4), 0, height / 2 - .15), (.3, depth * .7, height - .3), STEEL, .05, p)


def sofa(p, color='5B7F6B', width=8, **_):
    box('Sofa base', (0, 0, .95), (width, 3.4, 1.3), color, .25, p)
    box('Sofa back', (0, 1.5, 2.6), (width, .9, 2.9), color, .30, p)
    for s in (-1, 1):
        box('Sofa arm', (s * (width / 2 - .1), -.1, 1.7), (.9, 3.5, 1.7), color, .28, p)
        box('Cushion', (s * width * .22, -.25, 1.78), (width * .41, 2.7, .55), color, .18, p)
    box('Pillow', (-width * .30, .55, 2.75), (1.5, .6, 1.4), 'E3B26B', .22, p, r=(-14, 0, 12))


def bed(p, color='5F7FA8', sheet=CREAM, **_):
    """Head end at +y."""
    box('Bed frame', (0, 0, .8), (6.2, 10, 1.0), WOOD, .10, p)
    box('Mattress', (0, 0, 1.6), (5.9, 9.6, .9), sheet, .22, p)
    box('Blanket', (0, -1.3, 1.85), (6.2, 7.2, .75), color, .24, p)
    box('Headboard', (0, 5.0, 2.6), (6.4, .4, 4.2), WOOD, .12, p)
    for s in (-1, 1):
        box('Bed pillow', (s * 1.45, 3.6, 2.35), (2.4, 1.6, .7), 'FFFFFF', .26, p)


def shelf(p, color=WOOD, width=8, height=9, seed=1, **_):
    rng = random.Random(seed)
    box('Shelf back', (0, .6, height / 2), (width, .12, height), color, .02, p)
    for s in (-1, 1):
        box('Shelf side', (s * width / 2, 0, height / 2), (.22, 1.4, height), color, .03, p)
    n = max(2, round(height / 2.2))
    for k in range(n + 1):
        z = .12 + k * (height - .24) / n
        box('Shelf board', (0, 0, z), (width, 1.4, .2), color, .03, p)
        x = -width / 2 + .3
        while k < n and x < width / 2 - .5:
            w, h = rng.uniform(.22, .5), rng.uniform(1.1, 1.65)
            if rng.random() < .14:
                ball('Ornament', (x + .4, -.1, z + .5), (.7, .7, .8), rng.choice(('D9A33C', '4E8F8A', 'C86A54')), p)
                x += 1.1
                continue
            box('Book', (x + w / 2, -.05, z + .1 + h / 2), (w * .94, 1.0, h), rng.choice(('B5503C', '3F6FA0', 'E3B26B', '4E7F5E', '7A5A8E', 'E8E0CC')), .02, p)
            x += w


def counter(p, color='4F7F68', top='B27B4C', width=14, register=True, **_):
    box('Counter', (0, 0, 1.5), (width, 3, 3.0), color, .08, p)
    n = round(width / 2.8)
    for k in range(n):
        box('Counter panel', (-width / 2 + width * (k + .5) / n, -1.54, 1.45), (width / n - .5, .1, 2.0), color, .05, p)
    box('Counter top', (0, 0, 3.12), (width + .6, 3.6, .28), top, .06, p)
    if register:
        r = pivot('Register', (width * .25, .1, 3.26), p)
        box('Register body', (0, .2, .55), (2.0, 1.6, 1.1), '8E3B32', .12, r)
        box('Register keys', (0, -.62, .62), (1.5, .5, .5), 'F0E6CF', .06, r, r=(-28, 0, 0))
        box('Register head', (0, .5, 1.45), (1.7, .5, .8), '6E2C26', .10, r)
        box('Register glass', (0, .23, 1.5), (1.3, .06, .5), 'DDF0E4', 0, r, g=.5)


def kitchen(p, color='E9E2D0', top='5A5F68', width=14, **_):
    box('Units', (0, 0, 1.5), (width, 2.6, 3.0), color, .06, p)
    box('Worktop', (0, -.1, 3.1), (width + .2, 2.9, .25), top, .05, p)
    box('Wall units', (0, .5, 8.2), (width, 1.6, 2.8), color, .06, p)
    n = round(width / 2.4)
    for k in range(n):
        x = -width / 2 + width * (k + .5) / n
        box('Door line', (x + width / n / 2, -1.32, 1.5), (.05, .04, 2.6), 'A79F8C', 0, p)
        box('Handle', (x + width / n * .32, -1.36, 2.4), (.10, .08, .5), STEEL, .02, p)
    ball('Kettle', (-width * .28, -.2, 3.7), (1.0, 1.0, 1.0), 'C86A54', p)
    box('Toaster', (width * .18, -.1, 3.65), (1.3, .8, .9), 'BFC5CC', .18, p)


def fridge(p, color='E8ECEE', **_):
    box('Fridge', (0, 0, 3.6), (3.4, 2.8, 7.2), color, .18, p)
    box('Fridge line', (0, -1.42, 4.8), (3.3, .04, .08), '9AA2AA', 0, p)
    for z in (5.4, 4.1):
        box('Fridge handle', (-1.3, -1.5, z), (.14, .14, .9), STEEL, .04, p)
    for x, z, c in ((.4, 6.0, 'F2C14E'), (.9, 5.6, 'D9604C'), (.1, 3.6, '5B8FC7')):
        box('Magnet', (x, -1.44, z), (.5, .06, .4), c, .02, p)


def lockers(p, color='5D8FB8', count=7, **_):
    for k in range(count):
        x = (k - (count - 1) / 2) * 2.8
        box('Locker', (x, 0, 4.5), (2.7, 1.6, 9.0), color, .06, p)
        for z in (7.7, 7.3, 6.9):
            box('Locker slot', (x, -.82, z), (1.4, .05, .13), '33475A', 0, p)
        box('Locker latch', (x + .9, -.86, 4.6), (.16, .1, .6), 'D8DCE0', .02, p)


def cabinet(p, color='8A929C', count=2, **_):
    for k in range(count):
        x = (k - (count - 1) / 2) * 2.7
        box('Cabinet', (x, 0, 2.9), (2.6, 2.2, 5.8), color, .06, p)
        for j in range(4):
            box('Drawer', (x, -1.12, .85 + j * 1.38), (2.3, .06, 1.22), color, .03, p)
            box('Drawer handle', (x, -1.2, 1.1 + j * 1.38), (.7, .1, .12), '2E333A', .02, p)


def console(p, color='3C4654', screens=3, **_):
    """A control desk with lit screens."""
    w = screens * 3.2
    box('Console', (0, 0, 1.4), (w + .6, 3.0, 2.8), color, .10, p)
    box('Console slope', (0, -.7, 3.0), (w, 1.7, .3), '2B323C', .05, p, r=(20, 0, 0))
    rng = random.Random(4)
    for k in range(screens * 5):
        box('Key', (-w / 2 + .5 + k * (w - 1) / (screens * 5 - 1), -.95, 3.04), (.28, .3, .16), rng.choice(('D9604C', 'F2C14E', '5FC79A', 'E8ECEE')), .03, p, r=(20, 0, 0), g=.4)
    for k in range(screens):
        x = (k - (screens - 1) / 2) * 3.2
        box('Monitor', (x, .9, 4.9), (3.0, .3, 2.3), '22272E', .06, p)
        box('Monitor glass', (x, .72, 4.9), (2.7, .04, 2.0), mat('3E8FA8', 1.1), 0, p)
        for j in range(4):
            box('Trace', (x - .5 + .1 * j, .69, 4.3 + .4 * j), (1.2 + .3 * ((j * 7 + k) % 3), .02, .10), mat('B8F0E0', 1.6), 0, p)


def computer(p, color='D9A66B', **_):
    desk(p, color, None)
    box('Stand', (0, .5, 3.1), (.5, .4, .8), '2E333A', .05, p)
    box('Monitor', (0, .5, 4.4), (3.0, .25, 1.9), '2E333A', .08, p)
    box('Monitor glass', (0, .36, 4.4), (2.7, .04, 1.6), mat('8FC1E8', .9), 0, p)
    box('Keyboard', (0, -.5, 2.8), (1.9, .7, .10), 'E8E8EA', .04, p)
    ball('Mug', (1.5, -.3, 3.0), (.5, .5, .56), 'C86A54', p)


def tv(p, **_):
    box('TV stand', (0, 0, .9), (6, 1.7, 1.8), DARK, .06, p)
    box('TV', (0, 0, 3.9), (5.6, .35, 3.4), '1D2026', .08, p)
    box('TV glass', (0, -.2, 3.9), (5.2, .04, 3.0), mat('2F4A60', .35), 0, p)


def lamp(p, color='F2D8A0', bright=1, **_):
    disc('Lamp foot', (0, 0, .1), 1.5, .2, DARK, p, r=(0, 0, 0))
    disc('Lamp pole', (0, 0, 2.9), .14, 5.6, DARK, p, r=(0, 0, 0), n=10)
    disc('Lamp shade', (0, 0, 6.1), 2.1, 1.5, mat(color, 1.6 * bright), p, r=(0, 0, 0))
    light('Lamp light', (0, 0, 6.0), 'FFD9A0', 420 * bright, .8, None, p)


def pendant(p, color='C86A54', **_):
    """On the ceiling: use "at": [x, y, height]."""
    disc('Cord', (0, 0, 3), .08, 6, '2B2F36', p, r=(0, 0, 0), n=6)
    disc('Shade', (0, 0, 0), 2.6, 1.0, color, p, r=(0, 0, 0))
    ball('Bulb', (0, 0, -.5), (.9, .9, .7), mat('FFE9B8', 3), p)


def plant(p, size=1.0, **_):
    disc('Pot', (0, 0, .7 * size), 1.5 * size, 1.4 * size, 'C8714E', p, r=(0, 0, 0), n=18)
    rng = random.Random(3)
    for k in range(9):
        a = k * 2.4
        ball('Leaf', (.6 * size * cos(a), .6 * size * sin(a), (1.9 + .26 * k) * size), (1.3 * size, 1.3 * size, .8 * size), rng.choice(('4E9A5A', '3F854C', '66AE62')), p)


def rug(p, color='C86A54', width=12, depth=8, **_):
    box('Rug', (0, 0, .04), (width, depth, .08), color, .02, p)
    box('Rug band', (0, 0, .06), (width - 1.4, depth - 1.4, .08), CREAM, .02, p)
    box('Rug centre', (0, 0, .08), (width - 2.2, depth - 2.2, .08), color, .02, p)


def boxes(p, seed=2, count=7, **_):
    rng = random.Random(seed)
    x = 0
    for k in range(count):
        w, h = rng.uniform(1.6, 2.4), rng.uniform(1.4, 2.0)
        on = k % 3 == 2
        at = x - (3.4 if on else 0)
        z = 1.95 if on else 0
        box('Carton', (at, 0, h / 2 + z), (w, 2, h), rng.choice(('C09A6A', 'B58C5C', 'CDA878')), .04, p, r=(0, 0, rng.uniform(-8, 8)))
        box('Tape', (at, 0, h + z + .005), (w * .9, .3, .02), 'E8DCC0', 0, p)
        x += 0 if on else 2.5


def pipes(p, width=24, height=11.6, **_):
    for z, c, d in ((height, '8C6A52', .7), (height - 1, '6F7782', .5)):
        disc('Pipe', (0, 0, z), d, width, c, p, r=(0, 90, 0), n=14)
        for k in range(4):
            disc('Pipe joint', (-width / 2 + width * (k + .5) / 4, 0, z), d * 1.4, .5, c, p, r=(0, 90, 0), n=14)


def boiler(p, **_):
    disc('Boiler', (0, 0, 4), 5, 7, '9A5A44', p, r=(0, 0, 0))
    disc('Boiler cap', (0, 0, 7.7), 3.8, .6, '7C4636', p, r=(0, 0, 0))
    box('Boiler hatch', (0, -2.5, 3), (2, .3, 1.8), '3A3E46', .1, p)
    disc('Boiler gauge', (1.2, -2.35, 5.5), 1.0, .2, 'F3EAD2', p)


def vending(p, color='C8503C', **_):
    box('Vending', (0, 0, 4), (4.2, 2.8, 8), color, .12, p)
    box('Vending glass', (-.5, -1.42, 4.8), (2.8, .06, 5.2), mat('FBE9C4', .8), 0, p)
    rng = random.Random(8)
    for r in range(4):
        for k in range(4):
            box('Snack', (-1.6 + k * .72, -1.48, 2.7 + r * 1.25), (.5, .08, .7), rng.choice(('3F6FA0', 'E3B26B', '4E7F5E', 'B5503C')), .04, p)
    box('Keypad', (1.5, -1.45, 5.0), (.7, .08, 1.1), '2B2F36', .03, p)


# ------------------------------------------------------------------ wall items: origin on the wall, facing -y into the room
def lift(p, color='AEB6BE', **_):
    box('Lift frame', (0, 0, 4.7), (8.4, .5, 9.4), '7C858E', .06, p)
    for s in (-1, 1):
        box('Lift door', (s * 1.75, -.28, 4.4), (3.4, .12, 8.6), color, .02, p)
    box('Lift display', (0, -.32, 9.0), (1.8, .1, .6), mat('F2A33C', 1.6), .02, p)
    box('Lift call', (5.0, -.2, 4.2), (.5, .14, 1.0), 'D8DCE0', .04, p)
    ball('Lift button', (5.0, -.3, 4.2), (.26, .1, .26), mat('F2C14E', 1.4), p)


def window(p, width=8, height=6.4, curtain=None, glass=None, **_):
    box('Window frame', (0, -.06, 0), (width + 1, .16, height + 1), 'FFFFFF', .05, p)
    box('Window', (0, -.16, 0), (width, .1, height), glass or mat('CFE4F8', 1.2), 0, p)
    box('Glazing bar', (0, -.24, 0), (.3, .1, height), 'FFFFFF', 0, p)
    box('Glazing bar', (0, -.24, height * .12), (width, .1, .22), 'FFFFFF', 0, p)
    if curtain:
        disc('Curtain rail', (0, -.5, height / 2 + .9), .16, width + 3.4, DARK, p, r=(0, 90, 0), n=8)
        for s in (-1, 1):
            for k in range(4):
                box('Curtain', (s * (width / 2 + .95 - k * .48), -.5, -.3), (.5, .34, height + 2.2), curtain, .12, p)


def door(p, color='A9714C', **_):
    box('Door frame', (0, -.05, 4.3), (5.4, .3, 8.8), CREAM, .06, p)
    box('Door', (0, -.2, 4.1), (4.4, .2, 8.2), color, .05, p)
    for z in (6.0, 2.4):
        box('Door panel', (0, -.31, z), (3.0, .06, 2.6), color, .06, p)
    ball('Door knob', (1.6, -.45, 3.9), (.36, .36, .36), 'E3B23C', p)


def board(p, sign=None, width=22, color='2F5548', ink='F4F1E6', **_):
    box('Board frame', (0, -.1, 0), (width + 1, .2, 6.6), WOOD, .08, p)
    box('Board', (0, -.24, 0), (width, .1, 5.7), color, 0, p)
    box('Ledge', (0, -.5, -3.4), (width, .6, .2), WOOD, .04, p)
    lettering(p, sign, width * .9, 2.2, ink, -.34)


def sign(p, sign=None, width=9, height=3.6, color='2F4A5A', ink='FFE7A3', **_):
    box('Sign panel', (0, -.1, 0), (width, .24, height), color, .10, p)
    lettering(p, sign, width * .88, height * .5, ink, -.26)


def lettering(p, body, width, size, ink, y, extrude=.01):
    if not body:
        return
    rows = [r for r in body.split('\n') if r.strip()][:3]
    size = size / (1, 1.35, 1.9)[len(rows) - 1]
    for k, row in enumerate(rows):
        s = min(size, 1.75 * width / max(1, len(row)))
        text('Lettering', row, (0, y, ((len(rows) - 1) / 2 - k) * size * 1.25), s, ink, p, extrude=extrude)


def poster(p, color='3F7FB8', **_):
    box('Poster', (0, -.06, 0), (3.6, .1, 4.8), 'FBF8EE', .02, p)
    box('Poster art', (0, -.14, .5), (2.8, .06, 2.6), color, .02, p)
    box('Poster line', (0, -.14, -1.4), (2.4, .06, .3), '50545C', 0, p)


def picture(p, color='6D8FB8', width=4.4, height=3.2, **_):
    box('Frame', (0, -.08, 0), (width + .7, .2, height + .7), WOOD, .06, p)
    box('Mount', (0, -.2, 0), (width + .1, .06, height + .1), CREAM, 0, p)
    box('Scene', (0, -.25, 0), (width - .6, .04, height - .6), color, 0, p)
    box('Hill', (0, -.28, -height * .28), (width - .6, .03, height * .26), '5E8F62', 0, p)


def clock(p, **_):
    disc('Clock rim', (0, -.1, 0), 3.2, .24, '2B2F36', p)
    disc('Clock', (0, -.16, 0), 2.8, .28, 'F8F8F4', p)
    box('Clock hand', (0, -.34, .45), (.14, .06, .95), '15161A', 0, p)
    box('Clock hand', (.35, -.34, 0), (.75, .06, .14), '15161A', 0, p)


def hooks(p, **_):
    for k, c in enumerate(('C8503C', '3F6FA0', 'E3B26B', '4E7F5E')):
        box('Hook', ((k - 1.5) * 2.6, -.2, 1.3), (.2, .5, .2), WOOD, .03, p)
        box('Hanging coat', ((k - 1.5) * 2.6, -.5, 0), (1.5, .6, 2.6), c, .24, p)


def striplight(p, width=8, **_):
    """On the ceiling: use "at": [x, y, height]."""
    box('Strip case', (0, 0, 0), (width, .9, .3), 'E8E8E4', .04, p)
    box('Strip tube', (0, 0, -.18), (width - .4, .6, .1), mat('F4FAFF', 4), 0, p)
