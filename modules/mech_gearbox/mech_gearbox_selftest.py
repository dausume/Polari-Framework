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
from mech_gearbox.custom.yhorizon_gear_profiles import JM1_STAGE_1, JM2_STAGE_1, JM2_STAGE_2  # noqa: E402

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

# tooth generators as rows
from gears.custom import rack_cut_tooth as RC  # noqa: E402
gens = {r_['name']: r_ for r_ in S.SEED_GEAR_TOOTH_GENERATORS}
check('tooth generators are rows: one default, every built one names functions that exist', sum(
    1 for r_ in gens.values() if r_['is_default']) == 1 and all(
        callable(G.call(r_[k])) for r_ in gens.values() if r_['status'] == 'built'
        for k in ('member_ref', 'profile_ref', 'fit_ref')))
check('a generator not built yet refuses by name', 'not-built' in GG.gear_generate(
    None, teeth='20', module_mm='1', tooth_generator='mgt-cycloidal').get('refusal', ''))
check('the default generator\'s refusal of an undercut gear lists the generator that draws it', 'mgt-involute-rack-cut' in [
    g_['name'] for g_ in GG.gear_generate(None, teeth='14', module_mm='0.5').get('tooth_generators', [])])
t17, t14 = RC.tooth(40, 1.0)[0], RC.tooth(14, 0.5)[0]
check('rack-cut: 40 teeth are not undercut, 14 are, and 14 lose under 0.01 mm of involute at module 0.5',
      not t17['undercut'] and t14['undercut'] and 0 < t14['involute_lost_mm'] < 0.01, t14['involute_lost_mm'])
clear = TP.generated(40, 1.0)[0]
rc40 = RC.generated(40, 1.0)[0]
check('rack-cut and the gear math object draw the same tooth where there is no undercut (40 teeth, within 0.01 module)',
      max(abs(a_[1] - b_[1]) for a_, b_ in zip(clear['r_t_mm'], rc40['r_t_mm']) if abs(a_[0] - b_[0]) < 1e-6) < 0.01)


def _thick(t_, r_):
    for (r0, h0), (r1, h1) in zip(t_['flank'], t_['flank'][1:]):
        if r0 <= r_ <= r1:
            return 2 * r_ * (h0 + (h1 - h0) * (r_ - r0) / (r1 - r0))


worst = 0.0
for prof_, z_, m_ in ((JM2_STAGE_1['sun'], 14, 0.5), (JM2_STAGE_1['planet'], 16, 0.5), (JM2_STAGE_2['sun'], 15, 0.6),
                      (JM2_STAGE_2['planet'], 45, 0.6)):
    t_ = RC.tooth(z_, m_)[0]
    worst = max([worst] + [abs(_thick(t_, r_) - th_) for r_, th_ in prof_['r_t_mm'] if r_ >= t_['form_radius']
                           and _thick(t_, r_) is not None])
check('rack-cut teeth equal the measured YHorizon-JM2 teeth on the involute (14, 15, 16, 45 teeth: within 0.004 mm)',
      worst < 0.004, worst)
check('the measured JM2 suns are undercut: thinner under the involute than at its start',
      JM2_STAGE_1['sun']['r_t_mm'][2][1] < JM2_STAGE_1['sun']['r_t_mm'][4][1])
PBm = PB.load()[0]
if PBm is not None:
    import sys as _sys
    it = _sys.modules['_polari_pygears.involute_tooth'].InvoluteTooth(
        m=0.5, num_teeth=14, shift=0.0, pressure_angle=math.radians(20), clearance=0.25, backlash=0.0, undercut=True)
    pts = [(math.hypot(a_, b_), abs(math.atan2(b_, a_))) for seg in it.points(num=40) for a_, b_ in seg]
    sharp = RC.tooth(14, 0.5, tip_round_coeff=0.0)[0]
    dev = max(abs(2 * r_ * a_ - _thick(sharp, r_)) for r_, a_ in pts if sharp['r_f'] + 0.02 < r_ < sharp['r_a'] - 1e-6
              and _thick(sharp, r_) is not None)
    check('rack-cut with a sharp cutter equals pygears\' undercut tooth (14 teeth, within 0.005 mm)', dev < 0.005, dev)
else:
    check('pygears not usable here: the undercut cross-check is skipped, said so', True)
j2 = [GG.planetary_generate(None, gearbox='gbx-yh-jm2', stage=str(i_), tooth_generator='mgt-involute-rack-cut', text='yes')
      for i_ in (1, 2)]
