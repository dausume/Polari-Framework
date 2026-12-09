"""
@module mech.custom.material_printing

dma-8 (EMBEDDED_PLAN_SET_REVIEW_R1 R-16; the printing part of mat-4): printing-process facts in the ONE material model.

* `process@fdm-print` values for pla / petg / abs, migrated from the printable reference classes
  (materials_science/objects/referenceMaterials/threeDimensionalPrintable/{pla,petg,abs}.py). The classes stay as they
  are. CLASS_DEFAULTS is a literal copy of their constructor defaults (mech names other modules, it does not import
  them); material_printing_selftest proves the copy and the converted values equal the class attributes.
  The classes record no source (sourceCount=0), so every migrated value is basis 'undetermined' and a prior.
* ASA: a new core material with printed conditions. Every ASA number is a prior from general knowledge, not read from
  a named datasheet in this session; each says so and grades provisional until a datasheet value replaces it.
* Printed conditions for abs and asa use the same orientation knobs (material_core.PRINT_FACTORS) as pla / petg.

Values not migrated (print-quality descriptors and post-processing, not process parameters): layerAdhesion,
bridgingCapability, supportRemoval, surfaceFinish, sandable, paintable, acetoneSmoothing, annealable; filament
diameters (a sourcing form) and hygroscopic (a physical fact with no vocabulary key yet).
"""
from mech.custom.material_core import V

CLASS_PATH = 'materials_science/objects/referenceMaterials/threeDimensionalPrintable/%s.py'

# literal copy of the reference-class constructor defaults (parity-checked against the classes)
CLASS_DEFAULTS = {
    'pla': dict(cls='PLA', nozzleTempTypicalMin=190.0, nozzleTempTypicalMax=220.0, bedTempTypicalMin=20.0, bedTempTypicalMax=60.0,
                printSpeedTypicalMin=40.0, printSpeedTypicalMax=100.0, enclosureRecommended=False, dryingRecommended=False,
                dryingTempTypical=45.0, dryingTimeTypical=4.0, warpingTendency='low'),
    'petg': dict(cls='PETG', nozzleTempTypicalMin=220.0, nozzleTempTypicalMax=250.0, bedTempTypicalMin=70.0, bedTempTypicalMax=85.0,
                 printSpeedTypicalMin=30.0, printSpeedTypicalMax=70.0, enclosureRecommended=False, dryingRecommended=True,
                 dryingTempTypical=65.0, dryingTimeTypical=4.0, warpingTendency='low'),
    'abs': dict(cls='ABS', nozzleTempTypicalMin=220.0, nozzleTempTypicalMax=250.0, bedTempTypicalMin=90.0, bedTempTypicalMax=110.0,
                printSpeedTypicalMin=40.0, printSpeedTypicalMax=80.0, enclosureRecommended=True, dryingRecommended=True,
                dryingTempTypical=80.0, dryingTimeTypical=4.0, warpingTendency='high'),
}

# (canonical key, class attribute(s), vocabulary spelling whose factor converts the class unit to the canonical unit)
# a pair of attributes becomes a range; 'yes-no' turns a bool into text; 'text' copies a string.
MIGRATION = [
    ('nozzleTemperature', ('nozzleTempTypicalMin', 'nozzleTempTypicalMax'), 'nozzle_temp_c'),      # degC -> degC (x1)
    ('bedTemperature', ('bedTempTypicalMin', 'bedTempTypicalMax'), 'bed_temp_c'),                  # degC -> degC (x1)
    ('printSpeed', ('printSpeedTypicalMin', 'printSpeedTypicalMax'), 'print_speed_mm_s'),          # mm/s -> mm/s (x1)
    ('dryingTemperature', 'dryingTempTypical', 'drying_temp_c'),                                   # degC -> degC (x1)
    ('dryingTime', 'dryingTimeTypical', 'drying_time_h'),                                          # h -> s (x3600)
    ('dryingRecommended', 'dryingRecommended', 'yes-no'),
    ('enclosureRecommended', 'enclosureRecommended', 'yes-no'),
    ('warpingTendency', 'warpingTendency', 'text'),
]
MIGRATED_NOTE = ('typical value held by the reference class, which records no source (sourceCount=0): verify against the '
                 'datasheet of the filament actually used')


def fdm_process_values(material):
    """process@fdm-print V(...) entries for one of CLASS_DEFAULTS, converted to canonical units."""
    from materialsScience.material_vocabulary import canonical
    d = CLASS_DEFAULTS[material]
    src = 'materials_science reference class %s (%s), constructor default' % (d['cls'], CLASS_PATH % material)
    out = []
    for key, attr, spelling in MIGRATION:
        common = dict(basis='undetermined', source=src, prior=True, note=MIGRATED_NOTE)
        if spelling == 'yes-no':
            out.append(V(key, text='yes' if d[attr] else 'no', **common))
        elif spelling == 'text':
            out.append(V(key, text=d[attr], **common))
        else:
            ckey, _sec, factor, _unit = canonical(spelling)
            assert ckey == key, (spelling, ckey, key)
            if isinstance(attr, tuple):
                out.append(V(key, low=d[attr[0]] * factor, high=d[attr[1]] * factor, **common))
            else:
                out.append(V(key, d[attr] * factor, **common))
    return out


