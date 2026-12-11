"""
@cross-cutting
@module materialsScience.material_relations

Material relations (arc mfr, slice mfr-2; plan §1.3, rulings D-mfr-1, D-mfr-3, D-orl-30/31).

The family tree (mfr-1, `MaterialLineage`) gives each material ONE parent. Every other link between materials is a
`MaterialRelation` row: a typed, sourced edge in a graph, never a second parent.

| kind            | from -> to                                       | example                                        |
|-----------------|--------------------------------------------------|------------------------------------------------|
| refines-to      | a process turns FROM into TO                     | alumina-ceramic -> aluminium                   |
| recycles-to     | FROM's end-of-life stream is a feedstock for TO  | aluminium@scrap -> aluminium-cast-alloy        |
| substitutes-for | FROM can replace TO in a named role              | stainless-304 for stainless-316 (no Mo)        |
| by-product-of   | FROM leaves a source / process run for TO        | molybdenite <- copper porphyry (D-orl-31)      |
| downgrades-to   | the processing limit: reprocessing FROM gives TO | stainless-316l remelt -> stainless-316         |

`constituent-of` is NOT a relation kind: `MaterialConstituent` already holds it (plan §1.3), so a row of that kind is a
finding pointing there.

Endpoints are typed: `material` (a core MaterialsScienceMaterial), `feedstock` (a MaterialFeedstock `<material>@<form>`)
or `source` (a natural resource such as an ore body; there is no source table yet, so a source endpoint is reported as
`unchecked`, never as resolved). Rare elements stay out of the core materials (D-orl-31): molybdenite is a source.

`via_process` is text until mfr-4 brings RefinementProcess rows; the check then also resolves it there.
A relation can carry a `warning` (Dustin 2026-12-11: an accepted-but-not-ideal route is kept, flagged with its risk).
"""
import json

from objectTreeDecorators import treeObject, treeObjectInit

from materialsScience import material_families as mf
from polariNoCode.analysis_calls import read_only

RELATION_KINDS = ('refines-to', 'recycles-to', 'substitutes-for', 'by-product-of', 'downgrades-to')
ENDPOINT_KINDS = ('material', 'feedstock', 'source')
#: kinds whose edge is made by a process, so the row must name it
PROCESS_KINDS = ('refines-to', 'recycles-to', 'downgrades-to')


