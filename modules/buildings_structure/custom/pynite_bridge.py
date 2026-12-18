"""
@module buildings_structure.custom.pynite_bridge

Rows -> Pynite beam models, and the read-only analyses over them (arc bld, slice bld-6). Pynite (MIT) is the engine;
the rows are the question. Nothing here writes a row.

  engine_info()                 is the engine here, and at which version
  solve_beam(...)               one straight beam under a uniform load: reactions, moments, deflections
  run_proof(row)                one StructureProof against the engine
  engine_proofs(manager)        every StructureProof; the gate for everything below
  member_case(manager, case)    one StructureMemberCase, at each end of its material range, in each moisture state

Honesty rules:
- no member result is returned unless the engine is present and reproduces every StructureProof in this process; an
  absent engine or a failing proof is a refusal that names it.
- a material given as a range is run at both ends; the species at each end is named from the range's own note.
- the Wood Handbook's values are for small clear specimens. They are shown beside the computed stresses for scale and
  are never turned into a pass: a verdict needs a design value for a grade, a stated span and a stated load.
- against a building code (bld-5) a case is judged cell by cell and load by load. The design states no joist spacing,
  so the engine is run at each spacing the code's span table lists, and the answer says that this is the basis. A
  bought length is an upper bound on the span: it can show a limit is met, never that it is broken.
- Pynite's member constructor needs G, Poisson's ratio, density, the other second moment and a torsion constant. In a
  beam loaded in one plane with twist held they do not enter the answer; they are set to 1 (selftest: changing them
  changes nothing).
"""
from polariNoCode.analysis_calls import read_only

from buildings_structure.objects.structure._shared import (ENGINE, ENGINE_IMPORT, ENGINE_VERSION, FORMS, QUANTITIES,
                                                            SUPPORTS, loads)