# ---------------------------------------------------------------------------------------------------------------
# ASA. No ASA value was read from a named datasheet in this session: each is a remembered typical value, entered as
# a knob + prior with that basis stated, so every check that uses it grades provisional and names it.
ASA_BASIS = 'typical ASA value as remembered, not read from a named datasheet in this session'
ASA_VERIFY = 'verify against the datasheet of the grade or filament actually used before design use'
ASA_BULK = dict(
    density=V('density', 1070.0, basis='knob', prior=True, source=ASA_BASIS, note='typical 1.05-1.10 g/cm3; ' + ASA_VERIFY),
    youngsModulus=V('youngsModulus', 2.3e9, basis='knob', prior=True, source=ASA_BASIS,
                    note='moulded, typical 2.0-2.6 GPa; ' + ASA_VERIFY),
    poissonsRatio=V('poissonsRatio', 0.35, basis='knob', prior=True, source='assumption: amorphous styrenic, as for abs',
                    note='not looked up'),
    tensileStrength=V('tensileStrength', 45e6, basis='knob', prior=True, source=ASA_BASIS,
                      note='moulded, typical 40-50 MPa; ' + ASA_VERIFY),
)
ASA_FDM = [
    V('nozzleTemperature', low=240.0, high=260.0, basis='knob', prior=True, source=ASA_BASIS + ' (filament vendor ranges)',
      note=ASA_VERIFY),
    V('bedTemperature', low=90.0, high=110.0, basis='knob', prior=True, source=ASA_BASIS + ' (filament vendor ranges)',
      note=ASA_VERIFY),
    V('enclosureRecommended', text='yes', basis='knob', prior=True, source=ASA_BASIS,
      note='warps like abs; an enclosed printer is the usual advice'),
]


def printing_new_materials():
    """NEW_MATERIALS-shaped entries contributed by dma-8 (asa)."""
    from mech.custom.material_core import printed_sections
    b = ASA_BULK
    return [dict(
        name='asa', display_name='ASA (acrylonitrile styrene acrylate)', kind='pure', category='structural',
        aliases=['acrylonitrile-styrene-acrylate'], tags=['polymer', 'mech', 'printing'],
        description='Weather-resistant styrenic printed like abs (Voron parts are specified in ABS / ASA). Every value is a '
                    'prior until a named datasheet replaces it.',
        sections=[('physical', '', '', [b['density']]),
                  ('elastic', '', 'isotropic', [b['youngsModulus'], b['poissonsRatio']]),
                  ('strength', '', '', [b['tensileStrength']]),
                  ('process', 'fdm-print', 'fdm-print', list(ASA_FDM))]
                 + printed_sections(b['youngsModulus']['value'], b['poissonsRatio']['value'], b['tensileStrength']['value']))] \
        + spool_new_materials()


