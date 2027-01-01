"""
@module jig_generation.jig_generation_selftest

arc jgn: the seeded rows are well formed; migration step 1 holds (rows == mech.custom.assembly_jigs, hashes equal);
coverage names every missing hand / machine route; the fold-clamp-leaf generator gives a stable hash, its hand and
machine demands from the origami fold model, and (when FreeCAD is present) four valid single solids whose volumes
match the hand calculation. Also runs the fold-jig solution through the solution graph with blank params.

Run: PYTHONPATH=.:modules python3 -m jig_generation.jig_generation_selftest
"""
import json
import math
import sys
from types import SimpleNamespace

from jig_generation.custom.fold_jig import fold_clamp_leaf
from jig_generation.custom.jig_checks import coverage, knob_parity, knob_set, registry
from jig_generation.jig_generation_seed import (FOLD_LEAF, JIG_GENERATION_SEED_PAIRS, SEED_JGN_ANALYSES,
                                                SEED_JGN_SOLUTIONS, tables)
from jig_generation.objects.jig._shared import BUILD_STATUSES, STAGES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


T = tables()
print('== seed rows ==')
check('names unique per class', all(len(r) == len({x['name'] for x in r}) for _, _, r in JIG_GENERATION_SEED_PAIRS))
# boot convergence: code-owned strategy fields follow the code on an existing DB; editable fields never do
from jig_generation.jig_generation_seed import STRATEGY_CONVERGE  # noqa: E402
_bp = {c: r for c, _, r in JIG_GENERATION_SEED_PAIRS}
check('boot strategy rows carry _converge', all(r.get('_converge') == STRATEGY_CONVERGE for r in _bp['JigStrategy']))
_code = ('JigStrategy', 'AnalysisDefinition', 'SolutionDefinition')          # an analysis's callable and inputs are code: an old database must follow them
check('only strategies and the analyses themselves converge, never a row people edit', all('_converge' not in r for c, rows in _bp.items() if c not in _code for r in rows) and all(r.get('_converge') for c in _code[1:] for r in _bp[c]))
check('tables() rows stay plain', all('_converge' not in r for rows in tables().values() for r in rows))
check('converged fields exist on every strategy row', all(k in r for r in _bp['JigStrategy'] for k in STRATEGY_CONVERGE))
check('editable fields not converged', not set(STRATEGY_CONVERGE) & {'knob_set_ref', 'notes', 'default_enabled', 'registry_json'})
_sup = next(r for r in _bp['JigStrategy'] if r['name'] == 'jig:support-sawhorse')
_stale = dict(_sup, generator='', build_status='not-built', notes='edited by a person')
_chg = [k for k in _sup['_converge'] if str(_stale.get(k)) != str(_sup[k])]
check('stale support row converges generator + status, keeps notes',
      _chg == ['generator', 'build_status'] and _stale['notes'] == 'edited by a person')
fams = {f['name'] for f in T['JigFamily']}
check('families have known stages', all(f['stage'] in STAGES for f in T['JigFamily']))
check('strategies point at families, known build status, a basis', all(s['family_ref'] in fams and s['build_status']
                                                                         in BUILD_STATUSES and s['basis'] for s in T['JigStrategy']))
ks = {k['name'] for k in T['JigKnobSet']}
check('knob-set refs resolve', all(not s['knob_set_ref'] or s['knob_set_ref'] in ks for s in T['JigStrategy']))
check('a built / designed strategy names its generator', all(s['generator'] for s in T['JigStrategy']
                                                              if s['build_status'] in ('built', 'designed')))
check('one solution per analysis', len(SEED_JGN_ANALYSES) == len(SEED_JGN_SOLUTIONS) == 26)

print('== migration step 1: rows equal mech.custom.assembly_jigs ==')
from mech.custom import assembly_jigs as aj
p = knob_parity()
check('JIG / FENCE / PIN / SADDLE / PEG rows equal the code, and their design hashes too', all(
    r['equal'] and r['hash_equal'] for r in p['knob_sets']), p['knob_sets'])
check('REGISTRY rebuilt from the rows equals the code, in order', p['registry_equal'])
check('registry(stage=fasten) is the code\'s fasten list in order', [e['id'] for e in registry(None, 'fasten')]
      == [e['id'] for e in aj.REGISTRY if e['stage'] == 'fasten'])
check('a missing knob set falls back to the code dict', knob_set(None, 'NOPE', aj.VERSION, fallback={'a': 1}) ==
      ({'a': 1}, 'code fallback'))
live = SimpleNamespace(objectTables={'JigKnobSet': {'x': SimpleNamespace(name='knobs:JIG@x', set_name='JIG', version=aj.VERSION,
                                                                         knobs_json=json.dumps(dict(aj.JIG, clearance_mm=0.4)))}})
p2 = knob_parity(live)
check('an edited live knob row is detected (not equal, hash differs)', not next(r for r in p2['knob_sets'] if r['set'] == 'JIG')['hash_equal'])

print('== coverage (D-plw-12) ==')
c = coverage()
check('every family listed', len(c['families']) == len(T['JigFamily']))
check('existing bench jigs have no machine route: named as gaps', 'jig:beam-jig-go-no-go: machine route' in c['gaps']
      and 'jig:through-hole-pin: machine route' in c['gaps'])
check('the friction fallback is not reported as a missing jig', not [g for g in c['gaps'] if g.startswith('jig:friction')])
check('the fold family has a usable (designed) strategy', next(f for f in c['families'] if f['family'] == 'jig-family:fold')['has_usable'])

print('== fold-clamp-leaf ==')
args = dict(material_key='steel-dc01', temper='annealed', thickness_mm=1.5, fold_width_mm=300, inside_radius_mm=1.0,
            flange_mm=40, lever_m=0.5)
r = fold_clamp_leaf(None, **args)
check('design named by hash, stable across calls', r['design'].startswith('jig:') and fold_clamp_leaf(None, **args)['design'] == r['design'])
check('a different radius gives a different design', fold_clamp_leaf(None, **dict(args, inside_radius_mm=2.0))['design'] != r['design'])
hand = next(v for v in r['variants'] if v['route'] == 'hand')
mach = next(v for v in r['variants'] if v['route'] == 'machine')
M = 1.5 * (300 * 1.5 ** 2 / 4) * 300 * 1.0 / 1000.0
check('machine demand = fold torque 1.5 m b = %.2f N m' % M, abs(mach['demand']['torque_Nm'] - round(M, 2)) < 0.01, mach)
check('hand demand = torque / 0.5 m lever, within 200 N', abs(hand['demand']['force_N'] - round(M / 0.5, 1)) < 0.11
      and hand['within_limit'] == 'yes', hand)
r2 = fold_clamp_leaf(None, **dict(args, thickness_mm=2.5))
check('2.5 mm steel by hand exceeds 200 N: hand variant "no", machine variant still offered',
      next(v for v in r2['variants'] if v['route'] == 'hand')['within_limit'] == 'no' and len(r2['variants']) == 2)
check('leaf grows to fit a long flange', fold_clamp_leaf(None, **dict(args, flange_mm=100))['design_json']['leaf_w_mm'] == 105)
check('nose radius never below the knob minimum', fold_clamp_leaf(None, **dict(args, inside_radius_mm=0.0))
      ['design_json']['nose_radius_mm'] == FOLD_LEAF['nose_r_min_mm'])
