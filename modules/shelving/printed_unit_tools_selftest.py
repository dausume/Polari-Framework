"""Selftest: the printed unit held to the two printers Dustin named (Prusa CORE One and Voron 0.2, 2026-12-30), through
mech.custom.fab_constraints and the printers' real seeded rows.  From modules/: python -m shelving.printed_unit_tools_selftest"""
import contextlib
import importlib
import io
import sys
import types

from shelving.custom import printed_unit as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


F = importlib.import_module('mech.custom.fab_constraints')
rows = {'ManufacturingCapability': {}, 'ManufacturingLimit': {}}
with contextlib.redirect_stdout(io.StringIO()):
    pairs = importlib.import_module('voron.voron_capability_seed').voron_capability_seed_pairs() + importlib.import_module('shopprofiles.shopprofiles_seed').shopprofiles_seed_pairs()
for name, cls, rs in pairs:
    if name in rows:
        rows[name].update({r['name']: types.SimpleNamespace(**r) for r in rs})
M = types.SimpleNamespace(objectTables=rows)
V, C = 'voron-0.2-fdm', 'novalabs-prusa-core-one-fdm'
# margins: 2 mm at each side of the bed (this selftest's choice); 5 mm of height on the Voron, whose usable height is 115 mm with one
# common hotend (seller's listing of the LDO V0.2R1 kit, matterhackers.com, read 2026-12-30)
MARGIN = {V: dict(x=4, y=4, z=5), C: dict(x=4, y=4, z=0)}
both = F.common(M, [V, C], 'pla', MARGIN)
check('THE TOOLS SET THE LIMITS: for %s and %s together a part has %s mm, a nozzle of %g mm; the CORE One alone would allow %s. What a tool does not state is named: %s'
      % (V, C, both['room_mm'], both['limits']['nozzle_diameter']['value'], F.common(M, [C], 'pla', MARGIN)['room_mm'], '; '.join(both['gaps'])),
      both['room_mm'] == (116.0, 116.0, 115.0) and both['limits']['nozzle_diameter']['value'] == 0.4 and F.common(M, [C], 'pla', MARGIN)['room_mm'] == (246.0, 216.0, 270.0)
      and both['gaps'] == ['%s states no material it can work' % V] and both['uncited'] == [], both)

rows['ManufacturingCapability']['odd'] = types.SimpleNamespace(name='odd')
L = lambda key, value, group='dimension', **k: rows['ManufacturingLimit'].__setitem__('odd:' + key, types.SimpleNamespace(**dict(dict(
    name='odd:' + key, capability_ref='odd', group=group, key=key, kind='value', value=value, unit='mm', basis='cited', source='selftest'), **k)))
L('build_x', 100.0), L('build_y', 400.0), L('min_wall', 1.2, 'scale')
part = F.common(M, [V, 'odd'], 'pla', dict(MARGIN, odd=dict(x=0, y=0, z=0)))
L('build_z', 300.0)
whole = F.common(M, [C, 'odd'], 'pla', dict(MARGIN, odd=dict(x=0, y=0, z=0)))
check('A TOOL WITHOUT A HEIGHT GIVES NO ENVELOPE (fits: %s, never yes); with one, a long narrow bed and the CORE One leave %s, turned a quarter; a wall limit only one states is '
      'kept and the other named' % (F.fits(part, (10, 10, 10)), whole['room_mm']),
      part['room_mm'] is None and F.fits(part, (10, 10, 10)) is None and whole['room_mm'] == (246.0, 100.0, 270.0) and F.fits(whole, (90, 240, 5)) is True
      and F.fits(whole, (110, 110, 5)) is False and whole['limits']['min_wall']['value'] == 1.2 and '%s does not state min_wall' % C in whole['gaps']
      and 'no ManufacturingCapability' in bad(lambda: F.common(M, ['none'], 'pla', {})) and 'margins' in bad(lambda: F.common(M, [V], 'pla', {})), (part, whole))

T = dict(strength=dict(ratio=1.25, worse='low'), size_error=dict(ratio=1.5, worse='high'))
a, b, c = dict(strength=40.0, size_error=.2), dict(strength=35.0, size_error=.25), dict(strength=20.0, size_error=.2)
e = [F.equivalent({'one': a, 'two': x}, T) for x in (b, c, dict(strength=35.0))]
check('SEVERAL WAYS TO MAKE ONE PART: within the stated ratios they are equivalent and the design counts on the WORST of them (%s); half the strength is not '
      '(%s); a figure not known leaves it open' % (e[0]['design_for'], e[1]['apart'][0]),
      [x['verdict'] for x in e] == ['equivalent', 'not equivalent', 'not known'] and e[0]['design_for'] == dict(strength=35.0, size_error=.25)
      and e[2]['design_for']['size_error'] is None and 'no tolerance' in bad(lambda: F.equivalent({'one': a, 'two': dict(b, mass=1)}, T)), e)

