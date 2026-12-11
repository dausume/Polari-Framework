"""
@module mech.custom.material_plants

The starter plant set as core materials (Dustin 2026-12-11: "the initial variety of things we would already want like
bamboo composite, pine, maple tree, rubberwood tree, and some other unique property material plants and plants we would
already want inherently for a closed economy"; picked the same day: hemp + flax, cork oak, coconut coir, kenaf +
sugarcane bagasse). Pine and maple are clear-wood species in material_woods (Wood Handbook). This file holds the rest,
each value read from its source PDF on 2026-12-11. Every source is CC BY 4.0 (commercial use and derivatives allowed).

Sources:
  LIMA     Lima IL, Bergamo R, Bermudez KR, Moraes MLT, Garcia JN (2020) Caracterizacao das propriedades mecanicas da
           madeira de clones de Hevea brasiliensis. Scientia Forestalis 48(125):e2877, doi:10.18671/scifor.v48n125.04.
           Licence: Creative Commons Attribution. Five clones (LCB 510, RRIM 600, IAN 873, IAN 717, GT 1), 33 years,
           tested at about 12 % MC to NBR 7190 (1997); Table 2 means. Whether the trees were tapped is not stated.
  SHARMA   Sharma B, Gatoo A, Bock M, Ramage M (2015) Engineered bamboo for structural applications. Construction and
           Building Materials 81:66-73, doi:10.1016/j.conbuildmat.2015.01.077. Licence: CC BY 4.0. Table 2 (present
           study) means; commercial Moso products: scrimber (phenol formaldehyde resin, 7 % MC), laminated bamboo
           (soy-based resin sheets, laminated with polyurethane, 6 % MC); tension ASTM D143, compression and shear BS 373,
           bending BS EN 408.
  MCKAY    McKay I, Vargas J, Yang L, Felfel RM (2024) A Review of Natural Fibres and Biopolymer Composites. Materials
           17:4878, doi:10.3390/ma17194878. Licence: CC BY 4.0. Table 1 ranges (tensile strength, Young's modulus,
           elongation), single or technical fibre not stated.
  ZWAWI    Zwawi M (2021) A Review on Natural Fiber Bio-Composites, Surface Modifications and Applications. Molecules
           26:404, doi:10.3390/molecules26020404. Licence: CC BY 4.0. Table 3 (density g/cm3, moisture %).
  KUMAR    Kumar S et al. (2021) Physical and Mechanical Properties of Natural Leaf Fiber-Reinforced Epoxy Polyester
           Composites. Polymers 13:1369, doi:10.3390/polym13091369. Licence: CC BY 4.0. Table 1 (cellulose,
           hemicellulose, lignin, wt %).
  SERGI    Sergi C, Sarasini F, Tirillo J (2022) The Compressive Behavior and Crashworthiness of Cork: A Review. Polymers
           14:134, doi:10.3390/polym14010134. Licence: CC BY 4.0. Table 1 (density, thermal conductivity), Table 3
           (Gibson compressive moduli), Table 4 (Fortes Poisson's ratios, judged the more reliable by the review).

Directions: wood keys for rubberwood and cork (L along the stem = cork's axial, R radial, T tangential); material axes
for fibres and engineered bamboo (1 along the fibre / strip, 2 across it; the sources do not say radial or tangential).
Gaps stay gaps: no orthotropic constants for rubberwood or bamboo, no moduli across the fibre for fibres, no bagasse
moisture, no shear plane for rubberwood shear (so it is not held).
"""
from mech.custom.material_core import V

LIMA = 'Lima et al. (2020) Scientia Forestalis 48(125):e2877, doi:10.18671/scifor.v48n125.04 (CC BY)'
SHARMA = 'Sharma et al. (2015) Constr. Build. Mater. 81:66-73, doi:10.1016/j.conbuildmat.2015.01.077 (CC BY 4.0)'
MCKAY = 'McKay et al. (2024) Materials 17:4878, doi:10.3390/ma17194878 (CC BY 4.0), Table 1'
ZWAWI = 'Zwawi (2021) Molecules 26:404, doi:10.3390/molecules26020404 (CC BY 4.0), Table 3'
KUMAR = 'Kumar et al. (2021) Polymers 13:1369, doi:10.3390/polym13091369 (CC BY 4.0), Table 1'
SERGI = 'Sergi, Sarasini, Tirillo (2022) Polymers 14:134, doi:10.3390/polym14010134 (CC BY 4.0)'
TAGS = ['bio', 'mech', 'starter-plant']
MPA, GPA = 1e6, 1e9


