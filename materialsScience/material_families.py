"""
@cross-cutting
@module materialsScience.material_families

Material families (arc mfr, slice mfr-1; rulings D-mfr-1..5, Dustin 2026-12-10).

One parent per material (D-mfr-1): a `MaterialLineage` row per material names its parent, its material class and the rule
that makes it a member. Roots are split by MATERIAL CLASS first, then by dominant element (D-mfr-2), so alumina sits
under `aluminium-oxide-ceramic`, not under `aluminium-metal`. A material made from one sole precursor by a process that
keeps the composition (temper, heat treatment, cold work) is a CHILD of that precursor (D-mfr-3: 6061 -> 6061-T6).
A chemistry-changing process is a relation (mfr-2), never a parent link.

Why a row and not a field on MaterialsScienceMaterial: the 181 existing core rows are seeded insert-only, so a new field
would never reach the live rows; a lineage row per material is a fresh insert with the same one-parent meaning.

Inheritance (D-mfr-4): `value_inherited` reads a child's own value first, then walks up the parents. An inherited value
is marked `inherited_from` and graded provisional; nothing is copied. Existing callers of material_view.value are NOT
switched yet: they keep their current behaviour until the switch is tested across the selftests.
"""
import json

from objectTreeDecorators import treeObject, treeObjectInit

from materialsScience import material_view as mv
from polariNoCode.analysis_calls import read_only

#: D-mfr-2: the class axis comes before the element axis
MATERIAL_CLASSES = ('metal', 'semimetal', 'oxide-ceramic', 'non-oxide-ceramic', 'glass', 'polymer', 'elastomer',
                    'composite', 'natural', 'mineral', 'carbon')
FAMILY_KIND = 'family'          #: material_kind of a family row (a definition by rule, holds no measured values itself)


class MaterialLineage(treeObject):
    """What it is: WHERE ONE MATERIAL SITS IN THE FAMILY TREE - its single parent, its class, and the rule that makes it
    a member (a dominant element, a designation window, a standard, or a process from its sole precursor)."""

    @treeObjectInit
    def __init__(self, name: str = '', parent_ref: str = '', material_class: str = '', defining_rule_json: str = '{}',
                 via_process: str = '', basis: str = 'ruling', source: str = '', decision_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: the material (core name)
        self.parent_ref = parent_ref        #: '' for a root
        self.material_class = material_class
        #: {"dominant": "Al"} | {"designation": "AA 6xxx", "alloying": ["Mg","Si"]} | {"min": {"Cr": 10.5}} |
        #: {"sole_precursor": true} | {"meets": [...requirement names]} (mfr-3) | {"polymer": "polyamide"}
        self.defining_rule_json = defining_rule_json
        self.via_process = via_process      #: D-mfr-3: the process from the sole precursor (e.g. 'solution treat + age')
        self.basis = basis
        self.source = source
        self.decision_ref = decision_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values())


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _lineage(manager):
    return {_g(r, 'name'): r for r in _rows(manager, 'MaterialLineage')}


def _core_name(manager, ref):
    core = mv.resolve(manager, ref)
    return _g(core, 'name') if core is not None else None


def parent(manager, ref):
    name = _core_name(manager, ref) or ref
    r = _lineage(manager).get(name)
    return (_g(r, 'parent_ref') or None) if r is not None else None


def ancestors(manager, ref):
    """[parent, grandparent, ...] up to the root; stops on a cycle (reported by check)."""
    out, seen, cur = [], set(), _core_name(manager, ref) or ref
    while True:
        p = parent(manager, cur)
        if not p or p in seen:
            return out
        out.append(p)
        seen.add(p)
        cur = p


def children(manager, ref):
    name = _core_name(manager, ref) or ref
    return sorted(_g(r, 'name') for r in _rows(manager, 'MaterialLineage') if _g(r, 'parent_ref') == name)


def material_class(manager, ref):
    lin = _lineage(manager)
    for n in [_core_name(manager, ref) or ref] + ancestors(manager, ref):
        c = _g(lin.get(n), 'material_class') if n in lin else ''
        if c:
            return c
    return ''


