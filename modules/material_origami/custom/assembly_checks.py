"""
@module material_origami.custom.assembly_checks

mor-2: folded units joined into assemblies, wood damping elements and one-time crush fuses. Read-only checks; every
missing value gives `unknown`, never a pass.

- unit_check: every fold of every sheet of a unit through mor-1's fold_line_check (worst verdict).
- assembly_check:
    mobility    Gruebler / Kutzbach in 3-D, M = 6 (N - 1) - sum c_k (N bodies incl. the datum, c_k the DOF each joint
                removes; family defaults JOINT_FAMILY_DOF [I], overridable per joint). M > intended: a mechanism
                (fails); M < intended: over-constrained (needs-check: elastic averaging or a fitted closure member).
    error       D-msj-4: grid / self-locating datum -> the worst single joint error (errors do not add); chain ->
                along the longest run, worst case sum e and RSS sqrt(sum e^2) against allowed_error_mm. A loop needs
                a closure member.
    wood@metal  per joint between a plywood unit and a metal unit: wood MC <= 15 % (no corrosion below, Zelinka 2014
                FPL-GTR-220), wood surface <= 80 C (Wood Handbook ch. 18), aluminium isolated from wood, 300-series
                stainless fasteners, attach by bearing (a friction clamp loses its preload: Wakashima 2019, ~15 % left
                at 50 years), and never wood in SERIES in the metal load path.
- damping_check: placement (series refused); eta_mode = f eta_wood + (1 - f) eta_metal (modal strain energy, f the
  element's share of the mode's strain energy: stated, or k_e / (k_e + k_m) for a parallel element under the same
  deformation); the band's measured MC / temperature range against the assembly's service values; reversed-bending
  fatigue <= 28 % of MOR (Wood Handbook Table 5-17, low end) with cycles past 30e6 flagged as extrapolation.
  Not covered: joint damping (larger than material damping in bolted frames, and it drifts as preload decays),
  shear-layer (constrained-layer) elements without a stated f (needs RKU / FE).
- fuse_check: never trips in normal running (plateau_low >= margin x normal max), protects (plateau_high < the weakest
  member), absorbs the fault energy (plateau_low x stroke), has a detection channel that stops the machine (coded
  break-wire in the HARDWARE enable loop and / or a geometry lock), and is intact.
"""
import math

from polariNoCode.analysis_calls import read_only

from material_origami.custom.origami_checks import _g, _num, _rows, _worst, fold_line_check
from material_origami.objects.origami._shared import (JOINT_FAMILY_DOF, SRC_FPL220, SRC_MSE, SRC_WAKASHIMA, SRC_WHB,
                                                      STAINLESS_KEYS, WOOD_FATIGUE_TESTED_CYCLES,
                                                      WOOD_MC_CORROSION_MAX_PCT, WOOD_REVERSED_FATIGUE_FRAC,
                                                      WOOD_SURFACE_MAX_C, loads)


