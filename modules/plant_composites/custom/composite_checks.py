"""
@module plant_composites.custom.composite_checks

Read-only analyses over the plant_composites rows (arc bpc, bpc-1). Verdicts are derived, never stored. A limit whose
value is not set (status 'open') makes its check 'unknown', never 'passes'; a blank solution input ('') falls back to
the analysis default (feedback: solutions pass '' for missing inputs).
"""
import itertools
import json
import math

from polariNoCode.analysis_calls import read_only

from plant_composites.objects.composite._shared import EVIDENCE, VERDICTS, loads

G = 9.80665
#: plw laser sheet sizes (PLYWOOD_PLANT_FEEDSTOCKS_PLAN.md §7), mm
PLW_SHEETS = (('PLY-S', 380.0, 380.0), ('PLY-M', 580.0, 380.0), ('PLY-L', 1000.0, 600.0))


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _num(v, default):
    try:
        return default if v is None or v == '' else float(v)
    except (TypeError, ValueError):
        return default


def _rows(manager, cls):
    live = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager is not None else []
    if live:
        return live
    from plant_composites.plant_composites_seed import tables
    return tables().get(cls, [])


def _by_name(manager, cls):
    return {_g(r, 'name'): r for r in _rows(manager, cls)}


def _worst(verdicts):
    vs = [v for v in verdicts if v in VERDICTS]
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def _limits(manager):
    return _by_name(manager, 'PlantCompositeProcessLimit')


def _limit(lim, key, family='any'):
    """the limit row for a key and feedstock family (family-specific first, then 'any')."""
    if family != 'any' and 'limit:%s:%s' % (key, family) in lim:
        return lim['limit:%s:%s' % (key, family)]
    return lim.get('limit:' + key)


def _family(manager, feedstock_refs):
    fs = _by_name(manager, 'PlantCompositeFeedstock')
    fams = {_g(fs[f], 'setpoint_family', 'wood') for f in feedstock_refs if f in fs}
    return 'straw-grass' if 'straw-grass' in fams else 'wood'


def _temp_checks(lim, family, temp_C, what):
    """the temperature verdicts for one recipe or logged maximum."""
    out = []
    if not temp_C:
        return [dict(check='temperature', verdict='unknown', why='%s not given' % what)]
    exc, abort, sp = _limit(lim, 'review_exception_C'), _limit(lim, 'hard_abort_C'), _limit(lim, 'platen_setpoint_max_C',
                                                                                          family)
    if exc is not None and temp_C >= _g(exc, 'value', 0):
        out.append(dict(check='review_exception_C', verdict='refused', limit=_g(exc, 'value'),
                        why='%s %.0f C >= %.0f C: needs a reviewed exception (%s)' % (what, temp_C, _g(exc, 'value'),
                                                                                  _g(exc, 'ruling'))))
    elif abort is not None and temp_C > _g(abort, 'value', 0):
        out.append(dict(check='hard_abort_C', verdict='fails', limit=_g(abort, 'value'),
                        why='%s %.0f C above the %.0f C abort: product not qualified' % (what, temp_C,
                                                                                        _g(abort, 'value'))))
    if sp is not None:
        top = _g(sp, 'high', 0) or _g(sp, 'value', 0)
        if temp_C > top:
            out.append(dict(check='platen_setpoint_max_C', verdict='needs-check', limit=top, family=family,
                            why='%s %.0f C above the %s operating setpoint %.0f C (%s)' % (
                                what, temp_C, family, top, _g(sp, 'status'))))
        else:
            out.append(dict(check='platen_setpoint_max_C', verdict='passes', limit=top, family=family,
                            why='%s %.0f C within the %s setpoint %.0f C' % (what, temp_C, family, top)))
    return out