def spool_new_materials():
    """mpe-9 (Dustin 2026-12-06): printed PLA+ and two epoxies for a printed, optionally epoxy-coated coil spool.
    Every value is read from the named datasheet; what a datasheet does not state is absent, not filled."""
    c = lambda *a, **k: V(*a, basis='cited', **k)  # noqa: E731
    pla_plus = dict(
        name='pla-plus', display_name='PLA+ (modified / toughened PLA, vendor blend)', kind='pure',
        category='structural', aliases=['pla+', 'pla-pro', 'tough-pla'], tags=['polymer', 'mech', 'printing'],
        description='"PLA+" is a vendor name, not one material: each brand blends PLA with a toughening modifier. The '
                    'values are the most conservative of two datasheets read (eSUN PLA+, Polymaker PolyLite PLA Pro). '
                    'It is tougher than PLA; it is NOT more heat resistant (HDT 53-59 C vs PLA 55-60 C).',
        sections=[
            ('physical', '', '', [c('density', 1230.0, source=SRC_ESUN_PLAPLUS, cond={'standard': 'GB/T 1033'},
                                    note='eSUN PLA+ "Density GB/T 1033 1.23 g/cm3"; PolyLite PLA Pro 1.23 at 21.5 C.')]),
            ('thermal', '', '', [
                c('glassTransition', 62.0, source=SRC_POLY_PLA_PRO, cond={'method': 'DSC, 10 C/min'},
                  note='PolyLite PLA Pro "Glass transition temp. DSC, 10 C/min 62 C"; eSUN PLA+ states "N/A".'),
                c('vicatSoftening', 63.0, source=SRC_POLY_PLA_PRO, cond={'standard': 'ISO 306, GB/T 1633'},
                  note='PolyLite PLA Pro 63 C; eSUN PLA+ lists no Vicat.'),
                c('heatDeflection', 53.0, source=SRC_ESUN_PLAPLUS, cond={'standard': 'GB/T 1634', 'load_mpa': 0.45},
                  note='eSUN PLA+ "Heat Distortion Temperature GB/T 1634 53 C (0.45Mpa)", the lowest read. PolyLite PLA '
                       'Pro: 59 C at 0.45 MPa, 58 C at 1.8 MPa (ISO 75). An older undated eSUN sheet says 52 C.')]),
            ('elastic', 'printed-XY', 'isotropic', [
                c('youngsModulus', 2932.2e6, source=SRC_POLY_PLA_PRO, cond={'standard': 'ISO 527', 'orientation': 'X-Y'},
                  note='PolyLite PLA Pro "Young\'s modulus (X-Y) 2932.2 +- 55.3 MPa" (Z 2633.0); eSUN gives no tensile '
                       'modulus (flexural X-Y 2888.22 MPa).'),
                V('poissonsRatio', 0.36, basis='knob', prior=True, source='the pla row\'s textbook prior',
                  note='no PLA+ datasheet states Poisson\'s ratio')]),
            ('strength', 'printed-XY', '', [
                c('tensileStrength', 49.8e6, source=SRC_POLY_PLA_PRO, cond={'standard': 'ISO 527', 'orientation': 'X-Y'},
                  note='PolyLite PLA Pro 49.8 +- 0.4 MPa (X-Y), eSUN PLA+ 53.34 MPa (X-Y, GB/T 1040); lowest entered. '
                       'Z: 36.5 / 31.2 MPa.')]),
            ('strength', 'printed-Z', '', [
                c('tensileStrength', 31.2e6, source=SRC_ESUN_PLAPLUS, cond={'standard': 'GB/T 1040', 'orientation': 'Z'},
                  note='eSUN PLA+ "Tensile Strength (Z) GB/T 1040 31.2 MPa"; PolyLite PLA Pro 36.5. Lowest entered.')])])
    xtc = dict(
        name='epoxy-xtc3d', display_name='Smooth-On XTC-3D (brush-on epoxy coating for prints)', kind='pure',
        category='matrix', aliases=['xtc-3d'], tags=['polymer', 'coating', 'printing'],
        description='Two-part brush-on epoxy for smoothing / sealing 3D prints; the bulletin names PLA. It states NO '
                    'thermal limit, no Tg and no electrical data: it cannot be used as an insulation or a heat rating.',
        sections=[
            ('physical', '', '', [c('density', 1090.0, source=SRC_XTC3D, cond={'standard': 'ASTM D1475', 'state': 'mixed'},
                                    note='"Spec. Gravity - Mixed; g./c.c.: 1.09"')]),
            ('tribology', '', '', [c('hardnessShoreD', 80.0, source=SRC_XTC3D, cond={'standard': 'ASTM D2240'},
                                     note='"Shore D Hardness: 80D", measured after 7 days at 23 C')]),
            ('process', 'brush-coat', 'brush-coat', [
                c('cureTime', 3.5 * 3600, source=SRC_XTC3D, cond={'layer': 'thin', 'temperature_c': 23},
                  note='"Cure Time In Thin Layer: 3.5 hours"; mild heat 60 C cures it within 15 minutes.'),
                c('layerHeight', 0.39e-3, source=SRC_XTC3D, cond={'per': 'coat', 'bound': 'upper'},
                  note='per-coat thickness: "less than 1/64" (.039 cm)" (upper bound; recorded on layerHeight as the '
                       'nearest vocabulary key). The bulletin warns of a "high exotherm": test on the print first.')])])
    mg = dict(
        name='epoxy-832c', display_name='MG Chemicals 832C (electrical epoxy, encapsulating / potting)', kind='pure',
        category='matrix', aliases=['mg-832c'], tags=['polymer', 'electrical', 'potting'],
        description='Electrical-grade two-part epoxy for encapsulating coils and electronics. Service -40 to 140 C '
                    'but Tg 53 C: above 53 C it is rubbery (CTE 161 ppm/C). The TDS does not mention PLA.',
        sections=[
            ('physical', '', '', [c('density', 1100.0, source=SRC_MG832C, cond={'state': 'cured'},
                                    note='"Density 1.1 g/mL Hydrostatic Weighing" (cured)')]),
            ('thermal', '', '', [
                c('glassTransition', 53.0, source=SRC_MG832C, cond={'standard': 'ASTM E1545'}, note='"Tg 53 C"'),
                c('maxServiceTemperature', 140.0, source=SRC_MG832C, cond={},
                  note='"Service Temperature Range -40-140 C"; intermittent 175 C'),
                c('thermalConductivity', 0.3, source=SRC_MG832C, cond={'standard': 'ASTM E1461', 'temperature_c': 25},
                  note='"Thermal Conductivity @ 25 C 0.3 W/(m.K)"'),
                c('specificHeat', 2100.0, source=SRC_MG832C, cond={'temperature_c': 25}, note='"2.1 J/(g.K)"'),
                c('thermalExpansion', 150e-6, source=SRC_MG832C, cond={'standard': 'ASTM E831', 'below_tg': True},
                  note='150 ppm/C below Tg, 161 ppm/C above')]),
            ('electrical', '', '', [
                c('electricalResistivity', 6.7e10, source=SRC_MG832C, cond={'standard': 'ASTM D257'},
                  note='"Resistivity 6.7 x 10^12 ohm.cm" = 6.7e10 ohm.m'),
                c('dielectricStrength', 483 / 25.4e-6, source=SRC_MG832C,
                  cond={'standard': 'ASTM D149', 'thickness_mm': 3.175},
                  note='"Dielectric Strength @ 3.175 mm 483 V/mil" = 19.0 MV/m (breakdown 60 400 V at 3.175 mm)'),
                c('relativePermittivity', 2.8, source=SRC_MG832C, cond={'frequency_hz': 1e6}, note='ASTM D150'),
                c('dissipationFactor', 0.02, source=SRC_MG832C, cond={'frequency_hz': 1e6}, note='')]),
            ('strength', '', '', [
                c('tensileStrength', 45e6, source=SRC_MG832C, cond={'standard': 'ASTM D638'}, note='45 N/mm2'),
                c('compressiveStrength', 164e6, source=SRC_MG832C, cond={'standard': 'ASTM D695'}, note='164 N/mm2')]),
            ('tribology', '', '', [c('hardnessShoreD', 84.0, source=SRC_MG832C, cond={'standard': 'ASTM D2240'},
                                     note='"Hardness 84 D"')]),
            ('process', 'pot', 'pot', [
                c('cureTime', 24 * 3600, source=SRC_MG832C, cond={'temperature_c': 23},
                  note='24 h at room temperature, or 1 h at 65 C / 30 min at 80 C / 15 min at 100 C (all above PLA\'s '
                       'HDT: room-temperature cure only on a PLA spool); peak exotherm 107 C (250 g, ASTM D2471)'),
                c('workingTime', 3 * 3600 + 15 * 60, source=SRC_MG832C, cond={'sample_g': 100},
                  note='"Working Time 3 h 15 min", footnote a: "Based on 100 g sample. Varies by volume and geometry."')])])
    return [pla_plus, xtc, mg]


