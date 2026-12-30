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


def _same_numbers(v):
    """a patch with every number as a float, whether it came as 8, 8.0 or '8.0' (a stored row returns text)"""
    if isinstance(v, dict):
        return {k: _same_numbers(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_same_numbers(x) for x in v]
    if isinstance(v, bool) or v is None:
        return v
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


def open_kept(manager, kept, design, conditions, patch):
    """a motor run that was simulated before and kept (a MechanicalMotorCandidate row's name, or the same values as
    a dict), answered without running the model again. It stands for THIS question only if it was made for the same
    design, supply and design changes: anything else is refused, not bent to fit.
    -> (result, ask, None) | (None, None, why)"""
    from motors.custom import spm_radial as S
    from motors.custom.motor_engine_card import _interp, _reach
    if isinstance(kept, str):
        row = S.named(manager, 'MechanicalMotorCandidate', kept)
        if row is None:
            return None, None, 'no MechanicalMotorCandidate %r' % kept
        res = dict(model=row['model_ref'], status=row['status'], design=row['design_ref'], topology=row['topology'],
                   detail=row['detail'], rotor_inertia_kg_m2=row['rotor_inertia_kg_m2'], basis=row['basis'],
                   **{k: S._j(row[k + '_json']) for k in ('patch', 'conditions', 'dims', 'masses', 'materials',
                                                         'winding', 'limits', 'curve', 'gaps')})
        name = kept
    else:
        res, name = json.loads(json.dumps(kept)), kept.get('kept_as') or 'a run given with the question'
    bad = [f for f in FIELDS if f not in res]
    if bad:
        return None, None, 'kept run %s leaves out %s' % (name, sorted(bad))
    if res['design'] != design:
        return None, None, 'kept run %s is of %s, not %s' % (name, res['design'], design)
    if conditions.get('bus_v') and res['conditions'].get('bus_v') != conditions['bus_v']:
        return None, None, 'kept run %s was made at %s V, not %s V' % (name, res['conditions'].get('bus_v'),
                                                                     conditions['bus_v'])
    if _same_numbers(res.get('patch') or {}) != _same_numbers(patch or {}):
        return None, None, 'kept run %s was made with design changes %s, not %s' % (
            name, json.dumps(res.get('patch') or {}, sort_keys=True), json.dumps(patch or {}, sort_keys=True))
    hold = res['limits'].get('hold') if isinstance(res['limits'].get('hold'), dict) else res.get('hold')
    if hold:
        res['hold'] = hold
    pts = res['curve']
    curve = [(p['speed_rad_s'], p['continuous_torque_nm']) for p in pts]
    res['basis'] = '%s; KEPT RUN %s, not simulated again' % (res['basis'], name)

    def ask(torque, w):
        if w == 0:
            cont = (hold or {}).get('hold_torque_worst_nm')
            within = None if torque is None or cont is None else torque <= cont * (1 + 1e-9)
            return dict(torque_nm=torque, speed_rad_s=0.0, current_a_peak=hold.get('current_a') if within else None,
                        driver_ok=True if within else None, speed_reachable_rad_s=0.0 if within else None,
                        heat_limited_torque_nm=cont, heat_note='held at rest, from the kept run' if cont is not None
                        else 'the kept run holds no answer at rest')
        if w is not None and 0 < w < curve[0][0] * (1 - 1e-9) and (hold or {}).get('hold_torque_worst_nm') is not None:
            # slower than the slowest simulated speed: no simulation there. Taken as no better than at rest at the
            # worst rotor angle (turning slowly shares the heat between the phases, so this is the low side), and
            # no better than the slowest simulated point
            cont = min(hold['hold_torque_worst_nm'], curve[0][1])
            within = None if torque is None else torque <= cont * (1 + 1e-9)
            return dict(torque_nm=torque, speed_rad_s=w, current_a_peak=hold.get('current_a') if within else None,
                        driver_ok=True if within else None, speed_reachable_rad_s=w if within else None,
                        heat_limited_torque_nm=cont,
                        heat_note='below the slowest simulated speed (%.4g rad/s): taken as what is held at rest at '
                                  'the worst rotor angle, the low side' % curve[0][0])
        inside = w is not None and curve[0][0] * (1 - 1e-9) <= w <= curve[-1][0] * (1 + 1e-9)
        cont = _interp(curve, w) if inside else None
        within = None if torque is None or cont is None else torque <= cont * (1 + 1e-9)
        near = min(pts, key=lambda p: abs(p['speed_rad_s'] - (w or 0.0)))
        return dict(torque_nm=torque, speed_rad_s=w, current_a_peak=near.get('current_a_peak') if within else None,
                    driver_ok=True if within else None,
                    speed_reachable_rad_s=_reach(curve, torque) if within else None, heat_limited_torque_nm=cont,
                    heat_note='the kept run\'s continuous curve' if inside else
                    'no speed stated' if w is None else 'outside the kept run\'s speeds: not modelled')
    return res, ask, None


def _fill(patch, n, gap):
    """a position's patch with the count and the gap put in"""
    if isinstance(patch, dict):
        return {k: _fill(v, n, gap) for k, v in patch.items()}
    return n if patch == '<n>' else gap if patch == '<gap>' else patch


def open_gang(manager, design, conditions, count=1, cooling='', gap_mm=None, patch=None, detail='card', winding=None,
              kept=None, stagger='alike'):
    """several identical motors on one shaft, asked as ONE motor (Dustin 2026-12-28: ganging inside a drive unit, "as
    compact as possible while accounting for cooling differences"). How the units sit is a MechanicalMotorGangCooling
    row: the places a unit can have (all alike; or two ends and a middle) and what the motor's own model is told at
    each. One motor run per place; a unit in a cooler place carries more. kept: {place: a kept run} ('alone' for a
    single motor) answers a place from a run made before (open_kept) instead of running the model. Torque, heat and mass add up over the
    units; current is PER UNIT, each on its own driver. -> (result, ask, None) | (None, None, why)"""
    from motors.custom import spm_radial as S
    n = int(count or 1)
    kept = kept or {}
    if n == 1:
        if kept.get('alone'):
            return open_kept(manager, kept['alone'], design, conditions, patch or {})
        return open_motor(manager, design, conditions, patch, detail, winding)
    C = S.named(manager, 'MechanicalMotorGangCooling', cooling)
    if C is None:
        return None, None, 'no MechanicalMotorGangCooling %r for a gang of %d' % (cooling, n)
    gap = float(C['gap_mm'] if gap_mm in (None, '') else gap_mm)   # a stored row returns text
    places, left = [], n
    for P in S._j(C['positions_json']):
        k = left if P['count'] in ('all', 'rest') else min(int(P['count']), left)
        left -= k
        if k:
            places.append((P, k))
    if any(P['patch'] for P, _k in places) and detail not in S._j(C['details_json']):
        return None, None, 'gang cooling %s is answered at detail %s, not %r' % (
            C['name'], ' or '.join(S._j(C['details_json'])), detail)
    runs = []
    for P, k in places:
        here = dict(patch or {}, **_fill(P['patch'], n, gap))
        if kept.get(P['position']):
            r, a, why = open_kept(manager, kept[P['position']], design, conditions, here)
        else:
            r, a, why = open_motor(manager, design, conditions, here, detail, winding)
        if why:
            return None, None, '%s unit: %s' % (P['position'], why)
        runs.append((P['position'], k, r, a))
    res = json.loads(json.dumps(runs[0][2], default=float))
    for i, p in enumerate(res['curve']):
        each = [(pos, k, r['curve'][i]) for pos, k, r, _a in runs]
        p['units'] = [dict(position=pos, count=k, continuous_torque_nm=c['continuous_torque_nm'],
                           current_a_peak=c.get('current_a_peak'), hot_spot_c=c.get('hot_spot_c'),
                           limited_by=c.get('limited_by'), gang=c.get('gang')) for pos, k, c in each]
        for f in ('continuous_torque_nm', 'heat_w', 'peak_torque_nm'):
            v = [c.get(f) for _pos, _k, c in each]
            p[f] = None if any(x is None for x in v) else sum(k * x for (_pos, k, _c), x in zip(each, v))
        cur = [c.get('current_a_peak') for _pos, _k, c in each if c.get('current_a_peak') is not None]
        p['current_a_peak'] = max(cur) if cur else None
        p['limited_by'] = '; '.join('%s: %s' % (pos, c.get('limited_by')) for pos, _k, c in each)
    res['masses'] = {k: (n * v if isinstance(v, (int, float)) else v) for k, v in res['masses'].items()}
    L = res['dims'].get('length_over_end_turns_mm')
    res['dims'] = dict(res['dims'], unit_length_mm=L, gap_mm=gap,
                       length_over_end_turns_mm=n * L + (n - 1) * gap if L is not None and gap is not None else None)
    if res.get('rotor_inertia_kg_m2') is not None:
        res['rotor_inertia_kg_m2'] *= n
    top = max(res['curve'], key=lambda c: (c['continuous_torque_nm'] or 0.0) * c['speed_rad_s'])
    res['limits'] = dict(res['limits'], rated_speed_rad_s=top['speed_rad_s'])
    holds = [(pos, k, r.get('hold')) for pos, k, r, _a in runs]
    if all(h and h.get('ok') for _pos, _k, h in holds):
        from motors.custom import srm_standstill as SS
        each = [h for _p, k, h in holds for _ in range(k)]
        worst, mean, how = SS.gang_hold(each, stagger or 'alike')
        if worst is None:
            return None, None, how
        res['hold'] = dict(ok=True, hold_torque_worst_nm=worst, hold_torque_mean_nm=mean, rotor_stagger=stagger or 'alike',
                           copper_loss_w=sum(k * h['copper_loss_w'] for _p, k, h in holds),
                           units=[dict(position=pos, count=k, hold_torque_worst_nm=h['hold_torque_worst_nm'],
                                       current_a=h['current_a'], limited_by=h['limited_by']) for pos, k, h in holds],
                           basis=how + '; ' + holds[0][2]['basis'], not_modelled=holds[0][2]['not_modelled'])
    elif any(h for _pos, _k, h in holds):
        res['hold'] = next(h for _pos, _k, h in holds if h and not h.get('ok')) if any(
            h and not h.get('ok') for _pos, _k, h in holds) else None
    res['gang'] = dict(count=n, cooling=C['name'], gap_mm=gap, drivers=n, current='per unit, one driver each',
                       positions=[dict(position=pos, count=k) for pos, k, _r, _a in runs], basis=C['basis'])
    res['gaps'] = list(res['gaps']) + S._j(C['not_modelled_json'])
    res['basis'] += '; GANG of %d, %s' % (n, C['label'])

    def gang_ask(torque, w):
        """the gang at one point: each place carries its share of the torque in proportion to what it can hold"""
        if w == 0 and (res.get('hold') or {}).get('ok'):
            cont = res['hold']['hold_torque_worst_nm']
            within = None if torque is None else torque <= cont * (1 + 1e-9)
            cur = [u['current_a'] for u in res['hold']['units']]
            return dict(torque_nm=torque, speed_rad_s=0.0, current_a_peak=max(cur) if within else None,
                        driver_ok=True if within else None, speed_reachable_rad_s=0.0 if within else None,
                        heat_limited_torque_nm=cont, heat_note='held at rest: ' + res['hold']['basis'])
        caps = [(k, a(None, w)) for _pos, k, _r, a in runs]
        if (w is not None and w > 0 and (res.get('hold') or {}).get('ok')
                and all('below the slowest' in (c.get('heat_note') or '') for _k, c in caps)):
            # every motor answered from its hold at rest: the gang's own hold (rotors alike or spread) stands in,
            # never more than the units' slowest simulated points added
            cont = min(res['hold']['hold_torque_worst_nm'], sum(k * r_['curve'][0]['continuous_torque_nm']
                                                                for _p, k, r_, _a in runs))
            within = None if torque is None else torque <= cont * (1 + 1e-9)
            return dict(torque_nm=torque, speed_rad_s=w, driver_ok=True if within else None,
                        current_a_peak=max(u['current_a'] for u in res['hold']['units']) if within else None,
                        speed_reachable_rad_s=w if within else None, heat_limited_torque_nm=cont,
                        heat_note=caps[0][1]['heat_note'] + '; ' + res['hold']['basis'])
        total = None if any(c.get('heat_limited_torque_nm') is None for _k, c in caps) else sum(
            k * c['heat_limited_torque_nm'] for k, c in caps)
        out = None
        for (k, c), (_pos, _k, _r, a) in zip(caps, runs):
            share = None if torque is None else torque / n if not total else torque * c['heat_limited_torque_nm'] / total
            one = a(share, w)
            if out is None:
                out = dict(one)
                continue
            for f in ('current_a_peak', 'speed_reachable_rad_s'):        # the worst place decides
                pick = max if f == 'current_a_peak' else min
                out[f] = None if one.get(f) is None or out.get(f) is None else pick(out[f], one[f])
            out['driver_ok'] = None if one.get('driver_ok') is None or out.get('driver_ok') is None else (
                one['driver_ok'] and out['driver_ok'])
        out.update(torque_nm=torque, heat_limited_torque_nm=total)
        return out
    return res, gang_ask, None


def write_candidate(manager, res, name, request=''):
    """one MechanicalMotorCandidate row per name: written, or its values replaced"""
    from motors.objects.drive_unit.MechanicalMotorCandidate import MechanicalMotorCandidate
    vals = dict(design_ref=res['design'], request_ref=request, topology=res['topology'], model_ref=res['model'],
                detail=res['detail'], status=res['status'], rotor_inertia_kg_m2=res['rotor_inertia_kg_m2'],
                basis=res['basis'], is_prior=False, provenance_id='mdg-1',
                **{k + '_json': json.dumps(dict(res[k], hold=res['hold']) if k == 'limits' and res.get('hold') else
                                           res[k], default=float)
                   for k in ('patch', 'conditions', 'dims', 'masses', 'materials', 'winding', 'limits', 'curve',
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
