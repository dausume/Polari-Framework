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
    for cls in ('MechMaterialOption', 'MagneticMaterialOption'):       # module facets point at the core by name
        for o in _rows(manager, cls):
            if _g(o, 'name') == ref:
                target = _g(o, 'msci_material_ref') or _g(o, 'material_ref')
                if target and target != ref:
                    return resolve(manager, target)
    return None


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


def value(manager, ref, key, direction='', condition='', section=None):
    """One canonical value: {value|low/high|text, unit, basis, source} or None. Falls back to the default condition."""
    c = canonical(key)
    if c is None:
        raise KeyError('Unknown property %r (not in material_vocabulary).' % key)
    ckey, sec = c[0], section or c[1]
    v = view(manager, ref, sections=[sec])
    if not v.get('ok'):
        return None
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
# FEM

def fem_elastic(manager, ref, condition=''):
    """Elastic constants plus their coverage grade (valid | provisional | invalid | excluded) for the FEM engines."""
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
