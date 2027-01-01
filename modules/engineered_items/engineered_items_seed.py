"""
@module engineered_items.engineered_items_seed

Seed rows of the engineered_items module (arc eit, ENGINEERED_ITEM_PLAN; Dustin 2026-12-08 "put together the
engineered item"): the discipline tree (with the facet class prefixes of FACET_PREFIX_AUDIT), the facet template of
the first archetype (at-stepper-motor), the link rules that build stepper items from the rows other modules already
hold, and the two analyses (build items, read one item's tree). Items themselves are BUILT from live rows by
eit-build-items, never seeded.
"""
import json

from polariNoCode import graph_builder as gb

PROV = 'eit-1'


def _disc(name, display, prefix, parent='', modules=(), notes=''):
    return dict(name=name, display_name=display, parent=parent, class_prefix=prefix,
                modules_json=json.dumps(list(modules)), is_prior=True, provenance_id=PROV, notes=notes)


SEED_EIT_DISCIPLINES = [
    _disc('mechanical', 'Mechanical', 'Mech', modules=('mech', 'mechanical', 'gears', 'shelving')),
    _disc('electrical', 'Electrical (machine ratings, curves, drive)', 'Electrical', modules=('motors',)),
    _disc('electronic', 'Electronic', 'Electronic', modules=('electrodevice', 'board', 'pcb', 'hwnocode')),
    _disc('board', 'Board', 'Board', 'electronic', ('board',)),
    _disc('pcb', 'PCB (KiCad)', 'Pcb', 'electronic', ('pcb',)),
    _disc('circuit', 'Circuit (SPICE)', 'Circuit', 'electronic', ('electrodevice',)),
    _disc('schematic', 'Schematic component', 'Schematic', 'electronic', ('hwnocode',)),
    _disc('breadboard', 'Breadboard', 'Breadboard', 'electronic', ('electrodevice',)),
    _disc('firmware', 'Firmware', 'Firmware', modules=('board', 'firmwarefaults', 'cmod')),
    _disc('magnetic', 'Magnetic', 'Magnetic', modules=('magnetics', 'motors')),
    _disc('magnet-block', 'Magnet blocks', 'MagnetBlock', 'magnetic', ('magnetics',)),
    _disc('thermal', 'Thermal', 'Thermal', modules=('materials_science', 'board', 'pcb', 'casting')),
    _disc('multiphysics', 'Multiphysics / FEM', 'Multiphysics', modules=('materials_science',)),
    _disc('behaviour', 'Behaviour model (math rows)', '', modules=('composition', 'mech'),
          notes='the archetype + EquationDefinition rows; item-level, no class prefix (it is the bridge)'),
    _disc('assembly', 'Assembly', 'Assembly', modules=('mech', 'composition')),
    _disc('manufacturing', 'Manufacturing', 'Manufacturing', modules=('mech', 'casting', 'printing_suite')),
    _disc('casting', 'Casting', 'Casting', 'manufacturing', ('casting',)),
    _disc('printing', 'Printing', 'Print', 'manufacturing', ('printing_suite', 'kirimoto')),
    _disc('wax', 'Wax printing', 'Wax', 'manufacturing', ('waxprint', 'waxsupply')),
    _disc('material', 'Material', 'Material', modules=('materials_science',),
          notes='the material core; item-level for a material item'),
    _disc('supply', 'Supply / cost', 'Supply', modules=('supplychain',)),
    _disc('render', 'Render / visualization', 'Render', modules=('mech', 'meshassets')),
    _disc('techtree', 'Tech tree (accountability)', '', modules=('techtree',),
          notes='tta-1: the RealArtifact + the node(s) it fills; item-level, no class prefix (a bridge, like behaviour)'),
]


def _t(d, a, required=True):
    return {'discipline': d, 'aspect': a, 'required': required}