# the unit for both printers: two drawers, M6 screws. Planning figures from econ, 2026-12-30: 1.4 MPa along and 0.7 across the layers, the 10-year value of a
# power law through three breaking times (Molina 2018, CC BY: 723 h at 10 MPa, 53 h at 20, 1.1 h at 30; 30 C) halved, and halved again across.
# Not proven, and NOT a figure for the filaments Dustin has. No modulus after long load is held from an open source: the sag stays open.
# Shear between layers 0.34 MPa (from Caminero 2019, CC BY), M6 printed lying on its one flat 20.9 N steady (3.6 standing or tilted 45 degrees, which would not do), head 12 x 6.6 mm.
# Shear inside the layers 0.50 MPa is econ's fitted figure, not a tested one.
# use: Dustin 2026-12-30, "Give extra room to ensure longevity and to account for other situations"; the 0.75 is econ's choice, a knob.
PLAN = dict(along_mpa=1.4, across_mpa=0.7, shear_mpa=0.34, shear_in_mpa=0.50, screw_n=20.9, use=0.75, e_long_mpa=None, source='econ 2026-12-30, planning only, from Molina 2018 (CC BY)')
SMALL = dict(P.FIRST)
u = P.unit(**SMALL)
s, k, m = P.sizes(u), P.checks(u, P.sag_limit(u), PLAN), P.masses(u)
flat = P.against(P.unit(**dict(SMALL, side_print='lying', land_t=9)), both['room_mm'], 1.0, PLAN)
all_kg = u['columns'] * (sum(m.values()) + m['drawer'] * (u['drawers'] - 1))
check('ONE UNIT FOR BOTH PRINTERS: every part fits, %d drawers on %d layers, each of 82 x 69 x 44 mm inside, at most %.2f kg of steel each, %.0f x %.0f x %.0f mm and a %g mm foot, %.2f kg of PLA; '
      'nothing held speaks against it, the sag is open. With the sides printed lying and only 9 mm under the lowest groove the land is over in bending and in shear: %s' % (u['columns'] * u['drawers'], u['drawers'], P.loads(u)['contents_kg'], u['columns'] * s['width'], s['depth'], s['height'],
                                                                                                     u['foot'], all_kg, flat),
      P.against(u, both['room_mm'], 1.0, PLAN) == [] and all(F.fits(both, size) for _, size in P.parts(u).values()) and k['stands']['value'] > 1.5 and k['stands, all out']['value'] > 1.2 and u['columns'] * u['drawers'] >= 4
      and k['floor sag']['verdict'] == 'open' and [x.split(':')[0] for x in flat] == ['groove stress', 'groove shear'] and set(P.parts(u)) < set(P.PRINT_AS), P.against(u, both['room_mm'], 1.0, PLAN))
need = float(k['floor sag']['what'].split('must be ')[1].split(' MPa')[0])
quick = P.checks(u, P.sag_limit(u), dict(PLAN, e_long_mpa=2300.0))['floor sag']
check('A FULL FLOOR MAY SAG %.1f mm, the air to the drawer below; new, at the lowest modulus held (2300 MPa, Prusament), it sags %.2f; after long load the modulus must still be %.0f MPa, '
      'which nobody has measured: open' % (P.sag_limit(u), quick['value'], need), abs(P.sag_limit(u) - 0.6) < 1e-9 and quick['verdict'] == 'ok' and k['floor sag']['verdict'] == 'open' and 400 < need < 600, (need, quick))
solid4 = u['columns'] * (m['sides'] + m['top'] + m['front_sole'])
left = 1.0 - 1.2 / solid4                                       # econ 2026-12-30: sides, middle, tops and front soles sliced at 20 % fill come out about 1.2 kg lighter in all
short = P.unit(**dict(P.FIRST, foot=30, foot_lap=86, sole_at=(12, 50, 78)))        # as it was first drawn
light = {(n, f): P.tipping(q, 2, dict.fromkeys(parts, left))['margin'] for f, q in ((30, short), (40, u)) for n, parts in (('all four', ('sides', 'top', 'front_sole')), ('sides and tops', ('sides', 'top')), ('tops', ('top',)))}
check('A HOLLOW FILL AND THE FOOT: at 20 %% fill in sides, middle, tops and front soles, every full drawer out, it tips with a foot of 30 (%.2f; solid %.2f) and stands with 40 (%.2f; solid %.2f), but not the 2.5 times asked; strength of hollow parts is not known'
      % (light[('all four', 30)], P.tipping(short, 2)['margin'], light[('all four', 40)], P.tipping(u, 2)['margin']), light[('all four', 30)] < 1 and light[('sides and tops', 30)] < 1 < light[('tops', 30)] and 1.0 < light[('all four', 40)] < P.STANDS < P.tipping(u, 2)['margin']
      and P.tipping(u, 2, {}) == P.tipping(u, 2), light)
