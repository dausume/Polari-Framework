"""
@module motors.axf_mech_suggest_selftest

motors-axf-mechanical-suggest: a design with no mechanical parts gets a derived kit (catalog bearing inside its free
radius with v1909's seat wall, the h6 rod of its bore, four collars, both seat options) shown with the assembly
check's answer if adopted - and never written into the design.

Run: PYTHONPATH=..:. python3 -m motors.axf_mech_suggest_selftest
"""
import json
import sys
from types import SimpleNamespace as NS

from motors.axial_flux_seed import SEED_AXF_DESIGNS, V1909_MECHANICAL as M
from motors.custom.axf_mech_suggest import (axf_mechanical_suggest, candidates, free_radius, SEAT_WALL_MM,
                                            PRINTED_BORE_OVERSIZE_MM)

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


rows = {d['name']: NS(**{k: v for k, v in d.items() if not k.startswith('_')}) for d in SEED_AXF_DESIGNS}
before = {n: r.params_json for n, r in rows.items()}
m = NS(objectTables={'MotorDesignDefinition': rows})
r = axf_mechanical_suggest(m)
R = {o['design']: o for o in r['results']}
has = [n for n, d in rows.items() if 'mechanical' in json.loads(d.params_json)]
check('designs that state their parts need no suggestion (%d)' % len(has),
      all(R[n]['verdict'] == 'not needed' for n in has) and len(has) == 4)
check('nothing is written: applied False and every params_json unchanged',
      r['applied'] is False and all(rows[n].params_json == before[n] for n in rows))
check('the derived constants come from v1909: seat wall 4 (R18 - R14), printed bore oversize 0.3 (12.3 - 12)',
      SEAT_WALL_MM == 4.0 and PRINTED_BORE_OVERSIZE_MM == 0.3)
P43 = json.loads(rows['axf-r4to3-n32-3ph'].params_json)
rad, basis, seat = free_radius(P43, 'axial-dual-rotor-coreless')
check('4:3: free radius 21.5 (coil inner edge 31.5 - 10 < magnet inner edge 25.15), its plates name a 22 mm seat',
      rad == 21.5 and seat == 22.0, (rad, seat))
o = R['axf-r4to3-n32-3ph']
check('4:3: only a 22 mm OD bearing is taken -> 608 on rod-8 h6', o['pick'] == '608'
      and o['mechanical']['shaft']['part_ref'] == 'rod-8-L300' and [c['designation'] for c in o['candidates']]
      == ['608'])
check('4:3 if adopted: bearing on 8 h6 passes, the default reamed seat is unknown (not measured), the stator bore '
      'and the casing ring are not designed (unknown)', o['if_adopted'] == 'unknown'
      and o['if_adopted_checks']['bearing_on_shaft'] == 'passes'
      and o['if_adopted_checks']['bearing_in_seat'] == 'unknown'
      and o['if_adopted_checks']['collar_in_stator'] == 'unknown'
      and o['if_adopted_checks']['rotor_in_casing'] == 'unknown')
ar = o['mechanical']['axial_retention']
check('the 8 mm collars are clamp collars (the owner\'s call: no set-screw one is cited): Ruland MCL-8-F 8 / 18 x 9, '
      'face TIR 0.05', ar['kind'] == 'clamp-collar' and ar['part'] == 'Ruland MCL-8-F' and ar['collar_od_mm'] == 18.0
      and ar['count'] == 4 and ar['collar_bore_mm'] == 8.0, ar)
from motors.custom.axf_assembly import assembly_checks
C43 = {c['check']: c for c in assembly_checks(m, dict(P43, mechanical=o['mechanical']))}
check('4:3 if adopted: clamp collars placed, the gap is set at assembly with the collar face TIR 0.05 as a known part '
      'of the rotor runout link', C43['collar_placement']['verdict'] == 'passes'
      and 'clamp collars' in C43['gap_setting']['why']
      and C43['gap_setting']['links'][1]['part_known']['collar_face_tir_mm'] == 0.05)
check('the 12 mm kits keep v1909\'s set-screw collar', R['axf-srm-6s4r-steel']['mechanical']['axial_retention'][
      'kind'] == 'set-screw-collar')
s = R['axf-srm-6s4r-steel']
fit = [c['designation'] for c in s['candidates'] if c['fits']]
check('SRM: free radius 18 (tooth inner radius); 6001 (14 + 4 = 18) fits, 6200 / 6201 (15 / 16 + 4) do not; '
      'the largest bore wins', s['free_radius_mm'] == 18.0 and fit[0] == '6001' and '6200' not in
      [c['designation'] for c in s['candidates']] and s['pick'] == '6001', fit)
check('SRM: 5 / 4 / 3 mm bearings listed but not fitting - no mech rod of that size',
      all(not c['fits'] and 'no mech rod' in c['why'] for c in s['candidates'] if c['d_mm'] < 6))
check('SRM kit: 12 mm collars are v1909\'s cited part (OD 22), four placed round one rotor and two bearings',
      s['mechanical']['axial_retention']['collar_od_mm'] == M['axial_retention']['collar_od_mm']
      and s['if_adopted_checks']['collar_placement'] == 'passes')
check('every suggested kit keeps both seat options and takes the owner\'s default ream-h7 with a shoulder from its '
      'bearing\'s maker data', all({x['key'] for x in R[n]['mechanical']['bearing_seat']['options']} ==
                                     {'ream-h7', 'retaining-compound'}
                                     and R[n]['mechanical']['bearing_seat']['selected_option'] == 'ream-h7'
                                     for n in R if R[n]['verdict'] == 'suggested')
      and 'Da max 20' in o['mechanical']['bearing_seat']['options'][0]['axial_stop'])
check('no suggested kit fails if adopted (each is unknown with its reasons)',
      all(R[n]['if_adopted'] == 'unknown' for n in R if R[n]['verdict'] == 'suggested'))
from motors.custom.axf_mech_suggest import ROTOR_ROOM_MM, COLLAR_ROOM_MM
M43 = o['mechanical']
c43 = {c['check']: c for c in assembly_checks(m, dict(P43, mechanical=M43))}
lv43 = {x['level']: x for x in c43['rotor_in_casing']['cases']}
check('v1909\'s rooms 1 (rotor) / 3 (collar) give 4:3 a casing ring 86 and a stator bore 24 (inside the coil edge '
      '43); both pass at FDM and resin, unknown only at the bladed level (no tolerance yet)',
      (ROTOR_ROOM_MM, COLLAR_ROOM_MM) == (1.0, 3.0) and M43['casing']['bore_d_mm'] == 86.0
      and M43['stator']['bore_d_mm'] == 24.0 and lv43['P1-fdm']['verdict'] == lv43['P1-resin']['verdict'] == 'passes'
      and lv43['P2-bladed-fdm']['verdict'] == 'unknown'
      and {x['level']: x['verdict'] for x in c43['collar_in_stator']['cases']}['P1-fdm'] == 'passes')
Ms = R['axf-srm-6s4r-steel']['mechanical']
check('SRM: the stator hub is the bearing seat (no collar passes through: passes); casing ring 70 round the 68 rotor',
      Ms['stator']['holds_bearing'] and R['axf-srm-6s4r-steel']['if_adopted_checks']['collar_in_stator'] == 'passes'
      and Ms['casing']['bore_d_mm'] == 70.0)
check('an unknown design is refused', axf_mechanical_suggest(m, 'no-such')['verdict'] == 'refused')

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
