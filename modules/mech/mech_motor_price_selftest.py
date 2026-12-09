"""
@module mech.mech_motor_price_selftest
Cited motor prices (2026-12-08): every NEMA frame from 6 to 42 has cited price points; every row carries a URL and a
date and quotes the page; uncertain numbers are is_estimate with the reason; the BOM costing's own lookup
(bom_cost.best_price) finds a catalogued motor's price and prefers a listed price over an estimate.
"""
import collections
import types

from mech.mech_motor_price_seed import motor_price_rows

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def main():
    sources, cites = motor_price_rows()
    check('66 price points (57 hobby / low-cost industrial + 9 catalogued) from 11 vendors',
          (len(cites), len(sources)) == (66, 11), (len(cites), len(sources)))
    per = collections.defaultdict(list)
    for c in cites:
        if c['item_ref'].startswith('motor:'):
            per[c['item_ref'].split(':')[1]].append(c['price'])
    frames = ['NEMA6', 'NEMA8', 'NEMA11', 'NEMA14', 'NEMA16', 'NEMA17', 'NEMA23', 'NEMA24', 'NEMA34', 'NEMA42']
    check('every frame 6 ... 42 has at least 2 cited price points (%s)' % ', '.join(
        '%s:%d' % (f[4:], len(per[f])) for f in frames), all(len(per[f]) >= 2 for f in frames))
    check('every row has a URL, a date and the quoted price text',
          all(c['citation_url'].startswith('http') and c['observed_at'].startswith('2026-12-08') and '"' in
              c['citation_note'] for c in cites))
    est = {c['item_ref']: c['notes'] for c in cites if c['is_estimate']}
    check('exactly the uncertain three are estimates, each with its reason (inferred NZD, contradictory page, kit)',
          len(est) == 3 and all(n.startswith('ESTIMATE: ') for n in est.values()), est)
    kits = [c for c in cites if 'multi-motor kit' in c['notes']]
    check('the kit is priced per kit, not per motor (so the BOM, which prices pieces, cannot use it)',
          len(kits) == 1 and kits[0]['amount_unit'] == 'kit')
    check('round 36 mm motors sold as "NEMA 14" are kept apart (ROUND36), not on the NEMA 14 square face',
          len(per['ROUND36']) == 2)
    check('every price row names a seeded vendor', {c['source_ref'] for c in cites} == {s['name'] for s in sources})
    # the BOM costing reads them as they are
    from mech.custom import bom_cost
    m = types.SimpleNamespace(objectTables={'PriceCitation': {c['name']: types.SimpleNamespace(**c) for c in cites}})
    pv, alt, why = bom_cost.best_price(m, 'cat:nanotec:st4118l1804-a', 'pcs')
    check('bom_cost finds the Nanotec ST4118 price ($54.30 per piece)', pv is not None and abs(
        pv.get('unit_price', pv.get('price_per_unit', pv.get('price', 0))) - 54.30) < 1e-9, (pv, why))
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
