"""
@module mech_gearbox.mech_gearbox_selftest

Arc mdg (mdg-2): gearbox rows, the check, the body estimates and the sizing search, against the two published
YHorizon-JM gearboxes.
Run: PYTHONPATH=.:modules:polariApiServer python3 modules/mech_gearbox/mech_gearbox_selftest.py
"""
import importlib
import json
import math
import sys

CHECKS = []


def check(name, ok, extra=''):
    CHECKS.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + str(extra)) if extra and not ok else ''), flush=True)


from gears.custom import gear_strength as GS, tooth_profile as TP  # noqa: E402
from mech_gearbox.custom import gearbox as G  # noqa: E402
from mech_gearbox import mech_gearbox_seed as S  # noqa: E402
from mech_gearbox.custom.yhorizon_gear_profiles import JM1_STAGE_1, JM2_STAGE_1  # noqa: E402

near = lambda a, b, rel=1e-3: abs(a / b - 1) < rel  # noqa: E731

# rows
bad = []
for n, c, rows in S.MECH_GEARBOX_SEED_PAIRS:
    for r in rows:
        o = c(**{k: v for k, v in r.items() if not k.startswith('_')})
        bad += [(n, r['name'], k) for k in r if not k.startswith('_') and getattr(o, k) != r[k]]
check('every seed row constructs', not bad and {'MechanicalGearboxDefinition', 'MechanicalGearboxSpace', 'GearRatingBasis',
                                               'AnalysisDefinition'} <= {n for n, _c, _r in S.MECH_GEARBOX_SEED_PAIRS}, bad)
man = json.load(open('modules/mech_gearbox/polari-app.json'))
reg = json.load(open('modules/polari-modules.json'))['modules']
check('manifest and module register list it', set(man['classes']) == {c.__name__ for c in importlib.import_module(
    'mech_gearbox.mech_gearbox_basis').MECH_GEARBOX_CLASSES} and reg['mech_gearbox']['path'] == 'modules/mech_gearbox')
check('the analysis callables resolve', all(callable(getattr(importlib.import_module(a['callable_ref'].split(':')[0]),
                                                             a['callable_ref'].split(':')[1], None))
                                            for a in S.SEED_ANALYSES))
sp = S.SEED_GEARBOX_SPACES[0]
check('every range and rule of the space states why', set(json.loads(sp['ranges_json'])) | set(json.loads(
    sp['rules_json'])) <= set(json.loads(sp['basis_json'])))

# generated teeth against measured ones
g, _ = TP.generated(46, 0.5, 0.0, internal=True)
gr = {round(r, 2): t for r, t in g['r_t_mm']}
meas = dict(JM2_STAGE_1['ring']['r_t_mm'])
import numpy as np  # noqa: E402
rr, tt = zip(*g['r_t_mm'])
check('a generated unshifted ring matches the JM2 ring measured from its STEP within 0.005 mm', all(
    abs(float(np.interp(r, rr, tt)) - t) < 0.005 for r, t in meas.items() if rr[0] <= r <= rr[-1]))
g, _ = TP.generated(12, 0.5, 0.38)
rr, tt = zip(*g['r_t_mm'])
d = [float(np.interp(r, rr, tt)) / t for r, t in JM1_STAGE_1['sun']['r_t_mm'] if 2.75 <= r <= 3.35]
check('a generated shifted sun is 2 to 7 % thicker than the JM1 drawing (cut gears carry backlash)', all(
    1.02 < x < 1.07 for x in d), d)
check('pitch thickness of an unshifted gear is half the pitch', near(float(np.interp(5.0, *zip(*TP.generated(
    20, 0.5)[0]['r_t_mm']))), math.pi * 0.25, 5e-3))
check('an undercut gear is refused with the shift that clears it', 'profile_shift' in (TP.generated(14, 0.5)[1] or ''))
check('the least shift clears undercut', G.min_shift(17) == 0.0 or G.min_shift(17) <= 0.01)
check('... and the gear math accepts it', all(TP.generated(z, 1.0, G.min_shift(z))[0] for z in range(10, 18)))

# check
jm1 = json.loads(S.SEED_GEARBOXES[0]['stages_json'])
c = G.check(None, jm1, 0.401, 36.0)
check('JM1 at its rated torque: margin 4.07, as the drive unit card reports', c['status'] == 'ok'
      and c['min_bending_margin'] == 4.07)
