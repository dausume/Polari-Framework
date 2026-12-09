"""
@module engineered_items.engineered_items_selftest
Arc eit: the item builder over hand-made fixture rows (hand-checked tree and coverage), then over the real seed rows
of motors / mech / supplychain when those modules are present (integration; skipped and said when not).
"""
import copy
import json
import types

from engineered_items.custom.item_view import build_items, facet, item_tree, path_value, plan_items
from engineered_items.engineered_items_seed import (SEED_EIT_ALIASES, SEED_EIT_DISCIPLINES,
                                                    SEED_EIT_FACET_TEMPLATES, SEED_EIT_LINK_RULES)

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def _ns(rows):
    return {r['name']: types.SimpleNamespace(**copy.deepcopy(r)) for r in rows}


def _mgr(extra):
    m = types.SimpleNamespace(objectTables={
        'EngineeredItemDiscipline': _ns(SEED_EIT_DISCIPLINES),
        'EngineeredItemFacetTemplate': _ns(SEED_EIT_FACET_TEMPLATES),
        'EngineeredItemLinkRule': _ns(SEED_EIT_LINK_RULES), 'EngineeredItemAlias': _ns(SEED_EIT_ALIASES),
        'EngineeredItem': {}, 'EngineeredItemFacet': {}},
        idList=[])
    for k, rows in extra.items():
        m.objectTables[k] = _ns(rows)
    m.objectTypingDict = {k: object() for k in m.objectTables}
    return m


FIXTURE = {
    'MotorCatalogEntry': [dict(name='cat:acme:s17', display_name='ACME S17', company='ACME', model='S17',
                               motor_kind='hybrid-stepper', mount_frame='NEMA17'),
                          dict(name='cat:acme:r39', display_name='ACME R39', company='ACME', model='R39',
                               motor_kind='hybrid-stepper', mount_frame='ROUND39'),
                          dict(name='cat:acme:bldc', display_name='ACME BLDC', motor_kind='bldc', mount_frame='')],
    'PartArchetypeDefinition': [dict(name='at-stepper-motor')],
    'MechPartVariant': [
        dict(name='motor-frame-nema-17', family_ref='motor-frame-nema', axis_values_json='{"series": "NEMA17"}',
             dims_json='{}'),
        dict(name='motor-body-stepper-acme-s17', family_ref='motor-body-stepper', axis_values_json='{}',
             dims_json='{"motor_ref": "cat:acme:s17"}')],
    'MechAssembly': [dict(name='mma-nema17', parameters_json='{"motor": "cat:acme:s17"}')],
    'PriceCitation': [dict(name='price:a', item_ref='cat:acme:s17', is_estimate=False),
                      dict(name='price:b', item_ref='cat:acme:s17', is_estimate=True),
                      dict(name='price:c', item_ref='cat:acme:r39', is_estimate=False)],
}


