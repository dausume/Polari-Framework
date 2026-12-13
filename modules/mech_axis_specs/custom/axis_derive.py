"""
@module mech_axis_specs.custom.axis_derive

mas-derive: a MechAxisConcept and its MechMotionSpec -> one MechConceptElement per element (belt, drive pulley,
idler, guide) with its load envelope. Every number comes from an equation row (custom/axis_equations); this file
holds only policy:
- the spec's ranges are tried at every corner (mass min/max x acceleration +/- x friction direction +/- x process
  and cross force min/max x friction min/max); each formula is linear or bilinear in those, so the corners bound it;
- refusals: a life below the one-week continuous bar, a missing mass, an unsupported guide / drive / layout;
- gaps: what the spec did not give (friction, offsets, duty) is said, never filled with a default that hides it.

Strand tensions in the open-ends-clamped layout: the drive pulley carries F = T_a - T_r between the carriage-side
strand and the return strand; the idler sees the return strand on both sides, and that strand reaches T1 when the
drive force reverses, so the idler's worst hub load uses T1 on both strands.
"""
import itertools
import json
import math
from types import SimpleNamespace

from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import (BELT_LAYOUTS, DRIVE_KINDS, GUIDE_KINDS, PROV, WEEK_H, loads,
                                                  slug)

G = 9.80665  # standard gravity, m/s^2 (defined constant)


def _g(o, k, d=None):
    return o.get(k, d) if isinstance(o, dict) else getattr(o, k, d)


def _tables(manager):
    if getattr(manager, 'objectTables', None) is None:
        manager.objectTables = {}
    return manager.objectTables


def _all(manager, cls):
    return list((_tables(manager).get(cls) or {}).values())


def _find(manager, cls, name):
    return next((r for r in _all(manager, cls) if _g(r, 'name') == name), None)


def _num(x, d=None):
    try:
        v = float(x)
        return v if math.isfinite(v) else d
    except (TypeError, ValueError):
        return d


def _rng(text, label, gaps, zero_ok=True):
    """a {min, max} range -> (lo, hi); a missing side is a gap (0 when zero_ok, else None)"""
    d = loads(text, {}) or {}
    lo, hi = _num(d.get('min')), _num(d.get('max'))
    if lo is None and hi is None:
        if zero_ok:
            gaps.append('%s not given: taken as 0, which may understate the loads' % label)
            return 0.0, 0.0
        return None, None
    if lo is None:
        lo = hi
    if hi is None:
        hi = lo
    return min(lo, hi), max(lo, hi)


def _cls(name):
    from mech_axis_specs.mech_axis_specs_basis import (MechCandidateMatch, MechConceptElement, MechDriveOption,
                                                       MechTensionTest,
                                                       MechRouteFit)
    return {'MechConceptElement': MechConceptElement, 'MechCandidateMatch': MechCandidateMatch,
            'MechRouteFit': MechRouteFit, 'MechDriveOption': MechDriveOption, 'MechTensionTest': MechTensionTest}[name]


def put(manager, cls_name, fields, written):
    """create (manager=) or update one row; Polari persists it. Never deletes."""
    row = _find(manager, cls_name, fields['name'])
    if row is None:
        if isinstance(manager, SimpleNamespace):
            row = dict(fields)
            _tables(manager).setdefault(cls_name, {})[fields['name']] = row
        else:
            row = _cls(cls_name)(manager=manager, **fields)
        written.append('%s:%s (created)' % (cls_name, fields['name']))
        return row
    for k, v in fields.items():
        if isinstance(row, dict):
            row[k] = v
        else:
            setattr(row, k, v)
    written.append('%s:%s (updated)' % (cls_name, fields['name']))
    return row


def persist(manager, reason):
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:  # noqa: BLE001 - a stub manager cannot persist
        pass


def _r(x, n=3):
    return None if x is None else round(x, n)