bare = [{k: v for k, v in jm1[0].items() if k != 'tooth_profiles'}]
cg = G.check(None, bare, 0.401, 36.0)
check('the same stage on GENERATED teeth: margin within 10 %, efficiency within 0.002', near(
    cg['min_bending_margin'], c['min_bending_margin'], 0.10) and abs(cg['efficiency'] - c['efficiency']) < 0.002,
    (cg.get('min_bending_margin'), cg.get('efficiency'), cg.get('why')))
a, why = G.answer(None, jm1, 0.401, 36.0, min_margin=2.0)
check('the answer carries every field of the shape', why is None and all(f in a for f in G.FIELDS))
check('JM1 body estimate: ring fits its 58 mm case, a tenth of the 360 g unit or so', 40 < a['dims']['outer_d_mm'] < 58
      and 0.02 < a['masses']['total_kg'] < 0.15, (a['dims'], a['masses']))
jm2 = json.loads(S.SEED_GEARBOXES[1]['stages_json'])
a2, _ = G.answer(None, jm2, 0.35, 860.0)
check('JM2: ratio 240/7, two stages, later stage inertia divided by the first ratio squared', near(a2['ratio'], 240 / 7)
      and a2['inertia_at_input_kg_m2'] < G.body(jm2[1:], json.loads(sp['rules_json']), 7832.0)['inertia'])
check('a margin not met is said so', G.answer(None, jm1, 0.401, 36.0, min_margin=10.0)[0]['status'] == 'not-met')
check('missing load, gearbox, space are refused', not G.gearbox_check(None, 'gbx-yh-jm1')['ok']
      and not G.gearbox_check(None, 'gbx-none', torque_nm='1', speed_rad_s='1')['ok']
      and not G.gearbox_check(None, 'gbx-yh-jm1', torque_nm='1', speed_rad_s='1', space='mgs-none')['ok'])
check('a material with no fatigue limit cannot size a face', not G.size(None, 8, 0.4, 36.0, material='grb-lube-50cp')['ok'])

# pygears, the second implementation
from gears.custom import pygears_bridge as PB  # noqa: E402
if PB.load()[0] is None:
    check('pygears is usable here', False, PB.load()[1])
else:
    worst = 0.0
    for z, m, x in ((12, 0.5, 0.38), (36, 0.5, -0.38), (20, 1.0, 0.0), (15, 0.6, 0.13)):
        ours = TP.generated(z, m, x)[0]['r_t_mm']
        rr, tt = zip(*ours)
        worst = max(worst, max(abs(t - float(np.interp(r, rr, tt))) / m for r, t in PB.tooth_thickness(z, m, x)[0]
                               if rr[0] <= r <= rr[-1]))
    check('tooth thickness: our gear math and pygears agree within 0.03 of a module', worst < 0.03, worst)
    cc = a['stages'][0]['centre_cross_check']
    check('JM1 as drawn (+0.38 / -0.38 / +0.38): both centre distances are the standard 12 mm', cc['centres_agree']
          and near(cc['sun_planet_centre_mm'], 12.0, 1e-6), cc)
    off = G.cross_check(dict(jm1[0], planet_shift=0.0))
    check('a shift set that does not balance is caught: the two centre distances differ', not off['centres_agree'], off)
    check('every sized candidate keeps both centre distances equal', all(
        G.cross_check(dict(o, module_mm=1.0))['centres_agree'] for o in G.stage_options(json.loads(sp['ranges_json']))[::97]))

# sizing
r = G.size(None, 8.0, 0.401, 36.0, outer_d_mm=50.0, min_margin=2.0)
rows = r['rows']
check('sizing JM1\'s ratio and load: every candidate has a status', r['ok'] and r['n'] == len(rows) == sum(
    r['counts'].values()) and all(x['status'] in ('ok', 'sized', 'not-met', 'refused') for x in rows))
own = [x for x in rows if 'stages' in x and len(x['stages']) == 1 and (
    x['stages'][0]['sun_teeth'], x['stages'][0]['ring_teeth'], x['stages'][0]['module_mm'], x['stages'][0]['planets'])
    == (12, 84, 0.5, 3)]
