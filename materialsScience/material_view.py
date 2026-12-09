"""
@cross-cutting
@module materialsScience.material_view

mat-1 engine of the ONE material model (pure functions over manager.objectTables; no DB, no imports of domain modules):

  resolve(manager, ref)                          a core MaterialsScienceMaterial row from its name or any alias
                                                 (old snake ids, opt-* ids), or from a module option row's
                                                 msci_material_ref / material_ref
  resolve_text(manager, text)                    free text ('PLA (generic)') -> core name, or an honest "names nothing"
  view(manager, ref, sections=None, condition='') {material, sections: {section: {condition: {model, values}}},
                                                 constituents}; only the requested sections are loaded
  value(manager, ref, key, ...)                  one canonical value (SI) with its basis, or None
  require(manager, ref, keys, ...)               [] or the missing keys, each with its section: an honest refusal
  derive(manager, ref)                           rules-of-mixtures estimates from constituents, tagged 'derived'
  rule_of_mixtures(manager, ref)                 mat-5: density (linear) and E Voigt / Reuss bounds with every input,
                                                 mass -> volume fractions through densities; never over a stated value
  refresh_derived(manager, material='')          mat-5 AnalysisCall: writes those as 'derived' values where none is stated
  fem_elastic(manager, ref, condition='')        what the FEM engines need: isotropic {E, nu} or orthotropic
                                                 {E1, E2, nu12, G12, ...}, plus where each number came from
  normalize_properties(props)                    a module's properties_json -> canonical rows (migration helper)
  section_seed_rows(...)                         seed dicts for MaterialSection + MaterialPropertyValue rows, for any
                                                 module contributing its materials to the core

Units: canonical units from material_vocabulary. Unknown property spellings are reported (never silently dropped).
"""
import json

from materialsScience.material_vocabulary import SECTIONS, VOCAB, canonical


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _loads(text, default):
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------------------------------------------

# Module facet tables whose rows point at a core material through msci_material_ref / material_ref, so their row
# names resolve as aliases of it. mat-4 adds the process tables (casting master feedstocks and metal thermal rows,
# waxprint feedstocks and device-part materials); their old names keep resolving without being copied as aliases.
FACET_CLASSES = ('MechMaterialOption', 'MagneticMaterialOption', 'MasterFeedstockDefinition',
                 'CastingMaterialThermalProfile', 'WaxFeedstockDefinition', 'DeviceMaterialDefinition')


def resolve(manager, ref):
    """Core material row for a name, an alias, or a module option row that points at one; None if unknown."""
    if not ref:
        return None
    mats = _rows(manager, 'MaterialsScienceMaterial')
    for m in mats:
        if _g(m, 'name') == ref:
            return m
    for m in mats:
        if ref in _loads(_g(m, 'aliases_json'), []):
            return m
    for cls in FACET_CLASSES:                                          # module facets point at the core by name
        for o in _rows(manager, cls):
            if _g(o, 'name') == ref:
                target = _g(o, 'msci_material_ref') or _g(o, 'material_ref')
                if target and target != ref:
                    return resolve(manager, target)
    return None


def facet_condition(manager, ref):
    """mat-3: the section condition a module facet row records for its values (msci_condition), '' when none.
    A facet's values sit under a condition named after it when the core's default state is another contributor's."""
    for cls in FACET_CLASSES:
        for o in _rows(manager, cls):
            if _g(o, 'name') == ref:
                return _g(o, 'msci_condition', '') or ''
    return ''


def facet_value(manager, ref, key, condition=''):
    """mat-3 / mat-6 reader for module code that speaks its old unit-in-the-key spelling ('youngs_modulus_mpa'):
    (value in that unit, provenance) from the core, or None when the core holds nothing for it (the caller then reads
    its own row). The provenance is the facet's own tag when the value row was contributed from that facet (source
    '<module> <Class> <ids> (<tag>)'), else 'core:<basis> <source>'. Ranges come back as [low, high]."""
    import re
    c = canonical(key)
    if c is None or resolve(manager, ref) is None:
        return None
    try:
        hit = value(manager, ref, key, condition=condition)
    except KeyError:
        return None
    if not hit:
        return None
    src = hit.get('source') or ''
    tag = re.search(r'\(([^()]*)\)\s*$', src)
    prov = tag.group(1) if tag and re.search(r'(^|[\s,])%s([\s,]|$)' % re.escape(ref), src) else \
        'core:%s %s' % (hit.get('basis', ''), src)
    if 'text' in hit:
        return hit['text'], prov
    if 'low' in hit:
        return [hit['low'] / c[2], hit['high'] / c[2]], prov
    return hit['value'] / c[2], prov


# qualifiers that do not change which material is meant ('PLA (generic)' is PLA). Any other qualifier
# ('PLA (carbon fibre)') is NOT dropped: that text stays unresolved until someone adds it as an alias.
GENERIC_QUALIFIERS = ('generic', 'standard', 'basic', 'unbranded', 'any brand')


def resolve_text(manager, text):
    """Free text naming a material (PrintProfile.material, a lot label ...) -> {ok, material, matched_by, tried} or
    {ok False, error, tried}. Tries the text as given, then normalised forms (lower case, a generic qualifier in
    parentheses dropped, spaces / underscores -> '-'); each form goes through resolve(), i.e. name or aliases_json.
    Nothing is written: the stored text stays as it is."""
    import re
    raw = (text or '').strip()
    if not raw:
        return dict(ok=False, error='No material text given.', tried=[])
    forms = [raw, raw.lower()]
    qual = re.findall(r'\(([^)]*)\)', raw)
    bare = re.sub(r'\s*\([^)]*\)\s*', ' ', raw).strip().lower()
    if qual and all(q.strip().lower() in GENERIC_QUALIFIERS for q in qual):
        forms.append(bare)
    forms = forms + [re.sub(r'[\s_]+', '-', f) for f in forms]
    tried = []
    for f in forms:
        if f in tried:
            continue
        tried.append(f)
        m = resolve(manager, f)
        if m is not None:
            return dict(ok=True, material=_g(m, 'name'), matched_by=f, tried=tried, text=raw)
    hint = ''
    if qual and not all(q.strip().lower() in GENERIC_QUALIFIERS for q in qual):
        hint = ' The qualifier %s is not a generic one, so it was not dropped; add the text as an alias of the material ' \
               'it means.' % ', '.join(repr(q) for q in qual)
    return dict(ok=False, error='%r names no core material (tried %s).%s' % (raw, ', '.join(repr(t) for t in tried), hint),
                tried=tried, text=raw)


