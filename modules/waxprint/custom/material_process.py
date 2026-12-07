"""
@module waxprint.custom.material_process

mat-4 / mat-5 (MATERIALS_UNIFICATION_PLAN): waxprint's material facts in the ONE material model. The waxprint tables
stay as they are and keep feeding the print sim (they are now mirrors).

  WaxFeedstockDefinition  (SEED_FEEDSTOCKS)        physical  density
                                                   thermal   specificHeat, latentHeatFusion, thermalConductivity,
                                                             meltingPoint
                                                   process@wax-print  pelletDiameter (mm -> m), minMeltTemperature,
                                                             maxMeltTemperature, meltViscosity,
                                                             meltViscosityTemperature, meltViscosityActivation
  DeviceMaterialDefinition (SEED_DEVICE_MATERIALS) physical  density
                                                   thermal   thermalConductivity, specificHeat, maxServiceTemperature
                                                   process@wax-print  bedAdhesionFactor (bed rows that state one)

A feedstock is the material it is: a blend is its own core material (mvw-natural-blend, carnauba-rich-blend,
candelilla-blend; mat-5 constituents from the row description), 'beeswax-pure' is beeswax. Device materials resolve
to their core material; three names no core material answered become waxprint's own (tool-steel,
borosilicate-glass, pei), carrying only what the device rows state.

On another contributor's material (beeswax, brass-leaded, ptfe, stainless-304, aluminium-6061-t6) waxprint's
physical / thermal values sit under condition 'wax-print' (the device-part / feedstock state waxprint describes), so
they never collide with the owner's default values; value(..., condition='wax-print') falls back to the default for
anything waxprint does not state. Its own materials hold the default state.

Basis: every row is marked PRIOR (literature / worksheet, pending rig measurement) and names no source, so every
value is basis undetermined, is_prior, with the row's own note as its source text.
Not migrated: pellet / device descriptions, surface_note and role (facets), and bed_adhesion_factor on non-bed rows
(their seed rows do not state one: the class default 0.5 is not data).
"""
import json

from materialsScience.material_view import section_seed_rows

PROV = 'mat-4-waxprint'
PROV5 = 'mat-5-composition'
CONDITION = 'wax-print'
# the device rows' material_ref -> core name, where the name is an alias of a core material owned elsewhere
# (mech material_core EXTRA_ALIASES: 'brass' -> brass-leaded, 'aluminum-6061' -> aluminium-6061-t6)
DEVICE_CORE = {'brass': 'brass-leaded', 'aluminum-6061': 'aluminium-6061-t6'}
OWNED = {
    'mvw-natural-blend': dict(display_name='MVW natural blend (printable wax)', kind='mixture', category='structural',
                              aliases=[], tags=['wax', 'bio', 'waxprint', 'blend'],
                              description='Minimum-viable printable wax: beeswax base + carnauba 10 % + pine rosin 17.5 % + '
                                          'grog 1 um 2.5 % (waxprint feedstock; fossil-free MVW, score 0.610).'),
    'carnauba-rich-blend': dict(display_name='Carnauba-rich wax blend', kind='mixture', category='structural',
                                aliases=['carnauba-rich'], tags=['wax', 'bio', 'waxprint', 'blend'],
                                description='Hard carnauba-dominant blend (waxprint feedstock); partners and fractions not stated.'),
    'candelilla-blend': dict(display_name='Candelilla wax blend', kind='mixture', category='structural', aliases=[],
                             tags=['wax', 'bio', 'waxprint', 'blend'],
                             description='Hydroponic-feasible shrub-wax blend (waxprint feedstock); partners and fractions not stated.'),
    'tool-steel': dict(display_name='Tool steel (hardened nozzle)', kind='pure', category='structural', aliases=['hardened-steel'],
                       tags=['metal', 'steel', 'waxprint'],
                       description='Hardened steel of the waxprint hardened-steel nozzle. Grade not stated, so it is not '
                                   'merged with carbon-steel (C45).'),
    'borosilicate-glass': dict(display_name='Borosilicate glass', kind='pure', category='structural', aliases=['borosilicate'],
                               tags=['glass', 'ceramic', 'waxprint'], description='Print-bed glass (waxprint glass-bed).'),
    'pei': dict(display_name='PEI (polyetherimide)', kind='pure', category='structural', aliases=['polyetherimide'],
                tags=['polymer', 'waxprint'], description='Print-bed surface (waxprint pei-bed).'),
}
# mat-5: (material, constituent, role, weight_fraction, basis, source/notes). The MVW loadings are wt% (the
# composite search sweeps wt%); beeswax is the balance.
_MVW = "waxprint SEED_FEEDSTOCKS mvw-natural-blend description: 'beeswax base + carnauba 10% + pine rosin 17.5% + grog 1um 2.5%'"
CONSTITUENTS = [
    ('mvw-natural-blend', 'beeswax', 'matrix', 0.70, 'derived', _MVW, 'the balance: 1 - 0.10 - 0.175 - 0.025'),
    ('mvw-natural-blend', 'carnauba-wax', 'additive', 0.10, 'cited', _MVW, ''),
    ('mvw-natural-blend', 'pine-rosin', 'additive', 0.175, 'cited', _MVW, 'the amorphous crystal disruptor'),
    ('mvw-natural-blend', 'grog-1um', 'filler', 0.025, 'cited', _MVW, ''),
    ('carnauba-rich-blend', 'carnauba-wax', 'matrix', -1, 'undetermined', 'waxprint SEED_FEEDSTOCKS carnauba-rich description',
     'carnauba-dominant; partners and fractions not stated'),
    ('candelilla-blend', 'candelilla-wax', 'matrix', -1, 'undetermined', 'waxprint SEED_FEEDSTOCKS candelilla-blend description',
     'partners and fractions not stated'),
]

