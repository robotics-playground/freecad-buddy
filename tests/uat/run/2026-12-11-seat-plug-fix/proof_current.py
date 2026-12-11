"""Proof at current values: fixed copy vs original copy, then one full recompute and a drift check."""
import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
OUT = '/repo/tests/uat/run/2026-12-11-seat-plug-fix/'
orig = json.load(open(OUT + 'probe/saved_facts.json'))
doc = App.openDocument(os.environ['FIXED'])
loaded = facts(doc)
print('OBJECTS compared', len(orig), len(loaded))
print('FIXED_VS_ORIG', json.dumps(diff(orig, loaded), indent=1))
for o in doc.Objects: o.touch()
t = time.time(); doc.recompute(); print('full recompute s', round(time.time() - t, 1))
after = facts(doc)
print('PROBLEMS', problems(doc))
print('INVALID_SHAPES', [n for n, f in after.items() if not f['null'] and not f['valid']])
print('DRIFT_AFTER_RECOMPUTE', json.dumps(diff(loaded, after), indent=1))
print('RECOMPUTED_VS_ORIG', json.dumps(diff(orig, after), indent=1))
json.dump({'loaded': loaded, 'after': after}, open(OUT + 'proof_current_facts.json', 'w'))
for n in ('outer_channel_pattern', 'clip_undercut', 'merge_slot', 'merge_slot_pattern', 'seat_plug', 'merger_head', 'sensor_option2'):
    a, b = orig[n], after[n]
    print(f'ROW {n} | {a["vol"]:.6f} | {b["vol"]:.6f} | {rel(a["vol"], b["vol"]):.1e} | {a["solids"]} | {b["solids"]} | {b["valid"]}')