#: kg from the volumes of the solids, custom/freecad/printed_unit_parts.py, 2026-12-30: sides with middle(s), then the whole unit's tops, soles, backs, and one drawer
SOLIDS = {'two by two': (P.FIRST, dict(sides=0.741, top=0.386, front_sole=0.392, rear_sole=0.131, back=0.136, drawer=0.130)),
          'framed': (dict(P.FRAMED, foot=30), dict(sides=1.020, top=0.585, front_sole=0.578, rear_sole=0.107, back=0.205, drawer=0.130))}
off = {(n, k): P.masses(P.unit(**g))[k] * (1 if k == 'drawer' else g['columns']) / kg - 1.0 for n, (g, real) in SOLIDS.items() for k, kg in real.items()}
check('WEIGHTS AGREE WITH THE DRAWN SOLIDS, part by part, within 7 %%; the furthest %s %.1f %%' % (max(off, key=lambda k: abs(off[k]))[1], 100 * max(off.values(), key=abs)), max(abs(v) for v in off.values()) < 0.07, off)
mid_, kg_ = P.sizes(u)['depth'] / 2.0, {k: v * u['columns'] for k, v in m.items()}
same = [('sides', kg_['sides'], mid_), ('top', kg_['top'], mid_), ('front sole', kg_['front_sole'], (u['foot_lap'] - u['foot']) / 2.0), ('rear sole', kg_['rear_sole'], (mid_ * 2 + u['foot_lap']) / 2.0),
        ('back', kg_['back'], mid_ * 2 - u['back_rim'] - u['back_play'] / 2.0 - u['back_t'] / 2.0)]
cases = {o: P.tipping_with(u, same, o)['margin'] for o in ((1, 0), (2, 0), (1, 1), (2, 2))}
check('WHICH DRAWERS ARE OUT: tipping(u, 2) is EVERY drawer of the unit out, not one column: all four %.2f; two of one column, the other column shut, %.2f; one of each column %.2f; one alone %.2f'
      % (cases[(2, 2)], cases[(2, 0)], cases[(1, 1)], cases[(1, 0)]), abs(cases[(2, 2)] - P.tipping(u, 2)['margin']) < 1e-9 and abs(cases[(1, 1)] - P.tipping(u, 1)['margin']) < 1e-9 and cases[(2, 0)] > cases[(2, 2)], cases)
def boards(kg_m3):
    """econ's plywood body, 2026-12-30, 238 wide, the back behind the sides; its strips 197 g"""
    b = lambda name, x, y, z, back: (name, x * y * z * kg_m3 * 1e-9, back)
    return lambda q: [b('sides', 24, 114, 115, 57.5), b('middle', 18, 114, 115, 57.5), b('top', 238, 115, 12, 57.5), b('base', 238, 115 + q['foot'], 12, (115 - q['foot']) / 2.0), b('back', 238, 114, 6, 118), ('strips', 0.197, 57.5)]


def foot_for(given, w, body=None, want=P.STANDS, step=5, front=None):
    return P.solve_foot(given, w, want, 116, step, P.sag_limit(P.unit(**given)), PLAN, body, front)


one, frame, ply = foot_for(P.FIRST, P.FIRST_SCREW), foot_for(P.FRAMED, P.FRAMED_SCREW, step=1, front=P.FRAMED_FRONT), {r: foot_for(P.FIRST, P.FIRST_SCREW, boards(r)) for r in (500, 600, 700)}
check('THE FOOT IS SOLVED FOR EACH SOLUTION, to stand 2.5 times over with every full drawer out, in steps of 5 (framed: 1): two by two %d mm (%.2f), framed shelf with its front plates %d (%.2f; as drawn: %.2f), plywood of 500, 600, 700 kg/m3 %s'
      % (one['foot'], one['margin'], frame['foot'], frame['margin'], P.tipping(P.unit(**P.FRAMED), 2, front=P.FRAMED_FRONT)['margin'], ', '.join('%d (%.2f)' % (q['foot'], q['margin']) for q in ply.values())),
      one['foot'] == P.FIRST['foot'] and one['sole_at'] == P.FIRST['sole_at'] and one['sole_screws'] == P.FIRST_SCREW['sole_screws'] and frame['foot'] == P.FRAMED['foot'] and P.STANDS == 2.5 and ply[500]['foot'] >= ply[700]['foot'] >= one['foot']
      and P.solve_foot(P.FIRST, P.FIRST_SCREW, P.STANDS, 116, 1, 0.6, PLAN)['foot'] == 37 and foot_for(P.FIRST, P.FIRST_SCREW, want=1000.0) is None and P.tipping(P.unit(**dict(P.FRAMED, foot=30)), 2, front=P.FRAMED_FRONT)['margin'] < P.STANDS, (one, frame, ply))
