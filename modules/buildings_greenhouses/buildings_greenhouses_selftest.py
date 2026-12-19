"""@module buildings_greenhouses.buildings_greenhouses_selftest - bld-4: OSE's greenhouses as their pages and workbook print them."""
import inspect
import json
import sys

from buildings import buildings_basis as B, buildings_seed as BS
from buildings.objects.building import _shared as W
from buildings_greenhouses import buildings_greenhouses_seed as S
from buildings_greenhouses.buildings_greenhouses_basis import GreenhouseModel, GreenhouseModule
from buildings_greenhouses.objects.greenhouse import _shared as GW

_res = []


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def main():
    from materialsScience.materials_basis import MaterialsScienceMaterial
    from tolerancing.tolerancing_basis import TolSizeTolerance
    import importlib
    from moduleService.door_reads import read_only_problems
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    cls = dict(Building=B.Building, GreenhouseModel=GreenhouseModel, GreenhouseModule=GreenhouseModule,
               BuildingOrder=B.BuildingOrder, BuildingOrderLine=B.BuildingOrderLine, BuildingProduct=B.BuildingProduct,
               MaterialsScienceMaterial=MaterialsScienceMaterial, TolSizeTolerance=TolSizeTolerance,
               AnalysisDefinition=AnalysisDefinition, SolutionDefinition=SolutionDefinition)
    check('1. every seeded row fits its class, has a unique name, and the pairs name the right classes', all(
        c is cls[n] and rows and len({r['name'] for r in rows}) == len(rows)
        and all(set(r) - {'_converge'} <= set(inspect.signature(c.__init__).parameters) for r in rows)
        for n, c, rows in S.BUILDINGS_GREENHOUSES_SEED_PAIRS) and len(S.BUILDINGS_GREENHOUSES_SEED_PAIRS) == 10)
    b = {r['name']: r for r in S.SEED_GREENHOUSE_BUILDINGS}
    check('1. three greenhouses, each of the kind "greenhouse" with a quoted status and a page revision',
          set(b) == {S.G1, S.G2, S.LP} and all(r['building_kind'] == 'greenhouse' in W.BUILDING_KINDS
                                               and r['status_quote'] and 'revision' in r['source'] for r in b.values()))
    check('1. the two builds carry the year their page gives; the concept carries no build and no place',
          (b[S.G1]['build_began'], b[S.G2]['build_began'], b[S.LP]['build_began'], b[S.LP]['place']) == ('2015', '2016', '', '')
          and '2015' in b[S.G1]['status_quote'] and '2016' in b[S.G2]['status_quote'] and 'concept' in b[S.LP]['status_quote']
          and b[S.G2]['place'] == '')
    m = {r['building_ref']: r for r in S.SEED_GREENHOUSE_MODELS}
    check('2. front walls: 7 ft is 2133.6 mm and 8 ft is 2438.4 mm, each number in its quote',
          (m[S.G1]['height_low_mm'], m[S.G1]['height_high_mm'], m[S.G2]['height_low_mm']) == (2133.6, 2133.6, 2438.4)
          and "7' tall front" in m[S.G1]['height_quote'] and "full 8' front walls" in m[S.G2]['height_quote']
          and all(r['height_kind'] in GW.HEIGHT_KINDS for r in m.values()))
    check('2. frame spacing: 4 ft centres (1219.2 mm) in 2015, 2 ft (609.6 mm) in 2016, from one quoted sentence',
          (m[S.G1]['frame_spacing_mm'], m[S.G2]['frame_spacing_mm']) == (1219.2, 609.6)
          and "from 4' centers to 2' centers" in m[S.G1]['frame_spacing_quote'] == m[S.G2]['frame_spacing_quote'])
    check('2. LongPond: "1-2 m" is kept as a range, 1000 to 2000 mm, and nothing else is claimed for it',
          (m[S.LP]['height_low_mm'], m[S.LP]['height_high_mm'], m[S.LP]['height_kind']) == (1000.0, 2000.0, 'whole-installation')
          and '(1-2 m)' in m[S.LP]['height_quote'] and 'frame_spacing_stated' not in m[S.LP] and 'glazing_stated' not in m[S.LP])
    check('2. what is not stated is not given: no length or area field exists; greenhouse 2 has no glazing or licence',
          not [f for f in inspect.signature(GreenhouseModel.__init__).parameters if 'length' in f or 'area' in f]
          and 'glazing_stated' not in m[S.G2] and 'licence_quote' not in m[S.G2]
          and 'no length is stored' in m[S.G1]['notes'])
    o, L = S.SEED_GREENHOUSE_ORDERS[0], S.SEED_GREENHOUSE_ORDER_LINES
    by = {l['name'].split(':order:bom:')[1]: l for l in L}
    check('3. the workbook: 60 lines used, 5 left out for two counted reasons, source and sha1 kept, one building named',
          o['lines_used'] == 60 == len(L) and json.loads(o['lines_skipped_json']) == {
              'count not a plain number': 3, 'no count printed': 2} and len(o['source_sha1']) == 40
          and 'docs.google.com' in o['source'] and 'revision 168537' in o['linked_from']
          and json.loads(o['building_refs_json']) == [S.G1] and o['materials_total_printed'] == '')
    check('3. by hand: delivery row 4 is 25 of 2" x 8" x 16\' at 14 and 350, under Treated Lumber, used in the roof',
          (by['delivery:r004']['quantity'], by['delivery:r004']['item'], by['delivery:r004']['section_printed'],
           by['delivery:r004']['price_printed'], by['delivery:r004']['total_printed'], by['delivery:r004']['purpose'])
          == (25.0, '2" x 8" x 16\'', 'Menards - Delivery / Treated Lumber', '14', '350', 'Roof (2x13)'))
    check('3. by hand: the block added later keeps its header; the weatherstrip count 624 is said to be feet',
          by['delivery:r036']['section_printed'] == 'Menards - Delivery / ADDED Nov 2 / Trated Lumber'
          and by['delivery:r036']['quantity'] == 2.0 and by['online:r004']['quantity'] == 624.0
          and 'need 624 ft' in o['unit_note'] and {l['quantity_unit'] for l in L} == {'as printed'})
    systems = {s['name'] for s in BS.SEED_BUILDING_SYSTEMS}
    check('3. every system named exists; a mixed section names none; rebar for the fish ponds is a growing system',
          {l['system_ref'] for l in L} - {''} <= systems and by['delivery:r026']['system_ref'] == 'bsys-growing-systems'
          and 'Fish Ponds' in by['delivery:r026']['purpose'] and by['delivery:r044']['system_ref'] == ''
          and by['online:r003']['system_ref'] == '')
    check('3. no link, address or phone number is in any stored text',
          not [r for rows in (L, S.SEED_GREENHOUSE_MODULES, S.SEED_GREENHOUSE_ORDERS) for r in rows
               for k, v in r.items() if isinstance(v, str) and k not in ('source', 'linked_from') and ('http' in v or '@' in v)])
    P = {p['name']: p for p in S.SEED_GREENHOUSE_PRODUCTS}
    linked = [l for l in L if l['product_ref']]
    check('4. 20 lumber lines name a softwood cross-section whose nominal size is in their item text; furring strips, '
          '"Select Lumber" and plywood are not linked',
          len(linked) == 20 and all(l['product_ref'] in P and l['item'].replace('" x ', 'x').startswith(
              l['product_ref'].rsplit(':', 1)[1]) for l in linked)
          and not [l for l in linked if 'furring' in l['item'] or 'plywood' in l['item'] or 'Select' in l['section_printed']])
    T = dict(S.BUILDINGS_GREENHOUSES_SEED_PAIRS[-1][2] and [(t['name'], t) for t in S.BUILDINGS_GREENHOUSES_SEED_PAIRS[-1][2]])
    check('4. the five sections carry the standard\'s least sizes: a 2x8 is at least 38.1 by 184.2 mm, with no greatest size',
          set(P) == {'lumber:softwood:' + s for s in ('2x4', '2x6', '2x8', '2x12', '1x4')}
          and (P['lumber:softwood:2x8']['actual_thickness_mm'], P['lumber:softwood:2x8']['actual_width_mm']) == (38.1, 184.2)
          and all(t['limit'] == 'min' and t['lower_dev_um'] == '0' and t['upper_dev_um'] == '' for t in T.values())
          and len(T) == 10 and all(p['material_ref'] == S.SEED_GREENHOUSE_MATERIALS[0]['name'] and not p['material_stated']
                                   for p in P.values()))
    mod = {r['name'].rsplit(':', 1)[1]: r for r in S.SEED_GREENHOUSE_MODULES}
    check('5. eight module kinds; the count is the number in the sheet name: 13 roofs, 10 vent walls, 9 fixed walls, '
          '3 doors, 3 triangles, 3 plywood walls, 2 glass windows; the coop states none',
          {k: (r['count'], r['count_stated']) for k, r in mod.items()} == {
              'roof': (13, True), 'wall-with-vent': (10, True), 'glazed-wall': (9, True), 'door': (3, True),
              'triangle': (3, True), 'plywood-wall': (3, True), 'glass-window': (2, True), 'chicken-coop': (0, False)}
          and all(('(%d)' % r['count'] in r['module_printed']) == r['count_stated'] for r in mod.values()))
    g = {k: json.loads(r['glazing_json']) for k, r in mod.items()}
    check('5. glazing panels in mm: the roof\'s 48"x168" is 1219.2 by 4267.2; a size that is not two numbers has none',
          (g['roof'][0]['size_printed'], g['roof'][0]['width_mm'], g['roof'][0]['length_mm']) == ('48"x168"', 1219.2, 4267.2)
          and (g['door'][0]['width_mm'], g['door'][0]['length_mm']) == (850.9, 1943.1)
          and g['triangle'][0]['width_mm'] is None and g['plywood-wall'] == [] and g['chicken-coop'] == [])
    check('5. where the sheets disagree both are kept and the row says so: roof panel 192 against 168; 3 doors against 4',
          '192' in mod['roof']['parts_json'] and '168' in mod['roof']['glazing_json'] and 'disagree' in mod['roof']['notes']
          and mod['door']['count'] == 3 and g['door'][0]['modules'] == '4' and '4 modules' in mod['door']['notes']
          and mod['glazed-wall']['glazing_note'] == '(6 are 8 mm, and 3 are 6 mm)')
    check('5. the roof sheet prints a species and grade ("SYP #1"); it is kept as printed and no strength is claimed',
          'SYP #1' in mod['roof']['parts_json'] and 'SYP' in mod['roof']['notes']
          and all(not p['material_stated'] for p in P.values()))
    from buildings.custom import codes as C
    from buildings_greenhouses.custom import roof_check as R
    cv = C.code_value_rows()
    g1 = R.roof_rafters(cv, m[S.G1], mod['roof'])
    check('6. greenhouse 1 roof: its longest named lumber is a 16 ft 2x8 "SYP #1", read as Southern pine #1; at the '
          'stated 4 ft centres (1219.2 mm) the rafter tables do not cover it, since they stop at 24 in: "not covered", '
          'neither a pass nor a failure, in all four cases',
          (g1['rafter']['size'], g1['rafter']['length_mm'], g1['rafter']['species_group'], g1['rafter']['grade'])
          == ('2x8', 4876.8, 'Southern pine', '#1') and g1['verdict'] == 'not-covered' and len(g1['checks']) == 4
          and all(c['verdict'] == 'not-covered' and c['widest_listed_mm'] == 609.6 for c in g1['checks'])
          and "4' centers" in g1['spacing_quote'], g1)
    at24 = {(c['use'], c['dead_load_psf']): c for c in R.roof_rafters(cv, dict(m[S.G1], frame_spacing_mm=609.6), mod['roof'])['checks']}
    check('6. the same rafter at the 2 ft centres OSE moved to in 2016 is in the table: 17-9 allowed at dead load '
          '10 psf (16 ft meets it), 15-4 at 20 psf (a 16 ft bought length is then unknown)',
          (at24[('rafter-ceiling-not-attached', 10)]['verdict'], at24[('rafter-ceiling-not-attached', 10)]['allowed_printed']) == ('meets', '17-9')
          and (at24[('rafter-ceiling-not-attached', 20)]['verdict'], at24[('rafter-ceiling-not-attached', 20)]['allowed_printed']) == ('unknown', '15-4')
          and at24[('rafter-ceiling-attached', 10)]['allowed_printed'] == '16-6')
    sn = {(c['ground_snow_load_psf'], c['use'].endswith('ceiling-attached'), c['dead_load_psf']): c
          for c in R.roof_rafters(cv, dict(m[S.G1], frame_spacing_mm=609.6), mod['roof'])['snow_checks']}
    check('6. under snow the same rafter at 2 ft centres is allowed less: 14-9 at 30 psf of ground snow, 12-0 at 50, '
          '10-5 at 70 (dead load 10 psf, ceiling not attached). A 16 ft bought length is longer than each, so each is '
          'unknown: the design span is what is missing. At 4 ft centres all twelve snow cases are "not covered"',
          len(sn) == 12 and [sn[(n, False, 10)]['allowed_printed'] for n in (30, 50, 70)] == ['14-9', '12-0', '10-5']
          and all(c['verdict'] == 'unknown' for c in sn.values())
          and len(g1['snow_checks']) == 12 and all(c['verdict'] == 'not-covered' for c in g1['snow_checks']))
    g2, lp = R.roof_rafters(cv, m[S.G2], None), R.roof_rafters(cv, m[S.LP], None)
    check('6. nothing is assumed: greenhouse 2 has a spacing and no named rafter, LongPond has no spacing; both are '
          'unknown and say what is missing; every answer lists the snow load, dead load, ceiling and design span as missing',
          g2['verdict'] == lp['verdict'] == 'unknown' and 'rafter size' in g2['missing'][0] and lp['missing'][0] == 'the frame spacing'
          and all(len([x for x in r['missing'] if 'snow' in x or 'dead load' in x or 'ceiling' in x or 'design span' in x]) == 4
                  for r in (g1, g2, lp)))
    class _Mgr:                                             # the rows as a manager would hold them
        objectTables = dict(GreenhouseModel=S.SEED_GREENHOUSE_MODELS, GreenhouseModule=S.SEED_GREENHOUSE_MODULES,
                            BuildingCodeValue=cv)
    one, every = R.greenhouse_roof(_Mgr, S.G1), R.greenhouse_roof(_Mgr)
    an, so = S.SEED_GREENHOUSE_ANALYSES[0], S.SEED_GREENHOUSE_SOLUTIONS[0]
    mod_, fn_ = an['callable_ref'].split(':')
    check('6. served: the analysis bld-greenhouse-roof-rafters points at a read-only function that exists, and its '
          'solution calls it; asked for greenhouse 1 it gives the same answer as the function, asked for none it '
          'gives all three, asked for a building that is not held it says so; with no code rows it is unknown',
          getattr(importlib.import_module(mod_), fn_) is R.greenhouse_roof and not read_only_problems([an])
          and so['name'] == 'bld-greenhouse-run-roof-rafters' and S.ROOF_ANALYSIS in so['definition']
          and one == dict(g1, ok=True) and [x['building'] for x in every['greenhouses']] == sorted([S.G1, S.G2, S.LP])
          and [x['verdict'] for x in every['greenhouses']] == ['not-covered', 'unknown', 'unknown']
          and R.greenhouse_roof(_Mgr, 'nope')['ok'] is False
          and R.greenhouse_roof(type('E', (), dict(objectTables=dict(GreenhouseModel=S.SEED_GREENHOUSE_MODELS))))['verdict'] == 'unknown')
    from buildings.custom import materials as M
    from buildings_homes import buildings_homes_seed as H

    def named(rows):
        return {r['name']: r for r in rows}
    hp, gp = named(H.SEED_HOME_PRODUCTS), named(S.SEED_GREENHOUSE_PRODUCTS)
    ht, gt = (named([r for p in ps for r in M.size_tolerance_rows(p)])
              for ps in (H.SEED_HOME_PRODUCTS, S.SEED_GREENHOUSE_PRODUCTS))
    check('7. rows that homes and greenhouses both seed are the same row: seeding is add-only, so the first module to '
          'seed wins, and either module must work alone (4 lumber products, 8 size tolerances)',
          len(set(hp) & set(gp)) == 4 and len(set(ht) & set(gt)) == 8
          and all(hp[n] == gp[n] for n in set(hp) & set(gp)) and all(ht[n] == gt[n] for n in set(ht) & set(gt)),
          [n for n in set(ht) & set(gt) if ht[n] != gt[n]] + [n for n in set(hp) & set(gp) if hp[n] != gp[n]])
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    sys.exit(main())
