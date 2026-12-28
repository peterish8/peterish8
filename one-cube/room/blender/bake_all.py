"""The whole bake in one go: model, every light group, reflections, export. Start it again after a stop and it goes on
where it was; what is finished for this model and these lamps is skipped.

  python bake_all.py WORK [OUT] [--spp 28] [--only a,strip,halo] [--prep] [--quick] [--dry]

WORK needs sky.hdr, sky.npy, city.npz and city.npy. OUT is the folder pack.mjs reads (baked/); without it nothing is
exported. --prep rebuilds the model even if it looks unchanged. --quick halves every light map for a
rough look. --dry only says what would run.
Four cores; about 40 minutes at the default when the machine is otherwise idle."""
import os, sys, time, json, glob, subprocess, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
a = argparse.ArgumentParser(); a.add_argument('work'); a.add_argument('out', nargs='?'); a.add_argument('--spp', type=float, default=28); a.add_argument('--only', default=''); a.add_argument('--prep', action='store_true'); a.add_argument('--quick', action='store_true'); a.add_argument('--dry', action='store_true')
a = a.parse_args()
if a.quick:
    os.environ['BAKE_QUICK'] = '1'
W = os.path.abspath(a.work); blend = W + '/bake.blend'
for f in ('sky.hdr', 'sky.npy', 'city.npz', 'city.npy'):
    if not os.path.exists(f'{W}/{f}'):
        sys.exit(f'missing {W}/{f}')
# Sunlight has the hardest edges, the screens the softest light. The big picture comes first, so a stopped run is still of use
LIGHT = [('a', 1), ('ceiling', 1), ('strip', 1), ('halo', 1), ('bed', 1), ('floor', 1), ('desk', 1), ('b', 1.1), ('crt', .8), ('arcade', .8)]
SEC = dict(prep=95, guide=16, a=330, b=170, crt=70, arcade=60, export=130, probe=42)   # seconds at 28 samples, idle machine
only = {q for q in a.only.split(',') if q}
model = [f for f in glob.glob(HERE + '/*.py') + glob.glob(HERE + '/*.npz') + [HERE + '/../materials.json'] + glob.glob(HERE + '/../sculta/*') if os.path.basename(f) not in ('light.py', 'bake.py', 'bake_all.py', 'export.py', 'clean.py', 'preview.py', 'sky.py', 'city.py')]
model += glob.glob(os.environ.get('ROOM_TEX', HERE + '/../build/tex') + '/*.json')
prep = a.prep or not os.path.exists(blend) or os.path.getmtime(blend) < max(map(os.path.getmtime, model))
k = a.spp / 28
jobs = ([('prep', ['prep', W], SEC['prep'])] if prep else []) + [('guide', ['light', W, 'guide', '1'], SEC['guide'])]
jobs += [(f'light {s}', ['light', W, s, str(max(1, round(a.spp * m)))], SEC.get(s, 140) * (.3 + .7 * k)) for s, m in LIGHT if not only or s in only]
jobs += [(f'mirror {s}', ['probe', W, s, str(max(4, round(a.spp * 1.5)))], SEC['probe'] * (.3 + .7 * k)) for s in 'acbd' if not only]
jobs += [('export', ['export', W, os.path.abspath(a.out)], SEC['export'])] if a.out else []
t0, planned, pace = time.time(), sum(j[2] for j in jobs), 1.0
print(f'{len(jobs)} steps, about {planned / 60:.0f} minutes if nothing is there yet' + ('' if not a.dry else ':\n  ' + '\n  '.join(j[0] for j in jobs)), flush=True)
if a.dry:
    sys.exit()
took = guess = 0
for i, (name, args, sec) in enumerate(jobs):
    t = time.time(); log = []
    p = subprocess.Popen([sys.executable, HERE + '/bake.py', *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=HERE)
    for l in p.stdout:
        log.append(l); print('     ' + l.rstrip(), flush=True) if l.startswith('[') else None
    if p.wait():
        print(''.join(log[-40:])); sys.exit(f'{name} failed; run the same command again to go on from here')
    d = time.time() - t; skipped = any('is there already' in l for l in log)
    if not skipped:
        took += d; guess += sec; pace = took / guess
    left = sum(j[2] for j in jobs[i + 1:]) * pace
    print(f'{i + 1:2}/{len(jobs)} {name:14} ' + ('kept' if skipped else f'{d:.0f} s') + f'   {(time.time() - t0) / 60:.0f} min so far, about {left / 60:.0f} to go', flush=True)
