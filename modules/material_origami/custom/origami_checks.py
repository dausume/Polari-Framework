"""
@module material_origami.custom.origami_checks

Read-only analyses over the material_origami rows (arc mor). Verdicts are derived, never stored.

  fold_check(...)        one fold: line-pattern basis, the pattern's geometry rules (in multiples of t), minimum inside
                         radius for the material / temper / thickness, slots allowed in this temper, and the hand force
                         against D-plw-12's 200 N (400 N reported as the strong / occasional bound).
  fold_line_check(name)  the same for a stored OrigamiFoldLine and its OrigamiSheet.
  joint_options(...)     joint types usable for a material and thickness, fold-formed first (D-msj-2); with a demand,
                         each type's LOW strength is held to >= 2x the demand (D-msj-3).
  basis_register()       every line pattern and joint type with its basis.

Honesty rules (Codex's, kept): missing data -> 'unknown', never zero or pass; an excluded basis -> 'refused' with the
reason; a missing table row is a gap, not a pass. Thickness between table rows takes the WORSE (higher) neighbour.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

from material_origami.objects.origami._shared import HAND_FORCE_LIMIT_N, HAND_FORCE_STRONG_N, VERDICTS, loads

_EQ_CACHE = {}


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    """live rows when the manager holds the class, else the seed rows (so the checks run without a database)."""
    live = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager is not None else []
    if live:
        return live
    from material_origami import material_origami_seed as s
    return {'OrigamiLinePattern': s.SEED_LINE_PATTERNS, 'OrigamiFoldCapability': s.SEED_FOLD_CAPABILITIES,
            'OrigamiJointType': s.SEED_JOINT_TYPES, 'OrigamiJointCapability': s.SEED_JOINT_CAPABILITIES}.get(cls, [])


def _num(x):
    if x is None or x == '':
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _eq(name, manager=None, **b):
    """evaluate an origami EquationDefinition row (the live row's LaTeX when present, else the seed's)."""
    lx = None
    for row in _rows(manager, 'EquationDefinition') if manager is not None else []:
        if _g(row, 'name') == name:
            lx = loads(_g(row, 'definition', ''), {}).get('latexExpression')
    if not lx:
        from material_origami.material_origami_seed import SEED_ORIGAMI_EQUATIONS_SPEC
        lx = {e['name']: e['latex'] for e in SEED_ORIGAMI_EQUATIONS_SPEC}[name]
    key = (lx, tuple(sorted(b)))
    if key not in _EQ_CACHE:
        import sympy
        from polariNoCode.equation_executor import _parse_latex_to_sympy
        expr = _parse_latex_to_sympy(lx)
        _EQ_CACHE[key] = sympy.lambdify([sympy.Symbol(k) for k in sorted(b)], expr, modules='math')
    return float(_EQ_CACHE[key](*[b[k] for k in sorted(b)]))


def _worst(verdicts):
    return min(verdicts, key=VERDICTS.index) if verdicts else 'unknown'


def _basis(row):
    if row is None:
        return dict(verdict='unknown', reason='no such row')
    if _g(row, 'basis_status') != 'allowed':
        return dict(verdict='refused', reason='basis excluded: %s' % _g(row, 'basis_note'), basis_ref=_g(row, 'basis_ref'))
    owed = _g(row, 'basis_kind') == 'expired-patent' and not _g(row, 'uspto_confirmed', False)
    return dict(verdict='passes', basis_kind=_g(row, 'basis_kind'), basis_ref=_g(row, 'basis_ref'),
                reason=_g(row, 'basis_note'),
                owed='one-time USPTO status check before commercial use (D-msj-1)' if owed else '')


def _cap(manager, material_key, temper, key, t=None, pattern=None):
    """the capability value for (material, temper, key) at thickness t: an exact or any-thickness row, else the
    WORSE (higher) of the bracketing rows; outside the table -> None. A row naming a line pattern (mor-2: kerf-bent
    plywood) holds only for that pattern."""
    rows = [r for r in _rows(manager, 'OrigamiFoldCapability') if _g(r, 'material_key') == material_key
            and str(_g(r, 'temper')).lower() == str(temper).lower() and _g(r, 'key') == key
            and _g(r, 'line_pattern_ref') in ('', None, pattern)]
    if not rows:
        return None, 'no %s row for %s %s' % (key, material_key, temper)
    anyt = [r for r in rows if not _num(_g(r, 'thickness_mm'))]
    if anyt:
        r = anyt[0]
        return _num(_g(r, 'high')) if key == 'min_radius_t' else _num(_g(r, 'value')), _g(r, 'source')
    if t is None:
        return None, 'thickness needed'
    byt = sorted((_num(_g(r, 'thickness_mm')), r) for r in rows)
    for tt, r in byt:
        if abs(tt - t) < 1e-9:
            return _num(_g(r, 'high')), _g(r, 'source')
    lo = [x for x in byt if x[0] < t]
    hi = [x for x in byt if x[0] > t]
    if not lo or not hi:
        return None, 't = %g mm is outside the table (%g-%g mm)' % (t, byt[0][0], byt[-1][0])
    return max(_num(_g(lo[-1][1], 'high')), _num(_g(hi[0][1], 'high'))), \
        _g(hi[0][1], 'source') + ' (between rows: worse neighbour)'


def _pattern_rules(pattern, actual):
    """each stated pattern rule (min / max, in multiples of t) against the actual values given; rule with no value
    given -> needs-check."""
    out = []
    for key, rule in sorted(loads(_g(pattern, 'params_json', '{}'), {}).items()):
        if not isinstance(rule, dict) or not ({'min', 'max'} & set(rule)):
            continue
        v = _num(actual.get(key))
        if v is None:
            out.append(dict(rule=key, verdict='needs-check', limit=rule, reason='value not given'))
            continue
        bad = ('min' in rule and v < rule['min']) or ('max' in rule and v > rule['max'])
        out.append(dict(rule=key, value=v, limit=rule, verdict='fails' if bad else 'passes'))
    return out


@read_only
def fold_check(manager=None, material_key='', temper='', thickness_mm=None, inside_radius_mm=None,
               line_pattern='line-plain', fold_width_mm=None, bridge_fraction=None, route='hand', lever_m=0.5,
               pattern_params=None):
    # a solution passes '' / None for params it was not given: restore the defaults (a blank route must not skip the
    # hand-force check), and say which were assumed
    assumed = [k for k, v in (('line_pattern', line_pattern), ('route', route), ('lever_m', lever_m)) if v in (None, '')]
    line_pattern, route = line_pattern or 'line-plain', route or 'hand'
    lever_m = 0.5 if lever_m in (None, '') else lever_m
    t = _num(thickness_mm)
    if not material_key or t is None or t <= 0:
        return dict(ok=False, error='material_key and a positive thickness_mm are required')
    pattern = next((r for r in _rows(manager, 'OrigamiLinePattern') if _g(r, 'name') == line_pattern), None)
    checks = {}
    checks['basis'] = _basis(pattern)
    if pattern is None:
        return dict(ok=True, verdict='unknown', checks=checks, reason='unknown line pattern %r' % line_pattern)
    actual = loads(pattern_params, {}) if pattern_params not in (None, '') else {}
    rules = _pattern_rules(pattern, actual)
    checks['pattern_rules'] = dict(verdict=_worst([r['verdict'] for r in rules]) if rules else 'passes', rules=rules)
    cut = _g(pattern, 'kind') in ('slot-row', 'lanced-strap', 'perforated')
    if cut:
        rows = [r for r in _rows(manager, 'OrigamiFoldCapability') if _g(r, 'material_key') == material_key and _g(r, 'key') == 'slots_allowed'
                and str(_g(r, 'temper')).lower() == str(temper).lower() and t <= (_num(_g(r, 'thickness_mm')) or math.inf) + 1e-9]      # its thickness: up to there; 0: any
        allowed, src = (_num(_g(rows[0], 'value')), _g(rows[0], 'source')) if rows else (None, 'no slots_allowed row for %s %s at %g mm' % (material_key, temper, t))
        # only where a row says so (Dustin 2026-12-30: "identify and use it only where the material is plausible for it"): no row is not a yes
        checks['slots_allowed'] = dict(verdict='unknown' if allowed is None else 'fails' if allowed == 0 else 'passes', source=src,
                                       reason='nothing held says this material and temper can be slotted or lanced and folded' if allowed is None else
                                       'this temper may not be slotted or lanced' if allowed == 0 else
                                       'published practice for light bends, not for a fold that carries load: flat slotted 6061-O with 36 % of its section left lost 65 to 69 % of its strength (Nuryar 2020, UC Merced thesis, Table 6.2, read by econ); no folded or fatigue test is held')
    rmin_t, src = _cap(manager, material_key, temper, 'min_radius_t', t, pattern=line_pattern)
    r = _num(inside_radius_mm)
    if rmin_t is None:
        checks['min_radius'] = dict(verdict='unknown', reason=src)
    elif r is None:
        checks['min_radius'] = dict(verdict='needs-check', min_radius_mm=rmin_t * t, reason='inside radius not given')
    else:
        checks['min_radius'] = dict(verdict='passes' if r >= rmin_t * t - 1e-9 else 'fails', inside_radius_mm=r,
                                    min_radius_mm=rmin_t * t, min_radius_t=rmin_t, source=src)
    if route == 'hand':
        sigma, ssrc = _cap(manager, material_key, temper, 'flow_stress_MPa')
        b, L = _num(fold_width_mm), _num(lever_m)
        phi = _num(bridge_fraction)
        if phi is None:
            phi = _num(_g(pattern, 'bridge_fraction_default', 1.0)) or 1.0
        if sigma is None or b is None or L is None:
            checks['hand_force'] = dict(verdict='unknown', reason='needs flow stress row, fold_width_mm and lever_m'
                                        + ('' if sigma is not None else ' (%s)' % ssrc))
        else:
            m = _eq('eq-origami-plastic-moment-per-width', manager, S=sigma, t=t)
            M = _eq('eq-origami-fold-torque', manager, m=m, b=b, f=phi)
            F = _eq('eq-origami-hand-force', manager, M=M, L=L * 1000.0)
            tmax = _eq('eq-origami-max-hand-thickness', manager, F=HAND_FORCE_LIMIT_N, L=L * 1000.0, S=sigma, b=b, f=phi)
            checks['hand_force'] = dict(
                verdict='passes' if F <= HAND_FORCE_LIMIT_N else 'fails', force_N=round(F, 1),
                limit_N=HAND_FORCE_LIMIT_N, within_strong_N=F <= HAND_FORCE_STRONG_N, torque_Nm=round(M / 1000.0, 2),
                max_hand_thickness_mm=round(tmax, 2), bridge_fraction=phi, flow_stress_MPa=sigma, source=ssrc,
                model='plastic hinge [I]; machine route (with jig) remains available (D-plw-12)')
    verdict = _worst([c['verdict'] for c in checks.values()])
    return dict(ok=True, verdict=verdict, material_key=material_key, temper=temper, thickness_mm=t, assumed_defaults=assumed,
                line_pattern=line_pattern, route=route, checks=checks)


@read_only
def fold_line_check(manager=None, fold_line=''):
    fl = next((r for r in _rows(manager, 'OrigamiFoldLine') if _g(r, 'name') == fold_line), None)
    if fl is None:
        return dict(ok=False, error='unknown fold line %r' % fold_line)
    sheet = next((r for r in _rows(manager, 'OrigamiSheet') if _g(r, 'name') == _g(fl, 'sheet_ref')), None)
    if sheet is None:
        return dict(ok=False, error='fold line %r has no sheet %r' % (fold_line, _g(fl, 'sheet_ref')))
    pts = loads(_g(fl, 'polyline_json', '[]'), [])
    b = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) if len(pts) > 1 else None
    out = fold_check(manager, material_key=_g(sheet, 'material_key'), temper=_g(sheet, 'temper'),
                     thickness_mm=_g(sheet, 'thickness_mm'), inside_radius_mm=_g(fl, 'inside_radius_mm'),
                     line_pattern=_g(fl, 'line_pattern_ref'), fold_width_mm=b,
                     bridge_fraction=_g(fl, 'bridge_fraction'), route=_g(fl, 'route', 'hand'),
                     lever_m=_g(fl, 'lever_m', 0.5), pattern_params=_g(fl, 'pattern_params_json', '{}'))
    out.update(fold_line=fold_line, sheet=_g(sheet, 'name'))
    return out


def _material_entry(jt, material_key, temper):
    for e in loads(_g(jt, 'materials_json', '[]'), []):
        k = e.get('material_key', '')
        hit = k == material_key or (k.endswith('*') and material_key.startswith(k[:-1]))
        if hit and (not e.get('tempers') or str(temper) in e['tempers']):
            return e
    return None


@read_only
def joint_options(manager=None, material_key='', temper='', thickness_mm=None, sheet_kind='metal', demand_kN=None):
    t, demand = _num(thickness_mm), _num(demand_kN)
    caps = _rows(manager, 'OrigamiJointCapability')
    usable, refused = [], []
    for jt in _rows(manager, 'OrigamiJointType'):
        name = _g(jt, 'name')
        why = []
        if sheet_kind not in loads(_g(jt, 'sheet_kinds_json', '[]'), []):
            continue
        b = _basis(jt)
        if b['verdict'] == 'refused':
            why.append(b['reason'])
        e = _material_entry(jt, material_key, temper) if material_key else None
        if material_key and e is None:
            why.append('material not listed for this joint')
        elif e is not None and not e.get('allowed', True):
            why.append(e.get('why', 'material not allowed'))
        lo, hi = _num(_g(jt, 't_min_mm')), _num(_g(jt, 't_max_mm'))
        if t is not None and ((lo and t < lo) or (hi and t > hi)):
            why.append('t = %g mm outside %g-%g mm' % (t, lo or 0, hi or 0))
        if why:
            refused.append(dict(joint=name, why=why))
            continue
        data = [dict(key=_g(c, 'key'), low=_g(c, 'low'), value=_g(c, 'value'), high=_g(c, 'high'),
                     unit=_g(c, 'unit'), label=_g(c, 'source_label'), source=_g(c, 'source'))
                for c in caps if _g(c, 'joint_type_ref') == name]
        strength = dict(verdict='unknown', reason='no demand given') if demand is None else None
        if demand is not None:
            lows = [_num(d['low']) for d in data if d['key'] in ('shear_kN', 'tension_kN') and _num(d['low'])]
            strength = (dict(verdict='unknown', reason='no strength data for this joint (gap: test it)') if not lows
                        else dict(verdict='passes' if min(lows) >= 2 * demand else 'fails', weakest_low_kN=min(lows),
                                  needed_kN=2 * demand, rule='D-msj-3: joint >= 2x member demand, LOW value'))
        usable.append(dict(joint=name, display_name=_g(jt, 'display_name'), family=_g(jt, 'family'),
                           fold_formed=bool(_g(jt, 'fold_formed', True)), sealing=_g(jt, 'sealing'),
                           separable=bool(_g(jt, 'separable', False)), basis=b, data=data, strength=strength,
                           hand_route=_g(jt, 'hand_route') or 'not designed yet',
                           machine_route=_g(jt, 'machine_route') or 'not designed yet'))
    usable.sort(key=lambda u: (not u['fold_formed'], u['joint']))
    return dict(ok=True, material_key=material_key, temper=temper, thickness_mm=t, usable=usable, refused=refused,
                rule='fold-formed joints first; rivets and bolts are fallbacks (D-msj-2)')


@read_only
def basis_register(manager=None):
    out = []
    for cls in ('OrigamiLinePattern', 'OrigamiJointType'):
        for r in _rows(manager, cls):
            out.append(dict(kind=cls, name=_g(r, 'name'), basis_kind=_g(r, 'basis_kind'), basis_ref=_g(r, 'basis_ref'),
                            status=_g(r, 'basis_status'), note=_g(r, 'basis_note'), licence=_g(r, 'licence'),
                            source=_g(r, 'source'), checked_on=_g(r, 'status_checked_on'),
                            uspto_check_owed=_g(r, 'basis_kind') == 'expired-patent'
                            and not _g(r, 'uspto_confirmed', False)))
    return dict(ok=True, rows=out, allowed=sum(1 for r in out if r['status'] == 'allowed'),
                excluded=sum(1 for r in out if r['status'] != 'allowed'))