def _r(lo, hi=None):
    """a (low, high) range, or one value (hi None)."""
    return (lo, lo if hi is None else hi)


# ---- fibres: (name, display, plant, density g/cm3 (ZWAWI), moisture % (ZWAWI) or None,
#               tensile MPa, modulus GPa, elongation % (MCKAY), cellulose, hemicellulose, lignin wt % (KUMAR))
FIBRES = [
    ('hemp-bast-fibre', 'Hemp bast fibre', 'Cannabis sativa', _r(1.48), _r(6.2, 12), _r(550, 900), _r(6.0, 70.0),
     _r(1.60, 4.70), _r(57, 77), _r(14, 22.4), _r(3.7, 13)),
    ('flax-bast-fibre', 'Flax bast fibre', 'Linum usitatissimum', _r(1.5), _r(1.2, 8), _r(340, 1500), _r(18.0, 80.0),
     _r(1.20, 3.20), _r(71, 81), _r(18.6, 20.6), _r(2.2, 3)),
    ('kenaf-bast-fibre', 'Kenaf bast fibre', 'Hibiscus cannabinus', _r(1.4), _r(6.2, 12), _r(223, 930), _r(1.86, 53.0),
     _r(1.50, 6.90), _r(28, 72), _r(20.3, 25), _r(8, 22.7)),
    ('coir-fibre', 'Coir (coconut husk fibre)', 'Cocos nucifera', _r(1.2, 1.5), _r(8, 11.36), _r(106, 593),
     _r(1.27, 6.00), _r(15.0, 47.0), _r(32, 47), _r(0.15, 20), _r(31, 45)),
    ('bagasse-fibre', 'Sugarcane bagasse fibre', 'Saccharum officinarum', _r(1.25), None, _r(20.0, 290),
     _r(19.7, 27.1), _r(1.10), _r(36.3, 55.2), _r(16.8, 24.7), _r(18.14, 25.3)),
]


def _v(prop, rng, scale, **kw):
    lo, hi = rng
    return V(prop, lo * scale, **kw) if lo == hi else V(prop, low=lo * scale, high=hi * scale, **kw)


def _fibre(name, display, plant, rho, mc, ft, E, el, cel, hem, lig):
    note = 'review range across studies; single or technical fibre not stated'
    phys = [_v('density', rho, 1000.0, source=ZWAWI, note='printed in g/cm3'),
            _v('celluloseContent', cel, 1.0, source=KUMAR), _v('hemicelluloseContent', hem, 1.0, source=KUMAR),
            _v('ligninContent', lig, 1.0, source=KUMAR)]
    if mc:
        phys.append(_v('moistureContent', mc, 1.0, source=ZWAWI))
    return dict(name=name, display_name='%s (%s)' % (display, plant), kind='pure', category='filler', aliases=[],
                tags=TAGS + ['fibre'], description='Plant fibre, along the fibre axis (1). ' + MCKAY + '.',
                axes='1 along the fibre', sections=[
                    ('physical', '', '', phys),
                    ('elastic', '', 'transversely-isotropic', [_v('youngsModulus', E, GPA, direction='1', source=MCKAY, note=note)]),
                    ('strength', '', '', [_v('tensileStrength', ft, MPA, direction='1', source=MCKAY, note=note),
                                          _v('elongationAtBreak', el, 1.0, direction='1', source=MCKAY, note=note)])])


def _rubberwood():
    t2 = LIMA + ', Table 2 (mean of five clones, about 12 % MC, NBR 7190)'
    return dict(name='rubberwood', display_name='Rubberwood (Hevea brasiliensis), clear wood at about 12 % MC',
                kind='pure', category='structural', aliases=['hevea', 'rubber-tree-wood', 'parawood'],
                tags=TAGS + ['wood', 'veneer-species'],
                description='Latex tree; the wood is used after the latex cycle. ' + LIMA + '.',
                axes='L along the grain, R radial, T tangential', sections=[
                    ('physical', '', '', [V('density', 610.0, source=t2,
                                            note='apparent density at 12 % MC, printed 0.61 g/cm3')]),
                    ('elastic', '', 'orthotropic', [
                        V('flexuralModulus', 10043 * MPA, direction='L', source=t2,
                          note='static bending modulus as measured; not converted to E_L (the Wood Handbook +10 % '
                               'applies to its own test). R / T / shear constants: no CC BY source found')]),
                    ('strength', '', '', [
                        V('flexuralStrength', 75.76 * MPA, direction='L', source=t2),
                        V('compressiveStrength', 43.23 * MPA, direction='L', source=t2,
                          note='compression parallel to grain, 2 x 2 x 3 cm')])])