SEED_EIT_FACET_TEMPLATES = [
    dict(name='eit-template:at-stepper-motor', archetype_ref='at-stepper-motor', facets_json=json.dumps([
        _t('mechanical', 'casing'), _t('mechanical', 'body'),
        _t('electrical', 'motor-card'), _t('electrical', 'driver'),
        _t('behaviour', 'model'),
        _t('multiphysics', 'field-model'), _t('thermal', 'thermal-model'),
        _t('electronic', 'connector'),
        _t('assembly', 'used-in', False), _t('supply', 'price')]),
        is_prior=True, provenance_id=PROV,
        notes='what a bought stepper should have; driver / thermal / connector / field model have no rows yet'),
    dict(name='eit-template:at-board', archetype_ref='at-board', facets_json=json.dumps([
        _t('electronic', 'chip'), _t('electronic', 'connector'), _t('electronic', 'datasheet'),
        _t('electronic', 'system', False), _t('electronic', 'clock-peer', False),
        _t('board', 'hardware'), _t('board', 'components'),
        _t('breadboard', 'layout-model', False),
        _t('firmware', 'variants', False), _t('firmware', 'sim-cost', False),
        _t('mechanical', 'enclosure'), _t('mechanical', 'body'),
        _t('thermal', 'thermal-model'),
        _t('supply', 'kit-part', False), _t('supply', 'price')]),
        is_prior=True, provenance_id=PROV,
        notes='what a bought board should have (eit-2 boards, from the 2026-12-08 survey); mechanical body = a mech '
              'MechPartVariant with mounting holes - none exists for any board yet'),
    dict(name='eit-template:at-material', archetype_ref='at-material', facets_json=json.dumps([
        _t('material', 'sections'), _t('material', 'constituents', False),
        _t('mechanical', 'option', False), _t('magnetic', 'option', False), _t('magnetic', 'powder', False),
        _t('casting', 'feedstock', False), _t('casting', 'thermal-profile', False), _t('wax', 'feedstock', False),
        _t('assembly', 'component', False), _t('multiphysics', 'motor-part', False),
        _t('manufacturing', 'machine-limit', False), _t('material', 'feedstocks', False), _t('supply', 'price')]),
        is_prior=True, provenance_id=PROV,
        notes='a material item (eit-2 materials): the core\'s sections and a price are expected of every material; '
              'the discipline options appear only where a module uses the material'),
    dict(name='eit-template:at-bought-part', archetype_ref='at-bought-part', facets_json=json.dumps([
        _t('mechanical', 'family'), _t('mechanical', 'dimension-source'), _t('behaviour', 'model'),
        _t('material', 'default'), _t('assembly', 'used-in', False), _t('supply', 'price')]),
        is_prior=True, provenance_id=PROV,
        notes='a bought catalogue part (eit-2 catalogue): one per MechPartVariant of a BOUGHT family'),
    dict(name='eit-template:at-printer', archetype_ref='at-printer', facets_json=json.dumps([
        _t('manufacturing', 'capability'), _t('manufacturing', 'limits', False), _t('electronic', 'boards'),
        _t('firmware', 'app'), _t('printing', 'profile'), _t('printing', 'slicer', False),
        _t('electronic', 'camera', False), _t('supply', 'access', False), _t('assembly', 'frame'),
        _t('supply', 'price')]),
        is_prior=True, provenance_id=PROV, notes='a printer (eit-2 printers), rooted on voron PrinterDefinition'),
    dict(name='eit-template:at-designed-motor', archetype_ref='at-designed-motor', facets_json=json.dumps([
        _t('multiphysics', 'parts'), _t('multiphysics', 'verification'), _t('electrical', 'phase-binding'),
        _t('material', 'materials', False), _t('mechanical', 'gear-train', False),
        _t('mechanical', 'belt-drive', False), _t('supply', 'price')]),
        is_prior=True, provenance_id=PROV,
        notes='a motor designed here (M0 Lavet, M1 reluctance, M2 ferrite PM ...), rooted on MotorDesignDefinition'),
    dict(name='eit-template:at-feedstock', archetype_ref='at-feedstock', facets_json=json.dumps([
        _t('material', 'core'), _t('supply', 'price'), _t('supply', 'source', False),
        _t('casting', 'feedstock', False), _t('wax', 'feedstock', False), _t('magnetic', 'powder', False),
        _t('magnetic', 'option', False), _t('assembly', 'component', False),
        _t('multiphysics', 'motor-part', False)]),
        is_prior=True, provenance_id=PROV,
        notes='a material in one prepared form (orl-feed MaterialFeedstock): child item of its material'),
]


def _rule(name, kind, discipline, aspect, target_class, **kw):
    r = dict(name=name, kind=kind, applies_to_root_class=kw.pop('root', 'MotorCatalogEntry'), discipline=discipline,
             aspect=aspect, target_class=target_class, target_filter_json=json.dumps(kw.pop('filt', {})),
             target_path=kw.pop('target_path', 'name'), root_path=kw.pop('root_path', 'name'),
             root_transform=kw.pop('transform', ''), constant_ref=kw.pop('constant', ''),
             item_name_template=kw.pop('item_name', ''), archetype_template=kw.pop('archetype', ''),
             level=kw.pop('level', ''), state_rule=kw.pop('state', 'defined'), many=kw.pop('many', False),
             basis=kw.pop('basis', 'derived'), match=kw.pop('match', 'equals'), list_key=kw.pop('list_key', ''),
             use_aliases=kw.pop('aliases', False), root_alias_path=kw.pop('root_aliases', ''),
             via_rule=kw.pop('via', ''), parent_template=kw.pop('parent', ''), is_prior=True, provenance_id=PROV, notes=kw.pop('notes', ''))
    assert not kw, kw
    return r