check('leaf twist named as not covered', any('twist' in x for x in r['not_covered']))
check('missing inputs -> error, not a design', not fold_clamp_leaf(None, material_key='steel-dc01')['ok'])

print('== stiffness: clamp bar and leaf sag (jgn-fold-stiff-1) ==')
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
rs = fold_clamp_leaf(CORE, **args)
sf = rs['stiffness']
mp = M * 1000 / 300
qc, Ic = mp / 39.0, 40 * 12 ** 3 / 12
dc = 5 * qc * 330 ** 4 / (384 * 10000 * Ic)
check('design hash unchanged by the stiffness check (limits are their own knob set): %s' % rs['design'],
      rs['design'] == r['design'])
check('clamp bar: q = m / (clamp_w - r_n) = %.3f N/mm, sag 5qL^4/384EI = %.2f mm on plywood E 10 GPa' % (qc, dc),
      abs(sf['clamp_bar']['sag_mm'] - dc) < 1e-3, sf['clamp_bar'])
check('plywood clamp bar and leaf fail by far at 1.5 mm steel; flagged beyond the small-deflection range',
      sf['verdict'] == 'fails' and 'range_note' in sf['clamp_bar'] and 'range_note' in sf['leaf'])
check('the steel I needed = the plywood I needed x 10 / 200', abs(sf['clamp_bar']['I_needed_if_steel_mm4']
      - sf['clamp_bar']['I_needed_mm4'] / 20) < 0.2, sf['clamp_bar'])
thin = fold_clamp_leaf(CORE, **dict(args, thickness_mm=0.3, flange_mm=10))['stiffness']
check('0.3 mm steel: plastic moment 25x smaller - clamp sag %.3f mm, leaf lag %.2f deg' % (
      thin['clamp_bar']['sag_mm'], thin['leaf']['angle_lag_deg']), thin['clamp_bar']['sag_mm'] < dc / 20)
check('no material rows -> stiffness unknown', fold_clamp_leaf(None, **args)['stiffness']['verdict'] == 'unknown')
check('leaf twist unknown: shear modulus not held', sf['twist']['verdict'] == 'unknown')

print('== mounting: clamps to a bench or bolts to a stand (Dustin 2026-12-10) ==')
mt = r['mounting']
check('default mount: bench edge + clamp on the lands', mt['support'] == 'support:bench-edge' and mt['mount'] == 'mount:clamp-edge')
check('force per clamp = M / (2 x 0.040 m) = %.0f N' % (M / 0.08), abs(mt['hold']['force_per_point_N'] - round(M / 0.08, 1)) < 0.2, mt['hold'])
check('no clamp rating held -> unknown (part-scoped data only)', mt['hold']['verdict'] == 'unknown')
check('footprint includes the two 60 mm lands: 450 x 80 mm', r['design_json']['base_footprint_mm'] == [450.0, 80.0])
check('a support that offers no clamp edge fails the mount', fold_clamp_leaf(None, **dict(args, support='support:roller-stand'))
      ['mounting']['verdict'] == 'fails')
rated = SimpleNamespace(objectTables={
    'JigMountInterface': {'m': SimpleNamespace(name='mount:clamp-edge', clamp_rating_N=1200.0, clamp_rating_source='clamp datasheet')},
    'JigWorkSupport': {'s': SimpleNamespace(name='support:bench-edge', mount_refs_json='["mount:clamp-edge"]',
                                            top_size_json='{"x_mm": 1200, "y_mm": 600}')}})
mt2 = fold_clamp_leaf(rated, **args)['mounting']
check('with a part-scoped clamp rating (1200 N) and a stated top: hold passes, fit passes',
      mt2['hold']['verdict'] == 'passes' and mt2['fit']['verdict'] == 'passes' and mt2['verdict'] == 'passes', mt2)
check('supports grouped with the jigs: work-support family and its strategies seeded',
      any(f['name'] == 'jig-family:work-support' for f in T['JigFamily'])
      and sum(1 for st in T['JigStrategy'] if st['family_ref'] == 'jig-family:work-support') == 3)

print('== through the solution graph ==')
from polariNoCode import graph_builder as gb
mgr = SimpleNamespace(idList=[], objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a) for a in SEED_JGN_ANALYSES}})
sol = next(s for s in SEED_JGN_SOLUTIONS if s['name'] == 'jgn-run-fold-clamp-leaf')
ret = gb.execute(json.loads(sol['definition']), manager=mgr, params=dict(args, lever_m=None)).final_return_value
check('blank lever / fold_line / line_pattern: design made with the 0.5 m default lever', ret.get('ok') and
      next(v for v in ret['variants'] if v['route'] == 'hand')['drive']['lever_m'] == 0.5, ret.get('error'))

print('== work supports: assembly stand, sawhorse pair, roller stand (jgn-sup-1) ==')
from jig_generation.custom.support_jig import _spec_volume, work_support  # noqa: E402
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
sup = {kd: work_support(CORE, kd, **args) for kd in ('assembly-stand', 'sawhorse', 'roller-stand')}
check('all three generate a design, hash-named', all(v.get('ok') and v['design'].startswith('jig:') for v in sup.values()),
      {k: v.get('error') for k, v in sup.items()})
st = sup['assembly-stand']
check('assembly stand top grows to the jig footprint + margins: 490 x 300 (min 300)', st['design_json']['top_mm'] == [490.0, 300.0],
      st['design_json'])
jh = [(p_['origin'][0] - 150.0, p_['origin'][1] + 40.0) for p_ in
      [r['parts']['base']['spec']['tool']['base'], r['parts']['base']['spec']['tool']['tool']]]
sh = [(p_['origin'][0], p_['origin'][1]) for p_ in
      [st['parts']['top']['spec']['tool']['base'], st['parts']['top']['spec']['tool']['tool']]]
check('stand bolt holes sit under the jig land holes (jig centred on the stand): %s' % sh,
      all(abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6 for a, b in zip(sorted(jh), sorted(sh))), (jh, sh))
# independent tipping: F perpendicular to the lever, worst angle over 0..90, about the far foot edge
F, Lv, yh, H, half = M / 0.5, 500.0, 40.0, 800.0, 150.0 + 150.0
mt = max(F * (math.cos(a) * (yh + Lv * math.cos(a) + half) + math.sin(a) * (H + Lv * math.sin(a))) / 1000
         for a in [math.radians(i) for i in range(91)])
th = st['checks']['tipping_hand']
mass = (st['design_json']['volume_mm3'] + 0) * 680e-9
check('hand tipping moment = max over the swing of F[cos(th)(y_h + L cos(th) + c) + sin(th)(H + L sin(th))] = %.1f N m'
      % mt, abs(th['tipping_Nm'] - mt) < 0.05, th)
check('restoring = (stand + jig) weight x half footprint; the plywood stand + jig (%.2f + %.2f kg) is far too light: '
      'fails, remedy names floor bolts or ballast' % (mass, sup['assembly-stand']['carries']['mass_kg']),
      th['verdict'] == 'fails' and th['restoring_Nm'] < th['tipping_Nm'] and 'bolt' in th['remedy'], th)
check('machine variant: the motor reacts inside the jig - no tipping moment, passes on weight alone',
      st['checks']['tipping_machine']['verdict'] == 'passes')
check('roller stand: only the height check (it carries the sheet end, not the jig)',
      set(sup['roller-stand']['checks']) == {'height'})
