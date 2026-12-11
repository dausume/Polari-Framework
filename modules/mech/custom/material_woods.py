"""
@module mech.custom.material_woods

Clear-wood species as core materials (bpc-3, 2026-12-11), so veneer plies can read orthotropic constants through
material_view. Source: USDA Forest Products Laboratory, Wood Handbook, FPL-GTR-282 (2021), Chapter 5 "Mechanical
properties of wood" (Senalik & Farber), a US government work (public domain), read from the chapter PDF on
2026-12-11.

Directions follow material_view's wood keys: L longitudinal (along the grain), R radial, T tangential; a rotary-cut
veneer lies in the L-T plane, so a veneer ply reads E1 = E_L, E2 = E_T, G12 = G_LT, nu12 = mu_LT.

What is cited and what is derived:
- Table 5-3a gives E_L from a centre-loaded bending test (span / depth 14), which includes shear deflection; its
  footnote c says the value can be increased by 10 % to correct for that. The bending value is held as
  flexuralModulus (cited); youngsModulus:L = 1.10 x that (derived, the footnote's correction).
- Table 5-1 gives E_T, E_R, G_LR, G_LT, G_RT as ratios to E_L, so those moduli are derived (ratio x E_L).
- Table 5-2 Poisson's ratios and Table 5-3a modulus of rupture are cited.
- Thermal expansion along the grain is the ch. 4 range for ovendry wood of any species (cited, as a range); it is
  not used for moist wood, where the handbook says moisture movement dominates.
- Density at 12 % MC = specific gravity (ovendry weight, volume at 12 % MC; Table 5-3a footnote b) x 1000 x 1.12 (the
  water mass at 12 % MC), derived.
All values are for small clear specimens at about 12 % moisture content: real veneer (lathe checks, grain angle,
moisture) differs, which the CLT estimate says.
"""
from mech.custom.material_core import V

WHB = 'USDA FPL Wood Handbook FPL-GTR-282 (2021), ch. 5 (Senalik & Farber), doi:10.2737/FPL-GTR-282'
WHB4 = ('USDA FPL Wood Handbook FPL-GTR-282 (2021), ch. 4 "Moisture relations and physical properties of wood" '
        '(Glass & Zelinka), section "Coefficient of Thermal Expansion"')
#: ch. 4: ovendry wood parallel to the grain, any species (independent of specific gravity and species)
CTE_L_OVENDRY = (3.1e-6, 4.5e-6)
MOISTURE_DOMINATES = ('Wood Handbook ch. 4: unless the wood is very dry (about 3-4 % MC or less), moisture-driven '
                      'shrinkage or swelling exceeds thermal expansion, even along the grain')
WHB13 = ('USDA FPL Wood Handbook FPL-GTR-282 (2021), ch. 13 "Drying and control of moisture content and dimensional '
         'changes", Table 13-5 dimensional change coefficients')
#: ch. 4 "Longitudinal shrinkage": green to ovendry 0.1-0.2 % for most species; spread over the 30 % fibre saturation
#: point the ch. 13 coefficients assume (straight line), per 1 % MC. Not for reaction or juvenile wood (up to 2 %).
DCC_L = (0.1 / 100 / 30, 0.2 / 100 / 30)
#: Table 13-5 (CR radial, CT tangential), per 1 % MC change, dimension at 10 % MC, valid 6-14 % MC
DCC = {'birch-yellow': (0.00256, 0.00338), 'pine-loblolly': (0.00165, 0.00259), 'maple-sugar': (0.00165, 0.00353)}
TAGS = ['wood', 'bio', 'mech', 'veneer-species']

#: (name, display, aliases, Table 5-3a 12 % row: SG, MOR kPa, MOE MPa,
#:  Table 5-1 ratios: ET/EL, ER/EL, GLR/EL, GLT/EL, GRT/EL,
#:  Table 5-2 Poisson: LR, LT, RT, TR, RL, TL)
#: None = the handbook gives no value (a dash): never filled from another species. The set is the starter set of
#: plants wanted anyway (Dustin 2026-12-11), not a species catalogue.
SPECIES = [
    ('birch-yellow', 'Yellow birch (Betula alleghaniensis), clear wood at 12 % MC', ['yellow-birch'],
     (0.62, 114000.0, 13900.0), (0.050, 0.078, 0.074, 0.068, 0.017), (0.426, 0.451, 0.697, 0.426, 0.043, 0.024)),
    # Table 5-2 gives no mu_RL / mu_TL for loblolly (dashes)
    ('pine-loblolly', 'Loblolly pine (Pinus taeda), clear wood at 12 % MC', ['loblolly-pine', 'southern-pine-loblolly'],
     (0.51, 88000.0, 12300.0), (0.078, 0.113, 0.082, 0.081, 0.013), (0.328, 0.292, 0.382, 0.362, None, None)),
    # sugar (hard) maple: Table 5-1 gives no G_RT (dash)
    ('maple-sugar', 'Sugar maple (Acer saccharum), clear wood at 12 % MC', ['sugar-maple', 'hard-maple', 'rock-maple'],
     (0.63, 109000.0, 12600.0), (0.065, 0.132, 0.111, 0.063, None), (0.424, 0.476, 0.774, 0.349, 0.065, 0.037)),
]


