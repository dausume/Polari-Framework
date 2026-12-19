"""
@module tolerancing.custom.tol_coverage

arc gdt-18: how much of a parts list rests on tolerances from an open source, so assembly approaches can be put in
order by it.

For each part variant the dimension report (tol_pairing_checks.tol_dimension_limits) says, per drawn dimension, whether
it has limits (its own standard, a declared general tolerance, or the size rules), only an estimate, no tolerance at
all, or a drawn value outside its standard's limits. This module counts those per variant, weights a parts list by
its counts, and ranks several parts lists.

What the score is NOT: it does not say a joint is strong enough, lasts, or can be made. Strength and long-term checks
decide whether an approach passes; coverage only orders approaches and names what is missing. Nothing is removed: every
approach stays in the answer with its rank and its gaps.

For a screw that is not fully covered the answer names the screws of the same thread and length whose every dimension
has limits, with what differs (head form, drive, head height, head diameter, thread length), so the swap can be judged.
"""
import json

from polariNoCode.analysis_calls import read_only
from tolerancing.custom.tol_checks import _g
from tolerancing.custom.tol_tables import bound as _bound
from tolerancing.custom.tol_feature_checks import _families
from tolerancing.custom.tol_pairing_checks import tol_dimension_limits
from tolerancing.objects.tol._shared import loads

RULE = ('coverage = dimensions with limits / dimensions drawn, weighted by how many of each part the list holds; an '
        'estimate, an unknown and a drawn value outside its limits do not count as covered. It orders approaches; it '
        'does not pass or fail one')
_HAVE = ('passes', 'owned')


def _parts(text):
    """a parts list as {variant: count}: a dict, a JSON object, or 'name, name x 3, ...' -> (dict, problem)"""
    if isinstance(text, dict):
        raw = text
    else:
        text = str(text or '').strip()
        if not text:
            return {}, 'no parts list given'
        if text.startswith('{'):
            try:
                raw = json.loads(text)
            except ValueError as e:
                return {}, 'the parts list is not valid JSON (%s)' % e
        else:
            raw = {}
            for piece in text.split(','):
                name, _, n = piece.strip().partition(' x ')
                if name.strip():
                    try:
                        raw[name.strip()] = raw.get(name.strip(), 0) + (int(float(n)) if n.strip() else 1)
                    except ValueError:
                        return {}, 'the count of %r is not a number (%r)' % (name.strip(), n.strip())
    out = {}
    for k, v in (raw or {}).items():
        try:
            n = int(float(v))
        except (TypeError, ValueError):
            return {}, 'the count of %r is not a number (%r)' % (k, v)
        if n > 0:
            out[str(k)] = out.get(str(k), 0) + n
    return out, '' if out else 'the parts list holds no part with a positive count'


def variant_coverage(manager, variant, _cache=None):
    """one variant -> dict(total, limits, estimate, unknown, outside, share, missing[]) or None if it has no feature"""
    if _cache is not None and variant in _cache:
        return _cache[variant]
    r = tol_dimension_limits(manager, variant=variant, limit=100000)
    out = None
    if r.get('ok'):
        rows = r['results']
        c = dict(total=len(rows), limits=sum(1 for d in rows if d['verdict'] in _HAVE),
                 estimate=sum(1 for d in rows if d['verdict'] == 'estimate'),
                 unknown=sum(1 for d in rows if d['verdict'] == 'unknown'),
                 outside=sum(1 for d in rows if d['verdict'] == 'outside'))
        c['share'] = round(c['limits'] / c['total'], 4) if c['total'] else None
        c['missing'] = sorted({'%s %s: %s' % (d['feature'].rsplit(':', 1)[-1], d['key'], d['verdict'])
                               for d in rows if d['verdict'] not in _HAVE})
        out = c
    if _cache is not None:
        _cache[variant] = out
    return out


def _head(variant):
    d = loads(_g(variant, 'dims_json'), {})
    d = d if isinstance(d, dict) else {}
    a = loads(_g(variant, 'axis_values_json'), {})
    a = a if isinstance(a, dict) else {}
    return dict(head_form=a.get('head_form'), drive=a.get('drive'), head_height_mm=d.get('k', d.get('csh_height')),
                head_diameter_mm=d.get('dk', d.get('dk_max', d.get('csh_diam', d.get('s')))))


