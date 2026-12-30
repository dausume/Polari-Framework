"""
@module shelving.custom.freecad.printed_unit_steps

Moves the solids of a printed unit along the ways of its build plan (shelving.custom.printed_unit_build) and looks for collisions. Runs INSIDE FreeCAD's python:

    python printed_unit_steps.py sizes.json steps.json out.json          (printed_unit_parts.py beside it)

A placed part must reach its place without touching what is already there, and a driver must find a free cylinder outside each screw. The fixture is not here.
"""
import json
import sys

import FreeCAD as App
import Part

import printed_unit_parts as PP

V = App.Vector


def main(sizes, plan, out):
    with open(sizes) as f:
        given = json.load(f)
    with open(plan) as f:
        job = json.load(f)
    parts, _, _ = PP.build(given['unit'], given['screw'])
    there, bad, done = [], {}, 0
    for q in job['steps']:
        way = V(*q['way']) if q.get('way') else None
        if q['kind'] == 'place':
            s = parts[q['part']]
            worst = 0.0
            whole = q['travel_mm'] + q.get('short_mm', 0.0)
            for k in range(25):
                p = s.copy()
                p.translate(way * (-whole * (1 - k / 24.0)))
                box = p.BoundBox
                worst = max([worst] + [p.common(parts[n]).Volume for n in there if box.intersect(parts[n].BoundBox)])
            if worst > 1e-3:
                bad[q['name']] = '%.1f mm3 of it runs into what is there' % worst
            there.append(q['part'])
        elif q['kind'] == 'drive':
            at = V(*q['at']) - way * job['driver']['long']
            tool = Part.makeCylinder(job['driver']['socket_d'] / 2.0, job['driver']['long'] - given['unit']['head_h'], at, way)     # up to the plate's face
            hit = [n for n in there if tool.common(parts[n]).Volume > 1e-3]
            if q['holds'] not in there or hit:
                bad[q['name']] = 'no room for the driver: %s' % ', '.join(hit) if hit else 'there is nothing to screw yet'
        elif q['kind'] == 'nut':
            s = parts[q['into']]
            proud = (given['screw'].get('crush') or (0,))[0]             # the rib gives way to the nut: its height is left out here
            half = given['screw']['slot_h'] / 2.0
            low = q['at'][2] < given['unit']['sole_t'] + 50.0            # the rib is on the wall away from the screw's head
            n = Part.makeBox(10.0, 10.0, 2 * half - proud - 0.02, V(q['at'][0] - 5.0, q['at'][1] - 5.0, q['at'][2] - half + (0.01 if low else proud + 0.01)))
            free = max(_moved(n, way * (-q['travel_mm'] * k / 10.0)).common(s).Volume for k in range(11))
            if free > 1e-3:
                bad[q['name']] = '%.1f mm3 of the nut runs into the upright' % free
        done += 1
    rep = dict(steps=done, bad=bad, placed=len(there), parts=len(parts), left_out=sorted(set(parts) - set(there)))
    with open(out, 'w') as f:
        json.dump(rep, f, indent=1)
    print(json.dumps(rep)[:3000])
    return 1 if bad or rep['left_out'] else 0


def _moved(s, v):
    s = s.copy()
    s.translate(v)
    return s


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))