def _time_cap(lim, minutes, what):
    cap = _limit(lim, 'time_above_210C_max_min')
    if cap is None or _g(cap, 'status') == 'open' or not _g(cap, 'value', 0):
        return dict(check='time_above_210C_max_min', verdict='unknown',
                    why='time-at-temperature cap not set yet (%s); %s %.1f min above 210 C' % (
                        _g(cap, 'notes', 'no row') if cap is not None else 'no row', what, minutes or 0.0))
    ok = (minutes or 0.0) <= _g(cap, 'value')
    return dict(check='time_above_210C_max_min', verdict='passes' if ok else 'fails', limit=_g(cap, 'value'),
                why='%s %.1f min above 210 C vs cap %.1f' % (what, minutes or 0.0, _g(cap, 'value')))


def _feedstock_checks(manager, refs):
    fs = _by_name(manager, 'PlantCompositeFeedstock')
    out = []
    for f in sorted(set(refs)):
        r = fs.get(f)
        if r is None:
            out.append(dict(check='feedstock', feedstock=f, verdict='unknown', why='no PlantCompositeFeedstock row'))
        elif _g(r, 'status') == 'excluded':
            out.append(dict(check='feedstock', feedstock=f, verdict='refused', why=_g(r, 'exclusion_reason')))
        elif _g(r, 'status') == 'gap' or _g(r, 'evidence') == 'gap':
            out.append(dict(check='feedstock', feedstock=f, verdict='needs-check',
                            why='no binderless board found for it (research gap): an experiment, not a recipe'))
        else:
            out.append(dict(check='feedstock', feedstock=f, verdict='passes', why='evidence: ' + _g(r, 'evidence')))
    return out


def _bioglue_checks(lim, layup, temp_C, minutes):
    text = ' '.join(str(_g(layup, k, '')) for k in ('notes', 'pretreatment', 'pretreatment_json')).lower()
    if _g(layup, 'bond_route') != 'bio-adhesive':
        return []
    if 'citric' not in text:
        return [dict(check='bio-adhesive', verdict='unknown',
                     why='bio-adhesive other than citric acid: no process limit row for it yet')]
    out = []
    for key, val, what in (('bioglue_ca_temp_max_C', temp_C, 'temperature'), ('bioglue_ca_time_max_min', minutes,
                                                                               'press time')):
        lr = _limit(lim, key)
        if lr is None or not val:
            out.append(dict(check=key, verdict='unknown', why='%s or its limit not given' % what))
            continue
        ok = val <= _g(lr, 'value')
        out.append(dict(check=key, verdict='passes' if ok else 'fails', limit=_g(lr, 'value'),
                        why='citric-acid glue %s %.1f vs %.1f (%s)' % (what, val, _g(lr, 'value'), _g(lr, 'ruling'))))
    return out


def _plies(manager, layup_name):
    return sorted([p for p in _rows(manager, 'PlantCompositePly') if _g(p, 'layup_ref') == layup_name],
                  key=lambda p: _g(p, 'order', 0))


# ---- analyses -----------------------------------------------------------------------------------------------------
@read_only
def press_force(manager=None, panel_x_mm=None, panel_y_mm=None, pressure_MPa=None):
    """press force = pressure x area; tonnes-force at standard gravity. The plw sheets are listed for scale."""
    x, y, p = _num(panel_x_mm, 200.0), _num(panel_y_mm, 200.0), _num(pressure_MPa, 5.0)
    if x <= 0 or y <= 0 or p <= 0:
        return dict(verdict='unknown', why='panel size and pressure must be positive')

    def f(a, b):
        n = p * a * b
        return dict(area_m2=round(a * b / 1e6, 4), force_kN=round(n / 1e3, 1), force_tf=round(n / G / 1e3, 1))
    return dict(panel=dict(x_mm=x, y_mm=y, pressure_MPa=p, **f(x, y)),
                plw_sheets=[dict(sheet=s, x_mm=a, y_mm=b, **f(a, b)) for s, a, b in PLW_SHEETS],
                note='force excludes equipment safety margins (plan §6.4)')


