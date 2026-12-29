"""
@module motors.custom.motor_engine

Arc mdg (mdg-1, Dustin 2026-12-27: "independent engines for the 3"): the MOTOR engine of the mechanical drive generator.
Whatever the family, a motor is asked the same way and answers in one shape (the fields of MechanicalMotorCandidate), so
nothing downstream has to know which family it is looking at. It knows nothing of gears or encoders.

  open_motor(manager, design, conditions, patch, detail, winding) -> (result, ask, None) | (None, None, why)
    conditions  {thermal (a heat path, as a drive unit's thermal_json), cooling (a case name in it), bus_v}
    patch       design params to change, as a MotorVariantAxis option patch
    detail      card  = analytic, copper heat only, seconds
                field = 2-D saturating field, steel loss counted, under a minute
    winding     {} = the one the design states; {'copper_share', 'design_speed_rad_s'} = as many turns as the bus allows
                there (field only)
    ask(torque_nm, speed_rad_s) -> what that operating point takes: current, the speed the bus still reaches at that
                torque, the torque heat allows there (either argument may be None)

A family joins by a MechanicalMotorGenerator row (status built, model_ref). A design whose family has none, or one
that is not joined yet, is refused by name, never approximated.

@consumers motors.custom.drive_couplings, motors.drive_interconnect_seed (analysis motors-engine-motor)
"""
import importlib
import json

def generators(manager=None):
    """the MechanicalMotorGenerator rows by topology: live rows over the seeds"""
    from motors.drive_interconnect_seed import SEED_MOTOR_GENERATORS
    out = {r['topology']: dict(r) for r in SEED_MOTOR_GENERATORS}
    for r in ((getattr(manager, 'objectTables', {}) or {}).get('MechanicalMotorGenerator', {}) or {}).values() \
            if manager is not None else ():
        out[r.topology] = {k: getattr(r, k) for k in ('name', 'label', 'topology', 'motor_kind', 'model_ref',
                                                      'own_model', 'status', 'basis', 'details_json',
                                                      'stator_tooth_generators_json', 'parameters_json')}
    return out

#: every result carries exactly these; a value nobody can give is None and is named in gaps
FIELDS = ('design', 'topology', 'model', 'detail', 'status', 'conditions', 'dims', 'masses', 'rotor_inertia_kg_m2',
          'materials', 'winding', 'limits', 'curve', 'gaps', 'basis')
POINT = ('speed_rad_s', 'continuous_torque_nm', 'limited_by', 'current_a_peak', 'heat_w', 'efficiency', 'peak_torque_nm')


def unit_conditions(manager, unit, bus_v=None, cooling=''):
    """(conditions, motor design, None) as a drive unit row gives them, or (None, None, why)"""
    from motors.custom import spm_radial as S
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit)
    if U is None:
        return None, None, 'no MechanicalDriveUnitDefinition %r' % unit
    T = S._j(U.get('thermal_json'))
    if not T:
        return None, None, '%r holds no thermal_json' % unit
    names = [c['name'] for c in T['cooling']]
    cooling = cooling or next((c for c in names if 'fins' in c), names[0])      # fins are always fitted
    return dict(thermal=T, cooling=cooling, bus_v=bus_v), U['motor_design_ref'], None


