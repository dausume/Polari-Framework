"""
@module mech_axis_specs.custom.lift_capability

mas-lift-capability (arc mas-13): the FORWARD question to mas-drive-size. mas-drive-size starts from a load and
finds drives; this starts from a drive (one motor, or motors ganged on one shaft, direct or through a belt
reduction) on one lift route (ball screw, lead screw, belt, tackle) and reports what it can lift straight up:

  per torque point (speed, torque) x reducer ratio g
    shaft torque     T_s = n f T                             (eq-mech-ganged-torque; f = 1 for a single motor)
    lift force       F   = T_s G M eta / r                   (eq-mech-load-torque-at-rotor solved for F;
                                                              G = g x the route's fixed ratio, M = falls / lever,
                                                              r = pulley pitch radius or lead / 2 pi)
    mass at SF       m   = F / (SF (g sin(incline) + a))
    lift speed       v   = 2 pi r n_rotor / (G M)            (eq-mech-load-speed-from-rotor)
    lift power       P   = m g sin(incline) v                (the useful part: weight x speed)

Policy only; formulas are equation rows. The torque points are whatever the caller holds for the motor: a
catalogue pull-out curve, a model card, or simulated points with their own basis (continuous, or a stated on-time
at a duty). Their basis is copied to every row, so an intermittent point is never read as a continuous one.

What it refuses or marks:
- a screw runs at <= 80 % of its whirling speed; with no root diameter held the whirl speed is unknown, the row is
  kept and marked;
- tension members (belt, rope) are checked against our own tests (D-mas-20): an untested belt is 'unknown';
- a route that does not hold by itself falls when unpowered. A reluctance motor gives no shorted-winding braking
  (axf-5), so the route's lock and limiter must do it: stated per result, never assumed away;
- a belt reducer stage's efficiency and the gang derate are named knobs.
"""
import json
import math
import types

from mech_axis_specs.custom.axis_derive import G, _find, _g, _num
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.custom.drive_size import GANG_DERATE, _prop
from mech_axis_specs.custom.member_check import check_members
from mech_axis_specs.custom.route_plan import chain_efficiency
from mech_axis_specs.objects.axis._shared import loads

#: one toothed-belt reducer stage between the motor shaft and the route's drive: the low end of the 95-97 %
#: measured on a two-stage tensioned belt reduction (mech MECH_LINEAR_EFFICIENCY); a knob until our own test
REDUCER_STAGE_EFFICIENCY = 0.95
DEFAULT_RATIOS = (1.0, 2.0, 3.0, 5.0)


def seed_route(name):
    """a seeded MechLiftRoute as an object, for use with no booted manager (studies, the motors CLI)"""
    from mech_axis_specs.mech_axis_specs_seed import SEED_MAS_ROUTES
    row = next((r for r in SEED_MAS_ROUTES if r['name'] == name), None)
    return None if row is None else types.SimpleNamespace(**{k: v for k, v in row.items() if k != '_converge'})


def torque_points(source):
    """[(rpm, torque N m, basis)] from a list of dicts ({rpm | speed_rps, torque_nm, basis}) or a motor row's
    torque_speed_json; points that cannot be read are dropped"""
    raw = source
    if not isinstance(source, (list, tuple)):
        raw = loads(_g(source, 'torque_speed_json') if not isinstance(source, str) else source, []) or []
    out = []
    for p in raw:
        try:
            rpm = float(p['rpm']) if p.get('rpm') is not None else float(p['speed_rps']) * 60.0
            t = float(p['torque_nm'])
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if rpm > 0 and t > 0:
            out.append((rpm, t, str(p.get('basis') or 'stated')))
    return sorted(out)