@read_only
def press_run_check(manager=None, run=''):
    """is a logged press run's product qualified (every hard limit met, the fume chain qualified)?"""
    runs = _by_name(manager, 'PlantCompositePressRun')
    r = runs.get(run)
    if r is None:
        return dict(run=run, verdict='unknown', qualified=False, why='no PlantCompositePressRun %r' % run)
    lim = _limits(manager)
    layup = _by_name(manager, 'PlantCompositeLayup').get(_g(r, 'layup_ref'))
    plies = _plies(manager, _g(r, 'layup_ref'))
    refs = [_g(p, 'feedstock_ref') for p in plies]
    family = _family(manager, refs)
    checks = []
    if layup is None:
        checks.append(dict(check='layup', verdict='unknown', why='no layup row %r' % _g(r, 'layup_ref')))
    checks += _feedstock_checks(manager, refs)
    tmax = max(_num(_g(r, k, 0), 0.0) for k in ('platen_max_C', 'mat_surface_max_C', 'mat_core_max_C'))
    checks += _temp_checks(lim, family, tmax, 'logged maximum')
    checks.append(_time_cap(lim, _num(_g(r, 'time_above_210C_min', 0), 0.0), 'logged'))
    if _g(r, 'hot_stacked', False):
        checks.append(dict(check='no_hot_stacking', verdict='fails', why='boards stacked before cooling (D-bpc-8)'))
    elif not _num(_g(r, 'unload_core_C', 0), 0.0):
        checks.append(dict(check='no_hot_stacking', verdict='needs-check',
                           why='core temperature at unloading not logged (D-bpc-8 asks for it)'))
    else:
        checks.append(dict(check='no_hot_stacking', verdict='passes',
                           why='not hot-stacked; unloaded at %.0f C core' % _num(_g(r, 'unload_core_C'), 0.0)))
    if not (_g(r, 'fume_chain_on', False) and _g(r, 'fume_chain_qualified', False)):
        checks.append(dict(check='fume_chain_required', verdict='fails',
                           why='fume chain %s (D-bpc-5: no qualified boards without it)' % (
                               'not qualified' if _g(r, 'fume_chain_on', False) else 'not running')))
    else:
        checks.append(dict(check='fume_chain_required', verdict='passes', why='qualified chain ran the whole cycle'))
    if _g(r, 'smoke_alarm', False):
        checks.append(dict(check='smoke_alarm', verdict='fails', why='smoke / CO / VOC alarm tripped during the run'))
    if layup is not None:
        checks += _bioglue_checks(lim, layup, tmax, _num(_g(r, 'press_time_min', 0), 0.0))
    v = _worst(c['verdict'] for c in checks)
    return dict(run=run, layup=_g(r, 'layup_ref'), family=family, verdict=v, qualified=v == 'passes', checks=checks)


