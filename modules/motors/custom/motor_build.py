"""
@module motors.custom.motor_build

Arc srx (srx-7): the analysis motors-motor-build. The hand-build radial SRM or radial DSPM (motors.motor_build_data)
as a complete assembly: its design row's numbers (sheet counts from the stack and the stacking factor, turns, wire
length, winding time from the stated crank rate, rated current), the bill of parts, the jigs paired round the steps
they align (clock_build.step_checks), and feasibility for one person vs an assembly microfactory
(clock_build.feasibility on the motor actors). Simulated / derived; nothing built or measured.
"""
import math

from motors import motor_build_data as D
from motors.custom import clock_build as CB

MM = 1e-3


def _manager():
    import types
    from motors.stepper_seed import MOTORS_SEED_PAIRS
    rows = [r for p in MOTORS_SEED_PAIRS if p[0] == 'MotorDesignDefinition' for r in p[2]]
    ns = types.SimpleNamespace
    return ns(objectTables={'MotorDesignDefinition': {r['name']: ns(**{k: v for k, v in r.items()
                                                                       if not k.startswith('_')}) for r in rows}})


def numbers(manager, design):
    """the build quantities derived from the design row through the SRM card's rating (no FEM)"""
    import json
    from motors.custom import axf_srm as SR
    rate = SR.srm_card(manager, design, rating_only=True)
    if 'error' in rate:
        return dict(ok=False, error=rate['error'])
    row = manager.objectTables['MotorDesignDefinition'][design]
    P = json.loads(row.params_json)
    g, w = rate['geometry'], rate['winding']
    gauge = float(P.get('steel_lamination_mm') or 0)
    k = float(P.get('steel_stacking_factor') or 1.0)
    sheets = math.ceil(float(P['stack_mm']) * k / gauge) if gauge else None
    n_coils = w['coils_per_phase'] * g['m']
    lead_m = 0.15                                          # knob: per coil, both leads (as the clock builds' 0.15 m)
    wire_m = n_coils * (w['turns'] * w['mlt_m'] + lead_m)
    t = D.JIG_WIND['time']
    turns_all = n_coils * w['turns']
    return dict(ok=True, design=design, topology=row.topology, sheets_per_stack=sheets,
                sheet_basis='stack %g mm x stacking factor %g / sheet %g mm (the factor is a knob, unmeasured)' % (
                    float(P['stack_mm']), k, gauge),
                stacks=2 if row.topology == 'radial-dspm' else 1, coils=n_coils, turns_per_coil=w['turns'],
                wire_length_m=round(wire_m, 1), wire_basis='coils x (turns x mean turn + %.2f m leads, knob)' % lead_m,
                winding_time_min=dict(hand=round(turns_all / t['crank_rpm_hand'], 1),
                                      machine=round(turns_all / t['winder_rpm_machine'], 1),
                                      basis=t['basis']),
                rated_current_a=round(rate['rated_current_a'], 4), r_coil_20c_ohm=round(
                    w['r_phase_20c_ohm'] / w['coils_per_phase'], 3),
                air_gap_mm=float(P['gap_mm']), magnets=2 if row.topology == 'radial-dspm' else 0,
                converter='3 full H-bridges (bipolar)' if row.topology == 'radial-dspm' else
                '3 asymmetric half bridges (unipolar)',
                switches=12 if row.topology == 'radial-dspm' else 6)


def build(manager=None, which='rsrm', write=False):
    if which not in D.BUILDS:
        return dict(ok=False, refusal='which must be one of %s' % sorted(D.BUILDS))
    mgr = manager if manager is not None and (getattr(manager, 'objectTables', {}) or {}).get(
        'MotorDesignDefinition', {}).get(D.BUILDS[which]) is not None else _manager()
    parts, jigs, units, steps = (D.RSRM_PARTS, D.RSRM_JIGS, D.RSRM_UNITS, D.RSRM_STEPS) if which == 'rsrm' else \
        (D.DSPM_PARTS, D.DSPM_JIGS, D.DSPM_UNITS, D.DSPM_STEPS)
    num = numbers(mgr, D.BUILDS[which])
    out = dict(ok=True, build='srx-%s-h1' % which, design=D.BUILDS[which], numbers=num)
    out['steps'] = [dict(seq=i + 1, **s) for i, s in enumerate(steps)]
    out['step_checks'] = CB.step_checks(steps, jigs, units)
    out['jigs'] = jigs
    out['bom'] = CB.bom(parts)
    for r in out['bom']:
        if r['part'] == 'magnet-wire':
            r['length_m'] = num.get('wire_length_m')
        if r['part'] in ('stator-lamination', 'rotor-lamination') and num.get('sheets_per_stack'):
            r['qty'] = num['sheets_per_stack'] * (num['stacks'] if r['part'] == 'stator-lamination' else 1)
    out['feasibility'] = CB.feasibility(steps, parts, D.ACTORS, D.MACHINES)
    if num.get('sheets_per_stack'):
        n_sh = num['sheets_per_stack'] * (num['stacks'] + 1)
        for a in out['feasibility'].values():
            a['dominant_labour'] = ('%d sheets cut and filed to the template by hand (no step time is cited); a '
                                    'laser / waterjet route takes it to a bought or shared-machine part' % n_sh)
    out['gaps'] = sorted({c for j in jigs for c in j['checks'] if c.startswith('GAP')} |
                         {p['note'] for p in parts if str(p.get('note', '')).startswith('GAP')} |
                         {'PLA end caps, sleeve and bobbins: the material rows hold no creep or fatigue data, so the '
                          'bearing seats\' and the case\'s sustained-load life is unproven'})
    out['verdict'] = dict(design_rated='error' not in num and num.get('ok'),
                          jigs_paired=all(c['ok'] for c in out['step_checks']),
                          one_person_two_hands=all(s['hands'] <= 2 for s in steps))
    out['ok'] = all(v is True for v in out['verdict'].values())
    out['evidence'] = 'simulated / derived; nothing built or measured'
    if write and manager is not None:
        out['rows'] = CB.write_rows(manager, out['build'], units, steps, prefix='motor-build', prov=D.PROV,
                                    arc='srx', orientation='rear end cap down')
    return out


def motor_build(manager=None, which='', write=''):
    """the motors-motor-build analysis (blank parameters restored)"""
    return build(manager, which or 'rsrm', write=str(write).strip().lower() in ('1', 'true', 'yes'))
