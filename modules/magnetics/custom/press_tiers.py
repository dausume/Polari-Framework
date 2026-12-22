"""
@module magnetics.custom.press_tiers

pms-3 (2026-12-22): which press tier a magnetic material needs, read from the pspp consolidation process rows
(process_type 'consolidation', their output_state_schema_json `makes`). A route is a chain of tiers; the machine a
route needs is its least accessible tier (pspp.consolidation_seed.TIER_ORDER). Per material: the most accessible
PROVEN route (as-published or required) and the most accessible CANDIDATE route (untested), never merged.
"""
import json

VERSION = 'pms-3'


def _rows(manager):
    live = [r for r in getattr(manager, 'objectTables', {}).get('MaterialProcessDefinition', {}).values()
            if getattr(r, 'process_type', '') == 'consolidation'] if manager is not None else []
    if live:
        return [dict(name=r.name, output_state_schema_json=r.output_state_schema_json) for r in live], 'live rows'
    from pspp.consolidation_seed import SEED_CONSOLIDATION_PROCESS_DEFINITIONS
    return SEED_CONSOLIDATION_PROCESS_DEFINITIONS, 'seed rows'


def tiers(manager=None, option='', **_):
    """{option: {proven: {...}, candidate: {...}}} for one option ('' = every option a consolidation row names)"""
    from pspp.consolidation_seed import TIER_ORDER
    rows, where = _rows(manager)
    tier_of = {r['name']: json.loads(r['output_state_schema_json']).get('tier') for r in rows}
    out = {}
    for r in rows:
        o = json.loads(r['output_state_schema_json'])
        for m in o.get('makes', []):
            if option and m['option'] != option:
                continue
            chain = m.get('chain') or [r['name']]
            need = max((tier_of.get(c) for c in chain if tier_of.get(c) in TIER_ORDER), key=TIER_ORDER.index)
            kind = 'candidate' if m['status'] == 'untested-candidate' else 'proven'
            route = dict(needs_tier=need, chain=chain, status=m['status'], basis=m['basis'],
                         machine=o.get('machine_equipment_class'), open_machine_base=o.get('open_machine_base'))
            best = out.setdefault(m['option'], {}).get(kind)
            if best is None or TIER_ORDER.index(need) < TIER_ORDER.index(best['needs_tier']):
                out[m['option']][kind] = route
    if option and option not in out:
        return dict(ok=True, version=VERSION, source=where, option=option, tiers={},
                    note='no consolidation row names %s: its press route is not stated (unknown)' % option)
    return dict(ok=True, version=VERSION, source=where, tier_order=list(TIER_ORDER), tiers=out)


SEED_PRESS_TIER_ANALYSES = [dict(
    name='magnetics-press-tier', domain='magnetics', callable_ref='magnetics.custom.press_tiers:tiers',
    description='Which powder-consolidation press tier (P0 cold die, K kiln, P1 field-aligned, P2 low-temperature hot '
                'press, P3 graphite-die hot press, P4 pulsed-current) a magnetic material needs: its most accessible '
                'proven route and its most accessible untested candidate, from the pspp consolidation rows.',
    params_json=json.dumps({'option': "MagneticMaterialOption name ('' = every option a consolidation row names)"}),
    enabled=True, is_prior=True, provenance_id=VERSION,
    notes='pms-3 2026-12-22: presses as a machine category (Dustin)')]
