"""
@cross-cutting
@module materialsScience.scale_l0_values

mat-3 (MATERIALS_UNIFICATION_PLAN): the MSM scale-row L0 values move into the ONE material model.

What exists: a MaterialsScienceMaterial's level-0 facts live in its `<material>@L0` MaterialScaleDefinition row
(definition_class 'MeasuredProperties', derivation_method 'literature'), as `parameters_json` with the unit in the
key name ('density_gcm3', 'youngsModulus_GPa', 'thermalConductivityXerogel_WmK'), ranges as [low, high], a few
nested groups ('softGrades', 'hardGrades') and descriptive text. The aquaponics pot rows ('geopolymer-waterproof@L0',
'ceramic-glazed@L0') use bare keys with the unit stated in that module's comment.

What this does: L0_MAP says, per row and per parameter (dotted path for nested groups), which vocabulary key,
section condition, direction and unit factor the value takes. `l0_seed_rows(scale_rows)` turns the rows into
MaterialSection + MaterialPropertyValue seed rows (canonical SI, basis from derivation_method, is_prior True: these are
literature-typical ranges without a citation, except where the row names one). The scale rows stay exactly as they
are (a mirror): scale_presence / material_detail / scale_execution keep reading parameters_json.

Every numeric leaf of every mapped row is either migrated or listed in L0_SKIPPED with the reason
(selftest_scale_l0_values proves it). Descriptive text stays on the scale row.

Conditions used: 'xerogel' / 'aerogel' / 'densified' / 'porous' (sol-gel silica states), 'soft-grades' / 'hard-grades'
(the ferrite row holds both families), 'bulk-stand-in' (a nanoparticle row's bulk-phase stand-in values, not the
particle's own), and for process values the process kind ('cure', 'sol-gel').
"""
import json

from materialsScience.material_view import basis_of, section_seed_rows
from materialsScience.material_vocabulary import VOCAB

PROV = 'mat-3-l0'
GCM3 = 1000.0                    # g/cm3 -> kg/m3
HV_PER_GPA = 1e3 / 9.80665       # Vickers: 1 HV = 9.80665 MPa


def M(key, condition='', direction='', factor=1.0, note='', model=''):
    return dict(key=key, condition=condition, direction=direction, factor=factor, note=note, model=model)


# row name -> {parameter path: mapping}
L0_MAP = {
    'sol-gel-silica@L0': {
        'densityXerogel_gcm3': M('density', 'xerogel', factor=GCM3),
        'densityAerogel_gcm3': M('density', 'aerogel', factor=GCM3),
        'thermalConductivityXerogel_WmK': M('thermalConductivity', 'xerogel'),
        'thermalConductivityAerogel_WmK': M('thermalConductivity', 'aerogel'),
        'typicalGelationTime_h': M('gelationTime', 'sol-gel', factor=3600.0),
        'relativePermittivity.value': M('relativePermittivity'),
        'relativePermittivityDensified': M('relativePermittivity', 'densified'),
        'relativePermittivityPorous': M('relativePermittivity', 'porous'),
    },
    'geopolymer@L0': {
        'compressiveStrength_MPa': M('compressiveStrength', factor=1e6),
        'density_gcm3': M('density', factor=GCM3),
        'thermalConductivity_WmK': M('thermalConductivity'),
        'cureTemperature_C': M('cureTemperature', 'cure'),
        'cureTime_h': M('cureTime', 'cure', factor=3600.0),
    },
    'alumina-ceramic@L0': {
        'density_gcm3': M('density', factor=GCM3),
        'thermalConductivity_WmK': M('thermalConductivity'),
        'meltingPoint_C': M('meltingPoint'),
        'vickersHardness_GPa': M('hardnessHV', factor=HV_PER_GPA, note='converted from GPa (1 HV = 9.80665 MPa)'),
        'flexuralStrength_MPa': M('flexuralStrength', factor=1e6),
        'youngsModulus_GPa': M('youngsModulus', factor=1e9, model='isotropic'),
        'dielectricStrength_kVmm': M('dielectricStrength', factor=1e6),
    },
    'carbon-nanotube@L0': {
        'density_gcm3': M('density', factor=GCM3),
        'axialThermalConductivity_WmK': M('thermalConductivity', direction='1'),
        'axialTensileStrength_GPa': M('tensileStrength', direction='1', factor=1e9),
        'axialYoungsModulus_TPa': M('youngsModulus', direction='1', factor=1e12, model='transversely-isotropic'),
    },
    'silicon@L0': {
        'density_gcm3': M('density', factor=GCM3),
        'thermalConductivity_WmK': M('thermalConductivity'),
        'meltingPoint_C': M('meltingPoint'),
        'bandgap_eV': M('bandGap'),
        'bandgapType': M('bandGapType'),
        'youngsModulus_GPa': M('youngsModulus', factor=1e9, model='isotropic'),
    },
    'feox-nanoparticle@L0': {
        'densityBulk_gcm3': M('density', 'bulk-stand-in', factor=GCM3),
        'thermalConductivityBulk_WmK': M('thermalConductivity', 'bulk-stand-in'),
        'curieTemperature_C': M('curieTemperature', 'bulk-stand-in'),
    },
    'siox-nanoparticle@L0': {'densityBulk_gcm3': M('density', 'bulk-stand-in', factor=GCM3)},
    'cuox-nanoparticle@L0': {'densityBulk_gcm3': M('density', 'bulk-stand-in', factor=GCM3)},
    'c-nanoparticle@L0': {'densityBulk_gcm3': M('density', 'bulk-stand-in', factor=GCM3)},
    'ferrite@L0': {
        'softGrades.relativePermeability': M('relativePermeability', 'soft-grades'),
        'softGrades.saturation_T': M('saturationFluxDensity', 'soft-grades'),
        'softGrades.curieTemperature_C': M('curieTemperature', 'soft-grades'),
        'hardGrades.remanence_T': M('remanence', 'hard-grades'),
        'hardGrades.coercivity_kAm': M('coercivity', 'hard-grades', factor=1e3),
        'hardGrades.BHmax_kJm3': M('maxEnergyProduct', 'hard-grades', factor=1e3),
        'hardGrades.curieTemperature_C': M('curieTemperature', 'hard-grades'),
        'density_gcm3': M('density', factor=GCM3),
    },
    'ferrite-ceramic@L0': {
        'density_gcm3': M('density', factor=GCM3),
        'serviceTemperature_C': M('maxServiceTemperature', note='service temperature band of the class'),
    },
    'alumina-geopolymer@L0': {
        'geopolymerServiceLimit_C': M('maxServiceTemperature', note='the geopolymer matrix service limit (feasibility bound)'),
    },
    # aquaponics pot rows: bare keys; units from aquaponics.pot_materials_seed (porosity fraction, permeability m^2,
    # waterAbsorption % mass gain; density kg/m3 and conductivity W/m.K as the shared meaning rows state)
    'geopolymer-waterproof@L0': {
        'openPorosity': M('openPorosity'), 'hydraulicPermeability': M('hydraulicPermeability'),
        'waterAbsorption': M('waterAbsorption'), 'density': M('density'), 'thermalConductivity': M('thermalConductivity'),
    },
    'ceramic-glazed@L0': {
        'openPorosity': M('openPorosity'), 'hydraulicPermeability': M('hydraulicPermeability'),
        'waterAbsorption': M('waterAbsorption'), 'density': M('density'), 'thermalConductivity': M('thermalConductivity'),
    },
}

