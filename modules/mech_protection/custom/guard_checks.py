"""
@module mech_protection.custom.guard_checks

mpr-1: machine fault protection as rows. Read-only checks; anything not stated is `unknown`, never a pass.

- guard_check: one guard against its own job.
    trip band     trip_low / trip_high from a test or a sizing analysis, with the source
    no trip       trip_low >= margin x normal_max (margin stated, >= 1): it must never go in normal running
    protects      trip_high (x path_factor) < the protected member's capacity: the guard goes first
    energy        energy absorbers only (event_energy_J stated): trip_low x stroke >= the fault energy
    detection     how a trip keeps the machine from running:
                  - a sacrificial guard that does not cut the energy itself (shear pin, crush fuse, burst disc)
                    needs a stopping channel: coded break-wire in the hardware enable loop, an auxiliary contact in
                    the loop, a geometry lock, or a motion-mismatch check; 'inherent' and 'none' are refused
                  - motion-mismatch lives in firmware: needs-check, and it leans on the watchdog / timeout
                    techniques (firmwarefaults) because a hung controller detects nothing
                  - an auto-resetting guard with only 'inherent' detection hides repeated trips: needs-check
    state         tripped -> fails (replace / reset before running)
    folds         a folded crush fuse's unit through material_origami's unit check, when that module is present
- path_check: every guard on one load path, in the path's unit (guard value x path_factor; a different unit with no
  factor is unknown): bands must not overlap (otherwise the trip order is not certain), all below the weakest
  protected capacity, all above the highest normal value x its margin; a sacrificial guard that trips BELOW a
  resettable one is a needs-check (every overload would cost a part).
- shear_pin_size: nominal trip of a pin in n shear planes, F = n (pi d^2 / 4) tau_u, T = F r; or the diameter for a
  target torque, d = sqrt(4 T / (n pi tau_u r)). tau_u is the core material's shearStrength (or stated with its
  source). The result is NOMINAL: the scatter of a pin batch is not held, so a guard's trip band comes from tests.
"""
import math

from polariNoCode.analysis_calls import read_only

from mech_protection.objects.protection._shared import VERDICTS, loads

_STOPPING = ('break-wire', 'geometry-lock', 'motion-mismatch', 'contact')


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    live = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager is not None else []
    if live or cls != 'MechFaultGuardKind':
        return live
    from mech_protection.mech_protection_seed import SEED_GUARD_KINDS
    return SEED_GUARD_KINDS