def alternatives(manager, variant, fams, cache):
    """fully covered screws of the same thread and nominal length as `variant`, with what differs"""
    v, fam = fams.get(variant, (None, None))
    if v is None or fam is None or _g(fam, 'archetype_ref') != 'at-screw':
        return []
    mine, out = _head(v), []
    for name, (o, of) in sorted(fams.items()):
        if (name == variant or of is None or _g(of, 'archetype_ref') != 'at-screw'
                or _g(of, 'name') == _g(fam, 'name') or _g(o, 'size_key') != _g(v, 'size_key')
                or _g(o, 'length_mm') != _g(v, 'length_mm')):
            continue
        c = variant_coverage(manager, name, cache)
        if not c or c['share'] != 1:
            continue
        theirs = _head(o)
        if (theirs['head_form'] == 'none') != (mine['head_form'] == 'none'):
            continue   # a headless set screw does not stand in for a headed screw, nor the reverse
        out.append(dict(variant=name, standard=_g(of, 'standard'),
                        differs={k: dict(this=mine[k], other=theirs[k]) for k in mine if mine[k] != theirs[k]}))
    return out


def _score(manager, parts, fams, cache):
    rows, tot = [], dict(total=0, limits=0, estimate=0, unknown=0, outside=0)
    absent = []
    for name in sorted(parts):
        n, c = parts[name], variant_coverage(manager, name, cache)
        if c is None:
            absent.append(name)
            rows.append(dict(variant=name, count=n, verdict='unknown',
                             why='no MechFeature rows for this name: not in the catalogue, so not scored'))
            continue
        for k in tot:
            tot[k] += n * c[k]
        row = dict(variant=name, count=n, dimensions=c['total'], limits=c['limits'], estimate=c['estimate'],
                   unknown=c['unknown'], outside=c['outside'], share=c['share'], missing=c['missing'])
        if c['share'] != 1:
            alt = alternatives(manager, name, fams, cache)
            if alt:
                row['fully_covered_alternatives'] = alt
        rows.append(row)
    share = round(tot['limits'] / tot['total'], 4) if tot['total'] else None
    return dict(share=share, estimate_share=round(tot['estimate'] / tot['total'], 4) if tot['total'] else None,
                weighted=tot, parts=rows, not_scored=absent)


@read_only
@_bound
def tol_parts_coverage(manager=None, parts='', **_):
    """How much of one parts list ({variant: count}) has limits from an open source; names what is missing and, for a
    screw that is not fully covered, the fully covered screws of the same thread and length."""
    p, problem = _parts(parts)
    if problem:
        return dict(ok=False, verdict='refused', why=problem)
    fams = _families(manager)
    s = _score(manager, p, fams, {})
    if s['share'] is None:
        return dict(ok=False, verdict='unknown', why='none of these parts is in the catalogue', not_scored=s['not_scored'])
    return dict(ok=True, verdict='scored', rule=RULE, **s)


@read_only
@_bound
def tol_rank_approaches(manager=None, approaches='', **_):
    """Several assembly approaches, each a parts list ({name: {variant: count}}), in order of coverage. Every approach
    stays in the answer. Equal coverage shares a rank, in the order given. An approach with nothing scored is placed last, unranked."""
    if isinstance(approaches, str):
        try:
            approaches = json.loads(approaches) if approaches.strip() else {}
        except ValueError as e:
            return dict(ok=False, verdict='refused', why='approaches is not valid JSON (%s)' % e)
    if not isinstance(approaches, dict) or not approaches:
        return dict(ok=False, verdict='refused', why='give approaches as {name: {variant: count}}')
    fams, cache, scored = _families(manager), {}, []
    for i, (name, parts) in enumerate(approaches.items()):
        p, problem = _parts(parts)
        s = dict(share=None, why=problem) if problem else _score(manager, p, fams, cache)
        scored.append((i, name, s))
    order = sorted(scored, key=lambda t: (t[2]['share'] is None, -(t[2]['share'] or 0),
                                          -(t[2].get('estimate_share') or 0), t[0]))
    out, rank, last = [], 0, None
    for _i, name, s in order:
        key = (s['share'], s.get('estimate_share'))
        if s['share'] is not None and key != last:
            rank, last = rank + 1, key          # equal coverage shares a rank
        out.append(dict(approach=name, rank=rank if s['share'] is not None else None, **s))
    return dict(ok=True, verdict='ranked', rule=RULE, kept=len(out), approaches=out)


