"""
@module motors.custom.motor_material_search

Arc mdg (Dustin 2026-12-28: "identify common motor searches vs specific motor searches, and have engines for both,
common would be materials for specific purposes"). The COMMON motor search: materials by role, for a purpose, on any
kind of motor the motor engine answers for.

  purpose   a MechanicalDrivePurpose row: what the drive is for (confirmed or asserted), pointing at the
            MechanicalDriveRequest rows that put numbers on it. The request is what is optimised against; the purpose is
            what a larger assembly looks up.
  roles     MechanicalMotorMaterialRole rows. For the motor's topology each names the MotorVariantAxis row whose
            options are the choices; an option is a patch onto the design, with its availability.
  search    every combination of one option per role. Each is opened in the motor engine (motors.custom.motor_engine,
            so any kind that has joined it) with the unit's own gearbox, case and cooling, and asked at every duty
            point of the request, seen at the motor shaft:
              continuous point (no duration):  margin = torque heat allows there / torque asked
              timed point:                     the driver must reach the current; heat over the duration is not modelled
              every point with a speed:        the bus must still reach that speed at that torque
            status  ok | not-met (a point, or the material policy) | unknown (a number missing) | refused (the model
            says why). Nothing is dropped. Listed best margin first; the combinations no other one beats on margin,
            sourcing and magnet mass are marked non_dominated.

This search never reads the motor's geometry: shape belongs to the searches specific to a kind of motor.

@consumers motors.drive_interconnect_seed (analyses motors-material-search, motors-purpose-solutions)
"""
import itertools
import json

from polariNoCode.analysis_calls import read_only

#: least open first: a combination is as open as its least open choice (motor_variant._shared.AVAILABILITY)
OPENNESS = ('unknown', 'commercial', 'open-buy', 'recycled', 'open-make')


def _axis(manager, name):
    """a MotorVariantAxis row by name: live, else any motor kind's seeds"""
    from motors.custom import spm_radial as S
    r = S._row(manager, 'MotorVariantAxis', name)
    if r is None:
        from motors.spm_radial_seed import SEED_SPM_VARIANT_AXES
        from motors.custom.axf_variants import SEED_AXF_VARIANT_AXES
        r = next((dict(a) for a in list(SEED_SPM_VARIANT_AXES) + list(SEED_AXF_VARIANT_AXES) if a['name'] == name), None)
    return r


def _rows(manager, cls, seeds):
    from motors.custom import spm_radial as S
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) if manager is not None else {}
    return [S.named(manager, cls, getattr(r, 'name', '')) for r in (t or {}).values()] or [dict(r) for r in seeds]


def roles_for(manager, topology, want=()):
    """([{role, axis, options}], [{role, why}]) for one motor topology: the roles it has choices for, and the ones it
    does not with the reason"""
    from motors import drive_interconnect_seed as D
    from motors.custom import spm_radial as S
    have, lack = [], []
    for r in sorted(_rows(manager, 'MechanicalMotorMaterialRole', D.SEED_MOTOR_MATERIAL_ROLES), key=lambda r: r['name']):
        if want and r['role'] not in want:
            continue
        axis = S._j(r['axes_json']).get(topology)
        if not axis:
            lack.append(dict(role=r['role'], why=S._j(r['not_mapped_json']).get(topology) or 'not mapped for %s' % topology))
            continue
        a = _axis(manager, axis)
        if a is None:
            lack.append(dict(role=r['role'], why='no MotorVariantAxis %r' % axis))
            continue
        have.append(dict(role=r['role'], axis=axis, default=a.get('default_option'), options=S._j(a['options_json'])))
    return have, lack


def _purpose(manager, purpose, unit_request, request):
    from motors.custom import spm_radial as S
    p = S.named(manager, 'MechanicalDrivePurpose', purpose)
    if p is None:
        return None, None, 'no MechanicalDrivePurpose %r' % purpose
    refs = S._j(p['request_refs_json']) or []
    if not refs:
        return None, None, 'purpose %s has no request yet (%s): nothing to search against. Its numbers: %s' % (
            p['name'], p['standing'], p['numbers_from'])
    name = request or (unit_request if unit_request in refs else refs[0])
    if name not in refs:
        return None, None, 'request %r is not one of purpose %s: %s' % (name, p['name'], refs)
    R = S.named(manager, 'MechanicalDriveRequest', name)
    return (p, R, None) if R is not None else (None, None, 'no MechanicalDriveRequest %r' % name)