def envelopes(manager, concept, spec):
    """the pure derivation: (elements, gaps, refusal) with no writes"""
    gaps = []
    if _g(concept, 'guide_kind') not in GUIDE_KINDS:
        return None, gaps, 'guide_kind %r is not handled yet (one of %s)' % (_g(concept, 'guide_kind'), GUIDE_KINDS)
    if _g(concept, 'drive_kind') not in DRIVE_KINDS or _g(concept, 'belt_layout') not in BELT_LAYOUTS:
        return None, gaps, 'only %s in layout %s is handled yet' % (DRIVE_KINDS, BELT_LAYOUTS)
    life = _num(_g(spec, 'life_h'))
    if life is None or life < WEEK_H:
        return None, gaps, 'life_h %s is below the one-week continuous bar (%g h): long-term limits are hard' % (
            _g(spec, 'life_h'), WEEK_H)
    m_lo, m_hi = _rng(_g(spec, 'mass_kg_json'), 'moving mass', gaps, zero_ok=False)
    if m_hi is None or m_hi <= 0:
        return None, gaps, 'the moving mass range (mass_kg_json {min, max}) is needed'
    f_lo, f_hi = _rng(_g(spec, 'process_force_N_json'), 'process force', gaps)
    n_lo, n_hi = _rng(_g(spec, 'normal_force_N_json'), 'cross force', gaps)
    mu = loads(_g(spec, 'guide_friction_json'), {}) or {}
    if _num(mu.get('max')) is None:
        gaps.append('guide friction not given: the drive force leaves friction out (understated)')
        mu_lo = mu_hi = 0.0
    else:
        mu_lo, mu_hi = _rng(_g(spec, 'guide_friction_json'), 'guide friction', gaps)
    th = math.radians(_num(_g(spec, 'incline_deg'), 0.0))
    s, c = math.sin(th), math.cos(th)
    acc = abs(_num(_g(spec, 'accel_max_m_s2'), 0.0))
    if acc == 0:
        gaps.append('peak acceleration not given: inertia loads are left out')
    v = _num(_g(spec, 'speed_max_mm_s'), 0.0) / 1000.0
    off = loads(_g(spec, 'com_offset_mm_json'), {}) or {}
    if not off:
        gaps.append('centre-of-mass offsets not given: moments on the guide are taken as 0')
    x, y, z = (_num(off.get(k), 0.0) / 1000.0 for k in ('along', 'lateral', 'height'))
    duty = loads(_g(spec, 'duty_json'), {}) or {}
    spm = _num(duty.get('strokes_per_min'))
    travel = _num(_g(spec, 'travel_mm'), 0.0)
    if spm is None:
        gaps.append('strokes per minute not given: life counts (strokes, travel, revolutions) are unknown')
    k = max(_num(_g(concept, 'pretension_factor'), 1.25), 1.0)
    basis = {'belt': [], 'drive-pulley': [], 'idler': [], 'guide': []}

    # --- the drive force over every corner ---------------------------------------------------------------------
    fe = [eq('eq-mech-axis-drive-force', manager, m=m, a=a, g=G, s=s, c=c, u=u, mu=mu_, N=n, F=f)
          for m, a, u, mu_, n, f in itertools.product((m_lo, m_hi), (-acc, acc), (-1, 1), (mu_lo, mu_hi),
                                                       (n_lo, n_hi), (f_lo, f_hi))]
    fe_lo, fe_hi = min(fe), max(fe)
    fabs = max(abs(fe_lo), abs(fe_hi))
    t0 = eq('eq-mech-belt-pretension-min', manager, k=k, F=fabs)
    t1 = eq('eq-mech-belt-tight-side', manager, T=t0, F=fabs)
    t2 = eq('eq-mech-belt-slack-side', manager, T=t0, F=fabs)
    for r in basis.values():
        r.append('eq-mech-axis-drive-force')
    basis['belt'] += ['eq-mech-belt-pretension-min', 'eq-mech-belt-tight-side', 'eq-mech-belt-slack-side']
    life_km = eq('eq-mech-axis-life-travel', manager, s=travel, f=spm, h=life) if spm is not None else None
    strokes = spm * 60 * life if spm is not None else None
    common = dict(life_h=life, strokes=_r(strokes, 0), travel_km=_r(life_km), speed_max_m_s=_r(v, 4),
                  accel_max_m_s2=acc)

    # --- pulleys ----------------------------------------------------------------------------------------------
    bd = math.radians(_num(_g(concept, 'drive_wrap_deg'), 180.0))
    bi = math.radians(_num(_g(concept, 'idler_wrap_deg'), 180.0))
    hub_d = eq('eq-mech-pulley-hub-load', manager, A=t1, B=t2, b=bd)
    hub_i = eq('eq-mech-pulley-hub-load', manager, A=t1, B=t1, b=bi)
    basis['drive-pulley'] += ['eq-mech-belt-tight-side', 'eq-mech-belt-slack-side', 'eq-mech-pulley-hub-load',
                              'eq-mech-pulley-torque (per candidate diameter)', 'eq-mech-pulley-speed']
    basis['idler'] += ['eq-mech-belt-tight-side', 'eq-mech-pulley-hub-load', 'eq-mech-pulley-speed',
                       'eq-mech-bearing-basic-life (per candidate)']

    # --- guide ------------------------------------------------------------------------------------------------
    rails = max(int(_num(_g(concept, 'rails'), 1)), 1)
    q = max(int(_num(_g(concept, 'carriages_per_rail'), 1)), 1)
    L = _num(_g(concept, 'carriage_spacing_mm'), 0.0) / 1000.0
    S = _num(_g(concept, 'rail_spacing_mm'), 0.0) / 1000.0
    blocks = rails * q
    w_hi = max(eq('eq-mech-guide-normal-load', manager, m=m, g=G, c=c, N=n)
               for m, n in itertools.product((m_lo, m_hi), (n_lo, n_hi)))
    mp = max(abs(eq('eq-mech-guide-pitch-moment', manager, m=m, a=a, z=z, g=G, c=c, x=x, s=s))
             for m, a in itertools.product((m_lo, m_hi), (-acc, acc)))
    mr = max(abs(eq('eq-mech-guide-roll-moment', manager, m=m, g=G, c=c, y=y)) for m in (m_lo, m_hi))
    my = max(abs(eq('eq-mech-guide-yaw-moment', manager, m=m, a=a, g=G, s=s, y=y))
             for m, a in itertools.product((m_lo, m_hi), (-acc, acc)))
    pitch_couple = q >= 2 and L > 0
    roll_couple = rails >= 2 and S > 0
    if q >= 2 and L <= 0:
        gaps.append('two or more carriages per rail but no carriage spacing: the pitch moment stays on each block')
    if rails >= 2 and S <= 0:
        gaps.append('two or more rails but no rail spacing: the roll moment stays on each block')
    p_block = eq('eq-mech-guide-block-load', manager, W=w_hi, n=blocks, M=mp if pitch_couple else 0.0,
                 L=L if pitch_couple else 1.0, r=rails, R=mr if roll_couple else 0.0, S=S if roll_couple else 1.0,
                 q=q)
    gaps.append('process and cross forces are taken to act through the belt line and the carriage centre')
    basis['guide'] += ['eq-mech-guide-normal-load', 'eq-mech-guide-pitch-moment', 'eq-mech-guide-roll-moment',
                       'eq-mech-guide-yaw-moment',
                       'eq-mech-guide-block-load', 'eq-mech-axis-life-travel']

    elements = [
        ('belt', dict(drive_force_N=[_r(fe_lo), _r(fe_hi)], peak_drive_force_N=_r(fabs), pretension_factor=k,
                      pretension_N=_r(t0), tight_side_N=_r(t1), slack_side_N=_r(t2), **common)),
        ('drive-pulley', dict(peak_drive_force_N=_r(fabs), hub_load_N=_r(hub_d), wrap_deg=math.degrees(bd),
                              torque_per_m_pitch_diameter_Nm_per_m=_r(fabs / 2), **common)),
        ('idler', dict(hub_load_N=_r(hub_i), wrap_deg=math.degrees(bi), strand_tension_N=_r(t1), **common)),
        ('guide', dict(guide_kind=_g(concept, 'guide_kind'), rails=rails, carriages_per_rail=q, blocks=blocks,
                       load_across_guide_N=_r(w_hi), block_load_N=_r(p_block), pitch_moment_Nm=_r(mp),
                       roll_moment_Nm=_r(mr),
                       pitch_moment_per_block_Nm=None if pitch_couple else _r(mp / blocks),
                       roll_moment_per_block_Nm=None if roll_couple else _r(mr / blocks),
                       yaw_moment_Nm=_r(my),
                       yaw_side_load_per_block_N=_r(my / (L * rails)) if pitch_couple else None,
                       yaw_moment_per_block_Nm=None if pitch_couple else _r(my / blocks), **common)),
    ]
    return [(role, env, basis[role]) for role, env in elements], gaps, None