SEED_EIT_LINK_RULES = [
    _rule('eit-rule:stepper:root', 'root', 'electrical', 'motor-card', 'MotorCatalogEntry',
          filt={'motor_kind': 'hybrid-stepper'}, item_name='item:{name}', archetype='at-stepper-motor', level='part',
          basis='cited', notes='every catalogued hybrid stepper is an item; its motor card is the electrical facet'),
    _rule('eit-rule:stepper:model', 'join', 'behaviour', 'model', 'PartArchetypeDefinition',
          constant='at-stepper-motor', notes='the math model rows (eq-mech-stepper-*)'),
    _rule('eit-rule:stepper:casing', 'join', 'mechanical', 'casing', 'MechPartVariant',
          filt={'family_ref': 'motor-frame-nema'}, target_path='axis_values_json.series', root_path='mount_frame',
          basis='cited', notes='MotorCatalogEntry.mount_frame -> the NEMA frame variant (a ROUND casing stays missing)'),
    _rule('eit-rule:stepper:body', 'join', 'mechanical', 'body', 'MechPartVariant',
          filt={'family_ref': 'motor-body-stepper'}, target_path='dims_json.motor_ref', basis='cited',
          notes='the per-motor body (its shaft and holes)'),
    _rule('eit-rule:stepper:used-in', 'join', 'assembly', 'used-in', 'MechAssembly',
          target_path='parameters_json.motor', many=True),
    _rule('eit-rule:stepper:price', 'join', 'supply', 'price', 'PriceCitation', target_path='item_ref',
          many=True, state='partial-if-estimate', basis='cited',
          notes='bom_cost item_ref convention; an is_estimate price makes the leaf partial'),
]

# eit-2 boards (survey 2026-12-08, ENGINEERED_ITEM_PLAN §7): every BoardDefinition is an item; the board module and
# electrodevice already point at it by name in these fields.
_B = 'BoardDefinition'
SEED_EIT_LINK_RULES += [
    _rule('eit-rule:board:root', 'root', 'board', 'definition', _B, root=_B, item_name='item:{name}',
          archetype='at-board', level='part', basis='cited',
          notes='every BoardDefinition is an item; the definition row is its board facet'),
    _rule('eit-rule:board:chip', 'join', 'electronic', 'chip', 'ChipLadderEntry', root=_B, target_path='boards_json',
          match='in-list', list_key='board', aliases=True, many=True, basis='cited',
          notes='the chip-ladder slot whose boards_json lists this board (or an alias of it)'),
    _rule('eit-rule:board:connector', 'join', 'electronic', 'connector', 'Connector', root=_B, target_path='board',
          many=True, basis='cited'),
    _rule('eit-rule:board:datasheet', 'join', 'electronic', 'datasheet', 'Datasheet', root=_B,
          target_path='for_board', many=True, basis='cited'),
    _rule('eit-rule:board:system', 'join', 'electronic', 'system', 'HardwareSystem', root=_B, target_path='boards',
          match='in-list', many=True, notes='HardwareSystem.boards is comma-separated'),
    _rule('eit-rule:board:clock-peer', 'join', 'electronic', 'clock-peer', 'ClockPeer', root=_B,
          target_path='boards', match='in-list', many=True, basis='cited'),
    _rule('eit-rule:board:hardware', 'join', 'board', 'hardware', 'BoardHardware', root=_B, target_path='board',
          basis='cited'),
    _rule('eit-rule:board:components', 'join', 'board', 'components', 'BoardComponent', root=_B, target_path='board',
          many=True, basis='cited', notes='U1 / U2 ... (later: each a child item, the physical tree)'),
    _rule('eit-rule:board:layout-model', 'join', 'breadboard', 'layout-model', 'BoardModel', root=_B,
          target_path='board_definition', many=True, basis='cited',
          notes='electrodevice BoardModel.board_definition (uno-r3, esp32-c3-devkitm-1)'),
    _rule('eit-rule:board:firmware-variants', 'join', 'firmware', 'variants', 'FirmwareVariant', root=_B,
          target_path='board_definition', many=True),
    _rule('eit-rule:board:sim-cost', 'join', 'firmware', 'sim-cost', 'BoardSimCost', root=_B, target_path='board',
          many=True, basis='measured'),
    _rule('eit-rule:board:enclosure', 'join', 'mechanical', 'enclosure', 'HardwareEnclosure', root=_B,
          target_path='board', many=True, basis='cited', notes='the E2 board and E1 package exposure map'),
    _rule('eit-rule:board:kit-part', 'join', 'supply', 'kit-part', 'KitPart', root=_B, aliases=True, many=True,
          basis='cited', notes='KitPart names are <kit>:<part>; matched through EngineeredItemAlias'),
    _rule('eit-rule:board:price', 'join', 'supply', 'price', 'PriceCitation', root=_B, target_path='item_ref',
          aliases=True, many=True, state='partial-if-estimate', basis='cited'),
    _rule('eit-rule:board:body', 'join', 'mechanical', 'body', 'MechPartVariant', root=_B, target_path='item_ref',
          aliases=True, notes='MechPartVariant.item_ref - empty on every catalogue variant today (survey)'),
]

