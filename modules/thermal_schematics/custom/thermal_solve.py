"""
@module thermal_schematics.custom.thermal_solve

arc tsc-1: a ThermalSchematic's rows -> the general lumped network (materialsScience.engines.thermal_network) -> node
temperatures, heat flows (W and BTU/h), heater duty, and every temperature window graded, at both ends of the
environment's ambient range.

Values are read, never invented: a conduction layer's k, a node's specific heat and a part's expansion come from the core
material (materialsScience.material_view); a value that is missing is a gap - the element is left out of the solve with
the reason, or the window is 'unknown' - and the run says so. Air properties for streams and convection correlations
come from AIR (cited, objects/thermal/_air.py).

    solve(manager, schematic, environment='', mode='steady', t_end_s=3600, dt_s=5, write='yes')
    windows(manager, schematic)  -> the windows that apply, with their bands (read only)
"""
import json
import math

from polariNoCode.analysis_calls import read_only

from materialsScience.engines import thermal_network as tn
from thermal_schematics.objects.thermal._shared import KNOBS, PROV, STATUS_RANK, loads

#: 1 ft3/min in m3/s (NIST SP 811, 2008, Appendix B.8: 4.719474 E-04)
M3_S_PER_CFM = 4.719474e-4
#: at most this many emissivity-unknown radiation elements are bracketed (2^n corner solves)
MAX_BRACKET = 4


def _g(r, k, d=''):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


_SEEDS = {}


def _seed(cls):
    if not _SEEDS:
        from thermal_schematics import thermal_schematics_seed as S
        _SEEDS.update({'ThermalFinShape': S.SEED_THERMAL_FIN_SHAPES, 'ThermalFinArray': S.SEED_FIN_ARRAYS,
                       'ThermalFinWrap': S.SEED_FIN_WRAPS,
                       'ThermalElementKind': S.SEED_THERMAL_ELEMENT_KINDS, 'ThermalEnvironment': S.SEED_ENVIRONMENTS,
                       'ThermalWindow': S.SEED_WINDOWS, 'ThermalSchematic': S.SEED_SCHEMATICS,
                       'ThermalNode': S.SEED_NODES, 'ThermalElement': S.SEED_ELEMENTS})
    return _SEEDS.get(cls, [])


def _rows(manager, cls):
    live = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager is not None else []
    return live or _seed(cls)