def _sections(sg, mor_kpa, moe_mpa, ratios, poisson, dcc=None):
    et, er, glr, glt, grt = ratios or (None,) * 5
    EL = 1.10 * moe_mpa * 1e6                         # Pa, footnote c shear correction
    der = 'derived: %s x E_L (Table 5-1 ratio); E_L = 1.10 x the Table 5-3a bending MOE (footnote c)'
    elastic = [
        V('flexuralModulus', moe_mpa * 1e6, direction='L', source=WHB + ', Table 5-3a (12 % MC; centre-loaded bending, '
          'span / depth 14, includes shear deflection)'),
        V('youngsModulus', EL, direction='L', basis='derived',
          source=WHB + ', Table 5-3a footnote c: bending MOE + 10 % to correct for shear deflection'),
    ] + [V(prop, ratio * EL, direction=d, basis='derived', source=WHB + ', ' + der % '%s %.3f' % (label, ratio))
         for prop, d, label, ratio in (('youngsModulus', 'T', 'E_T/E_L', et), ('youngsModulus', 'R', 'E_R/E_L', er),
                                       ('shearModulus', 'LR', 'G_LR/E_L', glr), ('shearModulus', 'LT', 'G_LT/E_L', glt),
                                       ('shearModulus', 'RT', 'G_RT/E_L', grt))
         if ratio is not None] \
        + [V('poissonsRatio', mu, direction=d, source=WHB + ', Table 5-2 (12 % MC)')
           for d, mu in zip(('LR', 'LT', 'RT', 'TR', 'RL', 'TL'), poisson or ()) if mu is not None]
    return [
        ('physical', '', '', [V('density', sg * 1000.0 * 1.12, basis='derived',
                                source=WHB + ', Table 5-3a specific gravity %.2f (ovendry weight, volume at 12 %% MC) x '
                                             '1000 x 1.12' % sg)]),
        ('elastic', '', 'orthotropic', elastic),
        ('thermal', '', '', [V('thermalExpansion', low=CTE_L_OVENDRY[0], high=CTE_L_OVENDRY[1], direction='L',
                               source=WHB4 + ': ovendry wood parallel to the grain, hardwoods and softwoods',
                               note='ovendry only. ' + MOISTURE_DOMINATES)]),
        ('physical', 'moisture-6-14', '', ([] if not dcc else [
            V('moistureExpansion', dcc[0], direction='R', source=WHB13 + ' (CR)',
              note='per 1 % MC change, dimension at 10 % MC, straight line; 6-14 % MC only'),
            V('moistureExpansion', dcc[1], direction='T', source=WHB13 + ' (CT)',
              note='per 1 % MC change, dimension at 10 % MC, straight line; 6-14 % MC only')]) + [
            V('moistureExpansion', low=DCC_L[0], high=DCC_L[1], direction='L', basis='derived',
              source=WHB4 + ', "Longitudinal shrinkage" (green to ovendry 0.1-0.2 % for most species) / 30 % MC '
                            '(the fibre saturation point ch. 13 Table 13-5 assumes)',
              note='straight-line spread; reaction or juvenile wood shrinks up to 2 %, ten times more')]),
        ('strength', '', '', [V('flexuralStrength', mor_kpa * 1e3, direction='L',
                                source=WHB + ', Table 5-3a modulus of rupture (12 % MC)')]),
    ]


def wood_new_materials():
    """NEW_MATERIALS-shaped entries for clear-wood species (bpc-3)."""
    out = []
    for name, display, aliases, (sg, mor, moe), ratios, poisson in SPECIES:
        out.append(dict(name=name, display_name=display, kind='pure', category='structural', aliases=aliases, tags=TAGS,
                        description='Clear wood at about 12 % moisture content, orthotropic (L / R / T). ' + WHB + '.',
                        axes='L along the grain, R radial, T tangential; rotary veneer lies in L-T',
                        sections=_sections(sg, mor, moe, ratios, poisson, DCC.get(name))))
    return out
