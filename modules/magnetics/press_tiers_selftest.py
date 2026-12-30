"""pms-3: powder-consolidation press tiers (pspp rows) and which tier each magnet needs.

  PYTHONPATH=<framework>:<framework>/modules python3 -m magnetics.press_tiers_selftest
"""
import json
import sys

from magnetics.custom.press_tiers import SEED_PRESS_TIER_ANALYSES, tiers
from pspp.consolidation_seed import SEED_CONSOLIDATION_PROCESS_DEFINITIONS as ROWS, TIER_ORDER

PASS = FAIL = 0


def check(label, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('PASS: %s' % label)
    else:
        FAIL += 1
        print('FAIL: %s %s' % (label, extra))


def main():
    print('== pms-3: the consolidation rows ==')
    out = {r['name']: json.loads(r['output_state_schema_json']) for r in ROWS}
    check('six tiers P0 P1 P2 P3 P4 K, one row each, all process_type consolidation',
          sorted(o['tier'] for o in out.values()) == sorted(TIER_ORDER)
          and all(r['process_type'] == 'consolidation' for r in ROWS))
    from pspp.objects.material_processes._shared import ENERGY_DEPOSITION_MODELS
    check('every heated tier names a known energy-deposition model (P4 is joule, the pulsed current)',
          all(r['energy_deposition_model'] in ('',) + tuple(ENERGY_DEPOSITION_MODELS) for r in ROWS)
          and out['consolidation-p4-pulsed-current-sintering']['tier'] == 'P4'
          and next(r for r in ROWS if r['name'].endswith('p4-pulsed-current-sintering'))['energy_deposition_model']
          == 'joule')
    from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
    names = {o['name'] for o in SEED_MATERIAL_OPTIONS}
    made = [m['option'] for o in out.values() for m in o['makes']]
    check('every material a tier makes is a real option row', set(made) <= names, set(made) - names)
    check('every chain names real consolidation rows',
          all(c in out for o in out.values() for m in o['makes'] for c in m['chain']))
    check('every made-entry carries a status from the three and a basis',
          all(m['status'] in ('as-published', 'required', 'untested-candidate') and m['basis']
              for o in out.values() for m in o['makes']))
    p3 = out['consolidation-p3-hot-press-graphite-die']
    check('no open machine was found for P3 / P4: stated, not invented',
          'none found open' in p3['open_machine_base']
          and 'none found open' in out['consolidation-p4-pulsed-current-sintering']['open_machine_base'])
    check('the P2 open base is the CERN-OHL hot sheet press (OSHWA CA000055)',
          'CA000055' in out['consolidation-p2-low-temp-hot-press']['open_machine_base'])
    p2 = next(r for r in ROWS if r['name'] == 'consolidation-p2-low-temp-hot-press')
    check('P2 holds its machine limit (350 C), unknown windows stay None',
          json.loads(p2['accepted_input_constraints_json'])['max_temperature_c'] == 350.0
          and json.loads(next(r for r in ROWS if r['name'] == 'consolidation-p0-cold-die-press')
                         ['accepted_input_constraints_json'])['max_temperature_c'] is None)

    from pspp.consolidation_seed import TIER_REFS
    check('each press tier names isle-core\'s requested-capability row (press-tier:...); K keeps the kiln\'s own name',
          all(o['machine_tier_ref'] == TIER_REFS[o['tier']] for o in out.values())
          and all(TIER_REFS[t].startswith('press-tier:p') for t in ('P0', 'P1', 'P2', 'P3', 'P4')))
    check('P2 says the published Fe16N2 point is a P4 vacuum result and P2 is untested (isle-core correction)',
          'UNTESTED' in p2['description'] and 'vacuum' in p2['description'])
    print('== pms-3: which tier a magnet needs ==')
    t = tiers()['tiers']
    s = t['opt-sintered-hexaferrite']
    check('sintered ferrite (aligned grade): proven route needs the field-aligned press P1 (+ kiln)',
          s['proven']['needs_tier'] == 'P1' and s['proven']['chain'][-1] == 'consolidation-k-kiln-sintering')
    check('... and a field-free candidate: cold press + kiln on platelet self-alignment, untested, kept apart',
          s['candidate']['needs_tier'] == 'K' and s['candidate']['status'] == 'untested-candidate')
    f = t['opt-fe16n2-sps-bulk']
    check('Fe16N2: as published needs P4 (pulsed current); the open P2 hot press is an untested candidate',
          f['proven']['needs_tier'] == 'P4' and f['proven']['status'] == 'as-published'
          and f['candidate']['needs_tier'] == 'P2')
    check('the exchange spring needs P4 (nm-scale soft regions survive only minutes at temperature)',
          t['opt-exchange-spring']['proven']['needs_tier'] == 'P4')
    check('a chain needs its least accessible tier (the kiln is commoner than the aligning press)',
          TIER_ORDER.index('K') < TIER_ORDER.index('P1'))
    n = tiers(option='opt-ndfeb')
    check('a material no row names: its route is unknown, said so (not guessed)', n['tiers'] == {}
          and 'unknown' in n['note'])
    import importlib
    mod, fn = SEED_PRESS_TIER_ANALYSES[0]['callable_ref'].split(':')
    check('the AnalysisDefinition row resolves', getattr(importlib.import_module(mod), fn) is tiers)

    print('== pms-3: the Fe16N2 powder route (refinement rows) ==')
    from materialsScience.refinement_processes_seed import (FE16N2, FE_RED, SEED_REFINEMENT_PHYSICS,
                                                            SEED_ROUTE_IMPLEMENTATIONS, SEED_ROUTE_PROCESSES)
    pr = {p['name']: p for p in SEED_ROUTE_PROCESSES}
    check('reduction then nitriding exist, each on its physics row',
          FE_RED in pr and FE16N2 in pr and {p['name'] for p in SEED_REFINEMENT_PHYSICS} >= {'hydrogen-reduction',
                                                                                            'gas-nitriding'})
    outs = json.loads(pr[FE16N2]['outputs_json'])
    check('the nitriding by-products (hydrogen, unreacted ammonia) are listed with closure NOT declared (honest)',
          [o for o in outs if o['role'] == 'by-product'] and all(not o.get('treatment') and not o.get('fate')
                                                                for o in outs if o['role'] == 'by-product'))
    check('the unverified nitriding temperature stays 0 (unknown), the reported range only in the notes',
          pr[FE16N2]['temperature_c'] == 0.0 and '110-180' in pr[FE16N2]['notes'])
    check('each step has an equipment-class implementation until isle-core\'s machine rows exist',
          {i['process_ref'] for i in SEED_ROUTE_IMPLEMENTATIONS} >= {FE_RED, FE16N2})
    print('\n%d/%d checks passed' % (PASS, PASS + FAIL))
    return FAIL == 0


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