def _by(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _given(row):
    return {s.strip() for s in str(_g(row, 'given') or '').split(',') if s.strip()}


def _mat(manager, material, prop):
    """(value, basis dict) from the core material, or (None, why)."""
    if not material:
        return None, 'no material'
    if manager is None:
        return None, 'no manager to read %s of %s' % (prop, material)
    from materialsScience import material_view as mv
    hit = mv.value(manager, material, prop)
    if not hit or hit.get('value') is None:
        return None, '%s holds no %s' % (material, prop)
    return float(hit['value']), {'material': material, 'prop': prop, 'unit': hit.get('unit'), 'basis': hit.get('basis'),
                                 'source': hit.get('source'), 'is_prior': bool(hit.get('is_prior'))}


# ------------------------------------------------------------------------------------------- element laws -> g(Ta, Tb)
def _data():
    from thermal_schematics.objects.thermal import _data as D
    return D


def _conductance(manager, el, kind, p, gaps, eps_bound=None, eps_only=None):
    """g(Ta, Tb) for a conductance element, or None with a gap."""
    key = _g(el, 'key')
    if kind == 'resistance' or (kind == 'contact' and _num(p.get('R_K_W'))):
        R = _num(p.get('R_K_W'))
        if not R or R <= 0:
            gaps.append('%s: no R_K_W' % key)
            return None, {}
        return tn.constant_g(1.0 / R), {'R_K_W': R}
    if kind == 'contact':
        h, A, src = _num(p.get('h_W_m2K')), _num(p.get('area_m2')), 'stated'
        if not h and p.get('contact_ref'):
            hit = getattr(_data(), 'CONTACT', {}).get(p['contact_ref'])
            h, src = (hit['h_W_m2K'], hit['source']) if hit else (None, 'no cited contact %s' % p['contact_ref'])
        if not h or not A:
            gaps.append('%s: contact needs h_W_m2K (or contact_ref) and area_m2, or R_K_W (%s)' % (key, src))
            return None, {}
        return tn.constant_g(h * A), {'h_W_m2K': h, 'h_source': src, 'area_m2': A}
    if kind == 'conduction':
        A, t = _num(p.get('area_m2')), _num(p.get('thickness_m'))
        k, basis = _num(p.get('k_W_mK')), 'stated'
        if k is None:
            k, basis = _mat(manager, p.get('material'), 'thermalConductivity')
        if not A or not t or k is None:
            gaps.append('%s: conduction needs area_m2, thickness_m and k (%s)' % (key, basis if k is None else 'ok'))
            return None, {}
        return tn.constant_g(k * A / t), {'k_W_mK': k, 'k_basis': basis, 'area_m2': A, 'thickness_m': t}
    if kind == 'radiation':
        A, e, F = _num(p.get('area_m2')), _num(p.get('emissivity')), _num(p.get('view_factor'))
        F, src = (1.0 if F is None else F), 'stated'
        if e is None and p.get('emissivity_ref'):
            hit = getattr(_data(), 'EMISSIVITY', {}).get(p['emissivity_ref'])
            e, src = (hit['value'], hit['source']) if hit else (None, 'no cited emissivity %s' % p['emissivity_ref'])
        if A and e is None and eps_only is not None:
            eps_only.append(key)
            if eps_bound is not None and key in eps_bound:
                e, src = eps_bound[key], 'BOUND %g (emissivity not held: %s)' % (eps_bound[key], src)
        if not A or e is None:
            gaps.append('%s: radiation needs area_m2 and emissivity (%s)' % (key, src))
            return None, {}
        return tn.radiation_g(e * F * A), {'area_m2': A, 'emissivity': e, 'emissivity_source': src, 'view_factor': F}
    if kind == 'convection':
        A, h = _num(p.get('area_m2')), _num(p.get('h_W_m2K'))
        if not A:
            gaps.append('%s: convection needs area_m2' % key)
            return None, {}
        if h:
            return tn.constant_g(h * A), {'h_W_m2K': h, 'area_m2': A, 'h_basis': 'stated'}
        corr, L = p.get('correlation') or '', _num(p.get('length_m'))
        A_ = _data()
        if not getattr(A_, 'TABLE', None):
            gaps.append('%s: no cited air properties held' % key)
            return None, {}
        if corr not in A_.CORRELATIONS or not L:
            gaps.append('%s: convection needs h_W_m2K, or a correlation (%s) with length_m'
                        % (key, ' | '.join(sorted(A_.CORRELATIONS))))
            return None, {}
        v = _num(p.get('velocity_m_s'))
        if corr.startswith('forced') and not v:
            gaps.append('%s: forced convection needs velocity_m_s' % key)
            return None, {}
        f = A_.CORRELATIONS[corr]
        g = lambda ta, tb: A * f(ta, tb, L, v, clamp=True)       # noqa: E731 - iterates may leave the table
        g.strict = lambda ta, tb: A * f(ta, tb, L, v)            # the converged state may not
        return g, {'area_m2': A, 'correlation': corr, 'length_m': L, 'velocity_m_s': v}
    if kind == 'finned-surface':
        return _finned(manager, el, p, gaps)
    gaps.append('%s: kind %s is not a conductance' % (key, kind))
    return None, {}


# ------------------------------------------------------------------------------------------- fins (arc tsc-fin)
def fin_layers(manager, arr):
    """([(k, t)], [layer records], why-not) for a ThermalFinArray's layers; k stated or from the core material."""
    out, recs = [], []
    for i, ly in enumerate(loads(_g(arr, 'layers_json'), [])):
        t, k, basis = _num(ly.get('thickness_m')), _num(ly.get('k_W_mK')), ly.get('source') or 'stated'
        if k is None:
            k, basis = _mat(manager, ly.get('material'), 'thermalConductivity')
        if not t or k is None:
            return None, recs, 'fin layer %d: needs thickness_m and k (%s)' % (i, basis if k is None else 'ok')
        out.append((k, t))
        recs.append({'material': ly.get('material'), 'k_W_mK': k, 'k_basis': basis, 'thickness_m': t})
    return (out or None), recs, ('' if out else 'no fin layers')


def fin_field_check(manager, wrap, arr=None):
    """when a wrap sits in a field: each fin layer material's relative permeability and resistivity, or unknown.
    Fins there should conduct heat but be field-inert: magnetic -> flux leaks into the fins; conductive in an AC
    field -> eddy loss in the fins (neither is modelled; the check only says so)."""
    field = (_g(wrap, 'near_field') or 'none').strip()
    if field in ('', 'none'):
        return {'near_field': 'none', 'layers': [], 'flags': []}
    arr = arr or _by(manager, 'ThermalFinArray', _g(wrap, 'fin_array_ref'))
    layers, flags = [], []
    for ly in loads(_g(arr, 'layers_json'), []) if arr is not None else []:
        m = ly.get('material')
        mu, _ = _mat(manager, m, 'relativePermeability')
        rho, _ = _mat(manager, m, 'electricalResistivity')
        rec = {'material': m, 'mu_r': mu, 'resistivity_ohm_m': rho}
        if field in ('magnetic', 'both'):
            if mu is None:
                flags.append('%s: permeability not held - magnetic or not is UNKNOWN' % m)
            elif mu > KNOBS['fin_magnetic_mu_r']:
                flags.append('%s: magnetic (mu_r %.3g) - draws flux from the field' % (m, mu))
        if field in ('magnetic', 'electric', 'both'):
            if rho is None:
                flags.append('%s: resistivity not held - eddy / leakage risk UNKNOWN' % m)
            elif rho < KNOBS['fin_conductive_ohm_m']:
                flags.append('%s: electrically conductive (%.3g ohm m) - eddy currents in an AC field (not modelled)'
                             % (m, rho))
        layers.append(rec)
    return {'near_field': field, 'layers': layers, 'flags': flags,
            'basis': 'knobs fin_magnetic_mu_r / fin_conductive_ohm_m (labelled, not from a source)'}


def _finned(manager, el, p, gaps):
    from materialsScience.engines import fin_array as FA
    key = _g(el, 'key')
    wrap = _by(manager, 'ThermalFinWrap', p.get('fin_wrap') or '')
    if wrap is None:
        gaps.append('%s: no ThermalFinWrap %r' % (key, p.get('fin_wrap')))
        return None, {}
    arr = _by(manager, 'ThermalFinArray', _g(wrap, 'fin_array_ref'))
    shape_row = _by(manager, 'ThermalFinShape', _g(arr, 'shape_ref')) if arr is not None else None
    if arr is None or shape_row is None:
        gaps.append('%s: fin array or shape of wrap %s not found' % (key, _g(wrap, 'name')))
        return None, {}
    layers, recs, why = fin_layers(manager, arr)
    if layers is None:
        gaps.append('%s: %s' % (key, why))
        return None, {}
    k, t_tot = FA.k_layered(layers)
    dims = dict(loads(_g(arr, 'dims_json'), {}))
    base = loads(_g(wrap, 'base_json'), {})
    shape = _g(shape_row, 'shape_key')
    if shape != 'pin':
        dims['fin_thickness_m'] = t_tot
    if shape == 'annular':
        dims['base_radius_m'] = _num(base.get('diameter_m') or 0) / 2.0
    tip = p.get('tip') or 'corrected'
    try:
        A = FA.base_area(base)
        FA.cell(shape, 10.0, k, dims, tip)                     # dimensions checked once, up front
    except (FA.FinError, KeyError, TypeError) as e:
        gaps.append('%s: fin wrap %s: %s' % (key, _g(wrap, 'name'), e))
        return None, {}
    info = {'fin_wrap': _g(wrap, 'name'), 'fin_array': _g(arr, 'name'), 'shape': shape, 'k_fin_W_mK': k,
            'layers': recs, 'base_area_m2': A, 'tip': tip, 'field': fin_field_check(manager, wrap, arr)}
    h_st = _num(p.get('h_W_m2K'))
    if h_st:
        G, c = FA.conductance(shape, h_st, k, dims, A, tip)
        return tn.constant_g(G), dict(info, h_W_m2K=h_st, h_basis='stated', eta=c['eta'], multiplier=c['multiplier'],
                                      biot=c['biot'])
    corr, L, v = p.get('correlation') or '', _num(p.get('length_m')), _num(p.get('velocity_m_s'))
    D_ = _data()
    if corr == 'natural-fin-channel-vertical':
        if shape not in ('straight', 'longitudinal') or not L:
            gaps.append('%s: the fin-channel correlation needs straight / longitudinal fins and length_m (fin length '
                        'up the plate)' % key)
            return None, {}
        gap = float(dims['pitch_m']) - float(dims['fin_thickness_m'])

        def gc(ta, tb, strict=False):
            h = D_.h_fin_channel_vertical(ta, tb, L, gap, clamp=not strict)
            return h * A * FA.cell(shape, max(h, 1e-9), k, dims, tip)['multiplier']
        G = lambda ta, tb: gc(ta, tb)                             # noqa: E731
        G.strict = lambda ta, tb: gc(ta, tb, True)
        return G, dict(info, correlation=corr, length_m=L, gap_m=gap,
                       h_note='vertical fin channel (Bar-Cohen & Rohsenow): the channel between fins counted; the '
                              'exposed base takes the same h; isothermal plates assumed',
                       gap_optimum_at_30K_m=D_.fin_gap_optimum(55.0, 25.0, L))
    if corr not in D_.CORRELATIONS or not L or (corr.startswith('forced') and not v):
        gaps.append('%s: finned surface needs h_W_m2K, or a correlation (%s | natural-fin-channel-vertical) with '
                    'length_m (and velocity_m_s when forced)' % (key, ' | '.join(sorted(D_.CORRELATIONS))))
        return None, {}
    f = D_.CORRELATIONS[corr]

    def g(ta, tb, strict=False):
        h = f(ta, tb, L, v) if strict else f(ta, tb, L, v, clamp=True)
        return h * A * FA.cell(shape, max(h, 1e-9), k, dims, tip)['multiplier']
    G = lambda ta, tb: g(ta, tb)                                  # noqa: E731
    G.strict = lambda ta, tb: g(ta, tb, True)
    note = ('UPPER BOUND: plate natural convection on every fin face; the channel between close fins is not held'
            if corr.startswith('natural') else 'plate forced convection on every fin face (no channel / duct model)')
    return G, dict(info, correlation=corr, length_m=L, velocity_m_s=v, h_note=note)


def _stream(el, p, gaps):
    key = _g(el, 'key')
    q = _num(p.get('flow_m3_h'))
    q = q / 3600.0 if q else (_num(p.get('flow_cfm')) or 0) * M3_S_PER_CFM
    fluid = p.get('fluid') or 'air'
    A_ = _data()
    props = getattr(A_, 'STREAM_FLUIDS', {}).get(fluid)
    if not q:
        gaps.append('%s: stream needs flow_m3_h or flow_cfm' % key)
        return None, {}
    if not props:
        gaps.append('%s: no cited properties for %s' % (key, fluid))
        return None, {}
    g = props['rho_kg_m3'] * props['cp_J_kgK'] * q
    return tn.constant_g(g), {'flow_m3_s': q, 'rho_cp_J_m3K': props['rho_kg_m3'] * props['cp_J_kgK'],
                              'fluid': fluid, 'fluid_at_C': props.get('at_C'), 'source': props.get('source')}


def _parts(manager, sch, bundle=None):
    name = _g(sch, 'name')
    if bundle:
        return bundle['nodes'], bundle['elements']
    return ([n for n in _rows(manager, 'ThermalNode') if _g(n, 'schematic_ref') == name],
            [e for e in _rows(manager, 'ThermalElement') if _g(e, 'schematic_ref') == name])


def build(manager, schematic, ambient_C, bundle=None, eps_bound=None):
    """The engine inputs for one schematic at one ambient, with every element's resolved values and the gaps."""
    sch = _by(manager, 'ThermalSchematic', schematic) if isinstance(schematic, str) else schematic
    if sch is None:
        return {'ok': False, 'error': 'no ThermalSchematic %r' % schematic}
    node_rows, el_rows = _parts(manager, sch, bundle)
    gaps, nodes, links, sources, heaters, resolved, eps_only = [], [], [], [], [], [], []
    for n in node_rows:
        bnd, C = _g(n, 'boundary'), _num(_g(n, 'capacity_J_K')) or 0.0
        if not C and _num(_g(n, 'mass_kg')) and _g(n, 'material_ref'):
            cp, why = _mat(manager, _g(n, 'material_ref'), 'specificHeat')
            if cp is None:
                gaps.append('node %s: capacity not known (%s)' % (_g(n, 'key'), why))
            else:
                C = _num(_g(n, 'mass_kg')) * cp
        fixed = ambient_C if bnd == 'ambient' else (_num(_g(n, 'fixed_C')) if bnd == 'fixed' else None)
        nodes.append({'key': _g(n, 'key'), 'C': C, 'fixed': fixed})
    keys = {nd['key'] for nd in nodes}
    for e in el_rows:
        kind = (_g(e, 'kind_ref') or '').replace('thermal-el:', '')
        p = loads(_g(e, 'params_json'), {})
        a, b, key = _g(e, 'node_a'), _g(e, 'node_b'), _g(e, 'key')
        if a not in keys or (kind not in ('heat-source', 'heater') and b not in keys):
            gaps.append('%s: node %s / %s not in the schematic' % (key, a, b))
            continue
        if kind == 'heat-source':
            P = _num(p.get('P_W'))
            if P is None:
                gaps.append('%s: no P_W' % key)
                continue
            sources.append({'node': a, 'P': P})
            resolved.append({'key': key, 'kind': kind, 'P_W': P})
        elif kind == 'heater':
            P, sp = _num(p.get('P_max_W')), _num(p.get('set_C'))
            if not P or sp is None:
                gaps.append('%s: heater needs P_max_W and set_C' % key)
                continue
            heaters.append({'key': key, 'node': a, 'sense': _g(e, 'sense_node') or a, 'P_max': P, 'set': sp,
                            'band': _num(p.get('band_K')) or 0.0})
            resolved.append({'key': key, 'kind': kind, 'P_max_W': P, 'set_C': sp})
        elif kind == 'airflow':
            g, info = _stream(e, p, gaps)
            if g is not None:
                links.append({'key': key, 'a': a, 'b': b, 'g': g, 'directed': True})
                resolved.append(dict(key=key, kind=kind, **info))
        else:
            g, info = _conductance(manager, e, kind, p, gaps, eps_bound, eps_only)
            if g is not None:
                links.append({'key': key, 'a': a, 'b': b, 'g': g, 'directed': False})
                resolved.append(dict(key=key, kind=kind, **info))
    dropped = [e for e in (_g(x, 'key') for x in el_rows) if e not in {r['key'] for r in resolved}]
    return {'ok': True, 'schematic': sch, 'node_rows': node_rows, 'nodes': nodes, 'links': links, 'sources': sources,
            'heaters': heaters, 'resolved': resolved, 'gaps': gaps, 'dropped': dropped, 'emissivity_only': eps_only}


# -------------------------------------------------------------------------------------------------------------- windows
def _states(sch):
    return {s.strip() for s in str(_g(sch, 'states') or '').split(',') if s.strip()}


def applicable_windows(manager, sch, node_rows, extra=()):
    """[(window dict, [node keys])] for the schematic: stated windows on a node or its part, derived material service
    limits, and CTE fits; plus gaps (materials holding no service limit)."""
    name, states = _g(sch, 'name'), _states(sch)
    by_name = {_g(n, 'name'): _g(n, 'key') for n in node_rows}
    by_part = {}
    for n in node_rows:
        for part in str(_g(n, 'part_ref') or '').split(','):   # a node may carry several parts (a fan in the air)
            if part.strip():
                by_part.setdefault(part.strip(), []).append(_g(n, 'key'))
    out, gaps, inactive = [], [], []
    for w in list(_rows(manager, 'ThermalWindow')) + list(extra or ()):
        subj, during = _g(w, 'subject_ref'), _g(w, 'applies_during') or 'always'
        if _g(w, 'basis') == 'cte-clearance':
            if subj != name:
                continue
            nk = []
        elif subj in by_name:
            nk = [by_name[subj]]
        elif subj in by_part:
            nk = by_part[subj]
        else:
            continue
        wd = {k: _g(w, k) for k in ('name', 'display_name', 'subject_ref', 'purpose', 'applies_during', 't_min_C',
                                    't_max_C', 'given', 'basis', 'derivation_json', 'near_margin_K', 'consequence',
                                    'source')}
        if during != 'always' and during not in states:
            inactive.append({'window': wd['name'], 'applies_during': during})
            continue
        out.append((wd, nk))
    for n in node_rows:
        mat = _g(n, 'material_ref')
        if not mat or _g(n, 'boundary'):
            continue
        v, why = _mat(manager, mat, 'maxServiceTemperature')
        if v is None:
            gaps.append('node %s: %s - no material service limit graded' % (_g(n, 'key'), why))
            continue
        out.append(({'name': 'material:%s:max-service' % mat, 'display_name': '%s maximum service temperature' % mat,
                     'subject_ref': _g(n, 'name'), 'purpose': 'operate', 'applies_during': 'always', 't_min_C': 0.0,
                     't_max_C': v, 'given': 'max', 'basis': 'material', 'derivation_json': '{}',
                     'near_margin_K': 5.0, 'consequence': 'damage-machine', 'source': json.dumps(why)},
                    [_g(n, 'key')]))
    return out, gaps, inactive


def _band(w):
    g = {s.strip() for s in str(w.get('given') or '').split(',') if s.strip()}
    lo = _num(w.get('t_min_C')) if 'min' in g else None
    hi = _num(w.get('t_max_C')) if 'max' in g else None
    return lo, hi


def grade_band(w, t_lo, t_hi):
    lo, hi = _band(w)
    if lo is None and hi is None:
        return {'status': 'unknown', 'why': 'window states neither end'}
    if t_lo is None or t_hi is None:
        return {'status': 'unknown', 'why': 'no temperature for the subject'}
    near = _num(w.get('near_margin_K'))
    near = 5.0 if near is None else near
    margins = []
    if lo is not None:
        margins.append(('below', t_lo - lo))
    if hi is not None:
        margins.append(('above', hi - t_hi))
    side, m = min(margins, key=lambda x: x[1])
    st = 'occurs' if m < 0 else ('near' if m < near else 'clear')
    sides = {sd: {'status': 'occurs' if mm < 0 else ('near' if mm < near else 'clear'), 'margin_K': round(mm, 3)}
             for sd, mm in margins}
    return {'status': st, 'margin_K': round(m, 3), 'side': side, 'sides': sides, 'band_C': [lo, hi],
            'at_C': [t_lo, t_hi]}


def grade_cte(manager, w, temps):
    d = loads(w.get('derivation_json'), {})
    ni, no = d.get('inner_node'), d.get('outer_node')
    mi, mo = d.get('inner_material'), d.get('outer_material')
    L, c, T0 = _num(d.get('length_mm')), _num(d.get('clearance_mm')), _num(d.get('assembly_C'))
    gaps = []
    ai, wi = _mat(manager, mi, 'thermalExpansion')
    ao, wo = _mat(manager, mo, 'thermalExpansion')
    if ai is None:
        gaps.append(wi)
    if ao is None:
        gaps.append(wo)
    if not L or c is None or T0 is None:
        gaps.append('fit needs length_mm, clearance_mm and assembly_C')
    if ni not in temps or no not in temps:
        gaps.append('fit nodes %s / %s have no temperature' % (ni, no))
    if gaps:
        return {'status': 'unknown', 'gaps': gaps}
    ti, to = temps[ni], temps[no]
    closure = L * (ai * (ti - T0) - ao * (to - T0))
    band = None
    if ai != ao:
        t_jam = T0 + c / (L * (ai - ao))
        band = [None, t_jam] if ai > ao else [t_jam, None]
    rem = c - closure
    st = 'occurs' if rem <= 0 else ('near' if rem < KNOBS['cte_near_fraction'] * c else 'clear')
    out = {'status': st, 'closure_mm': round(closure, 5), 'clearance_mm': c, 'remaining_mm': round(rem, 5),
           'inner_C': ti, 'outer_C': to, 'alpha_inner_per_K': ai, 'alpha_outer_per_K': ao,
           'band_if_both_at_one_temperature_C': band, 'near_rule': 'remaining < %.0f %% of the clearance (knob)'
           % (100 * KNOBS['cte_near_fraction'])}
    mp = _num(d.get('max_play_mm'))
    if mp is not None and rem > mp:
        out.update(status='occurs', loosens=True, why='play %.3f mm beyond max_play_mm %.3f' % (rem, mp))
    return out


@read_only
def windows(manager=None, schematic='', **_):
    """The windows that apply to a schematic (its nodes, their parts, their materials, its CTE fits), with bands."""
    sch = _by(manager, 'ThermalSchematic', schematic)
    if sch is None:
        return {'ok': False, 'error': 'no ThermalSchematic %r' % schematic}
    nodes = [n for n in _rows(manager, 'ThermalNode') if _g(n, 'schematic_ref') == schematic]
    ws, gaps, inactive = applicable_windows(manager, sch, nodes)
    return {'ok': True, 'schematic': schematic, 'states': sorted(_states(sch)),
            'windows': [dict(w, nodes=nk, band_C=list(_band(w))) for w, nk in ws], 'inactive': inactive, 'gaps': gaps}


# ---------------------------------------------------------------------------------------------------------------- solve
def _ambients(env):
    g = _given(env)
    lo = _num(_g(env, 'ambient_min_C')) if 'min' in g else None
    hi = _num(_g(env, 'ambient_max_C')) if 'max' in g else None
    out = [('ambient-min', lo)] if lo is not None else []
    if hi is not None and hi != lo:
        out.append(('ambient-max', hi))
    return out


def _environment(manager, name):
    """(environment row or dict, gap): a ThermalEnvironment, or a Worksite (arc wks) whose STATED ambient conditions
    are the range - an end nobody has set is left out and said (never defaulted)."""
    env = _by(manager, 'ThermalEnvironment', name)
    if env is not None:
        return env, ''
    try:
        from worksites.custom.worksite_check import ambient
    except ImportError:
        return None, ''
    lo, hi, why = ambient(manager, name)
    if why.startswith('no Worksite'):
        return None, ''
    given = ','.join(k for k, v in (('min', lo), ('max', hi)) if v is not None)
    return {'name': name, 'ambient_min_C': lo or 0.0, 'ambient_max_C': hi or 0.0, 'given': given}, why


def _worst(statuses):
    return min(statuses, key=lambda s: STATUS_RANK.get(s, 9)) if statuses else 'unknown'


def _strict(links, temps):
    """re-evaluate every law at the solved temperatures without clamping: a law outside its held range raises."""
    for l in links:
        f = getattr(l['g'], 'strict', None)
        if f is not None and l['a'] in temps and l['b'] in temps:
            f(temps[l['a']], temps[l['b']])


def _solve_case(manager, sch, label, ta, mode, t_end_s, dt_s, bundle, eps_bound=None):
    """(case dict, graded list, build) for one ambient, or (None, error, build)."""
    b = build(manager, sch, ta, bundle, eps_bound)
    if not b['ok']:
        return None, b.get('error'), b
    if mode == 'transient':
        miss = [nd['key'] for nd in b['nodes'] if nd['fixed'] is None and not nd['C']]
        try:
            r = tn.transient(b['nodes'], b['links'], b['sources'], b['heaters'], t_end=float(t_end_s),
                             dt=float(dt_s), T0={nd['key']: ta for nd in b['nodes']},
                             record_every=max(1, int(60 / float(dt_s))))
        except ValueError as exc:                          # a law outside its held range: said, never extrapolated
            r = {'ok': False, 'error': 'case %s: %s' % (label, exc)}
        if not r.get('ok'):
            return None, r.get('error'), b
        try:
            _strict(b['links'], r['min_C'])
            _strict(b['links'], r['max_C'])
        except ValueError as exc:
            return None, 'case %s: %s' % (label, exc), b
        lo_t, hi_t = r['min_C'], r['max_C']
        case = {'case': label, 'ambient_C': ta, 'mode': mode, 'final_C': r['final_C'], 'min_C': lo_t,
                'max_C': hi_t, 'heaters': r['heaters'], 'converged': r['converged'], 'massless_nodes': miss,
                'times_s': r['times_s'], 'trajectory_C': r['temps_C']}
        temps_for_fit = r['max_C']
    else:
        try:
            r = tn.steady(b['nodes'], b['links'], b['sources'], b['heaters'])
        except ValueError as exc:
            r = {'ok': False, 'error': 'case %s: %s' % (label, exc)}
        if not r.get('ok'):
            return None, r.get('error'), b
        try:
            _strict(b['links'], r['temps_C'])
        except ValueError as exc:
            return None, 'case %s: %s' % (label, exc), b
        lo_t = hi_t = r['temps_C']
        case = {'case': label, 'ambient_C': ta, 'mode': 'steady', 'temps_C': r['temps_C'], 'flows': r['flows'],
                'heaters': r['heaters'], 'converged': r['converged'], 'balance_W': r['balance_W'],
                'resolved': b['resolved']}
        temps_for_fit = r['temps_C']
    graded = []
    ws, b['window_gaps'], b['inactive'] = applicable_windows(manager, sch, b['node_rows'],
                                                             (bundle or {}).get('windows'))
    for w, nk in ws:
        if w['basis'] == 'cte-clearance':
            res = grade_cte(manager, w, temps_for_fit)
            graded.append(dict(res, window=w['name'], case=label, node='', purpose=w['purpose'],
                               consequence=w['consequence'], basis=w['basis']))
            continue
        for k in nk:
            res = grade_band(w, lo_t.get(k), hi_t.get(k))
            graded.append(dict(res, window=w['name'], case=label, node=k, purpose=w['purpose'],
                               consequence=w['consequence'], basis=w['basis'], source=w['source']))
    return case, graded, b


def evaluate(manager, schematic, environment='', mode='steady', t_end_s=3600.0, dt_s=5.0, bundle=None):
    """bundle: {'schematic', 'nodes', 'elements', 'windows'} row dicts not (yet) in the tables (a generated schematic).

    An element left out for want of a value makes every window of that case 'unknown' (the partial grade is kept) -
    except a radiation element whose only missing value is its emissivity: emissivity is bounded by physics to
    [0, 1], so the case is solved at both bounds, and a window that grades the same at both is graded firmly
    ('holds for any emissivity'); one that differs stays unknown with both grades shown."""
    sch = bundle['schematic'] if bundle else _by(manager, 'ThermalSchematic', schematic)
    if sch is None:
        return {'ok': False, 'error': 'no ThermalSchematic %r' % schematic}
    env_name = environment or _g(sch, 'environment_ref')
    env, env_gap = _environment(manager, env_name)
    if env is None:
        return {'ok': False, 'error': env_gap or ('no ThermalEnvironment or Worksite %r (pass environment or set the '
                                                  'schematic\'s)' % env_name)}
    amb = _ambients(env)
    if not amb:
        return {'ok': False, 'error': env_gap or 'environment %s states no ambient temperature' % env_name}
    cases, graded, gaps, inactive = [], [], [], []
    for label, ta in amb:
        case, gr, b = _solve_case(manager, sch, label, ta, mode, t_end_s, dt_s, bundle)
        for g in b.get('gaps', []) + b.get('window_gaps', []):
            if g not in gaps:
                gaps.append(g)
        if case is None:
            return {'ok': False, 'error': gr, 'gaps': gaps}
        inactive = b.get('inactive', [])
        dropped, eps_only = b['dropped'], b.get('emissivity_only', [])
        if dropped and set(dropped) <= set(eps_only) and len(dropped) <= MAX_BRACKET:
            # every corner of the emissivity box [0, 1]^n: a node temperature is monotone in each conductance alone
            # (a ratio of affine functions of it), so its extremes over the box sit at corners
            import itertools
            corners = []
            for bits in itertools.product((0.0, 1.0), repeat=len(dropped)):
                if not any(bits):
                    corners.append((bits, case, gr))
                    continue
                cc, gg, _bb = _solve_case(manager, sch, label, ta, mode, t_end_s, dt_s, bundle,
                                          eps_bound=dict(zip(dropped, bits)))
                if cc is None:
                    return {'ok': False, 'error': gg, 'gaps': gaps}
                corners.append((bits, cc, gg))
            case = dict(case, bracket='emissivity of %s not held: solved at every corner of [0, 1]' % ', '.join(dropped),
                        corners=[{'emissivity': dict(zip(dropped, bits)),
                                  'temps_C': cc.get('temps_C') or cc.get('max_C')} for bits, cc, _g2 in corners])
            for n, g0 in enumerate(gr):
                for sd in list((g0.get('sides') or {})):
                    per = [gg[n]['sides'][sd] for _b2, _c2, gg in corners]
                    ss = {p['status'] for p in per}
                    ms = [p['margin_K'] for p in per]
                    g0['sides'][sd] = ({'status': next(iter(ss)), 'margin_K': max(ms) if 'occurs' in ss else min(ms)}
                                       if len(ss) == 1 else {'status': 'unknown', 'margin_K': min(ms),
                                                             'at_corners': [p['status'] for p in per]})
                sts = [gg[n]['status'] for _b2, _c2, gg in corners]
                g0['at_corners'] = sts
                if len(set(sts)) > 1:
                    g0['status'] = 'unknown'
                    g0['why'] = 'grade depends on the unknown emissivity of %s' % ', '.join(dropped)
                else:
                    g0['why'] = 'holds for any emissivity of %s (every corner of [0, 1])' % ', '.join(dropped)
                    ms = [gg[n].get('margin_K') for _b2, _c2, gg in corners if gg[n].get('margin_K') is not None]
                    if ms:   # the least favourable margin for clear / near, the smallest violation for occurs
                        g0['margin_K'] = max(ms) if g0['status'] == 'occurs' else min(ms)
        elif dropped:
            # an element with no value was left out: the temperatures are not bounded either way, so no window is
            # graded from them (the partial grade is kept for reading)
            for g in gr:
                for sd in (g.get('sides') or {}).values():
                    sd['partial_status'], sd['status'] = sd['status'], 'unknown'
                if g['status'] != 'unknown':
                    g['partial_status'], g['status'] = g['status'], 'unknown'
                    g['why'] = 'elements left out (no value): %s' % ', '.join(dropped)
        if dropped:
            case['dropped_elements'] = dropped
        cases.append(case)
        graded += gr
    verdict = _worst([g['status'] for g in graded])
    for g in loads(_g(sch, 'gaps_json'), []) + ([env_gap] if env_gap else []):
        if g not in gaps:
            gaps.append(g)
    return {'ok': True, 'schematic': _g(sch, 'name'), 'environment': env_name, 'mode': mode, 'cases': cases,
            'windows': graded, 'verdict': verdict, 'gaps': gaps, 'inactive_windows': inactive}


def _write(manager, res):
    from thermal_schematics.objects.thermal.ThermalRun import ThermalRun
    sch = res['schematic']
    seq = 1 + sum(1 for r in _rows(manager, 'ThermalRun') if _g(r, 'schematic_ref') == sch)
    name = 'thermal-run:%s|%d' % (sch, seq)
    cases = [{k: v for k, v in c.items() if k not in ('trajectory_C',)} for c in res['cases']]
    ThermalRun(manager=manager, name=name, schematic_ref=sch, environment_ref=res['environment'], seq=seq,
               mode=res['mode'], cases_json=json.dumps(cases), windows_json=json.dumps(res['windows']),
               verdict=res['verdict'], gaps_json=json.dumps(res['gaps']), is_prior=False, provenance_id=PROV)
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='thermal-run')
    except Exception:                                      # noqa: BLE001
        pass
    return name


def solve(manager=None, schematic='', environment='', mode='steady', t_end_s='', dt_s='', write='yes', **_):
    """Solve a schematic at both ends of its environment's ambient range and grade every window; a new run each time."""
    mode = mode or 'steady'
    t_end = _num(t_end_s) or 3600.0
    dt = _num(dt_s) or 5.0
    res = evaluate(manager, schematic, environment, mode, t_end, dt)
    if res.get('ok') and str(write or 'yes').lower() in ('yes', 'true', '1') and manager is not None \
            and getattr(manager, 'objectTables', None) is not None:
        res['run'] = _write(manager, res)
    return res


def solve_all(manager=None, write='yes', **_):
    out = []
    for s in _rows(manager, 'ThermalSchematic'):
        r = solve(manager, _g(s, 'name'), write=write)
        out.append({'schematic': _g(s, 'name'), 'ok': r.get('ok'), 'verdict': r.get('verdict'), 'error': r.get('error'),
                    'run': r.get('run')})
    return {'ok': True, 'schematics': out}