check('both JM2 stages are refused by the default generator and drawn by the rack-cut one', all(
    not GG.planetary_generate(None, gearbox='gbx-yh-jm2', stage=str(i_))['ok'] for i_ in (1, 2)) and all(
        j_['ok'] and j_['status'] == 'ok' for j_ in j2), [j_.get('refusal') for j_ in j2])
check('their contact ratios stay over 1.2 and the undercut costs under 0.1 of one',
      all(1.2 < m_['contact_ratio'] and m_['contact_ratio_lost_to_undercut'] < 0.1
          for j_ in j2 for m_ in j_['dimensions']['meshes'].values()))


def _rolled_clash(i_, ha_):
    """JM2 stage i_ rolled through one sun pitch with the carrier held: how many outline points of a planet lie
    inside the sun or outside the ring's opening, or of the sun inside the planet"""
    from gears.custom.planetary_geometry import _point_in
    st_ = bare2[i_]
    gen_ = G.tooth_generator(None, 'mgt-involute-rack-cut')[0]
    lay_ = G.mesh_fit(dict(st_, tooth_generator=gen_['name']))['layout']
    zs_, zp_, zr_, m_, p_ = st_['sun_teeth'], st_['planet_teeth'], st_['ring_teeth'], st_['module_mm'], lay_['planets'][0]
    bad = 0
    for k_ in range(24):
        roll = 360.0 / zs_ * k_ / 24
        s_ = GG.member(zs_, m_, 0, rotation_deg=roll, gen=gen_)[0]['outline']
        pl_ = GG.member(zp_, m_, 0, center=p_['center'], rotation_deg=p_['rotationDeg'] - roll * zs_ / zp_,
                        gen=gen_)[0]['outline']
        rg_ = GG.member(zr_, m_, 0, True, addendum_coeff=ha_, gen=gen_,
                        rotation_deg=lay_['ring']['rotationDeg'] - roll * zs_ / zr_)[0]['outline']
        near_s = [q for q in pl_ if math.hypot(*q) < m_ * (zs_ / 2 + 1.2)]
        near_r = [q for q in pl_ if math.hypot(*q) > m_ * (zr_ / 2 - 1.5)]
        bad += sum(1 for q in near_s if _point_in(s_, q) and _far(s_, q)) + sum(
            1 for q in near_r if not _point_in(rg_, q) and _far(rg_, q)) + sum(
            1 for q in s_ if math.hypot(q[0] - p_['center'][0], q[1] - p_['center'][1]) < m_ * (zp_ / 2 + 1.2)
            and _point_in(pl_, q) and _far(pl_, q))
    return bad


def _far(poly, q, tol=2e-3):
    """q is more than tol from the outline (touching flanks at zero backlash are not a clash)"""
    from gears.custom.planetary_geometry import _dist
    return _dist(poly, q) > tol


bare2 = [{k: v for k, v in st_.items() if k != 'tooth_profiles'} for st_ in json.loads(next(
    g_ for g_ in S.SEED_GEARBOXES if g_['name'] == 'gbx-yh-jm2')['stages_json'])]
clash = [_rolled_clash(i_, j2[i_]['dimensions']['ring_addendum_coeff']) for i_ in (0, 1)]
check('rolled through a tooth pitch, no JM2 tooth enters another by more than 2 micrometres (sun, planet, ring)',
      clash == [0, 0], clash)
full = [_rolled_clash(0, 1.0)]
check('with the ring at full height instead (as the JM2 drawing has it) the outlines do clash: the shortening is '
      'needed for these generated teeth', full[0] > 0, full)
cm = G.check(None, json.loads(next(g_ for g_ in S.SEED_GEARBOXES if g_['name'] == 'gbx-yh-jm2')['stages_json']), 0.2, 100.0)
cg = G.check(None, [dict(st_, tooth_generator='mgt-involute-rack-cut', ring_addendum_coeff=j_['dimensions'][
    'ring_addendum_coeff']) for st_, j_ in zip(bare2, j2)], 0.2, 100.0)
check('JM2 rated on rack-cut generated teeth: tooth margin within 15 % of the measured teeth\'s',
      cm['status'] == 'ok' and cg['status'] == 'ok' and abs(cg['min_bending_margin'] / cm['min_bending_margin'] - 1) < 0.15,
      (cm.get('min_bending_margin'), cg.get('min_bending_margin'), cg.get('why')))
sz = G.size(None, 8.0, 0.401, 100.0, outer_d_mm=50.0, min_margin=2.0, generator='mgt-involute-rack-cut')
check('sizing with the rack-cut generator: candidates carry it, suns take no shift, some pass in full', sz['ok'] and all(
    st_['tooth_generator'] == 'mgt-involute-rack-cut' and st_['sun_shift'] == 0.0 for r_ in sz['rows'] if 'stages' in r_
    for st_ in r_['stages']) and sz['counts'].get('ok', 0) > 0, sz.get('counts'))