ARITHMETIC_TOL = 1e-9
_PROOF_CACHE = {}


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _find(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def engine_info():
    try:
        __import__(ENGINE_IMPORT)
        from importlib.metadata import version
        v = version(ENGINE)
    except Exception as e:                                  # noqa: BLE001 - any failure to load it is "not here"
        return dict(available=False, engine=ENGINE, pinned=ENGINE_VERSION,
                    why='%s is not installed (%s). Install %s==%s to run structure cases.' % (ENGINE, e, ENGINE, ENGINE_VERSION))
    return dict(available=True, engine=ENGINE, version=v, pinned=ENGINE_VERSION, at_pinned_version=v == ENGINE_VERSION,
                licence='MIT')


def solve_beam(spans_mm, supports, w_N_per_mm, E_MPa, I_mm4, A_mm2=1.0, filler=1.0):
    """A straight beam along X, loaded downward by w over every span. Returns a dict of functions of x (mm from the
    left end) and the support reactions. `filler` stands for the constants that do not enter (see module note)."""
    from Pynite import FEModel3D
    if len(supports) != len(spans_mm) + 1 or any(s not in SUPPORTS for s in supports):
        raise ValueError('supports must be one of %s per node (spans + 1)' % (SUPPORTS,))
    m = FEModel3D()
    xs = [0.0]
    for s in spans_mm:
        xs.append(xs[-1] + float(s))
    m.add_material('mat', E_MPa, filler, filler, filler)
    m.add_section('sec', A_mm2, filler, I_mm4, filler)
    for i, x in enumerate(xs):
        m.add_node('n%d' % i, x, 0, 0)
        held = supports[i] != 'free'
        fixed = supports[i] == 'fixed'
        # DX, DY, DZ, RX, RY, RZ. Out of plane (DZ, RX, RY) is held at every node: the problem is planar. DX is held
        # at the first node only, so no axial force arises.
        m.def_support('n%d' % i, i == 0, held, True, True, True, fixed)
    for i in range(len(spans_mm)):
        m.add_member('m%d' % i, 'n%d' % i, 'n%d' % (i + 1), 'mat', 'sec')
        m.add_member_dist_load('m%d' % i, 'Fy', -w_N_per_mm, -w_N_per_mm)
    m.analyze_linear(log=False, check_statics=False)
    combo = 'Combo 1'

    def _at(x):
        for i in range(len(spans_mm)):
            if x <= xs[i + 1] + 1e-9 or i == len(spans_mm) - 1:
                return m.members['m%d' % i], min(max(x - xs[i], 0.0), float(spans_mm[i]))

    def moment(x):
        mem, lx = _at(x)
        return float(mem.moment('Mz', lx, combo))

    def deflection(x):
        mem, lx = _at(x)
        return float(mem.deflection('dy', lx, combo))

    def shear(x):
        mem, lx = _at(x)
        return float(mem.shear('Fy', lx, combo))

    return dict(xs=xs, moment=moment, deflection=deflection, shear=shear,
                reactions=[float(m.nodes['n%d' % i].RxnFY[combo]) for i in range(len(xs))],
                end_moments=[float(m.nodes['n%d' % i].RxnMZ[combo]) for i in range(len(xs))])


def expected_value(e, w, l, E, I):
    if e['form'] not in FORMS or e['quantity'] not in QUANTITIES:
        raise ValueError('unknown form or quantity in %r' % (e,))
    base = {'w*l': w * l, 'w*l^2': w * l ** 2, 'w*l^4/(E*I)': w * l ** 4 / (E * I)}[e['form']]
    return base * e['num'] / e['den']


def run_proof(row, filler=1.0):
    """One StructureProof: [{quantity, at, expected, got, relative_error, tolerance, ok}], sizes compared, not signs."""
    l, w, E, I = (float(_g(row, k)) for k in ('span_mm', 'load_N_per_mm', 'E_MPa', 'I_mm4'))
    spans = [s * l for s in loads(_g(row, 'spans_json'), [])]
    sol = solve_beam(spans, loads(_g(row, 'supports_json'), []), w, E, I, filler=filler)
    out = []
    for e in loads(_g(row, 'expected_json'), []):
        want = expected_value(e, w, l, E, I)
        at = e['at']
        if e['quantity'] == 'reaction':
            got = sol['reactions'][int(at)]
        elif e['quantity'] == 'moment':
            got = sol['moment'](at * l)
        else:
            got = sol['deflection'](at * l)
        err = abs(abs(got) - want) / want
        out.append(dict(quantity=e['quantity'], at=at, printed=e['printed'], expected=want, got=abs(got),
                        relative_error=err, tolerance=e['tolerance'], tolerance_why=e.get('tolerance_why', ''),
                        ok=err <= e['tolerance']))
    return out


def proofs_of(rows):
    """Every proof row against the engine: {ok, proofs: [{name, figure, ok, checks}], failed: [names]}."""
    done = []
    for r in rows:
        try:
            checks = run_proof(r)
            done.append(dict(name=_g(r, 'name'), figure=_g(r, 'figure'), ok=bool(checks) and all(c['ok'] for c in checks),
                             checks=checks))
        except Exception as e:                              # noqa: BLE001 - a proof that cannot run has not passed
            done.append(dict(name=_g(r, 'name'), figure=_g(r, 'figure'), ok=False, checks=[], error=str(e)))
    return dict(ok=bool(done) and all(p['ok'] for p in done), proofs=done, failed=[p['name'] for p in done if not p['ok']],
                count=len(done))


def _gate(manager):
    """(None, proofs) when results may be shown, else (refusal dict, None)."""
    eng = engine_info()
    if not eng['available']:
        return dict(ok=False, verdict='refused', error=eng['why'], engine=eng), None
    rows = _rows(manager, 'StructureProof')
    key = (eng['version'], tuple(sorted((_g(r, 'name'), _g(r, 'expected_json')) for r in rows)))
    if key not in _PROOF_CACHE:
        _PROOF_CACHE.clear()
        _PROOF_CACHE[key] = proofs_of(rows)
    p = _PROOF_CACHE[key]
    if not p['ok']:
        why = ('no StructureProof rows are held, so the engine is unproved' if not p['count']
               else 'the engine does not reproduce: %s' % ', '.join(p['failed']))
        return dict(ok=False, verdict='refused', error='No structure result is shown: %s.' % why, engine=eng, proofs=p), None
    return None, dict(engine=eng, proofs_passed=p['count'])


@read_only
def engine_proofs(manager=None):
    eng = engine_info()
    if not eng['available']:
        return dict(ok=False, verdict='refused', error=eng['why'], engine=eng)
    p = proofs_of(_rows(manager, 'StructureProof'))
    return dict(p, verdict='passes' if p['ok'] else 'fails', engine=eng)


def _section(manager, product, orientation):
    """{moisture state: (b, d, note)}: the cross-section in each state the product has a size for."""
    t, wd = float(_g(product, 'actual_thickness_mm', 0) or 0), float(_g(product, 'actual_width_mm', 0) or 0)
    if not _g(product, 'actual_size_stated', False) or t <= 0 or wd <= 0:
        return {}
    out = {'12%': (t, wd, 'size basis: %s (%s)' % (_g(product, 'size_basis'), _g(product, 'moisture_state') or 'moisture not stated'))}
    ts, ws = (_find(manager, 'BuildingStandardSize', _g(product, k)) for k in ('thickness_size_ref', 'width_size_ref'))
    if ts is not None and ws is not None and _g(ts, 'green_mm', 0) and _g(ws, 'green_mm', 0):
        out['Green'] = (float(_g(ts, 'green_mm')), float(_g(ws, 'green_mm')), 'size basis: standard minimum, green')
    if orientation == 'flat':
        out = {k: (d, b, n) for k, (b, d, n) in out.items()}
    return out


_CONDITION = {'12%': '', 'Green': 'green'}


def _material(manager, ref, state, key):
    """The value or range of one property in one moisture state, in MPa: (low, high, row) or None. A value held only
    for another state is not borrowed."""
    from materialsScience import material_view as mv
    cond = _CONDITION[state]
    v = mv.value(manager, ref, key, direction='L', condition=cond)
    if v is None or (v.get('condition') or '') != cond:
        return None
    lo, hi = (v['low'], v['high']) if 'low' in v else (v['value'], v['value'])
    return lo / 1e6, hi / 1e6, v


_FLOOR_USES = ('room-not-sleeping', 'room-sleeping')
_FLOOR_LIMITS = ('floor-ceiling-plaster', 'other-member')


def _code(manager, c, product, span, w, runs):
    """The case against the building-code rows held: the span table for its size, and its deflection under the code's
    live loads at each spacing the table lists. None when no code rows are held."""
    from buildings.custom import codes as C
    rows = _rows(manager, 'BuildingCodeValue')
    if not rows:
        return None
    size = _g(product, 'nominal_label')
    upper = _g(c, 'span_basis') != 'stated-in-design'
    tables = {use: C.judge_span(rows, size, span, is_upper_bound=upper, use=use) for use in _FLOOR_USES}
    table = tables['room-not-sleeping']                       # the living-area table, as before the second was read
    loads_, limits, spacings = C.live_loads(rows), C.deflection_limits(rows), C.spacings_mm(rows, size)
    checks, missing = [], []
    if not spacings:
        missing.append('a joist spacing (none is stated, and no span table is held for size %r to take spacings from)' % size)
    for use in _FLOOR_USES:
        for s_mm in spacings if use in loads_ else []:
            w_code = loads_[use]['kPa'] * 1e-3 * s_mm
            defl = [r['midspan_deflection_mm'] * w_code / w for r in runs]
            worst, best = max(defl), min(defl)
            for lim in _FLOOR_LIMITS:
                if lim not in limits:
                    continue
                allowed = span / limits[lim]['ratio']
                if worst <= allowed:
                    v = 'meets'
                elif best > allowed and not upper:
                    v = 'fails'
                else:
                    v = 'unknown'
                checks.append(dict(
                    use=loads_[use]['use'], live_load_kPa=loads_[use]['kPa'], spacing_mm=s_mm, load_N_per_mm=w_code,
                    limit=limits[lim]['as_printed'], limit_member=limits[lim]['member'], allowed_deflection_mm=allowed,
                    deflection_range_mm=[best, worst], span_over_deflection_range=[span / worst, span / best],
                    margin_worst=(allowed - worst) / allowed, margin_best=(allowed - best) / allowed, verdict=v))
    missing.append('the room use and floor finish (both loads and both limits are shown)')
    if spacings:
        missing.append('the joist spacing (shown at each spacing the span table lists: %s mm)' % ', '.join(
            '%g' % s for s in spacings))
    return dict(source=table.get('source') or (_g(rows[0], 'source_ref')), span_table=table, span_tables=tables,
                deflection_checks=checks,
                deflection_basis='live load only, as the code\'s deflection section states; simple span; the softwood '
                                 'range of stiffness in each moisture state',
                spacing_basis='the spacings the span table lists; the design states none', missing=missing,
                note='A row says what this edition prints, not which edition is in force at the site.')


@read_only
def member_case(manager=None, case=''):
    refusal, gate = _gate(manager)
    if refusal:
        return dict(refusal, case=case)
    c = _find(manager, 'StructureMemberCase', case)
    if c is None:
        return dict(ok=False, case=case, verdict='unknown', error='no StructureMemberCase %r' % case)
    product = _find(manager, 'BuildingProduct', _g(c, 'product_ref'))
    if product is None:
        return dict(ok=False, case=case, verdict='unknown', error='no BuildingProduct %r' % _g(c, 'product_ref'))
    span, w = float(_g(c, 'span_mm', 0) or 0), float(_g(c, 'load_N_per_mm', 0) or 0)
    if span <= 0 or w <= 0:
        return dict(ok=False, case=case, verdict='unknown', error='span_mm and load_N_per_mm must be given')
    sections = _section(manager, product, _g(c, 'orientation') or 'edge')
    if not sections:
        return dict(ok=False, case=case, verdict='unknown',
                    error='product %r states no actual cross-section' % _g(product, 'name'))
    runs, skipped = [], []
    for state, (b, d, size_note) in sections.items():
        mod = _material(manager, _g(c, 'material_ref'), state, 'flexuralModulus')
        if mod is None:
            skipped.append('%s: material %r holds no bending modulus for this state' % (state, _g(c, 'material_ref')))
            continue
        I, A = b * d ** 3 / 12.0, b * d
        mor = _material(manager, _g(c, 'material_ref'), state, 'flexuralStrength')
        tau = _material(manager, _g(c, 'material_ref'), state, 'shearStrength')
        for end, E in (('low', mod[0]), ('high', mod[1])):
            if end == 'high' and mod[1] == mod[0]:
                continue
            sol = solve_beam([span], ['pin', 'pin'], w, E, I, A_mm2=A)
            M = abs(sol['moment'](span / 2.0))
            V = max(abs(r) for r in sol['reactions'])
            defl = abs(sol['deflection'](span / 2.0))
            runs.append(dict(
                moisture=state, modulus_end=end, E_MPa=E, b_mm=b, d_mm=d, I_mm4=I, size_note=size_note,
                midspan_deflection_mm=defl, span_over_deflection=span / defl if defl else None,
                max_moment_N_mm=M, max_shear_N=V, bending_stress_MPa=M * (d / 2.0) / I,
                shear_stress_MPa=1.5 * V / A))
        ref = dict(modulus_of_rupture_MPa=[mor[0], mor[1]] if mor else None,
                   shear_parallel_MPa=[tau[0], tau[1]] if tau else None,
                   note='Small clear specimens, for scale only. Not design values: no pass or fail is drawn from them.')
        for r in runs:
            if r['moisture'] == state:
                r['clear_wood_reference'] = ref
                r['modulus_source'] = dict(source=mod[2].get('source'), basis=mod[2].get('basis'))
    if not runs:
        return dict(ok=False, case=case, verdict='unknown', error='; '.join(skipped) or 'nothing to run', **gate)
    code = _code(manager, c, product, span, w, runs)
    missing = []
    if _g(c, 'span_basis') != 'stated-in-design':
        missing.append('a design span (this one is %s)' % (_g(c, 'span_basis') or 'of no stated basis'))
    if _g(c, 'load_basis') != 'stated-in-design':
        missing.append('a design load (this one is %s)' % (_g(c, 'load_basis') or 'of no stated basis'))
    missing.append('design values for a species and grade (bending and shear strength are not judged)')
    if code is None:
        missing.append('the limits of a building code (no BuildingCodeValue rows are held)')
    else:
        missing.extend(code['missing'])
    d = [r['midspan_deflection_mm'] for r in runs]
    return dict(ok=True, case=case, verdict='unknown', missing=missing, product=_g(product, 'name'),
                material=_g(c, 'material_ref'), span_mm=span, load_N_per_mm=w, support='simple span, uniform load',
                runs=runs, skipped=skipped, deflection_range_mm=[min(d), max(d)], code=code,
                linear='Every result scales in proportion to the load.', **gate)