def _whirl(manager, scr, travel_mm, gaps):
    """screw whirling speed, rev/s, or None when the root diameter / material data is not held"""
    dr = _num(scr.get('root_d_mm'))
    mat = scr.get('material') or 'steel_carbon'
    e_gpa, _p1 = _prop(manager, mat, 'youngs_modulus_gpa') if manager is not None else (None, '')
    rho, _p2 = _prop(manager, mat, 'density_kg_m3') if manager is not None else (None, '')
    if not (dr and _num(e_gpa) and _num(rho)):
        gaps.append('screw whirling speed not derivable (root diameter or material data not held): unknown, so the '
                    'screw speeds below are not checked against it')
        return None
    bfix = {'pinned-pinned': math.pi, 'fixed-pinned': 3.927, 'fixed-fixed': 4.730}[
        scr.get('end_fixity', 'fixed-pinned')]
    lfree = (_num(scr.get('free_length_mm')) or travel_mm + _num(scr.get('extra_length_mm'), 100.0)) / 1000.0
    w = eq('eq-mech-screw-critical-speed', manager, b=bfix, D=dr / 1000.0, L=lfree, E=_num(e_gpa) * 1e9,
           rho=_num(rho))
    gaps.append('screw whirl: %.1f rev/s for a %g mm root, %.0f mm free, %s; run at <= 80%%' % (
        w, dr, lfree * 1000, scr.get('end_fixity', 'fixed-pinned')))
    return w


#: safety factor on Euler buckling of a lifting screw: a knob (columns are sensitive to straightness and end play)
BUCKLING_SF = 3.0
#: effective-length factors of the standard end conditions
BUCKLING_K = {'fixed-free': 2.0, 'pinned-pinned': 1.0, 'fixed-pinned': 0.699, 'fixed-fixed': 0.5}


def _buckling(manager, scr, travel_mm, gaps):
    """what is needed to judge column buckling of the screw, or None when it cannot be judged at all.
    A screw hung from its top bearing is in tension and cannot buckle: transmission loading 'tension'."""
    if scr.get('loading') == 'tension':
        gaps.append('the screw is loaded in tension (hung from its top bearing): no column buckling')
        return None
    mat = scr.get('material') or 'steel_carbon'
    e_gpa, _p = _prop(manager, mat, 'youngs_modulus_gpa') if manager is not None else (None, '')
    if not _num(e_gpa):
        gaps.append('screw column buckling not derivable (Young modulus of %s not read): unknown' % mat)
        return None
    k = BUCKLING_K[scr.get('end_fixity', 'fixed-pinned')]
    lfree = (_num(scr.get('free_length_mm')) or travel_mm + _num(scr.get('extra_length_mm'), 100.0)) / 1000.0
    b = dict(E=_num(e_gpa) * 1e9, K=k, L=lfree, root=_num(scr.get('root_d_mm')), nominal=_num(scr.get('nominal_d_mm')))
    gaps.append('screw buckling: Euler on the root section, %s (K %g), %.0f mm free, SF %g (a knob); the screw is '
                'taken as loaded in compression%s' % (scr.get('end_fixity', 'fixed-pinned'), k, lfree * 1000,
                                                     BUCKLING_SF, '' if b['root'] else
                                                     '; root diameter not held, so each row states the root it needs'))
    return b


#: hours of running under the lift force a ball nut must survive: one week continuous, the pass bar (a knob)
NUT_LIFE_HOURS = 168.0
NUT_LIFE_BASIS = ('ball-contact life law L10 = (C_a / F)^3 million revolutions: IS 3824:2002 (= ISO 281:1990) clause '
                  '6.3.1, thrust ball bearings; C_a as IS 14872 (Part 1):2000 (= ISO 3408-1:1991) clause 4.3 defines it '
                  'for a ball screw (the load endured for one million revolutions). An ESTIMATE: the ball screw life '
                  'method itself (ISO 3408-5) is not held')


#: what the needed-rating estimate was based on: the same seven keys as tolerancing.custom.estimate_basis (not imported:
#: this module does not depend on tolerancing)
NUT_RATING_BASED_ON = dict(
    document='IS 3824:2002 (= ISO 281:1990), Rolling bearings - dynamic load ratings and rating life; and IS 14872 '
             '(Part 1):2000 (= ISO 3408-1:1991), Ball screws - vocabulary and designation',
    where='IS 3824 clause 6.3.1, basic rating life of a thrust ball bearing L10 = (C_a / P_a)^3 million revolutions; '
          'IS 14872-1 clause 4.3, basic dynamic axial load rating of a ball screw (the load endured for one million '
          'revolutions)',
    source='',
    assumptions=['a ball screw nut follows the thrust ball bearing life law (exponent 3)',
                 'the lift force acts for the whole life: %g h of running (a knob), at the row\'s screw speed'
                 % NUT_LIFE_HOURS, '90 % survival (basic rating life); no shock or misalignment factor'],
    why_estimate=['the ball screw life method itself (ISO 3408-5) is not held: no open copy was found',
                  'no nut\'s own rating is held, so this is a requirement, not a check'],
    replace_with="a maker's stated C_a for the nut compared with this number, or the ISO 3408-5 method once an open "
                 'copy is held')