@read_only
def layup_check(manager=None, layup=''):
    """a formulation against the rules before it is pressed."""
    L = _by_name(manager, 'PlantCompositeLayup').get(layup)
    if L is None:
        return dict(layup=layup, verdict='unknown', why='no PlantCompositeLayup %r' % layup)
    lim = _limits(manager)
    plies = _plies(manager, layup)
    refs = [_g(p, 'feedstock_ref') for p in plies]
    family = _family(manager, refs)
    checks = []
    if not plies:
        checks.append(dict(check='plies', verdict='unknown', why='no plies'))
    checks += _feedstock_checks(manager, refs)
    t_sum = sum(_num(_g(p, 'thickness_mm', 0), 0.0) for p in plies)
    t = _num(_g(L, 'thickness_mm', 0), 0.0)
    if plies and t:
        ok = abs(t_sum - t) <= 0.01 * t
        checks.append(dict(check='ply-thickness-sum', verdict='passes' if ok else 'needs-check', sum_mm=round(t_sum, 3),
                           why='plies sum to %.2f mm vs board %.2f mm' % (t_sum, t)))
    if len(plies) > 1:
        key = [(_g(p, 'feedstock_ref'), round(_num(_g(p, 'thickness_mm', 0), 0.0), 3),
                round(_num(_g(p, 'orientation_deg', 0), 0.0), 1) if _g(p, 'oriented', False) else None,
                _g(p, 'additive', '')) for p in plies]
        sym = key == key[::-1]
        checks.append(dict(check='mid-plane-symmetry', verdict='passes' if sym else 'needs-check',
                           why='plies mirror about the mid-plane' if sym else
                           'not symmetric about the mid-plane: expect warping / residual stress (plan §4.3)'))
    temp = _num(_g(L, 'press_temp_C', 0), 0.0)
    checks += _temp_checks(lim, family, temp, 'recipe setpoint')
    checks.append(_time_cap(lim, _num(_g(L, 'time_above_210C_min', 0), 0.0), 'planned'))
    dens = _num(_g(L, 'target_density_kg_m3', 0), 0.0)
    steam = any(s in (str(_g(L, 'pretreatment', '')) + ' ' + str(_g(L, 'pretreatment_json', ''))).lower()
                for s in ('steam',))
    if dens and dens <= 800 and not steam:
        checks.append(dict(check='density-vs-steam', verdict='needs-check',
                           why='%.0f kg/m3 without steam treatment: boards at or below ~800 usually have marginal IB '
                               'and poor TS (research report)' % dens))
    if dens >= 1000 and not _g(L, 'degas_steps', 0) and not _g(L, 'cool_before_release', False):
        checks.append(dict(check='degassing', verdict='needs-check',
                           why='%.0f kg/m3 with no degas step or cool-before-release: dense boards blistered when '
                               'vapour could not escape (Tupciauskas 2022)' % dens))
    checks += _bioglue_checks(lim, L, temp, _num(_g(L, 'press_time_min', 0), 0.0))
    if _g(L, 'coating', ''):
        checks.append(dict(check='coating', verdict='needs-check',
                           why='coated system (%s): qualified separately from the board, as its own child material; '
                               'cut edges, damage, vapour and coat adhesion to be tested (D-bpc-2)' % _g(L, 'coating')))
    px, py, pr = _num(_g(L, 'panel_x_mm', 0), 0.0), _num(_g(L, 'panel_y_mm', 0), 0.0), _num(_g(L, 'pressure_MPa', 0), 0.0)
    force = press_force(manager, px, py, pr)['panel'] if px and py and pr else None
    v = _worst(c['verdict'] for c in checks)
    return dict(layup=layup, architecture=_g(L, 'architecture'), family=family, verdict=v, checks=checks,
                plies=len(plies), areal_mass_kg_m2=round(dens * t / 1000.0, 2) if dens and t else None,
                press=force)


@read_only
def feedstock_rank(manager=None):
    """feedstocks ranked by binderless evidence, each with its best published MOR; excluded listed apart."""
    bms = _rows(manager, 'PlantCompositeBenchmark')
    ranked, excluded = [], []
    for f in _rows(manager, 'PlantCompositeFeedstock'):
        mine = [b for b in bms if _g(b, 'feedstock_ref') == _g(f, 'name')]
        best = max(mine, key=lambda b: _num(_g(b, 'mor_MPa', 0), 0.0), default=None)
        row = dict(feedstock=_g(f, 'name'), display=_g(f, 'display_name'), evidence=_g(f, 'evidence'),
                   roles=loads(_g(f, 'roles_json', '[]'), []), family=_g(f, 'setpoint_family'),
                   results=len(mine), best=None if best is None else dict(
                       bench=_g(best, 'name'), mor_MPa=_g(best, 'mor_MPa'), ib_MPa=_g(best, 'ib_MPa'),
                       density_kg_m3=_g(best, 'density_kg_m3'), standard=_g(best, 'standard_reached')))
        if _g(f, 'status') == 'excluded':
            excluded.append(dict(row, reason=_g(f, 'exclusion_reason'), ruling=_g(f, 'ruling')))
        else:
            ranked.append(row)
    order = {e: i for i, e in enumerate(EVIDENCE)}
    ranked.sort(key=lambda r: (order.get(r['evidence'], 99), -(r['best'] or {}).get('mor_MPa', 0) if r['best'] else 0))
    return dict(ranked=ranked, excluded=excluded, gaps=[r['feedstock'] for r in ranked if r['evidence'] == 'gap'])