def _table(manager, name):
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    return list((tables.get(name) or {}).values()) if tables is not None and name in tables else None


def _lean(s):
    """a score without its per-part rows (for a sub-assembly line)"""
    return {k: s[k] for k in ('share', 'estimate_share', 'weighted', 'not_scored')}


@read_only
@_bound
def tol_assembly_coverage(manager=None, assembly='', **_):
    """A stored assembly at three levels: the whole assembly, each sub-assembly unit of its assembly plan, and each
    part. Parts come from its MechPartInstance rows; units from the RoutingDefinition rows the assembly-steps plan
    wrote (unit, parent, children, instances). The lowest-covered units and parts are listed first: where to act."""
    if not assembly:
        return dict(ok=False, verdict='refused', why='name a MechAssembly')
    inst = _table(manager, 'MechPartInstance')
    if inst is None:
        return dict(ok=False, verdict='unknown', why='no MechPartInstance table is loaded here: nothing to count')
    mine = [i for i in inst if _g(i, 'assembly_ref') == assembly]
    if not mine:
        return dict(ok=False, verdict='unknown', why='no MechPartInstance row names assembly %r' % assembly)

    def count(rows):
        out = {}
        for i in rows:
            try:
                n = int(float(_g(i, 'quantity') or 1))
            except (TypeError, ValueError):
                n = 1
            out[_g(i, 'variant_ref')] = out.get(_g(i, 'variant_ref'), 0) + max(n, 1)
        return out

    fams, cache = _families(manager), {}
    whole = _score(manager, count(mine), fams, cache)
    by_name = {_g(i, 'name'): i for i in mine}
    units, problems = [], []
    for r in _table(manager, 'RoutingDefinition') or []:
        if _g(r, 'variant_ref') != assembly or _g(r, 'per_unit') != 'assembly':
            continue
        note = loads(_g(r, 'notes'), {})
        if not isinstance(note, dict) or 'unit' not in note:
            continue
        names = [n for n in note.get('instances') or [] if n in by_name]
        lost = [n for n in note.get('instances') or [] if n not in by_name]
        if lost:
            problems.append('unit %s names %d instance(s) that are not rows of this assembly' % (note['unit'], len(lost)))
        s = _score(manager, count([by_name[n] for n in names]), fams, cache) if names else dict(
            share=None, estimate_share=None, weighted={}, not_scored=[], parts=[])
        units.append(dict(unit=note['unit'], kind=note.get('kind'), parent=note.get('parent'),
                          children=note.get('children') or [], instances=len(names), routing=_g(r, 'name'),
                          worst_parts=[p['variant'] for p in sorted(
                              (p for p in s['parts'] if p.get('share') is not None and p['share'] < 1),
                              key=lambda p: p['share'])[:5]], **_lean(s)))
    units.sort(key=lambda u: (u['share'] is None, u['share'] if u['share'] is not None else 0, str(u['unit'])))
    parts = sorted(whole['parts'], key=lambda p: (p.get('share') is None, p.get('share') or 0, p['variant']))
    return dict(ok=True, verdict='scored', rule=RULE, assembly=assembly, instances=len(mine),
                share=whole['share'], estimate_share=whole['estimate_share'], weighted=whole['weighted'],
                not_scored=whole['not_scored'], sub_assemblies=units,
                sub_assemblies_note='' if units else 'no assembly plan rows (RoutingDefinition per unit) are held for '
                'this assembly: run mech-assembly-steps to get its sub-assembly units', problems=problems, parts=parts)