NUT_RATING_BASED_ON['statement'] = (
    'Based on %(document)s, %(where)s.' % NUT_RATING_BASED_ON
    + ' Assumed: %s.' % '; '.join(NUT_RATING_BASED_ON['assumptions'])
    + ' An estimate because: %s.' % '; '.join(NUT_RATING_BASED_ON['why_estimate'])
    + ' Replace with: %s.' % NUT_RATING_BASED_ON['replace_with'])


def nut_rating_needed(force_n, screw_rps, hours=NUT_LIFE_HOURS):
    """the basic dynamic axial load rating C_a (N) a ball nut needs to run `hours` at `force_n` and `screw_rps`, 90 %
    survival: C_a = F x (revolutions / 1e6)^(1/3). A requirement to compare with a maker's stated C_a; the rating of
    any real nut stays unknown here. -> None when nothing turns or nothing is carried."""
    if not (force_n and force_n > 0 and screw_rps and screw_rps > 0 and hours and hours > 0):
        return None
    revs = screw_rps * 3600.0 * hours
    return force_n * (revs / 1e6) ** (1.0 / 3.0)


def _buckling_row(manager, b, force, row):
    """judge one row: fails when even the nominal diameter cannot carry it; unknown while the root is not held"""
    need = (64.0 * force * BUCKLING_SF * (b['K'] * b['L']) ** 2 / (math.pi ** 3 * b['E'])) ** 0.25 * 1000.0
    row['screw_root_needed_mm'] = round(need, 2)
    d = b['root'] or b['nominal']
    if d:
        from mech_screw.custom.screw_checks import _eq as screw_eq      # the equation row lives in mech_screw
        pcr = screw_eq('eq-screw-buckling-load', manager, E=b['E'], D=d / 1000.0, K=b['K'], L=b['L'])
        row['screw_buckling_margin' if b['root'] else 'screw_buckling_margin_at_nominal_d'] = round(pcr / force, 2)
    if b['root']:
        if need > b['root']:
            row['flags'].append('screw buckles: needs a %.1f mm root, has %g mm: refused' % (need, b['root']))
            row['refused'] = True
    elif b['nominal'] and need > b['nominal']:
        row['flags'].append('screw buckles: needs a %.1f mm root, more than the %g mm screw itself: refused'
                            % (need, b['nominal']))
        row['refused'] = True
    else:
        row['flags'].append('screw buckling unknown: needs a root of at least %.1f mm (root not held)' % need)