check('no density for the material (no core rows) -> tipping unknown, never a guess',
      work_support(None, 'assembly-stand', **args)['checks']['tipping_hand']['verdict'] == 'unknown')
check('blank kind / height / angle restore defaults and are reported',
      work_support(CORE, '', '', **args)['assumed_defaults'] == ['kind', 'top_height_mm', 'fold_angle_deg'])
check('support strategies now designed with the generator; coverage names no missing generator for them',
      all(x['build_status'] == 'designed' and x['generator'].endswith('support_jig:work_support')
          for x in T['JigStrategy'] if x['family_ref'] == 'jig-family:work-support'))

print('== screw-thread tooling: thread gauge, ball-nut arbor (D-msr-4) ==')
from jig_generation.custom.screw_tooling import ball_nut_arbor, thread_gauge  # noqa: E402
from mech_screw.mech_screw_seed import MECH_SCREW_SEED_PAIRS  # noqa: E402
SM = SimpleNamespace(objectTables={})
for n_, _c, rows in MECH_SCREW_SEED_PAIRS:
    SM.objectTables.setdefault(n_, {}).update({r_['name']: SimpleNamespace(**r_) for r_ in rows})
tg = thread_gauge(SM, 'thread:Tr8x8')
P_, h_ = 2.0, 1.0
cr = P_ / 2 - h_ * math.tan(math.radians(15))
check('Tr8x8 gauge: pitch 2, depth 0.5P = 1.0, symmetric crest = P/2 - h tan 15 = %.4f mm, 25 teeth' % cr,
      tg['design_json']['depth_mm'] == 1.0 and abs(tg['checks']['makeable']['crest_flat_mm'] - cr) < 1e-4
      and tg['design_json']['teeth'] == 25, tg['design_json'])
check('Tr gauge carries the D-msr-3 unverified label: verdict unknown, not passes',
      tg['checks']['form_factors']['verdict'] == 'unknown' and tg['verdict'] == 'unknown')
tm = thread_gauge(SM, 'thread:M10x1.5')
check('M10x1.5: ISO crest flat P/8 = 0.1875 mm < 0.3 mm makeable minimum -> fails, names a bought leaf',
      abs(tm['checks']['makeable']['crest_flat_mm'] - 0.1875) < 1e-6 and tm['verdict'] == 'fails'
      and 'bought' in tm['checks']['makeable']['note'])
check('notch included angle = flank angle (30 Tr, 60 ISO)', tg['design_json']['notch_included_deg'] == 30
      and tm['design_json']['notch_included_deg'] == 60)
check('ball-groove thread: no comb (form not held) -> error, not a design', not thread_gauge(SM, 'thread:SFU1610')['ok'])
ab0 = ball_nut_arbor(SM, 'nut:SFU1610')
check('arbor without a root diameter: no design, the gap is named', not ab0['ok'] and 'root' in ab0['error'])
ab = ball_nut_arbor(SM, 'nut:SFU1610', root_dia_mm=12.9)
check('arbor with a measured 12.9 mm root: OD 12.7, length 42.5 + 2 x 10 = 62.5, all checks pass',
      ab['design_json']['od_mm'] == 12.7 and ab['design_json']['length_mm'] == 62.5 and ab['verdict'] == 'passes',
      ab['design_json'])
check('arbor refuses a nut that is not a ball nut', not ball_nut_arbor(SM, 'nut:LSN8x8', root_dia_mm=6)['ok'])
check('thread-making: every thread-making strategy is designed with generators',
      {x['strategy_id']: x['build_status'] for x in T['JigStrategy'] if x['family_ref'] == 'jig-family:thread-making'}
      == {'anti-backlash-nut-preload': 'designed', 'ball-nut-loading-arbor': 'designed',
          'els-single-point-threading': 'designed', 'whirling-ring': 'designed'})

print('== merge-compression caul press (jgn-merge-1) ==')
from jig_generation.custom.merge_press import caul_beam, merge_press  # noqa: E402
from mech.mech_catalog_seed import SEED_PART_VARIANTS  # noqa: E402
MP = SimpleNamespace(objectTables=dict(CORE.objectTables, MechPartVariant={r_['name']: SimpleNamespace(**r_)
                                                                          for r_ in SEED_PART_VARIANTS}))
mp = merge_press(MP, 600, 400, 20, 0.8)
check('designed, hash-named, every part has a spec', mp.get('ok') and mp['design'].startswith('jig:')
      and set(mp['parts']) == {'caul', 'platen', 'rod'}, mp.get('error'))
check('force = p X Y = 0.8 x 600 x 400 = 192 kN; 4 caul pairs at the 150 mm pitch; 24 kN per rod',
      mp['loads']['force_N'] == 192000.0 and mp['loads']['cauls'] == 4 and mp['loads']['per_rod_N'] == 24000.0, mp['loads'])
check('quantities: 2 cauls and 2 rods per pair, 2 platens', (mp['parts']['caul']['quantity'], mp['parts']['rod']['quantity'],
                                                           mp['parts']['platen']['quantity']) == (8, 8, 2))
# independent Roark: centred partial UDL W over b on span L: M = W(2L - b)/8, delta = W(8L^3 - 4Lb^2 + b^3)/(384EI)
W_, L_, b_, E_, I_ = 48000.0, 440.0, 400.0, 210000.0, 40 * 40 ** 3 / 12
cb = caul_beam(W_, L_, b_, E_, I_, 20.0)
check('caul beam: M = %.0f N mm, delta = %.4f mm (Roark centred partial UDL; full-span UDL limit 5WL^3/384EI)'
      % (W_ * (2 * L_ - b_) / 8, cb['delta_mm']), abs(cb['M_Nmm'] - W_ * (2 * L_ - b_) / 8) < 1e-6
      and abs(caul_beam(W_, L_, L_, E_, I_, 20)['delta_mm'] - 5 * W_ * L_ ** 3 / (384 * E_ * I_)) < 1e-9
      and abs(caul_beam(W_, L_, 0.0, E_, I_, 20)['delta_mm'] - W_ * L_ ** 3 / (48 * E_ * I_)) < 1e-9)
cc = mp['checks']['caul']
check('40 x 40 S235 cauls at 0.8 MPa fail (270 MPa > 235 yield, 1.29 mm sag > 0.2): the needed depth is reported',
      cc['verdict'] == 'fails' and cc['sigma_MPa'] == 270.0 and cc['yield_MPa'] == 235.0 and cc['h_needed_mm_at_width'] > 40,
      cc)
rc_ = mp['checks']['rod']
check('M8 8.8 rod: pitch from ISO 4032, stress area pi/4 (d - 0.9382P)^2 = %.2f mm2, VDI 2230 R8 while tightening'
      % (math.pi / 4 * (8 - 0.9382 * 1.25) ** 2), abs(rc_['stress_area_mm2'] - math.pi / 4 * (8 - 0.9382 * 1.25) ** 2) < 1e-3
      and rc_['verdict'] in ('passes', 'fails') and 'tightening_stress_MPa' in rc_, rc_)
check('24 kN on an M8 8.8 rod fails (axial 655 MPa alone exceeds the 580-640 MPa proof band)', rc_['verdict'] == 'fails', rc_)
check('tightening torque stated (ISO 16047) when nut, washer and friction rows are held',
      rc_.get('torque_Nm') and rc_['torque_Nm'] > 0, rc_)