check('the as-built tooth set is among them and passes', own and own[0]['status'] == 'ok', own)
ok = [x for x in rows if x['status'] == 'ok']
check('a checked candidate meets the margin, the ratio and the diameter', ok and all(
    x['min_bending_margin'] >= 2.0 - 1e-6 and abs(x['ratio_error']) <= 0.02 and x['outer_d_mm'] <= 50.0 for x in ok))
x = ok[0]
full = G.check(None, x['stages'], 0.401, 36.0)
unit = G.unit_stress(dict(x['stages'][0]))
st = x['stages'][0]
by_rule = GS.basis_row(None, G.MATERIAL)['bending_fatigue_limit_mpa'] * st['planets'] * st['sun_teeth'] \
    * st['module_mm'] ** 2 * st['face_width_mm'] / (unit[0] * 2000.0 * 0.401)
check('the face-width relation gives the full check\'s margin', near(by_rule, full['min_bending_margin'], 5e-3),
      (by_rule, full['min_bending_margin']))
check('no candidate that fits is beaten on diameter, length and mass by another marked best', not any(
    G._beats(q, p) for p in rows if p.get('pareto') for q in rows if q.get('pareto')))
tight = G.size(None, 8.0, 0.401, 36.0, outer_d_mm=20.0, min_margin=2.0)
check('an envelope nothing fits: all kept, none ok, each says why', tight['ok'] and not tight['counts'].get('ok')
      and all(x['why'] for x in tight['rows']))
two = G.gearbox_size(None, ratio=str(240 / 7), torque_nm='0.35', speed_rad_s='860', outer_d_mm='72',
                     min_bending_margin='2', limit='5')
check('JM2\'s ratio needs two stages; the list is cut to the limit and says how many are not listed', two['ok']
      and all(len(x['stages']) == 2 for x in two['rows']) and two['listed'] == 5
      and two['not_listed'] == two['n'] - 5 and json.dumps(two))

# mesh fit and the gear generator
fit = G.mesh_fit(dict(bare[0]))
check('JM1 redrawn from its counts: the ring must be shortened to clear the planet root, as the drawing\'s is',
      fit['status'] == 'ok' and fit['ring_shortened'] and abs(
          (21.0 - 0.5 * (fit['ring_addendum_coeff'] + 0.38)) - JM1_STAGE_1['ring']['tip_radius_mm']) < 0.03, fit.get('why'))
check('a checked candidate carries its ring addendum', all('ring_addendum_coeff' in st for x in ok for st in x['stages']))
check('an undercut planet is refused by name', G.mesh_fit(dict(sun_teeth=14, planet_teeth=16, ring_teeth=46, planets=3,
                                                              module_mm=0.5, sun_shift=0.19, planet_shift=-0.19,
                                                              ring_shift=0.19))['status'] == 'refused')
from mech_gearbox.custom import gear_generator as GG  # noqa: E402
g = GG.gear_generate(None, teeth='20', module_mm='1', bore_mm='5', text='yes')
dm = g['dimensions']['members']['gear']
check('one gear: the dimension table (20 teeth, module 1: pitch 20, tip 22, root 17.5, base 18.794 mm)', g['ok']
      and (dm['pitch_d_mm'], dm['tip_d_mm'], dm['root_d_mm']) == (20.0, 22.0, 17.5) and near(dm['base_d_mm'],
                                                                                             20 * math.cos(math.radians(20)), 1e-6))
check('span measurement over 3 teeth 7.6604 mm (the handbook value for 20 teeth, module 1, 20 deg)',
      dm['span_teeth'] == 3 and abs(dm['span_measurement_mm'] - 7.6604) < 1e-4, dm['span_measurement_mm'])
check('drawn: an SVG in millimetres and a DXF with one closed polyline and the bore circle', g['svg_text'].startswith(
    '<svg') and 'viewBox' in g['svg_text'] and g['dxf_text'].count('POLYLINE') == 1 and g['dxf_text'].count('CIRCLE') == 1
    and g['dxf_text'].rstrip().endswith('EOF'))
