"""Speed: join everything that never moves into one mesh per material, and drop hidden leftovers. The town needs this."""
import bpy, numpy as np
from mathutils import Matrix
from collections import Counter, defaultdict


def state(o):
    return (o.hide_render, *[round(v, 4) for r in o.matrix_world for v in r], *[round(v, 3) for v in o.color], id(o.data))


def per_object(m, seen={}):
    if m.name not in seen:
        seen[m.name] = bool(m.node_tree) and any(n.bl_idname in ('ShaderNodeObjectInfo', 'ShaderNodeTexImage') or
                        (n.bl_idname == 'ShaderNodeTexCoord' and any(n.outputs[k].is_linked for k in ('Object', 'Generated', 'UV'))) or
                        (n.bl_idname == 'ShaderNodeAttribute') for n in m.node_tree.nodes)
    return seen[m.name]


def merge(world, jobs):
    scene = world.scene
    first, moving = {}, set()
    for j in jobs:
        world.job = j
        for i in (0, j['count'] // 2, j['count'] - 1):
            world.pose(i)
            bpy.context.view_layer.update()
            for o in scene.objects:
                s = state(o)
                if first.setdefault(o.name, s) != s:
                    moving.add(o.name)
    cast = {c.name for r in [*world.cast.values(), *world.pool.values(), *world.things.values()] for c in [r['root'], *r['root'].children_recursive]}
    stats = Counter()
    groups, dead, keep = defaultdict(list), [], set()
    dg = bpy.context.evaluated_depsgraph_get()
    def parts(c, M, depth=0):
        """Everything a collection instance draws, with its matrix."""
        M = M @ Matrix.Translation(-c.instance_offset)
        for k in c.all_objects:
            if k.hide_render:
                continue
            if k.instance_type == 'COLLECTION' and k.instance_collection:
                yield from parts(k.instance_collection, M @ k.matrix_world, depth + 1)
            elif k.type in ('MESH', 'CURVE', 'FONT'):
                yield k, M @ k.matrix_world
    fixed = lambda o: o.name not in cast and o.name not in moving and not any(p.name in moving or p.name in cast for p in up(o))
    gone = []
    for o in list(scene.objects):
        if o.type == 'EMPTY' and o.instance_type == 'COLLECTION' and o.instance_collection:
            inner = list(parts(o.instance_collection, o.matrix_world))
            mats = [[s.material for s in k.material_slots if s.material] for k, _ in inner]
            if fixed(o) and not o.hide_render and all(m and not any(per_object(x) for x in m) for m in mats):
                for (k, M), m in zip(inner, mats):
                    groups[tuple(x.name for x in m)].append((k, M))
                gone.append(o)
                stats['instances merged'] += 1
            else:
                stats['instances kept'] += 1
                keep.add(o.name)
            continue
        if o.type not in ('MESH', 'CURVE', 'FONT'):
            stats['kept ' + o.type] += 1
            continue
        if o.name in cast or o.name in moving or any(p.name in moving or p.name in cast for p in up(o)):
            stats['kept moving'] += 1
            continue
        if o.hide_render:
            dead.append(o)
            stats['hidden, dropped'] += 1
            continue
        mats = [s.material for s in o.material_slots if s.material]
        if not mats or any(per_object(m) for m in mats) or not o.visible_shadow:
            stats['kept special material'] += 1
            continue
        groups[tuple(m.name for m in mats)].append((o, o.matrix_world.copy()))
        gone.append(o)
        stats['merged'] += 1
    tris = 0
    for names, objs in groups.items():
        V, L, S, T, MI, SF, SE, E = [], [], [], [], [], [], [], []
        nv = nl = 0
        for o, M in objs:
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            a = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('co', a)
            M = np.array(M)
            v = a.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            l = np.empty(len(me.loops), 'i'); me.loops.foreach_get('vertex_index', l)
            s = np.empty(len(me.polygons), 'i'); me.polygons.foreach_get('loop_start', s)
            t = np.empty(len(me.polygons), 'i'); me.polygons.foreach_get('loop_total', t)
            mi = np.empty(len(me.polygons), 'i'); me.polygons.foreach_get('material_index', mi)
            sm = np.empty(len(me.polygons), bool); me.polygons.foreach_get('use_smooth', sm)
            V.append(v); L.append(l + nv); S.append(s + nl); T.append(t); MI.append(mi); SF.append(sm)
            nv += len(v); nl += len(l)
            ev.to_mesh_clear()
        me = bpy.data.meshes.new('Merged')
        V, L, S, T = map(np.concatenate, (V, L, S, T))
        me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype('f').ravel())
        me.loops.add(len(L)); me.loops.foreach_set('vertex_index', L.astype('i'))
        me.polygons.add(len(S)); me.polygons.foreach_set('loop_start', S.astype('i'))
        for n in names:
            me.materials.append(bpy.data.materials[n])
        me.polygons.foreach_set('material_index', np.concatenate(MI))
        me.polygons.foreach_set('use_smooth', np.concatenate(SF))
        me.update(calc_edges=True)
        tris += int((T - 2).sum())
        scene.collection.objects.link(bpy.data.objects.new('Merged ' + names[0], me))
    def unlink(o):
        for c in list(o.users_collection):
            c.objects.unlink(o)
    for o in [*dead, *gone]:
        unlink(o)
    live = {p.name for o in scene.objects if o.type != 'EMPTY' for p in up(o)}
    for o in list(scene.objects):                             # pivots that no longer hold anything on screen
        if o.type == 'EMPTY' and o.name not in live and o.name not in keep and o.name not in cast and o.name not in moving:
            unlink(o)
            stats['empty pivots, unlinked'] += 1
    stats['merged meshes'] = len(groups)
    stats['merged triangles'] = tris
    return dict(stats)


def up(o):
    while o.parent:
        o = o.parent
        yield o