def _composition(manager, ref):
    """{element: (low, high)} from the composition section, or {}."""
    v = mv.view(manager, ref, sections=['composition'])
    if not v.get('ok'):
        return {}
    out = {}
    for key, val in (v['sections'].get('composition', {}).get('', {}).get('values', {}) or {}).items():
        if key.startswith('massFraction:'):
            lo, hi = val.get('low', val.get('value')), val.get('high', val.get('value'))
            if lo is not None and hi is not None:
                out[key.split(':', 1)[1]] = (float(lo), float(hi))
    return out


def dominant_element(manager, ref):
    """The element with the largest mass fraction (by window midpoint), or None when no composition is held."""
    comp = _composition(manager, ref)
    if not comp:
        return None
    return max(comp, key=lambda e: (comp[e][0] + comp[e][1]) / 2)


def check(manager, ref):
    """Findings for one material's place in the tree (an empty list = consistent). Never a silent pass: what cannot be
    checked is listed as `unchecked`."""
    name = _core_name(manager, ref)
    if name is None:
        return {'ok': False, 'refusal': 'no core material named %r' % ref}
    lin = _lineage(manager)
    r = lin.get(name)
    findings, unchecked = [], []
    if r is None:
        return {'ok': True, 'material': name, 'placed': False, 'findings': [], 'unchecked': ['not placed in the tree']}
    p = _g(r, 'parent_ref')
    if p and _core_name(manager, p) is None:
        findings.append('parent %r is not a core material' % p)
    if p and p in ([name] + ancestors(manager, p)):
        findings.append('cycle through %r' % p)
    cls = _g(r, 'material_class')
    if cls and cls not in MATERIAL_CLASSES:
        findings.append('unknown material class %r' % cls)
    if p and cls and material_class(manager, p) and cls != material_class(manager, p):
        findings.append('class %r differs from the parent\'s %r (D-mfr-2: class first)' % (cls, material_class(manager, p)))
    root_rule = {}
    for n in [name] + ancestors(manager, name):
        rule = json.loads(_g(lin.get(n), 'defining_rule_json', '{}') or '{}') if n in lin else {}
        if 'dominant' in rule:
            root_rule = rule
            break
    dom = dominant_element(manager, name)
    if root_rule.get('dominant'):
        if dom is None:
            unchecked.append('dominant element (no composition held)')
        elif dom != root_rule['dominant']:
            findings.append('dominant element is %s, family needs %s' % (dom, root_rule['dominant']))
    rule = json.loads(_g(r, 'defining_rule_json', '{}') or '{}')
    comp = _composition(manager, name)
    for el, lim in (rule.get('min') or {}).items():
        if el not in comp:
            unchecked.append('%s >= %g %% (no %s window held)' % (el, lim, el))
        elif comp[el][0] < lim:
            findings.append('%s window starts at %g %%, rule needs >= %g %%' % (el, comp[el][0], lim))
    if p:
        pc = _composition(manager, p)
        for el, (lo, hi) in comp.items():
            if el in pc and (lo < pc[el][0] - 1e-9 or hi > pc[el][1] + 1e-9):
                findings.append('%s window %g-%g %% is outside the parent %s window %g-%g %%' % (
                    el, lo, hi, p, pc[el][0], pc[el][1]))
        if comp and not pc:
            unchecked.append('composition windows vs parent (parent holds none)')
    if rule.get('sole_precursor') and not _g(r, 'via_process'):
        findings.append('sole-precursor child names no process (D-mfr-3)')
    out = {'ok': True, 'material': name, 'placed': True, 'parent': p or None, 'class': cls or material_class(manager, name),
           'dominant_element': dom, 'findings': findings, 'unchecked': unchecked}
    if rule.get('meets'):
        out['meets'] = meets_check(manager, name, p, rule['meets'], findings, unchecked)
    return out