def _num(x, default=-1.0):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else default


def _value_out(v):
    kind = _g(v, 'kind', 'value')
    out = dict(unit=_g(v, 'unit'), basis=_g(v, 'basis'), source=_g(v, 'source'), direction=_g(v, 'direction') or '',
               is_prior=bool(_g(v, 'is_prior', False)))
    if kind == 'not-applicable':
        out.update(not_applicable=True, reason=_g(v, 'notes') or 'declared not applicable')
        return out
    if kind == 'range':
        out.update(low=_g(v, 'low'), high=_g(v, 'high'), value=(_g(v, 'low') + _g(v, 'high')) / 2)
    elif kind == 'text':
        out.update(text=_g(v, 'text_value'))
    else:
        out.update(value=_g(v, 'value'))
    cond = _loads(_g(v, 'conditions_json'), {})
    if cond:
        out['conditions'] = cond
    return out


def view(manager, ref, sections=None, condition=None):
    """The material with only the requested sections (all when None). condition=None keeps every condition."""
    m = resolve(manager, ref)
    if m is None:
        return dict(ok=False, error='Unknown material %r.' % ref)
    name = _g(m, 'name')
    want = set(sections) if sections else None
    secs = {}
    rows_by_section = {}
    for s in _rows(manager, 'MaterialSection'):
        if _g(s, 'material_name') != name or _g(s, 'status') == 'planned':
            continue
        if want is not None and _g(s, 'section') not in want:
            continue
        if condition is not None and (_g(s, 'condition') or '') != condition:
            continue
        rows_by_section[_g(s, 'name')] = s
        secs.setdefault(_g(s, 'section'), {})[_g(s, 'condition') or ''] = dict(
            model=_g(s, 'model') or '', status=_g(s, 'status'), axes=_g(s, 'axes_note') or '',
            contributed_by=_g(s, 'contributed_by') or '', values={})
    for v in _rows(manager, 'MaterialPropertyValue'):
        s = rows_by_section.get(_g(v, 'section_name'))
        if s is None:
            continue
        key = _g(v, 'property') + (':' + _g(v, 'direction') if _g(v, 'direction') else '')
        secs[_g(s, 'section')][_g(s, 'condition') or '']['values'][key] = _value_out(v)
    constituents = [dict(name=_g(c, 'constituent_name'), role=_g(c, 'role') or '',
                         volume_fraction=_num(_g(c, 'volume_fraction')), weight_fraction=_num(_g(c, 'weight_fraction')),
                         form=_g(c, 'form') or '', aspect_ratio=_num(_g(c, 'aspect_ratio')), orientation=_g(c, 'orientation') or '')
                    for c in _rows(manager, 'MaterialConstituent') if _g(c, 'material_name') == name]
    return dict(ok=True, material=name, display_name=_g(m, 'display_name') or name, kind=_g(m, 'material_kind'),
                category=_g(m, 'category'), aliases=_loads(_g(m, 'aliases_json'), []), sections=secs,
                constituents=constituents)


def notes(manager, ref, kinds=None, section=None, condition=None, grade=None, include_closed=False):
    """orl-0: the MaterialNote rows of a material (name, alias or module option row), readers' order.

    Order: open before resolved/superseded, then warning > ruling > open-question > usage > process > sourcing >
    end-of-life > observation, then newest first. A scope filter (section / condition / grade) keeps the notes for
    that scope PLUS the material-wide notes ('' scope), since those apply everywhere. include_closed=False drops
    resolved and superseded notes.
    """
    from materialsScience.material_notes import KIND_ORDER
    m = resolve(manager, ref)
    if m is None:
        return dict(ok=False, error='Unknown material %r.' % ref)
    name = _g(m, 'name')
    want = set(kinds) if kinds else None

    def _in_scope(row, key, wanted):
        return wanted is None or (_g(row, key) or '') in ('', wanted)

    out = []
    for r in _rows(manager, 'MaterialNote'):
        if _g(r, 'material_name') != name:
            continue
        status = _g(r, 'status') or 'open'
        if not include_closed and status != 'open':
            continue
        if want is not None and _g(r, 'kind') not in want:
            continue
        if not (_in_scope(r, 'section', section) and _in_scope(r, 'condition', condition)
                and _in_scope(r, 'grade', grade)):
            continue
        out.append(dict(name=_g(r, 'name'), kind=_g(r, 'kind'), title=_g(r, 'title') or '', body=_g(r, 'body') or '',
                        section=_g(r, 'section') or '', condition=_g(r, 'condition') or '', grade=_g(r, 'grade') or '',
                        author=_g(r, 'author') or '', created=_g(r, 'created') or '', basis=_g(r, 'basis') or '',
                        source=_g(r, 'source') or '', related=_loads(_g(r, 'related_refs_json'), []),
                        status=status, superseded_by=_g(r, 'superseded_by') or ''))
    out.sort(key=lambda n: n['created'], reverse=True)
    out.sort(key=lambda n: (n['status'] != 'open', KIND_ORDER.get(n['kind'], 99)))
    return dict(ok=True, material=name, count=len(out), notes=out)


def feedstocks(manager, ref):
    """orl-feed (D-orl-16): the MaterialFeedstock rows of a material (name, alias or module option row), by name."""
    m = resolve(manager, ref)
    if m is None:
        return dict(ok=False, error='Unknown material %r.' % ref)
    rows = sorted((r for r in _rows(manager, 'MaterialFeedstock') if _g(r, 'material_name') == _g(m, 'name')),
                  key=lambda r: _g(r, 'name'))
    return dict(ok=True, material=_g(m, 'name'), feedstocks=[dict(
        name=_g(r, 'name'), form=_g(r, 'form'), condition=_g(r, 'condition') or '',
        aliases=_loads(_g(r, 'aliases_json'), []), basis=_g(r, 'basis'), source=_g(r, 'source') or '') for r in rows])