check('hand route: torque stated, verdict unknown (hand torque capability not held)',
      mp['routes']['hand']['verdict'] == 'unknown' and mp['routes']['hand']['torque_Nm'] == rc_['torque_Nm'])
check('weights route: 192 kN is %.0f kg of dead weight, over the stated limit -> fails' % (192000 / 9.80665),
      mp['routes']['weights']['verdict'] == 'fails' and abs(mp['routes']['weights']['mass_kg'] - 192000 / 9.80665) < 0.1)
small = merge_press(MP, 150, 100, 10, 0.1)
check('a small stack at a low pressure passes caul and platen (2 caul pairs minimum)',
      small['loads']['cauls'] == 2 and small['checks']['caul']['verdict'] == 'passes'
      and small['checks']['platen']['verdict'] == 'passes', small['checks'])
nop = merge_press(MP, 600, 400, 20)
check('no pressure: geometry made, every load check unknown, the ledger names the missing pressure (no default)',
      nop['ok'] and nop['verdict'] == 'unknown' and nop['loads']['force_N'] is None
      and any('pressing pressure' in m_ for m_ in nop['ledger']['missing']))
check('missing stack size refused', not merge_press(MP, 600, None, 20, 0.8)['ok'])
check('same inputs, same design hash; a different stack, a different hash',
      merge_press(MP, 600, 400, 20, 0.8)['design'] == mp['design'] and small['design'] != mp['design'])
ms = [x for x in T['JigStrategy'] if x['name'] == 'jig:merge-compression'][0]
check('strategy row: designed, generator + knob set named, hand and machine routes', ms['build_status'] == 'designed'
      and ms['generator'].endswith('merge_press:merge_press') and ms['knob_set_ref'] == 'knobs:MERGE-PRESS@jgn-merge-1'
      and ms['hand_route'] and ms['machine_route'])

print('== tab locator (jgn-tab-1) ==')
from jig_generation.custom.tab_locator import tab_locator  # noqa: E402
tl_ = tab_locator(None, 'al-5052', 'H32', 1.5, 300, inside_radius_mm=1.5)
check('designed, hash-named: base, fence, two risers', tl_.get('ok') and tl_['design'].startswith('jig:')
      and set(tl_['parts']) == {'base', 'fence', 'riser-1', 'riser-2'}, tl_.get('error'))
check('3 tabs at the 100 mm pitch over 300 mm, centred: -100 / 0 / 100', tl_['design_json']['tabs_x_mm'] == [-100.0, 0.0, 100.0])
check('slot = tab + 2 x 0.13 (joint row start clearance): 10.26 x (t + 0.26) = 1.76 mm',
      tl_['design_json']['slot_mm'] == [10.26, 1.76], tl_['design_json'])
# independent plastic hinge: m = S t^2 / 4 per width, M = 1.5 m b (hardening, friction, overbend: the origami fold-torque
# row), F = M / L (fold survey A.6; 5052-H32 flow 225 MPa)
M_ = 1.5 * 225.0 * 1.5 ** 2 / 4 * 10
check('tab bend torque = 1.5 S t^2 / 4 x b = %.0f N mm, hand force at 0.15 m = %.1f N' % (M_, M_ / 150),
      abs(tl_['checks']['bend']['hand_force']['torque_Nm'] - round(M_ / 1000, 2)) < 0.01
      and abs(tl_['checks']['bend']['hand_force']['force_N'] - M_ / 150) < 0.1, tl_['checks']['bend'])
check('clamp force at the fence = M / h = %.1f N' % (M_ / 80), abs(tl_['checks']['hold']['clamp_force_N'] - M_ / 80) < 0.2)
check('with a radius given, it passes', tl_['verdict'] == 'passes', tl_['checks'])
check('no radius given: needs-check, not passes', tab_locator(None, 'al-5052', 'H32', 1.5, 300)['verdict'] == 'needs-check')
check('a tab narrower than 2t fails the rule (t = 3: min 6 mm)',
      tab_locator(None, 'al-5052', 'H32', 3.0, 300, tab_width_mm=5, inside_radius_mm=3)['checks']['tab_rules']['verdict'] == 'fails')
check('a tab longer than 5 x width fails', tab_locator(None, 'al-5052', 'H32', 1.5, 300, tab_width_mm=4,
                                                         tab_length_mm=25, inside_radius_mm=1.5)['checks']['tab_rules']['verdict'] == 'fails')
check('thick stainless: the hand force is reported against 200 N',
      tab_locator(None, 'ss-304', 'annealed', 3.0, 300, tab_width_mm=40, tab_length_mm=12, inside_radius_mm=3)
      ['checks']['bend']['hand_force'].get('limit_N') == 200.0)
check('non-90 degree corners refused (jgn-tab-1)', not tab_locator(None, 'al-5052', 'H32', 1.5, 300, joint_angle_deg=60)['ok'])
check('no material / thickness refused', not tab_locator(None, '', '', None, 300)['ok'])
ts_ = [x for x in T['JigStrategy'] if x['name'] == 'jig:tab-locator'][0]
check('strategy row designed with its generator and knob set', ts_['build_status'] == 'designed'
      and ts_['generator'].endswith('tab_locator:tab_locator') and ts_['knob_set_ref'] == 'knobs:TAB-LOCATOR@jgn-tab-1')

print('== clinch C-frame (jgn-clinch-1) ==')
from jig_generation.custom.clinch_cframe import cframe_section, clinch_cframe  # noqa: E402
cc = clinch_cframe(CORE, 'al-5052', 'H32', 3, 100, joining_force_kN=25)
check('designed, hash-named frame; joint allowed for 5052-H32, 3 mm stack within 1-6 mm',
      cc.get('ok') and cc['design'].startswith('jig:') and set(cc['parts']) == {'frame'}
      and cc['checks']['joint']['verdict'] == 'passes', cc.get('error'))
# independent throat section: e = throat + h/2, sigma = F e / (b h^2 / 6) + F / (b h); opening (Castigliano)
F_, b_, h_, g_, E_ = 25000.0, 25.0, cc['design_json']['depth_mm'], 60.0, 210000.0
e_ = 100 + h_ / 2
I_ = b_ * h_ ** 3 / 12
sg_ = F_ * e_ / (b_ * h_ * h_ / 6) + F_ / (b_ * h_)
dl_ = 2 * F_ * e_ ** 3 / (3 * E_ * I_) + F_ * e_ * e_ * g_ / (E_ * I_)
fr_ = cc['checks']['frame']
check('frame depth %g mm: sigma %.1f MPa, opening %.4f mm (hand-computed, E 210 GPa)' % (h_, sg_, dl_),
      abs(fr_['sigma_MPa'] - sg_) < 0.1 and abs(fr_['opening_mm'] - dl_) < 1e-3, fr_)
from jig_generation.custom.clinch_cframe import corner_stress as _cs  # noqa: E402
_prev = cframe_section(F_, 100, g_, b_, h_ - 5, E_)
check('the depth is the smallest step holding the 0.1 mm opening and the category C corner threshold (68.9 MPa): '
      'one step shallower breaks one of them', dl_ <= 0.1 and (_prev['delta_mm'] > 0.1 or _cs(
          F_ * _prev['e_mm'], F_, 25, h_ - 5, b_) > 10 * 6.894757))
th_ = cc['checks']['torque']
check('torque by ISO 16047 with the tip term, hand force = T / 0.3 m', th_.get('torque_Nm') and
      abs(th_['hand_force_N'] - th_['torque_Nm'] / 0.3) < 0.2, th_)