@read_only
def benchmark_limits(manager=None):
    """which published results were made inside our process limits (usable positive controls)."""
    lim = _limits(manager)
    fs = _by_name(manager, 'PlantCompositeFeedstock')
    out = []
    for b in _rows(manager, 'PlantCompositeBenchmark'):
        f = fs.get(_g(b, 'feedstock_ref'))
        family = _g(f, 'setpoint_family', 'wood') if f is not None else 'wood'
        checks = _temp_checks(lim, family, _num(_g(b, 'press_temp_C', 0), 0.0), 'press temperature')
        if f is not None and _g(f, 'status') == 'excluded':
            checks.append(dict(check='feedstock', verdict='refused', why='feedstock excluded (%s)' % _g(f, 'ruling')))
        v = _worst(c['verdict'] for c in checks)
        use = ('positive-control' if v == 'passes' else 'reference-only' if v in ('refused', 'fails') else
               'check-conditions')
        out.append(dict(bench=_g(b, 'name'), feedstock=_g(b, 'feedstock_ref'), press_temp_C=_g(b, 'press_temp_C'),
                        verdict=v, use=use, why=[c['why'] for c in checks if c['verdict'] != 'passes']))
    return dict(benchmarks=out, positive_controls=[o['bench'] for o in out if o['use'] == 'positive-control'])