def feedstock(manager, ref):
    """orl-feed: one feedstock by its name OR any alias ('filament-pla', 'pla-filament', 'pla@filament') -> row|None."""
    for r in _rows(manager, 'MaterialFeedstock'):
        if _g(r, 'name') == ref or ref in _loads(_g(r, 'aliases_json'), []):
            return r
    return None


def value(manager, ref, key, direction='', condition='', section=None):
    """One canonical value: {value|low/high|text, unit, basis, source} or None. Falls back to the default condition."""
    c = canonical(key)
    if c is None:
        raise KeyError('Unknown property %r (not in material_vocabulary).' % key)
    ckey, sec = c[0], section or c[1]
    v = view(manager, ref, sections=[sec])
    if not v.get('ok'):
        return None
    condition = condition or facet_condition(manager, ref)          # mat-3: a facet's own condition, then the default
    conds = v['sections'].get(sec, {})
    for cond in ([condition, ''] if condition else ['']):
        vals = conds.get(cond, {}).get('values', {})
        hit = vals.get(ckey + (':' + direction if direction else '')) or (vals.get(ckey) if direction else None)
        if hit and not hit.get('not_applicable'):
            return dict(hit, property=ckey, section=sec, condition=cond)
    return None


def require(manager, ref, keys, condition=''):
    """[] when every key has a value, else [{property, section, message}] naming each gap."""
    out = []
    for k in keys:
        c = canonical(k)
        if c is None:
            out.append(dict(property=k, section='', message='Unknown property %r.' % k))
        elif value(manager, ref, k, condition=condition) is None:
            out.append(dict(property=c[0], section=c[1], message='%s holds no %s value in section %s%s.' % (
                ref, c[0], c[1], ' (%s)' % condition if condition else '')))
    return out


# ---------------------------------------------------------------------------------------------------------------
# derivation (rules of mixtures)

def derive(manager, ref):
    """Estimates from constituents, each tagged basis='derived' with the rule used. Nothing is written."""
    v = view(manager, ref, sections=[])
    if not v.get('ok') or not v['constituents']:
        return dict(ok=False, error='No constituents recorded for %r.' % ref)
    parts = []
    for c in v['constituents']:
        rho = value(manager, c['name'], 'density')
        E = value(manager, c['name'], 'youngsModulus')
        nu = value(manager, c['name'], 'poissonsRatio')
        parts.append(dict(c, rho=rho and rho.get('value'), E=E and E.get('value'), nu=nu and nu.get('value')))
    out, notes = {}, []
    # volume fractions: given, or from weight fractions and densities
    if all(p['volume_fraction'] >= 0 for p in parts):
        vf = [p['volume_fraction'] for p in parts]
    elif all(p['weight_fraction'] >= 0 and p['rho'] for p in parts):
        inv = [p['weight_fraction'] / p['rho'] for p in parts]
        vf = [x / sum(inv) for x in inv]
        notes.append('volume fractions from weight fractions and constituent densities')
    else:
        return dict(ok=False, error='Constituent fractions or densities missing for %r.' % ref)
    if all(p['rho'] for p in parts):
        out['density'] = dict(value=sum(f * p['rho'] for f, p in zip(vf, parts)), unit='kg/m3', basis='derived',
                              source='rule of mixtures (volume-weighted)')
    if all(p['E'] for p in parts):
        voigt = sum(f * p['E'] for f, p in zip(vf, parts))
        reuss = 1 / sum(f / p['E'] for f, p in zip(vf, parts))
        fibres = [i for i, p in enumerate(parts) if p['role'] == 'fibre']
        if fibres and parts[fibres[0]]['form'] == 'continuous-fibre':
            out['youngsModulus:1'] = dict(value=voigt, unit='Pa', basis='derived', source='Voigt (along continuous fibres)')
            out['youngsModulus:2'] = dict(value=reuss, unit='Pa', basis='derived', source='Reuss (across fibres; lower bound)')
            if all(p['nu'] is not None for p in parts):
                out['poissonsRatio:12'] = dict(value=sum(f * p['nu'] for f, p in zip(vf, parts)), unit='-', basis='derived',
                                               source='Voigt rule of mixtures')
                g = [p['E'] / (2 * (1 + p['nu'])) for p in parts]
                out['shearModulus:12'] = dict(value=1 / sum(f / gi for f, gi in zip(vf, g)), unit='Pa', basis='derived',
                                              source='Reuss (in-plane shear; lower bound)')
        elif fibres:
            i = fibres[0]
            m = next((p for p in parts if p['role'] == 'matrix'), None)
            ar = parts[i]['aspect_ratio'] if parts[i]['aspect_ratio'] > 0 else 20.0
            if m is not None:
                zeta = 2 * ar
                eta = (parts[i]['E'] / m['E'] - 1) / (parts[i]['E'] / m['E'] + zeta)
                e_l = m['E'] * (1 + zeta * eta * vf[i]) / (1 - eta * vf[i])
                out['youngsModulus'] = dict(value=e_l, unit='Pa', basis='derived',
                                            source='Halpin-Tsai, short fibres, aspect %.0f (aligned upper estimate)' % ar)
        else:
            out['youngsModulus'] = dict(low=reuss, high=voigt, value=(voigt + reuss) / 2, unit='Pa', basis='derived',
                                        source='Reuss-Voigt bounds')
    return dict(ok=True, material=v['material'], derived=out, volume_fractions=vf, notes=notes)


# ---------------------------------------------------------------------------------------------------------------
# mat-5: rule of mixtures with its inputs and bounds (reported by rule_of_mixtures, written by refresh_derived)

ROM_PROVENANCE = 'mat-5-rule-of-mixtures'
_TRUSTED_FRACTION = ('cited', 'measured')


def _constituent_rows(manager, name):
    return [c for c in _rows(manager, 'MaterialConstituent') if _g(c, 'material_name') == name]


def _stated(manager, ref, key):
    """The material's own (non-derived) value of key in its default state, or None."""
    v = value(manager, ref, key)
    return v if v is not None and v.get('basis') != 'derived' else None


