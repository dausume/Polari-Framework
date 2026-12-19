"""
@module buildings_ground.custom.ground_checks

The read-only analyses of buildings_ground (arc bld, slice bld-7). Nothing here writes a row.

  run_proof(row)                    one GroundProof against custom/em1905.py
  table_4_4_check()                 the manual's printed factor table against its own formulae
  proofs(manager)                   every GroundProof and the table; the gate for the answer below
  bearing_capacity(manager, inputs) the ultimate bearing capacity of one shallow footing, by each method asked

Honesty rules:
- nothing is answered unless every GroundProof passes in this process and the factor table agrees with the formulae
  apart from the cells named in KNOWN_TABLE_DISAGREEMENTS.
- an input that is not given is asked for by name: the answer is `unknown`, never a default soil.
- the answer is an ultimate capacity with what it leaves unjudged said beside it. No verdict on a foundation is given:
  the manual's factors of safety (Table 1-2) and settlement (EM 1110-1-1904) are not read.

@consumers buildings_ground_seed (analyses bld-ground-proofs, bld-ground-bearing-capacity and their solutions), buildings_ground_selftest
"""
from polariNoCode.analysis_calls import read_only

from buildings_ground.custom import em1905 as E
from buildings_ground.objects.ground._shared import loads

#: (phi, method, factor): the one cell of Table 4-4 that is not the formula's value within the table tolerance.
#: Printed 368.88; 1.5 (N_q - 1) tan 48 with the same table's N_q is 368.67.
KNOWN_TABLE_DISAGREEMENTS = {(48, 'hansen', 'N_gamma'): (368.88, 368.67)}
TABLE_ABS_TOL, TABLE_REL_TOL = 0.01, 3e-5
_CACHE = {}

#: inputs of bearing_capacity -> (name in em1905.bearing, required)
INPUTS = {
    'phi_deg': ('phi', True), 'cohesion_kPa': ('c', True), 'width_m': ('B', True), 'depth_m': ('D', True),
    'unit_weight_above_kN_m3': ('gamma_D', True), 'unit_weight_below_kN_m3': ('gamma_H', True),
    'length_m': ('W', False), 'shape': ('shape', False), 'vertical_load_kN': ('Q', False),
    'horizontal_load_kN': ('T', False), 'moment_B_kNm': ('M_B', False), 'moment_W_kNm': ('M_W', False),
    'slope_deg': ('slope', False), 'tilt_deg': ('tilt', False), 'water_depth_m': ('water_depth', False),
    'adhesion_kPa': ('adhesion', False)}


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _at(d, path):
    for k in path.split('.'):
        d = d[k]
    return d


def _close(got, printed, rel):
    return abs(got - printed) <= (rel * abs(printed) if printed else 0.005)


def run_proof(row):
    """One worked example: the formulae on the example's own inputs, in the example's own units (the formulae do not
    care which consistent units they are given), against the printed answer and each printed intermediate number."""
    inp = dict(loads(_g(row, 'inputs_json'), {}))
    if _g(row, 'unit_system') == 'ksf-ft-kip':
        inp.setdefault('gamma_w', E.GAMMA_W_KIP_FT3)
    r = E.bearing(_g(row, 'method'), **inp)
    out = dict(name=_g(row, 'name'), method=_g(row, 'method'), paragraph=_g(row, 'paragraph'),
               printed_q_u=_g(row, 'printed_q_u'), unit_system=_g(row, 'unit_system'))
    if not r.get('ok'):
        return dict(out, passes=False, why='the formulae refused the example: %s' % r.get('refused'))
    printed = float(_g(row, 'printed_q_u'))
    diff = (r['q_u'] - printed) / printed
    parts, worst = [], 0.0
    for p in loads(_g(row, 'printed_parts_json'), []):
        try:
            got = _at(r, p['path'])
        except (KeyError, TypeError):
            parts.append(dict(p, passes=False, why='the result has no %s' % p['path']))
            continue
        ok = _close(got, p['printed'], float(_g(row, 'parts_tolerance')))
        if p['printed']:
            worst = max(worst, abs(got - p['printed']) / abs(p['printed']))
        parts.append(dict(path=p['path'], printed=p['printed'], computed=got, passes=ok))
    bad = [p['path'] for p in parts if not p['passes']]
    ok = abs(diff) <= float(_g(row, 'tolerance')) and not bad
    return dict(out, passes=ok, computed_q_u=r['q_u'], relative_difference=diff, tolerance=_g(row, 'tolerance'),
                parts=parts, parts_failing=bad, worst_part_difference=worst, unproved=r['unproved'],
                known_slips=_g(row, 'known_slips'))