@read_only
def coupon_plan(manager=None, board_x_mm=None, board_y_mm=None, thickness_mm=None, kerf_mm=None):
    """the minimum coupon test set from one small board (research report): EN 310 strips 50 mm wide, 20 t span + 50 mm
    long; EN 319 and EN 317 squares 50 x 50 mm. Specimen COUNTS per EN 326-1 are not read, so none are required here:
    the plan reports what fits. Kerf and edge trim are not included unless kerf_mm is given."""
    bx, by, t, k = _num(board_x_mm, 200.0), _num(board_y_mm, 200.0), _num(thickness_mm, 6.0), _num(kerf_mm, 0.0)
    # a blank size is the research report's example board, said so; a fit on a board nobody described is not a pass
    # (review 2026-12-15)
    assumed = [n for n, v in (('board_x_mm', board_x_mm), ('board_y_mm', board_y_mm), ('thickness_mm', thickness_mm))
               if _num(v, None) is None]
    if min(bx, by, t) <= 0 or k < 0:
        return dict(verdict='unknown', why='board size and thickness must be positive')
    span = 20.0 * t
    strip_l, w = span + 50.0, 50.0
    sq = 50.0
    per_row_x = int((bx + k) // (strip_l + k)) if strip_l <= bx else 0
    per_row_y = int((by + k) // (strip_l + k)) if strip_l <= by else 0
    # proposed mix: one row of strips each way when both fit beside each other, else strips along x; squares in the rest
    rows_x = 1 if per_row_x else 0
    used_h = rows_x * (w + k)
    rest_h = by - used_h
    squares = int((bx + k) // (sq + k)) * int(max(rest_h + k, 0) // (sq + k))
    return dict(board=dict(x_mm=bx, y_mm=by, thickness_mm=t, kerf_mm=k),
                en310=dict(strip_width_mm=w, span_mm=span, strip_length_mm=strip_l,
                           fit_along_x_per_row=per_row_x, fit_along_y_per_row=per_row_y,
                           verdict='unknown' if assumed else ('passes' if per_row_x or per_row_y else 'fails'),
                           why='strip %.0f mm long' % strip_l + ('' if per_row_x or per_row_y else
                                                                  ' does not fit the board') +
                               ('; board not stated: shown for the assumed 200 x 200 x 6 mm example board (%s)'
                                % ', '.join(assumed) if assumed else '')),
                assumed_defaults=assumed,
                squares_50mm=dict(fit_after_one_strip_row=squares, uses='EN 319 internal bond, EN 317 swelling '
                                  '(24 h); density EN 323 / moisture EN 322 specimen sizes not read'),
                not_set='specimen counts (EN 326-1 sampling) not read; ISO 16985 RH-change specimens not sized',
                source='BINDERLESS_PLANT_COMPOSITES_RESEARCH.md, test section')


DEFAULT_FACTORS = {'density_kg_m3': [800, 1100], 'pretreatment': ['untreated', 'steam-treated'],
                   'press_temp_C': [180, 210]}


@read_only
def factorial(manager=None, factors_json=''):
    """a two-level full factorial (standard / Yates order: the first factor alternates fastest)."""
    factors = loads(factors_json, None) if factors_json not in (None, '') else DEFAULT_FACTORS
    if not isinstance(factors, dict) or not factors:
        return dict(verdict='unknown', why='factors_json must be a JSON object {factor: [low, high]}')
    bad = [k for k, v in factors.items() if not isinstance(v, list) or len(v) != 2]
    if bad:
        return dict(verdict='unknown', why='each factor needs exactly [low, high]: %s' % ', '.join(bad))
    if len(factors) > 7:
        return dict(verdict='unknown', why='more than 7 factors (%d runs): use a fractional design' % 2 ** len(factors))
    names = list(factors)
    runs = []
    for i, combo in enumerate(itertools.product((0, 1), repeat=len(names))):
        bits = combo[::-1]   # first factor fastest
        runs.append(dict(run=i + 1, coded={n: (-1, 1)[b] for n, b in zip(names, bits)},
                         levels={n: factors[n][b] for n, b in zip(names, bits)}))
    return dict(factors=factors, k=len(names), n_runs=int(math.pow(2, len(names))), runs=runs,
                note='replicates and run-order randomisation are left to the campaign; check each run\'s recipe with '
                     'bpc-layup-check (straw / grass setpoint is 200-210 C)',
                factors_json=json.dumps(factors))


# ---- bpc-2: test results feed back to the formulation ----------------------------------------------------------------
#: the properties a result can report, the methods (MaterialUseStandard names) that measure each, and the benchmark
#: field it compares with. EN 322 / EN 323 (moisture, density) are not seeded: ASTM D1037 covers them here.
RESULT_PROPS = {
    'density': (('astm-d1037',), 'density_kg_m3', 'kg/m3'),
    'mc': (('astm-d1037',), '', '%'),
    'mor': (('en-310', 'astm-d1037'), 'mor_MPa', 'MPa'),
    'moe': (('en-310', 'astm-d1037'), 'moe_GPa', 'MPa'),
    'ib': (('en-319', 'astm-d1037'), 'ib_MPa', 'MPa'),
    'ts-24h': (('en-317', 'astm-d1037'), 'ts_24h_pct', '%'),
    'wa-24h': (('astm-d1037',), '', '%'),
    'face-bond': (('en-314-2',), '', 'MPa'),
}
#: the L1 gate's test set (level:L1 gate: density, MC, MOR / MOE, IB, TS / WA 24 h)
L1_TEST_SET = ('density', 'mc', 'mor', 'moe', 'ib', 'ts-24h', 'wa-24h')
_TO_MPA = {'MPa': 1.0, 'N/mm2': 1.0, 'GPa': 1000.0}


def _value_in(prop, value, unit):
    """the value in the prop's comparison unit, or None when the unit does not convert."""
    want = RESULT_PROPS[prop][2]
    if want == 'MPa':
        f = _TO_MPA.get(unit)
        return None if f is None else value * f
    return value if unit == want else None


def result_check(manager, r):
    """one result: does it count (method edition held and fits the property, specimens stated, run qualified)?"""
    prop = _g(r, 'prop')
    issues, notes = [], []
    if prop not in RESULT_PROPS:
        return dict(result=_g(r, 'name'), prop=prop, counts=False,
                    issues=['property %r is not one of %s' % (prop, ', '.join(RESULT_PROPS))])
    ed = _by_name(manager, 'MaterialUseStandardEdition').get(_g(r, 'method_ref'))
    if ed is None:
        issues.append('method %r is not a MaterialUseStandardEdition row' % _g(r, 'method_ref'))
    elif _g(ed, 'standard_ref') not in RESULT_PROPS[prop][0]:
        issues.append('%s does not measure %s (methods: %s)' % (_g(ed, 'standard_ref'), prop,
                                                                ', '.join(RESULT_PROPS[prop][0])))
    elif _g(ed, 'read_status') != 'full-text':
        notes.append('method %s read summary-only: specimen size / count rules not checked' % _g(r, 'method_ref'))
    n = int(_num(_g(r, 'specimens', 0), 0.0))
    if n <= 0:
        issues.append('specimen count not stated')
    v = _value_in(prop, _num(_g(r, 'value', 0), 0.0), _g(r, 'unit'))
    if v is None:
        issues.append('unit %r does not convert to %s' % (_g(r, 'unit'), RESULT_PROPS[prop][2]))
    run = _g(r, 'press_run_ref')
    rc = press_run_check(manager, run) if run else None
    if rc is None:
        issues.append('no press run named: the boards\' process is unknown')
    elif not rc['qualified']:
        notes.append('press run %s is not qualified (%s): the result describes the boards, not a qualified product'
                     % (run, rc['verdict']))
    sd = _num(_g(r, 'std_dev', 0), 0.0)
    return dict(result=_g(r, 'name'), prop=prop, value=v, unit=RESULT_PROPS[prop][2], specimens=n,
                std_dev=sd if sd > 0 else None, run=run, run_qualified=bool(rc and rc['qualified']),
                counts=not issues, issues=issues, notes=notes)


@read_only
def layup_results(manager=None, layup=''):
    """bpc-2: the measured properties of a formulation, pooled per property; what of the L1 test set is still
    unmeasured; and the same feedstock's published results as a reference (never a pass mark: EN 312 thresholds are
    unread)."""
    L = _by_name(manager, 'PlantCompositeLayup').get(layup)
    if L is None:
        return dict(layup=layup, verdict='unknown', why='no PlantCompositeLayup %r' % layup)
    runs = {_g(r, 'name') for r in _rows(manager, 'PlantCompositePressRun') if _g(r, 'layup_ref') == layup}
    res = [r for r in _rows(manager, 'PlantCompositeTestResult')
           if _g(r, 'layup_ref') == layup or (not _g(r, 'layup_ref') and _g(r, 'press_run_ref') in runs)]
    checked = [result_check(manager, r) for r in res]
    pooled = {}
    for c in checked:
        if not c['counts']:
            continue
        p = pooled.setdefault(c['prop'], dict(n=0, sum=0.0, results=[], qualified_runs_only=True))
        p['n'] += c['specimens']
        p['sum'] += c['value'] * c['specimens']
        p['results'].append(c['result'])
        p['qualified_runs_only'] &= c['run_qualified']
    props = {k: dict(mean=round(v['sum'] / v['n'], 4), specimens=v['n'], unit=RESULT_PROPS[k][2],
                     results=v['results'], from_qualified_runs_only=v['qualified_runs_only'])
             for k, v in pooled.items()}
    feeds = {_g(p, 'feedstock_ref') for p in _plies(manager, layup)}
    ref = []
    for b in _rows(manager, 'PlantCompositeBenchmark'):
        if _g(b, 'feedstock_ref') not in feeds:
            continue
        cmp_ = {}
        for k, (_m, field, _u) in RESULT_PROPS.items():
            bv = _num(_g(b, field, 0), 0.0) if field else 0.0
            if field and bv > 0 and k in props:
                bv = bv * 1000.0 if field == 'moe_GPa' else bv
                cmp_[k] = dict(ours=props[k]['mean'], published=bv, ratio=round(props[k]['mean'] / bv, 3))
        ref.append(dict(bench=_g(b, 'name'), density_kg_m3=_g(b, 'density_kg_m3'), press_temp_C=_g(b, 'press_temp_C'),
                        compared=cmp_))
    missing = [p for p in L1_TEST_SET if p not in props]
    return dict(layup=layup, results=checked, properties=props, l1_test_set_missing=missing,
                coverage='complete' if not missing else 'partial' if props else 'none',
                not_counted=[c['result'] for c in checked if not c['counts']], published_reference=ref,
                grade='not judged: EN 312 P-type thresholds are unread (no requirement rows)', verdict='unknown')