def _by(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _pos(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


def _worst(vs):
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def _c(verdict, **kw):
    return dict(verdict=verdict, **{k: v for k, v in kw.items() if v is not None})


def _detection(kind, z):
    det = _g(z, 'detection') or 'none'
    allowed = loads(_g(kind, 'detections_json', '[]'), [])
    sacrificial = _g(kind, 'reset') == 'replace' and not _g(kind, 'stops_energy', False)
    if det == 'none':
        return _c('refused', detection=det, why='no detection: a tripped guard must keep the machine from running')
    if allowed and det not in allowed:
        return _c('refused', detection=det, allowed=allowed, why='%s cannot detect a %s trip' % (det, _g(kind, 'name')))
    if sacrificial and det not in _STOPPING:
        return _c('refused', detection=det, why='a spent %s does not stop the energy by itself (the drive keeps '
                                                'running): needs a break-wire, contact, geometry lock or motion check'
                                                % _g(kind, 'display_name'))
    if det == 'break-wire':
        ok = _pos(_g(z, 'coded_resistance_ohm')) and _g(z, 'in_enable_loop', False)
        return _c('passes' if ok else 'fails', detection=det, coded_resistance_ohm=_pos(_g(z, 'coded_resistance_ohm')),
                  in_enable_loop=bool(_g(z, 'in_enable_loop', False)),
                  why=None if ok else 'needs a coded resistance (a jumper reads ~0 ohm) wired in series in the '
                                      'hardware enable loop',
                  owed='the deflection at which the wire reliably parts, and no false trips, are tests owed')
    if det == 'contact':
        ok = bool(_g(z, 'in_enable_loop', False))
        return _c('passes' if ok else 'fails', detection=det,
                  why=None if ok else 'the auxiliary contact must open the hardware enable loop')
    if det == 'geometry-lock':
        note = _g(z, 'detection_note')
        return _c('passes' if note else 'fails', detection=det, note=note or None,
                  why=None if note else 'say how a spent guard keeps the machine from reaching its position')
    if det == 'motion-mismatch':
        return _c('needs-check', detection=det, firmware_techniques=['watchdog', 'timeout-fsm'],
                  why='firmware compares commanded and measured motion: it detects nothing if the controller hangs, '
                      'so it needs the watchdog and a timeout (firmwarefaults Technique rows) and a test')
    # inherent
    if _g(kind, 'reset') == 'auto':
        return _c('needs-check', detection=det, why='auto-resetting with no record: repeated trips go unseen (add a '
                                                     'contact or a trip counter)')
    return _c('passes', detection=det)


@read_only
def guard_check(manager=None, guard=''):
    """one protection device: trip band, never trips in normal running, trips before the member it protects, absorbs
    the fault energy (absorbers), stops the machine once tripped, and its state."""
    z = _by(manager, 'MechFaultGuard', guard)
    if z is None:
        return dict(guard=guard, verdict='unknown', why='no MechFaultGuard %r' % guard)
    kind = _by(manager, 'MechFaultGuardKind', _g(z, 'kind_ref'))
    if kind is None:
        return dict(guard=guard, verdict='unknown', why='no MechFaultGuardKind %r' % _g(z, 'kind_ref'))
    checks = {}
    lo, hi, src = _pos(_g(z, 'trip_low')), _pos(_g(z, 'trip_high')), _g(z, 'trip_source')
    if not (lo and hi and src):
        checks['trip_band'] = _c('unknown', why='trip band and its source (test / sizing) needed')
    else:
        checks['trip_band'] = _c('passes' if lo <= hi else 'fails', low=lo, high=hi, unit=_g(z, 'unit'), source=src)
    nmax, m = _pos(_g(z, 'normal_max')), _pos(_g(z, 'margin'))
    if lo is None or nmax is None or m is None:
        checks['no_trip'] = _c('unknown', why='trip_low, normal_max and margin needed')
    elif m < 1:
        checks['no_trip'] = _c('fails', margin=m, why='margin must be >= 1')
    else:
        checks['no_trip'] = _c('passes' if lo >= m * nmax else 'fails', trip_low=lo, needs=m * nmax,
                               why=None if lo >= m * nmax else 'it would trip in normal running')
    f = _pos(_g(z, 'path_factor')) or 1.0
    cap = _pos(_g(z, 'protected_capacity'))
    if hi is None or cap is None:
        checks['protects'] = _c('unknown', why='trip_high and protected_capacity needed')
    else:
        checks['protects'] = _c('passes' if hi * f < cap else 'fails', trip_high_path=hi * f, capacity=cap,
                                member=_g(z, 'protected_member') or None,
                                why=None if hi * f < cap else 'the protected member gives way before the guard trips')
    en = _pos(_g(z, 'event_energy_J'))
    if en is not None:
        st = _pos(_g(z, 'stroke_mm'))
        if lo is None or st is None or _g(z, 'unit') != 'N':
            checks['energy'] = _c('unknown', why='an energy check needs trip_low in N and stroke_mm')
        else:
            got = lo * st / 1000.0
            checks['energy'] = _c('passes' if got >= en else 'fails', absorbs_J=round(got, 6), event_J=en,
                                  model='trip_low x usable stroke (lower bound)',
                                  why=None if got >= en else 'bottoms out before the fault energy is absorbed')
    checks['detection'] = _detection(kind, z)
    state = _g(z, 'state') or 'unknown'
    checks['state'] = _c({'intact': 'passes', 'replaced': 'passes', 'tripped': 'fails'}.get(state, 'unknown'),
                         state=state, inspected_on=_g(z, 'inspected_on') or None,
                         why='tripped: replace or reset before running' if state == 'tripped' else None)
    if _g(z, 'unit_ref'):
        try:
            from material_origami.custom.assembly_checks import unit_check
        except ImportError:
            checks['unit_folds'] = _c('unknown', why='material_origami is not installed')
        else:
            checks['unit_folds'] = _c(unit_check(manager, _g(z, 'unit_ref'))['verdict'], unit=_g(z, 'unit_ref'))
    return dict(guard=guard, kind=_g(kind, 'name'), load_path=_g(z, 'load_path'), fault=_g(z, 'fault'),
                checks=checks, verdict=_worst([c['verdict'] for c in checks.values()]))


@read_only
def path_check(manager=None, load_path=''):
    """the guards on one load path together: trip order certain, all below the weakest member, none in normal
    running, and resettable guards ahead of sacrificial ones."""
    gs = [z for z in _rows(manager, 'MechFaultGuard') if _g(z, 'load_path') == load_path]
    if not gs:
        return dict(load_path=load_path, verdict='unknown', why='no guards on this path')
    bands, issues, unknown = [], [], []
    for z in gs:
        lo, hi = _pos(_g(z, 'trip_low')), _pos(_g(z, 'trip_high'))
        f = _pos(_g(z, 'path_factor'))
        if f is None:
            f = 1.0
        if lo is None or hi is None:
            unknown.append('%s: no trip band' % _g(z, 'name'))
            continue
        kind = _by(manager, 'MechFaultGuardKind', _g(z, 'kind_ref'))
        nm, m = _pos(_g(z, 'normal_max')), _pos(_g(z, 'margin'))
        bands.append(dict(guard=_g(z, 'name'), low=lo * f, high=hi * f, reset=_g(kind, 'reset') if kind else '?',
                          normal=nm * f * m if nm and m else None, capacity=_pos(_g(z, 'protected_capacity'))))
    units = {_g(z, 'unit') for z in gs if not _pos(_g(z, 'path_factor'))}
    if len(units) > 1:
        unknown.append('guards in different units (%s) with no path_factor' % ', '.join(sorted(units)))
    if unknown:
        return dict(load_path=load_path, verdict='unknown', missing=unknown)
    bands.sort(key=lambda b: b['low'])
    checks = {}
    over = [(a['guard'], b['guard']) for a, b in zip(bands, bands[1:]) if a['high'] >= b['low']]
    checks['order'] = _c('needs-check' if over else 'passes', order=[b['guard'] for b in bands], overlapping=over or None,
                         why='overlapping trip bands: which goes first is not certain' if over else None)
    caps = [b['capacity'] for b in bands if b['capacity']]
    if not caps:
        checks['below_capacity'] = _c('unknown', why='no protected capacity stated on the path')
    else:
        top = max(b['high'] for b in bands)
        checks['below_capacity'] = _c('passes' if top < min(caps) else 'fails', highest_trip=top, weakest=min(caps))
    norms = [b['normal'] for b in bands if b['normal']]
    if not norms:
        checks['above_normal'] = _c('unknown', why='no normal_max x margin stated on the path')
    else:
        checks['above_normal'] = _c('passes' if max(norms) <= bands[0]['low'] else 'fails',
                                    highest_normal_x_margin=max(norms), lowest_trip=bands[0]['low'])
    first_sac = next((i for i, b in enumerate(bands) if b['reset'] == 'replace'), None)
    later_reset = first_sac is not None and any(b['reset'] in ('auto', 'manual') for b in bands[first_sac + 1:])
    checks['resettable_first'] = _c('needs-check' if later_reset else 'passes',
                                    why='a sacrificial guard trips below a resettable one: every overload costs a '
                                        'part' if later_reset else None)
    return dict(load_path=load_path, guards=bands, checks=checks,
                verdict=_worst([c['verdict'] for c in checks.values()]))


def _tau(manager, material_ref, tau_MPa, tau_source):
    t = _pos(tau_MPa)
    if t is not None:
        return t, tau_source or 'stated (no source)', not tau_source
    if not material_ref:
        return None, 'material_ref or tau_u_MPa needed', False
    from materialsScience import material_view as mv
    hit = mv.value(manager, material_ref, 'shearStrength')
    if hit is None or hit.get('value') is None:
        return None, '%s holds no shearStrength' % material_ref, False
    return float(hit['value']) / 1e6, '%s shearStrength (%s)' % (material_ref, hit.get('source') or 'no source'), False


@read_only
def shear_pin_size(manager=None, material_ref='', tau_u_MPa=None, tau_source='', diameter_mm=None, planes=None,
                   radius_mm=None, target_torque_Nm=None):
    """nominal shear-pin trip (force, and torque at radius r), or the diameter for a target torque."""
    n = int(_pos(planes) or 0)
    if n not in (1, 2):
        return dict(verdict='unknown', why='planes must be 1 (single shear) or 2 (double shear)')
    tau, src, unsourced = _tau(manager, material_ref, tau_u_MPa, tau_source)
    if tau is None:
        return dict(verdict='unknown', why=src)
    r = _pos(radius_mm)
    out = dict(tau_u_MPa=tau, tau_source=src, planes=n,
               model='F = n (pi d^2 / 4) tau_u; T = F r (nominal: batch scatter not held, trip band from tests)')
    d, T = _pos(diameter_mm), _pos(target_torque_Nm)
    if d is not None:
        F = n * math.pi * d * d / 4.0 * tau
        out.update(diameter_mm=d, trip_force_N=round(F, 4))
        if r is not None:
            out.update(radius_mm=r, trip_torque_Nm=round(F * r / 1000.0, 6))
    elif T is not None and r is not None:
        dd = math.sqrt(4.0 * T * 1000.0 / (n * math.pi * tau * r))
        out.update(target_torque_Nm=T, radius_mm=r, diameter_mm=round(dd, 6))
    else:
        return dict(out, verdict='unknown', why='diameter_mm, or target_torque_Nm with radius_mm, needed')
    out['verdict'] = 'needs-check'
    out['why'] = 'nominal value: break a batch of pins to set the trip band' + (
        '; tau_u stated without a source' if unsourced else '')
    return out