# eit-2 materials: the core MaterialsScienceMaterial is the root (D-mat-1); its aliases_json already names the
# module option rows (al_6063, opt-sintered-hexaferrite ...), so name joins read those (root_aliases).
_M, _MA = 'MaterialsScienceMaterial', 'aliases_json'
_MOPT = ('eit-rule:material:mech-option,eit-rule:material:mech-option-ref,eit-rule:material:magnetic-option,'
         'eit-rule:material:magnetic-option-ref,eit-rule:material:magnetic-powder')
SEED_EIT_LINK_RULES += [
    _rule('eit-rule:material:root', 'root', 'material', 'core', _M, root=_M, item_name='item:material:{name}',
          archetype='at-material', level='material', basis='cited',
          notes='every core material is an item; the core row is its material facet'),
    _rule('eit-rule:material:sections', 'join', 'material', 'sections', 'MaterialSection', root=_M,
          target_path='material_name', many=True, basis='cited'),
    _rule('eit-rule:material:constituents', 'join', 'material', 'constituents', 'MaterialConstituent', root=_M,
          target_path='material_name', many=True, basis='cited'),
    _rule('eit-rule:material:mech-option', 'join', 'mechanical', 'option', 'MechMaterialOption', root=_M,
          root_aliases=_MA, many=True, basis='cited', notes='option name listed in the core aliases_json'),
    _rule('eit-rule:material:mech-option-ref', 'join', 'mechanical', 'option', 'MechMaterialOption', root=_M,
          target_path='msci_material_ref', many=True, basis='cited'),
    _rule('eit-rule:material:magnetic-option', 'join', 'magnetic', 'option', 'MagneticMaterialOption', root=_M,
          root_aliases=_MA, many=True, basis='cited'),
    _rule('eit-rule:material:magnetic-option-ref', 'join', 'magnetic', 'option', 'MagneticMaterialOption',
          root=_M, target_path='msci_material_ref', many=True, basis='cited'),
    _rule('eit-rule:material:magnetic-powder', 'join', 'magnetic', 'powder', 'MagneticPowderDefinition', root=_M,
          via='eit-rule:material:magnetic-option,eit-rule:material:magnetic-option-ref', root_path='powder_ref',
          many=True, basis='cited', notes='two hops: the material\'s magnetic option -> its powder_ref'),
    _rule('eit-rule:material:casting-feedstock', 'join', 'casting', 'feedstock', 'MasterFeedstockDefinition',
          root=_M, target_path='material_ref', root_aliases=_MA, many=True, basis='cited'),
    _rule('eit-rule:material:casting-thermal', 'join', 'casting', 'thermal-profile', 'CastingMaterialThermalProfile',
          root=_M, target_path='material_ref', root_aliases=_MA, many=True, basis='cited'),
    _rule('eit-rule:material:wax-feedstock', 'join', 'wax', 'feedstock', 'WaxFeedstockDefinition', root=_M,
          target_path='wax_material_ref', root_aliases=_MA, many=True, basis='cited'),
    _rule('eit-rule:material:component', 'join', 'assembly', 'component', 'PartComponentDefinition', root=_M,
          target_path='material_ref', root_aliases=_MA, many=True),
    _rule('eit-rule:material:motor-part', 'join', 'multiphysics', 'motor-part', 'MotorPartDefinition', root=_M,
          target_path='material_ref', root_aliases=_MA, many=True),
    _rule('eit-rule:material:machine-limit', 'join', 'manufacturing', 'machine-limit', 'ManufacturingLimit',
          root=_M, filt={'key': 'material'}, target_path='text_value', root_aliases=_MA, many=True, basis='cited',
          notes='machines whose cited material list names it (sovol-sv08-fdm:material:material=pla)'),
    _rule('eit-rule:material:price', 'join', 'supply', 'price', 'PriceCitation', root=_M, target_path='item_ref',
          root_aliases=_MA, many=True, state='partial-if-estimate', basis='cited'),
    _rule('eit-rule:material:price-via-option', 'join', 'supply', 'price', 'PriceCitation', root=_M,
          target_path='item_ref', via=_MOPT, root_path='item_ref', many=True, state='partial-if-estimate',
          basis='cited', notes='two hops: an option / powder row\'s item_ref (the supply name) -> its prices'),
]

