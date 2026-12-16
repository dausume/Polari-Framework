"""
@module motors.axf_assembly_selftest

Can each axial-flux design be put together (motors-axf-assembly-check)? The v1909 mechanical record agrees with its
own source files' facts; the fits are IS 5692 / IS 919-1 numbers; a design with no mechanical parts is unknown, never
buildable by default; with set-screw collars the gap is set at assembly, not stacked.

Run: PYTHONPATH=.:modules python3 -m motors.axf_assembly_selftest
"""
import json
import sys
from types import SimpleNamespace as NS

from motors.axial_flux_seed import SEED_AXF_DESIGNS, V1909_MECHANICAL as M
from motors.custom.axf_assembly import assembly_checks, axf_assembly_check
from mech.mech_catalog_seed import SEED_PART_VARIANTS as VARIANTS

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


m = NS(objectTables={'MotorDesignDefinition': {d['name']: NS(**{k: v for k, v in d.items() if not k.startswith('_')})
                                               for d in SEED_AXF_DESIGNS}})
check('the v1909 record: 12 mm shaft = bearing bore = collar bore = steel rotor bore (the plastic plate 12.3)',
      M['shaft']['d_mm'] == M['bearings']['d_mm'] == M['axial_retention']['collar_bore_mm']
      == M['rotor']['bore_d_mm']['steel'] == 12.0 and M['rotor']['bore_d_mm']['printed'] == 12.3)
check('the set-screw collar decision is recorded with the part', M['axial_retention']['kind'] == 'set-screw-collar'
      and 'collar' in M['axial_retention']['decision'])
check('the read_from text says the rotor bore is a radius (R6 = 12 mm)', 'bore R6 (12 mm' in
      SEED_AXF_DESIGNS[0]['params_json'])
r = axf_assembly_check(m)
check('every design is checked (%d) and none is called buildable without its parts' % r['designs'],
      r['designs'] == len(SEED_AXF_DESIGNS) and 'passes' not in r['summary'].values(), r['summary'])
none = [n for n, d in ((d['name'], json.loads(d['params_json'])) for d in SEED_AXF_DESIGNS) if 'mechanical' not in d]
check('designs with no mechanical parts (%d) are unknown and list what an assembly needs' % len(none),
      all(r['summary'][n] == 'unknown' for n in none) and all(
          x['checks'][0]['missing'][0] == 'shaft' for x in r['results'] if x['design'] in none))
P = json.loads(SEED_AXF_DESIGNS[0]['params_json'])
C = {c['check']: c for c in assembly_checks(m, P)}
check('completeness: every part and their order along the shaft stated (positions set at assembly)',
      C['completeness']['verdict'] == 'passes' and len(M['axial_arrangement']['order']) == 7
      and M['axial_arrangement']['positions'] == 'not drawn')
check('the shaft is mech rod-12-L300, 12 h6 (the owner\'s decision) and that rod exists in the mech catalog',
      M['shaft']['part_ref'] == 'rod-12-L300' and M['shaft']['tolerance_class'] == 'h6' and any(
          v['name'] == 'rod-12-L300' and json.loads(v['dims_json']).get('tolerance_h6_um') == 11 for v in VARIANTS))
check('bearing on the h6 shaft: transition -0.008 .. +0.011 -> assembles (light press), creep not judged',
      C['bearing_on_shaft']['verdict'] == 'passes' and C['bearing_on_shaft']['fit'] == dict(
          min_clearance_mm=-0.008, max_clearance_mm=0.011, kind='transition'), C['bearing_on_shaft'])
import copy
P0 = copy.deepcopy(P)                       # the same design with the owner's defaults taken out
P0['mechanical']['bearing_seat']['selected_option'] = None
P0['mechanical']['bearing_seat']['options'][0]['axial_stop'] = None
P0['mechanical']['axial_retention'].pop('spacer')
C0 = {c['check']: c for c in assembly_checks(m, P0)}
lv = {x['level']: x for x in C0['bearing_in_seat']['levels']}
check('bearing in a printed seat fails: FDM -0.200 .. +0.209, resin -0.050 .. +0.059 (press or loose undecided)',
      C0['bearing_in_seat']['verdict'] == 'fails' and lv['P1-fdm']['fit']['min_clearance_mm'] == -0.2
      and lv['P1-fdm']['fit']['max_clearance_mm'] == 0.209 and lv['P1-resin']['fit']['max_clearance_mm'] == 0.059)
O = {o['key']: o for o in C0['bearing_in_seat']['options']}
check('without a selected option the as-printed seat decides the verdict (fails); both options are kept',
      set(O) == {'ream-h7', 'retaining-compound'} and C0['bearing_in_seat']['selected'] is None
      and C0['bearing_in_seat']['verdict'] == 'fails')
