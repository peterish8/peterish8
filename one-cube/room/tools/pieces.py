"""The shapes of everything the page moves or lights itself, their pivots and collision boxes straight from the model, with no bake.
   python tools/pieces.py OUT.json        then   ROOM_MODEL=OUT.json node --test test/toys.test.mjs
tries every motion on the real shapes. Needs bpy and ROOM_TEX, like the other model scripts."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../blender'))
import bpy, numpy as np, room, lib
solids, tags = room.build(), {}
for o in bpy.data.objects:
    if o.type != 'MESH' or not o.get('live') or o['live'] == 'glass':
        continue
    me = o.data; v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v)
    M = np.array(o.matrix_world); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    v = np.stack([v[:, 0], v[:, 2], -v[:, 1]], 1)   # three.js axes
    tags.setdefault(o['live'], []).append(dict(mat=me.materials[0].name, v=[round(float(x), 5) for x in v.ravel()]))
json.dump(dict(tags=tags, pivots={k: [v[0], v[2], -v[1]] for k, v in lib.pivots.items()}, solids=solids, lamps={'desk': [lib.lampHead[0], lib.lampHead[2], -lib.lampHead[1]]} if getattr(lib, 'lampHead', None) else {}), open(sys.argv[1], 'w'), default=float)
print(len(tags), 'pieces')