_two = G.size(None, 305.0, 0.03, 400.0)
_three = G.size(None, 305.0, 0.03, 400.0, space='mgs-planetary-small-three-stage')
_ok3 = [r_ for r_ in _three.get('rows', []) if r_['status'] == 'ok']
check('a reduction past what two stages make: none in the two-stage space; the three-stage space makes it, every '
      'set of three with its first two stages alike',
      _two['ok'] and _two['n'] == 0 and bool(_ok3) and abs(_ok3[0]['ratio'] / 305.0 - 1) <= 0.02
      and all(len(r_['stages']) == 3 and [r_['stages'][0][k] for k in ('sun_teeth', 'planet_teeth', 'ring_teeth')]
              == [r_['stages'][1][k] for k in ('sun_teeth', 'planet_teeth', 'ring_teeth')] for r_ in _ok3),
      (_two.get('n'), _three.get('counts')))

from mech_gearbox.custom import slide_ring as SR  # noqa: E402
_sl = SR.layout(7.0, 6.0, 2.5, 3.0)
check('a sliding ring of 6 mm stroke: 2.5 in the case, half a millimetre free, 3.0 on the carrier; it covers the planets in both places', _sl['ok'] and _sl['free_mm'] == 0.5 and _sl['carrier_grip_mm'] == 3.0 and _sl['ring_long_mm'] == 13.5
      and _sl['ring_back_mm'][1] >= 7.0 and _sl['ring_forward_mm'][0] <= 0 and _sl['ring_back_mm'][0] <= _sl['carrier_teeth_mm'][0] and _sl['ring_forward_mm'][0] >= _sl['carrier_teeth_mm'][1], _sl)
_jam = SR.layout(7.0, 6.0, 4.0, 1.0)
check('held 4 deep in the case with the carrier 1 away it would be held by both: refused, it would jam', not _jam['ok'] and 'jam' in _jam['why'][0], _jam)
_drv = next(r for r in S.SEED_GEARBOXES if r['name'] == 'gbx-driver-switched-96')
_da, _dw = G.answer(None, json.loads(_drv['stages_json']), 0.0711, 565.0)
check('the screwdriver: 96 : 1, 6.5 N m from the four motors\' surest torque, every tooth with margin 5, no tooth undercut', _da['status'] == 'ok' and abs(_da['ratio'] - 96) < 1e-9 and 6.4 < _da['check']['output_torque_nm'] < 6.6 and _da['check']['min_bending_margin'] > 5, (_da['status'], _da['check'].get('output_torque_nm'), _dw))
_pk = {n: G.answer(None, json.loads(_drv['stages_json']), t, 565.0)[0]['check']['min_bending_margin'] for n, t in ((2, 0.109), (4, 0.219))}
check('at the highest torque of a short burst: two motors leave the teeth a margin of 3.4, four only 1.7', abs(_pk[2] - 3.4) < 0.1 and abs(_pk[4] - 1.7) < 0.1, _pk)
_m8 = json.loads(next(r for r in S.SEED_GEARBOXES if r['name'] == 'gbx-driver-switched-384')['stages_json'])
_a8 = {t: G.answer(None, _m8, t, 565.0)[0] for t in (0.092, 0.109)}
check('the M8 gear: 384 : 1, 33 N m sure from two motors, 39 at most with a tooth margin over 2; the added teeth are those of the stages before it', abs(_a8[0.092]['ratio'] - 384) < 1e-9 and 32 < _a8[0.092]['check']['output_torque_nm'] < 34 and 38 < _a8[0.109]['check']['output_torque_nm'] < 40
      and _a8[0.109]['check']['min_bending_margin'] > 2.2 and all(_m8[3][k] == _m8[2][k] for k in ('sun_teeth', 'planet_teeth', 'ring_teeth', 'module_mm')), (_a8[0.109]['status'], _a8[0.109]['check'].get('min_bending_margin')))
_rg = SR.dog_ring(39.0 * 0.75, 49.2, 2.5, 3.0, 2.5, 6, 4.0, 6.0)
check('the steel ring for its dogs: six pins of 4 press the aluminium case with under 15 MPa', _rg['pressed_on_case_mpa'] < 15 and abs(_rg['od_mm'] - 60.8) < 1e-9, _rg)
_dg = SR.dogs(7.4 * 0.75, 25.5, 8, 4.0, 2.0, 2.5)
check('its dogs carry what the case takes at the rotors\' strongest angle: 11 MPa pressed, 5 sheared', 10 < _dg['pressed_mpa'] < 12 and 5 < _dg['sheared_mpa'] < 6, _dg)

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