def open_motor(manager, design, conditions, patch=None, detail='card', winding=None):
    from motors.custom import spm_radial as S
    row = S.named(manager, 'MotorDesignDefinition', design)
    if row is None:
        return None, None, 'no MotorDesignDefinition %r' % design
    gens = generators(manager)
    gen = gens.get(row.get('topology'))
    built = sorted(t for t, g in gens.items() if g['status'] == 'built')
    if gen is None:
        return None, None, 'no motor model behind the engine yet for topology %r; have %s' % (row.get('topology'), built)
    if gen['status'] != 'built':
        return None, None, 'motor generator %s is %s: %s (own model: %s); have %s' % (
            gen['name'], gen['status'], gen['basis'], gen['own_model'], built)
    details = json.loads(gen.get('details_json') or '[]')         # the levels of detail a kind answers at: its row
    if detail not in details:
        return None, None, 'detail is %s for %s, not %r' % (' or '.join(details), gen['name'], detail)
    if conditions['cooling'] not in [c['name'] for c in conditions['thermal']['cooling']]:
        return None, None, 'no cooling case %r' % conditions['cooling']
    mod, fn = gen['model_ref'].split(':')
    res, ask, why = getattr(importlib.import_module(mod), fn)(manager, row, conditions, patch or {}, detail, winding or {})
    if why:
        return None, None, why
    T = conditions['thermal']
    # a model that uses its own heat path says so in conditions_own: those values are the ones that applied
    res.update(design=design, topology=row['topology'], detail=detail, patch=patch or {}, conditions=dict(dict(
        cooling=conditions['cooling'], bus_v=conditions['bus_v'], limit_c=T['limit_c'], ambient_c=T['ambient_c'],
        case_d_mm=T['case_d_mm'], case_l_mm=T['case_l_mm']), **res.pop('conditions_own', {})))
    bad = [f for f in FIELDS if f not in res] + ['curve.' + f for p in res['curve'] for f in POINT if f not in p]
    if bad:
        raise ValueError('%s leaves out %s' % (gen['model_ref'], sorted(set(bad))))
    return res, ask, None


def write_candidate(manager, res, name, request=''):
    """one MechanicalMotorCandidate row per name: written, or its values replaced"""
    from motors.objects.drive_unit.MechanicalMotorCandidate import MechanicalMotorCandidate
    vals = dict(design_ref=res['design'], request_ref=request, topology=res['topology'], model_ref=res['model'],
                detail=res['detail'], status=res['status'], rotor_inertia_kg_m2=res['rotor_inertia_kg_m2'],
                basis=res['basis'], is_prior=False, provenance_id='mdg-1',
                **{k + '_json': json.dumps(res[k], default=float) for k in ('patch', 'conditions', 'dims', 'masses',
                                                                           'materials', 'winding', 'limits', 'curve',
                                                                           'gaps')})
    row = next((r for r in manager.objectTables.get('MechanicalMotorCandidate', {}).values() if r.name == name), None)
    if row is None:
        MechanicalMotorCandidate(name=name, manager=manager, **vals)
        return 'created'
    for k, v in vals.items():
        setattr(row, k, v)
    return 'updated'


def motor_analysis(manager=None, unit='', motor_design='', patch='', detail='', cooling='', bus_v='', torque_nm='',
                   speed_rad_s='', copper_share='', design_speed_rad_s='', save_as='', **_):
    """analysis motors-engine-motor"""
    from motors.custom import spm_radial as S
    cond, own, why = unit_conditions(manager, unit or 'mdu-yh-jm1', None, cooling)
    if why:
        return dict(ok=False, refusal=why)
    design = motor_design or own
    row = S.named(manager, 'MotorDesignDefinition', design)
    cond['bus_v'] = float(bus_v) if bus_v else S._j((row or {}).get('drive_json')).get('bus_v')
    if bool(copper_share) != bool(design_speed_rad_s):
        return dict(ok=False, refusal='a free winding needs both copper_share and design_speed_rad_s')
    wind = dict(copper_share=float(copper_share), design_speed_rad_s=float(design_speed_rad_s)) if copper_share else {}
    res, ask, why = open_motor(manager, design, cond, S._j(patch) if patch else {}, detail or 'card', wind)
    if why:
        return dict(ok=False, refusal=why)
    out = dict(ok=True, **res)
    if torque_nm or speed_rad_s:
        out['asked'] = ask(float(torque_nm) if torque_nm else None, float(speed_rad_s) if speed_rad_s else None)
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        out['written'] = write_candidate(manager, res, save_as)
    return out