def table_4_4_check():
    """Each of the 26 rows of Table 4-4 against the formulae of Tables 4-3, 4-5 and 4-6. Declared: a printed cell
    agrees with the formula when they differ by no more than one unit of the last printed place (0.01), or by 3 parts
    in 100,000 for the large factors (the manual's own arithmetic: 526.44 printed where the formula gives 526.45)."""
    cells, off = 0, []
    for phi, row in sorted(E.TABLE_4_4.items()):
        for m, col in (('meyerhof', 3), ('hansen', 4), ('vesic', 5)):
            f = E.factors(m, phi)
            for key, printed in (('N_phi', row[0]), ('N_c', row[1]), ('N_q', row[2]), ('N_gamma', row[col])):
                cells += 1
                v = f[key]
                if abs(v - printed) > max(TABLE_ABS_TOL, TABLE_REL_TOL * printed):
                    off.append((phi, m, key, printed, round(v, 4)))
    unexpected = [o for o in off if (o[0], o[1], o[2]) not in KNOWN_TABLE_DISAGREEMENTS]
    return dict(cells=cells, disagreeing=off, unexpected=unexpected, passes=not unexpected,
                known={'%s %s %s' % k: v for k, v in KNOWN_TABLE_DISAGREEMENTS.items()})


def _proofs(manager):
    rows = _rows(manager, 'GroundProof')
    key = tuple(sorted((_g(r, 'name'), _g(r, 'inputs_json'), _g(r, 'printed_q_u'), _g(r, 'printed_parts_json'),
                        _g(r, 'tolerance'), _g(r, 'parts_tolerance')) for r in rows))
    if key not in _CACHE:
        results = [run_proof(r) for r in sorted(rows, key=lambda r: _g(r, 'name'))]
        table = table_4_4_check()
        failing = [p['name'] for p in results if not p['passes']]
        if not rows:
            why = 'no GroundProof row is held: there is nothing the formulae have been proved on'
        elif failing:
            why = 'failing proofs: %s' % ', '.join(failing)
        elif not table['passes']:
            why = 'Table 4-4 disagrees with the formulae in cells not known: %s' % (table['unexpected'][:3],)
        else:
            why = ''
        _CACHE.clear()
        _CACHE[key] = dict(ok=not why, why=why, proofs=results, table_4_4=table, source=E.SOURCE,
                           methods_proved=sorted({p['method'] for p in results if p['passes']}))
    return _CACHE[key]


@read_only
def proofs(manager=None):
    """Every GroundProof against the formulae, and the manual's factor table against them."""
    return dict(_proofs(manager))


@read_only
def bearing_capacity(manager=None, inputs=''):
    """The ultimate bearing capacity of one shallow footing. `inputs` is a JSON object (or a dict) with the names in
    INPUTS and `method` (one of em1905.METHODS; left out, every method is tried, since the manual says "Bearing capacity
    analyses should be performed using at least three methods where practical")."""
    gate = _proofs(manager)
    if not gate['ok']:
        return dict(ok=False, verdict='refused', refused='the ground formulae are not proved here: %s' % gate['why'])
    given = loads(inputs, None)
    if not isinstance(given, dict):
        return dict(ok=False, verdict='refused', refused='inputs must be a JSON object', inputs_known=sorted(INPUTS) + ['method'])
    stray = sorted(set(given) - set(INPUTS) - {'method'})
    if stray:
        return dict(ok=False, verdict='refused', refused='inputs not known: %s' % ', '.join(stray),
                    inputs_known=sorted(INPUTS) + ['method'])
    missing = sorted(k for k, (_n, req) in INPUTS.items() if req and given.get(k) in (None, ''))
    if missing:
        return dict(ok=True, verdict='unknown', missing=missing,
                    why='a soil is never assumed: these inputs must come from a site investigation or a stated design')
    kw = {}
    for k, (n, _req) in INPUTS.items():
        v = given.get(k)
        if v in (None, ''):
            continue
        if n == 'shape':
            kw[n] = str(v)
            continue
        try:
            kw[n] = float(v)
        except (TypeError, ValueError):
            return dict(ok=False, verdict='refused', refused='%s is not a number: %r' % (k, v))
    asked = str(given.get('method') or '')
    if asked and asked not in E.METHODS:
        return dict(ok=False, verdict='refused', refused='method %r is not one of %s' % (asked, ', '.join(E.METHODS)))
    results = []
    for m in ([asked] if asked else list(E.METHODS)):
        r = E.bearing(m, **kw)
        if r.get('ok'):
            r = dict(r, q_u_kPa=r.pop('q_u'), q_u_net_kPa=r.pop('q_u_net'))
            if 'Q_u' in r:
                r['Q_u_kN'] = r.pop('Q_u')
        else:
            r = dict(r, method=m)
        results.append(r)
    done = [r for r in results if r.get('ok')]
    out = dict(ok=True, verdict='computed' if done else 'refused', source=E.SOURCE, units='kPa, m, kN/m3, kN, degrees',
               methods=results, inputs=given,
               not_judged='Ultimate bearing capacity only. No factor of safety is applied and no allowable pressure is '
                          'given; settlement, frost depth, expansive or collapsible soil and neighbouring footings are '
                          'not judged. This is not a foundation design.')
    if done:
        out['q_u_kPa_range'] = [min(r['q_u_kPa'] for r in done), max(r['q_u_kPa'] for r in done)]
    else:
        out['refused'] = 'every method refused this case; see each method'
    return out