def capability(manager, route, points, ganged=1, derate=None, ratios=DEFAULT_RATIOS, sf=2.0, incline_deg=90.0,
               accel_m_s2=0.0, travel_mm=500.0, reluctance=False, lead_mm=None, pitch_radius_mm=None):
    """(rows, summary, gaps, refusal) for one route object and a list of (rpm, torque, basis) points"""
    gaps, notes = [], []
    drv = loads(_g(route, 'drive_json'), {}) or {}
    tx = dict(drv.get('transmission') or {})
    if tx.get('kind') not in ('screw', 'pulley'):
        return [], {}, gaps, 'route %s has no screw or pulley transmission (a scissor\'s force varies with angle: ' \
                             'use mas-drive-size)' % _g(route, 'name')
    if lead_mm:
        tx['lead_mm'] = lead_mm
        notes.append('screw lead overridden to %g mm' % lead_mm)
    if pitch_radius_mm:
        tx['pitch_radius_mm'] = pitch_radius_mm
        notes.append('pulley pitch radius overridden to %g mm' % pitch_radius_mm)
    eta, margin, _lower, ok = chain_efficiency(manager, drv, gaps)
    if not ok:
        return [], {}, gaps, 'efficiency not derivable'
    if not points:
        return [], {}, gaps, 'no usable torque point (rpm and torque > 0)'
    n = max(int(ganged), 1)
    f = (GANG_DERATE if n > 1 else 1.0) if derate is None else float(derate)
    if f != 1.0:
        gaps.append('gang derate %g is a knob until tested (D-mas-19)' % f)
    screw = tx.get('kind') == 'screw'
    r = eq('eq-mech-screw-effective-radius', manager, L=_num(tx.get('lead_mm')) / 1000.0) if screw else \
        _num(tx.get('pitch_radius_mm')) / 1000.0
    M_ = _num(tx.get('mechanical_advantage'), 1.0)
    fixed = _num(tx.get('fixed_ratio'), 1.0)
    s_in = math.sin(math.radians(incline_deg))
    whirl = _whirl(manager, tx, travel_mm, gaps) if screw else None
    buck = _buckling(manager, tx, travel_mm, gaps) if screw else None
    mem = tx.get('member') or {}
    falls = _num(mem.get('falls'), M_)
    holds = drv.get('holds_unpowered') == 'self-locking-screw' and margin is not None and margin >= sf
    rows = []
    for g_ in ratios:
        eta_g = eta * (REDUCER_STAGE_EFFICIENCY if g_ != 1 else 1.0)
        G_ = g_ * fixed
        for rpm, t, basis in points:
            ts = eq('eq-mech-ganged-torque', manager, n=n, f=f, T=t)
            force = ts * G_ * M_ * eta_g / r
            mass = force / (sf * (G * s_in + accel_m_s2))
            v = eq('eq-mech-load-speed-from-rotor', manager, w=rpm * 2 * math.pi / 60.0, r=r, G=G_, M=M_)
            row = dict(reducer_ratio=g_, motor_rpm=rpm, shaft_torque_nm=round(ts, 4), torque_basis=basis,
                       lift_force_n=round(force, 1), mass_kg=round(mass, 2), lift_speed_mm_s=round(v * 1000, 2),
                       lift_power_w=round(mass * G * s_in * v, 2), chain_efficiency=round(eta_g, 4), flags=[])
            if screw:
                srps = rpm / 60.0 / G_
                row['screw_rps'] = round(srps, 2)
                if whirl is None:
                    row['flags'].append('screw whirl unknown')
                elif srps > 0.8 * whirl:
                    row['flags'].append('above 80% of screw whirl (%.1f rev/s): refused' % whirl)
                    row['refused'] = True
                if buck:
                    _buckling_row(manager, buck, force, row)
                if tx.get('nut') == 'ball':
                    need = nut_rating_needed(force, srps)
                    if need is not None:
                        row['nut_dynamic_rating_needed_n'] = round(need, 0)
                        row['nut_life_hours'] = NUT_LIFE_HOURS
            if mem:
                tension = eq('eq-mech-strand-tension', manager, m=mass, g=G * s_in, a=accel_m_s2, n=falls)
                if manager is not None:
                    row['members'] = check_members(manager, [('lift', mem.get('kind', 'belt'), mem.get('ref', ''),
                                                              tension)])
                    st = row['members'][0]['status']
                else:
                    row['members'] = [dict(role='lift', kind=mem.get('kind', 'belt'), ref=mem.get('ref', ''),
                                           tension_N=round(tension, 2), allowable_N=None, status='unknown',
                                           why='no manager: tests not read')]
                    st = 'unknown'
                if st == 'fails':
                    row['refused'] = True
                    row['flags'].append('tension member fails')
                elif st == 'unknown':
                    row['flags'].append('tension member %s untested (%.0f N per strand)' % (mem.get('ref', ''),
                                                                                             tension))
            row['status'] = 'refused' if row.get('refused') else ('unknown' if row['flags'] else 'derived-ok')
            rows.append(row)
    live = [x for x in rows if not x.get('refused')]
    if not holds:
        comps = loads(_g(route, 'components_json'), {}) or {}
        notes.append('does not hold by itself: the load falls when unpowered; it rests on the route\'s lock (%s) '
                     'and limiter (%s)' % (comps.get('hold'), comps.get('limiter')))
        if reluctance:
            notes.append('a reluctance motor has no magnet: shorted windings give no braking, so the limiter must '
                         'be its own part (eddy disc, brake or a self-locking stage)')
    else:
        notes.append('holds by itself (self-lock margin %.2f)' % margin)
    gaps.append('mass is the force / (SF %g x (g + a)); friction of the guide rails is not included' % sf)
    if screw and tx.get('nut') == 'ball':
        gaps.append('ball nut: each row states the dynamic rating C_a the nut needs for %g h of running at that force '
                    'and screw speed (%s). The rating of the nut itself is unknown (none held): compare with the '
                    'maker\'s stated C_a. Static rating and end bearings are not checked.' % (NUT_LIFE_HOURS,
                                                                                            NUT_LIFE_BASIS))
    elif screw:
        gaps.append('the nut\'s load rating and the end bearings are not checked here (no openly licensed rating '
                    'held): run the mech_screw axis check at the force above before trusting a heavy row')
    if drv.get('counterweight'):
        notes.append('this route has a counterweight: the mass above is the imbalance the drive lifts beyond it, '
                     'not the whole load')
    if any(g_ != 1 for g_ in ratios):
        gaps.append('belt reducer stage %g efficiency is a knob; its belt tension and tooth capacity are not '
                    'checked here' % REDUCER_STAGE_EFFICIENCY)
    summary = {}
    if live:
        bm = max(live, key=lambda x: x['mass_kg'])
        bp = max(live, key=lambda x: x['lift_power_w'])
        summary = dict(max_mass=bm, max_lift_power=bp,
                       by_basis={b: max((x for x in live if x['torque_basis'] == b), key=lambda x: x['mass_kg'])
                                 for b in sorted({x['torque_basis'] for x in live})})
    if any('nut_dynamic_rating_needed_n' in x for x in rows):
        summary = dict(summary, estimates=[dict(field='nut_dynamic_rating_needed_n', based_on=NUT_RATING_BASED_ON)])
    return rows, dict(summary, notes=notes, holds_unpowered=holds, sf=sf), list(dict.fromkeys(gaps)), None