check('ream to 28 H7: clearance 0 .. +0.030, pilots 27.8 (FDM) / 27.95 (resin); fails axially - the v1909 plate '
      'has no shoulder', O['ream-h7']['fit']['kind'] == 'clearance' and [p['pilot_mm'] for p in O['ream-h7']['pilots']]
      == [27.8, 27.95] and O['ream-h7']['axial'] == 'fails' and O['ream-h7']['verdict'] == 'fails', O['ream-h7'])
cc = {c['level']: c for c in O['retaining-compound']['cases']}
check('retaining compound: bores 28.2 / 28.05 always clear, bondline <= 0.2045 / 0.0545 within LOCTITE 638\'s 0.25; '
      'unknown, not passed: the datasheets advise against thermoplastics',
      cc['P1-fdm']['bore_mm'] == 28.2 and cc['P1-fdm']['max_radial_gap_mm'] == 0.2045
      and cc['P1-resin']['max_radial_gap_mm'] == 0.0545 and O['retaining-compound']['verdict'] == 'unknown'
      and 'plastics' in O['retaining-compound']['why'])
check('the owner\'s default: ream-h7 with the shoulder selected -> the seat is unknown, not failing (how well a '
      'reamed print holds H7 is not measured)', M['bearing_seat']['selected_option'] == 'ream-h7'
      and 'owner' in M['bearing_seat']['default_decision'] and C['bearing_in_seat']['verdict'] == 'unknown'
      and C['bearing_in_seat']['as_printed'] == 'fails', C['bearing_in_seat']['verdict'])
check('four collars: outboard of each bearing and one on each rotor\'s fan core',
      C['collar_placement']['verdict'] == 'passes' and M['axial_retention']['count'] == 4)
cf = C0['collar_on_inner_ring']
check('the outboard collar (OD 22) reaches the 6001 outer ring bore 21.758 (its own STEP) -> fails; suggested '
      'spacer 12 / 15 inside da min 14 .. da max 15.5 (Schaeffler, NTN, NSK)', cf['verdict'] == 'fails'
      and cf['spacer_suggestion']['od_range_mm'] == [14.0, 15.5] and cf['spacer_suggestion']['od_mm'] == 15.0
      and len(cf['sources']) == 3, cf)
check('the owner\'s default spacer 12 / 15 between each outboard collar and its bearing -> the face check passes',
      M['axial_retention']['spacer']['od_mm'] == 15.0 and C['collar_on_inner_ring']['verdict'] == 'passes',
      C['collar_on_inner_ring'])
check('with the defaults nothing in v1909 fails: every check passes or is unknown with its reason',
      all(c['verdict'] in ('passes', 'unknown') for c in C.values()))
sh = {r['level']: r for r in O['ream-h7']['shoulder_suggestion']['rows']}
check('ream-h7 shoulder suggestion: bore 25.8 (FDM) / 25.95 (resin) = Da max 26 less the level, clear of the inner '
      'ring land 18.242; corner radius <= ra max 0.3 not measured', sh['P1-fdm']['shoulder_bore_mm'] == 25.8
      and sh['P1-resin']['shoulder_bore_mm'] == 25.95 and sh['P1-fdm']['verdict'] == 'passes'
      and 'ra max 0.3' in O['ream-h7']['shoulder_suggestion']['fillet'])
check('the H7 reference seat at 28 mm: clearance 0 .. +0.030 (IS 919-1 H7 0 .. +21 um on OD -9 .. 0)',
      C['bearing_in_seat']['reference_h7'] == dict(min_clearance_mm=0.0, max_clearance_mm=0.03, kind='clearance'))
rr = {(x['plate'], x['level']): x for x in C['rotor_on_shaft']['cases']}
check('printed rotor bore 12.3 +/- 0.2 on 12 h6: clearance +0.100 .. +0.511; the steel bore\'s tolerance unknown',
      rr[('printed', 'P1-fdm')]['fit']['min_clearance_mm'] == 0.1 and rr[('steel', 'P1-fdm')]['verdict'] == 'unknown')
ci = {x['level']: x for x in C['rotor_in_casing']['cases']}
check('rotor OD 70 in casing bore 72: radial room 0.8 (FDM) / 0.95 (resin) at the worst print',
      ci['P1-fdm']['min_radial_mm'] == 0.8 and ci['P1-resin']['min_radial_mm'] == 0.95)
check('magnets reach R 33.14 inside the R 35 rotor', C['magnets_on_rotor']['verdict'] == 'passes')
check('with collars the gap is set at assembly: 4 links named, none known yet, the printed-stack model flagged',
      C['gap_setting']['verdict'] == 'unknown' and len(C['gap_setting']['links']) == 4
      and 'wrong model' in C['gap_setting']['stack_note'])
check('an unknown design is refused', axf_assembly_check(m, 'no-such')['verdict'] == 'refused')

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