_COMPOSITION = 'composition fact (dopant / ratio): belongs to the constituent slice (mat-5), stays on the scale row'
_UNMEASURED = 'null: the row says it is not measured yet'
L0_SKIPPED = {
    'sol-gel-silica@L0': {'relativePermittivity.frequency_hz': 'test condition of relativePermittivity (in its conditions_json)',
                          'relativePermittivity.temperature_c': 'test condition of relativePermittivity (in its conditions_json)'},
    'geopolymer@L0': {'siAlRatioTypical': _COMPOSITION},
    'beeswax-carnauba-blend@L0': {'volumeFractions': 'constituent fractions of a Formulation row: the constituent slice (mat-5)'},
    'n-doped-carbon-nanotube@L0': {'nitrogenContent_atPct': _COMPOSITION},
    'b-doped-carbon-nanotube@L0': {'boronContent_atPct': _COMPOSITION},
    'feox-nanoparticle@L0': {'sizeRange_nm': _UNMEASURED},
    'siox-nanoparticle@L0': {'sizeRange_nm': _UNMEASURED},
    'cuox-nanoparticle@L0': {'sizeRange_nm': _UNMEASURED},
    'c-nanoparticle@L0': {'sizeRange_nm': _UNMEASURED},
    'nanoparticle-wax-composite@L0': {
        'minLayerDepth_um': 'process fact of the laser-layer route (no process kind for it yet): stays on the scale row',
        'layerOptions': 'layer recipes (fractions of constituents): the composite slice (mat-5)'},
    'alumina-geopolymer@L0': {'firebrickReference': 'values of a REFERENCE material (firebrick) to compare against, '
                                                    'not of alumina-geopolymer'},
    'geopolymer-waterproof@L0': {'compressiveStrength': 'unit not stated on the row or in a meaning row: not migrated '
                                                        'until it is (no unit is guessed)'},
    'ceramic-glazed@L0': {'compressiveStrength': 'unit not stated on the row or in a meaning row: not migrated until it is'},
}

# text parameters that become notes on the values they qualify
L0_NOTES = {
    'sol-gel-silica@L0': {'relativePermittivity': 'relativePermittivityNote'},
    'silicon@L0': {'youngsModulus': 'modulusNote'},
    'carbon-nanotube@L0': {'*': 'anisotropy'},
    'feox-nanoparticle@L0': {'*': 'bulkPhaseStandIn'}, 'siox-nanoparticle@L0': {'*': 'bulkPhaseStandIn'},
    'cuox-nanoparticle@L0': {'*': 'bulkPhaseStandIn'}, 'c-nanoparticle@L0': {'*': 'bulkPhaseStandIn'},
}
AXES = {'carbon-nanotube@L0': '1 = tube axis (single tube)'}


