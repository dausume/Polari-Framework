"""
@module shelving.custom.freecad.cradle_solids

TWO CRADLES as solids, run by FreeCAD's python in the CAD container: cradle_solids.py turning <folder> | rail <folder> <arm folder>.

turning  turning_cradle, from <folder>/turning.json (cradle: its answer, order). x along the axis, y to the back, z up from the board under it; the axis at x, y = 0. Layers for the laser too, as DXF.
rail     arm_brackets.rail_cradle, from <folder>/rail.json; arm's own frame (x along joint 1's axis, which is the rail). Held against the whole arm: joint 1 leaning 0 to 110 degrees to its working side, the forearm within 50 of the
         upright, with the rails and the beam behind them as one box beside the arm, on the side away from the work.
"""
import json
import math
import sys

import FreeCAD  # noqa: F401 - before Part, or it crashes
import Part
from arm_bracket_solids import V, box, cyl

X = (1, 0, 0)


def one(s):
    return s.isValid() and len(s.Solids) == 1


def dxf(path, outlines, circles):
    """R12, 1 unit = 1 mm: closed outlines [(y, z)] and circles (y, z, r), one part a file"""
    out = ['0', 'SECTION', '2', 'ENTITIES']
    for q in outlines:
        out += ['0', 'POLYLINE', '8', 'CUT_OUTER', '66', '1', '70', '1']
        for y, z in q:
            out += ['0', 'VERTEX', '8', 'CUT_OUTER', '10', '%.4f' % y, '20', '%.4f' % z]
        out += ['0', 'SEQEND', '8', 'CUT_OUTER']
    for y, z, r in circles:
        out += ['0', 'CIRCLE', '8', 'CUT_INNER', '10', '%.4f' % y, '20', '%.4f' % z, '40', '%.4f' % r]
    open(path, 'w').write('\n'.join(out + ['0', 'ENDSEC', '0', 'EOF']) + '\n')


def face(points, x0, x1):
    return Part.Face(Part.makePolygon([V(x0, y, z) for y, z in points] + [V(x0, *points[0])])).extrude(V(x1 - x0, 0, 0))


