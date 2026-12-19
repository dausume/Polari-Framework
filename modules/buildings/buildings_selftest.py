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
    check('1. nine row classes, each constructs by name and carries provenance fields',
          len(B.BUILDINGS_CLASSES) == 9 and all(c(name='x').name == 'x' and {'is_prior', 'provenance_id', 'notes'} <= set(
              inspect.signature(c.__init__).parameters) for c in B.BUILDINGS_CLASSES))
    sy = S.SEED_BUILDING_SYSTEMS
    check('1. 16 systems, unique names and order, every field a BuildingSystem field',
          len(sy) == 16 == len({s['name'] for s in sy}) == len({s['order_index'] for s in sy})
          and all(s['name'].startswith('bsys-') and s['display_name'] and s['summary']
                  and set(s) <= set(inspect.signature(B.BuildingSystem.__init__).parameters) for s in sy))
    check('1. the core seeds no building: each kind\'s sub-module does',
          [p[0] for p in S.BUILDINGS_SEED_PAIRS] == ['BuildingSystem', 'BuildingSource', 'BuildingStandardSize', 'BuildingCodeValue'] and W.BUILDING_KINDS == ('home', 'greenhouse'))
    check('1. a cost line with nothing printed is not a zero: amount_stated defaults to False',
          B.BuildingCostLine(name='x').amount_stated is False)
    from buildings.custom import codes as C, materials as M
    src = {r['name']: r for r in S.SEED_BUILDING_SOURCES}
    check('2. three sources, each a listed kind with its file\'s SHA-1, what was read and what was not',
          set(src) == {M.WOOD_SOURCE, M.PS20_SOURCE, C.IRC_SOURCE} and all(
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
    cv = S.SEED_CODE_VALUES
    by = {k: [r for r in cv if r['subject'] == k] for k in W.CODE_SUBJECTS}
    check('5. 6161 code values with unique names, every field a BuildingCodeValue field, each with its source, clause, '
          'page, printed cell and quote: 9 live loads, 8 deflection limits, 6144 spans (1024 floor joist cells, 5120 rafter cells)',
          len(cv) == 6161 == len({r['name'] for r in cv}) and [len(by[k]) for k in W.CODE_SUBJECTS] == [9, 8, 6144]
          and all(set(r) <= set(inspect.signature(B.BuildingCodeValue.__init__).parameters) and r['source_ref'] == C.IRC_SOURCE
                  and r['clause'] and r['page'] and r['as_printed'] and r['as_printed'] in r['quote']
                  and r['unit'] in W.CODE_UNITS and r['value'] > 0 for r in cv))
    ll = C.live_loads(cv)
    check('5. loads are the printed pounds per square foot times the code\'s own factor 0.0479, which each row quotes: '
          'rooms 40 -> 1.916 kPa, sleeping rooms 30 -> 1.437 kPa',
          ll['room-not-sleeping']['kPa'] == 1.916 and ll['room-sleeping']['kPa'] == 1.437 and all(
              abs(r['value'] - int(r['as_printed']) * 0.0479) < 1e-9 and '0.0479 kPa' in r['conversion_quote'] for r in by['live-load']))
    dl = C.deflection_limits(cv)
    check('5. deflection limits: L/360 for floors with plaster or stucco, L/240 for all other members',
          (dl['floor-ceiling-plaster']['ratio'], dl['other-member']['ratio']) == (360.0, 240.0)
          and all(r['as_printed'].endswith('/%d' % r['value']) for r in by['deflection-limit']))
    cells = C.span_table(cv, '2 x 12')
    key = lambda c: (c['spacing_in'], c['species_group'], c['grade'], c['dead_load_psf'])
    cell = {key(c): c for c in cells}
    check('5. spans are feet and inches turned exactly: 23-3 -> 7086.6 mm, 10-1 -> 3073.4 mm; 4 spacings x 4 groups x 4 '
          'grades x 2 dead loads',
          len(cell) == 128 and C.ft_in_to_mm('23-3') == 7086.6 and cell[('12', 'Douglas fir-larch', 'SS', 10)]['span_mm'] == 7086.6
          and cell[('24', 'Hem-fir', '#3', 20)]['span_mm'] == 3073.4 and C.spacings_mm(cv, '2x12') == [304.8, 406.4, 487.68, 609.6])
    sp, gr, sz = ['12', '16', '19.2', '24'], ['SS', '#1', '#2', '#3'], ['2x6', '2x8', '2x10', '2x12']
    groups = sorted({c['species_group'] for c in cells})
    full = {(u, z) + key(c): c['span_mm'] for u in C.FLOOR_USES for z in sz for c in C.span_table(cv, z, u)}
    odd = [k for k, v in full.items()
           if (sp.index(k[2]) and full[k[:2] + (sp[sp.index(k[2]) - 1],) + k[3:]] < v)          # wider spacing
           or (gr.index(k[4]) and full[k[:4] + (gr[gr.index(k[4]) - 1], k[5])] < v)            # lower grade
           or (k[5] == 20 and full[k[:5] + (10,)] < v)                                         # heavier dead load
           or (sz.index(k[1]) and full[(k[0], sz[sz.index(k[1]) - 1]) + k[2:]] > v)            # deeper joist
           or (k[0] == 'room-not-sleeping' and full[('room-sleeping',) + k[1:]] < v)]          # heavier live load
    check('5. both tables as read are consistent with themselves and each other, in all 1024 cells: no span grows with '
          'wider spacing, a lower grade, a heavier dead load, a shallower joist or a heavier live load',
          len(groups) == 4 and len(full) == 1024 and not odd, odd)
    s30 = {key(c): c for c in C.span_table(cv, '2x8', 'room-sleeping')}
    names = {r['name']: r for r in cv}
    check('5. by hand: sleeping areas, 2x8 Southern pine #2 at 16 in, dead load 10 psf, is 14-2 (4318 mm) from Table '
          'R502.3.1(1); the living-area rows keep the names they had; the one cell the scan prints oddly says so',
          s30[('16', 'Southern pine', '#2', 10)]['span_mm'] == 4318.0 and s30[('16', 'Southern pine', '#2', 10)]['clause'] == 'Table R502.3.1(1)'
          and names['irc2012:max-span:2x12:12:douglas-fir-larch:SS:dl10']['clause'] == 'Table R502.3.1(2)'
          and names['irc2012:max-span:sleeping:2x12:19.2:hem-fir:no2:dl10']['as_printed'] == '17-1'
          and 'kept as printed' in names['irc2012:max-span:sleeping:2x12:19.2:hem-fir:no2:dl10']['notes']
          and len([r for r in cv if r['notes'] and r['subject'] == 'max-span' and 'rafter' not in r['name']]) == 9)
    rz = ['2x4', '2x6', '2x8', '2x10', '2x12']
    raf = {(u, z) + key(c): c for u in C.RAFTER_USES for z in rz for c in C.span_table(cv, z, u)}
    rv = {k: (c['span_mm'], bool(c['at_least'])) for k, c in raf.items()}
    odd = [k for k, v in rv.items()
           if (sp.index(k[2]) and rv[k[:2] + (sp[sp.index(k[2]) - 1],) + k[3:]] < v)          # wider spacing
           or (gr.index(k[4]) and rv[k[:4] + (gr[gr.index(k[4]) - 1], k[5])] < v)            # lower grade
           or (k[5] == 20 and rv[k[:5] + (10,)] < v)                                         # heavier dead load
           or (rz.index(k[1]) and rv[(k[0], rz[rz.index(k[1]) - 1]) + k[2:]] > v)            # deeper rafter
           or (k[0] == 'rafter-ceiling-attached' and rv[('rafter-ceiling-not-attached',) + k[1:]] < v)]  # tighter limit
    over = [c for c in raf.values() if c['at_least']]
    check('5. both rafter tables as read (R802.5.1(1) and (2), 1280 cells) are consistent with themselves and each '
          'other: no span grows with wider spacing, a lower grade, a heavier dead load, a shallower rafter or the '
          'tighter deflection limit; 112 cells print "Note b" and are held as "more than 26 ft", not as a span',
          len(raf) == 1280 and not odd and len(over) == 112 and all(
              c['span_mm'] == 7924.8 and c['as_printed'] == 'Note b' and c['size'] in ('2x8', '2x10', '2x12') for c in over), odd)
    SP1 = dict(species_group='Southern pine', grade='#1')
    r10, r20, wide = (C.judge_span(cv, '2x8', 4876.8, True, use='rafter-ceiling-not-attached',
                                   where=dict(SP1, dead_load_psf=d), spacing_mm=s_)
                      for d, s_ in ((10, 609.6), (20, 609.6), (10, 1219.2)))
    check('5. by hand: a 2x8 Southern pine #1 rafter at 24 in, ceiling not attached, may span 17-9 at dead load 10 psf '
          '(a 16 ft piece meets it) and 15-4 at 20 psf (a 16 ft bought length is then unknown, not a failure)',
          (r10['verdict'], r10['longest_allowed']['as_printed'], r10['clause']) == ('meets', '17-9', 'Table R802.5.1(1)')
          and (r20['verdict'], r20['longest_allowed']['as_printed']) == ('unknown', '15-4') and r10['cells'] == 1)
    check('5. a spacing wider than any the table lists is "not covered", neither a pass nor a failure; a span beyond a '
          '"Note b" cell is unknown even when it is the design\'s own; a floor question never sees rafter rows',
          wide['verdict'] == 'not-covered' and wide['widest_listed_mm'] == 609.6
          and C.judge_span(cv, '2x12', 8000.0, False, use='rafter-ceiling-not-attached')['verdict'] == 'unknown'
          and len(C.span_table(cv, '2x12')) == 128 and C.spacings_mm(cv, '2x4') == [])
    snow = {(u, z) + key(c): c for n in C.RAFTER_SNOW_USES for u in C.RAFTER_SNOW_USES[n] for z in rz
            for c in C.span_table(cv, z, u)}
    sv = {k: (c['span_mm'], bool(c['at_least'])) for k, c in snow.items()}
    lighter = {'snow50': 'snow30', 'snow70': 'snow50'}

    def other(k, a, b):
        return (k[0].replace(a, b),) + k[1:]
    sodd = sorted(k for k, v in sv.items()
                  if (sp.index(k[2]) and sv[k[:2] + (sp[sp.index(k[2]) - 1],) + k[3:]] < v)
                  or (gr.index(k[4]) and sv[k[:4] + (gr[gr.index(k[4]) - 1], k[5])] < v)
                  or (k[5] == 20 and sv[k[:5] + (10,)] < v)
                  or (rz.index(k[1]) and sv[(k[0], rz[rz.index(k[1]) - 1]) + k[2:]] > v)
                  or (k[0].endswith('ceiling-attached') and sv[other(k, 'ceiling-attached', 'ceiling-not-attached')] < v)
                  or any(a in k[0] and sv[other(k, a, b)] < v for a, b in lighter.items()))
    printed_so = [('rafter-snow50-ceiling-attached', '2x10', '16', 'Spruce-pine-fir', 'SS', 20)]
    least = [c for c in snow.values() if c['at_least']]
    check('5. the six snow-load rafter tables as read (R802.5.1(3) to (8), 3840 cells): no span grows with wider '
          'spacing, a lower grade, a heavier dead load, a shallower rafter, the tighter deflection limit or more snow, '
          'but for one cell where the code disagrees with itself (table (6) prints 16-8 where table (4) prints 15-11; '
          'both kept as printed, both say so); 37 "Note b" cells and one cell printed without its inches ("10-") are '
          'held as least values',
          len(snow) == 3840 and sodd == printed_so and len(least) == 38
          and sorted(c['as_printed'] for c in least if c['as_printed'] != 'Note b') == ['10-']
          and all('16-8' in r['notes'] and '15-11' in r['notes'] for r in cv
                  if r['name'] in ('irc2012:max-span:rafter:snow50:ceiling-attached:2x10:16:spruce-pine-fir:SS:dl20',
                                   'irc2012:max-span:rafter:snow50:ceiling-not-attached:2x10:16:spruce-pine-fir:SS:dl20'))
          and len([r for r in cv if ':snow50:' in r['name'] and '16-8' in r['notes']]) == 2, sodd)
    s30, s50, s70 = (C.judge_span(cv, '2x8', 3000.0, False, use=C.RAFTER_SNOW_USES[n][0], where=dict(SP1, dead_load_psf=10),
                                  spacing_mm=609.6) for n in (30, 50, 70))
    cut = C.judge_span(cv, '2x6', 3100.0, False, use='rafter-snow50-ceiling-not-attached', spacing_mm=609.6,
                       where=dict(species_group='Douglas fir-larch', grade='SS', dead_load_psf=10))
    check('5. by hand: a 2x8 Southern pine #1 rafter at 24 in, ceiling not attached, dead load 10 psf, may span 14-9 '
          'under 30 psf of ground snow, 12-0 under 50 and 10-5 under 70; a span past the cell printed "10-" is unknown, '
          'never a failure',
          [j['longest_allowed']['as_printed'] for j in (s30, s50, s70)] == ['14-9', '12-0', '10-5']
          and [j['verdict'] for j in (s30, s50, s70)] == ['meets'] * 3 and s30['clause'] == 'Table R802.5.1(3)'
          and 'ground snow load 1.437 kPa' in s30['applies_to'] and cut['verdict'] == 'unknown' and '"10-"' in cut['reason'])
    j16, j20, j10 = (C.judge_span(cv, '2x12', x) for x in (4876.8, 6096.0, 3048.0))
    check('5. a 2x12 span against the table: 3048 mm meets every cell; 4876.8 mm is allowed in 74 of 128 and 6096 mm in '
          '23 of 128, so both are unknown until species group, grade, spacing and dead load are stated',
          j10['verdict'] == 'meets' and (j16['verdict'], j16['cells_allowing']) == ('unknown', 74)
          and (j20['verdict'], j20['cells_allowing']) == ('unknown', 23) and j20['allowing'][0]['span_mm'] == 7086.6, (j16, j20))
    check('5. a length that is only an upper bound cannot fail the table; the design\'s own span can; a size with no '
          'table is unknown',
          C.judge_span(cv, '2x12', 8000.0, True)['verdict'] == 'unknown' and C.judge_span(cv, '2x12', 8000.0, False)['verdict'] == 'fails'
          and C.judge_span(cv, '2x4', 1000.0)['verdict'] == 'unknown')
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    sys.exit(main())
