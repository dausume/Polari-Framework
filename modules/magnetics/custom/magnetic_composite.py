"""
@module magnetics.custom.magnetic_composite

arc mcl engine: magnetic behaviour classes of a material, the materials a motor part can use, and whether two materials
can be composited (and what the composite does). Rows: magnetics.objects.magnetic_class (vocabularies and seeds in its
_shared). Reuses composition.custom.part_roles.role_viability for the property checks of each part's active roles.

Effective properties of a two-phase composite (isotropic, random):
  permeability   Hashin-Shtrikman bounds (Hashin & Shtrikman, J. Appl. Phys. 33, 3125 (1962)). Lower bound = the
                 low-mu phase as the matrix (isolated magnetic grains: powder / bonded cores); upper bound = the
                 high-mu phase continuous. The true value depends on the microstructure; FEM (msci-22) narrows it.
  saturation     the volume average of the phases' saturation flux density (magnetisations add at saturation).
  conduction     the composite conducts if the conducting phase is above the percolation threshold, ~0.16 by volume
                 for random 3-D packings (Scher & Zallen, J. Chem. Phys. 53, 3759 (1970)); below it, it is limited
                 by the matrix.
  temperature    the lowest ordering (Curie) temperature of an ordered phase caps the composite; a non-ordered binder's
                 own limit is a separate (thermal) check and is reported as a gap here.
"""
import json

from magnetics.objects.magnetic_class._shared import (EXCHANGE_SPRING, ORDER_GROUP, ORDERED, coercivity_class,
                                                      conduction_class)

PERCOLATION_PHI = 0.16
#: KNOB: margin below the ordering temperature a part may run at (magnetisation falls steeply near Tc)
ORDER_TEMP_MARGIN_K = 50.0


def _rows(manager, cls):
    return list(getattr(manager, 'objectTables', {}).get(cls, {}).values())


def _named(manager, cls, name):
    return next((r for r in _rows(manager, cls) if getattr(r, 'name', '') == name), None)


def _j(row, field, default):
    try:
        return json.loads(getattr(row, field, '') or json.dumps(default))
    except (TypeError, ValueError):
        return default


def _prop(option, key):
    e = _j(option, 'properties_json', {}).get(key)
    return (e.get('value'), e.get('provenance', '')) if isinstance(e, dict) else (None, '')


def classes_of(manager, option_name):
    """The option's ordering (cited, from its MaterialMagneticProfile) and its coercivity / conduction classes
    (DERIVED from h_c and sigma; '' when the property is not stated)."""
    opt = _named(manager, 'MagneticMaterialOption', option_name)
    if opt is None:
        raise ValueError('no MagneticMaterialOption %r' % option_name)
    prof = next((p for p in _rows(manager, 'MaterialMagneticProfile') if p.option_ref == option_name), None)
    ordering = getattr(prof, 'ordering', '') if prof else ''
    hc, hc_src = _prop(opt, 'h_c_ka_m')
    sigma, s_src = _prop(opt, 'sigma_s_m')
    gaps = []
    if not ordering:
        gaps.append('ordering: no MaterialMagneticProfile')
    if ordering in ORDERED:
        coer = coercivity_class(hc * 1e3 if hc is not None else None)
        if not coer:
            gaps.append('coercivity class: h_c not stated')
    else:
        coer = 'not-applicable' if ordering else ''
    cond = conduction_class(sigma)
    if not cond:
        gaps.append('conduction class: sigma not stated')
    t = getattr(prof, 'ordering_temp_c', -1) if prof else -1
    if ordering in ORDERED and (t is None or t < 0):
        gaps.append('ordering (Curie) temperature undetermined')
    if ordering and ordering not in ORDERED and ordering != 'superparamagnetic' and (t is None or t < 0) \
            and ordering not in ('diamagnetic', 'paramagnetic'):
        gaps.append('%s ordering temperature undetermined' % getattr(prof, 'ordering_temp_kind', ''))
    mu, _ = _prop(opt, 'mu_r_eff')
    bsat, _ = _prop(opt, 'b_sat_t')
    return {'option': option_name, 'ordering': ordering,
            'active_phase_ordering': getattr(prof, 'active_phase_ordering', '') if prof else '',
            'matrix_ordering': getattr(prof, 'matrix_ordering', '') if prof else '',
            'coercivity': coer, 'h_c_a_m': hc * 1e3 if hc is not None else None, 'h_c_source': hc_src,
            'conduction': cond, 'sigma_s_m': sigma, 'sigma_source': s_src, 'mu_r': mu, 'b_sat_t': bsat,
            'ordering_temp_c': t if (t is not None and t >= 0) else None,
            'ordering_temp_basis': getattr(prof, 'ordering_temp_basis', '') if prof else '',
            'ordering_temp_source': getattr(prof, 'ordering_temp_source', '') if prof else '',
            'ordering_temp_kind': getattr(prof, 'ordering_temp_kind', '') if prof else '',
            'anisotropy': getattr(prof, 'anisotropy', '') if prof else '',
            'alignment': getattr(prof, 'alignment', '') if prof else '',
            'microstructure': getattr(prof, 'microstructure', '') if prof else '',
            'functional': _j(prof, 'functional_json', []) if prof else [],
            'mechanism': getattr(prof, 'mechanism', '') if prof else '', 'gaps': gaps}