def turning(folder):
    d = json.load(open(folder + '/turning.json'))
    c, o = d['cradle'], d['order']
    h, t, half = c['axis_over_table_mm'], c['board']['thick_mm'], o['across_mm'] / 2.0
    a, b, w = half + 6.0, half + o['gap_mm'], o['board_mm'] / 2.0                # side plate 6, then a ring of 6 and felt of 4, then the upright
    r, rj = o['pin_r_mm'], o['trunnion_mm'] / 2.0
    p = {}
    up = [(-w - 30, 0), (w + 30, 0), (w, 60), (w, h), (rj + 0.2, h)] + [((rj + 0.2) * math.cos(math.radians(-k * 10)), h + (rj + 0.2) * math.sin(math.radians(-k * 10))) for k in range(1, 18)] + [(-rj - 0.2, h), (-w, h), (-w, 60)]
    cap = [(-w, h + 0.3), (-rj - 0.2, h + 0.3)] + [((rj + 0.2) * math.cos(math.radians(180 - k * 10)), h + 0.3 + (rj + 0.2) * math.sin(math.radians(180 - k * 10))) for k in range(1, 18)] + [(rj + 0.2, h + 0.3), (w, h + 0.3), (w, h + 45), (-w, h + 45)]
    pin = (0.0, h - r)
    for n, s in (('left', -1), ('right', 1)):
        x0, x1 = sorted((s * b, s * (b + t)))
        u, k = face(up, x0, x1).cut(cyl(o['pin_mm'] / 2.0 + 0.1, t + 2, (x0 - 1, *pin), X)), face(cap, x0, x1)
        for y in (-42.0, 42.0):                                       # the cap's two M6, from above into nuts let into the upright
            k, u = k.cut(cyl(3.3, 60, (s * (b + t / 2.0), y, h), (0, 0, 1))), u.cut(cyl(3.3, 60, (s * (b + t / 2.0), y, h - 40), (0, 0, 1)))
        y0, y1 = min(q[0] for q in o['screws_mm']) - 7.0, max(q[0] for q in o['screws_mm']) + 7.0
        x2, x3 = sorted((s * half, s * a))
        plate = box(((x2, x3), (y0, y1), (h - 75.0, h + 75.0)))
        for y in ((y0 + 14, -72.0), (72.0, y1 - 12)):                # windows, clear of the pin's holes, the felt and the screws
            plate = plate.cut(box(((x2 - 1, x3 + 1), y, (h - 35.0, h + 35.0)))) if y[1] - y[0] > 6 else plate
        for y, z in o['screws_mm']:
            plate = plate.cut(cyl(1.7, 20, (x2 - 5, y, h + z), X))
        for g in (0, 90, 180, 270):
            plate = plate.cut(cyl(o['pin_mm'] / 2.0 + 0.1, 20, (x2 - 5, r * math.sin(math.radians(g)), h - r * math.cos(math.radians(g))), X))
        x4, x5 = sorted((s * a, s * (b + t + 1.0)))
        hub = cyl(rj, x5 - x4, (x4, 0, h), X)
        for g in range(4):                                            # four M5 hold the hub on its plate
            y, z = 12.0 * math.cos(math.radians(45 + 90 * g)), h + 12.0 * math.sin(math.radians(45 + 90 * g))
            hub, plate = hub.cut(cyl(2.1, 60, (x4 - 1, y, z), X)), plate.cut(cyl(2.75, 20, (x2 - 5, y, z), X))
        p.update({n + '_upright': u, n + '_cap': k, n + '_side_plate': plate, n + '_hub': hub})
    x4 = -b
    ring = cyl(48.0, 6.0, (-a - 6.0, 0, h), X).cut(cyl(32.0, 8.0, (-a - 7.0, 0, h), X))      # carries the felt, on the left plate only
    p['left_ring'] = ring
    outer = b + t
    p['board'] = box(((-outer, outer), (-o['swing_mm'], o['swing_mm']), (-18.0, 0.0)))
    names = sorted(p)
    clash = {'%s/%s' % (i, j): round(p[i].common(p[j]).Volume, 2) for k, i in enumerate(names) for j in names[k + 1:]}
    # the machine: the frame's box about the axis with feet, turned all round, against what stands still
    ax = c['axis']
    fr = box(((-half, half), (-115.0 - ax['back_mm'], 115.0 - ax['back_mm']), (h - 124.0 - ax['up_mm'] - 40.0, h + 124.0 - ax['up_mm'])))
    turns = Part.makeCompound([fr] + [p[n] for n in names if 'side_plate' in n or n == 'left_ring'])
    still = Part.makeCompound([p[n] for n in names if 'upright' in n or 'cap' in n or n == 'board'])
    least = (1e9, 0)
    for g in range(0, 360, 5):
        q = turns.copy()
        q.rotate(V(0, 0, h), V(1, 0, 0), float(g))
        least = min(least, (round(q.distToShape(still)[0], 2), g))
    for n, s in p.items():
        s.exportStep('%s/turning_%s.step' % (folder, n))
    dxf(folder + '/upright_6mm_cut_6.dxf', [up], [(pin[0], pin[1], o['pin_mm'] / 2.0 + 0.1)])
    dxf(folder + '/cap_6mm_cut_6.dxf', [cap], [])
    wood = ('upright', 'cap', 'board')
    out = dict(ok={n: one(s) for n, s in p.items()}, clash_mm3={k: v for k, v in clash.items() if v > 0.01}, kg={n: round(s.Volume * (680e-9 if any(w_ in n for w_ in wood) or n == 'left_ring' else 2680e-9), 3) for n, s in p.items()}, least_air=least, felt_mm=round(o['gap_mm'] - 12.0, 2))
    json.dump(out, open(folder + '/checks_turning.json', 'w'), indent=1)
    print(json.dumps(out))