def rule_of_mixtures(manager, ref):
    """Rules of mixtures from the material's MaterialConstituent rows. Nothing is written.

      density   rho = sum V_i rho_i            linear rule (exact for a void-free mixture)
      E Voigt   E_V = sum V_i E_i              upper bound (iso-strain)
      E Reuss   1 / E_R = sum V_i / E_i        lower bound (iso-stress)

    Fractions: the volume fractions when every constituent states one; otherwise the mass fractions converted
    through the constituent densities, V_i = (w_i / rho_i) / sum_j (w_j / rho_j). Fractions must sum to 1 (a partial
    constituent list is refused, naming the sum). Every result is basis 'derived' and lists its inputs (constituent,
    fraction and its basis, the constituent value with its basis and source). A result never replaces a stated value:
    when the material holds its own non-derived value for the key, the result comes back with applied False and the
    stated value beside it."""
    m = resolve(manager, ref)
    if m is None:
        return dict(ok=False, error='Unknown material %r.' % ref)
    name = _g(m, 'name')
    rows = _constituent_rows(manager, name)
    if not rows:
        return dict(ok=False, material=name, error='No constituents recorded for %s.' % name)
    parts = []
    for c in rows:
        cname = _g(c, 'constituent_name')
        p = dict(constituent=cname, role=_g(c, 'role') or '', form=_g(c, 'form') or '',
                 volume_fraction=_num(_g(c, 'volume_fraction')), weight_fraction=_num(_g(c, 'weight_fraction')),
                 fraction_basis=_g(c, 'basis') or '', fraction_source=_g(c, 'source') or '')
        for key in ('density', 'youngsModulus'):
            v = value(manager, cname, key) if resolve(manager, cname) is not None else None
            p[key] = v if v is not None and 'value' in v else None
        parts.append(p)
    missing_core = [p['constituent'] for p in parts if resolve(manager, p['constituent']) is None]
    if missing_core:
        return dict(ok=False, material=name, error='%s: constituent(s) %s are not core materials.' % (name, ', '.join(missing_core)))
    if all(p['volume_fraction'] >= 0 for p in parts):
        vf, how = [p['volume_fraction'] for p in parts], 'volume fractions as stated'
    elif all(p['weight_fraction'] >= 0 for p in parts):
        lacking = [p['constituent'] for p in parts if p['density'] is None]
        if lacking:
            return dict(ok=False, material=name, fractions=parts, error='%s states mass fractions only, and %s hold(s) no '
                        'density to convert them to volume fractions.' % (name, ', '.join(lacking)))
        inv = [p['weight_fraction'] / p['density']['value'] for p in parts]
        vf, how = [x / sum(inv) for x in inv], 'volume fractions from mass fractions: V_i = (w_i/rho_i) / sum(w_j/rho_j)'
    else:
        return dict(ok=False, material=name, fractions=parts, error='%s: fractions not stated for %s.' % (
            name, ', '.join(p['constituent'] for p in parts if p['volume_fraction'] < 0 and p['weight_fraction'] < 0)))
    basis_sum = sum(p['weight_fraction'] for p in parts) if how.startswith('volume fractions from') else sum(vf)
    if abs(basis_sum - 1.0) > 1e-6:
        return dict(ok=False, material=name, fractions=parts, error='%s: constituent fractions sum to %.4g, not 1 (the '
                    'constituent list is incomplete).' % (name, basis_sum))
    for p, f in zip(parts, vf):
        p['volume_fraction_used'] = f
    derived, refused = {}, {}
    for key in ('density', 'youngsModulus'):
        lacking = [p['constituent'] for p in parts if p[key] is None]
        if lacking:
            refused[key] = 'no %s held for %s' % (key, ', '.join(lacking))
            continue
        inputs = [dict(constituent=p['constituent'], volume_fraction=f, fraction_basis=p['fraction_basis'],
                       value=p[key]['value'], unit=p[key]['unit'], basis=p[key]['basis'], source=p[key].get('source') or '',
                       is_prior=p[key]['is_prior'], **({'range': [p[key]['low'], p[key]['high']]} if 'low' in p[key] else {}))
                  for p, f in zip(parts, vf)]
        ranged = [i['constituent'] for i in inputs if 'range' in i]
        prior = any(i['is_prior'] for i in inputs) or any(p['fraction_basis'] not in _TRUSTED_FRACTION for p in parts)
        if key == 'density':
            out = dict(value=sum(i['volume_fraction'] * i['value'] for i in inputs), unit='kg/m3', bound='linear',
                       rule='linear rule of mixtures, rho = sum V_i rho_i')
        else:
            voigt = sum(i['volume_fraction'] * i['value'] for i in inputs)
            reuss = 1.0 / sum(i['volume_fraction'] / i['value'] for i in inputs)
            out = dict(low=reuss, high=voigt, value=(voigt + reuss) / 2, unit='Pa', bound='reuss-lower / voigt-upper',
                       voigt=dict(value=voigt, bound='upper', rule='Voigt, E = sum V_i E_i'),
                       reuss=dict(value=reuss, bound='lower', rule='Reuss, 1/E = sum V_i / E_i'),
                       rule='Voigt (upper) and Reuss (lower) bounds; the midpoint is not a prediction')
        if ranged:
            out['rule'] += '; range inputs taken at their midpoint: %s' % ', '.join(ranged)
        out.update(basis='derived', is_prior=prior or bool(ranged), inputs=inputs, fractions=how)
        held = _stated(manager, name, key)
        out['applied'] = held is None
        if held is not None:
            out['stated'] = dict(value=held.get('value'), basis=held['basis'], source=held.get('source') or '')
        derived[key] = out
    return dict(ok=True, material=name, fractions=parts, fraction_rule=how, derived=derived, refused=refused)


def _put_row(manager, cls_name, fields):
    """Create or update one row by name (stub managers keep dicts; a live manager builds the row class)."""
    table = manager.objectTables.setdefault(cls_name, {})
    row = next((r for r in table.values() if _g(r, 'name') == fields['name']), None)
    if row is None:
        if type(manager).__name__ == 'SimpleNamespace':
            table[fields['name']] = dict(fields)
            return
        from materialsScience import material_sections as ms
        getattr(ms, cls_name)(manager=manager, **fields)
        return
    for k, v in fields.items():
        if isinstance(row, dict):
            row[k] = v
        elif getattr(row, k, None) != v:
            setattr(row, k, v)


