"""
@module mech.custom.material_appearance

mat-3 (MATERIALS_UNIFICATION_PLAN): mech's finish and rendering data in the ONE material model.

* Finishes (mech.custom.material_finish_binding.resolve_render): brushed / polished for aluminium 6061 and 304
  stainless, anodised-black for 6061. Each becomes an 'appearance' section of the core material with the finish as
  its condition ("anthracite = finish", as KH 8 already does). Values are read FROM resolve_render, never copied by
  hand: colour -> baseColorSrgb (channel / 255), metalness -> metallic, roughness, the procedural texture's name ->
  renderTextureRef. Basis 'knob': resolve_render says they are an illustrative PBR approximation, not scanned or
  calibrated. resolve_render itself is unchanged (its digests feed the binding revisions).
* Property profiles of the same binding (PROFILES: 'al6061-t6-reference', 'ss304-annealed-reference') are cited
  literature scenarios; they become physical / elastic / thermal sections under condition = the profile id, each value
  with its own cited source. The registry prior in the default state is not overwritten (the binding's own rule).
* RenderingMaterial (mech) has no seeded rows (its rows come from an assembly package's appearance/materials.json at
  run time). `rendering_material_sections(row)` gives the appearance section such a row maps to (condition = the
  RenderingMaterial name); its material_option_ref already resolves to the core through MechMaterialOption.
  msci_material_ref, so the row keeps pointing at the core material without a new field.
"""
import json

from materialsScience.material_appearance import hex_to_srgb

PROV = 'mat-3-appearance-mech'
FINISHES = [('al_6061', 'brushed'), ('al_6061', 'polished'), ('al_6061', 'anodised-black'),
            ('stainless_a2_a4', 'brushed'), ('stainless_a2_a4', 'polished')]
FINISH_SOURCE = ('mech.custom.material_finish_binding.resolve_render(%r, %r): illustrative PBR approximation, '
                 'not scanned or calibrated')


def _core(option):
    from mech.custom.material_core import CORE_NAMES
    return CORE_NAMES[option]


def finish_values(option, finish):
    from mech.custom.material_finish_binding import resolve_render
    r = resolve_render(option, finish)
    if r['fallback']:
        raise ValueError('%s / %s is not a supported finish' % (option, finish))
    m, src = r['material'], FINISH_SOURCE % (option, finish)
    note = '; '.join(filter(None, [r['limits'], 'coating registry ref: %s' % r['finish_registry_ref'] if r['finish_registry_ref'] else '']))

    def V(prop, **kw):
        return dict(property=prop, basis='knob', is_prior=False, source=src, notes=note, **kw)
    out = [V('baseColorSrgb', kind='text', text_value=json.dumps(hex_to_srgb(m['color']))),
           V('metallic', kind='value', value=float(m['metalness'])), V('roughness', kind='value', value=float(m['roughness']))]
    if r['texture']:
        out.append(V('renderTextureRef', kind='text', text_value=r['texture']['name']))
    return out


def profile_sections(profile_ref):
    """(section, condition, model, values) for one cited property profile."""
    from mech.custom.material_finish_binding import PROFILES
    p = PROFILES[profile_ref]
    note = '%s %s; %s' % (p['label'], p['basis'], p['qualification'])

    def V(prop, key, cond):
        return dict(property=prop, kind='value', value=float(p[key]), basis='cited', is_prior=False, source=p['sources'][key],
                    notes=note, conditions=cond)
    t = {'temperature_c': p['elastic_temperature_c']}
    return [('physical', profile_ref, '', [V('density', 'density_kg_m3', t)]),
            ('elastic', profile_ref, 'isotropic', [V('youngsModulus', 'youngs_modulus_pa', t), V('poissonsRatio', 'poisson_ratio', t)]),
            ('thermal', profile_ref, '', [V('thermalExpansion', 'alpha_per_k', {'temperature_range_c': p['thermal_interval_c']})])]


def rendering_material_sections(row):
    """A RenderingMaterial row (dict or object) -> (core material, section seed row, value rows), or None when its
    material_option_ref is empty (an unresolved render material is never a new physical material)."""
    from materialsScience.material_view import section_seed_rows
    g = (lambda k: row.get(k)) if isinstance(row, dict) else (lambda k: getattr(row, k, None))
    opt = g('material_option_ref')
    if not opt:
        return None
    surface = json.loads(g('blender_surface_json') or '{}')
    src = 'mech RenderingMaterial %s (%s, %s)' % (g('name'), g('color_origin'), g('qualification'))

    def V(prop, **kw):
        return dict(property=prop, basis='knob', is_prior=False, source=src, **kw)
    vals = []
    if 'base_color_srgb' in surface:
        vals.append(V('baseColorSrgb', kind='text', text_value=json.dumps(surface['base_color_srgb'])))
    for k, prop in (('metallic', 'metallic'), ('roughness', 'roughness'), ('transmission', 'transmission'), ('ior', 'indexOfRefraction')):
        if isinstance(surface.get(k), (int, float)):
            vals.append(V(prop, kind='value', value=float(surface[k])))
    core = _core(opt)
    srow, vrows = section_seed_rows(core, 'appearance', vals, condition=g('name'), model='pbr', contributed_by='mech',
                                    source=src, provenance_id=PROV)
    return core, srow, vrows


def appearance_seed_rows():
    from materialsScience.material_view import section_seed_rows
    from mech.custom.material_finish_binding import PROFILES
    out = {'MaterialSection': [], 'MaterialPropertyValue': []}
    for option, finish in FINISHES:
        srow, vrows = section_seed_rows(_core(option), 'appearance', finish_values(option, finish), condition=finish,
                                        model='pbr', contributed_by='mech', source=FINISH_SOURCE % (option, finish),
                                        provenance_id=PROV)
        out['MaterialSection'].append(srow)
        out['MaterialPropertyValue'].extend(vrows)
    for ref, p in sorted(PROFILES.items()):
        for section, cond, model, values in profile_sections(ref):
            srow, vrows = section_seed_rows(_core(p['material_option_ref']), section, values, condition=cond, model=model,
                                            contributed_by='mech', source='mech.custom.material_finish_binding.PROFILES[%r]' % ref,
                                            provenance_id=PROV)
            out['MaterialSection'].append(srow)
            out['MaterialPropertyValue'].extend(vrows)
    return out


def appearance_seed_pairs():
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    rows = appearance_seed_rows()
    return [('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]