def rail(folder, arm_folder):
    import upper_arm_solids as U
    d, a = json.load(open(folder + '/rail.json')), json.load(open(arm_folder + '/sizes.json'))
    q, o = d['cradle'], d['order']
    th, i, ch, hi, lo = q['plate_mm'], q['inside_mm'], o['cheek_mm'], o['high_mm'] / 2.0, o['long_mm']
    back, ax = 118.0, 30.0                                            # the front of joint 1's plate; its axis lies at z 30. The saddle lies toward -z, away from the work
    at = lambda y, z: (y, ax + z)
    p = {}
    bp = box(((back - th, back), (-i - ch, i + ch), (ax - hi, ax + hi))).cut(cyl(o['hole_mm'] / 2.0, 40, (back - 20, 0, ax), X))
    for g in range(4):
        y, z = at(o['rods_mm'] / 2.0 * math.cos(math.radians(45 + 90 * g)), o['rods_mm'] / 2.0 * math.sin(math.radians(45 + 90 * g)))
        bp = bp.cut(cyl(o['rod_mm'] / 2.0, 40, (back - 20, y, z), X))
    for n, s in (('low', -1), ('high', 1)):
        y0, y1 = sorted((s * i, s * (i + ch)))
        c = Part.Face(Part.makePolygon([V(x, y0, z) for x, z in ((back, ax - hi), (back + lo, ax - hi), (back + lo, ax - hi + 50), (back + 60, ax + hi), (back, ax + hi), (back, ax - hi))])).extrude(V(0, y1 - y0, 0))
        for z in (-hi + o['edge_mm'], hi - o['edge_mm']):
            bp, c = bp.cut(cyl(2.75, 40, (back - 20, s * (i + ch / 2.0), ax + z), X)), c.cut(cyl(2.1, 20, (back, s * (i + ch / 2.0), ax + z), X))
        p['cheek_' + n] = c
    sad = box(((back, back + lo), (-o['rails_mm'] / 2.0 - 20.0, o['rails_mm'] / 2.0 + 20.0), (ax - hi - o['saddle_mm'], ax - hi)))
    for s in (-1, 1):
        for x in (20.0, 80.0, 150.0, 210.0):
            sad, p['cheek_' + ('low' if s < 0 else 'high')] = sad.cut(cyl(2.75, 20, (back + x, s * (i + ch / 2.0), ax - hi - 12), (0, 0, 1))), p['cheek_' + ('low' if s < 0 else 'high')].cut(cyl(2.1, 18, (back + x, s * (i + ch / 2.0), ax - hi), (0, 0, 1)))
    sad = sad.cut(box(((back + 35, back + lo - 35), (-40.0, 40.0), (ax - hi - 20, ax - hi + 1))))
    p.update(base_plate=bp, saddle=sad)
    for n, s in p.items():
        s.exportStep('%s/rail_%s.step' % (folder, n))
    names = sorted(p)
    clash = {'%s/%s' % (m, n): round(p[m].common(p[n]).Volume, 2) for k, m in enumerate(names) for n in names[k + 1:]}
    unit = cyl(58.5, 255.0, (back, 0, ax), X).fuse(cyl(41.0, 37.5, (80.5, 0, ax), X))
    cradle = Part.makeCompound(list(p.values()))
    beam = box(((-700.0, 900.0), (-125.0, 125.0), (ax - hi - o['saddle_mm'] - 120.0, ax - hi - o['saddle_mm'])))
    still = {'cradle and joint 1 drive': Part.makeCompound([cradle, unit]), 'rails and beam': beam}
    ring, foot = __import__('arm_bracket_solids').shoulder_two(a['shoulder'], a['two'])
    upper = Part.makeCompound(list(U.parts(a).values()) + [ring, foot, cyl(58.5, 193.0, (0, 0, 37), (0, 0, 1)), cyl(58.5, 138.0, (-190.0, U.EY, U.EZ), X)])
    fo = a['forearm_order']
    fore = Part.makeCompound([U.bar((U.EY, U.EZ), fo['six_mm'], 22.0, -18.0, 31.0), U.bar(fo['six_mm'], fo['wrist_mm'], 22.0, -30.0, 31.0), cyl(58.5, 129.0, (-110, *fo['six_mm']), X)])
    least = {}
    for lean in range(0, 111, 10):
        for f in range(-50, 51, 25):
            bend = lean - f
            if not 0 <= bend <= 140:
                continue
            e = fore.copy()
            e.rotate(V(0, U.EY, U.EZ), V(1, 0, 0), float(bend))
            for n, s in (('upper arm', upper), ('forearm', e)):
                m = s.copy()
                m.rotate(V(0, 0, ax), V(1, 0, 0), float(-lean))
                for k, w in still.items():
                    g = round(m.distToShape(w)[0], 1)
                    if g < least.get(n + ' / ' + k, (1e9,))[0]:
                        least[n + ' / ' + k] = (g, 'lean %d, forearm %d' % (lean, f))
    out = dict(ok={n: one(s) for n, s in p.items()}, clash_mm3={k: v for k, v in clash.items() if v > 0.01}, in_drive_mm3=round(cradle.common(unit).Volume, 2), kg={n: round(s.Volume * 2680e-9, 3) for n, s in p.items()}, least_air=least)
    json.dump(out, open(folder + '/checks_rail.json', 'w'), indent=1)
    print(json.dumps(out))


if __name__ == '__main__':
    turning(sys.argv[2]) if sys.argv[1] == 'turning' else rail(sys.argv[2], sys.argv[3])
