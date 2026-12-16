"""
@module mech_screw.custom.screw_checks

Read-only analyses over the mech_screw rows (arc msr). Verdicts are derived, never stored.

  screw_axis_check(...)   one screw axis: whirl speed and column buckling against a margin of critical (default 0.8,
                          a KNOB), sliding-screw efficiency and back-drive (mech's eq-mech-lead* rows), plain-nut
                          bearing pressure and PV against the nut's OWN rating rows, ball-screw L10 life from the nut's
                          own C rating, and free thermal growth.
  thread_geometry(thread) lead, pitch / minor diameter and basic depth from the size's form row, with its basis.
  basis_register()        every form, nut and nut mechanism with its basis.

Honesty rules: missing data -> 'unknown' (never zero or pass); ratings only from part-scoped rows (D-msr-2); an
unverified form factor (trapezoid, D-msr-3) is reported with the result.
"""
import math

from polariNoCode.analysis_calls import read_only

from mech_screw.objects.screw._shared import CRITICAL_MARGIN_DEFAULT, VERDICTS, loads

_EQ = {}


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    """live rows when the manager holds the class, else the seed rows."""
    live = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager is not None else []
    if live:
        return live
    from mech_screw import mech_screw_seed as s
    return s._TABLES.get(cls, [])


def _row(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None) if name else None


def _num(x):
    if x is None or x == '' or isinstance(x, bool):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _eq(name, manager=None, **b):
    """evaluate an eq-screw-* row: the live row's LaTeX when present, else the seed's; pi bound."""
    lx = None
    if manager is not None:
        for row in ((getattr(manager, 'objectTables', None) or {}).get('EquationDefinition') or {}).values():
            if _g(row, 'name') == name:
                lx = loads(_g(row, 'definition', ''), {}).get('latexExpression')
    if not lx:
        from mech_screw.mech_screw_seed import SEED_SCREW_EQUATIONS_SPEC
        lx = {e['name']: e['latex'] for e in SEED_SCREW_EQUATIONS_SPEC}[name]
    key = (lx, tuple(sorted(b)))
    if key not in _EQ:
        import sympy
        from polariNoCode.equation_executor import _parse_latex_to_sympy
        expr = _parse_latex_to_sympy(lx)
        syms = {str(s): s for s in expr.free_symbols}
        if 'pi' in syms:
            expr = expr.subs(syms['pi'], sympy.pi)
        _EQ[key] = sympy.lambdify([sympy.Symbol(k) for k in sorted(b)], expr, modules='math')
    return float(_EQ[key](*[b[k] for k in sorted(b)]))


def _worst(vs):
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def _material(manager, ref, key):
    """(value, provenance) from the material rows (composition's lookup); without a manager, mech's registry."""
    if not ref:
        return None, 'no material'
    if manager is not None:
        try:
            from composition.custom.data_refs import material_prop
            v, prov = material_prop(manager, ref, key)
            if v is not None:
                return float(v), prov or 'material row'
        except Exception:                                  # noqa: BLE001 - an unreadable row is unknown, not a crash
            pass
    try:
        from mech.custom.registry.material_properties import PROPERTIES
        e = (PROPERTIES.get(ref) or {}).get(key)
        if e:
            return float(e[0]), 'mech registry (%s)' % e[2]
    except ImportError:
        pass
    return None, 'no %s for %s' % (key, ref)


def _rating(manager, part, key):
    r = next((x for x in _rows(manager, 'MechScrewPartRating') if _g(x, 'part_ref') == part and _g(x, 'key') == key),
             None)
    return (None, '') if r is None else (_num(_g(r, 'value')), '%s [%s]' % (_g(r, 'source'), _g(r, 'source_label')))


def _geometry(manager, size):
    form = _row(manager, 'MechThreadForm', _g(size, 'form_ref'))
    d, P = _num(_g(size, 'd_mm')), _num(_g(size, 'pitch_mm'))
    starts = int(_num(_g(size, 'starts', 1)) or 1)
    out = dict(thread=_g(size, 'name'), d_mm=d, pitch_mm=P, starts=starts, lead_mm=starts * P if P else None,
               form=_g(form, 'name') if form else '', verified=bool(_g(form, 'factors_verified', False)) if form else False)
    if form is None or not _num(_g(form, 'pitch_dia_factor')):
        out.update(pitch_dia_mm=None, minor_dia_mm=None, depth_mm=None,
                   gap='form factors not held for %s' % (_g(form, 'name') if form else 'missing form'))
        return out
    k1 = _num(_g(form, 'minor_dia_factor'))
    minor = _eq('eq-screw-minor-diameter', manager, d=d, k=k1, P=P)
    for lo, hi, ac, *_ in loads(_g(form, 'crest_clearance_json', '[]'), []):
        if lo <= d <= hi:
            minor -= 2 * ac                                 # trapezoid: d3 = d - (P + 2 a_c)
            out['crest_clearance_mm'] = ac
    out.update(pitch_dia_mm=_eq('eq-screw-pitch-diameter', manager, d=d, k=_num(_g(form, 'pitch_dia_factor')), P=P),
               minor_dia_mm=minor, depth_mm=_num(_g(form, 'depth_factor')) * P,
               half_angle_rad=math.radians(_num(_g(form, 'flank_angle_deg')) / 2.0),
               basis='%s (%s)' % (_g(form, 'basis_ref'), _g(form, 'basis_note')))
    return out