from materialsScience import material_view as _mv  # noqa: E402
ta_ = _mv.value(CORE, 'steel-s235', 'fatigueThreshold', condition='aashto-detail-A')
aa_ = _mv.value(CORE, 'steel-s235', 'fatigueDetailConstant', condition='aashto-detail-A')
check('S235 holds AASHTO category A: 24 ksi = 165.47 MPa, A = 250e8 ksi^3 (FHWA-IF-12-052 Tables 1, 2; cited)',
      abs(ta_['value'] - 24 * 6.894757e6) < 1 and abs(aa_['value'] / (250e8 * 6.894757e6 ** 3) - 1) < 1e-9
      and ta_['basis'] == 'cited' and 'FHWA' in ta_['source'])
check("category E' = 2.6 ksi; an unknown category reads None (no fallback to a default)",
      abs(_mv.value(CORE, 'steel-s235', 'fatigueThreshold', condition="aashto-detail-E'")['value'] - 2.6 * 6.894757e6)
      < 1 and _mv.value(CORE, 'steel-s235', 'fatigueThreshold', condition='aashto-detail-Z') is None)
from jig_generation.custom.clinch_cframe import corner_stress  # noqa: E402
M_, N_, b2_, h2_ = 4.0e6, 25000.0, 25.0, 145.0
check('Winkler corner stress tends to M / Z + N / A for a large radius (R 1e5 mm: within 0.1 %)', abs(
    corner_stress(M_, N_, 1e5, h2_, b2_) / (M_ / (b2_ * h2_ ** 2 / 6) + N_ / (b2_ * h2_)) - 1) < 1e-3)
_n = 200000
_inv = sum(b2_ * (h2_ / _n) / (25 + (i + 0.5) * h2_ / _n) for i in range(_n))      # integral of dA / r
_rn = b2_ * h2_ / _inv
_e = 25 + h2_ / 2 - _rn
check('Winkler neutral axis h / ln(ro / ri) agrees with the numeric integral of dA / r (R 25, h 145)',
      abs(corner_stress(M_, 0, 25, h2_, b2_) - M_ * (_rn - 25) / (b2_ * h2_ * _e * 25)) < 1e-3)
fg_ = cc['checks']['fatigue']
fr2_ = cc['checks']['frame']
check('clinch frame fatigue: web %.1f MPa passes category A, corner %.1f MPa (Winkler, R 25) passes category C '
      '(re-entrant corner, FHWA-NHI-16-016 6.3.1.2; 68.9 MPa)' % (fg_['web']['stress_range_MPa'],
                                                                 fg_['corner']['stress_range_MPa']),
      fg_['web']['verdict'] == 'passes' and fg_['corner']['verdict'] == 'passes' and fg_['verdict'] == 'passes'
      and fg_['corner']['detail_category'] == 'C' and abs(fg_['corner']['threshold_MPa'] - 68.9) < 0.05
      and abs(fg_['corner']['stress_range_MPa'] - corner_stress(25000 * fr2_['e_mm'], 25000, 25, fr2_['depth_mm'], 25))
      < 0.1 and cc['verdict'] != 'passes', fg_)
from jig_generation.custom import clinch_cframe as _ccm  # noqa: E402
_k0 = dict(_ccm.CLINCH_CFRAME)
try:
    _ccm.CLINCH_CFRAME.update(corner_r_mm=0.0)
    sh_ = clinch_cframe(CORE, 'al-5052', 'H32', 3, 100, joining_force_kN=25)['checks']['fatigue']
finally:
    _ccm.CLINCH_CFRAME.clear()
    _ccm.CLINCH_CFRAME.update(_k0)
check('a sharp inner corner (no radius) fails fatigue: a notch', sh_['corner']['verdict'] == 'fails', sh_)
c75 = clinch_cframe(CORE, 'al-5052', 'H32', 3, 100)
check('no force given: the joint row upper bound (75 kN) is assumed and stated; M16 8.8 then fails',
      c75['checks']['joint']['joining_force_kN'] == 75 and 'joining_force_kN' in c75['assumed_defaults']
      and c75['checks']['screw']['verdict'] == 'fails')
check('6061-T6 refused for clinching (cracks at the button)',
      clinch_cframe(CORE, 'al-6061', 'T6', 3, 100, joining_force_kN=25)['checks']['joint']['verdict'] == 'fails')
check('a 7 mm stack is outside the row range: fails',
      clinch_cframe(CORE, 'al-5052', 'H32', 7, 100, joining_force_kN=25)['checks']['joint']['verdict'] == 'fails')
check('a deep throat (400 mm) at 75 kN finds no depth up to 300 mm: frame fails, the reason is given',
      clinch_cframe(CORE, 'al-5052', 'H32', 3, 400, joining_force_kN=75)['checks']['frame']['verdict'] == 'fails')
cf_ = clinch_cframe(CORE, 'al-5052', 'H32', 3, 100, joining_force_kN=25, frame_material='carbon-steel')['checks']['fatigue']
check('carbon steel holds a specimen endurance ratio: needs-check (not passes), with the factor it would need',
      cf_['verdict'] == 'needs-check' and abs(cf_['factor_needed'] - cf_['sigma_peak_MPa'] / cf_['specimen_endurance_MPa']) < 2e-3,
      cf_)
check('missing throat refused', not clinch_cframe(CORE, 'al-5052', 'H32', 3, None)['ok'])
cs_ = [x for x in T['JigStrategy'] if x['name'] == 'jig:clinch-screw-cframe'][0]
check('strategy row designed with its generator and knob set', cs_['build_status'] == 'designed'
      and cs_['generator'].endswith('clinch_cframe:clinch_cframe'))

print('== clinch toggle press (jgn-toggle-1) ==')
from jig_generation.custom.toggle_press import lever_toggle, screw_toggle, toggle_press  # noqa: E402
# the virtual-work forces against numeric derivatives of the geometry (independent of the closed forms)
F_, l_, a_, h6 = 25000.0, 80.0, 0.2, 1e-6
ds_ = (2 * l_ * (1 - math.cos(a_ + h6)) - 2 * l_ * (1 - math.cos(a_ - h6))) / (2 * h6)
dx_ = (2 * l_ * math.sin(a_ + h6) - 2 * l_ * math.sin(a_ - h6)) / (2 * h6)       # knees drawn together: 2 l sin
check('screw-toggle: Ts = F tan(alpha) equals F ds / d(knee gap) numerically',
      abs(screw_toggle(F_, l_, a_)['Ts_ideal_N'] - F_ * ds_ / dx_) < 1e-3)
r_, L_, th_ = 40.0, 120.0, 0.3


def _y(t):
    return r_ * math.cos(t) + math.sqrt(L_ * L_ - (r_ * math.sin(t)) ** 2)


check('lever-toggle: crank torque F r sin(theta + phi) / cos(phi) equals F ds / d(theta) numerically',
      abs(lever_toggle(F_, r_, L_, th_)['T_ideal_Nmm'] - F_ * (_y(th_ - h6) - _y(th_ + h6)) / (2 * h6)) < 1e-2)