def _judge(motor, ask, points):
    """(status, why, margin, per point) of one opened motor against the request's duty points at the motor shaft"""
    per, why, margins, unknown = [], [], [], False
    for p, m in points:
        if m['torque'] is None:
            per.append(dict(point=p.get('point'), status='unknown', why='no torque stated, or the gears refuse it'))
            unknown = True
            continue
        a = ask(m['torque'], m['speed'])
        row = dict(point=p.get('point'), motor_torque_nm=m['torque'], motor_speed_rad_s=m['speed'],
                   current_a_peak=a['current_a_peak'], driver_ok=a['driver_ok'],
                   speed_reachable_rad_s=a['speed_reachable_rad_s'], heat_limited_torque_nm=a['heat_limited_torque_nm'])
        bad = []
        if a['driver_ok'] is None:                   # the model does not answer this point (a peak, or past its edge)
            unknown = True
            row['not_modelled'] = a.get('heat_note')
        if a['driver_ok'] is False:
            bad.append('needs %.3g A, over the driver' % a['current_a_peak'])
        if m['speed'] is not None and a['speed_reachable_rad_s'] is not None and a['speed_reachable_rad_s'] < m['speed'] * (
                1 - 1e-9):
            bad.append('the bus reaches %.4g rad/s, %.4g asked' % (a['speed_reachable_rad_s'], m['speed']))
        if p.get('seconds') is None:
            if a['heat_limited_torque_nm'] is None:
                unknown = True
                row['margin'] = None
            else:
                row['margin'] = a['heat_limited_torque_nm'] / m['torque']
                margins.append(row['margin'])
                if row['margin'] < 1 - 1e-9:
                    bad.append('heat allows %.4g N m, %.4g asked' % (a['heat_limited_torque_nm'], m['torque']))
        row['status'] = 'not-met' if bad else 'ok'
        if bad:
            why.append('%s: %s' % (p.get('point'), '; '.join(bad)))
        per.append(row)
    status = 'not-met' if why else 'unknown' if unknown or not margins else 'ok'
    return status, '; '.join(why), (min(margins) if margins else None), per


def material_search(manager=None, purpose='', unit='', request='', roles='', material_policy='', detail='', limit='',
                    save='', save_as='', **_):
    """analysis motors-material-search"""
    from motors.custom import drive_couplings as DC, motor_engine as ME, spm_radial as S
    unit, purpose = unit or 'mdu-yh-jm1', purpose or 'mdp-arm-drive-unit'
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit)
    if U is None:
        return dict(ok=False, refusal='no MechanicalDriveUnitDefinition %r' % unit)
    P, R, why = _purpose(manager, purpose, U.get('request_ref'), request)
    if why:
        return dict(ok=False, refusal=why)
    D = S.named(manager, 'MotorDesignDefinition', U['motor_design_ref'])
    if D is None:
        return dict(ok=False, refusal='no MotorDesignDefinition %r' % U['motor_design_ref'])
    want = [r.strip() for r in (roles or '').split(',') if r.strip()]
    have, lack = roles_for(manager, D['topology'], want)
    if not have:
        return dict(ok=False, refusal='no material role has choices for topology %r' % D['topology'], not_mapped=lack)
    card = S.drive_unit_card(manager, unit)
    if not card.get('ok'):
        return dict(ok=False, refusal=card.get('refusal'))
    stages, _sensing, why = S.unit_parts(manager, U)
    if why:
        return dict(ok=False, refusal=why)
    C, design, why = ME.unit_conditions(manager, unit, S._j(R.get('supply_json')).get('bus_v'), R.get('cooling'))
    if why:
        return dict(ok=False, refusal=why)
    policy = material_policy or P.get('material_policy') or R.get('material_policy') or 'reference-allowed'
    detail = detail or 'card'
    rows = []
    for combo in itertools.product(*[[dict(o, role=h['role']) for o in h['options']] for h in have]):
        patch = {}
        for o in combo:
            patch.update(o.get('patch') or {})
        avail = [o.get('availability') or 'unknown' for o in combo]
        row = dict(code='/'.join('%s=%s' % (o['role'], o['value']) for o in combo),
                   choices={o['role']: o['value'] for o in combo}, patch=patch, availability=avail,
                   least_open=min(avail, key=lambda a: OPENNESS.index(a) if a in OPENNESS else 0))
        motor, ask, why = ME.open_motor(manager, design, C, patch, detail)
        if why:
            rows.append(dict(row, status='refused', why=why, margin=None))
            continue
        ctx = dict(manager=manager, card=card, stages=stages, rated_rad_s=motor['limits']['rated_speed_rad_s'])
        points = [(p, DC._motor_side(ctx, p)) for p in S._j(R['duty_json'])]
        status, why, margin, per = _judge(motor, ask, points)
        ref_only = motor['materials'].get('reference_only')
        if motor['status'] not in ('ok', 'bound'):
            status, why = ('unknown' if motor['status'] == 'unknown' else 'refused'), why or 'the motor model answers %s' % \
                motor['status']
        if ref_only and policy == 'abundant-only':
            status, why = 'not-met', '; '.join(w for w in (why, 'material policy abundant-only: %s is reference only' %
                                                          motor['materials']['magnet']) if w)
        rows.append(dict(row, status=status, why=why, margin=margin, points=per, materials=motor['materials'],
                         magnet_kg=motor['masses'].get('magnet_kg'), active_kg=motor['masses'].get('active_kg'),
                         demag_margin=motor['limits'].get('demag_margin'), motor_status=motor['status']))
    ok = [r for r in rows if r['status'] == 'ok']
    for r in ok:
        r['non_dominated'] = not any(_beats(q, r) for q in ok)
    order = {'ok': 0, 'not-met': 1, 'unknown': 2, 'refused': 3}
    rows.sort(key=lambda r: (order.get(r['status'], 4), -(r['margin'] or 0.0)))
    counts = {}
    for r in rows:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    out = dict(ok=True, purpose=P['name'], standing=P['standing'], request=R['name'], unit=unit, motor_design=design,
               topology=D['topology'], material_policy=policy, detail=detail,
               roles=[dict(role=h['role'], axis=h['axis'], options=len(h['options'])) for h in have],
               roles_not_mapped=lack, optimise=S._j(P.get('optimise_json')), n=len(rows), counts=counts, rows=rows,
               basis='MODEL. Materials only: the geometry, gearbox, case and cooling are the unit\'s own. Margin = torque '
                     'heat allows at a continuous duty point over the torque asked there, worst point.')
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        i = int(float(save or 0))
        if i >= len(rows) or rows[i]['status'] == 'refused':
            return dict(ok=False, refusal='row %d holds no motor to save' % i)
        motor, _ask, why = ME.open_motor(manager, design, C, rows[i]['patch'], detail)
        out['written'] = ME.write_candidate(manager, motor, save_as, R['name'])
        saved = next(r for r in manager.objectTables['MechanicalMotorCandidate'].values() if r.name == save_as)
        saved.notes = json.dumps(dict(purpose=P['name'], code=rows[i]['code'], status=rows[i]['status'],
                                      margin=rows[i]['margin'], by='motors-material-search'))
    n = int(float(limit or 60))
    out.update(listed=min(n, len(rows)), not_listed=max(0, len(rows) - n), rows=rows[:n])
    return out


