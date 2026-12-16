"""
@module openmachines.openmachines_parts

mpm-3 (arc mpm): machine BOMs decomposed into shared stock sections, parts and part uses (custom/bom_parts.json,
built by ~/mech-app/ose-tools/bom_parts.py from LifeTrac v25's generated BOM and the wiki's Power Cube VII BOM).
A stock section and a part are each stored once, however many machines use them; `compression()` reports what that
saves.
"""
import json

PROV = 'mpm-3'
#: stock family -> mech parametric_parts family that generates it (exact matches only; others are proposals)
MECH_FAMILIES = {'rectangular-tube': 'rectangular-tube', 'solid-round-rod': 'solid-round-rod'}
#: the source each project's BOM came from (for the README / plan); notes on the project link
BOM_NOTES = {'ose:tractor': 'LifeTrac v25 (OpenSourceEcology/LifeTrac, LifeTrac-v25/DESIGN-STRUCTURAL)'}


def part_rows(data, project_names):
    stocks = [dict(s, mech_family_ref=MECH_FAMILIES.get(s['family'], ''), is_prior=True, provenance_id=PROV)
              for s in data.get('stocks', [])]
    parts = [dict(p, mass_each_kg=p.get('mass_each_kg') or 0.0, is_prior=True, provenance_id=PROV)
             for p in data.get('parts', [])]
    uses = [dict(u, is_prior=True, provenance_id=PROV, notes=BOM_NOTES.get(u['project_ref'], ''))
            for u in data.get('uses', []) if u['project_ref'] in project_names]
    return stocks, parts, uses


def compression(stocks, parts, uses):
    """Rows stored vs one row per BOM line; stock sections shared by more than one machine."""
    by_stock = {}
    pmap = {p['name']: p for p in parts}
    for u in uses:
        s = pmap[u['part_ref']]['stock_ref']
        if s:
            by_stock.setdefault(s, set()).add(u['project_ref'])
    return dict(bom_lines=len(uses), parts=len(parts), stock_sections=len(stocks),
                shared_stock=sorted(s for s, ps in by_stock.items() if len(ps) > 1),
                cut_lines=sum(1 for u in uses if pmap[u['part_ref']]['stock_ref']),
                cut_lines_per_section=round(sum(1 for u in uses if pmap[u['part_ref']]['stock_ref'])
                                            / max(1, len(stocks)), 2),
                with_mech_family=sorted(s['name'] for s in stocks if s['mech_family_ref']))