def hs_bounds(mu1, mu2, phi2):
    """Hashin-Shtrikman (lower, upper) effective relative permeability of phase 1 (fraction 1-phi2) + phase 2."""
    phi1 = 1.0 - phi2
    lo_m, hi_m = (mu1, mu2) if mu1 <= mu2 else (mu2, mu1)
    phi_lo, phi_hi = (phi1, phi2) if mu1 <= mu2 else (phi2, phi1)
    if hi_m == lo_m:
        return lo_m, lo_m
    lower = lo_m + phi_hi / (1.0 / (hi_m - lo_m) + phi_lo / (3.0 * lo_m))
    upper = hi_m + phi_lo / (1.0 / (lo_m - hi_m) + phi_hi / (3.0 * hi_m))
    return lower, upper


def _rule(manager, a, b):
    x, y = sorted((a, b))
    return _named(manager, 'MagneticCompositeRule', 'comp:%s+%s' % (x, y))


def composite_check(manager, option_a='', option_b='', fraction_b='0.5', operating_temp_c=''):
    """Can A and B be composited, and what would the composite be? fraction_b = volume fraction of B."""
    phi = float(fraction_b)
    if not 0.0 <= phi <= 1.0:
        return {'ok': False, 'error': 'fraction_b must be a volume fraction in [0, 1]'}
    try:
        A, B = classes_of(manager, option_a), classes_of(manager, option_b)
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    gaps = ['A: ' + g for g in A['gaps']] + ['B: ' + g for g in B['gaps']]
    rule = _rule(manager, A['ordering'], B['ordering']) if A['ordering'] and B['ordering'] else None
    out = {'ok': True, 'a': A, 'b': B, 'fraction_b': phi,
           'honesty': 'Compositing does not amplify beyond the constituents: permeability lies within the '
                      'Hashin-Shtrikman bounds, saturation is the volume average. A composite tunes the trade-off.'}
    if rule is None:
        out['verdict'] = 'unassessed'
        gaps.append('no MagneticCompositeRule for %s + %s' % (A['ordering'] or '?', B['ordering'] or '?'))
    else:
        out['rule'] = {k: getattr(rule, k) for k in ('name', 'coupling_scale', 'effective_rule', 'process_hazards',
                                                     'default_verdict', 'description', 'source')}
        out['rule']['tunes'] = _j(rule, 'tunes_json', [])
        out['verdict'] = rule.default_verdict
    # effective permeability
    ma, mb = A['mu_r'], B['mu_r']
    if ma is None and A['ordering'] not in ORDERED and A['ordering']:
        ma = 1.0
    if mb is None and B['ordering'] not in ORDERED and B['ordering']:
        mb = 1.0
    if ma is not None and mb is not None:
        lo, hi = hs_bounds(float(ma), float(mb), phi)
        out['mu_r_bounds'] = {'lower': lo, 'upper': hi, 'basis': 'derived', 'rule': 'Hashin-Shtrikman 1962',
                              'note': 'lower = isolated grains of the high-mu phase in the low-mu matrix'}
    else:
        gaps.append('mu_r of %s not stated: no permeability bounds' % ('A' if ma is None else 'B'))
    # saturation: volume average (non-ordered phase contributes 0)
    sa = A['b_sat_t'] if A['ordering'] in ORDERED else (0.0 if A['ordering'] else None)
    sb = B['b_sat_t'] if B['ordering'] in ORDERED else (0.0 if B['ordering'] else None)
    if sa is not None and sb is not None:
        out['b_sat_t'] = {'value': (1 - phi) * float(sa) + phi * float(sb), 'basis': 'derived',
                          'rule': 'volume average of saturation'}
    else:
        gaps.append('b_sat of an ordered phase not stated: no composite saturation')
    # conduction (percolation)
    conducting = [(n, f) for n, X, f in (('A', A, 1 - phi), ('B', B, phi)) if X['conduction'] == 'conductor']
    if conducting:
        n, f = conducting[0] if len(conducting) == 1 else ('both', 1.0)
        out['conduction'] = ('conducting: the conducting phase (%s, %.2f) is above percolation ~%.2f' % (n, f,
                             PERCOLATION_PHI) if f > PERCOLATION_PHI else
                             'below percolation (%s %.2f < ~%.2f): conduction limited by the other phase; eddy '
                             'loss stays low if grains are insulated' % (n, f, PERCOLATION_PHI))
    # temperature cap
    temps = [(X['option'], X['ordering_temp_c']) for X in (A, B) if X['ordering'] in ORDERED]
    known = [t for t in temps if t[1] is not None]
    if known:
        lim_opt, lim = min(known, key=lambda t: t[1])
        out['ordering_temp_limit_c'] = {'value': lim, 'set_by': lim_opt, 'margin_k': ORDER_TEMP_MARGIN_K,
                                        'max_operating_c': lim - ORDER_TEMP_MARGIN_K}
        if operating_temp_c not in ('', None) and float(operating_temp_c) > lim - ORDER_TEMP_MARGIN_K:
            out['verdict'] = 'incompatible-at-temperature'
    if len(known) < len(temps):
        gaps.append('an ordered phase has no ordering temperature: temperature cap incomplete')
    if any(X['ordering'] not in ORDERED for X in (A, B)):
        gaps.append('the non-magnetic phase\'s own temperature limit (binder softening) is a thermal check, not '
                    'assessed here')
    # classes whose ordering temperature changes what they ARE at the operating temperature
    if operating_temp_c not in ('', None):
        top = float(operating_temp_c)
        for X in (A, B):
            g, tc = ORDER_GROUP.get(X['ordering'], ''), X['ordering_temp_c']
            if g == 'superconducting' and (tc is None or top >= tc):
                out['verdict'] = 'incompatible-at-temperature'
                out.setdefault('temperature_notes', []).append(
                    '%s is not superconducting at %s C (Tc %s C)' % (X['option'], top, tc))
            elif g in ('compensated', 'weak-net', 'frustrated') and tc is not None and top >= tc:
                out.setdefault('temperature_notes', []).append(
                    '%s is above its %s temperature (%s C): paramagnetic here' % (X['option'], X['ordering_temp_kind'],
                                                                              tc))
    if 'conditional-cryogenic' == out.get('verdict'):
        out.setdefault('temperature_notes', []).append('needs a cryostat: a superconducting phase is involved')
    # aligned magnets: alignment must survive the composite process
    for X in (A, B):
        if X['coercivity'] == 'hard' and X['alignment'] == 'aligned':
            out.setdefault('process_notes', []).append(
                '%s is an ALIGNED grade: the composite must be formed in an aligning field or it becomes isotropic '
                '(lower remanence)' % X['option'])
    # hard + soft: exchange spring
    if {A['coercivity'], B['coercivity']} == {'hard', 'soft'}:
        out['exchange_spring'] = EXCHANGE_SPRING
        if out.get('verdict') == 'compatible':
            out['verdict'] = 'conditional'
    # galvanic: both conductors in contact
    if A['conduction'] == 'conductor' and B['conduction'] == 'conductor':
        oa = _named(manager, 'MagneticMaterialOption', option_a)
        ob = _named(manager, 'MagneticMaterialOption', option_b)
        ra, rb = sorted((getattr(oa, 'msci_material_ref', ''), getattr(ob, 'msci_material_ref', '')))
        gal = [r for r in _rows(manager, 'MaterialInteraction') if r.kind == 'galvanic'
               and (r.material_a_ref, r.material_b_ref) == (ra, rb)]
        if gal:
            out['galvanic'] = [{'property': r.property, 'value': r.value, 'text': r.text_value, 'unit': r.unit,
                                'basis': r.basis, 'source': r.source} for r in gal]
        else:
            gaps.append('galvanic: no MaterialInteraction %s~%s#galvanic (two conductors in contact)' % (ra, rb))
    out['gaps'] = gaps
    return out