def _beats(q, r):
    """q is at least as good as r on margin, openness and magnet mass, and better on one"""
    def key(x):
        return (x['margin'] or 0.0, OPENNESS.index(x['least_open']) if x['least_open'] in OPENNESS else 0,
                -(x['magnet_kg'] or 0.0))
    a, b = key(q), key(r)
    return all(x >= y - 1e-12 for x, y in zip(a, b)) and any(x > y + 1e-12 for x, y in zip(a, b))


@read_only
def purpose_solutions(manager=None, purpose='', **_):
    """analysis motors-purpose-solutions: what a larger assembly looks up"""
    from motors import drive_interconnect_seed as D
    from motors.custom import spm_radial as S
    from motors.spm_radial_seed import SEED_DRIVE_UNITS
    ps = sorted(_rows(manager, 'MechanicalDrivePurpose', D.SEED_DRIVE_PURPOSES), key=lambda r: r['name'])
    if purpose:
        ps = [p for p in ps if p['name'] == purpose]
        if not ps:
            return dict(ok=False, refusal='no MechanicalDrivePurpose %r' % purpose)
    units = _rows(manager, 'MechanicalDriveUnitDefinition', SEED_DRIVE_UNITS)
    cands = [r for r in ((getattr(manager, 'objectTables', {}) or {}).get('MechanicalMotorCandidate', {}) or {}).values()] \
        if manager is not None else []
    out = []
    for p in ps:
        refs = S._j(p['request_refs_json']) or []
        saved = []
        for c in cands:
            note = S._j(getattr(c, 'notes', '') or '{}') if str(getattr(c, 'notes', '')).startswith('{') else {}
            if note.get('purpose') == p['name']:
                saved.append(dict(name=c.name, design=c.design_ref, request=c.request_ref, status=note.get('status'),
                                  margin=note.get('margin'), code=note.get('code')))
        out.append(dict(purpose=p['name'], label=p['label'], standing=p['standing'], standing_basis=p['standing_basis'],
                        status=p['status'], requests=refs, numbers_from=p['numbers_from'],
                        looked_up_by=p['looked_up_by'], optimise=S._j(p.get('optimise_json')),
                        drive_units=[dict(name=u['name'], request=u.get('request_ref'),
                                          reference_only=u.get('is_reference_only')) for u in units
                                     if u.get('request_ref') in refs],
                        motor_candidates=saved))
    return dict(ok=True, n=len(out), purposes=out, confirmed=[p['purpose'] for p in out if p['standing'] == 'confirmed'],
                asserted=[p['purpose'] for p in out if p['standing'] == 'asserted'])