old = P.unit(**P.FRAMED)
oc, os_ = P.checks(old, P.sag_limit(old), PLAN), P.sizes(old)
check('THE FRAMED SHELF, three by two with framed fronts, %.0f x %.0f x %.0f mm: every part of its body fits both printers, nothing held speaks against it, it stands with every drawer out (x %.1f)'
      % (3 * os_['width'], os_['depth'], os_['height'], oc['stands, all out']['value']), P.against(old, both['room_mm'], 1.0, PLAN) == [] and old['columns'] * old['drawers'] == 6 and old['stop'] == 'fixed'
      and F.fits(both, (os_['drawer_l'] + P.FRONT['rail_out'], os_['box_w'] + 10, os_['box_h'])) and F.fits(both, (os_['depth'] + P.FRONT['top_over'], os_['width'], old['top_t'])), P.against(old, both['room_mm'], 1.0, PLAN))
H = importlib.import_module('maker_kits.custom.handles')
pulls = {}
for style, f in P.FRONTS.items():
    h = H.handle(style, 'grip', float(f['bar_h']), float(f['clear'] + f['bar_t']), float(f['clear']), float(f['bar_long']), f['clear'] / 2.0, 'shape')
    pulls[style] = (h['out_mm'], H.who(h, 2.4))
check('TWO HANDLES FOR ONE FRONT: the full bar stands %g mm out of its plate and suits people without pinching; the slim one stands %g mm out and is NOT shown to (%s)'
      % (pulls['full bar'][0], pulls['slim bar'][0], pulls['slim bar'][1]['people']['why'][0]), pulls['full bar'][1]['accessible'] and not pulls['slim bar'][1]['accessible']
      and pulls['slim bar'][0] < pulls['full bar'][0] and all(F.fits(both, (f['plate_w'], f['plate_h'], f['plate_t'] + f['clear'] + f['bar_t'])) for f in P.FRONTS.values()), pulls)
was = dict(P.FIRST_SCREW, sole_screws=P.FIRST_SCREW['sole_screws'][:3] + [[-93, 'rear']])
old_way = P.slots_clear(P.unit(**dict(P.FRAMED, foot_lap=86, sole_at=(12, 50, 78))), was, 0.7)
check('EVERY SCREW HAS ITS PLASTIC in both units, 0.7 mm or more; the framed shelf as it was first drawn had not: %s' % '; '.join(old_way), P.slots_clear(u, P.FIRST_SCREW, 0.7) == [] and P.slots_clear(old, P.FRAMED_SCREW, 0.7) == []
      and any('channel' in x for x in old_way), (P.slots_clear(u, P.FIRST_SCREW, 0.7), P.slots_clear(old, P.FRAMED_SCREW, 0.7), old_way))
# for a moment, margin 2 and the 0.75 of the plan: 14.5 MPa between layers (Caminero 2019, by econ), 35 MPa across them and 39 along (Bambu PLA Basic, the lowest held)
SHORT = dict(shear_mpa=0.375 * 14.5, bend_mpa=0.375 * 39.0, plate_mpa=0.375 * 39.0, post_mpa=0.375 * 35.0)
least = {}
for style, f in P.FRONTS.items():
    one = P.front_pull(f, os_['box_w'], 1.0)
    least[style] = min(SHORT[k] / one[k] for k in SHORT)
check('THE THIN WEB BEHIND THE HANDLE (%.1f mm) HOLDS A HAND: it may be pulled with %.0f N by the full bar and %.0f by the slim one, for a moment, with margin; the drawer asks 13.8'
      % (P.front_pull(P.FRONT, 87.2, 1.0)['web_mm'], least['full bar'], least['slim bar']), least['full bar'] > 150 and least['slim bar'] > 80, least)
for name, (n, size) in P.parts(u).items():
    print('  %d x %-7s %.0f x %.0f x %.0f mm' % (n, name, *size))
for name, v in k.items():
    print('  %-20s %-11s %s' % (name, v['verdict'], v['what'] if v['value'] is None else '%.3g %s%s' % (v['value'], v['unit'], ' (%.0f %% of the plan)' % (100 * v['of_plan']) if 'of_plan' in v else '')))
L_ = P.loads(u)
print('  open drawer: front %.0f N, tail %.0f N' % (L_['front_n'], L_['rear_n']))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