def _slot_screen(cls, slot):
    allowed = {'ordering': _j(slot, 'allowed_ordering_json', []), 'coercivity': _j(slot, 'allowed_coercivity_json', []),
               'conduction': _j(slot, 'allowed_conduction_json', [])}
    reasons, unknown = [], []
    need = _j(slot, 'required_effects_json', [])
    if need and not set(need) & set(cls.get('functional') or []):
        reasons.append('needs one of the effects %s; has %s' % (need, cls.get('functional') or 'none'))
    for axis, allow in allowed.items():
        v = cls[axis]
        if not v:
            unknown.append(axis)
        elif allow and v not in allow:
            reasons.append('%s is %s; the part allows %s' % (axis, v, allow))
    return reasons, unknown


def part_materials(manager, slot='', motor_kind='', field_change_time_s='', wall_thickness_m='', wall_radius_m='',
                   eddy_tau_s=''):
    """Which magnetic material options can make this motor part: the class screen (ordering / coercivity /
    conduction) AND the part's active roles (composition.custom.part_roles property checks). Timing evidence
    (field_change_time_s + wall_thickness_m [+ wall_radius_m for a tube], or eddy_tau_s) makes the field-inert
    conductivity check timing-aware: a conductor passes when its eddy time constant is small against the field
    change."""
    timing = {k: v for k, v in (('field_change_time_s', field_change_time_s), ('wall_thickness_m', wall_thickness_m),
                                ('wall_radius_m', wall_radius_m), ('eddy_tau_s', eddy_tau_s)) if v not in ('', None)}
    from composition.custom.part_roles import role_viability
    s = _named(manager, 'MotorPartSlot', slot)
    if s is None:
        return {'ok': False, 'error': 'no MotorPartSlot %r (known: %s)' % (
            slot, sorted(r.name for r in _rows(manager, 'MotorPartSlot')))}
    kinds = _j(s, 'motor_kinds_json', ['*'])
    if motor_kind and '*' not in kinds and motor_kind not in kinds:
        return {'ok': True, 'slot': slot, 'motor_kind': motor_kind, 'applies': False,
                'note': '%s does not occur in a %s (it occurs in %s)' % (slot, motor_kind, kinds)}
    roles = _j(s, 'active_roles_json', [])
    out = {'viable': [], 'unassessed': [], 'unviable': []}
    for opt in _rows(manager, 'MagneticMaterialOption'):
        try:
            c = classes_of(manager, opt.name)
        except ValueError:
            continue
        reasons, unknown = _slot_screen(c, s)
        rv = role_viability(manager, opt.name, roles, timing=timing or None)
        role_verdict = rv.get('overall') or rv.get('verdict')
        fails = [ch for ch in rv.get('checks', []) if ch.get('verdict') == 'fail']
        un = [ch for ch in rv.get('checks', []) if ch.get('verdict') == 'unassessed']
        entry = {'option': opt.name, 'classes': {k: c[k] for k in ('ordering', 'coercivity', 'conduction')},
                 'class_reasons': reasons, 'class_unknown': unknown, 'role_verdict': role_verdict,
                 'role_fails': ['%s: %s %s %s (is %s)' % (f['role'], f['property'], f['test'], f['threshold'],
                                                          f['value']) for f in fails],
                 'role_unassessed': sorted({'%s: %s' % (u['role'], u['property']) for u in un}),
                 'ordering_temp_c': c['ordering_temp_c'],
                 'eddy_timing': next((ch['eddy_timing'] for ch in rv.get('checks', []) if ch.get('eddy_timing')),
                                     None)}
        if reasons or fails:
            out['unviable'].append(entry)
        elif unknown or un or role_verdict != 'viable':
            out['unassessed'].append(entry)
        else:
            out['viable'].append(entry)
    return {'ok': True, 'slot': slot, 'display_name': s.display_name, 'description': s.description,
            'roles': roles, 'motor_kinds': kinds, 'timing': timing, 'counts': {k: len(v) for k, v in out.items()}, **out}