# ---------------------------------------------------------------------------------------------------------------
# cite-1 (AI-Notes/evaluations/PRINTED_MATERIAL_DATA_R1.md): printed-specimen values READ from a named datasheet or
# paper on 2026-11-28 (each source string carries its URL). They are entered for the same material / key / condition
# as the knob priors above (material_core.printed_sections, ASA_BULK) and govern them: material_core.core_seed_rows
# adds CITED_PRINTED before the priors, so the cited row keeps the name and the prior it replaces is written into the
# cited row's notes ("supersedes ..."). The prior code (PRINT_FACTORS, printed_sections, ASA_BULK) stays as it is: it
# still serves every material / key / condition no source was found for (poissonsRatio, abs density, ...).
#
# Mapping of specimen orientation to condition (stated per value as well):
#   printed-XY  specimens whose loaded axis lies in the layer plane: Prusament "Horizontal" (flat) and "Vertical xz"
#               (on edge), Polymaker / Bambu "X-Y", Ultimaker "printed in the XY plane", ASTM D695 "X/Y-axis" cylinders
#   printed-Z   specimens whose loaded axis runs along the build direction, across the layers (upright):
#               Polymaker / Bambu "Z", ASTM D695 "Z-axis" cylinders, cubes loaded "along the Z-axis"
# One brand and one print setting is not "the" value of the material: where sources differ, the most conservative
# (lowest) value read is entered and the range read is in the note. Prusament's "Interlayer Adhesion" (Prusa Polymers
# in-house method, not ISO 527) is NOT used as a printed-Z tensile strength: it is a different test; it is quoted in
# the printed-Z tensile notes because it is far lower and a designer must see it.
READ = 'read 2026-11-28'
SRC_PRUSA_PLA = ('Prusa Polymers, Technical datasheet Prusament PLA, version 1.1, 27-07-2022 (copy served by MatterHackers, '
                 'https://www.matterhackers.com/r/xFvGl8, %s)' % READ)
SRC_PRUSA_PETG = ('Prusa Polymers, Technical datasheet Prusament PETG, version 1.1, 16-02-2022 (https://storage.googleapis.com/'
                  'prusa3d-content-prod-14e8-wordpress-prusament-prod/2023/10/9f8d2165-tds_prusament-petg_n_en.pdf, %s)' % READ)
SRC_PRUSA_ASA = ('Prusa Polymers, Technical datasheet Prusament ASA, version 1.1, 20-05-2024 (https://storage.googleapis.com/'
                 'prusa3d-content-prod-14e8-wordpress-prusament-prod/2024/05/bc8551ef-tds_prusament-asa_2024_en.pdf, %s)' % READ)
SRC_POLY_PLA = ('Polymaker, Technical Data Sheet PolyLite PLA V5.4 (https://cdn.shopify.com/s/files/1/0548/7299/7945/files/'
                'PolyLite_PLA_TDS_EN_V5.4.pdf?v=1731949179, %s)' % READ)
SRC_POLY_PETG = ('Polymaker, Technical Data Sheet PolyLite PETG V5.4 (https://cdn.shopify.com/s/files/1/0548/7299/7945/files/'
                 'PolyLite_PETG_TDS_EN_V5.4.pdf?v=1731954068, %s)' % READ)
SRC_POLY_ABS = ('Polymaker, Technical Data Sheet PolyLite ABS V5.5 (https://cdn.shopify.com/s/files/1/0548/7299/7945/files/'
                'PolyLite_ABS_TDS_EN_V5.4.pdf?v=1731955200, %s)' % READ)
SRC_POLY_ASA = ('Polymaker, Technical Data Sheet Polymaker ASA (tested on PolyLite ASA, SKU PF01046) '
                '(https://cdn.shopify.com/s/files/1/0548/7299/7945/files/PolyLite_ASA_TDS_EN_V5.4.pdf?v=1731955208 and the same '
                'table on https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/'
                'abs-asa/polymaker-tm-asa, %s)' % READ)
SRC_BAMBU_PLA = ('Bambu Lab, Bambu Filament Technical Data Sheet V2.0, PLA Basic (https://cdn.shopify.com/s/files/1/0380/5149/'
                 'files/Bambu_PLA_Basic_Technical_Data_Sheet.pdf, %s)' % READ)
SRC_BAMBU_PETG = ('Bambu Lab, Bambu Filament Technical Data Sheet V2.0, PETG Basic (https://cdn.shopify.com/s/files/1/0380/5149/'
                  'files/Bambu_PETG_Basic_Technical_Data_Sheet.pdf, %s)' % READ)
SRC_PASTOR = ('Pastor-Artigues M-M. et al., "Elastic Asymmetry of PLA Material in FDM-Printed Parts", Materials 2020, 13(1):15, '
              'doi:10.3390/ma13010015, Table 5 (https://pmc.ncbi.nlm.nih.gov/articles/PMC6981541/, %s)' % READ)
SRC_AMZA = ('Amza C.G. et al., "Accelerated Aging Effect on Mechanical Properties of Common 3D-Printing Polymers", Polymers '
            '2021, 13(23):4132, doi:10.3390/polym13234132, Table 3 (https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/, %s)' % READ)
SRC_MERCADO = ('Mercado-Colmenero J.M., Martin-Donate C., compressive characterisation of MEX PETG to ASTM D695-15, '
               'Polymer Testing 2024, doi:10.1016/j.polymertesting.2024.108389, Tables 6 and 7 (read in the author copy '
               'https://arxiv.org/pdf/2508.13164, %s)' % READ)