def refresh_derived(manager, material='', **_):
    """AnalysisCall (mat-5): write rule-of-mixtures density and E bounds as basis 'derived' values in the default
    section of every material with constituents (or one). A value is written only where the material holds no
    stated value; a row it wrote earlier (provenance mat-5-rule-of-mixtures) is updated; any other row is never
    touched. Composites with a fibre constituent are skipped for E (directional: derive() gives the orthotropic
    estimate) and say so."""
    names = sorted({_g(c, 'material_name') for c in _rows(manager, 'MaterialConstituent')})
    if material:
        m = resolve(manager, material)
        if m is None:
            return dict(ok=False, status=404, error='Unknown material %r.' % material)
        names = [_g(m, 'name')]
    written, kept, skipped = [], [], {}
    for name in names:
        r = rule_of_mixtures(manager, name)
        if not r.get('ok'):
            skipped[name] = r.get('error')
            continue
        fibre = any(p['role'] == 'fibre' for p in r['fractions'])
        for key, why in r['refused'].items():
            skipped['%s:%s' % (name, key)] = why
        for key, d in r['derived'].items():
            if key == 'youngsModulus' and fibre:
                skipped['%s:%s' % (name, key)] = 'fibre constituent: directional, use derive() (orthotropic estimate)'
                continue
            section = VOCAB[key][0]
            vname = '%s#%s:%s' % (name, section, key)
            existing = next((v for v in _rows(manager, 'MaterialPropertyValue') if _g(v, 'name') == vname), None)
            if not d['applied'] or (existing is not None and _g(existing, 'provenance_id') != ROM_PROVENANCE):
                kept.append(vname)
                continue
            inputs = '; '.join('%s V=%.4g %s=%.6g %s (%s)' % (i['constituent'], i['volume_fraction'], key, i['value'], i['unit'],
                                                              i['basis']) for i in d['inputs'])
            sname = '%s#%s' % (name, section)
            if not any(_g(s, 'name') == sname for s in _rows(manager, 'MaterialSection')):
                _put_row(manager, 'MaterialSection', dict(name=sname, material_name=name, section=section, condition='',
                                                          model='isotropic' if section == 'elastic' else '', status='partial',
                                                          contributed_by='materialsScience', provenance_id=ROM_PROVENANCE,
                                                          notes='holds rule-of-mixtures values only'))
            fields = dict(name=vname, section_name=sname, material_name=name, section=section, property=key,
                          kind='range' if 'low' in d else 'value', value=float(d['value']), low=float(d.get('low', 0.0)),
                          high=float(d.get('high', 0.0)), unit=d['unit'], direction='', conditions_json='{}', basis='derived',
                          is_prior=bool(d['is_prior']), source='%s (%s): %s' % (d['rule'], d['fractions'], inputs),
                          provenance_id=ROM_PROVENANCE, notes='bound: %s' % d['bound'])
            _put_row(manager, 'MaterialPropertyValue', fields)
            written.append(vname)
    if written:
        try:
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason='mat-5 rule of mixtures')
        except Exception:                                            # selftest stub managers have no persistence
            pass
    return dict(ok=True, written=written, kept_stated=kept, skipped=skipped)


# ---------------------------------------------------------------------------------------------------------------
# FEM

def fem_elastic(manager, ref, condition=''):
    """Elastic constants plus their coverage grade (valid | provisional | invalid | excluded) for the FEM engines."""
    condition = condition or facet_condition(manager, ref)          # mat-3: a facet's own condition first
    out = _fem_elastic(manager, ref, condition)
    try:
        from materialsScience.material_coverage import evaluate
        physics = 'linear-elastic-orthotropic' if out.get('model') in ('orthotropic', 'transversely-isotropic') else 'linear-elastic'
        e = evaluate(manager, ref, physics, condition)
        if e.get('ok'):
            out['validity'] = dict(physics=physics, status=e['status'], provisional=e['provisional'], missing=e['missing'],
                                   excluded=e['excluded'])
            if e['status'] == 'excluded':
                out = dict(ok=False, error='%s declares elasticity not applicable: %s' % (
                    e['material'], '; '.join(x['reason'] for x in e['excluded'])), validity=out['validity'])
    except ImportError:
        pass
    return out


