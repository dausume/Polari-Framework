"""
@module mech.custom.material_printing_more

mat-4 (MATERIALS_UNIFICATION_PLAN): the rest of the printable reference classes in the ONE material model, the same
way dma-8 (material_printing) migrated pla / petg / abs:

  materials_science/objects/referenceMaterials/threeDimensionalPrintable/{nylon,tpu,pha}.py
    -> process@fdm-print of   pa6   (class Nylon: its default nylonGrade is 'PA6', so its defaults describe PA6;
                                     'nylon' is NOT made an alias of pa6, since nylon also names PA12 / PA66)
                              tpu   (new: class TPU, Shore 95A; its isocyanate is not stated, so it is not merged with
                                     mech's tpu-mdi / tpu-tdi)
                              pha   (new: class PHA, default phaType 'PHBV')

CLASS_DEFAULTS is a literal copy of the constructor defaults (mech names other modules, it does not import them);
material_printing_more_selftest proves the copy and every converted value against the class attributes. The classes
record no source (sourceCount=0): every value is basis undetermined and a prior (material_printing.MIGRATED_NOTE).
The keys and unit conversions are material_printing.MIGRATION (drying time h -> s; the rest x1).

The TPU class also states shoreHardness '95A' and elongationAtBreak 450 %: tpu holds them (tribology hardnessShoreA,
strength elongationAtBreak) on the same basis. Not migrated, as in dma-8: print-quality descriptors and post-processing
(layerAdhesion ... annealable), commonDiameters, hygroscopic; nylonGrade and phaType are recorded in the descriptions.
"""
import json

from materialsScience.material_view import section_seed_rows
from mech.custom.material_core import V
from mech.custom.material_printing import CLASS_PATH, MIGRATED_NOTE, MIGRATION

PROV = 'mat-4-mech-printing'

# literal copy of the reference-class constructor defaults (parity-checked against the classes); 'core' = the core
# material the defaults describe
CLASS_DEFAULTS = {
    'nylon': dict(cls='Nylon', core='pa6', nozzleTempTypicalMin=240.0, nozzleTempTypicalMax=270.0, bedTempTypicalMin=70.0,
                  bedTempTypicalMax=100.0, printSpeedTypicalMin=30.0, printSpeedTypicalMax=60.0, enclosureRecommended=True,
                  dryingRecommended=True, dryingTempTypical=80.0, dryingTimeTypical=12.0, warpingTendency='high',
                  nylonGrade='PA6'),
    'tpu': dict(cls='TPU', core='tpu', nozzleTempTypicalMin=210.0, nozzleTempTypicalMax=240.0, bedTempTypicalMin=40.0,
                bedTempTypicalMax=60.0, printSpeedTypicalMin=15.0, printSpeedTypicalMax=40.0, enclosureRecommended=False,
                dryingRecommended=True, dryingTempTypical=50.0, dryingTimeTypical=4.0, warpingTendency='low',
                shoreHardness='95A', elongationAtBreak=450.0),
    'pha': dict(cls='PHA', core='pha', nozzleTempTypicalMin=170.0, nozzleTempTypicalMax=200.0, bedTempTypicalMin=20.0,
                bedTempTypicalMax=60.0, printSpeedTypicalMin=30.0, printSpeedTypicalMax=60.0, enclosureRecommended=False,
                dryingRecommended=True, dryingTempTypical=50.0, dryingTimeTypical=4.0, warpingTendency='low',
                phaType='PHBV'),
}
NEW = {
    'tpu': dict(display_name='TPU (thermoplastic polyurethane, filament, Shore 95A)', aliases=['thermoplastic-polyurethane'],
                tags=['elastomer', 'polymer', 'mech', 'printing'],
                description='Generic filament TPU as the materials_science reference class TPU holds it (Shore 95A). The '
                            'isocyanate (MDI / TDI) is not stated, so it is not merged with tpu-mdi / tpu-tdi.'),
    'pha': dict(display_name='PHA (polyhydroxyalkanoate)', aliases=['polyhydroxyalkanoate'],
                tags=['polymer', 'bio', 'biodegradable', 'mech', 'printing'],
                description="Bio-based, marine-biodegradable polyester as the materials_science reference class PHA holds "
                            "it (default type PHBV)."),
}


def _src(material):
    d = CLASS_DEFAULTS[material]
    return 'materials_science reference class %s (%s), constructor default' % (d['cls'], CLASS_PATH % material)


def fdm_values(material):
    """process@fdm-print entries for one of CLASS_DEFAULTS, converted to canonical units (material_printing.MIGRATION)."""
    from materialsScience.material_vocabulary import canonical
    d = CLASS_DEFAULTS[material]
    out = []
    for key, attr, spelling in MIGRATION:
        common = dict(basis='undetermined', source=_src(material), prior=True, note=MIGRATED_NOTE)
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


def tpu_extra():
    """The TPU class's own shoreHardness ('95A' = 95 Shore A) and elongationAtBreak (%)."""
    d = CLASS_DEFAULTS['tpu']
    common = dict(basis='undetermined', source=_src('tpu'), prior=True, note=MIGRATED_NOTE)
    assert d['shoreHardness'].endswith('A')
    return [('tribology', '', '', [V('hardnessShoreA', float(d['shoreHardness'][:-1]), **common)]),
            ('strength', '', '', [V('elongationAtBreak', d['elongationAtBreak'], **common)])]


def seed_rows():
    out = {'MaterialsScienceMaterial': [], 'MaterialSection': [], 'MaterialPropertyValue': []}
    for name, m in NEW.items():
        out['MaterialsScienceMaterial'].append(dict(
            name=name, display_name=m['display_name'], description=m['description'], material_kind='pure',
            category='structural', tags_json=json.dumps(sorted(m['tags'])), aliases_json=json.dumps(m['aliases']),
            provenance_id=PROV))
    sections = []
    for material, d in CLASS_DEFAULTS.items():
        sections.append((d['core'], 'process', 'fdm-print', 'fdm-print', fdm_values(material)))
    sections += [('tpu', sec, cond, model, vals) for sec, cond, model, vals in tpu_extra()]
    for core, sec, cond, model, vals in sections:
        srow, vrows = section_seed_rows(core, sec, vals, condition=cond, model=model, contributed_by='mech',
                                        provenance_id=PROV)
        out['MaterialSection'].append(srow)
        out['MaterialPropertyValue'].extend(vrows)
    return out


def printing_more_seed_pairs():
    from materialsScience.materials_basis import MaterialsScienceMaterial
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    rows = seed_rows()
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, rows['MaterialsScienceMaterial']),
            ('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]
