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
                 + printed_sections(b['youngsModulus']['value'], b['poissonsRatio']['value'], b['tensileStrength']['value']))]