# orl-feed: feedstocks (MaterialFeedstock) are items under their material; their aliases_json holds the names the
# modules use (supply item_ref, casting / magnetics rows), so joins read those (root_aliases)
_F, _FA = 'MaterialFeedstock', 'aliases_json'
SEED_EIT_LINK_RULES += [
    _rule('eit-rule:feedstock:root', 'root', 'material', 'feedstock', _F, root=_F, item_name='item:feedstock:{name}',
          parent='item:material:{material_name}', archetype='at-feedstock', level='feedstock', basis='cited',
          notes='every MaterialFeedstock is an item, child of its material item'),
    _rule('eit-rule:feedstock:core', 'join', 'material', 'core', _M, root=_F, root_path='material_name',
          basis='cited'),
    _rule('eit-rule:feedstock:price', 'join', 'supply', 'price', 'PriceCitation', root=_F, target_path='item_ref',
          root_aliases=_FA, many=True, state='partial-if-estimate', basis='cited'),
    _rule('eit-rule:feedstock:source', 'join', 'supply', 'source', 'SupplySourceProfile', root=_F,
          target_path='supplies_json', match='in-list', root_aliases=_FA, many=True, basis='cited'),
    _rule('eit-rule:feedstock:casting', 'join', 'casting', 'feedstock', 'MasterFeedstockDefinition', root=_F,
          root_aliases=_FA, many=True, basis='cited'),
    _rule('eit-rule:feedstock:wax', 'join', 'wax', 'feedstock', 'WaxFeedstockDefinition', root=_F,
          root_aliases=_FA, many=True, basis='cited'),
    _rule('eit-rule:feedstock:powder', 'join', 'magnetic', 'powder', 'MagneticPowderDefinition', root=_F,
          root_aliases=_FA, many=True, basis='cited'),
    _rule('eit-rule:feedstock:magnetic-option', 'join', 'magnetic', 'option', 'MagneticMaterialOption', root=_F,
          root_aliases=_FA, many=True, basis='cited'),
    _rule('eit-rule:feedstock:component', 'join', 'assembly', 'component', 'PartComponentDefinition', root=_F,
          target_path='material_ref', root_aliases=_FA, many=True),
    _rule('eit-rule:feedstock:motor-part', 'join', 'multiphysics', 'motor-part', 'MotorPartDefinition', root=_F,
          target_path='material_ref', root_aliases=_FA, many=True),
    # the material item reaches its feedstocks, and through their names, prices / components / motor parts
    _rule('eit-rule:material:feedstocks', 'join', 'material', 'feedstocks', _F, root=_M,
          target_path='material_name', many=True, basis='cited'),
    _rule('eit-rule:material:price-via-feedstock', 'join', 'supply', 'price', 'PriceCitation', root=_M,
          via='eit-rule:material:feedstocks', root_path='aliases_json', target_path='item_ref', many=True,
          state='partial-if-estimate', basis='cited'),
    _rule('eit-rule:material:component-via-feedstock', 'join', 'assembly', 'component', 'PartComponentDefinition',
          root=_M, via='eit-rule:material:feedstocks', root_path='aliases_json', target_path='material_ref',
          many=True),
    _rule('eit-rule:material:motor-part-via-feedstock', 'join', 'multiphysics', 'motor-part', 'MotorPartDefinition',
          root=_M, via='eit-rule:material:feedstocks', root_path='aliases_json', target_path='material_ref',
          many=True),
]