def _by(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _pos(x):
    v = _num(x)
    return v if v is not None and v > 0 else None


def _c(verdict, **kw):
    return dict(verdict=verdict, **kw)


# ---- units ----------------------------------------------------------------------------------------------------------
@read_only
def unit_check(manager=None, unit=''):
    """every fold line of every sheet of the unit, checked by mor-1 (basis, pattern rules, radius, hand force)."""
    u = _by(manager, 'OrigamiUnit', unit)
    if u is None:
        return dict(unit=unit, verdict='unknown', why='no OrigamiUnit %r' % unit)
    sheets = loads(_g(u, 'sheet_refs_json', '[]'), [])
    folds = []
    for s in sheets:
        for fl in sorted((r for r in _rows(manager, 'OrigamiFoldLine') if _g(r, 'sheet_ref') == s),
                         key=lambda r: _num(_g(r, 'fold_order')) or 0):
            out = fold_line_check(manager, fold_line=_g(fl, 'name'))
            folds.append(dict(fold_line=_g(fl, 'name'), sheet=s, verdict=out.get('verdict', 'unknown'),
                              checks={k: v.get('verdict') for k, v in (out.get('checks') or {}).items()},
                              error=out.get('error')))
    if not folds:
        return dict(unit=unit, role=_g(u, 'role'), sheets=sheets, folds=[], verdict='unknown',
                    why='the unit has no fold lines on its sheets')
    return dict(unit=unit, role=_g(u, 'role'), sheets=sheets, folds=folds,
                verdict=_worst([f['verdict'] for f in folds]))


def _unit_kind(manager, asm, inst):
    """('plywood' / 'metal' / None, material_key) of a unit instance: from its sheets."""
    if inst == 'datum':
        return None, ''
    ref = next((x.get('unit_ref') for x in loads(_g(asm, 'units_json', '[]'), []) if x.get('id') == inst), inst)
    u = _by(manager, 'OrigamiUnit', ref)
    if u is None:
        return None, ''
    kinds = [(_g(s, 'sheet_kind'), _g(s, 'material_key')) for s in
             (_by(manager, 'OrigamiSheet', n) for n in loads(_g(u, 'sheet_refs_json', '[]'), [])) if s is not None]
    if not kinds:
        return None, ''
    return kinds[0]


# ---- assemblies -----------------------------------------------------------------------------------------------------
def _mobility(manager, asm, joints):
    bodies = {x.get('id') for x in loads(_g(asm, 'units_json', '[]'), []) if x.get('id')}
    for j in joints:
        bodies |= {_g(j, 'unit_a'), _g(j, 'unit_b')}
    bodies.discard('')
    per, unknown = [], []
    for j in joints:
        c = int(_num(_g(j, 'constrained_dof')) or 0)
        src = 'joint instance'
        if not c:
            jt = _by(manager, 'OrigamiJointType', _g(j, 'joint_type_ref'))
            c = JOINT_FAMILY_DOF.get(_g(jt, 'family')) if jt is not None else None
            src = 'family default [I]'
        if not c:
            unknown.append(_g(j, 'name'))
            continue
        per.append(dict(joint=_g(j, 'name'), removes=c, source=src))
    if unknown:
        return _c('unknown', why='DOF not known for %s (no joint type / family)' % ', '.join(unknown))
    n = len(bodies)
    m = 6 * (n - 1) - sum(p['removes'] for p in per)
    want = int(_num(_g(asm, 'intended_mobility')) or 0)
    if m > want:
        v, why = 'fails', 'a mechanism: %d DOF more than intended' % (m - want)
    elif m < want:
        v, why = 'needs-check', ('over-constrained by %d: needs elastic averaging or a fitted closure member '
                                 '(D-msj-4)' % (want - m))
    else:
        v, why = 'passes', 'exactly constrained'
    return _c(v, bodies=n, joints=per, mobility=m, intended=want, why=why,
              model='Gruebler / Kutzbach 3-D, M = 6 (N - 1) - sum c_k')


def _longest_run(edges):
    """the longest simple path by joint count in a small graph (exhaustive DFS; assemblies are small)."""
    adj = {}
    for e in edges:
        a, b = _g(e, 'unit_a'), _g(e, 'unit_b')
        adj.setdefault(a, []).append((b, e))
        adj.setdefault(b, []).append((a, e))
    best = []

    def dfs(node, seen, path):
        nonlocal best
        if len(path) > len(best):
            best = list(path)
        for nb, e in adj.get(node, []):
            if nb not in seen:
                seen.add(nb)
                path.append(e)
                dfs(nb, seen, path)
                path.pop()
                seen.discard(nb)
    for start in adj:
        dfs(start, {start}, [])
    return best


def _error_budget(asm, joints):
    allowed = _pos(_g(asm, 'allowed_error_mm'))
    errs = {_g(j, 'name'): _num(_g(j, 'error_mm')) for j in joints}
    missing = sorted(k for k, v in errs.items() if v is None or v <= 0)
    nodes = {_g(j, 'unit_a') for j in joints} | {_g(j, 'unit_b') for j in joints}
    loops = len(joints) - len(nodes) + 1 if joints else 0   # independent cycles of a connected graph
    loop = None
    if loops > 0:
        loop = _c('passes' if _g(asm, 'closure_unit') else 'needs-check', loops=loops,
                  closure_unit=_g(asm, 'closure_unit') or None,
                  why=None if _g(asm, 'closure_unit') else 'closed loop(s) with no closure member named (D-msj-4)')
    if missing:
        return _c('unknown', why='error_mm not stated for %s' % ', '.join(missing), loops=loop)
    if allowed is None:
        return _c('unknown', why='allowed_error_mm not stated', loops=loop)
    kind = _g(asm, 'datum_kind') or 'grid'
    if kind in ('grid', 'self-locating'):
        worst = max(errs.values()) if errs else 0.0
        v = 'passes' if worst <= allowed else 'fails'
        out = _c(v, datum_kind=kind, worst_joint_mm=worst, allowed_mm=allowed,
                 why='errors do not add on a %s datum: the worst single joint counts' % kind)
    else:
        run = _longest_run(joints)
        es = [errs[_g(j, 'name')] for j in run]
        wc, rss = sum(es), math.sqrt(sum(e * e for e in es))
        v = 'passes' if wc <= allowed else ('needs-check' if rss <= allowed else 'fails')
        out = _c(v, datum_kind=kind, longest_run=[_g(j, 'name') for j in run], worst_case_mm=round(wc, 6),
                 rss_mm=round(rss, 6), allowed_mm=allowed,
                 why={'passes': 'worst case within the allowance',
                      'needs-check': 'only the RSS fits: random errors assumed (D-msj-4 prefers a grid datum)',
                      'fails': 'even the RSS exceeds the allowance'}[v])
    if loop is not None:
        out['loops'] = loop
        out['verdict'] = _worst([out['verdict'], loop['verdict']])
    return out


def wood_metal_checks(asm, j, kinds):
    """the hard limits for one joint between wood and metal (none apply to wood-wood or metal-metal)."""
    (ka, ma), (kb, mb) = kinds
    if {ka, kb} != {'plywood', 'metal'}:
        return None
    metal = ma if ka == 'metal' else mb
    out = {}
    mc = _pos(_g(asm, 'wood_mc_max_pct'))
    out['moisture'] = (_c('unknown', why='wood_mc_max_pct not stated on the assembly') if mc is None else
                       _c('passes' if mc <= WOOD_MC_CORROSION_MAX_PCT else 'fails', wood_mc_max_pct=mc,
                          limit_pct=WOOD_MC_CORROSION_MAX_PCT, source=SRC_FPL220,
                          why=None if mc <= WOOD_MC_CORROSION_MAX_PCT else
                          'fasteners corrode in wood above 15 % MC (rate rises to a plateau near 27 %)'))
    tC = _pos(_g(asm, 'max_temp_C'))
    out['temperature'] = (_c('unknown', why='max_temp_C not stated on the assembly') if tC is None else
                          _c('passes' if tC <= WOOD_SURFACE_MAX_C else 'fails', max_temp_C=tC,
                             limit_C=WOOD_SURFACE_MAX_C, source=SRC_WHB + ' ch. 18'))
    if str(metal).startswith('al-') or str(metal).startswith('aluminium'):
        out['galvanic'] = _c('passes' if _g(j, 'isolated', False) else 'fails', metal=metal, source=SRC_FPL220,
                             why=None if _g(j, 'isolated', False) else
                             'aluminium against wood must be electrically isolated (galvanic failures in wet wood)')
    fm = _g(j, 'fastener_material')
    if fm:
        out['fastener'] = _c('passes' if fm in STAINLESS_KEYS else 'needs-check', fastener=fm,
                             why=None if fm in STAINLESS_KEYS else
                             '300-series stainless showed ~0 corrosion in every FPL dataset; %s did not' % fm)
    path, att = _g(j, 'load_path') or 'primary', _g(j, 'attachment')
    if path == 'series' or (path == 'primary' and att == 'friction-clamp'):
        out['load_path'] = _c('refused', load_path=path, attachment=att, source=SRC_WAKASHIMA,
                              why='wood clamped in series in the metal load path: the clamp force decays and the '
                                  'joint loosens; put the wood in parallel or bear on it')
    elif att == 'friction-clamp':
        trv = _pos(_g(j, 'disc_spring_travel_mm'))
        out['attachment'] = _c('needs-check', attachment=att, disc_spring_travel_mm=trv, source=SRC_WAKASHIMA,
                               why='preload on wood decays (~15 %% left at 50 years, elastic case); %s' %
                                   ('disc spring travel stated: its sizing against shrinkage + creep is not checked'
                                    if trv else 'no disc spring stated'))
    elif not att:
        out['attachment'] = _c('unknown', why='attachment (bearing / friction-clamp / bonded / fold-formed) not stated')
    else:
        out['attachment'] = _c('passes', attachment=att)
    return out


@read_only
def assembly_check(manager=None, assembly=''):
    """mobility, error budget and the wood-at-metal hard limits of one assembly, plus its units' folds."""
    asm = _by(manager, 'OrigamiAssembly', assembly)
    if asm is None:
        return dict(assembly=assembly, verdict='unknown', why='no OrigamiAssembly %r' % assembly)
    joints = [r for r in _rows(manager, 'OrigamiJointInstance') if _g(r, 'assembly_ref') == assembly]
    if not joints:
        return dict(assembly=assembly, verdict='unknown', why='the assembly has no joint instances')
    checks = {'mobility': _mobility(manager, asm, joints), 'error_budget': _error_budget(asm, joints)}
    jrows = []
    for j in joints:
        kinds = (_unit_kind(manager, asm, _g(j, 'unit_a')), _unit_kind(manager, asm, _g(j, 'unit_b')))
        wm = wood_metal_checks(asm, j, kinds)
        if wm is not None:
            jrows.append(dict(joint=_g(j, 'name'), verdict=_worst([c['verdict'] for c in wm.values()]), checks=wm))
    if jrows:
        checks['wood_at_metal'] = _c(_worst([r['verdict'] for r in jrows]), joints=jrows)
    units = sorted({x.get('unit_ref') for x in loads(_g(asm, 'units_json', '[]'), []) if x.get('unit_ref')})
    folds = {u: unit_check(manager, u)['verdict'] for u in units}
    if folds:
        checks['unit_folds'] = _c(_worst(list(folds.values())), units=folds)
    return dict(assembly=assembly, datum_kind=_g(asm, 'datum_kind'), checks=checks,
                verdict=_worst([c['verdict'] for c in checks.values()]),
                not_covered=['joint strength per instance (mor-joint-options does the type level)',
                             'galvanic pairs between two metals', 'FOLD import / export'])


# ---- damping elements -----------------------------------------------------------------------------------------------
def _band_ok(rng, value):
    r = loads(rng, [])
    if value is None or not isinstance(r, list) or len(r) != 2:
        return None
    return r[0] <= value <= r[1]


@read_only
def damping_check(manager=None, element=''):
    """one wood damping element: placement, the mode's loss factor with it (modal strain energy), the band's
    validity at the service moisture / temperature, and the wood's reversed-bending fatigue."""
    e = _by(manager, 'OrigamiDampingElement', element)
    if e is None:
        return dict(element=element, verdict='unknown', why='no OrigamiDampingElement %r' % element)
    asm = _by(manager, 'OrigamiAssembly', _g(e, 'assembly_ref'))
    place = _g(e, 'placement') or 'parallel'
    checks = {}
    if place in ('series', 'primary'):
        checks['placement'] = _c('refused', placement=place, source=SRC_WAKASHIMA,
                                 why='a wood damper in series with (or as) the metal load path costs stiffness and '
                                     'its clamp force decays; place it in parallel or as a shear layer')
        return dict(element=element, checks=checks, verdict='refused')
    checks['placement'] = _c('passes', placement=place)
    f = _num(_g(e, 'strain_energy_fraction'))
    f_src = 'stated'
    if not f or f <= 0:
        ke, km = _pos(_g(e, 'k_element_N_per_mm')), _pos(_g(e, 'k_metal_N_per_mm'))
        if place == 'parallel' and ke and km:
            f, f_src = ke / (ke + km), 'parallel springs, same deformation: k_e / (k_e + k_m)'
        else:
            f = None
    el, eh = _pos(_g(e, 'eta_low')), _pos(_g(e, 'eta_high'))
    ml, mh = _pos(_g(e, 'eta_metal_low')), _pos(_g(e, 'eta_metal_high'))
    miss = [k for k, v in (('strain_energy_fraction (or k_element + k_metal for a parallel element)', f),
                           ('eta_low / eta_high', el and eh), ('eta_metal_low / eta_metal_high', ml and mh)) if not v]
    if f is not None and f > 1:
        miss.append('strain_energy_fraction <= 1')
    if miss:
        checks['loss_factor'] = _c('unknown', missing=miss,
                                   why='shear-layer elements need f from RKU / FE (not built)' if place ==
                                   'shear-layer' and f is None else None)
    else:
        lo, hi = f * el + (1 - f) * ml, f * eh + (1 - f) * mh
        tgt = _pos(_g(e, 'target_eta'))
        v = 'passes' if tgt is None or lo >= tgt else ('needs-check' if hi >= tgt else 'fails')
        checks['loss_factor'] = _c(v, strain_energy_fraction=round(f, 6), fraction_source=f_src,
                                   eta_mode_low=round(lo, 8), eta_mode_high=round(hi, 8), target_eta=tgt,
                                   gain_over_metal=[round(lo / ml, 3), round(hi / mh, 3)],
                                   sources=[_g(e, 'eta_source') or 'element band: source not stated',
                                            _g(e, 'eta_metal_source') or 'metal band: source not stated'],
                                   model=SRC_MSE, note='material damping only; joint damping not included')
        if not _g(e, 'eta_source') or not _g(e, 'eta_metal_source'):
            checks['loss_factor']['verdict'] = _worst([v, 'needs-check'])
    mc = _pos(_g(asm, 'wood_mc_max_pct')) if asm is not None else None
    tC = _pos(_g(asm, 'max_temp_C')) if asm is not None else None
    okm, okt = _band_ok(_g(e, 'eta_mc_range_json'), mc), _band_ok(_g(e, 'eta_temp_range_json'), tC)
    if okm is None or okt is None:
        checks['band_conditions'] = _c('unknown', why='service MC / temperature or the band\'s measured range not '
                                                      'stated (damping drifts with moisture and temperature)')
    else:
        checks['band_conditions'] = _c('passes' if okm and okt else 'needs-check', service_mc_pct=mc,
                                       service_temp_C=tC, mc_range=loads(_g(e, 'eta_mc_range_json'), []),
                                       temp_range=loads(_g(e, 'eta_temp_range_json'), []),
                                       why=None if okm and okt else 'service conditions outside the measured band')
    s, mor = _pos(_g(e, 'stress_amplitude_MPa')), _pos(_g(e, 'mor_MPa'))
    if s is None or mor is None:
        checks['fatigue'] = _c('unknown', why='stress_amplitude_MPa and mor_MPa needed')
    else:
        lim = WOOD_REVERSED_FATIGUE_FRAC * mor
        n = _pos(_g(e, 'service_cycles'))
        v = 'passes' if s <= lim else 'fails'
        why = None
        if v == 'passes' and (n is None or n > WOOD_FATIGUE_TESTED_CYCLES):
            v = 'needs-check'
            why = ('service cycles not stated' if n is None else
                   '%.3g cycles is past the 30e6 the table covers (wood shows no endurance limit)' % n)
        checks['fatigue'] = _c(v, stress_amplitude_MPa=s, limit_MPa=round(lim, 4), service_cycles=n, why=why,
                               source=SRC_WHB + ' Table 5-17 (R = -1, low end); defects not covered')
    return dict(element=element, assembly=_g(e, 'assembly_ref'), mode=_g(e, 'mode_label'), checks=checks,
                verdict=_worst([c['verdict'] for c in checks.values()]))


# ---- crush fuses ----------------------------------------------------------------------------------------------------
@read_only
def fuse_check(manager=None, fuse=''):
    """one crush fuse: never trips in normal running, protects the weakest member, absorbs the fault energy, has a
    detection channel that stops the machine, is intact, and its unit's folds check."""
    z = _by(manager, 'OrigamiCrushFuse', fuse)
    if z is None:
        return dict(fuse=fuse, verdict='unknown', why='no OrigamiCrushFuse %r' % fuse)
    checks = {}
    pl, ph = _pos(_g(z, 'plateau_force_low_N')), _pos(_g(z, 'plateau_force_high_N'))
    src = _g(z, 'plateau_source')
    if not (pl and ph and src):
        checks['plateau'] = _c('unknown', why='crush plateau band and its test source needed (no folded-wood crush '
                                              'data is held: a crush test is owed)')
    else:
        checks['plateau'] = _c('passes' if pl <= ph else 'fails', low_N=pl, high_N=ph, source=src)
    nmax, m = _pos(_g(z, 'normal_max_force_N')), _pos(_g(z, 'margin'))
    if pl is None or nmax is None or m is None:
        checks['no_trip'] = _c('unknown', why='plateau low, normal_max_force_N and margin needed')
    elif m < 1:
        checks['no_trip'] = _c('fails', margin=m, why='margin must be >= 1')
    else:
        checks['no_trip'] = _c('passes' if pl >= m * nmax else 'fails', plateau_low_N=pl, needs_N=m * nmax,
                               why=None if pl >= m * nmax else 'the fuse would crush in normal running')
    cap = _pos(_g(z, 'protected_capacity_N'))
    if ph is None or cap is None:
        checks['protects'] = _c('unknown', why='plateau high and protected_capacity_N needed')
    else:
        checks['protects'] = _c('passes' if ph < cap else 'fails', plateau_high_N=ph, capacity_N=cap,
                                member=_g(z, 'protected_member') or None,
                                why=None if ph < cap else 'the protected member yields before the fuse crushes')
    st, en = _pos(_g(z, 'stroke_mm')), _pos(_g(z, 'event_energy_J'))
    if pl is None or st is None or en is None:
        checks['energy'] = _c('unknown', why='plateau low, stroke_mm and event_energy_J needed')
    else:
        cap_J = pl * st / 1000.0
        checks['energy'] = _c('passes' if cap_J >= en else 'fails', absorbs_J=round(cap_J, 4), event_J=en,
                              model='plateau low x usable stroke (lower bound)',
                              why=None if cap_J >= en else 'the fuse bottoms out before the event is absorbed')
    det = _g(z, 'detection') or 'none'
    if det == 'none':
        checks['detection'] = _c('refused', why='a fuse must stop the machine once crushed: a coded break-wire in the '
                                                'hardware enable loop and / or a geometry lock')
    else:
        parts = []
        if det in ('break-wire', 'both'):
            ok = _pos(_g(z, 'coded_resistance_ohm')) and _g(z, 'in_enable_loop', False)
            parts.append(_c('passes' if ok else 'fails', channel='break-wire',
                            coded_resistance_ohm=_pos(_g(z, 'coded_resistance_ohm')),
                            in_enable_loop=bool(_g(z, 'in_enable_loop', False)),
                            why=None if ok else 'needs a coded resistance (a jumper reads ~0 ohm) wired in series in '
                                                'the hardware enable loop'))
        if det in ('geometry-lock', 'both'):
            note = _g(z, 'geometry_lock_note')
            parts.append(_c('passes' if note else 'fails', channel='geometry-lock', note=note or None,
                            why=None if note else 'say how a short fuse stops the machine reaching its position'))
        checks['detection'] = _c(_worst([p['verdict'] for p in parts]), channels=parts,
                                 owed='break-wire placement on the first collapsing fold is unproven: the crush at '
                                      'which it reliably parts, and no false trips over moisture / vibration, are '
                                      'tests owed' if det in ('break-wire', 'both') else None)
    state = _g(z, 'state') or 'unknown'
    checks['state'] = _c({'intact': 'passes', 'replaced': 'passes', 'crushed': 'fails'}.get(state, 'unknown'),
                         state=state, inspected_on=_g(z, 'inspected_on') or None,
                         why='crushed: replace before running' if state == 'crushed' else None)
    if _g(z, 'unit_ref'):
        checks['unit_folds'] = _c(unit_check(manager, _g(z, 'unit_ref'))['verdict'], unit=_g(z, 'unit_ref'))
    return dict(fuse=fuse, fault=_g(z, 'fault'), checks=checks,
                verdict=_worst([c['verdict'] for c in checks.values()]))