def derive(manager, concept='', **_):
    con = _find(manager, 'MechAxisConcept', concept)
    if con is None:
        return dict(ok=False, status=404, knob='concept', error='no MechAxisConcept %r' % concept)
    spec = _find(manager, 'MechMotionSpec', _g(con, 'spec_ref'))
    if spec is None:
        return dict(ok=False, status=422, knob='concept', error='%s names no MechMotionSpec (%r)'
                    % (concept, _g(con, 'spec_ref')))
    elements, gaps, refusal = envelopes(manager, con, spec)
    if refusal:
        return dict(ok=False, status=422, knob='spec', error=refusal)
    written = []
    out = []
    for i, (role, env, basis) in enumerate(elements):
        name = 'mas-el-%s-%s' % (slug(concept), role)
        put(manager, 'MechConceptElement', dict(name=name, concept_ref=concept, role=role,
                                                envelope_json=json.dumps(env, sort_keys=True),
                                                basis_json=json.dumps(basis), gaps_json=json.dumps(gaps), order=i,
                                                provenance_id=PROV, notes=''), written)
        out.append(dict(element=name, role=role, envelope=env))
    persist(manager, 'mas-derive %s' % concept)
    return dict(ok=True, concept=concept, spec=_g(spec, 'name'), elements=out, gaps=gaps, written=written)