# eit-2 catalogue parts: the BOUGHT families only (motor bodies / frames belong to the stepper items; plates and
# Gridfinity are designed and printed here, not bought).
_V = 'MechPartVariant'
BOUGHT_FAMILIES = ['iso4762', 'iso7380-1', 'iso10642', 'iso4026', 'iso4032', 'iso4035', 'iso7089', 'iso7093',
                   'din508', 'extrusion', 'tnut-sliding', 'tnut-hammer', 'bracket-inner', 'bracket-corner',
                   'bearing-ball', 'lm-bushing', 'rail-mgn', 'rod', 'leadscrew-tr8', 'belt-gt2', 'pulley-gt2',
                   'shaft-coupling', 'drawer-slide']
SEED_EIT_LINK_RULES += [
    _rule('eit-rule:part:root', 'root', 'mechanical', 'variant', _V, root=_V, filt={'family_ref': BOUGHT_FAMILIES},
          item_name='item:part:{name}', archetype='at-bought-part', level='component', basis='cited',
          notes='every variant of a bought catalogue family is an item'),
    _rule('eit-rule:part:family', 'join', 'mechanical', 'family', 'MechPartFamily', root=_V, root_path='family_ref',
          basis='cited'),
    _rule('eit-rule:part:dimension-source', 'join', 'mechanical', 'dimension-source', 'DimensionSource', root=_V,
          via='eit-rule:part:family', root_path='dimension_source_ref', basis='cited'),
    _rule('eit-rule:part:model', 'join', 'behaviour', 'model', 'PartArchetypeDefinition', root=_V,
          via='eit-rule:part:family', root_path='archetype_ref'),
    _rule('eit-rule:part:material', 'join', 'material', 'default', 'MaterialsScienceMaterial', root=_V,
          via='eit-rule:part:family', root_path='material_default_ids_json', target_path='aliases_json',
          match='in-list', many=True, basis='cited',
          notes='family material_default_ids_json (mech ids) -> the core material that lists the id as an alias'),
    _rule('eit-rule:part:material-name', 'join', 'material', 'default', 'MaterialsScienceMaterial', root=_V,
          via='eit-rule:part:family', root_path='material_default_ids_json', many=True, basis='cited'),
    _rule('eit-rule:part:used-in', 'join', 'assembly', 'used-in', 'MechPartInstance', root=_V,
          target_path='variant_ref', many=True),
    _rule('eit-rule:part:price', 'join', 'supply', 'price', 'PriceCitation', root=_V, target_path='item_ref',
          many=True, state='partial-if-estimate', basis='cited', notes='supplychain already prices by variant name'),
]

# eit-2 printers: rooted on voron PrinterDefinition (Sovol SV08 / Prusa CORE One have capabilities only - no
# printer row to root on; survey 2026-12-08)
_P = 'PrinterDefinition'
SEED_EIT_LINK_RULES += [
    _rule('eit-rule:printer:root', 'root', 'manufacturing', 'printer', _P, root=_P, item_name='item:printer:{name}',
          archetype='at-printer', level='product', basis='cited'),
    _rule('eit-rule:printer:capability', 'join', 'manufacturing', 'capability', 'ManufacturingCapability', root=_P,
          target_path='tool_ref', match='qualified', many=True, basis='cited',
          notes="tool_ref is class-qualified ('voron.PrinterDefinition:voron-2.4-350')"),
    _rule('eit-rule:printer:limits', 'join', 'manufacturing', 'limits', 'ManufacturingLimit', root=_P,
          via='eit-rule:printer:capability', root_path='name', target_path='capability_ref', many=True,
          basis='cited'),
    _rule('eit-rule:printer:access', 'join', 'supply', 'access', 'ToolAccess', root=_P,
          via='eit-rule:printer:capability', root_path='name', target_path='capability_ref', many=True),
    _rule('eit-rule:printer:boards', 'join', 'electronic', 'boards', 'PrinterBoard', root=_P, target_path='printer',
          many=True, basis='cited'),
    _rule('eit-rule:printer:app', 'join', 'firmware', 'app', 'HardwareAppDefinition', root=_P,
          root_path='hardware_app'),
    _rule('eit-rule:printer:profile', 'join', 'printing', 'profile', 'PrintProfile', root=_P, target_path='printer',
          many=True),
    _rule('eit-rule:printer:slicer', 'join', 'printing', 'slicer', 'SlicerProfile', root=_P, target_path='printer',
          many=True),
    _rule('eit-rule:printer:camera', 'join', 'electronic', 'camera', 'CameraDefinition', root=_P,
          target_path='printer', many=True),
    _rule('eit-rule:printer:price', 'join', 'supply', 'price', 'PriceCitation', root=_P, target_path='item_ref',
          many=True, state='partial-if-estimate', basis='cited'),
]