def _floats(text, default):
    try:
        v = [float(x) for x in (json.loads(text) if isinstance(text, str) and text.strip().startswith('[')
                                else str(text).replace(',', ' ').split())]
        return v or list(default)
    except (TypeError, ValueError):
        return list(default)


def lift_capability(manager, route='', motor='', points_json='', ganged='', derate='', ratios='', sf='',
                    incline_deg='', accel_m_s2='', travel_mm='', lead_mm='', pitch_radius_mm='', **_):
    rt = _find(manager, 'MechLiftRoute', route)
    if rt is None:
        return dict(ok=False, status=404, knob='route', error='no MechLiftRoute %r' % route)
    reluctance, src = False, 'points_json'
    if str(points_json or '').strip():
        pts = torque_points(str(points_json))
    else:
        mot = _find(manager, 'MotorCatalogEntry', motor) or _find(manager, 'MotorModelEntry', motor)
        if mot is None:
            return dict(ok=False, status=404, knob='motor', error='no motor row %r and no points_json' % motor)
        pts, src = torque_points(mot), motor
        from mech_axis_specs.custom.drive_size import _no_magnet
        reluctance = _no_magnet(mot)
    rows, summary, gaps, refusal = capability(
        manager, rt, pts, ganged=int(_num(ganged, 1) or 1), derate=_num(derate),
        ratios=_floats(ratios, DEFAULT_RATIOS), sf=_num(sf, 2.0) or 2.0, incline_deg=_num(incline_deg, 90.0),
        accel_m_s2=_num(accel_m_s2, 0.0) or 0.0, travel_mm=_num(travel_mm, 500.0) or 500.0, reluctance=reluctance,
        lead_mm=_num(lead_mm), pitch_radius_mm=_num(pitch_radius_mm))
    if refusal:
        return dict(ok=False, status=422, knob='route', error=refusal, gaps=gaps)
    return dict(ok=True, route=route, torque_source=src, points=len(pts), rows=rows, summary=summary, gaps=gaps)