FEED_MIGRATION = [('density', 'density_kg_m3'), ('specificHeat', 'specific_heat_j_kgk'),
                  ('latentHeatFusion', 'latent_heat_fusion_j_kg'), ('thermalConductivity', 'thermal_conductivity_w_mk'),
                  ('meltingPoint', 'melt_point_c'), ('pelletDiameter', 'pellet_diameter_mm'),        # mm x1e-3 -> m
                  ('minMeltTemperature', 'safe_melt_min_c'), ('maxMeltTemperature', 'safe_melt_max_c'),
                  ('meltViscosity', 'viscosity_ref_pa_s'), ('meltViscosityTemperature', 'viscosity_ref_temp_c'),
                  ('meltViscosityActivation', 'viscosity_activation_k')]                            # all others x1
DEVICE_MIGRATION = [('density', 'density_kg_m3'), ('thermalConductivity', 'thermal_conductivity_w_mk'),
                    ('specificHeat', 'specific_heat_j_kgk'), ('maxServiceTemperature', 'max_service_temp_c'),
                    ('bedAdhesionFactor', 'bed_adhesion_factor')]                                    # all x1


def device_core(row):
    return DEVICE_CORE.get(row['material_ref'], row['material_ref'])


def _entries(row, migration, mat, table):
    """[(material, section, condition, model, [values])] for one seed row (columns the row states)."""
    from materialsScience.material_vocabulary import VOCAB, canonical
    common = dict(basis='undetermined', is_prior=True,
                  source='waxprint %s %s (notes: %s)' % (table, row['name'], (row.get('notes') or '').strip()))
    cond = '' if mat in OWNED else CONDITION
    by_section = {}
    for key, column in migration:
        if column not in row:
            continue
        ckey, _sec, factor, unit = canonical(column)
        assert ckey == key, (column, ckey, key)
        by_section.setdefault(VOCAB[key][0], []).append(dict(property=key, kind='value', value=float(row[column]) * factor,
                                                             unit=unit, **common))
    return [(mat, sec, CONDITION if sec == 'process' else cond, CONDITION if sec == 'process' else '', vals)
            for sec, vals in by_section.items()]


def feedstock_entries(row):
    return _entries(row, FEED_MIGRATION, row['material_ref'], 'WaxFeedstockDefinition')


def device_entries(row):
    return _entries(row, DEVICE_MIGRATION, device_core(row), 'DeviceMaterialDefinition')


def seed_rows():
    from waxprint.waxprint_seed import SEED_DEVICE_MATERIALS, SEED_FEEDSTOCKS
    out = {'MaterialsScienceMaterial': [], 'MaterialConstituent': [], 'MaterialSection': [], 'MaterialPropertyValue': []}
    for name, m in OWNED.items():
        out['MaterialsScienceMaterial'].append(dict(
            name=name, display_name=m['display_name'], description=m['description'], material_kind=m['kind'],
            category=m['category'], tags_json=json.dumps(sorted(m['tags'])), aliases_json=json.dumps(m['aliases']),
            provenance_id=PROV))
    for mat, cname, role, wf, basis, src, notes in CONSTITUENTS:
        out['MaterialConstituent'].append(dict(
            name='%s|%s' % (mat, cname), material_name=mat, constituent_name=cname, role=role, volume_fraction=-1.0,
            weight_fraction=float(wf), basis=basis, source=src, provenance_id=PROV5, notes=notes))
    sections, values = {}, {}
    for mat, sec, cond, model, vals in [e for r in SEED_FEEDSTOCKS for e in feedstock_entries(r)] + \
                                       [e for r in SEED_DEVICE_MATERIALS for e in device_entries(r)]:
        srow, vrows = section_seed_rows(mat, sec, vals, condition=cond, model=model, contributed_by='waxprint',
                                        provenance_id=PROV)
        sections.setdefault(srow['name'], srow)
        for v in vrows:
            prev = values.get(v['name'])
            if prev is not None:                    # two device rows of one material (aluminium chamber + bed)
                if prev['value'] != v['value']:
                    raise ValueError('%s: device rows disagree (%s vs %s)' % (v['name'], prev['value'], v['value']))
                prev['source'] += '; ' + v['source'].split(' (notes:')[0].replace('waxprint DeviceMaterialDefinition ', '')
                continue
            values[v['name']] = v
    out['MaterialSection'] = list(sections.values())
    out['MaterialPropertyValue'] = list(values.values())
    return out


def seed_pairs():
    from materialsScience.materials_basis import MaterialsScienceMaterial
    from materialsScience.material_sections import MaterialConstituent, MaterialPropertyValue, MaterialSection
    rows = seed_rows()
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, rows['MaterialsScienceMaterial']),
            ('MaterialConstituent', MaterialConstituent, rows['MaterialConstituent']),
            ('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]


WAXPRINT_CORE_SEED_PAIRS = seed_pairs()