def _bamboo(name, display, rho, mc, fck, fcp, ftk, ftp, sk, fb, Eb, how):
    t2 = SHARMA + ', Table 2'
    fbv = _v('flexuralStrength', fb, MPA, direction='1', source=t2)
    ebv = _v('flexuralModulus', Eb, GPA, direction='1', source=t2,
             note='four-point bending, BS EN 408' + ('; range over the two strip orientations' if Eb[0] != Eb[1] else ''))
    return dict(name=name, display_name=display, kind='composite', category='composite', aliases=[],
                tags=TAGS + ['bamboo', 'engineered'], description='%s. Moso bamboo (Phyllostachys pubescens). %s.' % (how, SHARMA),
                axes='1 along the strips, 2 across them', sections=[
                    ('physical', '', '', [V('density', rho, source=t2),
                                          V('moistureContent', mc, source=SHARMA + ', section 2')]),
                    ('elastic', '', 'orthotropic', [ebv]),
                    ('strength', '', '', [
                        V('compressiveStrength', fck * MPA, direction='1', source=t2),
                        V('compressiveStrength', fcp * MPA, direction='2', source=t2),
                        V('tensileStrength', ftk * MPA, direction='1', source=t2),
                        V('tensileStrength', ftp * MPA, direction='2', source=t2),
                        V('shearStrength', sk * MPA, direction='12', source=t2, note='BS 373'), fbv])])


def _cork():
    return dict(name='cork', display_name='Natural cork (Quercus suber bark)', kind='pure', category='structural',
                aliases=['cork-oak-bark'], tags=TAGS + ['cellular'],
                description='Bark of the cork oak, harvested without felling. Near-zero Poisson ratio between the '
                            'radial and non-radial directions. ' + SERGI + '.',
                axes='R radial (through the bark), L axial (along the stem), T tangential', sections=[
                    ('physical', '', '', [V('density', low=120.0, high=400.0, source=SERGI + ', Table 1',
                                            note='Table 1 prints 120-240 [ref 10] and 200-400 [ref 11]; held as the '
                                                 'span of both')]),
                    ('thermal', '', '', [V('thermalConductivity', 0.045, source=SERGI + ', Table 1 [refs 14, 15]')]),
                    # small-strain compression: Gibson's moduli (mean +- SD), Fortes's Poisson ratios
                    ('elastic', 'compression', 'orthotropic', [
                        V('youngsModulus', 20 * MPA, direction='R', source=SERGI + ', Table 3 (Gibson)',
                          note='compressive modulus 20 +- 7 MPa; other authors in the table give about 8-26 MPa'),
                        V('youngsModulus', 13 * MPA, direction='L', source=SERGI + ', Table 3 (Gibson)',
                          note='axial, 13 +- 5 MPa'),
                        V('youngsModulus', 13 * MPA, direction='T', source=SERGI + ', Table 3 (Gibson)',
                          note='13 +- 5 MPa'),
                    ] + [V('poissonsRatio', mu, direction=d, source=SERGI + ', Table 4 (Fortes)',
                           note='%s: first letter loaded, second transverse; the two non-radial directions taken as '
                                'equivalent; low strain (near zero at 5-8 %%, negative beyond)' % lab)
                         for d, mu, lab in (('RL', 0.097, 'R/NR'), ('RT', 0.097, 'R/NR'), ('LR', 0.064, 'NR/R'),
                                            ('TR', 0.064, 'NR/R'), ('LT', 0.26, 'NR/NR'), ('TL', 0.26, 'NR/NR'))])])


def plant_new_materials():
    """NEW_MATERIALS-shaped entries for the starter plant set (besides the material_woods species)."""
    return ([_rubberwood(),
             _bamboo('bamboo-laminated', 'Laminated bamboo (Moso strips, glued)', 686.0, 6.0, 77, 22, 90, 2, 16,
                     _r(77, 83), _r(11, 13), 'Strips planed and laminated: soy-based resin in the sheets, '
                                             'polyurethane between sheets (not binderless)'),
             _bamboo('bamboo-scrimber', 'Bamboo scrimber (strand-woven, densified)', 1163.0, 7.0, 86, 37, 120, 3, 15,
                     _r(119), _r(13), 'Crushed fibre bundles, resin-impregnated and hot-pressed: phenol formaldehyde '
                                      '(not binderless)'),
             _cork()]
            + [_fibre(*f) for f in FIBRES])
