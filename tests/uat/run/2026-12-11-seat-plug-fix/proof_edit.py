"""Proof under one sensor_parameters edit on the fixed copy: no invalid or null object."""
import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
doc = App.openDocument(os.environ['FIXED'])
prop, delta = os.environ['E'].split(':')
vs = doc.getObject('sensor_parameters'); old = getattr(vs, prop).Value
setattr(vs, prop, old + float(delta))
t = time.time(); doc.recompute(); dt = round(time.time() - t, 1)
after = facts(doc)
nulls = [n for n, f in after.items() if f['null'] and doc.getObject(n).TypeId.startswith('PartDesign::')
         and doc.getObject(n).TypeId not in ('PartDesign::Line', 'PartDesign::Plane', 'PartDesign::Point', 'PartDesign::CoordinateSystem')]
inval = [n for n, f in after.items() if not f['null'] and not f['valid']]
sp = doc.getObject('seat_plug')
print(f'EDIT {prop} {old:g} -> {old + float(delta):g} | recompute {dt} s | problems {problems(doc)} | null {nulls} | invalid shapes {inval} | seat_plug state {sp.State} valid {sp.Shape.isValid()} vol {sp.Shape.Volume:.4f} solids {len(sp.Shape.Solids)}')