def main():
    check('23 disciplines (techtree added, tta-1) as a tree (board, pcb, circuit, schematic, breadboard under electronic), each with its '
          'facet class prefix', len(SEED_EIT_DISCIPLINES) == 23 and
          {d['name'] for d in SEED_EIT_DISCIPLINES if d['parent'] == 'electronic'} ==
          {'board', 'pcb', 'circuit', 'schematic', 'breadboard'})
    check('path_value reads fields and JSON keys', path_value(types.SimpleNamespace(
        dims_json='{"motor_ref": "x"}'), 'dims_json.motor_ref') == 'x')
    m = _mgr(FIXTURE)
    items, facets = plan_items(m)
    names = sorted(i['name'] for i in items)
    check('one item per catalogued HYBRID STEPPER (the BLDC row is not matched by the root rule)',
          names == ['item:cat:acme:r39', 'item:cat:acme:s17'], names)
    out = build_items(m)
    t = item_tree(m, 'item:cat:acme:s17')
    f = t['facets']
    check('S17 tree: casing -> motor-frame-nema-17, body -> its body variant, model -> at-stepper-motor, used-in '
          '-> mma-nema17', (f['mechanical']['casing'][0]['target_ref'], f['mechanical']['body'][0]['target_ref'],
                            f['behaviour']['model'][0]['target_ref'], f['assembly']['used-in'][0]['target_ref'])
          == ('motor-frame-nema-17', 'motor-body-stepper-acme-s17', 'at-stepper-motor', 'mma-nema17'))
    check('two prices -> two numbered leaves under supply/price; the estimate one is partial',
          sorted((x['target_ref'], x['state']) for x in f['supply']['price']) ==
          [('price:a', 'defined'), ('price:b', 'partial')])
    check('template leaves no rule fills stay MISSING (driver, thermal-model, connector, field-model)',
          all(f[d][a][0]['state'] == 'missing' for d, a in (('electrical', 'driver'), ('thermal', 'thermal-model'),
                                                             ('electronic', 'connector'),
                                                             ('multiphysics', 'field-model'))))
    cov = t['coverage']
    check('coverage hand count: mechanical 2 defined; supply 1 partial; electrical 1 defined + 1 missing',
          (cov['mechanical']['defined'], cov['supply']['partial'], cov['electrical']['defined'],
           cov['electrical']['missing']) == (2, 1, 1, 1), cov)
    r39 = item_tree(m, 'item:cat:acme:r39')['facets']
    check('a ROUND casing finds no NEMA frame: casing missing, not guessed; no body, no assembly',
          r39['mechanical']['casing'][0]['state'] == 'missing' and r39['mechanical']['body'][0]['state'] == 'missing')
    check('facet() reads a leaf\'s row back', [x.name for x in facet(m, 'item:cat:acme:s17', 'mechanical', 'casing')]
          == ['motor-frame-nema-17'])
    again = build_items(m)
    check('rebuilding is idempotent (no new rows, same names)', again['written']['EngineeredItem']['created'] == 0
          and again['written']['EngineeredItemFacet']['created'] == 0, again['written'])
    del m.objectTables['MechAssembly']['mma-nema17']
    check('a target that stops resolving reads missing with its name kept',
          item_tree(m, 'item:cat:acme:s17')['facets']['assembly']['used-in'][0] ==
          {'target_class': 'MechAssembly', 'target_ref': 'mma-nema17', 'state': 'missing', 'resolves': False})
    # boards (eit-2): list membership, list_key, comma lists, aliases (with scope) - hand-made rows
    bm = _mgr({'BoardDefinition': [dict(name='arduino-uno-r3', title='Arduino UNO R3'), dict(name='esp32-c3')],
               'ChipLadderEntry': [dict(name='atmega328p', boards_json='[{"board": "arduino-uno-r3"}]'),
                                   dict(name='esp32c3', boards_json='[{"board": "esp32-c3-devkitm-1"}]')],
               'HardwareSystem': [dict(name='uno-class-led', boards='arduino-zero, arduino-uno-r3')],
               'KitPart': [dict(name='arduino-starter-kit:arduino-uno'), dict(name='arduino-starter-kit:tmp36')],
               'PriceCitation': [dict(name='p-uno', item_ref='arduino-starter-kit:arduino-uno', is_estimate=False)]})
    br = build_items(bm)
    ut, ct = item_tree(bm, 'item:arduino-uno-r3')['facets'], item_tree(bm, 'item:esp32-c3')['facets']
    check('boards: 2 items, UNO named by its title', br['items'] == 2 and
          {x.name: x.display_name for x in bm.objectTables['EngineeredItem'].values()}.get('item:arduino-uno-r3')
          == 'Arduino UNO R3')
    check('in-list + list_key: UNO -> chip atmega328p; ESP32-C3 -> esp32c3 through the devkit alias',
          ut['electronic']['chip'][0]['target_ref'] == 'atmega328p'
          and ct['electronic']['chip'][0]['target_ref'] == 'esp32c3')
    check('comma list: HardwareSystem "arduino-zero, arduino-uno-r3" -> UNO only (an optional leaf nothing fills '
          'is left out, not missing)',
          ut['electronic']['system'][0]['target_ref'] == 'uno-class-led' and 'system' not in ct['electronic'])
    check('alias: KitPart arduino-starter-kit:arduino-uno -> UNO; tmp36 nowhere',
          [x['target_ref'] for x in ut['supply']['kit-part']] == ['arduino-starter-kit:arduino-uno'])
    check('alias scope: the KitPart-only alias does NOT match a PriceCitation item_ref',
          ut['supply']['price'][0]['state'] == 'missing')
    check('board template leaves no rule fills stay missing (mechanical body)',
          ut['mechanical']['body'][0]['state'] == 'missing')
    # materials (eit-2): the core's own aliases_json, two-hop via_rule, one leaf per row when two rules find it
    mm = _mgr({'MaterialsScienceMaterial': [dict(name='ferrite-x', aliases_json='["opt-ferrite-x"]'),
                                            dict(name='pla', aliases_json='["pla"]')],
               'MaterialSection': [dict(name='ferrite-x#physical', material_name='ferrite-x')],
               'MagneticMaterialOption': [dict(name='opt-ferrite-x', msci_material_ref='ferrite-x',
                                               item_ref='ferrite-x-powder', powder_ref='ferrite-x-def')],
               'MagneticPowderDefinition': [dict(name='ferrite-x-def', item_ref='ferrite-x-powder')],
               'ManufacturingLimit': [dict(name='p1:material:material=pla', key='material', text_value='pla'),
                                      dict(name='p1:nozzle', key='nozzle', text_value='pla')],
               'PriceCitation': [dict(name='px', item_ref='ferrite-x-powder', is_estimate=False),
                                 dict(name='pf', item_ref='filament-pla', is_estimate=False)]})
    build_items(mm, root_class='MaterialsScienceMaterial')
    ft, pt = item_tree(mm, 'item:material:ferrite-x')['facets'], item_tree(mm, 'item:material:pla')['facets']
    check('root aliases: opt-ferrite-x found by the core\'s aliases_json AND by msci_material_ref -> ONE leaf',
          [x['target_ref'] for x in ft['magnetic']['option']] == ['opt-ferrite-x'])
    check('via_rule: material -> option.powder_ref -> powder; option.item_ref -> price px (two hops)',
          ft['magnetic']['powder'][0]['target_ref'] == 'ferrite-x-def'
          and [x['target_ref'] for x in ft['supply']['price']] == ['px'])
    check('filtered list join: PLA machine limit only where key=material; filament-pla NOT guessed as PLA\'s price',
          [x['target_ref'] for x in pt['manufacturing']['machine-limit']] == ['p1:material:material=pla']
          and pt['supply']['price'][0]['state'] == 'missing' and pt['material']['sections'][0]['state'] == 'missing')
    stale = types.SimpleNamespace(name='item:arduino-uno-r3/old/leaf', item_ref='item:arduino-uno-r3')
    other = types.SimpleNamespace(name='item:zzz/old/leaf', item_ref='item:zzz')
    bm.objectTables['EngineeredItemFacet'].update({'stale': stale, 'other': other})
    w = build_items(bm, root_class='BoardDefinition')['written']['EngineeredItemFacet']
    check('rebuild prunes a rebuilt item\'s stale facet, leaves other items\' facets alone',
          w['pruned'] == 1 and 'stale' not in bm.objectTables['EngineeredItemFacet']
          and 'other' in bm.objectTables['EngineeredItemFacet'])
    # feedstocks (orl-feed): child items of their material; prices and uses reach the material THROUGH them
    fm = _mgr({'MaterialsScienceMaterial': [dict(name='pla', aliases_json='["pla"]'),
                                            dict(name='copper', aliases_json='[]')],
               'MaterialFeedstock': [dict(name='pla@filament', material_name='pla',
                                          aliases_json='["filament-pla", "pla-filament"]'),
                                     dict(name='copper@magnet-wire', material_name='copper',
                                          aliases_json='["magnet-wire-copper", "opt-copper-magnet-wire"]')],
               'PriceCitation': [dict(name='prusament', item_ref='filament-pla', is_estimate=False),
                                 dict(name='wire-30awg', item_ref='magnet-wire-copper', is_estimate=False)],
               'MasterFeedstockDefinition': [dict(name='pla-filament', material_ref='pla')],
               'MotorPartDefinition': [dict(name='m1-coils', material_ref='opt-copper-magnet-wire')]})
    build_items(fm, root_class='MaterialsScienceMaterial')
    build_items(fm, root_class='MaterialFeedstock')
    it = {x.name: x for x in fm.objectTables['EngineeredItem'].values()}
    ft = item_tree(fm, 'item:feedstock:pla@filament')['facets']
    pt, ct = item_tree(fm, 'item:material:pla')['facets'], item_tree(fm, 'item:material:copper')['facets']
    check('feedstock item: parent = its material item, level feedstock; price + casting row found by its aliases',
          it['item:feedstock:pla@filament'].parent == 'item:material:pla'
          and it['item:feedstock:pla@filament'].level == 'feedstock'
          and ft['supply']['price'][0]['target_ref'] == 'prusament'
          and ft['casting']['feedstock'][0]['target_ref'] == 'pla-filament')
    check('material through its feedstock: PLA now priced (prusament); copper reaches the M1 coils motor part',
          [x['target_ref'] for x in pt['supply']['price']] == ['prusament']
          and ct['multiphysics']['motor-part'][0]['target_ref'] == 'm1-coils'
          and [x['target_ref'] for x in ct['material']['feedstocks']] == ['copper@magnet-wire'])
    # printers / parts: class-qualified refs, list-valued filters, via a list-valued field
    pm = _mgr({'PrinterDefinition': [dict(name='v24', hardware_app='app-v')],
               'ManufacturingCapability': [dict(name='v24-fdm', tool_ref='voron.PrinterDefinition:v24'),
                                           dict(name='v24x-fdm', tool_ref='voron.PrinterDefinition:v24x'),
                                           dict(name='other', tool_ref='')],
               'ManufacturingLimit': [dict(name='v24-fdm:build_x', capability_ref='v24-fdm', key='build_x')],
               'HardwareAppDefinition': [dict(name='app-v')],
               'MechPartVariant': [dict(name='nut-m3', family_ref='iso4032'), dict(name='bin-1', family_ref='gridfinity-bin')],
               'MechPartFamily': [dict(name='iso4032', material_default_ids_json='["steel_8"]', archetype_ref='',
                                       dimension_source_ref='')],
               'MaterialsScienceMaterial': [dict(name='carbon-steel', aliases_json='["steel_8"]')]})
    build_items(pm, root_class='PrinterDefinition')
    build_items(pm, root_class='MechPartVariant')
    vt = item_tree(pm, 'item:printer:v24')['facets']
    names = {x.name for x in pm.objectTables['EngineeredItem'].values()}
    check('qualified ref: v24 -> capability v24-fdm only (not v24x); limits via the capability; its app',
          [x['target_ref'] for x in vt['manufacturing']['capability']] == ['v24-fdm']
          and vt['manufacturing']['limits'][0]['target_ref'] == 'v24-fdm:build_x'
          and vt['firmware']['app'][0]['target_ref'] == 'app-v')
    check('list filter: bought family nut-m3 is an item, printed gridfinity bin-1 is not; family material id '
          'steel_8 -> core carbon-steel through its aliases',
          'item:part:nut-m3' in names and 'item:part:bin-1' not in names
          and item_tree(pm, 'item:part:nut-m3')['facets']['material']['default'][0]['target_ref'] == 'carbon-steel')
    # tta-1: the tech-tree facet - a RealArtifact naming the design class-qualified, the node through the assignment
    tm = _mgr({'MotorDesignDefinition': [dict(name='m0x'), dict(name='m0xy')],
               'RealArtifact': [dict(name='art-m0x', hardware_design_ref='motors.MotorDesignDefinition:m0x',
                                     proven=False, evidence_json='[{"kind": "accountability", "ap_reached": "unassessed"}]'),
                                dict(name='art-m0xy', hardware_design_ref='motors.MotorDesignDefinition:m0xyz')],
               'TechSegmentAssignment': [dict(name='electric-motors/m0:real:art-m0x', ref_name='art-m0x',
                                              segment_kind='real'),
                                         dict(name='manufacturing-devices/clock:real:art-m0x', ref_name='art-m0x',
                                              segment_kind='real'),
                                         dict(name='x:real:other', ref_name='other', segment_kind='real')]})
    build_items(tm, root_class='MotorDesignDefinition')
    tt = item_tree(tm, 'item:design:m0x')['facets'].get('techtree', {})
    t2 = item_tree(tm, 'item:design:m0xy')['facets'].get('techtree', {})
    check('techtree facet: m0x -> its artifact (qualified, not m0xyz) and BOTH nodes it fills; m0xy has none',
          [x['target_ref'] for x in tt.get('real-artifact', [])] == ['art-m0x']
          and sorted(x['target_ref'] for x in tt.get('node', [])) == ['electric-motors/m0:real:art-m0x',
                                                                     'manufacturing-devices/clock:real:art-m0x']
          and not t2, (tt, t2))
    # integration over the real seeds (other modules' rows), when present
    try:
        import motors.motor_catalog_data as mc
        from mech.mech_catalog_seed import SEED_PART_VARIANTS
        from mech.mech_motor_assembly_seed import motor_assembly_rows
        from mech.mech_motor_price_seed import motor_price_rows
    except ImportError as e:
        print('SKIP: integration (motors / mech not importable: %s)' % e)
    else:
        real = _mgr({'MotorCatalogEntry': mc.CATALOG, 'PartArchetypeDefinition': [dict(name='at-stepper-motor')],
                     'MechPartVariant': SEED_PART_VARIANTS, 'MechAssembly': motor_assembly_rows()[0],
                     'PriceCitation': motor_price_rows()[1]})
        res = build_items(real, root_class='MotorCatalogEntry')
        ldo = item_tree(real, 'item:cat:ldo-motors:ldo-42sth48-2504ac')
        lf = ldo['facets']
        check('real seeds: 38 stepper items', res['items'] == 38, res['items'])
        check('LDO 42STH48: casing NEMA 17 frame, its body, mma-nema17, its price partial (NZD inferred)',
              (lf['mechanical']['casing'][0]['target_ref'], lf['mechanical']['body'][0]['target_ref'],
               lf['assembly']['used-in'][0]['target_ref'], lf['supply']['price'][0]['state']) ==
              ('motor-frame-nema-17', 'motor-body-stepper-ldo-motors-ldo-42sth48-2504ac', 'mma-nema17', 'partial'))
        c = res['coverage']
        nbody = sum(1 for v in c.values() if v['mechanical']['defined'] == 2)
        check('real seeds: %d of 38 have both casing and body; the MOONS round motor has no NEMA casing' % nbody,
              nbody >= 30 and c['item:cat:moons:ms16hr4p4100']['mechanical']['missing'] >= 1)
        # bought catalogue parts over the real catalogue + sourcing seeds
        try:
            from mech.mech_catalog_seed import SEED_PART_FAMILIES, SEED_DIMENSION_SOURCES
            from supplychain.mech_parts_sourcing_seed import SEED_MECH_PART_CITATIONS as MP
        except ImportError as e:
            print('SKIP: part integration (%s)' % e)
        else:
            from engineered_items.engineered_items_seed import BOUGHT_FAMILIES
            pm = _mgr({'MechPartVariant': SEED_PART_VARIANTS, 'MechPartFamily': SEED_PART_FAMILIES,
                       'DimensionSource': SEED_DIMENSION_SOURCES, 'PriceCitation': MP})
            pr = build_items(pm, root_class='MechPartVariant')
            nb = sum(1 for v in SEED_PART_VARIANTS if v['family_ref'] in BOUGHT_FAMILIES)
            st = item_tree(pm, 'item:part:iso7380-1-M5x12')['facets']
            check('real catalogue: one item per bought variant (%d); M5x12 button head -> family iso7380-1, its '
                  'dimension source, the Aspen price' % nb,
                  pr['items'] == nb and st['mechanical']['family'][0]['target_ref'] == 'iso7380-1'
                  and st['mechanical']['dimension-source'][0]['state'] == 'defined'
                  and any('aspen' in x['target_ref'] for x in st['supply']['price']), st)
    try:
        from board import board_seed as bs
        from electrodevice.objects.layout._board_seeds import SEED_BOARD_MODELS
    except ImportError as e:
        print('SKIP: board integration (board / electrodevice not importable: %s)' % e)
    else:
        rows = {}
        for cname, _cls, rr in bs.BOARD_SEED_PAIRS:
            rows.setdefault(cname, []).extend(rr)
        rows['BoardModel'] = SEED_BOARD_MODELS
        bm = _mgr({k: v for k, v in rows.items() if k in (
            'BoardDefinition', 'ChipLadderEntry', 'Connector', 'Datasheet', 'HardwareSystem', 'ClockPeer',
            'BoardHardware', 'BoardComponent', 'BoardModel', 'FirmwareVariant', 'BoardSimCost', 'HardwareEnclosure',
            'KitPart')})
        br = build_items(bm)
        u = item_tree(bm, 'item:arduino-uno-r3')['facets']
        got = {(d, a): len(v) for d, asp in u.items() for a, v in asp.items() if v[0]['state'] != 'missing'}
        print('  UNO facets found:', json.dumps({'%s/%s' % k: n for k, n in sorted(got.items())}))
        check('real board seeds: one item per BoardDefinition (%d)' % br['items'],
              br['items'] == len(rows['BoardDefinition']))
        check('real UNO: chip atmega328p, 4+ connectors, 6 datasheets, uno-class-led, the 16U2 clock peer, '
              'U1+U2, layout model uno-r3, its enclosure rows, the kit part',
              u['electronic']['chip'][0]['target_ref'] == 'atmega328p' and got.get(('electronic', 'connector'), 0) >= 4
              and got.get(('electronic', 'datasheet')) == 6
              and u['electronic']['system'][0]['target_ref'] == 'uno-class-led'
              and u['electronic']['clock-peer'][0]['target_ref'] == 'uno-16u2-usbserial'
              and got.get(('board', 'components')) == 2
              and u['breadboard']['layout-model'][0]['target_ref'] == 'uno-r3'
              and got.get(('mechanical', 'enclosure')) == 3
              and u['supply']['kit-part'][0]['target_ref'] == 'arduino-starter-kit:arduino-uno', got)
        check('real UNO: no mech body and no price anywhere (survey gap, stays missing)',
              u['mechanical']['body'][0]['state'] == 'missing' and u['supply']['price'][0]['state'] == 'missing')
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
