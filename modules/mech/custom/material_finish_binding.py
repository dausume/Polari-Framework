"""Opt-in material/finish adapter; no canonical registry or geometry mutation.

Profiles are explicit literature scenarios, not a certificate for a purchased
part. Rendering uses existing SimSpace PBR rows; it does not infer physics.
"""
import copy
import hashlib
import json
import math
from pathlib import Path

VERSION = 'material-finish-binding-1'
ROOT = Path(__file__).resolve().parents[3]
NIST = 'https://nvlpubs.nist.gov/nistpubs/Legacy/NSRDS/nbsnsrds61p5.pdf'
HYDRO = 'https://www.hydro.com/globalassets/01-products--services/extruded-profiles/americas/ena-resources/alloy-data-sheets/hydro_2019_data_sheet_6061.pdf'
BSSA = 'https://bssa.org.uk/bssa_articles/structural-design-of-stainless-steel/'

PROFILES = {
    'al6061-t6-reference': {
        'material_option_ref': 'al_6061', 'label': '6061-T6 aluminium',
        'density_kg_m3': 2710., 'youngs_modulus_pa': 68.9e9,
        'poisson_ratio': .350, 'alpha_per_k': 23.58e-6,
        'sources': {'density_kg_m3': NIST, 'youngs_modulus_pa': NIST,
                    'poisson_ratio': NIST, 'alpha_per_k': HYDRO},
        'basis': 'NBS 61 Part V table 2(SI), median values, PDF page 18; '
                 'Hydro 2019 p2 alpha 13.1e-6/F converted by 1.8. '
                 'Explicit profile differs from uncited registry prior; not overwritten.',
    },
    'ss304-annealed-reference': {
        'material_option_ref': 'stainless_a2_a4', 'label': '304 stainless steel',
        'density_kg_m3': 7900., 'youngs_modulus_pa': 200e9,
        'poisson_ratio': .3, 'alpha_per_k': 16e-6,
        'sources': {k: BSSA for k in ('density_kg_m3', 'youngs_modulus_pa',
                                    'poisson_ratio', 'alpha_per_k')},
        'basis': 'BSSA room-temperature annealed 304/1.4301; nu is recommended '
                 'design approximation. Specific 304 scenario, not all A2/A4 hardware.',
    },
}
for _p in PROFILES.values():
    _p['constitutive_model'] = 'homogeneous-isotropic-small-strain-linear-elastic'
    _p['elastic_temperature_c'] = 20.
    _p['thermal_interval_c'] = [20., 100.]
    _p['qualification'] = 'literature reference scenario; not measured or strength-certified'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(name + ' must be finite and positive')
    return value


def resolve_profile(material_option_ref, profile_ref):
    registry = json.loads((Path(__file__).parent / 'registry/materials_registry.json').read_text())
    known = {r['id'] for r in registry['materials']}
    if material_option_ref not in known:
        raise ValueError('Unknown MechMaterialOption')
    if profile_ref not in PROFILES:
        raise ValueError('Unsupported property profile; no silent material substitution')
    profile = copy.deepcopy(PROFILES[profile_ref])
    if profile['material_option_ref'] != material_option_ref:
        raise ValueError('Profile does not belong to selected material')
    for key in ('density_kg_m3', 'youngs_modulus_pa', 'alpha_per_k'):
        positive(profile[key], key)
    if not -1 < profile['poisson_ratio'] < .5:
        raise ValueError('Invalid isotropic Poisson ratio')
    return profile