def material_class_table(manager):
    """Every option with its ordering / coercivity / conduction classes and ordering temperature."""
    rows = []
    for opt in _rows(manager, 'MagneticMaterialOption'):
        c = classes_of(manager, opt.name)
        rows.append({k: c[k] for k in ('option', 'ordering', 'active_phase_ordering', 'matrix_ordering', 'coercivity',
                                       'conduction', 'anisotropy', 'alignment', 'microstructure', 'functional',
                                       'ordering_temp_c', 'ordering_temp_kind', 'gaps')})
    for p in _rows(manager, 'MaterialMagneticProfile'):
        if getattr(p, 'option_ref', ''):
            continue
        rows.append({'option': '', 'reference_material': p.material_name, 'ordering': p.ordering,
                     'active_phase_ordering': '', 'matrix_ordering': '', 'coercivity': '', 'conduction': '',
                     'ordering_temp_c': p.ordering_temp_c if p.ordering_temp_c >= 0 else None,
                     'ordering_temp_kind': p.ordering_temp_kind, 'functional': _j(p, 'functional_json', []),
                     'gaps': [] if p.ordering_temp_c >= 0 or p.ordering == 'superparamagnetic' else
                     ['%s temperature not stated in the fetched source' % p.ordering_temp_kind]})
    covered = sorted({r['ordering'] for r in rows})
    from magnetics.objects.magnetic_class._shared import ORDERING
    return {'ok': True, 'ordering_classes_covered': covered,
            'ordering_classes_missing': [o for o in ORDERING if o not in covered],
            'rows': sorted(rows, key=lambda r: (r['ordering'], r['coercivity'], r['option'] or
                                                r.get('reference_material', '')))}