def seed_manager():
    """an offline stand-in holding the seeded axis rows and mech materials, for command-line use without an instance
    (the material data is what the screw whirl / buckling checks read)"""
    import types
    from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS
    from mech_axis_specs import mech_axis_specs_seed as S
    m = types.SimpleNamespace(objectTables={}, idList=[])
    for name, _c, rows in S.MECH_AXIS_SPECS_SEED_PAIRS:
        if name != 'DisplayDefinition':
            m.objectTables.setdefault(name, {}).update(
                {r['name']: types.SimpleNamespace(**{k: v for k, v in r.items() if k != '_converge'}) for r in rows})
    m.objectTables['MechMaterialOption'] = {r['name']: types.SimpleNamespace(**r) for r in SEED_MECH_MATERIAL_OPTIONS}
    return m


def gang_lift(manager, gang, route, rpms=(150.0, 300.0), condition=0, compare=None, **kw):
    """a MotorGangDefinition row -> what it lifts on a route. The gang is evaluated by motors.motor_gangs (SIMULATED
    unit torque x unit_count); the lift is then worked from the UNIT torque with ganged = unit_count, so the gang
    derate knob is applied once, here, and not hidden in the torque. condition = index of the (supply, ambient)
    condition of the torque comparison. compare = an already computed motor_gangs.evaluate result (no FEM rerun)."""
    from motors.custom import motor_gangs as MG
    c = compare or MG.evaluate(gang, rpms=[float(r) for r in rpms], manager=manager)
    if not c.get('ok'):
        return dict(ok=False, status=422, knob='gang', error=c.get('error') or 'gang evaluation failed')
    rt = (_find(manager, 'MechLiftRoute', route) if manager is not None else None) or seed_route(route)
    if rt is None:
        return dict(ok=False, status=404, knob='route', error='no MechLiftRoute %r' % route)
    n = int(c['unit_count'])
    ours = c['ours'][int(condition)]
    pts = torque_points([dict(rpm=float(k), torque_nm=v / n, basis='simulated')
                         for k, v in ours['torque_nm'].items() if v])
    if not pts:
        return dict(ok=False, status=422, knob='gang', error='the gang has no torque at the requested speeds')
    rows, summary, gaps, refusal = capability(manager, rt, pts, ganged=n, reluctance=True, **kw)
    if refusal:
        return dict(ok=False, status=422, knob='route', error=refusal, gaps=gaps)
    return dict(ok=True, evidence='simulated', gang=gang, unit_count=n, route=route, condition=ours['motor'],
                unit_torque_nm={'%g' % r: t for r, t, _ in pts}, bound_by=c.get('bound_by') or [],
                rows=rows, summary=summary, gaps=gaps + list(c.get('not_modelled') or []))


def gang_lift_markdown(r):
    if not r.get('ok'):
        return '# Gang lift\n\nrefused: %s\n' % r.get('error')
    L = ['# What gang `%s` lifts on `%s`' % (r['gang'], r['route']), '',
         '%d motors on one shaft, %s. SIMULATED torque; the lift is arithmetic on it.' % (r['unit_count'],
                                                                                         r['condition']), '',
         '| reducer | motor rpm | shaft N m | lift speed mm/s | mass kg | screw root needed mm | nut C_a needed kN '
         '| status |', '|---|---|---|---|---|---|---|---|']
    for x in r['rows']:
        ca = x.get('nut_dynamic_rating_needed_n')
        L.append('| %s:1 | %g | %.3g | %.3g | %.4g | %s | %s | %s |' % (
            ('%g' % x.get('reducer_ratio', 1)), x.get('motor_rpm') or 0, x.get('shaft_torque_nm') or 0,
            x.get('lift_speed_mm_s') or 0, x.get('mass_kg') or 0, x.get('screw_root_needed_mm', '-'),
            '-' if ca is None else '%.3g' % (ca / 1000.0), x.get('status') or ''))
    if r.get('bound_by'):
        L += ['', 'The unit motor was bound by: ' + '; '.join(r['bound_by'])]
    if any(x.get('nut_dynamic_rating_needed_n') is not None for x in r['rows']):
        L += ['', 'Nut C_a needed is an ESTIMATE. ' + NUT_RATING_BASED_ON['statement']]
    return '\n'.join(L + [''] + ['- ' + g for g in dict.fromkeys(str(g) for g in r['gaps'])]) + '\n'