def resolve_render(material_option_ref, finish_ref):
    from simSpace3D.seed_data import SEED_MATERIALS_3D, SEED_TEXTURES_3D
    base = copy.deepcopy(next(x for x in SEED_MATERIALS_3D if x['name'] == 'metal-steel'))
    texture = None
    supported = material_option_ref in ('al_6061', 'stainless_a2_a4')
    allowed = finish_ref in ('brushed', 'polished') or (finish_ref == 'anodised-black' and material_option_ref == 'al_6061')
    fallback = not (supported and allowed)
    if fallback:
        base.update(color='#ff00ff', metalness=0., roughness=.5)
    elif finish_ref == 'anodised-black':
        base.update(color='#161c24', metalness=0., roughness=.42)
    else:
        base.update(color='#d5d9df' if material_option_ref == 'al_6061' else '#9e9e9e',
                    metalness=.9, roughness=.4 if finish_ref == 'brushed' else .12)
        if finish_ref == 'brushed':
            texture = copy.deepcopy(next(x for x in SEED_TEXTURES_3D if x['name'] == 'brushed-stripes'))
            # Preserve the existing procedural generator, with subtle illustrative
            # albedo variation rather than the stock high-contrast demo stripes.
            texture['procedural_params_json'] = json.dumps(
                {'colorA': '#f0f1f2', 'colorB': '#e3e5e8', 'stripes': 48}, sort_keys=True)
            texture['name'] = 'brushed-stripes-subtle-' + digest(texture)[:12]
    base.update(name='material-preview-' + digest([material_option_ref, finish_ref, base, texture])[:16],
                map_texture_ref=texture['name'] if texture else '', emissive='#000000',
                emissive_intensity=0., opacity=1., transparent=False, double_sided=False,
                flat_shading=False, wireframe=False)
    return {'material': base, 'texture': texture, 'fallback': fallback,
            'finish_registry_ref': 'anodise' if finish_ref == 'anodised-black' and not fallback else None,
            'status': 'unsupported finish: magenta fallback' if fallback else 'illustrative PBR approximation',
            'source': 'simSpace3D/seed_data.py: metal-steel and brushed-stripes; explicit finish overrides',
            'license': 'Repository GPL-3.0 LICENSE; procedural configuration, no external image assets',
            'limits': 'Not scanned or calibrated. No measured roughness, coating thickness, '
                      'spectral optics, anisotropic BRDF or contact friction. '
                      'Anodised-black is an opaque dielectric approximation, not a layered coating model.'}


def binding(geometry_revision, material_option_ref, profile_ref, finish_ref, simulation_inputs):
    if not isinstance(geometry_revision, str) or len(geometry_revision) != 64 or any(c not in '0123456789abcdef' for c in geometry_revision):
        raise ValueError('Expected pinned geometry SHA256')
    physical = resolve_profile(material_option_ref, profile_ref)
    render = resolve_render(material_option_ref, finish_ref)
    return {'schema': 'polari.material-finish-binding.v1', 'adapter': VERSION,
            'geometry_revision': geometry_revision, 'material_option_ref': material_option_ref,
            'property_profile_ref': profile_ref, 'finish_ref': finish_ref,
            'physical': physical, 'render': render,
            'simulation_revision': digest([VERSION, geometry_revision, physical, simulation_inputs]),
            'render_revision': digest([VERSION, geometry_revision, material_option_ref, finish_ref, render]),
            'finish_physics_policy': 'Finish omitted only for this bulk ideal model. '
                'Any contact/thermal-boundary/coating model must include finish and its properties.'}


def spacer_reference(profile, inner_mm=3., outer_mm=7., thickness_mm=2., force_n=100.):
    """Uniform axial stress with traction-free lateral surfaces; no friction/end constraint."""
    for k, v in locals().copy().items():
        if k != 'profile': positive(v, k)
    if inner_mm >= outer_mm: raise ValueError('Bore must be smaller than outside')
    area = math.pi / 4 * (outer_mm**2 - inner_mm**2) * 1e-6
    length = thickness_mm * 1e-3
    stress = force_n / area
    strain = stress / profile['youngs_modulus_pa']
    return {'volume_mm3': area * length * 1e9, 'mass_g': area * length * profile['density_kg_m3'] * 1000,
            'force_n': force_n, 'compressive_stress_pa': stress,
            'shortening_um': strain * length * 1e6,
            'lateral_strain': profile['poisson_ratio'] * strain,
            'model': 'uniform axial compression; free lateral surfaces; ideal linear elasticity',
            'physical_fit_or_bearing_contact_verified': False}


def free_expansion(profile, length_mm, initial_c=20., final_c=40.):
    positive(length_mm, 'length_mm')
    if not all(isinstance(t, (int, float)) and not isinstance(t, bool) and math.isfinite(t)
               and 20 <= t <= 100 for t in (initial_c, final_c)):
        raise ValueError('Reference expansion limited to 20..100 C')
    return {'delta_length_um': profile['alpha_per_k'] * (final_c-initial_c) * length_mm * 1000,
            'stress_pa': 0., 'model': 'free uniform heating; constant interval-average alpha; no restraint'}