# mpe-9 FDM spool (Dustin 2026-12-06: printed PLA / PLA+ bobbin, optional epoxy coat): read 2026-12-06
READ2 = 'read 2026-12-06'
SRC_POLY_PLA_PRO = ('Polymaker, TECHNICAL DATA SHEET PolyLite PLA Pro V5.6, 2026-01-05 (https://polymaker.com/wp-content/'
                    'uploads/TDS_Polymaker_PolyLite-PLA-Pro_V5.6_2026-01-05_EN.pdf, %s)' % READ2)
SRC_ESUN_PLAPLUS = ('eSUN, PLA+ Technical Data Sheet, JUL.2024 Version 1.0 (distributor copy: https://mc10318polyalkemi.blob.'
                    'core.windows.net/mc10318no-polyalkemi-public/mc10318nopolyalkemi/2711/document/24472deb-3fe7-4f58-9faf-'
                    'd9e5a331bbbc/tds%%2b-%%2besun%%2bpla%%252b.pdf; the esun3d.com copy refused automated fetches, %s)' % READ2)
SRC_TYCHANICZ = ('Tychanicz-Kwiecien M., Grosicki S., Markowicz M., "Experimental Investigation of Thermal Conductivity of '
                 'Selected 3D-Printed Materials", Materials 2025, 18(17):3950, doi:10.3390/ma18173950, CC BY 4.0, Tables 2 '
                 'and 5 (https://pmc.ncbi.nlm.nih.gov/articles/PMC12428860/, %s)' % READ2)
SRC_XTC3D = ('Smooth-On, XTC-3D Technical Bulletin, code 091724PA (2024-09-17) (https://www.smooth-on.com/tb/files/'
             'XTC3D_TB.pdf, %s)' % READ2)
SRC_MG832C = ('MG Chemicals, 832C Translucent Epoxy Encapsulating and Potting Compound TDS, Ver. 4.2, 20 February 2026 '
              '(https://mgchemicals.com/downloads/tds/tds-832c-2parts.pdf, %s)' % READ2)
SRC_WASEEM = ('Waseem M. et al., "Multi-Response Optimization of Tensile Creep Behavior of PLA 3D Printed Parts", Polymers '
              '2020, 12(12):2962, doi:10.3390/polym12122962, Table 3 (https://pmc.ncbi.nlm.nih.gov/articles/PMC7764475/, %s)' % READ)


def _printed(material, cond, key, value, source, note, cond_extra, prior=False):
    """One cited printed value as (section, condition, model, [V]) with its print-setting conditions."""
    from materialsScience.material_vocabulary import VOCAB
    section = VOCAB[key][0]
    c = dict(cond_extra)
    return (section, cond, 'isotropic' if section == 'elastic' else '',
            [V(key, value, basis='cited', source=source, prior=prior, note=note, cond=c)])


_PRUSA_SET = dict(printer='Original Prusa i3 MK3', layer_mm=0.20, perimeters=2, infill_pct=100, infill='rectilinear',
                  top_bottom_layers=0)
_POLY_SET = dict(shells=2, top_bottom_layers=3, infill_pct=100, cooling_fan='as stated in the TDS')
_BAMBU_SET = dict(infill_pct=100, conditioning='annealed and dried before testing (TDS footnote)')
Z_NOTE = ('printed-Z = the TDS "Z" specimen (loaded axis along the build direction, across the layers); Z values depend '
          'most on print settings of all the numbers here')


