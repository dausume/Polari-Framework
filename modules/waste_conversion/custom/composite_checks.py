"""
@module waste_conversion.custom.composite_checks

Read-only questions about the composites that use up waste carbon: from which waste to which part, and how much is used.
"""
import json

from polariNoCode.analysis_calls import read_only

from waste_conversion.custom.waste_checks import _rows, waste_plan
from waste_conversion.objects.waste._shared import CARBON_GRADES, CHARGE_LIMITS


def _samples(manager, c):
    words = [w.lower() for w in (c.sample_matrix or '').split('|') if w]
    return [s for s in _rows(manager, 'WasteCompositeSample') if any(w in s.matrix.lower() for w in words)]


def charge_class(resistivity_ohm_m):
    """'conductive', 'dissipative' or 'insulating' by TRGS 727; None when unknown"""
    if resistivity_ohm_m is None:
        return None
    x = float(resistivity_ohm_m)
    return 'conductive' if x <= CHARGE_LIMITS['conductive'][1] else 'dissipative' if x <= CHARGE_LIMITS['dissipative'][1] \
        else 'insulating'


@read_only
def composite_map(manager, carbon='raw', charge='', product='', **_):
    """analysis composite-map: each composite that can take this grade of carbon, first choice first. Parts that wear or are touched take charcoal
    only (product_safety). With the wastes the
    carbon comes from and the span measured on its samples. charge: '' all, 'dissipative', 'conductive' or 'none'."""
    if carbon not in CARBON_GRADES:
        return {'ok': False, 'error': "carbon '%s' is not one of %s" % (carbon, ', '.join(CARBON_GRADES))}
    wastes = {}
    for c in _rows(manager, 'WasteConversion'):
        if c.product_ref.endswith(':rawcarb'):
            wastes[c.waste_ref] = sorted(s.maker_ref for s in _rows(manager, 'WasteSource') if s.waste_ref == c.waste_ref)
    out = []
    for c in sorted(_rows(manager, 'WasteComposite'), key=lambda c: int(c.rank)):
        if CARBON_GRADES.index(carbon) < CARBON_GRADES.index(c.worst_carbon) or (charge and c.charge != charge) \
                or (product and c.product_ref != product) or (carbon != 'char' and not c.nanotubes_ok):
            continue
        held = _samples(manager, c)
        r = [float(s.resistivity_ohm_m) for s in held if s.resistivity_ohm_m is not None]
        q = [float(s.sheet_ohm_sq) for s in held if s.sheet_ohm_sq is not None]
        out.append(dict(composite=c.name, title=c.title, product=c.product_ref, charge=c.charge, stronger=c.stronger,
                        worstCarbon=c.worst_carbon, rank=int(c.rank), why=c.rank_reason, state=c.state,
                        wearCandidate=bool(c.wear_candidate), stage=c.stage,
                        machines=json.loads(c.machines_json or '[]'), usedFor=json.loads(c.used_for_json or '[]'),
                        samples=len(held), resistivityOhmM=[min(r), max(r)] if r else None,
                        sheetOhmSq=[min(q), max(q)] if q else None, gap=c.gap))
    return {'ok': True, 'carbon': carbon, 'fromWaste': {} if carbon == 'char' else wastes, 'composites': out,
            'note': 'no sample held carbon from a waste gas line: the spans show what the matrix can do with other carbon'}


@read_only
def composite_use(manager, maker='', kg=1.0, recycle=0.0, **_):
    """analysis composite-use: the most raw carbon that making kg of maker can give, and how much of each composite that
    would fill, each taken alone"""
    p = waste_plan(manager, maker=maker, kg=kg, recycle=recycle)
    if not p['ok']:
        return p
    carbon = sum(v for k, v in p['products'].items() if k.endswith(':rawcarb'))
    fills = [dict(composite=c.name, title=c.title, amount=carbon / float(c.kg_carbon_per_unit), unit=c.unit,
                  basis=c.load_basis) for c in sorted(_rows(manager, 'WasteComposite'), key=lambda c: int(c.rank))
             if c.kg_carbon_per_unit is not None and c.nanotubes_ok]
    return {'ok': True, 'maker': maker, 'kg': p['kg'], 'carbonKg': carbon, 'fills': fills,
            'amountUnknown': [c.name for c in _rows(manager, 'WasteComposite') if c.kg_carbon_per_unit is None and c.nanotubes_ok],
            'charcoalOnly': [c.name for c in _rows(manager, 'WasteComposite') if not c.nanotubes_ok],
            'otherwise': 'back into the carbide and chromium furnaces as their carbon',
            'basis': 'upper limit: every carbon monoxide molecule converted, nothing lost'}