# eit-2 designed motors: rooted on motors MotorDesignDefinition; gears / mech belt drives point at it by name
_D = 'MotorDesignDefinition'
SEED_EIT_LINK_RULES += [
    _rule('eit-rule:design:root', 'root', 'multiphysics', 'design', _D, root=_D, item_name='item:design:{name}',
          archetype='at-designed-motor', level='product', basis='derived'),
    _rule('eit-rule:design:parts', 'join', 'multiphysics', 'parts', 'MotorPartDefinition', root=_D,
          target_path='design_ref', many=True, notes='later: each part a child item (physical tree)'),
    _rule('eit-rule:design:verification', 'join', 'multiphysics', 'verification', 'MotorVerificationRun', root=_D,
          target_path='design_ref', many=True, basis='measured'),
    _rule('eit-rule:design:phase-binding', 'join', 'electrical', 'phase-binding', 'PhaseBindingDefinition', root=_D,
          target_path='design_ref', many=True),
    _rule('eit-rule:design:materials', 'join', 'material', 'materials', 'MaterialsScienceMaterial', root=_D,
          via='eit-rule:design:parts', root_path='material_ref', target_path='aliases_json', match='in-list',
          many=True, notes='its parts\' material_ref -> the core material listing it as an alias'),
    _rule('eit-rule:design:materials-name', 'join', 'material', 'materials', 'MaterialsScienceMaterial', root=_D,
          via='eit-rule:design:parts', root_path='material_ref', many=True),
    _rule('eit-rule:design:gear-train', 'join', 'mechanical', 'gear-train', 'GearTrainDefinition', root=_D,
          target_path='motor_design_ref', many=True),
    _rule('eit-rule:design:belt-drive', 'join', 'mechanical', 'belt-drive', 'MechBeltDriveDefinition', root=_D,
          target_path='motor_design_ref', many=True),
    _rule('eit-rule:design:price', 'join', 'supply', 'price', 'PriceCitation', root=_D, target_path='item_ref',
          many=True, state='partial-if-estimate', basis='cited'),
]

# tta-1 (Dustin 2026-12-08): the TECH-TREE facet. A techtree RealArtifact names its design class-qualified in
# hardware_design_ref ('motors.MotorDesignDefinition:<name>'); the node(s) it fills come through
# TechSegmentAssignment (segment_kind real, ref_name = the artifact). Accountability (AP level) rides the artifact's
# evidence_json. Designs and printers for now; boards and parts when an artifact names them.
SEED_EIT_LINK_RULES += [
    _rule('eit-rule:%s:techtree-artifact' % k, 'join', 'techtree', 'real-artifact', 'RealArtifact', root=root,
          target_path='hardware_design_ref', match='qualified', many=True,
          notes='the tech-tree record of this design (proven flag, routes, accountability evidence)')
    for k, root in (('design', _D), ('printer', _P))
] + [
    _rule('eit-rule:%s:techtree-node' % k, 'join', 'techtree', 'node', 'TechSegmentAssignment', root=root,
          via='eit-rule:%s:techtree-artifact' % k, root_path='name', target_path='ref_name', many=True,
          notes='the technology (node) this design fills as its real segment')
    for k, root in (('design', _D), ('printer', _P))
]


def _alias(canonical, alias, source, scope='', basis='cited', notes=''):
    return dict(name='alias:%s=%s' % (canonical, alias), canonical=canonical, alias=alias, scope_class=scope,
                basis=basis, source=source, is_prior=True, provenance_id=PROV, notes=notes)


# one thing, several module names (survey 2026-12-08). Each identity is STATED somewhere; that place is the source.
SEED_EIT_ALIASES = [
    _alias('arduino-uno-r3', 'uno', 'board/custom/board_object.py:ALIASES'),
    _alias('arduino-uno-r3', 'arduino-uno', 'board/custom/board_object.py:ALIASES'),
    _alias('arduino-uno-r3', 'uno-r3', 'electrodevice BoardModel uno-r3 .board_definition'),
    _alias('arduino-uno-r3', 'arduino-starter-kit:arduino-uno',
           'board/custom/kit_parts.py arduino-uno (KitPart <kit>:<part>) + ALIASES arduino-uno; '
           'chip_ladder_seed atmega328p boards_json "Arduino UNO R3 (from the Starter Kit)"', scope='KitPart'),
    _alias('esp32-c3', 'c3', 'board/custom/board_object.py:ALIASES'),
    _alias('esp32-c3', 'esp32c3', 'board/custom/board_object.py:ALIASES'),
    _alias('esp32-c3', 'esp32-c3-devkitm-1', 'electrodevice BoardModel esp32-c3-devkitm-1 .board_definition',
           notes='the devkit the esp32-c3 definition is modelled on (board_definition link)'),
]

