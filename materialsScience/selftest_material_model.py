"""mat-1 / mat-6 selftest: the one material model's engine and the orthotropic FEM path, hand-computed checks.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_model
"""
import math
from types import SimpleNamespace

from materialsScience import material_view as mv
from materialsScience.engines.fem_engine import solve_elasticity_2d
from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
from materialsScience.material_vocabulary import VOCAB, canonical, merge_meaning_seeds

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _stretch(E1, E2, nu12, G12, angle, L=0.1, H=0.02, sigma=1e6, assumption='plane-stress', extra=None):
    ortho = dict(E1=E1, E2=E2, nu12=nu12, G12=G12, angle_deg=angle, **(extra or {}))
    r = solve_elasticity_2d(L, H, E1, nu12, tractions=[{'edge': 'right', 'tx': sigma}],
                            fixed_edges=[{'edge': 'left', 'dof': 'x'}], pin_rigid_body=True, refine=2,
                            include_field=True, orthotropic=ortho, assumption=assumption)
    ux = max(d[0] for d in r['tensorField']['displacement'])
    return r, ux / L                                            # average axial strain


def main():
    # --- vocabulary
    check('vocabulary: GPa and MPa spellings convert to Pa', canonical('youngs_modulus_gpa')[2] == 1e9 and canonical('youngs_modulus_mpa')[2] == 1e6)
    check('vocabulary: every key names a known section', all(v[0] in mv.SECTIONS for v in VOCAB.values()))
    merged = merge_meaning_seeds([dict(name='thermalConductivity', aliases_json='["k_eff"]')])
    tc = next(r for r in merged if r['name'] == 'thermalConductivity')
    check('meaning seeds: existing rows gain section + unit aliases, keep their aliases',
          tc['section'] == 'thermal' and 'k_eff' in tc['aliases_json'] and 'thermal_conductivity_w_mk' in tc['unit_aliases_json'])

    # --- engine on a stub tree
    srow, vrows = mv.section_seed_rows('steel-x', 'elastic', [dict(property='youngsModulus', value=200e9),
                                                              dict(property='poissonsRatio', value=0.3)], model='isotropic')
    m = SimpleNamespace(objectTables={
        'MaterialsScienceMaterial': {'steel-x': SimpleNamespace(name='steel-x', aliases_json='["sx"]', display_name='', material_kind='pure',
                                                                category='structural')},
        'MaterialSection': {srow['name']: MaterialSection(**srow)},
        'MaterialPropertyValue': {v['name']: MaterialPropertyValue(**v) for v in vrows}})
    check('resolve by alias', mv.resolve(m, 'sx').name == 'steel-x')
    fe = mv.fem_elastic(m, 'sx')
    check('fem_elastic isotropic', (fe['ok'], fe['model'], fe['E'], fe['nu']) == (True, 'isotropic', 200e9, 0.3), fe)
    check('require names the missing section', mv.require(m, 'sx', ['thermalConductivity'])[0]['section'] == 'thermal')
    check('unknown property spelling is an error, not a silent miss', _raises(lambda: mv.value(m, 'sx', 'stiffnessish')))

    # --- orthotropic FEM
    E, nu = 70e9, 0.3
    iso = solve_elasticity_2d(0.1, 0.05, E, nu, tractions=[{'edge': 'right', 'tx': 1e6}], fixed_edges=[{'edge': 'left', 'dof': 'xy'}],
                              refine=2, hole_radius=0.01)
    eq = solve_elasticity_2d(0.1, 0.05, E, nu, tractions=[{'edge': 'right', 'tx': 1e6}], fixed_edges=[{'edge': 'left', 'dof': 'xy'}],
                             refine=2, hole_radius=0.01, orthotropic=dict(E1=E, E2=E, nu12=nu, G12=E / (2 * (1 + nu)), angle_deg=33))
    check('orthotropic with isotropic constants (any angle) reproduces the isotropic solve',
          abs(eq['maxVonMises']['value'] - iso['maxVonMises']['value']) / iso['maxVonMises']['value'] < 1e-9,
          (eq['maxVonMises'], iso['maxVonMises']))
    iso_pe = solve_elasticity_2d(0.1, 0.05, E, nu, tractions=[{'edge': 'right', 'tx': 1e6}], fixed_edges=[{'edge': 'left', 'dof': 'xy'}],
                                 refine=2, assumption='plane-strain')
    eq_pe = solve_elasticity_2d(0.1, 0.05, E, nu, tractions=[{'edge': 'right', 'tx': 1e6}], fixed_edges=[{'edge': 'left', 'dof': 'xy'}],
                                refine=2, assumption='plane-strain',
                                orthotropic=dict(E1=E, E2=E, E3=E, nu12=nu, nu13=nu, nu23=nu, G12=E / (2 * (1 + nu))))
    check('plane strain: orthotropic with isotropic constants matches, sigma_zz included',
          abs(eq_pe['meanStress']['szz'] - iso_pe['meanStress']['szz']) < 1e-6 * abs(iso_pe['meanStress']['szz'])
          and abs(eq_pe['maxVonMises']['value'] - iso_pe['maxVonMises']['value']) < 1e-6 * iso_pe['maxVonMises']['value'])
    E1, E2, nu12, G12 = 47e9, 7.8e9, 0.27, 2.9e9
    _, e0 = _stretch(E1, E2, nu12, G12, 0)
    _, e90 = _stretch(E1, E2, nu12, G12, 90)
    _, e45 = _stretch(E1, E2, nu12, G12, 45)
    c = s = math.sqrt(0.5)
    ex45 = 1 / (c ** 4 / E1 + s ** 4 / E2 + c * c * s * s * (1 / G12 - 2 * nu12 / E1))
    check('uniaxial along the fibres: strain = sigma / E1', abs(e0 - 1e6 / E1) / (1e6 / E1) < 0.01, (e0, 1e6 / E1))
    check('uniaxial across the fibres: strain = sigma / E2', abs(e90 - 1e6 / E2) / (1e6 / E2) < 0.01, (e90, 1e6 / E2))
    check('at 45 degrees: strain = sigma / E_x(45) (off-axis compliance)', abs(e45 - 1e6 / ex45) / (1e6 / ex45) < 0.05, (e45, 1e6 / ex45))
    bad = solve_elasticity_2d(0.1, 0.05, E, nu, tractions=[{'edge': 'right', 'tx': 1e6}], fixed_edges=[{'edge': 'left', 'dof': 'xy'}],
                              assumption='plane-strain', orthotropic=dict(E1=E1, E2=E2, nu12=nu12, G12=G12))
    check('plane strain without out-of-plane constants refuses and names them', not bad['ok'] and 'E3' in bad['error'])
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


def _raises(fn):
    try:
        fn()
    except KeyError:
        return True
    return False


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