tp = toggle_press(CORE, 'al-5052', 'H32', 3, 100, joining_force_kN=25)
st_ = tp['checks']['stroke']
a0_ = math.radians(st_['at_work_start']['alpha_deg'])
check('screw-toggle (default): designed, hash-named frame / ram / link plate; joint passes',
      tp.get('ok') and tp['design'].startswith('jig:') and set(tp['parts']) == {'frame', 'ram', 'link_plate'}
      and tp['checks']['joint']['verdict'] == 'passes', tp.get('error'))
check('work start: the toggle sits w + delta from straight (2 l (1 - cos alpha) = 3 + %.4f mm)'
      % st_['elastic_takeup_mm'], abs(2 * 80 * (1 - math.cos(a0_)) - (3 + st_['elastic_takeup_mm'])) < 1e-3, st_)
check('delta = the frame opening + the links shortening (two links in series)',
      abs(st_['elastic_takeup_mm'] - (tp['checks']['frame']['opening_mm'] + 2 * 12500 * 80 / (210000 * 800)))
      < 2e-3, st_)
check('hand force = torque / 0.3 m, at both ends of the work stroke', all(
    abs(st_[x]['hand_force_N'] - st_[x]['torque_Nm'] / 0.3) < 0.2 for x in ('at_work_start', 'at_end')))
cc_h = clinch_cframe(CORE, 'al-5052', 'H32', 3, 100, joining_force_kN=25)['checks']['torque']['hand_force_N']
check('the toggle beats the plain screw at the end of the stroke (%.0f N vs %.0f N at the same bar)'
      % (st_['at_end']['hand_force_N'], cc_h), st_['at_end']['hand_force_N'] < cc_h / 3)
check('machine oil (default knob): full force from first contact needs %.0f N <= 200 N, so the stroke passes '
      'without a force-stroke curve' % st_['at_work_start']['hand_force_N'],
      st_['at_work_start']['hand_force_N'] <= 200 and st_['verdict'] == 'passes', st_)
from jig_generation import jig_generation_seed as _jseed  # noqa: E402
_jseed.TOGGLE_PRESS['lubrication'] = ''
try:
    tp_dry = toggle_press(CORE, 'al-5052', 'H32', 3, 100, joining_force_kN=25)
finally:
    _jseed.TOGGLE_PRESS['lubrication'] = 'machine-oil'
sd_ = tp_dry['checks']['stroke']
check('dry pins and thread: > 200 N from contact, <= 200 N at the end: needs-check (force-stroke curve not held)',
      sd_['at_work_start']['hand_force_N'] > 200 >= sd_['at_end']['hand_force_N'] and sd_['verdict'] == 'needs-check')
check('oiled thread: self-locking judged on the low bound 0.11 (atan(0.11 / cos 30) > the M16 lead angle)',
      tp['checks']['screw']['self_locking'] and math.atan(0.11 / math.cos(math.radians(30)))
      > math.atan(2 / (math.pi * (16 - 0.6495 * 2))))
check('screw: tension checked while driving; M16 self-locking', tp['checks']['screw']['verdict'] == 'passes'
      and tp['checks']['screw']['self_locking'])
check('retraction: 2 l (1 - cos 30) = 21.44 mm >= 3 + 5 mm', abs(tp['checks']['retraction']['ram_lift_mm'] - 21.44)
      < 0.01 and tp['checks']['retraction']['verdict'] == 'passes')
check('fit: knees at 25 + 80 sin 30 + 20 = 85 mm stay inside the 100 mm throat', tp['checks']['fit']['knee_reach_mm']
      == 85.0 and tp['checks']['fit']['verdict'] == 'passes')
check('S235 toggle frame sized to fatigue (web category A, corner category C pass); oiled, the press passes',
      tp['checks']['fatigue']['verdict'] == 'passes' and tp['checks']['fatigue']['corner']['verdict'] == 'passes'
      and tp['verdict'] == 'passes', {k_: v_.get('verdict') for k_, v_ in tp['checks'].items()})
from jig_generation.custom.clinch_cframe import frame_checks as _fc  # noqa: E402
from mech.custom.beam_strategy_study import Ledger as _Led  # noqa: E402
from jig_generation.jig_generation_seed import CLINCH_CFRAME as _k  # noqa: E402
_fr, _fa, _h, _ = _fc(CORE, _Led(), 25000.0, 100.0, 60.0, dict(_k, h_max_mm=60.0), 'steel-s235')
check('a frame that cannot reach the fatigue thresholds within h_max fails (yield alone is not enough)',
      _fr['verdict'] == 'fails' and 'fatigue' in _fr['reason'] and _h is None, _fr)
lv = toggle_press(CORE, 'al-5052', 'H32', 3, 100, joining_force_kN=25, variant='lever-toggle')
lst_ = lv['checks']['stroke']
check('lever-toggle (US3222913A hand stage): fails at a 0.6 m lever, the lever it would need is stated (%.2f m)'
      % lst_['at_end']['lever_for_limit_m'], lst_['verdict'] == 'fails'
      and abs(lst_['at_end']['lever_for_limit_m'] - lst_['at_end']['torque_Nm'] / 200) < 2e-3)
check('lever-toggle: the ram side force is stated (guide not covered)', lst_['at_work_start']['ram_side_force_N'] > 0
      and any('ram guide' in x for x in lv['not_covered']))
check('unknown variant refused', not toggle_press(CORE, 'al-5052', 'H32', 3, 100, variant='hydraulic')['ok'])
check('a deep throat lets the open knees fit, a shallow one does not', toggle_press(
    CORE, 'al-5052', 'H32', 3, 60, joining_force_kN=25)['checks']['fit']['verdict'] == 'fails')
tps_ = [x for x in T['JigStrategy'] if x['name'] == 'jig:clinch-toggle-press'][0]
check('strategy row designed, its generator and knob set; patents cited', tps_['build_status'] == 'designed'
      and tps_['generator'].endswith('toggle_press:toggle_press') and 'US161751A' in tps_['basis']
      and 'US3222913A' in tps_['basis'])

print('== split nut assembly clip (jgn-nutclip-1) ==')
from jig_generation.custom.screw_tooling import split_nut_clip  # noqa: E402
nc = split_nut_clip(CORE)
check('clip designed for the nut design; inside length 2 x 10 + 5.5 + 0.2 = 25.7 mm', nc.get('ok')
      and nc['design'].startswith('jig:') and nc['design_json']['inside_len_mm'] == 25.7, nc.get('error'))
check('hand force = 5 x (14 - 5.5) = 42.5 N <= 200 N', nc['checks']['hand']['force_N'] == 42.5
      and nc['checks']['hand']['verdict'] == 'passes')
_jw = nc['checks']['jaw']
_I = 12 * _jw['jaw_t_mm'] ** 3 / 12
check('jaw thickness stepped to %.1f mm: opening 2 F a^3 / (3 E I) = %.4f <= 0.25 mm (half the 0.5 overtravel); one '
      'step thinner does not hold' % (_jw['jaw_t_mm'], 2 * 42.5 * 14 ** 3 / (3 * 2100 * _I)),
      _jw['verdict'] == 'passes' and abs(_jw['opening_mm'] - 2 * 42.5 * 14 ** 3 / (3 * 2100 * _I)) < 1e-3
      and 2 * 42.5 * 14 ** 3 / (3 * 2100 * 12 * (_jw['jaw_t_mm'] - 0.5) ** 3 / 12) > 0.25, _jw)