def _fem_elastic(manager, ref, condition=''):
    """Elastic constants for the FEM engines. Isotropic {model, E, nu} or orthotropic {model, E1, E2, E3, nu12, nu13,
    nu23, G12, G13, G23}; each number's basis in `basis`. Refuses (ok False) naming what is missing."""
    v = view(manager, ref, sections=['elastic'])
    if not v.get('ok'):
        return v
    conds = v['sections'].get('elastic', {})
    sec = conds.get(condition) or conds.get('')
    if not sec:
        d = derive(manager, ref)
        if d.get('ok') and ('youngsModulus' in d['derived'] or 'youngsModulus:1' in d['derived']):
            dv = d['derived']
            if all(k in dv for k in ('youngsModulus:1', 'youngsModulus:2', 'poissonsRatio:12', 'shearModulus:12')):
                return dict(ok=True, model='orthotropic', E1=dv['youngsModulus:1']['value'], E2=dv['youngsModulus:2']['value'],
                            nu12=dv['poissonsRatio:12']['value'], G12=dv['shearModulus:12']['value'],
                            basis={k: 'derived: ' + dv[key]['source'] for k, key in (('E1', 'youngsModulus:1'), ('E2', 'youngsModulus:2'),
                                                                                    ('nu12', 'poissonsRatio:12'), ('G12', 'shearModulus:12'))})
            if 'youngsModulus' in dv:
                return dict(ok=True, model='isotropic', E=dv['youngsModulus']['value'], nu=0.3,
                            basis=dict(E='derived: ' + dv['youngsModulus']['source'], nu='knob: 0.3 assumed'))
        return dict(ok=False, error='%s has no elastic section%s.' % (v['material'], ' for ' + condition if condition else ''),
                    missing=['youngsModulus', 'poissonsRatio'])
    vals = sec['values']
    model = sec['model'] or 'isotropic'

    def pick(*keys):
        for k in keys:
            if k in vals and 'value' in vals[k]:
                return vals[k]
        return None
    if model == 'isotropic':
        E = pick('youngsModulus', 'flexuralModulus')
        nu = pick('poissonsRatio')
        missing = [k for k, x in (('youngsModulus', E), ('poissonsRatio', nu)) if x is None]
        if missing:
            return dict(ok=False, error='%s elastic section lacks %s.' % (v['material'], ', '.join(missing)), missing=missing)
        src = 'youngsModulus' if 'youngsModulus' in vals else 'flexuralModulus (used as E)'
        return dict(ok=True, model='isotropic', E=E['value'], nu=nu['value'],
                    basis=dict(E='%s %s %s' % (E['basis'], src, E.get('source') or ''), nu='%s %s' % (nu['basis'], nu.get('source') or '')))
    need = dict(E1=('youngsModulus:1', 'youngsModulus:L'), E2=('youngsModulus:2', 'youngsModulus:R'),
                E3=('youngsModulus:3', 'youngsModulus:T'), nu12=('poissonsRatio:12', 'poissonsRatio:LR'),
                nu13=('poissonsRatio:13', 'poissonsRatio:LT'), nu23=('poissonsRatio:23', 'poissonsRatio:RT'),
                G12=('shearModulus:12', 'shearModulus:LR'), G13=('shearModulus:13', 'shearModulus:LT'),
                G23=('shearModulus:23', 'shearModulus:RT'))
    out, basis, missing = dict(ok=True, model=model), {}, []
    for k, keys in need.items():
        x = pick(*keys)
        if x is None:
            if model == 'transversely-isotropic' and k in ('E3', 'nu13', 'G13', 'G23'):
                continue
            if k in ('E3', 'nu13', 'nu23', 'G13', 'G23'):
                continue                                              # 2-D (1-2 plane) solves need E1, E2, nu12, G12
            missing.append(k)
            continue
        out[k] = x['value']
        basis[k] = '%s %s' % (x['basis'], x.get('source') or '')
    if model == 'transversely-isotropic':                             # 2 = 3 by symmetry
        out.setdefault('E3', out.get('E2'))
        out.setdefault('nu13', out.get('nu12'))
        out.setdefault('G13', out.get('G12'))
    if missing:
        return dict(ok=False, error='%s %s elastic section lacks %s.' % (v['material'], model, ', '.join(missing)), missing=missing)
    out['basis'] = basis
    return out


# ---------------------------------------------------------------------------------------------------------------
# migration / contribution helpers

def normalize_properties(props):
    """properties_json {key: {value, unit, provenance, note}} -> ([canonical entries], [unknown keys]).
    -1 values are 'no number held' and are skipped (reported in `skipped`)."""
    out, unknown, skipped = [], [], []
    for key, entry in (props or {}).items():
        c = canonical(key)
        if c is None:
            unknown.append(key)
            continue
        ckey, sec, factor, unit = c
        raw = entry.get('value') if isinstance(entry, dict) else entry
        prov = entry.get('provenance', '') if isinstance(entry, dict) else ''
        note = entry.get('note', '') if isinstance(entry, dict) else ''
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            if raw == -1:
                skipped.append(key)
                continue
            out.append(dict(property=ckey, section=sec, kind='value', value=float(raw) * factor, unit=unit, source=prov,
                            notes=note, from_key=key))
        elif isinstance(raw, (list, tuple)) and len(raw) == 2 and all(isinstance(x, (int, float)) for x in raw):
            out.append(dict(property=ckey, section=sec, kind='range', low=float(raw[0]) * factor, high=float(raw[1]) * factor,
                            unit=unit, source=prov, notes=note, from_key=key))
        else:
            out.append(dict(property=ckey, section=sec, kind='text',
                            text_value=raw if isinstance(raw, str) else json.dumps(raw, sort_keys=True), unit=unit,
                            source=prov, notes=note, from_key=key))
    return out, unknown, skipped


BASIS_OF_PROVENANCE = {'measured': 'measured', 'vendor': 'cited', 'literature': 'cited', 'literature-est': 'cited',
                       'theoretical': 'derived', 'datasheet': 'cited', 'standard': 'cited', 'assumed': 'knob',
                       'estimate': 'knob', 'derived': 'derived'}


def basis_of(provenance):
    p = (provenance or '').lower()
    for k, b in BASIS_OF_PROVENANCE.items():
        if p.startswith(k):
            return b
    return 'cited' if p else 'undetermined'


def section_seed_rows(material, section, values, *, condition='', model='', contributed_by='', source='', axes_note='',
                      provenance_id='', status='defined'):
    """(section_row, [value_rows]) seed dicts. values: [{property, kind, value|low,high|text_value, unit, direction,
    basis, source, conditions, notes, is_prior}] in canonical keys and units."""
    if section not in SECTIONS:
        raise ValueError('Unknown section %r' % section)
    sname = '%s#%s' % (material, section) + ('@%s' % condition if condition else '')
    srow = dict(name=sname, material_name=material, section=section, condition=condition, model=model, status=status,
                axes_note=axes_note, contributed_by=contributed_by, source=source, provenance_id=provenance_id)
    vrows = []
    for v in values:
        if v['property'] not in VOCAB:
            raise ValueError('Not a canonical property: %r' % v['property'])
        if VOCAB[v['property']][0] != section and not (section == 'process' and VOCAB[v['property']][0] == 'process'):
            raise ValueError('%s belongs to section %s, not %s' % (v['property'], VOCAB[v['property']][0], section))
        d = v.get('direction', '')
        vrows.append(dict(
            name='%s:%s' % (sname, v['property']) + (':%s' % d if d else ''), section_name=sname, material_name=material,
            section=section, property=v['property'], kind=v.get('kind', 'value'), value=float(v.get('value', 0.0)),
            low=float(v.get('low', 0.0)), high=float(v.get('high', 0.0)), text_value=v.get('text_value', ''),
            unit=v.get('unit') or VOCAB[v['property']][1], direction=d,
            conditions_json=json.dumps(v.get('conditions', {}), sort_keys=True), basis=v.get('basis', 'cited'),
            is_prior=bool(v.get('is_prior', False)), source=v.get('source', source), provenance_id=provenance_id,
            notes=v.get('notes', '')))
    return srow, vrows


