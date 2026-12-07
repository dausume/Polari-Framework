"""
@module casting.custom.material_process

mat-4 (MATERIALS_UNIFICATION_PLAN): casting's process facts in the ONE material model. The casting tables stay as
they are and keep working (they are now mirrors); every number is also a value of the core material it describes.

  CastingMaterialThermalProfile  (SEED_METAL_THERMAL)      thermal    solidus, liquidus
                                                           process@casting  pourTemperature, solidificationShrinkage
  MasterFeedstockDefinition      (SEED_MASTER_FEEDSTOCKS)  physical   density
                                                           strength   compressiveStrength (MPa -> Pa)
                                                           thermal    softeningPoint, meltingPoint
                                                           process@lost-wax-cast  makeRoutes, nozzleTemperature,
                                                           nozzleDiameter / layerHeight (mm -> m), printSpeed,
                                                           removalRoute, removalTemperature, removalNotes

Where the material belongs to another contributor (carnauba-wax, candelilla-wax, pla, plain-bio-steel, zinc-metal),
casting's thermal / physical / strength values sit under a condition named after casting's process ('casting' for the
metal rows, 'lost-wax-cast' for the master feedstocks), so they never collide with the owner's default values;
material_view.value(..., condition=...) falls back to the default state for anything casting does not state. The
materials only casting names (machinable-wax, wax-filament, jojoba-oil) are casting's own and hold the default state.

Basis: CastingMaterialThermalProfile rows name a source (source_note) and claim 'literature-approximate': basis via
material_view.basis_of (literature -> cited), is_prior as the row says. MasterFeedstockDefinition rows name no source
(claim 'literature-approximate CONSERVATIVE FLOOR'): basis undetermined, prior, the claim in the notes.
A 0.0 column means "not stated" (the cnc block has no print recipe; the PLA row states no melt temperature): it is
not migrated, and the parity test checks that the core holds nothing there either.
Not migrated (casting facets, not material facts): material_kind, priority, accessibility_tier, renewable,
wax_source_ref (a waxsupply link), claim_status (kept in the notes).
"""
import json

from materialsScience.material_view import basis_of, section_seed_rows

PROV = 'mat-4-casting'
OWNED = {
    'machinable-wax': dict(display_name='Machinable wax (paraffin / LDPE blend, commercial)', kind='mixture',
                           category='structural', aliases=['machinable-wax-block'], tags=['wax', 'casting', 'commercial'],
                           description='Paraffin / LDPE blend sold for CNC master making (casting MasterFeedstockDefinition '
                                       'machinable-wax-block). Fractions not stated, so no constituents are recorded.'),
    'wax-filament': dict(display_name='Wax FDM filament (MoldLay-class, commercial)', kind='pure', category='structural',
                         aliases=['wax-filament-fdm'], tags=['wax', 'casting', 'printing', 'commercial'],
                         description='Wax filament printed on a standard FDM machine for melt-out masters (casting '
                                     'MasterFeedstockDefinition wax-filament-fdm).'),
    'jojoba-oil': dict(display_name='Jojoba oil', kind='pure', category='', aliases=['jojoba'],
                       tags=['oil', 'bio', 'casting'],
                       description='Mold release named by casting MoldCoatingDefinition jojoba-release. Identity only: the '
                                   "coating's 150 C ceiling stays a coating facet."),
}
THERMAL_CONDITION = 'casting'          # condition for casting's values on another contributor's material
MASTER_CONDITION = 'lost-wax-cast'

# (canonical key, column, vocabulary spelling whose factor converts the column unit to the canonical unit)
THERMAL_MIGRATION = [('solidus', 'solidus_c', 'solidus_c'),                                     # degC x1
                     ('liquidus', 'liquidus_c', 'liquidus_c'),                                  # degC x1
                     ('pourTemperature', 'recommended_pour_c', 'recommended_pour_c'),           # degC x1
                     ('solidificationShrinkage', 'solidification_shrink_pct', 'solidification_shrink_pct')]  # % x1
