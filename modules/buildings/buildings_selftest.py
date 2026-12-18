"""@module buildings.buildings_selftest - bld-1: the rows construct, the systems are well formed."""
import inspect
import sys

from buildings import buildings_basis as B, buildings_seed as S
from buildings.objects.building import _shared as W

_res = []


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def main():
    check('1. eight row classes, each constructs by name and carries provenance fields',
          len(B.BUILDINGS_CLASSES) == 8 and all(c(name='x').name == 'x' and {'is_prior', 'provenance_id', 'notes'} <= set(
              inspect.signature(c.__init__).parameters) for c in B.BUILDINGS_CLASSES))
    sy = S.SEED_BUILDING_SYSTEMS
    check('1. 15 systems, unique names and order, every field a BuildingSystem field',
          len(sy) == 15 == len({s['name'] for s in sy}) == len({s['order_index'] for s in sy})
          and all(s['name'].startswith('bsys-') and s['display_name'] and s['summary']
                  and set(s) <= set(inspect.signature(B.BuildingSystem.__init__).parameters) for s in sy))
    check('1. the core seeds no building: each kind\'s sub-module does',
          [p[0] for p in S.BUILDINGS_SEED_PAIRS] == ['BuildingSystem', 'BuildingSource', 'BuildingStandardSize'] and W.BUILDING_KINDS == ('home', 'greenhouse'))
    check('1. a cost line with nothing printed is not a zero: amount_stated defaults to False',
          B.BuildingCostLine(name='x').amount_stated is False)
    from buildings import buildings_materials as M
    src = {r['name']: r for r in S.SEED_BUILDING_SOURCES}
    check('2. two sources, each a listed kind with its file\'s SHA-1, what was read and what was not',
          set(src) == {M.WOOD_SOURCE, M.PS20_SOURCE} and all(
              r['source_kind'] in W.SOURCE_KINDS and len(r['file_sha1']) == 40 and r['what_read'] and r['not_read']
              and r['url'].startswith('https://') for r in src.values()))
    z = {r['name']: r for r in S.SEED_STANDARD_SIZES}
    check('2. PS 20-25 Table 3: 39 sizes (boards 7 thicknesses and 13 widths, dimension 6 and 13), each with its printed line',
          len(z) == 39 and [sum(1 for r in z.values() if (r['item'], r['dimension']) == k) for k in (
              ('boards', 'thickness'), ('boards', 'width'), ('dimension', 'thickness'), ('dimension', 'width'))] == [7, 13, 6, 13]
          and all(r['quote'] and str(r['dry_mm']) in r['quote'] and r['dry_in'] in r['quote'] and r['is_minimum'] for r in z.values()))
    check('2. hand-checked against the page: nominal 2 is 38.1 mm (1-1/2) dry, 39.7 (1-9/16) green; nominal 6 wide is '
          '139.7 (5-1/2); nominal 12 wide is 285.8 (11-1/4); a board\'s nominal 1 is 19.1 (3/4)',
          (z['ps20:dimension:thickness:2']['dry_mm'], z['ps20:dimension:thickness:2']['dry_in'],
           z['ps20:dimension:thickness:2']['green_mm'], z['ps20:dimension:thickness:2']['green_in']) == (38.1, '1-1/2', 39.7, '1-9/16')
          and (z['ps20:dimension:width:6']['dry_mm'], z['ps20:dimension:width:6']['dry_in']) == (139.7, '5-1/2')
          and (z['ps20:dimension:width:12']['dry_mm'], z['ps20:dimension:width:12']['dry_in']) == (285.8, '11-1/4')
          and (z['ps20:boards:thickness:1']['dry_mm'], z['ps20:boards:thickness:1']['dry_in']) == (19.1, '3/4'))
    def frac(t):
        whole, _, f = t.replace(' ', '-').rpartition('-')
        n, _, d = f.partition('/')
        return (float(whole) if whole else 0.0) + (float(n) / float(d) if d else float(n))
    check('2. the standard\'s own metric agrees with its inches to its 0.1 mm rounding, on all 78 figures; no size is its '
          'nominal name', all(abs(frac(r[k + '_in']) * 25.4 - r[k + '_mm']) <= 0.06 for r in z.values() for k in ('dry', 'green'))
          and all(r['dry_mm'] < frac(r['nominal_in']) * 25.4 for r in z.values()))
    wood = M.WOOD['rows']
    check('3. Wood Handbook Table 5-3a: 113 species, a green and a 12 % row each; a dash is None, never 0',
          len(wood) == 226 and len({(r['group'], r['species']) for r in wood}) == 113
          and [r for r in wood if r['species'] == 'Tanoak' and r['moisture'] == '12%'][0]['modulus_of_rupture_kPa'] is None
          and not [r for r in wood for c in M.WOOD['columns'] if r[c] == 0])
    try:
        M.species_rows('Oak, red', 'No such oak')
        bad = False
    except KeyError:
        bad = True
    check('3. a species that is not in the table is refused, not approximated', bad)
    p = M.lumber_product('dimension', '2', '4')
    check('3. a softwood 2x4 by the standard: 38.1 by 88.9 mm least, species not stated, two one-sided tolerance rows',
          (p['actual_thickness_mm'], p['actual_width_mm']) == (38.1, 88.9) and p['material_stated'] is False
          and [(t['nominal_mm'], t['lower_dev_um'], t['upper_dev_um']) for t in M.size_tolerance_rows(p)]
          == [(38.1, '0', ''), (88.9, '0', '')])
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    sys.exit(main())