def _cited_printed():
    out = {m: [] for m in ('pla', 'petg', 'abs', 'asa')}
    P = lambda m, *a, **k: out[m].append(_printed(m, *a, **k))  # noqa: E731
    # ---- PLA ----
    P('pla', 'printed-XY', 'youngsModulus', 2.3e9, SRC_PRUSA_PLA,
      'Prusament PLA "Tensile Modulus [GPa] Horizontal 2.3 +- 0.1 (Vertical xz 2.4 +- 0.1), ISO 527-1"; 2.3 GPa = 2.3e9 Pa. '
      'Lowest of the in-plane moduli read: Prusament 2.3 / 2.4, Ultimaker PLA 2346.5 MPa (XY), Bambu PLA Basic '
      '2680 +- 130 MPa (X-Y), Polymaker PolyLite PLA 3426.9 +- 64.8 MPa (X-Y). printed-XY = Horizontal (flat) specimen.',
      dict(_PRUSA_SET, standard='ISO 527-1', orientation='Horizontal', nozzle_c=215, bed_c=60))
    P('pla', 'printed-XY', 'tensileStrength', 39e6, SRC_BAMBU_PLA,
      'Bambu PLA Basic "Tensile Strength (X-Y) ISO 527, GB/T 1040 39 +- 2 MPa"; 39 MPa = 3.9e7 Pa. Lowest in-plane '
      'strength read: Bambu 39, Ultimaker 49.5 (yield, XY), Prusament 51 +- 3 (yield, Horizontal), Polymaker 52.3 +- 0.3.',
      dict(_BAMBU_SET, standard='ISO 527 / GB/T 1040', orientation='X-Y', nozzle_c=220, bed_c=35, speed_mm_s=200))
    P('pla', 'printed-Z', 'youngsModulus', 2.16e9, SRC_BAMBU_PLA,
      'Bambu PLA Basic "Young\'s Modulus (Z) ISO 527, GB/T 1040 2160 +- 90 MPa"; = 2.16e9 Pa. Range read: Bambu 2160, '
      'Polymaker PolyLite PLA 3064.9 +- 83.4 MPa (Z). ' + Z_NOTE,
      dict(_BAMBU_SET, standard='ISO 527 / GB/T 1040', orientation='Z', nozzle_c=220, bed_c=35, speed_mm_s=200))
    P('pla', 'printed-Z', 'tensileStrength', 35e6, SRC_BAMBU_PLA,
      'Bambu PLA Basic "Tensile Strength (Z) ISO 527, GB/T 1040 35 +- 3 MPa"; = 3.5e7 Pa. Range read: Bambu 35, Polymaker '
      '40.5 +- 0.5 MPa (Z). WARNING: Prusament PLA states "Interlayer Adhesion [MPa] 17 +- 3" (Prusa Polymers in-house '
      'method, not ISO 527): a different test, not entered, but half this value. ' + Z_NOTE,
      dict(_BAMBU_SET, standard='ISO 527 / GB/T 1040', orientation='Z', nozzle_c=220, bed_c=35, speed_mm_s=200))
    P('pla', 'printed-XY', 'compressiveStrength', 26.87e6, SRC_PASTOR,
      'Pastor-Artigues Table 5 "Compressive yield point strength from compression test (ASTM D695)", mean of 6: prism '
      'L = 2a 26.87 (SD 1.92), cylinder L = 2D 41.86, prism L = 4a 34.02, cylinder L = 4D 43.77 MPa; the lowest (a '
      'printed prism, which like a real part has corners) is entered: 26.87 MPa = 2.687e7 Pa. Compressive yield is the '
      'peak before softening, used as the compressive strength. Layers "oriented in the direction of the stresses" '
      '(loaded in the layer plane) -> printed-XY. 90 % infill, 0.1 mm layers, 205 C, 50 mm/s, raster 45 deg.',
      dict(standard='ASTM D695-02a', specimen='prism 2a (and cylinders, see note)', infill_pct=90, layer_mm=0.1, nozzle_c=205,
           speed_mm_s=50, raster_deg=45, filament='BCN3D PLA 2.85 mm (Table 1: the printer maker\'s filament)', printer='BCN3D Sigma v17'))
    P('pla', 'printed-Z', 'compressiveStrength', 78.06e6, SRC_AMZA,
      'Amza Table 3 "Compressive str. PLA (Control) 78.06 +- 0.55" MPa; = 7.806e7 Pa. 15 x 15 x 15 mm cubes, 100 % grid '
      'infill 45/-45, 0.2 mm layers, loaded at 1 mm/min "along the Z-axis" (across the layers) -> printed-Z. No standard '
      'named and a cube (L/D = 1) whose platen friction raises the apparent strength: entered as a prior (provisional) '
      'until a standard-geometry Z test is read or measured. The ASTM D695 in-plane tests (Pastor-Artigues) gave '
      '26.9-43.8 MPa.',
      dict(standard='none named (cube, 1 mm/min, preload 5 N, ISO 291 atmosphere stated)', specimen='cube 15 mm',
           infill_pct=100, layer_mm=0.2, nozzle_c=205, bed_c=45, filament='Fillamentum PLA Extrafill',
           printer='Creality Ender-3'), prior=True)
    P('pla', 'printed-XY', 'creepRuptureStrength', 15e6, SRC_WASEEM,
      'Waseem: "constant stress of 15 MPa", "constant room temperature, i.e., 25 C", specimens to ASTM D2990 printed '
      '"in a flat orientation" (-> printed-XY); Table 3 rupture times 1.176-2.250 h over 39 runs (layer 0.1-0.3 mm, '
      'infill 10-100 %, linear / hexagonal / diamond), 1.176-2.240 h at 100 % infill. Entered: 15 MPa = 1.5e7 Pa '
      'ruptures at about 1.2 h (the shortest at 100 % infill). ONE stress, ONE temperature, a ~1 h time scale: this '
      'says 15 MPa sustained is far too much for printed PLA, it gives no long-term allowable, and the creep '
      'requirement stays invalid (no creepModulus). The paper\'s creep-rate column (0.06-0.11 "1/s") is not entered.',
      dict(standard='ASTM D2990 specimen geometry', temperature_c=25, stress_pa=15e6, rupture_time_h=1.176,
           duration_range_h='1.176-2.250', printer='MakerBot', orientation='flat'))
    # ---- PETG ----
    P('petg', 'printed-XY', 'youngsModulus', 1.46e9, SRC_BAMBU_PETG,
      'Bambu PETG Basic "Young\'s Modulus (X-Y) ISO 527, GB/T 1040 1460 +- 190 MPa"; = 1.46e9 Pa. Range read: Bambu 1460, '
      'Prusament PETG 1.5 +- 0.1 GPa (Horizontal) / 1.6 (Vertical xz), Polymaker PolyLite PETG 2116.8 +- 68.1 MPa (X-Y).',
      dict(_BAMBU_SET, standard='ISO 527 / GB/T 1040', orientation='X-Y', nozzle_c=255, bed_c=70, speed_mm_s=150))
    P('petg', 'printed-XY', 'tensileStrength', 47e6, SRC_PRUSA_PETG,
      'Prusament PETG "Tensile Yield Strength [MPa] Horizontal 47 +- 2 (Vertical xz 50 +- 1), ISO 527-1"; = 4.7e7 Pa. Range '
      'read: Prusament 47 / 50, Bambu PETG Basic 48 +- 5 (X-Y), Polymaker PolyLite PETG 50.8 +- 0.9 (X-Y).',
      dict(_PRUSA_SET, standard='ISO 527-1', orientation='Horizontal', nozzle_c=250, bed_c=80))
    P('petg', 'printed-Z', 'youngsModulus', 1.12e9, SRC_BAMBU_PETG,
      'Bambu PETG Basic "Young\'s Modulus (Z) ISO 527, GB/T 1040 1120 +- 130 MPa"; = 1.12e9 Pa. Range read: Bambu 1120, '
      'Polymaker PolyLite PETG 1898.7 +- 98.5 MPa (Z). ' + Z_NOTE,
      dict(_BAMBU_SET, standard='ISO 527 / GB/T 1040', orientation='Z', nozzle_c=255, bed_c=70, speed_mm_s=150))
    P('petg', 'printed-Z', 'tensileStrength', 39e6, SRC_BAMBU_PETG,
      'Bambu PETG Basic "Tensile Strength (Z) ISO 527, GB/T 1040 39 +- 3 MPa"; = 3.9e7 Pa. Range read: Bambu 39, Polymaker '
      'PolyLite PETG V5.4 42.8 +- 2.8 (Z). WARNING: Prusament PETG states "Interlayer Adhesion [MPa] 18 +- 4" (in-house '
      'method, not entered). ' + Z_NOTE,
      dict(_BAMBU_SET, standard='ISO 527 / GB/T 1040', orientation='Z', nozzle_c=255, bed_c=70, speed_mm_s=150))
    P('petg', 'printed-XY', 'compressiveStrength', 34.51e6, SRC_MERCADO,
      'Mercado-Colmenero Table 7 "X/Y-axis printed specimens", ultimate stress: concentric 43.24, zig-zag 34.51, lines '
      '0/90 36.24, lines 45/-45 40.05 MPa (6 specimens each, ASTM D695-15 cylinders 50.8 mm high); the lowest pattern is '
      'entered: 34.51 MPa = 3.451e7 Pa. X/Y-axis cylinder (axis in the layer plane) -> printed-XY.',
      dict(standard='ASTM D695-15', specimen='cylinder, height 50.8 mm', infill_pct=100, layer_mm=0.15, nozzle_c=235,
           bed_c=70, speed_mm_s=48, filament='Smart Materials 3D PETG', printer='Ultimaker S5'))
    P('petg', 'printed-Z', 'compressiveStrength', 27.15e6, SRC_MERCADO,
      'Mercado-Colmenero Table 6 "Z-axis printed specimens", ultimate stress: concentric 33.53, zig-zag 39.02, lines 0/90 & '
      '45/-45 27.15 MPa (ASTM D695-15); the lowest is entered: 27.15 MPa = 2.715e7 Pa. Z-axis cylinder (axis along the '
      'build direction) -> printed-Z. Amza (cube, no standard) gave 65.94 +- 9.0 MPa for PrimaSelect PETG along Z.',
      dict(standard='ASTM D695-15', specimen='cylinder, height 50.8 mm', infill_pct=100, layer_mm=0.15, nozzle_c=235,
           bed_c=70, speed_mm_s=48, filament='Smart Materials 3D PETG', printer='Ultimaker S5'))
    # ---- ABS (one source read) ----
    for cond, E, Eq, ts, tq in (('printed-XY', 2246.6e6, '2246.6 +- 58.2', 33.4e6, '33.4 +- 0.6'),
                                ('printed-Z', 2080.9e6, '2080.9 +- 92.7', 29.7e6, '29.7 +- 0.3')):
        o = 'X-Y' if cond == 'printed-XY' else 'Z'
        s = dict(_POLY_SET, standard='ISO 527 / GB/T 1040', orientation=o, nozzle_c=260, bed_c=90, chamber_c=90)
        P('abs', cond, 'youngsModulus', E, SRC_POLY_ABS, 'PolyLite ABS "Young\'s modulus (%s) %s MPa"; one source read (no '
          'second ABS datasheet could be opened). %s' % (o, Eq, Z_NOTE if o == 'Z' else 'printed-XY = the TDS "X-Y" specimen.'), s)
        P('abs', cond, 'tensileStrength', ts, SRC_POLY_ABS, 'PolyLite ABS "Tensile strength (%s) %s MPa"; one source read. %s'
          % (o, tq, Z_NOTE if o == 'Z' else 'printed-XY = the TDS "X-Y" specimen.'), s)
    # ---- ASA ----
    P('asa', 'printed-XY', 'youngsModulus', 1.6e9, SRC_PRUSA_ASA,
      'Prusament ASA "Tensile Modulus [GPa] Horizontal 1.6 +- 0.1 (Vertical xz 1.7 +- 0.1), ISO 527-1"; = 1.6e9 Pa. Range '
      'read: Prusament 1.6 / 1.7, Polymaker ASA 2379 +- 157 MPa (X-Y). NOTE the printed-Z modulus entered (Polymaker, '
      '1965 MPa) is higher than this: two brands; the lowest per condition is kept.',
      dict(_PRUSA_SET, printer='Original Prusa i3 MK3S', standard='ISO 527-1', orientation='Horizontal', nozzle_c=265, bed_c=110))
    P('asa', 'printed-XY', 'tensileStrength', 42e6, SRC_PRUSA_ASA,
      'Prusament ASA "Tensile Yield Strength [MPa] Horizontal 42 +- 1 (Vertical xz 45 +- 2), ISO 527-1"; = 4.2e7 Pa. Range '
      'read: Prusament 42 / 45, Polymaker ASA 43.8 +- 0.8 (X-Y).',
      dict(_PRUSA_SET, printer='Original Prusa i3 MK3S', standard='ISO 527-1', orientation='Horizontal', nozzle_c=265, bed_c=110))
    sz = dict(_POLY_SET, standard='ISO 527 / GB/T 1040', orientation='Z', nozzle_c=260, bed_c=90, chamber_c=90)
    P('asa', 'printed-Z', 'youngsModulus', 1965e6, SRC_POLY_ASA,
      'Polymaker ASA "Young\'s modulus (Z) ISO 527, GB/T 1040 1965 +- 136 MPa"; = 1.965e9 Pa; the only Z value read. ' + Z_NOTE, sz)
    P('asa', 'printed-Z', 'tensileStrength', 32e6, SRC_POLY_ASA,
      'Polymaker ASA "Tensile strength (Z) ISO 527, GB/T 1040 32 +- 1.8 MPa"; = 3.2e7 Pa; the only Z value read. WARNING: '
      'Prusament ASA states "Interlayer Adhesion [MPa] 11 +- 1" (in-house method, not entered). ' + Z_NOTE, sz)
    return out