MASTER_MIGRATION = [('density', 'density_kg_m3', 'density_kg_m3'),                              # kg/m3 x1
                    ('compressiveStrength', 'compressive_strength_mpa', 'compressive_strength_mpa'),  # MPa x1e6 -> Pa
                    ('softeningPoint', 'soften_temp_c', 'soften_temp_c'),                       # degC x1
                    ('meltingPoint', 'melt_temp_c', 'melt_temp_c'),                             # degC x1
                    ('makeRoutes', 'make_routes_json', 'text'),
                    ('nozzleTemperature', 'print_temp_c', 'print_temp_c'),                      # degC x1
                    ('nozzleDiameter', 'nozzle_diameter_mm', 'nozzle_diameter_mm'),             # mm x1e-3 -> m
                    ('layerHeight', 'layer_height_mm', 'layer_height_mm'),                      # mm x1e-3 -> m
                    ('printSpeed', 'print_speed_mm_s', 'print_speed_mm_s'),                     # mm/s x1
                    ('removalRoute', 'removal_route', 'text'),
                    ('removalTemperature', 'removal_temp_c', 'removal_temp_c'),                 # degC x1
                    ('removalNotes', 'removal_notes', 'text')]


def _value(key, row, column, spelling, **common):
    """One value dict, or None when the column holds 0.0 / '' (= not stated)."""
    from materialsScience.material_vocabulary import canonical
    raw = row.get(column)
    if spelling == 'text':
        return dict(property=key, kind='text', text_value=raw, **common) if raw not in (None, '', '[]') else None
    if not raw:
        return None
    ckey, _sec, factor, unit = canonical(spelling)
    assert ckey == key, (spelling, ckey, key)
    return dict(property=key, kind='value', value=float(raw) * factor, unit=unit, **common)


def thermal_profile_values(row):
    """[(material, section, condition, model, [values])] for one CastingMaterialThermalProfile seed row."""
    mat = row['material_ref']
    common = dict(basis=basis_of(row.get('claim_status', '')), is_prior=bool(row.get('is_prior', True)),
                  source='casting CastingMaterialThermalProfile %s: %s' % (row['name'], row.get('source_note', '')),
                  notes='claim_status: %s' % row.get('claim_status', ''))
    cond = '' if mat in OWNED else THERMAL_CONDITION
    vals = [v for v in (_value(k, row, c, s, **common) for k, c, s in THERMAL_MIGRATION) if v]
    return [(mat, 'thermal', cond, '', [v for v in vals if v['property'] in ('solidus', 'liquidus')]),
            (mat, 'process', 'casting', 'casting', [v for v in vals if v['property'] not in ('solidus', 'liquidus')])]


def master_values(row):
    """[(material, section, condition, model, [values])] for one MasterFeedstockDefinition seed row."""
    from materialsScience.material_vocabulary import VOCAB
    mat = row['material_ref']
    common = dict(basis='undetermined', is_prior=True,
                  source='casting MasterFeedstockDefinition %s (no source recorded)' % row['name'],
                  notes='claim_status: %s' % row.get('claim_status', ''))
    cond = '' if mat in OWNED else MASTER_CONDITION
    by_section = {}
    for k, c, s in MASTER_MIGRATION:
        v = _value(k, row, c, s, **common)
        if v:
            by_section.setdefault(VOCAB[k][0], []).append(v)
    out = []
    for section, vals in by_section.items():
        if section == 'process':
            out.append((mat, 'process', MASTER_CONDITION, MASTER_CONDITION, vals))
        else:
            out.append((mat, section, cond, '', vals))
    return out


def seed_rows():
    """{class: rows} casting contributes to the core (MSM for its own materials, sections, values)."""
    from casting.casting_seed import SEED_MASTER_FEEDSTOCKS, SEED_METAL_THERMAL
    out = {'MaterialsScienceMaterial': [], 'MaterialSection': [], 'MaterialPropertyValue': []}
    for name, m in OWNED.items():
        out['MaterialsScienceMaterial'].append(dict(
            name=name, display_name=m['display_name'], description=m['description'], material_kind=m['kind'],
            category=m['category'], tags_json=json.dumps(sorted(m['tags'])), aliases_json=json.dumps(m['aliases']),
            provenance_id=PROV))
    seen = set()
    entries = [e for r in SEED_METAL_THERMAL for e in thermal_profile_values(r)] + \
              [e for r in SEED_MASTER_FEEDSTOCKS for e in master_values(r)]
    for mat, section, cond, model, vals in entries:
        if not vals:
            continue
        srow, vrows = section_seed_rows(mat, section, vals, condition=cond, model=model, contributed_by='casting',
                                        provenance_id=PROV)
        if srow['name'] in seen:
            raise ValueError('casting contributes %s twice' % srow['name'])
        seen.add(srow['name'])
        out['MaterialSection'].append(srow)
        out['MaterialPropertyValue'].extend(vrows)
    return out


def casting_core_seed_pairs():
    from materialsScience.materials_basis import MaterialsScienceMaterial
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    rows = seed_rows()
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, rows['MaterialsScienceMaterial']),
            ('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]
