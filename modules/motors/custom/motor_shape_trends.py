"""
@module motors.custom.motor_shape_trends

Arc mdg (Dustin 2026-12-28: searches "specific to particular motors would be tracking trends of manipulation leading
to better results in particular use cases and maybe manipulation of geometries/math-shapes specific to a engine
type"). The SPECIFIC motor search, first step: trends.

  what moves   the MechanicalMotorShapeParameter rows of the motor's kind (a number in the design row each).
  where        one design (a drive unit's motor, with an optional patch such as another magnet), one use case
               (MechanicalDrivePurpose -> its MechanicalDriveRequest), one motor engine detail.
  how          each number is moved by a share h down and up, the motor opened again in the motor engine and judged
               at the request exactly as the common search judges it (motor_material_search._judge):
                   S = (ln r+ - ln r-) / (ln(1 + h) - ln(1 - h))
               with r the continuous torque margin. check='yes' repeats at h / 2; two answers further apart than 0.1
               are marked noisy. A number the detail's model does not see (by its row, or because nothing
               at all moved) is marked not-seen, not zero.
  direction    raise (S > 0), lower (S < 0), none; peak-here when both moves make it worse.
  kept         one MechanicalMotorShapeTrend row per unit, purpose, parameter, detail and base patch.

A trend holds only near the design it was taken at. It says which way to go next, not how far.

@consumers motors.drive_interconnect_seed (analyses motors-shape-trends, motors-shape-trends-kept)
"""
import json
import math

from polariNoCode.analysis_calls import read_only

QUANTITY = 'continuous torque margin at the worst continuous duty point'
#: KNOBS of the method (the analysis inputs override the first; the others are what the words in the row mean)
STEP, NOISY, FLAT = 0.05, 0.1, 1e-4
OTHERS = (('magnet_kg', 'masses', 'magnet_kg'), ('active_kg', 'masses', 'active_kg'),
          ('no_load_speed_rad_s', 'limits', 'no_load_speed_rad_s'), ('demag_margin', 'limits', 'demag_margin'),
          ('rotor_inertia_kg_m2', None, 'rotor_inertia_kg_m2'))


def parameters_for(manager, topology, want=()):
    from motors import drive_interconnect_seed as D
    from motors.custom import motor_material_search as MS
    rows = [r for r in MS._rows(manager, 'MechanicalMotorShapeParameter', D.SEED_MOTOR_SHAPE_PARAMETERS)
            if r['topology'] == topology and (not want or r['key'] in want)]
    return sorted(rows, key=lambda r: r['name'])


def _get(P, path):
    for k in path.split('.'):
        if not isinstance(P, dict) or k not in P:
            return None
        P = P[k]
    return P


def _set(path, value):
    out = value
    for k in reversed(path.split('.')):
        out = {k: out}
    return out