check('an undercut gear is refused with the fix', not GG.gear_generate(None, teeth='14', module_mm='0.5')['ok'])
pr = GG.gear_generate(None, teeth='20', module_mm='1', mate_teeth='31', mate_profile_shift='0.3', text='yes')
ms = pr['dimensions']['meshes']['pair']
inv = lambda v: math.tan(v) - v  # noqa: E731
aw = math.radians(ms['working_pressure_angle_deg'])
check('a shifted pair: working pressure angle solves inv(aw) = inv(a) + 2 tan(a) (x1 + x2) / (z1 + z2), centre distance '
      'follows', abs(inv(aw) - inv(math.radians(20)) - 2 * math.tan(math.radians(20)) * 0.3 / 51) < 1e-7
      and near(ms['centre_distance_mm'], 25.5 * math.cos(math.radians(20)) / math.cos(aw), 1e-6), ms)


def _clear(res):
    """least distance between the outlines of the first two drawn members, from the SVG paths"""
    import re
    ps = []
    for dpath in re.findall(r'<path d="([^"]+)" fill="#', res['svg_text'])[:2]:
        sub = [x for x in dpath.split('M')[1:] if ' A' not in x][0]
        ps.append(np.array([[float(v) for v in p.split()] for p in sub.replace(' Z', '').split(' L')]))
    a, b = ps
    return float(np.min(np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])))


check('the pair is drawn in mesh: the outlines touch (zero backlash) but no tooth sits on a tooth', _clear(pr) < 0.05
      and 1.2 < ms['contact_ratio'] < 2.0, (_clear(pr), ms['contact_ratio']))
ip = GG.gear_generate(None, teeth='36', module_mm='0.5', profile_shift='-0.38', mate_teeth='84',
                      mate_profile_shift='0.38', mate_internal='yes')
check('an internal pair: centre distance 12 mm, and the unchecked ring-tip gap is named', ip['ok'] and near(
    ip['dimensions']['meshes']['pair']['centre_distance_mm'], 12.0) and any('ring tips' in x for x in ip['gaps']))
ps = GG.planetary_generate(None, gearbox='gbx-yh-jm1', text='yes')
check('a gearbox row\'s stage drawn: ring, sun, three planets, both meshes at 12 mm, ratio 8', ps['ok']
      and ps['svg_text'].count('<path d="M') >= 5 and ps['dimensions']['ratio_ring_fixed'] == 8.0
      and all(near(v['centre_distance_mm'], 12.0) for v in ps['dimensions']['meshes'].values())
      and len(ps['shape_rows']) == 5)
check('a published stage cut to another rule is refused, saying so', not GG.planetary_generate(
    None, gearbox='gbx-yh-jm2', stage='2')['ok'])
check('tooth counts whose planet cannot exist are refused', not GG.planetary_generate(None, sun_teeth='12',
                                                                                      ring_teeth='85', module_mm='0.5')['ok'])
from mech_gearbox.mech_gearbox_page import SEED_MECH_GEARBOX_PAGE_DISPLAYS as PAGES  # noqa: E402
page = json.loads(PAGES[0]['definition'])
sols = {s_['name'] for s_ in S.SEED_SOLUTIONS}
forms = [i['componentProps']['inputs'] for r_ in page['rows'] for i in r_['items']
         if i['componentProps']['componentName'] == 'door-form']
params = {a_['name'].replace('mech-gearbox-', 'mech-gearbox-run-').replace('mech-gear-', 'mech-gear-run-')
          if not a_['name'].startswith('mech-gearbox-') else a_['name'].replace('mech-gearbox-', 'mech-gearbox-run-'):
          set(json.loads(a_['params_json'])) for a_ in S.SEED_ANALYSES}
check('the page: every form runs a seeded solution with inputs that solution takes', len(forms) == 5 and all(
    f_['action']['body_template']['solutionName'] in sols
    and set(f_['action']['body_template']['inputParams']) <= params[f_['action']['body_template']['solutionName']]
    for f_ in forms), [f_['action']['body_template']['solutionName'] for f_ in forms])
classes = set(man['classes'])
check('the page: every table reads a row class of this module', all(
    i['componentProps']['inputs'].get('className') in classes for r_ in page['rows'] for i in r_['items']
    if i['componentProps']['componentName'] == 'class-rows-table'),
    [i['componentProps']['inputs'].get('className') for r_ in page['rows'] for i in r_['items']
     if i['componentProps']['componentName'] == 'class-rows-table'])

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