check('a solution\'s blank axial_load_N (\'\') still designs the clip', split_nut_clip(CORE, axial_load_N='').get('ok'))
_ns = [x for x in T['JigStrategy'] if x['name'] == 'jig:anti-backlash-nut-preload'][0]
check('strategy row designed with its generator', _ns['build_status'] == 'designed'
      and _ns['generator'].endswith('screw_tooling:split_nut_clip'))
print('== whirling ring (jgn-whirl-1, US4278374) ==')
from jig_generation.custom.screw_tooling import whirling_ring  # noqa: E402
wr = whirling_ring(CORE, work_length_mm=300)
_wd = wr['design_json']
check('Tr8x8: 4 planes (1.0 deep / 0.25 per plane), tilt atan(8 / (pi 7)) = %.3f deg'
      % math.degrees(math.atan(8 / (math.pi * 7))), wr.get('ok') and _wd['plane_count'] == 4
      and abs(_wd['tilt_deg'] - math.degrees(math.atan(8 / (math.pi * 7)))) < 1e-3, wr.get('error'))
_lam = math.radians(_wd['tilt_deg'])
_ok = True
for _p in _wd['planes']:
    # independent: the tip point's perpendicular distance from the inclined work axis = that plane's root radius
    _ay = _p['z_mm'] * math.tan(_lam)
    _th = math.atan2(_ay, 6.0)
    _tip = (_p['tip_radius_mm'] * math.cos(_th), _p['tip_radius_mm'] * math.sin(_th), _p['z_mm'])
    _u = (0.0, math.sin(_lam), math.cos(_lam))
    _w = (_tip[0] - 6.0, _tip[1], _tip[2])
    _dot = sum(a_ * b_ for a_, b_ in zip(_w, _u))
    _dist = math.sqrt(sum(x * x for x in _w) - _dot * _dot)
    _ok = _ok and abs(_dist - _p['root_radius_mm']) < 2e-3
check('each tip lies on its plane\'s depth: 3-D distance from the inclined work axis = 4 - i x 0.25 mm', _ok,
      _wd['planes'])
check('depths staged 0.25 .. 1.0, last plane at the thread root (8 - 2 x 1) / 2 = 3 mm',
      [p_['depth_mm'] for p_ in _wd['planes']] == [0.25, 0.5, 0.75, 1.0] and _wd['planes'][-1]['root_radius_mm'] == 3.0)
check('speeds: ring = 60 m/min / (2 pi r_tip); work = ring / 50; carriage = lead x work rpm',
      abs(wr['checks']['speeds']['ring_rpm'] - 60000 / (2 * math.pi * _wd['planes'][-1]['tip_radius_mm'])) < 0.1
      and abs(wr['checks']['speeds']['carriage_mm_min'] - 8 * wr['checks']['speeds']['work_rpm']) < 0.05)
check('cutting force unknown (no cutting-energy rows): verdict unknown, not passes', wr['verdict'] == 'unknown'
      and wr['checks']['cutting_force']['verdict'] == 'unknown')
check('a ball groove (no flank depth) is refused', not whirling_ring(CORE, 'thread:SFU1610').get('ok'))
print('== Pittsburgh roll pass set (jgn-seamroll-1, US2436383) ==')
from jig_generation.custom.seam_roll import seam_roll  # noqa: E402
sr = seam_roll(CORE, 'steel-dc01', 'annealed', 0.6, sheet_len_mm=1000)
_m = 300.0 * 0.6 ** 2 / 4
check('crank lower bound: m = 300 x 0.6^2 / 4 = 27 N mm/mm; 540 deg in all; T = m x 9.425 x 35 = 8.906 N m; '
      'F = T / (4 x 0.2) = 11.1 N -> needs-check (friction owed), never passes',
      sr.get('ok') and abs(sr['checks']['crank']['roll_torque_total_Nm'] - _m * math.radians(540) * 35 / 1000) < 1e-3
      and sr['checks']['crank']['verdict'] == 'needs-check' and sr['verdict'] == 'needs-check', sr.get('checks'))
check('Dettman order: the offset is not finished in stand 1; every fold ends 90 / 180',
      sr['design_json']['stands'][0]['angles_deg']['offset'] == 45.0
      and sr['design_json']['stands'][-1]['angles_deg'] == dict(offset=90.0, flat=90.0, vee=180.0, under=180.0))
check('pocket allowance W + W + 3/16 in = 17.46 mm; flange W - 1/16 in (Navy manuals)',
      sr['design_json']['pocket_allowance_mm'] == round(2 * 6.35 + 4.7625, 4) and sr['design_json']['flange_mm'] == 4.7625)
check('teardrop hem at 0.5 t meets the 0.5 t row; a closed hem would not', sr['checks']['radius']['verdict'] == 'passes')
from jig_generation import jig_generation_seed as _jseed  # noqa: E402
_sr0 = dict(_jseed.SEAM_ROLL)
_jseed.SEAM_ROLL['hem_radius_t'] = 0.0
check('a closed hem (r = 0) fails the min-radius row, not relaxed',
      seam_roll(CORE, 'steel-dc01', 'annealed', 0.6)['checks']['radius']['verdict'] == 'fails')
_jseed.SEAM_ROLL.clear(); _jseed.SEAM_ROLL.update(_sr0)
check('a material with no rows -> unknown', seam_roll(CORE, 'unobtainium', '', 0.6)['verdict'] == 'unknown')
print('== unit-placement datum (jgn-place-1) ==')
from jig_generation.custom.unit_placement import chain_error, unit_placement  # noqa: E402
up = unit_placement(CORE, 20, 3, 100, 100, per_joint_error_mm=0.25, unit_material='steel-s235',
                    datum_material='stainless-304')
check('designed, hash-named plate with 60 nodes, 120 pins', up.get('ok') and up['design'].startswith('jig:')
      and up['design_json']['nodes'] == 60 and up['parts']['pins']['quantity'] == 120, up.get('error'))
check('chain the grid avoids: 19 joints x 0.25 = 4.75 mm worst, sqrt(19) x 0.25 = 1.09 mm RSS (survey 2.3)',
      up['checks']['chain']['worst_mm'] == 4.75 and up['checks']['chain']['rss_mm'] == round(19 ** 0.5 * 0.25, 3))
# independent thermal mismatch: |16e-6 - 12e-6| x 20 K x hypot(950, 100)
th_ = 4e-6 * 20 * (950 ** 2 + 100 ** 2) ** 0.5
check('thermal mismatch at the farthest node = %.4f mm (304 plate, S235 units, 20 K)' % th_,
      abs(up['checks']['thermal']['mismatch_mm'] - th_) < 1e-4)
check('grid per unit = 0.1 hole + 0.01 pin + thermal, within the 0.25 slip fit (assumed, stated)',
      abs(up['checks']['grid']['per_unit_mm'] - (0.11 + th_)) < 1e-4 and up['checks']['grid']['verdict'] == 'passes'
      and 'allowed_error_mm' in up['assumed_defaults'])
check('the grid error does not grow with the count', abs(unit_placement(CORE, 3, 1, 100, unit_material='steel-s235',
      datum_material='steel-s355')['checks']['grid']['per_unit_mm'] - 0.11) < 1e-9)
ua_ = unit_placement(CORE, 20, 1, 100, unit_material='aluminium-6061-t6')
_al = ua_['checks']['thermal']
check('plywood plate with 6061 units: no plywood CTE (air-dry wood moves with moisture, Wood Handbook Table 19-3 '
      'footnote), thermal unknown', _al['verdict'] == 'unknown' and 'birch-plywood' in _al['reason'], _al)