# ---------------------------------------------------------------------------------------------------------------
# mat-11: interactions between materials (Dustin 2026-11-29). A material against itself = its own inherent property
# (VOCAB self key, e.g. frictionStaticSelf, in its tribology section); two materials = MaterialInteraction rows.
# interaction() is the ONE reader; its signature and result shape are a contract other code is written against.

INTERACTION_CLASS = 'MaterialInteraction'
_BASIS_RANK = ('measured', 'cited', 'derived', 'knob', 'undetermined', 'missing')
_GRADE_RANK = ('valid', 'provisional', 'invalid')


def _join_cond(condition, state):
    """Self-interaction section condition: the material condition, '+<state>' when a contact state is named."""
    return '+'.join(x for x in (condition or '', state or '') if x)


def interaction_seed_row(material_a, material_b, kind, prop, value=None, *, low=None, high=None, text=None,
                         condition_a='', condition_b='', state='', basis='cited', is_prior=False, source='',
                         conditions=None, derivation=None, contributed_by='', provenance_id='', notes=''):
    """Seed dict for one MaterialInteraction row: the pair stored sorted (conditions follow their material)."""
    from materialsScience.material_vocabulary import INTERACTION_KINDS, INTERACTION_STATES
    if kind not in INTERACTION_KINDS or prop not in INTERACTION_KINDS[kind]['properties']:
        raise ValueError('Unknown interaction %s:%s' % (kind, prop))
    if state not in INTERACTION_STATES:
        raise ValueError('Unknown contact state %r' % state)
    if material_b < material_a:
        material_a, material_b, condition_a, condition_b = material_b, material_a, condition_b, condition_a
    name = '%s~%s#%s:%s' % (material_a, material_b, kind, prop)
    if condition_a or condition_b:
        name += '@%s|%s' % (condition_a, condition_b)
    if state:
        name += '[%s]' % state
    vk = 'text' if text is not None else 'range' if low is not None else 'value'
    return dict(name=name, material_a_ref=material_a, material_b_ref=material_b, kind=kind, property=prop,
                condition_a=condition_a, condition_b=condition_b, state=state, value_kind=vk,
                value=float(value if value is not None else ((low + high) / 2 if low is not None else 0.0)),
                low=float(low if low is not None else 0.0), high=float(high if high is not None else 0.0),
                text_value=text or '', unit=INTERACTION_KINDS[kind]['properties'][prop][0],
                conditions_json=json.dumps(conditions or {}, sort_keys=True), basis=basis, is_prior=bool(is_prior),
                source=source, derivation_json=json.dumps(derivation or {}, sort_keys=True), contributed_by=contributed_by,
                provenance_id=provenance_id, notes=notes)


def _grade(basis, is_prior, extra):
    """material_coverage's rule, not a new one: held + basis in TRUSTED + not a prior + asked condition -> valid;
    held otherwise -> provisional (each reason listed); not held -> invalid."""
    from materialsScience.material_coverage import TRUSTED
    reasons = list(extra)
    if basis not in TRUSTED:
        reasons.append('basis %s' % basis)
    if is_prior:
        reasons.append('prior (verify)')
    return ('provisional' if reasons else 'valid'), reasons


def _label(name, cond):
    return name + ('@' + cond if cond else '')


def _interaction_one(manager, na, nb, kind, prop, ca, cb, state):
    from materialsScience.material_vocabulary import INTERACTION_KINDS
    unit, _meaning, self_key = INTERACTION_KINDS[kind]['properties'][prop]
    levels = []
    base = dict(material_a=na, material_b=nb, kind=kind, property=prop, condition_a=ca, condition_b=cb, state=state,
                value=None, min=None, max=None, unit=unit, basis='missing', is_prior=False, credibility='invalid',
                reasons=[], source='', source_row=None, self=False, derived=False, derivation=None, gaps=[], levels=levels)

    def _hit(val, lo, hi, basis, prior, source, row_cls, row_name, extra, is_self, cond_used, text=None):
        cred, reasons = _grade(basis, prior, extra)
        return dict(base, value=text if text is not None else val, min=lo, max=hi, basis=basis, is_prior=bool(prior),
                    credibility=cred, reasons=reasons, source=source or '', source_row={'class': row_cls, 'name': row_name},
                    self=is_self, held_condition=cond_used)

    # (a) the material against itself, in one condition: its own inherent property
    if na == nb and ca == cb:
        if self_key is None:
            levels.append(dict(level='self', found=False, why='kind %s has no self-interaction property in the '
                                                               'vocabulary yet' % kind))
        else:
            sec = VOCAB[self_key][0]
            v = view(manager, na, sections=[sec])
            conds = v['sections'].get(sec, {}) if v.get('ok') else {}
            wanted = _join_cond(ca, state)
            for cand in ([wanted, _join_cond('', state)] if ca else [wanted]):
                hit = conds.get(cand, {}).get('values', {}).get(self_key)
                if hit and hit.get('not_applicable'):
                    levels.append(dict(level='self', found=False, condition=cand, why='declared not applicable: %s'
                                       % hit.get('reason')))
                    break
                if hit:
                    levels.append(dict(level='self', found=True, condition=cand))
                    extra = [] if cand == wanted else ['condition %r not held for %s; general value used' % (ca, na)]
                    sname = '%s#%s' % (na, sec) + ('@' + cand if cand else '')
                    return _hit(hit.get('value'), hit.get('low'), hit.get('high'), hit.get('basis'), hit.get('is_prior'),
                                hit.get('source'), 'MaterialPropertyValue', '%s:%s' % (sname, self_key), extra, True,
                                cand, hit.get('text'))
            else:
                levels.append(dict(level='self', found=False, condition=wanted, property=self_key))
    # (b) a relational row for the pair, most specific conditions first; the contact state must match exactly
    rows = []
    for r in _rows(manager, INTERACTION_CLASS):
        if _g(r, 'kind') != kind or _g(r, 'property') != prop or (_g(r, 'state') or '') != state:
            continue
        ra, rb = _g(r, 'material_a_ref'), _g(r, 'material_b_ref')
        cra, crb = _g(r, 'condition_a') or '', _g(r, 'condition_b') or ''
        if (ra, rb) == (na, nb):
            rows.append(((cra, crb), r))
        if (rb, ra) == (na, nb) and ra != rb:
            rows.append(((crb, cra), r))
        elif ra == rb == na:
            rows.append(((crb, cra), r))
    order = []
    for c in ((ca, cb), (ca, ''), ('', cb), ('', '')):
        if c not in order:
            order.append(c)
    for c in order:
        match = sorted((r for cc, r in rows if cc == c), key=lambda r: _g(r, 'name'))
        if not match:
            continue
        r = match[0]
        levels.append(dict(level='pair', found=True, conditions=list(c)))
        extra = []
        if c[0] != ca:
            extra.append('condition %r not held for %s; general row used' % (ca, na))
        if c[1] != cb:
            extra.append('condition %r not held for %s; general row used' % (cb, nb))
        vk = _g(r, 'value_kind') or 'value'
        if vk == 'not-applicable':
            levels[-1].update(found=False, why='declared not applicable: %s' % (_g(r, 'notes') or ''))
            break
        lo, hi = (_g(r, 'low'), _g(r, 'high')) if vk == 'range' else (None, None)
        out = _hit(_g(r, 'value'), lo, hi, _g(r, 'basis'), _g(r, 'is_prior'), _g(r, 'source'), INTERACTION_CLASS,
                   _g(r, 'name'), extra, False, list(c), _g(r, 'text_value') if vk == 'text' else None)
        der = _loads(_g(r, 'derivation_json'), {})
        if der:
            out.update(derived=True, derivation=der)
        return out
    else:
        levels.append(dict(level='pair', found=False, conditions=[list(c) for c in order]))
    # (c) derivation from the two materials' own properties: no cited rule is implemented for any kind yet, so none is
    # produced (Dustin 2026-11-29 scope: derivation is later work; no invented averages)
    levels.append(dict(level='derived', found=False, why='no cited derivation rule implemented for kind %s' % kind))
    # (d) nothing held: a named gap, never a default
    base['gaps'] = ['%s %s: no %spair value held for %s / %s%s' % (
        kind, prop, 'self or ' if na == nb else '', _label(na, ca), _label(nb, cb), (' [%s]' % state) if state else '')]
    base['reasons'] = ['not held']
    return base


