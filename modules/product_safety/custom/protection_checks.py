"""
@module product_safety.custom.protection_checks

Read-only: which protections each dangerous material needs, which are planned for it, and what is left without any.
"""
import json

from polariNoCode.analysis_calls import read_only

from product_safety.custom.health_checks import _sheet
from product_safety.custom.safety_checks import _rows
from product_safety.objects.safety._shared import NEEDED


def groups_of(form, levels):
    """groups of danger of one MaterialForm, from its ratings"""
    air = 'high' in (levels['breathing'], levels['cancer'], levels['reproduction'])
    out = []
    if air and form.form in ('powder', 'gas', 'liquid'):
        out.append('breathing, ' + form.form)
    if form.form == 'powder' and levels['breathing'] == 'moderate' and not air:
        out.append('dust')
    if levels['fire'] == 'high':
        out.append('fire, gas' if form.form == 'gas' else 'fire, solid')
    if 'high' in (levels['skin'], levels['eyes']) and form.form != 'gas':
        out.append('skin and eyes')
    return out


def _covers(p, form_name, group):
    only, without = json.loads(p.only_json or '[]'), json.loads(p.not_json or '[]')
    return group in json.loads(p.groups_json or '[]') and (not only or form_name in only) and form_name not in without


@read_only
def protection_coverage(manager, material='', **_):
    """analysis protection-coverage: for every material that needs protection, the planned measures by layer and the layers
    nothing covers. open = dangers written down as unsolved. planned is not built."""
    risks, prot = _rows(manager, 'MaterialRisk'), sorted(_rows(manager, 'Protection'), key=lambda p: int(p.rank))
    out, bare = {}, {}
    for f in _rows(manager, 'MaterialForm'):
        if material and f.material_ref != material:
            continue
        for g in groups_of(f, {t: x['level'] for t, x in _sheet(f, risks)['routes'].items()}):
            row = {y: [p.name for p in prot if p.state != 'open' and p.layer == y and _covers(p, f.name, g)] for y in NEEDED[g]}
            out.setdefault(f.name, {})[g] = row
            miss = [y for y, have in row.items() if not have]
            if miss:
                bare.setdefault(f.name, {})[g] = miss
    return {'ok': True, 'materials': out, 'uncovered': bare, 'open': [dict(name=p.name, title=p.title, gap=p.gap) for p in prot if p.state == 'open'],
            'count': len(out), 'note': 'planned on paper, nothing built'}


@read_only
def protection_order(manager, **_):
    """analysis protection-order: what to work out first, each with its first calculation"""
    return {'ok': True, 'order': [dict(rank=int(p.rank), title=p.title, layer=p.layer, state=p.state, thing=p.thing_ref,
                                       firstCalculation=p.first_calculation, gap=p.gap)
                                  for p in sorted(_rows(manager, 'Protection'), key=lambda p: int(p.rank)) if p.state != 'open']}