def _deep(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = _deep(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _run(ctx, patch):
    """one motor engine run judged at the request: {margin, others} or {why}"""
    from motors.custom import drive_couplings as DC, motor_engine as ME, motor_material_search as MS, spm_radial as S
    ctx['runs'] += 1
    try:
        motor, ask, why = ME.open_motor(ctx['manager'], ctx['design'], ctx['C'], patch, ctx['detail'])
    except Exception as e:                           # noqa: BLE001 - a shape the model cannot hold is a refused trend
        return dict(why='%s: %s' % (type(e).__name__, e))
    if why:
        return dict(why=why)
    c = dict(manager=ctx['manager'], card=ctx['card'], stages=ctx['stages'],
             rated_rad_s=motor['limits']['rated_speed_rad_s'])
    _st, _why, margin, _per = MS._judge(motor, ask, [(p, DC._motor_side(c, p)) for p in S._j(ctx['R']['duty_json'])])
    others = {k: (motor[g] if a is None else (motor.get(a) or {}).get(g)) for k, a, g in OTHERS for a, g in ((a, g),)}
    return dict(margin=margin, others=others)


def _slope(lo, hi, h):
    if lo is None or hi is None or lo <= 0 or hi <= 0:
        return None
    return (math.log(hi) - math.log(lo)) / (math.log(1 + h) - math.log(1 - h))


def _trend(ctx, par, base, h, check):
    x0 = _get(ctx['P'], par['path'])
    if x0 is None and par['default_from']:           # stated beside the design: the unit thermal row
        x0 = ctx['C']['thermal'].get(par['path'].split('.')[-1])
    row = dict(parameter=par['key'], parameter_ref=par['name'], path=par['path'], label=par['label'],
               unit=par['unit'], trades=par['trades'], base_value=x0, step=h, base_result=base.get('margin'))
    if ctx['detail'] not in json.loads(par['seen_by_json']):
        return dict(row, status='not-seen', direction='unknown', sensitivity=None, others={},
                    why='the %s model does not see this number (seen by: %s)' % (
                        ctx['detail'], ', '.join(json.loads(par['seen_by_json']))))
    if not isinstance(x0, (int, float)) or isinstance(x0, bool) or x0 <= 0:
        return dict(row, status='unknown', direction='unknown', sensitivity=None, others={},
                    why='the design states no %s%s' % (par['path'], '; ' + par['default_from'] if par['default_from']
                                                       else ''))

    def at(f):
        return _run(ctx, _deep(ctx['patch'], _set(par['path'], x0 * f)))
    lo, hi = at(1 - h), at(1 + h)
    bad = lo.get('why') or hi.get('why')
    if bad:
        return dict(row, status='refused', direction='unknown', sensitivity=None, others={}, why=bad,
                    result_lower=lo.get('margin'), result_higher=hi.get('margin'))
    s = _slope(lo['margin'], hi['margin'], h)
    row.update(result_lower=lo['margin'], result_higher=hi['margin'], sensitivity=s,
               others={k: _slope(lo['others'].get(k), hi['others'].get(k), h) for k in lo['others']})
    if s is None:
        return dict(row, status='unknown', direction='unknown', why='no margin at one of the two moves')
    b = base.get('margin')
    if lo['margin'] == hi['margin'] == b and lo['others'] == hi['others']:
        return dict(row, status='not-seen', direction='unknown', sensitivity=None, others={},
                    why='nothing in the %s model moved with this number' % ctx['detail'])
    if b and lo['margin'] < b * (1 - FLAT) and hi['margin'] < b * (1 - FLAT):
        return dict(row, status='ok', direction='peak-here', why='both moves lower the result')
    row.update(status='ok', why='', direction='none' if abs(s) < FLAT else 'raise' if s > 0 else 'lower')
    if check:
        lo2, hi2 = at(1 - h / 2), at(1 + h / 2)
        s2 = None if lo2.get('why') or hi2.get('why') else _slope(lo2['margin'], hi2['margin'], h / 2)
        row['sensitivity_half_step'] = s2
        if s2 is None or abs(s2 - s) > NOISY:
            row.update(status='noisy', why='half the step gives %s' % ('no answer' if s2 is None else '%.3f' % s2))
    return row


def shape_trends(manager=None, purpose='', unit='', request='', parameters='', patch='', step='', check='', detail='',
                 write='', **_):
    """analysis motors-shape-trends"""
    from motors.custom import motor_engine as ME, motor_material_search as MS, spm_radial as S
    unit, purpose, detail = unit or 'mdu-yh-jm1', purpose or 'mdp-arm-drive-unit', detail or 'card'
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit)
    if U is None:
        return dict(ok=False, refusal='no MechanicalDriveUnitDefinition %r' % unit)
    Pp, R, why = MS._purpose(manager, purpose, U.get('request_ref'), request)
    if why:
        return dict(ok=False, refusal=why)
    D = S.named(manager, 'MotorDesignDefinition', U['motor_design_ref'])
    want = [p.strip() for p in (parameters or '').split(',') if p.strip()]
    pars = parameters_for(manager, D['topology'], want)
    if not pars:
        return dict(ok=False, refusal='no MechanicalMotorShapeParameter rows for topology %r%s' % (
            D['topology'], ' matching %s' % want if want else ''))
    try:
        base_patch = json.loads(patch) if patch else {}
    except ValueError as e:
        return dict(ok=False, refusal='patch is not JSON: %s' % e)
    card = S.drive_unit_card(manager, unit)
    if not card.get('ok'):
        return dict(ok=False, refusal=card.get('refusal'))
    stages, _sens, why = S.unit_parts(manager, U)
    if why:
        return dict(ok=False, refusal=why)
    C, design, why = ME.unit_conditions(manager, unit, S._j(R.get('supply_json')).get('bus_v'), R.get('cooling'))
    if why:
        return dict(ok=False, refusal=why)
    h = float(step or STEP)
    if not 0 < h < 0.5:
        return dict(ok=False, refusal='step is a share between 0 and 0.5, not %r' % step)
    P = S._scale(S._j(D['params_json']), base_patch)
    ctx = dict(manager=manager, design=design, C=C, detail=detail, card=card, stages=stages, R=R, patch=base_patch,
               P=P, runs=0)
    base = _run(ctx, base_patch)
    if base.get('why'):
        return dict(ok=False, refusal='the base design is refused: %s' % base['why'])
    rows = [_trend(ctx, p, base, h, (check or 'yes') == 'yes') for p in pars]
    rows.sort(key=lambda r: -abs(r['sensitivity'] or 0.0))
    out = dict(ok=True, purpose=Pp['name'], standing=Pp['standing'], request=R['name'], unit=unit, design=design,
               topology=D['topology'], detail=detail, base_patch=base_patch, quantity=QUANTITY,
               base_result=base['margin'], step=h, runs=ctx['runs'], n=len(rows), trends=rows,
               next=_next(rows),
               basis='MODEL. Each trend holds near this design, for this request and this model detail only.')
    if (write or 'yes') == 'yes' and manager is not None:
        tag = '' if not base_patch else '-' + '-'.join(str(v).replace('opt-', '') for v in base_patch.values()
                                                       if isinstance(v, str))[:40]
        out['written'] = [_keep(manager, out, r, 'mmt-%s-%s-%s-%s%s' % (
            unit.replace('mdu-', ''), Pp['name'].replace('mdp-', ''), r['parameter'], detail, tag)) for r in rows]
    return out


def _next(rows):
    """the manipulation the trends suggest: the strongest clean one"""
    good = [r for r in rows if r['status'] == 'ok' and r['direction'] in ('raise', 'lower')]
    if not good:
        return None
    r = good[0]
    return dict(parameter=r['parameter'], direction=r['direction'], sensitivity=r['sensitivity'], trades=r['trades'],
                note='which way, not how far: follow it with a search over this number')


def _keep(manager, out, r, name):
    from motors.objects.drive_unit.MechanicalMotorShapeTrend import MechanicalMotorShapeTrend
    vals = dict(topology=out['topology'], parameter_ref=r['parameter_ref'], purpose_ref=out['purpose'],
                request_ref=out['request'], unit_ref=out['unit'], design_ref=out['design'],
                base_patch_json=json.dumps(out['base_patch']), detail=out['detail'], quantity=QUANTITY,
                base_value=r['base_value'], step=r['step'], base_result=r['base_result'],
                result_lower=r.get('result_lower'), result_higher=r.get('result_higher'),
                sensitivity=r['sensitivity'], direction=r['direction'], status=r['status'], why=r.get('why') or '',
                others_json=json.dumps(r.get('others') or {}), runs=out['runs'], basis=out['basis'], is_prior=False,
                provenance_id='mdg-5')
    row = next((x for x in manager.objectTables.setdefault('MechanicalMotorShapeTrend', {}).values()
                if x.name == name), None)
    if row is None:
        MechanicalMotorShapeTrend(name=name, manager=manager, **vals)
        return dict(name=name, did='created')
    for k, v in vals.items():
        setattr(row, k, v)
    return dict(name=name, did='updated')


@read_only
def trends_kept(manager=None, purpose='', topology='', unit='', **_):
    """analysis motors-shape-trends-kept"""
    t = (getattr(manager, 'objectTables', {}) or {}).get('MechanicalMotorShapeTrend', {}) if manager is not None else {}
    f = ('name', 'topology', 'parameter_ref', 'purpose_ref', 'request_ref', 'unit_ref', 'design_ref', 'base_patch_json',
         'detail', 'base_value', 'step', 'base_result', 'sensitivity', 'direction', 'status', 'why')
    rows = [{k: getattr(r, k, None) for k in f} for r in (t or {}).values()]
    rows = [r for r in rows if (not purpose or r['purpose_ref'] == purpose) and (
        not topology or r['topology'] == topology) and (not unit or r['unit_ref'] == unit)]
    rows.sort(key=lambda r: -abs(r['sensitivity'] or 0.0))
    groups = {}
    for r in rows:
        groups.setdefault((r['purpose_ref'], r['unit_ref'], r['detail'], r['base_patch_json']), []).append(r)
    nxt = []
    for (p, u, d, b), g in sorted(groups.items()):
        good = [r for r in g if r['status'] == 'ok' and r['direction'] in ('raise', 'lower')]
        nxt.append(dict(purpose=p, unit=u, detail=d, base_patch=json.loads(b or '{}'), trends=len(g),
                        next=dict(parameter_ref=good[0]['parameter_ref'], direction=good[0]['direction'],
                                  sensitivity=good[0]['sensitivity']) if good else None))
    return dict(ok=True, n=len(rows), trends=rows, next_by_use_case=nxt, quantity=QUANTITY)
