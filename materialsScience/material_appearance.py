"""
@cross-cutting
@module materialsScience.material_appearance

mat-3 (MATERIALS_UNIFICATION_PLAN): render appearance becomes the 'appearance' section of the ONE material model,
with the finish or phase as its condition ("anthracite = finish": one substance, several looks).

What exists:
  * Material3DDefinition (simSpace3D seed_data, motors motor_shapes_seed, cntfet field bands): 59 seeded render
    materials. Nine depict a substance in a finish or phase (MATERIAL3D_LINKS); the rest are display colours (arrows,
    highlights, field bands, device-region codes, defaults), declared in NOT_A_SUBSTANCE / NOT_A_SUBSTANCE_PREFIXES so
    every row is accounted for.
  * MaterialPhaseAppearance (3 rows) already names the substance by substance_ref ('paraffin-wax', 'water-ice', 'lead')
    and maps each phase to a Material3D row; the two substances no core row held yet are added here (NEW_MATERIALS).
  * mech's finish binding and RenderingMaterial are mech's: mech.custom.material_appearance.

What this does: `appearance_seed_rows(material3d_rows)` -> core rows (the new identities, one appearance section per
(substance, condition), values in vocabulary keys), and `with_core_refs(material3d_rows)` -> copies of the seed rows
with msci_material_ref / msci_condition filled, so the old rows stay as mirrors that point at the core.
Values: colour hex -> baseColorSrgb (each channel / 255), metalness -> metallic, roughness, opacity, emissive colour
and intensity (when not black / zero), map_texture_ref -> renderTextureRef, and renderMaterialRef = the row name.
Basis 'knob' (chosen preview values, not measured optics). Only fields the seed row states are migrated.
"""
import json

PROV = 'mat-3-appearance'

# Material3D row -> (core material, condition, owner of the row)
MATERIAL3D_LINKS = {
    'metal-steel': ('carbon-steel', 'brushed', 'simSpace3D'),
    'wax-solid': ('paraffin-wax', 'solid', 'simSpace3D'),
    'wax-liquid': ('paraffin-wax', 'molten', 'simSpace3D'),
    'ice-solid': ('water-ice', 'solid', 'simSpace3D'),
    'water-liquid': ('water-ice', 'liquid', 'simSpace3D'),
    'lead-solid': ('lead', 'solid', 'simSpace3D'),
    'lead-liquid': ('lead', 'molten', 'simSpace3D'),
    'motor-part-gray': ('geopolymer-ferrite', 'as-cast', 'motors'),
    'motor-coil-idle': ('copper', 'enamelled', 'motors'),
}

_DISPLAY = 'display / highlight colour, not the appearance of a substance'
NOT_A_SUBSTANCE = {
    'matte-blue': 'the 3-D default colour', 'matte-gray': 'neutral default colour', 'glossy-white': '"glossy white plastic": no polymer named',
    'soil-brown': 'potting soil: no core material for soil', 'matte-blue-transparent': _DISPLAY, 'soil-brown-transparent': _DISPLAY,
    'matte-gray-transparent': _DISPLAY, 'water-blue': 'water-flow visualisation colour (water-liquid is the liquid-water look)',
    'plant-green': 'plant skeleton colour', 'emissive-yellow': _DISPLAY, 'arrow-gravity': _DISPLAY, 'arrow-net': _DISPLAY,
    'arrow-wind': _DISPLAY, 'motor-rotor-dark': '"bonded hexaferrite" without its binder: which core material is not stated',
    'motor-pointer-red': _DISPLAY, 'motor-shaft-steel': 'shaft steel grade not stated', 'motor-coil-pos': 'coil state colour',
    'motor-coil-neg': 'coil state colour',
}
NOT_A_SUBSTANCE_PREFIXES = {'fet-': 'device-region / field-band colour code (cntfet), not the appearance of a substance'}

NEW_MATERIALS = [
    dict(name='water-ice', display_name='Water / ice (H2O)', description='Water in its phases (the material-phase '
         'appearance substance "water-ice"). Contributed by materialsScience (mat-3 appearance).', material_kind='pure',
         category='', tags_json=json.dumps(['phase-demo', 'substance']), aliases_json=json.dumps(['water', 'ice']),
         provenance_id=PROV),
    dict(name='lead', display_name='Lead (Pb)', description='Metallic lead (the material-phase appearance substance '
         '"lead"). Contributed by materialsScience (mat-3 appearance).', material_kind='pure', category='elemental',
         tags_json=json.dumps(['metal', 'phase-demo', 'substance']), aliases_json=json.dumps(['pb']), provenance_id=PROV),
]