def _cited_bulk():
    """Unconditioned facts read from the same datasheets (thermal, density): filament / specimen properties."""
    t = lambda *a, **k: V(*a, basis='cited', **k)  # noqa: E731
    return {
        'asa': [('physical', '', '', [t('density', 1070.0, source=SRC_PRUSA_ASA, cond={'standard': 'ISO 1183'},
                                        note='Prusament ASA "Density [g/cm3] 1.07, ISO 1183"; 1.07 g/cm3 = 1070 kg/m3. Polymaker '
                                             'ASA states 1.13 g/cm3 at 23 C (ISO 1183).')]),
                ('thermal', '', '', [
                    t('glassTransition', 98.0, source=SRC_POLY_ASA, cond={'method': 'DSC, 10 C/min'},
                      note='Polymaker ASA "Glass transition temp. DSC, 10 C/min 98 C"; the only Tg read.'),
                    t('vicatSoftening', 105.0, source=SRC_POLY_ASA, cond={'standard': 'ISO 306, GB/T 1633'},
                      note='Polymaker ASA "Vicat softening temp. ISO 306, GB/T 1633 105 C"; the only Vicat read.'),
                    t('heatDeflection', 86.0, source=SRC_PRUSA_ASA, cond={'standard': 'ISO 75', 'load_mpa': 1.8},
                      note='Prusament ASA "Heat Deflection Temperature (1.80 MPa) [C] 86, ISO 75" (0.45 MPa: 93 C). Polymaker '
                           'ASA: 100 C at 1.8 MPa, 103 C at 0.45 MPa. The lowest, at 1.8 MPa, is entered. No maximum '
                           'service temperature is stated by either datasheet: maxServiceTemperature stays absent.')])],
        # mpe-9 (2026-12-06): PLA thermal limits, the governing facts for a printed coil spool
        'pla': [('thermal', '', '', [
            t('glassTransition', 60.0, source=SRC_BAMBU_PLA, cond={'method': 'DSC, 10 C/min'},
              note='Bambu PLA Basic "Glass Transition Temperature DSC, 10 C/min 60 C" (%s). Range read: Bambu 60, '
                   'PolyLite PLA 61 (DSC 10 C/min); Prusament PLA v1.1 lists no Tg. Lowest entered.' % READ2),
            t('vicatSoftening', 57.0, source=SRC_BAMBU_PLA, cond={'standard': 'ISO 306, GB/T 1633'},
              note='Bambu PLA Basic "Vicar [sic] Softening Temperature ISO 306, GB/T 1633 57 C" (load / method not '
                   'stated). PolyLite PLA: 63 C. Lowest entered.'),
            t('heatDeflection', 54.0, source=SRC_BAMBU_PLA, cond={'standard': 'ISO 75', 'load_mpa': 1.8},
              note='Bambu PLA Basic "Heat Deflection Temperature ISO 75 1.8 MPa 54 C". At 0.45 MPa: Prusament PLA 55, '
                   'Bambu 57, PolyLite 60 C; at 1.8 MPa Prusament 55, PolyLite 58. The lowest at 1.8 MPa is entered '
                   '(as for abs / asa). No datasheet states a maximum service temperature.'),
            t('thermalConductivity', 0.182, source=SRC_TYCHANICZ,
              cond={'infill_pct': 100, 'temperature_c': 22.12, 'method': 'ASTM E1530 guarded heat flow',
                    'layer_mm': 0.15, 'nozzle_mm': 0.4},
              note='Table 5, Z-PLA 100 %% infill: 0.182 +- 0.006 W/m K at 22.12 C, rising ~10 %% to 0.202 at 49.84 C. '
                   'Partial infill (Table 2, 22 C): 80 %% 0.155 / 0.164, 60 %% 0.140 / 0.149, 40 %% 0.129 / 0.131 W/m K '
                   '(grid / honeycomb). The paper stopped PLA tests at 50 C: "noticeable sample deformation at '
                   'temperatures close to 60 C".')])],
        'abs': [('thermal', '', '', [
            t('glassTransition', 101.0, source=SRC_POLY_ABS, cond={'method': 'DSC, 10 C/min'},
              note='PolyLite ABS "Glass transition temperature DSC, 10 C/min 101 C".'),
            t('vicatSoftening', 104.0, source=SRC_POLY_ABS, cond={'standard': 'ISO 306, GB/T 1633'},
              note='PolyLite ABS "Vicat softening temperature ISO 306, GB/T 1633 104 C".'),
            t('heatDeflection', 98.0, source=SRC_POLY_ABS, cond={'standard': 'ISO 75', 'load_mpa': 1.8},
              note='PolyLite ABS "Heat deflection temperature ISO 75 1.8MPa 98 C" (0.45 MPa: 100 C).')])],
    }


def cited_printed_values():
    """{material: [(section, condition, model, [V])]}: every cite-1 printing value (material_core adds these first)."""
    out = _cited_printed()
    for m, secs in _cited_bulk().items():
        out[m] = out.get(m, []) + secs
    return out
