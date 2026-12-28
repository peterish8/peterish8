"""Quick path-traced look at the model. python preview.py OUTDIR cam,cam [spp] [nocloth]"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, room, light
t = time.time()
s = room.build(cloth='nocloth' not in sys.argv)
print('built', round(time.time() - t, 1), 's', len(bpy.data.objects), 'objects', sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'), 'faces')
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[1] + '/room.blend')
light.setup(sky=sys.argv[1] + '/sky.hdr')
if os.path.exists(sys.argv[1] + '/city.npz'):
    import city; city.attach(sys.argv[1])
for c in sys.argv[2].split(','):
    t = time.time()
    light.render(c, f'{sys.argv[1]}/{c}.png', int(sys.argv[3]) if len(sys.argv) > 3 else 32)
    print(c, round(time.time() - t, 1))