def hex_to_srgb(color):
    """'#rrggbb' -> [r, g, b] in 0..1 (channel / 255, the stated conversion)."""
    h = color.lstrip('#')
    if len(h) != 6:
        raise ValueError('not a #rrggbb colour: %r' % color)
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def classify(name):
    """('link', (core, condition, owner)) | ('not-a-substance', reason) | (None, None) for a Material3D row name."""
    if name in MATERIAL3D_LINKS:
        return 'link', MATERIAL3D_LINKS[name]
    if name in NOT_A_SUBSTANCE:
        return 'not-a-substance', NOT_A_SUBSTANCE[name]
    for p, why in NOT_A_SUBSTANCE_PREFIXES.items():
        if name.startswith(p):
            return 'not-a-substance', why
    return None, None


def appearance_values(row, owner):
    """Canonical appearance values of one Material3D seed row (only the fields it states, plus its name)."""
    src = '%s Material3DDefinition %s (render preview colour; knob, not measured optics)' % (owner, row['name'])

    def V(prop, **kw):
        return dict(property=prop, basis='knob', is_prior=False, source=src, notes=row.get('description', ''), **kw)
    out = [V('renderMaterialRef', kind='text', text_value=row['name'])]
    if 'color' in row:
        out.append(V('baseColorSrgb', kind='text', text_value=json.dumps(hex_to_srgb(row['color']))))
    if 'metalness' in row:
        out.append(V('metallic', kind='value', value=float(row['metalness'])))
    if 'roughness' in row:
        out.append(V('roughness', kind='value', value=float(row['roughness'])))
    if 'opacity' in row:
        out.append(V('opacity', kind='value', value=float(row['opacity'])))
    if row.get('emissive') and row['emissive'].lower() != '#000000':
        out.append(V('emissiveColorSrgb', kind='text', text_value=json.dumps(hex_to_srgb(row['emissive']))))
    if 'emissive_intensity' in row and float(row['emissive_intensity']) != 0.0:
        out.append(V('emissiveIntensity', kind='value', value=float(row['emissive_intensity'])))
    if row.get('map_texture_ref'):
        out.append(V('renderTextureRef', kind='text', text_value=row['map_texture_ref']))
    return out


def appearance_seed_rows(material3d_rows):
    """{class: rows}: the new identities + one appearance section per linked Material3D row."""
    from materialsScience.material_view import section_seed_rows
    out = {'MaterialsScienceMaterial': [dict(m) for m in NEW_MATERIALS], 'MaterialSection': [], 'MaterialPropertyValue': []}
    seen = set()
    for row in material3d_rows:
        kind, link = classify(row['name'])
        if kind != 'link':
            continue
        core, cond, owner = link
        srow, vrows = section_seed_rows(core, 'appearance', appearance_values(row, owner), condition=cond, model='pbr',
                                        contributed_by=owner, source='%s Material3DDefinition %s' % (owner, row['name']),
                                        provenance_id=PROV)
        if srow['name'] in seen:
            raise ValueError('two Material3D rows claim %s' % srow['name'])
        seen.add(srow['name'])
        out['MaterialSection'].append(srow)
        out['MaterialPropertyValue'].extend(vrows)
    return out


def appearance_seed_pairs(material3d_rows):
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    from materialsScience.materials_basis import MaterialsScienceMaterial
    rows = appearance_seed_rows(material3d_rows)
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, rows['MaterialsScienceMaterial']),
            ('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]


def with_core_refs(material3d_rows):
    """Copies of the Material3D seed rows with msci_material_ref / msci_condition filled for the linked ones (the
    module constants themselves are not modified: their digests feed mech's finish binding)."""
    out = []
    for row in material3d_rows:
        r = dict(row)
        kind, link = classify(r['name'])
        if kind == 'link':
            r['msci_material_ref'], r['msci_condition'] = link[0], link[1]
        out.append(r)
    return out