_mo = ua_['checks']['moisture']
_EL, _ET = 1.10 * 13900, 0.050 * 1.10 * 13900
_hi = (_EL * 0.2 / 100 / 30 * 0.5 + _ET * 0.00338 * 0.5) / (_EL * 0.5 + _ET * 0.5)
check('plywood moisture: birch plies (Table 13-5 CT 0.00338, longitudinal 0.1-0.2 %% / 30), half cross plies, '
      '4 %% MC swing: %.3f mm at r 950 (hand-computed %.3f)' % (_mo['movement_mm'], _hi * 4 * 950),
      _mo['verdict'] == 'passes' and abs(_mo['movement_mm'] - _hi * 4 * 950) < 1e-3, _mo)
check('the grid fails on the plywood movement alone (0.1 + 0.01 + %.3f > 0.25), even with thermal unbounded'
      % _mo['movement_mm'], ua_['checks']['grid']['verdict'] == 'fails'
      and ua_['checks']['grid']['parts']['moisture_mm'] == round(_mo['movement_mm'], 4))
ual_ = unit_placement(CORE, 20, 1, 100, unit_material='aluminium-6061-t6', datum_material='aluminium-6063')
check('6063 plate, 6061 units: both 21.6e-6 /K (AA 1967 specification 6.1 b layout value): no mismatch, grid passes',
      ual_['checks']['thermal']['verdict'] == 'passes' and ual_['checks']['thermal']['mismatch_mm'] == 0
      and abs(ual_['checks']['thermal']['alpha_unit'][0] - 21.6e-6) < 1e-12
      and ual_['checks']['grid']['verdict'] == 'passes', ual_['checks']['thermal'])
from jig_generation.custom.unit_placement import plywood_moisture  # noqa: E402
check('plywood_moisture refuses a species without Table 13-5 rows, and a cross-ply fraction outside (0, 1)',
      not plywood_moisture(CORE, 'rubberwood', 0.5)['ok'] and not plywood_moisture(CORE, 'birch-yellow', 1.0)['ok'])
check('a steel plate with steel units has no moisture check', 'moisture' not in up['checks'])
check('a tight allowed error fails', unit_placement(CORE, 4, 1, 100, allowed_error_mm=0.05, unit_material='steel-s235',
      datum_material='steel-s355')['checks']['grid']['verdict'] == 'fails')
check('missing pitch refused', not unit_placement(CORE, 4, 1, None)['ok'])
check('chain_error: 4 joints of 0.5 -> 2.0 worst, 1.0 RSS', chain_error(4, 0.5) == dict(worst_mm=2.0, rss_mm=1.0))
us_ = [x for x in T['JigStrategy'] if x['name'] == 'jig:unit-placement-datum'][0]
check('strategy row designed with its generator', us_['build_status'] == 'designed'
      and us_['generator'].endswith('unit_placement:unit_placement'))
up_small = unit_placement(CORE, 3, 2, 100, 100, unit_material='steel-s235', datum_material='steel-s355')

print('== FreeCAD solids ==')
from mech.custom.assembly_geometry import Worker, freecad_available
ok, why = freecad_available()
if not ok:
    print('SKIP: %s' % why)
else:
    w = Worker()
    try:
        exp = dict(base=450 * 80 * 12 - 2 * math.pi * 4.25 ** 2 * 12, leaf=330 * 60 * 12, lever=30 * (500 - 60) * 12,
                   clamp=330 * 39 * 12 + math.pi * 1.0 ** 2 / 2 * 330)
        for part, v in r['parts'].items():
            s = w('spec_solid', spec=v['spec'])
            check('%s: one valid solid, volume %.0f mm3' % (part, exp[part]), s['valid'] and s['solids'] == 1
                  and abs(s['volume_mm3'] - exp[part]) < 1.0, s)
        for kd, v in sup.items():
            for part, pv in v['parts'].items():
                s_ = w('spec_solid', spec=pv['spec'])
                ev = _spec_volume(pv['spec'])
                check('support %s / %s: valid, volume %.0f mm3 = the analytic volume the mass uses' % (kd, part, ev),
                      s_['valid'] and abs(s_['volume_mm3'] - ev) < 1.0, (s_, ev))
        s_ = w('spec_solid', spec=up_small['parts']['datum_plate']['spec'])
        import math as _m
        v_ = 300 * 160 * 18 - 6 * (_m.pi * 3.01 ** 2 * 18 + 12 * 6.02 * 18)
        check('unit-placement plate (3 x 2 nodes): one valid solid, volume = plate - 6 holes - 6 slots (%.0f mm3)' % v_,
              s_['valid'] and s_['solids'] == 1 and abs(s_['volume_mm3'] - v_) < 1.0, s_)
        s_ = w('spec_solid', spec=cc['parts']['frame']['spec'])
        hh_, gg_, bo_ = cc['design_json']['depth_mm'], 60.0, 30.0
        xw1_ = 100 + hh_
        v_ = (2 * (bo_ + xw1_) * hh_ + hh_ * gg_) * 25 + 2 * (25 * 25 - math.pi * 25 ** 2 / 4) * 25 \
            - math.pi * 8 ** 2 * hh_ - math.pi * 10 ** 2 * 10
        check('clinch C-frame: one valid solid with two R25 inner fillets, volume %.0f mm3' % v_,
              s_['valid'] and s_['solids'] == 1 and abs(s_['volume_mm3'] - v_) < 1.0, (s_, v_))
        for part, pv in tp['parts'].items():
            s_ = w('spec_solid', spec=pv['spec'])
            check('toggle press / %s: one valid solid' % part, s_['valid'] and s_['solids'] == 1, s_)
        s_ = w('spec_solid', spec=tp['parts']['link_plate']['spec'])
        check('toggle link plate volume = 40 x 10 x (80 + 40) mm3', abs(s_['volume_mm3'] - 40 * 10 * 120) < 1.0, s_)
        for part, pv in tl_['parts'].items():
            s_ = w('spec_solid', spec=pv['spec'])
            check('tab locator / %s: one valid solid' % part, s_['valid'] and s_['solids'] == 1, s_)
        for part, pv in mp['parts'].items():
            s_ = w('spec_solid', spec=pv['spec'])
            check('merge press / %s: one valid solid' % part, s_['valid'] and s_['solids'] == 1, s_)
        for nm_, d_ in (('thread gauge Tr8x8', tg), ('thread gauge M10', tm), ('ball-nut arbor', ab)):
            for part, pv in d_['parts'].items():
                s_ = w('spec_solid', spec=pv['spec'])
                check('%s / %s: one valid solid, volume %.1f mm3' % (nm_, part, d_['design_json']['volume_mm3']),
                      s_['valid'] and s_['solids'] == 1 and abs(s_['volume_mm3'] - d_['design_json']['volume_mm3']) < 0.5,
                      s_)
        from mech_screw.custom.split_nut import split_nut as _sn_  # noqa: E402
        for nm_, d_ in (('split nut', _sn_(CORE, axial_load_N=30)), ('split nut clip', nc), ('whirling ring', wr), ('seam roll', sr)):
            for part, pv in d_['parts'].items():
                if 'spec' not in pv:
                    continue
                s_ = w('spec_solid', spec=pv['spec'])
                check('%s / %s: one valid solid' % (nm_, part), s_['valid'] and s_['solids'] == 1, s_)
    finally:
        w.close()

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