@read_only
def thread_geometry(manager=None, thread=''):
    size = _row(manager, 'MechThreadSize', thread)
    if size is None:
        return dict(ok=False, error='unknown thread %r' % thread)
    return dict(ok=True, **_geometry(manager, size))


@read_only
def screw_axis_check(manager=None, shaft='', thread='', length_mm=None, material_ref='', end_fixity='fixity:fixed-pinned',
                     speed_rpm=None, axial_load_N=None, compressive=None, nut='', mean_speed_rpm=None,
                     mean_load_N=None, delta_T_K=None, margin=None, friction_mu=None, root_dia_mm=None):
    # a solution passes '' / None for params it was not given, which would override the defaults: restore them, and
    # say in the result when the fixity was assumed rather than stated
    fixity_assumed = not end_fixity
    end_fixity = end_fixity or 'fixity:fixed-pinned'
    # the load direction is stated or unknown: an unstated direction is never taken as tension (review 2026-12-15)
    direction = ('compression' if compressive in (True, 'true', 'True', 1, '1', 'yes', 'compression') else
                 'tension' if compressive in (False, 'false', 'False', 0, '0', 'no', 'tension') else '')
    sh = _row(manager, 'MechScrewShaft', shaft)
    if shaft and sh is None:
        return dict(ok=False, error='unknown shaft %r' % shaft)
    thread = thread or _g(sh, 'thread_size_ref') if sh is not None else thread
    size = _row(manager, 'MechThreadSize', thread)
    if size is None:
        return dict(ok=False, error='unknown thread %r' % thread)
    L_mm = _num(length_mm) or (_num(_g(sh, 'length_mm')) if sh is not None else None)
    material_ref = material_ref or (_g(sh, 'material_ref') if sh is not None else '')
    geo = _geometry(manager, size)
    dr = _num(root_dia_mm) or (_num(_g(sh, 'root_dia_mm')) if sh is not None else None) or geo.get('minor_dia_mm')
    fix = _row(manager, 'MechScrewEndFixity', end_fixity)
    m = _num(margin) or CRITICAL_MARGIN_DEFAULT
    checks = {}
    E, e_src = _material(manager, material_ref, 'youngs_modulus_gpa')
    rho, r_src = _material(manager, material_ref, 'density_kg_m3')
    need = [n for n, v in (('length', L_mm), ('root diameter', dr), ('end fixity', fix), ('Young modulus', E),
                           ('density', rho)) if not v]
    n = _num(speed_rpm)
    if need or n is None:
        checks['whirl'] = dict(verdict='unknown', reason='missing: ' + ', '.join(need + ([] if n is not None else ['speed_rpm'])))
    else:
        n1 = _eq('eq-screw-whirl-speed', manager, B=_num(_g(fix, 'beta1L')), D=dr / 1000, L=L_mm / 1000,
                 E=E * 1e9, R=rho) * 60.0
        checks['whirl'] = dict(verdict='passes' if n <= m * n1 else 'fails', critical_rpm=round(n1),
                               allowed_rpm=round(m * n1), speed_rpm=n, margin=m,
                               fixity_label=_g(fix, 'beta_label'), sources=[e_src, r_src])
    F = _num(axial_load_N)
    if direction == 'tension':
        checks['buckling'] = dict(verdict='passes', reason='screw in tension under the stated load')
    elif not direction:
        checks['buckling'] = dict(verdict='unknown', reason='load direction not stated: set compressive to true '
                                                            '(the load compresses the screw) or false (tension)')
    elif need or F is None:
        checks['buckling'] = dict(verdict='unknown', reason='missing: ' + ', '.join(need + ([] if F is not None else ['axial_load_N'])))
    else:
        pcr = _eq('eq-screw-buckling-load', manager, E=E * 1e9, D=dr / 1000, K=_num(_g(fix, 'K')), L=L_mm / 1000)
        checks['buckling'] = dict(verdict='passes' if F <= m * pcr else 'fails', critical_N=round(pcr),
                                  allowed_N=round(m * pcr), load_N=F, K_label=_g(fix, 'K_label'))
    nt = _row(manager, 'MechScrewNut', nut)
    ball = (nt is not None and _g(nt, 'nut_kind') == 'ball-nut') or str(_g(size, 'form_ref')).startswith('thread-form:ball')
    if not ball and geo.get('pitch_dia_mm'):
        from mech.mech_physics_equations_seed import mech_eq
        mu, mu_src = (_num(friction_mu), 'stated') if _num(friction_mu) else (_rating(manager, nut, 'friction_mu') if nut else (None, ''))
        if mu is None:
            from mech.objects.mech_gantry._shared import MECH_LEADSCREW_FRICTION
            mu, mu_src = MECH_LEADSCREW_FRICTION, 'mech MECH_LEADSCREW_FRICTION (a KNOB, unsourced)'
        tl = mech_eq('eq-mech-lead-angle-tangent', manager, L=geo['lead_mm'], D=geo['pitch_dia_mm'])
        mup = mech_eq('eq-mech-thread-flank-friction', manager, mu=mu, alpha=geo['half_angle_rad'])
        checks['efficiency'] = dict(
            verdict='passes', eta=round(mech_eq('eq-mech-leadscrew-efficiency', manager, t=tl, mu=mup), 3),
            back_drives=mech_eq('eq-mech-leadscrew-backdrive-margin', manager, t=tl, mu=mup) > 0,
            lead_angle_deg=round(math.degrees(math.atan(tl)), 2), friction=mu, friction_source=mu_src,
            note='informational; a vertical axis that must hold needs a brake whatever the margin (survey Q4)')
        if nt is not None:
            turns = _num(_g(nt, 'engaged_turns'))
            depth = _num(_g(nt, 'engaged_depth_mm')) or geo['depth_mm']
            pv_lim, pv_src = _rating(manager, nut, 'PV_limit_MPa_m_s')
            if not turns or F is None or n is None:
                checks['nut_pv'] = dict(verdict='unknown', reason='needs the nut\'s engaged turns, axial_load_N and speed_rpm')
            else:
                p = _eq('eq-screw-nut-bearing-pressure', manager, F=F, M=geo['pitch_dia_mm'], H=depth, N=turns)
                v = _eq('eq-screw-sliding-speed', manager, M=geo['pitch_dia_mm'], n=n / 60.0, a=math.atan(tl))
                checks['nut_pv'] = (dict(verdict='unknown', p_MPa=round(p, 3), v_m_s=round(v, 4), pv=round(p * v, 4),
                                         reason='no PV rating row for this nut (D-msr-2)') if pv_lim is None else
                                    dict(verdict='passes' if p * v <= pv_lim else 'fails', p_MPa=round(p, 3),
                                         v_m_s=round(v, 4), pv=round(p * v, 4), limit=pv_lim, source=pv_src))
    if ball:
        C, c_src = _rating(manager, nut, 'C_dynamic_N') if nut else (None, '')
        Fm, nm = _num(mean_load_N) or F, _num(mean_speed_rpm) or n
        if C is None or not Fm or not nm:
            checks['life'] = dict(verdict='unknown', reason='needs the nut\'s own C rating row (D-msr-2), mean load '
                                                            'and mean speed')
        else:
            checks['life'] = dict(verdict='needs-check', L10_h=round(_eq('eq-screw-ball-l10-hours', manager, C=C, F=Fm,
                                                                         n=nm)), source=c_src,
                                  reason='compare with the required duty; >= 1 week continuous is the pass bar')
        checks['efficiency'] = dict(verdict='unknown', reason='ball-screw efficiency has no open data; mech uses a '
                                                              '0.90 KNOB')
    dT = _num(delta_T_K)
    if dT is not None:
        # the material rows' canonical key is thermalExpansion (materialsScience vocabulary; cte_per_k is an alias no
        # table holds, so this check was always unknown - review 2026-12-15)
        a, a_src = _material(manager, material_ref, 'thermalExpansion')
        if a is None:
            a, a_src = _material(manager, material_ref, 'cte_per_k')
        checks['thermal'] = (dict(verdict='unknown', reason=a_src) if a is None or not L_mm else
                             dict(verdict='needs-check', growth_mm=round(_eq('eq-screw-thermal-growth', manager, A=a,
                                                                             L=L_mm, T=dT), 4), source=a_src))
    return dict(ok=True, verdict=_worst([c['verdict'] for c in checks.values()]), thread=_g(size, 'name'),
                shaft=shaft, length_mm=L_mm, root_dia_mm=dr, material_ref=material_ref, end_fixity=end_fixity, end_fixity_assumed=fixity_assumed,
                geometry=geo, checks=checks)


@read_only
def basis_register(manager=None):
    out = []
    for cls in ('MechThreadForm', 'MechScrewNutMechanism', 'MechScrewNut'):
        for r in _rows(manager, cls):
            out.append(dict(kind=cls, name=_g(r, 'name'), basis_kind=_g(r, 'basis_kind'), basis_ref=_g(r, 'basis_ref'),
                            status=_g(r, 'basis_status'), note=_g(r, 'basis_note'), licence=_g(r, 'licence'),
                            source=_g(r, 'source'), uspto_check_owed=_g(r, 'basis_kind') == 'expired-patent'
                            and not _g(r, 'uspto_confirmed', False)))
    return dict(ok=True, rows=out)
