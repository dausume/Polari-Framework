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
TAGS = ['wood', 'bio', 'mech', 'veneer-species']

#: (name, display, aliases, Table 5-3a 12 % row: SG, MOR kPa, MOE MPa,
#:  Table 5-1 ratios: ET/EL, ER/EL, GLR/EL, GLT/EL, GRT/EL,
#:  Table 5-2 Poisson: LR, LT, RT, TR, RL, TL)
SPECIES = [
    ('birch-yellow', 'Yellow birch (Betula alleghaniensis), clear wood at 12 % MC', ['yellow-birch'],
     (0.62, 114000.0, 13900.0), (0.050, 0.078, 0.074, 0.068, 0.017), (0.426, 0.451, 0.697, 0.426, 0.043, 0.024)),
]


def _sections(sg, mor_kpa, moe_mpa, ratios, poisson):
    et, er, glr, glt, grt = ratios
    EL = 1.10 * moe_mpa * 1e6                         # Pa, footnote c shear correction
    der = 'derived: %s x E_L (Table 5-1 ratio); E_L = 1.10 x the Table 5-3a bending MOE (footnote c)'
    elastic = [
        V('flexuralModulus', moe_mpa * 1e6, direction='L', source=WHB + ', Table 5-3a (12 % MC; centre-loaded bending, '
          'span / depth 14, includes shear deflection)'),
        V('youngsModulus', EL, direction='L', basis='derived',
          source=WHB + ', Table 5-3a footnote c: bending MOE + 10 % to correct for shear deflection'),
        V('youngsModulus', et * EL, direction='T', basis='derived', source=WHB + ', ' + der % 'E_T/E_L %.3f' % et),
        V('youngsModulus', er * EL, direction='R', basis='derived', source=WHB + ', ' + der % 'E_R/E_L %.3f' % er),
        V('shearModulus', glr * EL, direction='LR', basis='derived', source=WHB + ', ' + der % 'G_LR/E_L %.3f' % glr),
        V('shearModulus', glt * EL, direction='LT', basis='derived', source=WHB + ', ' + der % 'G_LT/E_L %.3f' % glt),
        V('shearModulus', grt * EL, direction='RT', basis='derived', source=WHB + ', ' + der % 'G_RT/E_L %.3f' % grt),
    ] + [V('poissonsRatio', mu, direction=d, source=WHB + ', Table 5-2 (12 % MC)')
         for d, mu in zip(('LR', 'LT', 'RT', 'TR', 'RL', 'TL'), poisson)]
    return [
        ('physical', '', '', [V('density', sg * 1000.0 * 1.12, basis='derived',
                                source=WHB + ', Table 5-3a specific gravity %.2f (ovendry weight, volume at 12 %% MC) x '
                                             '1000 x 1.12' % sg)]),
        ('elastic', '', 'orthotropic', elastic),
        ('thermal', '', '', [V('thermalExpansion', low=CTE_L_OVENDRY[0], high=CTE_L_OVENDRY[1], direction='L',
                               source=WHB4 + ': ovendry wood parallel to the grain, hardwoods and softwoods',
                               note='ovendry only. ' + MOISTURE_DOMINATES)]),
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
                        sections=_sections(sg, mor, moe, ratios, poisson)))
    return out