def interaction(manager, material_a, material_b, kind, property=None, condition_a='', condition_b='', state=''):
    """The physics of material_a against material_b for one kind (material_vocabulary.INTERACTION_KINDS), with its
    provenance and credibility. Resolution, each level recorded in 'levels': (a) a == b in one condition -> the
    material's own self-interaction property; (b) a MaterialInteraction row for the pair, order-independent, most
    specific conditions first (state must match exactly); (c) derived (no rule implemented yet); (d) value None and a
    named gap. property=None returns every property of the kind: value / min / max are then {property: number}, and
    'properties' holds each single result. Unknown kind or property raises KeyError (as value() does)."""
    from materialsScience.material_vocabulary import INTERACTION_KINDS, interaction_property
    if kind not in INTERACTION_KINDS:
        raise KeyError('Unknown interaction kind %r (known: %s).' % (kind, ', '.join(sorted(INTERACTION_KINDS))))
    if property is not None:
        p = interaction_property(kind, property)
        if p is None:
            raise KeyError('Unknown property %r of interaction kind %r.' % (property, kind))
        props = [p]
    else:
        props = list(INTERACTION_KINDS[kind]['properties'])
    ca, cb, state = condition_a or '', condition_b or '', state or ''
    ma, mb = resolve(manager, material_a), resolve(manager, material_b)
    if ma is None or mb is None:
        unknown = [str(x) for x, m in ((material_a, ma), (material_b, mb)) if m is None]
        res = dict(material_a=_g(ma, 'name') if ma else material_a, material_b=_g(mb, 'name') if mb else material_b,
                   kind=kind, property=property, condition_a=ca, condition_b=cb, state=state, value=None, min=None,
                   max=None, unit=None, basis='missing', is_prior=False, credibility='invalid', reasons=['not held'],
                   source='', source_row=None, self=False, derived=False, derivation=None, levels=[],
                   gaps=['%s: unknown material %s (no core MaterialsScienceMaterial or alias)' % (kind, ', '.join(unknown))])
        return res
    na, nb = _g(ma, 'name'), _g(mb, 'name')
    parts = {p: _interaction_one(manager, na, nb, kind, p, ca, cb, state) for p in props}
    if property is not None:
        return parts[props[0]]
    held = {p: r for p, r in parts.items() if r['value'] is not None}
    units = sorted({r['unit'] for r in parts.values() if r['unit']})
    return dict(material_a=na, material_b=nb, kind=kind, property=None, condition_a=ca, condition_b=cb, state=state,
                value={p: r['value'] for p, r in held.items()} or None,
                min={p: r['min'] for p, r in held.items() if r['min'] is not None} or None,
                max={p: r['max'] for p, r in held.items() if r['max'] is not None} or None,
                unit=units[0] if len(units) == 1 else {p: r['unit'] for p, r in parts.items()},
                basis=max((r['basis'] for r in parts.values()), key=_BASIS_RANK.index),
                is_prior=any(r['is_prior'] for r in held.values()),
                credibility=max((r['credibility'] for r in parts.values()), key=_GRADE_RANK.index),
                reasons=sorted({x for r in parts.values() for x in r['reasons']}),
                source='; '.join(dict.fromkeys(r['source'] for r in held.values() if r['source'])),
                source_row=[r['source_row'] for r in held.values()] or None,
                self=bool(held) and all(r['self'] for r in held.values()),
                derived=any(r['derived'] for r in held.values()),
                derivation={p: r['derivation'] for p, r in held.items() if r['derivation']} or None,
                gaps=[g for r in parts.values() for g in r['gaps']], properties=parts)