def _get(params, path):
    cur = params
    for part in path.split('.'):
        if not isinstance(cur, dict) or part not in cur:
            return None, False
        cur = cur[part]
    return cur, True


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def numeric_leaves(params, prefix=''):
    """Every numeric leaf (number or [low, high] pair) and every null of a parameters dict, by dotted path."""
    out = {}
    for k, v in (params or {}).items():
        p = prefix + k
        if isinstance(v, dict):
            out.update(numeric_leaves(v, p + '.'))
        elif v is None or _is_num(v) or (isinstance(v, list) and v and all(_is_num(x) for x in v)):
            out[p] = v
        elif isinstance(v, list) and any(isinstance(x, dict) for x in v):
            for i, x in enumerate(v):
                if isinstance(x, dict):
                    out.update(numeric_leaves(x, '%s[%d].' % (p, i)))
    return out


def _value_entry(row_name, params, path, m, row):
    raw, found = _get(params, path)
    if not found:
        raise KeyError('%s has no parameter %r' % (row_name, path))
    notes = []
    note_keys = L0_NOTES.get(row_name, {})
    for k in (m['key'], '*'):
        if k in note_keys and params.get(note_keys[k]):
            notes.append('%s: %s' % (note_keys[k], params[note_keys[k]]))
    if m['note']:
        notes.append(m['note'])
    src = 'MaterialScaleDefinition %s parameters_json[%s] (%s)' % (row_name, path, row.get('provenance_id') or row.get('derivation_method') or '')
    e = dict(property=m['key'], direction=m['direction'], basis=basis_of(row.get('derivation_method') or 'literature'),
             is_prior=True, source=src, notes='; '.join(notes))
    if path == 'relativePermittivity.value':                         # the one L0 value with its own citation + test state
        group = params['relativePermittivity']
        e['conditions'] = {k: group[k] for k in ('frequency_hz', 'temperature_c') if k in group}
        cite = params.get('relativePermittivityCitation')
        if cite:
            e.update(source='%s (via %s)' % (cite, src), is_prior=False)
        e['notes'] = '; '.join(filter(None, [e['notes'], 'measurement_method: %s, confidence: %s' % (
            group.get('measurement_method', ''), group.get('confidence', ''))]))
    if VOCAB[m['key']][1] == 'text':
        e.update(kind='text', text_value=str(raw))
    elif isinstance(raw, list):
        e.update(kind='range', low=float(raw[0]) * m['factor'], high=float(raw[-1]) * m['factor'])
    elif _is_num(raw):
        e.update(kind='value', value=float(raw) * m['factor'])
    else:
        raise ValueError('%s %s: unsupported value %r' % (row_name, path, raw))
    return e


def l0_seed_rows(scale_rows):
    """{'MaterialSection': [...], 'MaterialPropertyValue': [...]} for every mapped L0 row present in scale_rows."""
    out = {'MaterialSection': [], 'MaterialPropertyValue': []}
    seen = set()
    for row in scale_rows:
        name = row.get('name', '')
        if name not in L0_MAP or int(row.get('scale_level', -1)) != 0:
            continue
        params = json.loads(row.get('parameters_json') or '{}')
        material = row['material_name']
        groups = {}
        for path, m in L0_MAP[name].items():
            sec = VOCAB[m['key']][0]
            g = groups.setdefault((sec, m['condition']), dict(model='', values=[]))
            if m['model']:
                g['model'] = m['model']
            g['values'].append(_value_entry(name, params, path, m, row))
        for (sec, cond), g in sorted(groups.items()):
            model = g['model'] or ('isotropic' if sec == 'elastic' else cond if sec == 'process' else '')
            srow, vrows = section_seed_rows(material, sec, g['values'], condition=cond, model=model,
                                            contributed_by='materialsScience', axes_note=AXES.get(name, ''),
                                            source='MaterialScaleDefinition %s' % name, provenance_id=PROV,
                                            status='partial' if row.get('status') == 'partial' else 'defined')
            if srow['name'] in seen:
                raise ValueError('two L0 rows write section %s' % srow['name'])
            seen.add(srow['name'])
            out['MaterialSection'].append(srow)
            out['MaterialPropertyValue'].extend(vrows)
    return out


def l0_seed_pairs(scale_rows):
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    rows = l0_seed_rows(scale_rows)
    return [('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]


def materials_science_scale_rows():
    """The scale rows materialsScience itself seeds (standard materials, the wax basis, the L2/L3 rows)."""
    from materialsScience.l2_l3_models_seed import SEED_L2_L3_SCALE_ROWS
    from materialsScience.materials_basis_seed import SEED_MS_SCALE_DEFINITIONS
    from materialsScience.standard_materials_seed import SEED_STANDARD_SCALE_DEFINITIONS
    return list(SEED_MS_SCALE_DEFINITIONS) + list(SEED_STANDARD_SCALE_DEFINITIONS) + list(SEED_L2_L3_SCALE_ROWS)