def meets_check(manager, name, parent_name, requirement_names, findings, unchecked):
    """mfr-3 (D-mfr-5): a standard-meeting child is valid only when every listed requirement gives `meets`.

    Each requirement is judged on the child's own values first. When the child holds no value, its parent's is used
    and marked `via_parent`: sound because a child's windows lie inside its parent's (checked above), so a parent that
    meets a min / max limit implies the child does. Anything other than `meets` is shown as that verdict."""
    try:
        from material_standards.custom import standards_check as sc
    except Exception:                                   # noqa: BLE001 - the module may be gated out on this instance
        unchecked.append('meets: material_standards module not loaded here')
        return {'status': 'unchecked', 'requirements': []}
    reqs = sc._by_name(manager, 'MaterialUseRequirement')
    core = mv.resolve(manager, name)
    pcore = mv.resolve(manager, parent_name) if parent_name else None
    rows = []
    for rn in requirement_names:
        req = reqs.get(rn)
        if req is None:
            findings.append('meets: no MaterialUseRequirement named %r' % rn)
            rows.append({'requirement': rn, 'verdict': 'missing'})
            continue
        verdict, why = sc._verdict(manager, req, core, None, {})
        via = False
        if verdict == 'unknown' and pcore is not None:
            pv, pwhy = sc._verdict(manager, req, pcore, None, {})
            if pv in ('meets', 'fails'):
                verdict, why, via = pv, pwhy + ' (read from the parent %s)' % parent_name, True
        if verdict == 'fails':
            findings.append('meets: %s fails %s (%s)' % (name, rn, why))
        rows.append({'requirement': rn, 'verdict': verdict, 'why': why, 'via_parent': via,
                     'edition': sc._g(req, 'edition_ref')})
    status = 'valid' if rows and all(r['verdict'] == 'meets' for r in rows) else (
        'fails' if any(r['verdict'] in ('fails', 'missing') for r in rows) else 'not-yet-shown')
    if status == 'not-yet-shown':
        unchecked.append('meets: ' + ', '.join('%s=%s' % (r['requirement'], r['verdict']) for r in rows
                                               if r['verdict'] != 'meets'))
    return {'status': status, 'requirements': rows}


def value_inherited(manager, ref, key, direction='', condition=''):
    """D-mfr-4: the material's own value, else the nearest ancestor's, marked inherited_from and graded provisional."""
    own = mv.value(manager, ref, key, direction=direction, condition=condition)
    if own is not None:
        return own
    for a in ancestors(manager, ref):
        v = mv.value(manager, a, key, direction=direction)
        if v is not None:
            return dict(v, inherited_from=a, grade='provisional',
                        inherited_note='read from %s: the family value, wider than this material (D-mfr-4)' % a)
    return None


# ---------------------------------------------------------------------------------------------------------------
# read-only analyses
# ---------------------------------------------------------------------------------------------------------------

def _subtree(manager, name, depth=0, limit=12):
    kids = children(manager, name) if depth < limit else []
    return {'material': name, 'class': material_class(manager, name),
            'children': [_subtree(manager, k, depth + 1, limit) for k in kids]}


@read_only
def family_tree(manager, root='', **_):
    """The family tree under `root` (or every root when empty), plus the core materials not placed yet."""
    lin = _lineage(manager)
    roots = [root] if root else sorted(n for n, r in lin.items() if not _g(r, 'parent_ref'))
    if root and root not in lin:
        return {'ok': False, 'refusal': '%r is not in the family tree' % root}
    placed = set(lin)
    unplaced = sorted(_g(m, 'name') for m in _rows(manager, 'MaterialsScienceMaterial') if _g(m, 'name') not in placed)
    return {'ok': True, 'trees': [_subtree(manager, r) for r in roots], 'placed': len(placed),
            'unplaced': unplaced if not root else [], 'unplaced_count': len(unplaced)}


@read_only
def family_check(manager, material='', **_):
    """One material's lineage findings, or every placed material's when `material` is empty."""
    if material:
        r = check(manager, material)
        return dict(r, lineage=[r.get('material')] + ancestors(manager, material)) if r.get('ok') else r
    out = [check(manager, n) for n in sorted(_lineage(manager))]
    bad = [r for r in out if r.get('findings')]
    return {'ok': True, 'checked': len(out), 'with_findings': bad, 'consistent': len(out) - len(bad)}


@read_only
def family_value(manager, material='', property='', direction='', condition='', **_):
    """A property value with D-mfr-4 inheritance: own value first, else the nearest ancestor's (marked, provisional)."""
    if _core_name(manager, material) is None:
        return {'ok': False, 'refusal': 'no core material named %r' % material}
    try:
        v = value_inherited(manager, material, property, direction=direction, condition=condition)
    except KeyError as e:
        return {'ok': False, 'refusal': str(e)}
    return {'ok': True, 'material': material, 'property': property, 'value': v,
            'lineage': [material] + ancestors(manager, material)}