_A = (
    ('eit-build-items', 'build_items', {'root_class': 'only rules rooted on this class ("" = all)',
                                        'write': 'yes = upsert the items and facets'},
     'Build every engineered item the link rules imply from rows other modules hold, with its facet tree '
     '(discipline > aspect > the row) and coverage (defined / partial / missing per discipline).'),
    ('eit-item-tree', 'item_tree', {'item': 'EngineeredItem name'},
     'One item\'s facet tree with every target resolved now (a target that stopped resolving reads missing).'),
)
SEED_EIT_ANALYSES = [dict(name=n, domain='engineered_items', callable_ref='engineered_items.custom.item_view:' + fn,
                          description=d, params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                          _converge=('callable_ref', 'description', 'params_json'), notes='arc eit') for n, fn, p, d in _A]


from engineered_items import product_tests_seed as _pt  # noqa: E402
SEED_EIT_ANALYSES += [dict(name=n, domain='engineered_items', callable_ref='engineered_items.custom.product_tests:' + fn, description=d, params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=_pt.PROV, notes='tests of a product') for n, fn, p, d in _pt.ANALYSES]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('eit-', 'eit-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({
                'description': description,
                'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                'returns': [{'name': 'result', 'description': 'the analysis dict'}], 'executionRights': 'invoker'}),
            'category': ''}


SEED_EIT_SOLUTIONS = [dict(_solution(n, p, d), _converge=('definition', 'contract_json')) for n, fn, p, d in _A + tuple(_pt.ANALYSES)]


def _pairs():
    from engineered_items.engineered_items_basis import (EngineeredItem, EngineeredItemAlias, EngineeredItemDiscipline,
                                                         EngineeredItemFacetTemplate, EngineeredItemLinkRule, EngineeredItemMetric, EngineeredItemTest)
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('EngineeredItemDiscipline', EngineeredItemDiscipline, SEED_EIT_DISCIPLINES),
            ('EngineeredItemFacetTemplate', EngineeredItemFacetTemplate, SEED_EIT_FACET_TEMPLATES),
            ('EngineeredItemLinkRule', EngineeredItemLinkRule, SEED_EIT_LINK_RULES),
            ('EngineeredItemAlias', EngineeredItemAlias, SEED_EIT_ALIASES),
            ('EngineeredItem', EngineeredItem, SEED_SHELVING_PRODUCTS),
            ('EngineeredItemMetric', EngineeredItemMetric, _pt.SEED_METRICS), ('EngineeredItemTest', EngineeredItemTest, _pt.SEED_TESTS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_EIT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_EIT_SOLUTIONS)]


#: the shelves as products, one EngineeredItem each, for whatever is said of a whole shelf (tests, prices, orders) to point at. The DESIGN is meant, not one
#: printed example of it
SEED_SHELVING_PRODUCTS = [dict(name='item:polari:%s' % n, display_name=d, level='product', archetype_ref='', parent='', maker='Polari', model=n, root_class='ShelvingEmulation' if r else '',
                               root_ref=r, is_prior=True, provenance_id='shelving-products', notes=w)
                          for n, d, r, w in (
    ('panel-shelf-2x2', 'Panel shelf, two by two drawers', 'emulated-plywood', 'shelving.custom.printed_unit:FIRST; the plywood emulated shelf. Drawn.'),
    ('framed-six-drawer-shelf', 'Framed six-drawer shelf', '', 'shelving.custom.printed_unit:FRAMED. Modelled after an old box, no copy of it. Drawn.'),
    ('t-slot-shelf-2x2', 'T-slot shelf, two by two drawers', 'emulated-t-slot', 'Frame and joints agreed 2026-12-30, not drawn.'),
    ('v-slot-shelf-2x2', 'V-slot shelf, two by two drawers', 'emulated-v-slot', 'As the T-slot shelf; not drawn.'),
    ('slotted-angle-shelf-2x2', 'Slotted angle shelf, two by two drawers', 'emulated-slotted-angle', 'Joints agreed, not drawn.'),
    ('strut-shelf-2x2', 'Strut channel shelf, two by two drawers', 'emulated-strut', 'Joints agreed, not drawn.'),
    ('square-tube-shelf-2x2', 'Square tube shelf, two by two drawers', 'emulated-square-tube', 'Joints agreed, not drawn.'))]


ENGINEERED_ITEMS_SEED_PAIRS = _pairs()
