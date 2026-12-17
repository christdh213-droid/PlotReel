"""Runs inside Blender: build the world, let the renderer choose the cameras, render this copy's share of the frames.

blender -b --factory-startup --python-exit-code 1 --python film.py -- plan.json
"""
import json, sys
from pathlib import Path
from time import perf_counter as now
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from world import World, point, AWAY

plan = json.loads(Path(sys.argv[-1]).read_text('utf8'))
jobs, out, part = plan['jobs'], Path(plan['out']), plan.get('part', [0, 1])
out.mkdir(parents=True, exist_ok=True)
t0 = now()
w = World(plan)
scene = w.scene
built = now() - t0


def owner(o):
    while o.parent:
        o = o.parent
    return o


def blocked(eye, aim, name, dg):
    """What stands between the camera and a face, or None."""
    ray = aim - eye
    left, d, at = ray.length, ray.normalized(), eye.copy()
    mine = w.cast[name]['root'] if name else None
    walls = {o.name for parts, axis, side, plane in w.walls if (eye[axis] - plane) * side > -.15 for o in parts}
    for _ in range(60):
        hit, loc, _, _, o, _ = scene.ray_cast(dg, at, d, distance=left)
        if not hit or (mine and owner(o) is mine) or (not mine and (loc - aim).length < 1.6):
            return None
        if o.hide_render or o.name in walls:
            left -= (loc - at).length + .02
            at = loc + d * .02
            if left <= 0:
                return None
            continue
        return o.name.partition('.')[0]
    return None


def up(o):
    while o:
        yield o
        o = o.parent


home = {}


def slim(job):
    """Detach what this shot never shows. EEVEE pays for every object in the scene, seen or not."""
    for o, groups in home.items():
        for c in groups:
            c.objects.link(o)
    home.clear()
    for link in w.hair.collection_objects:                    # relinking forgets this setting: hair must not shade faces
        link.light_linking.link_state = 'EXCLUDE'
    need = set()
    for i in sorted({0, *range(0, job['count'], 8), job['count'] - 1}):
        w.pose(i)
        for o in scene.objects:
            if o.name not in need and not o.hide_render and not (o.type in ('MESH', 'CURVE', 'FONT', 'EMPTY') and owner(o).location.z < AWAY / 2):
                need.update(p.name for p in up(o))
    for o in list(scene.objects):
        if o.type in ('MESH', 'CURVE', 'FONT', 'EMPTY') and o.name not in need:
            home[o] = list(o.users_collection)
            for c in home[o]:
                c.objects.unlink(o)


if plan['set'] != 'rooms' and not plan.get('stills'):
    from merge import merge
    merge(w, jobs)
# ------------------------------------------------------------------ the real set has the last word on cameras
notes = []
t1 = now()
if jobs:                                                      # every copy works this out itself; it takes seconds
    for j in jobs:
        w.job = j
        for n, cut in enumerate(j['cuts']):
            (a, b), hits = cut['span'], []
            if cut.get('held'):                                   # aim at where the hand really is, not where the plan expects it
                w.pose(round((a + b) / 2 * (j['count'] - 1)))
                bpy.context.view_layer.update()
                real = w.things[cut['thing']]['root'].matrix_world.translation
                shift = [x - y for x, y in zip(real, cut['point'])]
                cut['point'] = list(real)
                for opt in cut['options']:
                    for key in ('from', 'to'):
                        opt['entry'][key] = [x + (shift[i % 3] if i < 6 else 0) for i, x in enumerate(opt['entry'][key])]
            for f in (.12, .5, .9):
                w.pose(round((a + (b - a) * f) * (j['count'] - 1)))
                bpy.context.view_layer.update()
                dg = bpy.context.evaluated_depsgraph_get()
                s = .42 * f + .58 * f * f * (3 - 2 * f)
                for k, opt in enumerate(cut['options']):
                    e = opt['entry']
                    eye = Vector([x + (y - x) * s for x, y in zip(e['from'][:3], e.get('to', e['from'])[:3])])
                    for name in cut['focus'] or [None]:
                        if name and name != cut['lead'] and opt['shot'] in ('over', 'close'):
                            continue
                        if name and w.cast[name]['root'].location.z < AWAY / 2:
                            continue
                        h = blocked(eye, Vector(cut['point']) if name is None else point(w.cast[name], 'head'), name, dg)
                        if h:
                            hits.append((k, name, h))
            cost = [opt['score'] + sum(4.0 if name in (cut['lead'], None) else 1.6 for kk, name, _ in hits if kk == k) for k, opt in enumerate(cut['options'])]
            best = min(range(len(cost)), key=cost.__getitem__)
            e = j['stage']['camera'][n] = cut['options'][best]['entry']
            notes.append(dict(shot=j['name'], cut=n, kind=cut['options'][best]['shot'], chosen=best, first_clear=not any(k == 0 for k, *_ in hits), clear=not any(k == best for k, *_ in hits), score=round(cost[best], 2), entry=e))
    if part[0] == 0:
        (out / f'cameras-{plan["set"]}.json').write_text(json.dumps(notes, indent=1), 'utf8')
checked = now() - t1

t3, frames, total, seen = now(), 0, sum(j['count'] for j in jobs), 0
for j in jobs:
    w.job, count = j, j['count']
    folder = out / j['name']
    folder.mkdir(exist_ok=True)
    if plan.get('stills'):
        pick = sorted({round((c['span'][0] + (c['span'][1] - c['span'][0]) * f) * (count - 1)) for c in j['cuts'] for f in plan['stills']})
        pick = pick if plan['jobs'].index(j) % part[1] == part[0] else []
    else:
        a, b = (round(total * (part[0] + k) / part[1]) - seen for k in (0, 1))
        pick = [i for i in range(max(0, a), max(0, min(count, b))) if not (folder / f'{i + 1:04d}.png').exists()]
        seen += count
    if not pick:
        continue
    slim(j)
    for i in pick:
        w.pose(i)
        bpy.context.view_layer.update()
        scene.render.filepath = str(folder / f'{i + 1:04d}.png')
        bpy.ops.render.render(write_still=True)
        frames += 1
        print('FRAME', flush=True)
spent = now() - t3
done = dict(set=plan['set'], frames=frames, build_s=round(built, 1), cameras_s=round(checked, 1), cuts=len(notes), clear=sum(n['clear'] for n in notes), render_s=round(spent, 1), frame_s=round(spent / max(1, frames), 3))
(out / f'timing-{plan["set"]}-{part[0]}.json').write_text(json.dumps(done), 'utf8')
print('DONE', json.dumps(done), flush=True)