class MaterialRelation(treeObject):
    """What it is: ONE TYPED LINK BETWEEN TWO MATERIALS (or a feedstock / natural source) that is not the family parent:
    refines-to, recycles-to, substitutes-for, by-product-of or downgrades-to, with its process, conditions and source."""

    @treeObjectInit
    def __init__(self, name: str = '', kind: str = '', from_ref: str = '', from_kind: str = 'material',
                 to_ref: str = '', to_kind: str = 'material', via_process: str = '', conditions_json: str = '{}',
                 warning: str = '', basis: str = 'estimate', source: str = '', decision_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: '<kind>:<from>-><to>'
        self.kind = kind                    #: one of RELATION_KINDS
        self.from_ref = from_ref
        self.from_kind = from_kind          #: material | feedstock | source
        self.to_ref = to_ref
        self.to_kind = to_kind
        self.via_process = via_process      #: the process (text until mfr-4 RefinementProcess rows)
        #: substitutes-for: {"role": ..., "limits": [...]}; by-product-of: {"main_products": [...]}; others: free
        self.conditions_json = conditions_json
        self.warning = warning              #: a kept-but-not-ideal relation's risk (shown by every check)
        self.basis = basis                  #: ruling | cited | estimate
        self.source = source
        self.decision_ref = decision_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


def relation_name(kind, from_ref, to_ref):
    return '%s:%s->%s' % (kind, from_ref, to_ref)


def _js(text, default):
    try:
        v = json.loads(text) if isinstance(text, str) else text
        return v if v is not None else default
    except (TypeError, ValueError):
        return None


def _resolves(manager, ref, kind):
    """'ok' | 'missing' | 'unchecked' for one endpoint."""
    if kind == 'material':
        return 'ok' if mf._core_name(manager, ref) is not None else 'missing'
    if kind == 'feedstock':
        names = {mf._g(r, 'name') for r in mf._rows(manager, 'MaterialFeedstock')}
        return 'ok' if ref in names else 'missing'
    if kind == 'source':
        return 'unchecked'
    return 'missing'


def _processes(manager):
    return {mf._g(r, 'name') for r in mf._rows(manager, 'RefinementProcess')}


def check_relation(manager, row):
    """Findings for one relation row (empty = consistent) plus what could not be checked. Never a silent pass."""
    g = lambda k, d='': mf._g(row, k, d)  # noqa: E731
    kind, fr, to = g('kind'), g('from_ref'), g('to_ref')
    findings, unchecked = [], []
    if kind == 'constituent-of':
        findings.append('constituent-of is held by MaterialConstituent rows, not as a relation (plan §1.3)')
    elif kind not in RELATION_KINDS:
        findings.append('unknown kind %r (one of %s)' % (kind, ', '.join(RELATION_KINDS)))
    for end, ref, ek in (('from', fr, g('from_kind', 'material')), ('to', to, g('to_kind', 'material'))):
        if not ref:
            findings.append('%s endpoint is empty' % end)
            continue
        if ek not in ENDPOINT_KINDS:
            findings.append('%s endpoint kind %r is not one of %s' % (end, ek, ', '.join(ENDPOINT_KINDS)))
            continue
        st = _resolves(manager, ref, ek)
        if st == 'missing':
            findings.append('%s %s %r does not exist' % (end, ek, ref))
        elif st == 'unchecked':
            unchecked.append('%s source %r: no source table yet' % (end, ref))
    if fr and fr == to and g('from_kind') == g('to_kind'):
        findings.append('a relation from a material to itself')
    cond = _js(g('conditions_json', '{}'), {})
    if cond is None:
        findings.append('conditions_json is not valid JSON')
        cond = {}
    if kind in PROCESS_KINDS:
        proc = g('via_process')
        if not proc:
            findings.append('%s needs the process that makes it (via_process)' % kind)
        else:
            procs = _processes(manager)
            if not procs:
                unchecked.append('via_process %r: no RefinementProcess rows yet (mfr-4)' % proc)
            elif proc not in procs:
                unchecked.append('via_process %r is text, not a RefinementProcess row' % proc)
    if kind == 'substitutes-for' and not (isinstance(cond, dict) and cond.get('role')):
        findings.append('substitutes-for needs the role it substitutes in (conditions_json.role)')
    if kind == 'downgrades-to' and (g('from_kind') != 'material' or g('to_kind') != 'material'):
        findings.append('downgrades-to links two core materials')
    if kind == 'by-product-of' and not (isinstance(cond, dict) and cond.get('main_products')):
        findings.append('by-product-of needs the main products the source is run for (conditions_json.main_products, '
                        'D-orl-31)')
    # D-mfr-3: a sole-precursor child's refines-to must name the same process as its lineage row
    if kind == 'refines-to' and g('to_kind') == 'material' and g('from_kind') == 'material':
        lin = mf._lineage(manager).get(to)
        if lin is not None and mf._g(lin, 'parent_ref') == fr:
            via = mf._g(lin, 'via_process')
            if via and g('via_process') and via != g('via_process'):
                findings.append('lineage says %s is made from %s by %r, the relation says %r'
                                % (to, fr, via, g('via_process')))
    out = {'relation': g('name'), 'kind': kind, 'findings': findings, 'unchecked': unchecked}
    if g('warning'):
        out['warning'] = g('warning')
    return out


def relations_of(manager, ref):
    """Every relation touching `ref` (either end), split by direction."""
    rows = mf._rows(manager, 'MaterialRelation')
    view = lambda r: {k: mf._g(r, k) for k in ('name', 'kind', 'from_ref', 'from_kind', 'to_ref', 'to_kind',  # noqa: E731
                                               'via_process', 'conditions_json', 'warning', 'basis', 'source',
                                               'decision_ref')}
    return {'outgoing': [view(r) for r in rows if mf._g(r, 'from_ref') == ref],
            'incoming': [view(r) for r in rows if mf._g(r, 'to_ref') == ref]}


@read_only
def material_relations(manager, material='', kind='', **_):
    """The relations of one material / feedstock / source, or every relation (optionally of one kind)."""
    if material:
        out = relations_of(manager, material)
        if kind:
            out = {k: [r for r in v if r['kind'] == kind] for k, v in out.items()}
        return dict(ok=True, ref=material, **out)
    rows = [r for r in mf._rows(manager, 'MaterialRelation') if not kind or mf._g(r, 'kind') == kind]
    return {'ok': True, 'count': len(rows),
            'relations': sorted((mf._g(r, 'name') for r in rows))}


@read_only
def relation_check(manager, relation='', **_):
    """Findings for one relation, or for every relation when `relation` is empty. Warnings are always listed."""
    rows = mf._rows(manager, 'MaterialRelation')
    if relation:
        hit = [r for r in rows if mf._g(r, 'name') == relation]
        if not hit:
            return {'ok': False, 'refusal': 'no MaterialRelation named %r' % relation}
        return dict(ok=True, **check_relation(manager, hit[0]))
    out = [check_relation(manager, r) for r in rows]
    return {'ok': True, 'checked': len(out), 'with_findings': [r for r in out if r['findings']],
            'warnings': [{'relation': r['relation'], 'warning': r['warning']} for r in out if r.get('warning')],
            'unchecked': sum(len(r['unchecked']) for r in out),
            'consistent': sum(1 for r in out if not r['findings'])}
