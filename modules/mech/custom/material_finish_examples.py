"""Reproducible references and existing FEM solver runs; writes an offline packet."""
import argparse
import copy
import json
import math
from pathlib import Path
import numpy as np
import skfem
from materialsScience.engines.fem_engine import solve_elasticity_2d, _mesh_rectangle_with_hole, _edge_predicate
from mech.custom.material_finish_binding import (
    PROFILES, binding, digest, free_expansion, resolve_profile, spacer_reference,
)


def run(output, fixture):
    output.mkdir(parents=True, exist_ok=True)
    text = fixture.read_text()
    supplied = json.loads(text[text.index('{'):])
    (output / 'spacer-preview.json').write_text(json.dumps(supplied['preview']))
    plate = dict(schema='polari.compact-part.v1', family='drilled-plate', units='mm',
                 parameters=dict(width_mm=40., height_mm=20., thickness_mm=2.),
                 features=[dict(id='mounting-hole-A', kind='through-hole', x_mm=0., y_mm=0., diameter_mm=4.)])
    # Local example digest only; do not impersonate the lead's normalization API revision.
    plate_revision = digest(plate)
    inputs = dict(model='existing FEM plane-stress; homogeneous isotropic linear elasticity',
                  solver='scikit-fem '+skfem.__version__, total_force_n=40., nominal_traction_pa=1e6,
                  load_policy='traction normalized by meshed right boundary length and 2mm thickness',
                  fixed_edges=[dict(edge='left', dof='x')], pin_rigid_body=True,
                  refines=[2, 4, 8], temperature_c=20.)
    report = dict(schema='polari.material-examples.v1', plate_recipe=plate,
                  plate_local_recipe_digest=plate_revision, geometry_identity_basis='local recipe hash; not API-normalized',
                  spacer_geometry_revision=supplied['preview']['revision'],
                  inputs=inputs, plate_force_n=40., cases={}, checks=[], limits=[
                      'No contact, plasticity, fatigue, fracture, preload, anisotropy or assembly fit.',
                      'Plate is a 2D plane-stress approximation, not a 3D bolt-bearing model.',
                      'Property profiles are reference scenarios, not purchased-part certificates.',
                      'Finish has no physical effect in the chosen bulk models; other models may require it.'])
    def check(label, passed):
        if not passed: raise AssertionError(label)
        report['checks'].append(label)
        print('PASS', label, flush=True)
    for name, raw in PROFILES.items():
        p = resolve_profile(raw['material_option_ref'], name)
        bind = binding(plate_revision, raw['material_option_ref'], name, 'brushed', inputs)
        solid = solve_elasticity_2d(width=.04, height=.02, youngs_modulus=p['youngs_modulus_pa'],
                    poisson_ratio=p['poisson_ratio'], tractions=[dict(edge='right', tx=1e6)],
                    fixed_edges=[dict(edge='left', dof='x'), dict(edge='bottom', dof='y')],
                    refine=3, include_field=True)
        check(name+' unperforated reference solved', solid.get('ok'))
        nodes = np.asarray(solid['tensorField']['nodes'])
        disp = np.asarray(solid['tensorField']['displacement'])
        expected = nodes * [1e6/p['youngs_modulus_pa'], -p['poisson_ratio']*1e6/p['youngs_modulus_pa']]
        error = np.max(np.abs(disp-expected))/np.max(np.abs(expected))
        check(name+' FEM agrees with exact uniaxial displacement <1e-8 relative', error < 1e-8)
        check(name+' same traction gives 1MPa stress <1e-8 relative', abs(solid['meanStress']['sxx']/1e6-1) < 1e-8)
        levels = []
        for refine in (2, 4, 8):
            mesh = _mesh_rectangle_with_hole(.04, .02, .002, (.02, .01), refine)
            facets = mesh.facets[:, mesh.facets_satisfying(_edge_predicate('right', .04, .02))]
            loaded_length = float(np.linalg.norm(mesh.p[:, facets[1]]-mesh.p[:, facets[0]], axis=0).sum())
            traction = 40 / (.002 * loaded_length)
            result = solve_elasticity_2d(width=.04, height=.02, hole_radius=.002,
                    youngs_modulus=p['youngs_modulus_pa'], poisson_ratio=p['poisson_ratio'],
                    tractions=[dict(edge='right', tx=traction)], fixed_edges=inputs['fixed_edges'],
                    pin_rigid_body=True, refine=refine, include_field=True)
            check(name+f' hole plate refine {refine} solved', result.get('ok'))
            xy = np.asarray(result['tensorField']['nodes'])
            u = np.asarray(result['tensorField']['displacement'])
            levels.append(dict(refine=refine, elements=result['elementCount'],
                               actual_traction_pa=traction, loaded_edge_length_m=loaded_length,
                               integrated_force_n=traction*loaded_length*.002,
                               mean_right_extension_um=float(u[np.isclose(xy[:, 0], .04), 0].mean()*1e6),
                               peak_vm_mpa=result['maxVonMises']['value']/1e6))
        (output / (name+'-fem.json')).write_text(json.dumps(result))
        change = abs(levels[-1]['mean_right_extension_um']/levels[-2]['mean_right_extension_um']-1)
        peak_change = abs(levels[-1]['peak_vm_mpa']/levels[-2]['peak_vm_mpa']-1)
        check(name+' right-edge displacement refinement change <2%', change < .02)
        # Record peak change without implying a converged peak from displacement alone.
        volume = (40*20-math.pi*2**2)*2
        report['cases'][name] = dict(binding=bind, spacer=spacer_reference(p),
                    plate_mass_g=volume*1e-9*p['density_kg_m3']*1000,
                    thermal_40mm_20_to_40c=free_expansion(p, 40), plate_refinement=levels,
                    displacement_last_change_fraction=change, peak_last_change_fraction=peak_change,
                    peak_convergence_qualification='reported mesh sequence; not an error bound',
                    exact_uniaxial_relative_error=float(error))
    al = report['cases']['al6061-t6-reference']; ss = report['cases']['ss304-annealed-reference']
    check('stainless is heavier for identical geometry', ss['plate_mass_g'] > al['plate_mass_g'])
    check('aluminium shortens more under identical spacer load', al['spacer']['shortening_um'] > ss['spacer']['shortening_um'])
    check('spacer shortening ratio equals inverse Young modulus ratio',
          math.isclose(al['spacer']['shortening_um']/ss['spacer']['shortening_um'], 200/68.9, rel_tol=1e-12))
    check('aluminium plate extends more under identical applied force',
          al['plate_refinement'][-1]['mean_right_extension_um'] > ss['plate_refinement'][-1]['mean_right_extension_um'])
    check('aluminium free expansion larger at same temperature rise',
          al['thermal_40mm_20_to_40c']['delta_length_um'] > ss['thermal_40mm_20_to_40c']['delta_length_um'])
    a = al['binding']
    b = binding(plate_revision, 'al_6061', 'al6061-t6-reference', 'anodised-black', inputs)
    check('finish change preserves geometry and bulk simulation revision',
          a['geometry_revision'] == b['geometry_revision'] and a['simulation_revision'] == b['simulation_revision'])
    check('finish change invalidates rendering revision', a['render_revision'] != b['render_revision'])
    changed = dict(inputs, total_force_n=80.)
    c = binding(plate_revision, 'al_6061', 'al6061-t6-reference', 'brushed', changed)
    check('load change invalidates simulation but not rendering',
          a['simulation_revision'] != c['simulation_revision'] and a['render_revision'] == c['render_revision'])
    fallback = binding(plate_revision, 'al_6061', 'al6061-t6-reference', 'unknown-finish', inputs)
    check('unknown finish uses visible magenta fallback', fallback['render']['fallback'] and fallback['render']['material']['color']=='#ff00ff')
    for label, call in [
        ('wrong material/profile rejected', lambda: resolve_profile('al_6061', 'ss304-annealed-reference')),
        ('unsupported polymer physics rejected', lambda: resolve_profile('pom', 'unqualified-polymer')),
        ('invalid spacer rejected', lambda: spacer_reference(PROFILES['al6061-t6-reference'], inner_mm=8)),
        ('NaN force rejected', lambda: spacer_reference(PROFILES['al6061-t6-reference'], force_n=float('nan'))),
        ('thermal extrapolation rejected', lambda: free_expansion(PROFILES['al6061-t6-reference'], 40, final_c=500)),
    ]:
        try: call()
        except ValueError: check(label, True)
        else: check(label, False)
    report['appearance_examples'] = [a, ss['binding'], b, fallback]
    (output/'RESULTS.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: {'plate_mass_g': v['plate_mass_g'], 'spacer_shortening_um': v['spacer']['shortening_um'],
                            'plate_refinement': v['plate_refinement']} for k,v in report['cases'].items()}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('fixture', type=Path)
    args = parser.parse_args()
    run(args.output, args.fixture)
