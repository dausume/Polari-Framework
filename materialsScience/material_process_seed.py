"""
@cross-cutting
@module materialsScience.material_process_seed

mat-4 / mat-5 (MATERIALS_UNIFICATION_PLAN): what materialsScience itself contributes to the ONE material model.

* ThermalProcessingProfile (thermal_windows.SEED_THERMAL_PROFILES) -> values of the core material each profile names:
    thermal  meltingPoint (melt_low_c..melt_high_c; a declared not-applicable value for melts=False fillers, which
             disperse and never melt) and smokePoint (smoke_low_c..smoke_high_c)
    process@melt-process  meltFlowNote (mfi_note, verbatim)
  Basis and source are the row's own: the notebook rows (Dustin's 'Base Wax Properties' pages) and Dustin's dictated
  rosin row are cited; rows marked LITERATURE-TYPICAL ("entered by Claude ... verify/replace") are undetermined
  priors; the 400 C smoke point of the inert minerals is a knob (thermal_windows sets it "far above any wax window,
  so they never govern"). The table stays as it is (the gate reads it); profiles_from_core rebuilds it from the core.
* The 18 profile names no core material answered become core materials carrying only those facts (old names and the
  legacy RawMaterial ids are aliases). 'zinc-metal' (casting's galvanizing / pour metal; named like nickel-metal)
  becomes a core identity; its casting facts are casting's contribution.
* mat-5: MaterialConstituent rows for the materialsScience composites, from the scale rows and the FEM models their
  L1 rows execute (inclusion volumeFraction = a model loading, so basis knob; the matrix share is its complement,
  basis derived). Where a matrix is unnamed in every row, only the stated constituent is recorded and the rule of
  mixtures refuses on the incomplete sum.

Seeded through polariServer (materialsScience has no seedPairs manifest yet, D-mat-4).
"""
import json

from materialsScience.material_view import section_seed_rows
from materialsScience.thermal_windows import SEED_THERMAL_PROFILES

PROV = 'mat-4-msci-process'
PROV5 = 'mat-5-composition'
NOTEBOOK = "Dustin's notebook"
DICTATED = 'Dustin, dictated'
INERT_SMOKE_KNOB = 400.0

# profile name -> (core name, extra aliases, display name, category, tags). Existing core names map to themselves.
EXISTING = ('beeswax', 'candelilla-wax', 'carnauba-wax', 'coconut-wax', 'soy-wax')
NEW_FROM_PROFILES = {
    'grog-(1-um)': ('grog-1um', ['raw-grog-1um'], 'Grog (1 um)', 'filler', ['mineral', 'fired-clay']),
    'grog-(3-um)': ('grog-3um', ['raw-grog-3um'], 'Grog (3 um)', 'filler', ['mineral', 'fired-clay']),
    'grog-(6-um)': ('grog-6um', ['raw-grog-6um'], 'Grog (6 um)', 'filler', ['mineral', 'fired-clay']),
    'kaolinite-clay': ('kaolinite-clay', ['raw-kaolinite-clay'], 'Kaolinite clay', 'filler', ['mineral', 'clay']),
    'calcium-bentonite-clay': ('calcium-bentonite-clay', ['raw-calcium-bentonite-clay'], 'Calcium bentonite clay', 'filler',
                               ['mineral', 'clay']),
    'graphite-powder': ('graphite-powder', ['raw-graphite-powder', 'graphite'], 'Graphite powder', 'filler', ['mineral', 'carbon']),
    'diatomaceous-earth': ('diatomaceous-earth', ['raw-diatomaceous-earth'], 'Diatomaceous earth', 'filler', ['mineral']),
    'attapulgite-clay': ('attapulgite-clay', ['raw-attapulgite-clay'], 'Attapulgite clay', 'filler', ['mineral', 'clay']),
    'illite-clay': ('illite-clay', ['raw-illite-clay'], 'Illite clay', 'filler', ['mineral', 'clay']),
    'silica-flour': ('silica-flour', ['raw-silica-flour'], 'Silica flour', 'filler', ['mineral']),
    'chalk-(calcium-carbonate)': ('chalk-calcium-carbonate', ['raw-chalk-powder', 'chalk-powder'], 'Chalk (calcium carbonate)',
                                  'filler', ['mineral']),
    'pine-rosin': ('pine-rosin', ['raw-rosin', 'rosin'], 'Pine rosin', 'additive', ['resin', 'bio']),
    'stearin': ('stearin', ['raw-stearin'], 'Stearin', 'matrix', ['wax', 'bio']),
    'soy-lecithin': ('soy-lecithin', ['raw-soy-lecithin'], 'Soy lecithin', 'additive', ['emulsifier', 'bio']),
    'ethylene-vinyl-acetate-(eva)': ('ethylene-vinyl-acetate', ['eva', 'raw-eva'], 'Ethylene-vinyl acetate (EVA)', 'additive',
                                     ['polymer', 'fossil-derived']),
    'polyethylene-wax-(low-mw)': ('polyethylene-wax-low-mw', ['raw-pe-wax', 'pe-wax'], 'Polyethylene wax (low MW)', 'matrix',
                                  ['synthetic-wax', 'fossil-derived']),
    'microcrystalline-wax-(heavy)': ('microcrystalline-wax-heavy', ['raw-microcrystalline-wax'], 'Microcrystalline wax (heavy)',
                                     'matrix', ['petroleum-wax', 'fossil-derived']),
    'cork-flour': ('cork-flour', ['raw-cork-flour'], 'Cork flour', 'filler', ['organic', 'bio']),
}
# (aliases: the RawMaterial ids are those of modules/materials_science/initialData/rawMaterials.json, the legacy
#  additive rows composite_search maps to these profile names; 'graphite' = casting's graphite parting dust.)


def core_name(profile_name):
    return NEW_FROM_PROFILES[profile_name][0] if profile_name in NEW_FROM_PROFILES else profile_name


def _basis(row):
    """(basis, is_prior, note) for one ThermalProcessingProfile row, from its own provenance note."""
    p = row.get('provenance_note', '')
    if p.startswith(NOTEBOOK) or p.startswith(DICTATED):
        return 'cited', False, ''
    return 'undetermined', True, 'the row marks this value literature-typical, to verify / replace'


def _span(prop, low, high, **kw):
    d = dict(property=prop, **kw)
    if low == high:
        d.update(kind='value', value=float(low))
    else:
        d.update(kind='range', low=float(low), high=float(high))
    return d


def profile_values(row):
    """[(section, condition, model, [values])] for one ThermalProcessingProfile seed row, in canonical units (degC)."""
    basis, prior, note = _basis(row)
    src = 'ThermalProcessingProfile %s (materialsScience/thermal_windows.py): %s' % (row['name'], row.get('provenance_note', ''))
    common = dict(basis=basis, is_prior=prior, source=src, notes=note)
    thermal = []
    if row.get('melts', True):
        thermal.append(_span('meltingPoint', row['melt_low_c'], row['melt_high_c'], **common))
    else:
        thermal.append(dict(property='meltingPoint', kind='not-applicable', basis=basis, is_prior=prior, source=src,
                            notes='particulate: disperses in the carrier melt and never melts (melts=False)'))
    smoke = dict(common)
    if not row.get('melts', True) and row['smoke_low_c'] == INERT_SMOKE_KNOB:
        smoke.update(basis='knob', is_prior=True, notes='placeholder, not a measured onset: thermal_windows sets inert '
                     'minerals at 400 C, far above any wax window, so they never govern')
    high = row['smoke_high_c'] if row.get('smoke_high_c') else row['smoke_low_c']     # smoke_high_c = 0: onset only
    thermal.append(_span('smokePoint', row['smoke_low_c'], high, **smoke))
    out = [('thermal', '', '', thermal)]
    if row.get('mfi_note'):
        out.append(('process', 'melt-process', 'melt-process',
                    [dict(property='meltFlowNote', kind='text', text_value=row['mfi_note'], **common)]))
    return out


# ---------------------------------------------------------------------------------------------------------------
# mat-5: constituents. (material, constituent, role, volume_fraction, weight_fraction, form, basis, source, notes)

_FEM = 'FEMModelDefinition %s (standard_materials_seed) domain_json inclusion volumeFraction %s'
_L1 = 'the matrix named by scale row %s derived_from_name %s'
CONSTITUENTS = [
    ('beeswax-carnauba-blend', 'beeswax', 'matrix', 0.8, -1, '', 'cited',
     'MaterialScaleDefinition beeswax-carnauba-blend@L0 parameters_json volumeFractions [0.8, 0.2] (rule hybrid)', ''),
    ('beeswax-carnauba-blend', 'carnauba-wax', 'additive', 0.2, -1, '', 'cited',
     'MaterialScaleDefinition beeswax-carnauba-blend@L0 parameters_json volumeFractions [0.8, 0.2] (rule hybrid)', ''),
    ('wax-ferrite', 'ferrite', 'filler', 0.3, -1, 'particle', 'knob', _FEM % ('wax-ferrite-permeability', 0.3),
     'the modelled loading, not a fixed recipe (L0: bonded magnets 50-65 vol%)'),
    ('wax-ferrite', 'beeswax', 'matrix', 0.7, -1, '', 'derived', '1 - 0.3; ' + _L1 % ('wax-ferrite@L1', 'beeswax@L0'),
     'description says "wax matrix"; beeswax is the wax its L1 row derives from'),
    ('geopolymer-ferrite', 'ferrite', 'filler', 0.35, -1, 'particle', 'knob', _FEM % ('geopolymer-ferrite-permeability', 0.35),
     'the modelled loading'),
    ('geopolymer-ferrite', 'geopolymer', 'matrix', 0.65, -1, '', 'derived',
     '1 - 0.35; ' + _L1 % ('geopolymer-ferrite@L1', 'geopolymer@L0'), ''),
    ('sol-gel-ferrite', 'ferrite', 'filler', 0.25, -1, 'particle', 'knob', _FEM % ('solgel-ferrite-permeability', 0.25),
     'the modelled loading'),
    ('sol-gel-ferrite', 'sol-gel-silica', 'matrix', 0.75, -1, '', 'derived',
     '1 - 0.25; ' + _L1 % ('sol-gel-ferrite@L1', 'sol-gel-silica@L0'), ''),
    ('alumina-geopolymer', 'alumina-ceramic', 'filler', 0.4, -1, 'particle', 'knob', _FEM % ('alumina-geopolymer-thermal', 0.4),
     'the modelled loading (inclusion k 30 W/m.K = alumina-ceramic@L0)'),
    ('alumina-geopolymer', 'geopolymer', 'matrix', 0.6, -1, '', 'derived',
     '1 - 0.4; ' + _L1 % ('alumina-geopolymer@L1', 'geopolymer@L0'), ''),
    ('ferrite-ceramic', 'ferrite', 'filler', 0.4, -1, 'particle', 'knob', _FEM % ('ferrite-ceramic-permeability', 0.4),
     'the ceramic matrix is named by no row, so it is not recorded: the fraction sum stays incomplete and the rule of '
     'mixtures refuses'),
    ('nanoparticle-wax-composite', 'feox-nanoparticle', 'filler', 0.1, -1, 'particle', 'knob',
     _FEM % ('feox-wax-composite', 0.1) + ' (recipe option 3)',
     'the wax matrix is named by no row, so it is not recorded'),
    ('cnt-semiconductor-composite', 'carbon-nanotube', 'filler', 0.02, -1, 'short-fibre', 'knob',
     'FEMModelDefinition cnt-wax-percolation / cnt-geopolymer-percolation / cnt-solgel-percolation inclusion volumeFraction 0.02',
     'one loading across three media (L1-wax / -geopolymer / -solgel): the medium is per variant, so no matrix row'),
    ('galvanized-bio-steel', 'plain-bio-steel', 'matrix', -1, -1, '', 'undetermined',
     'bio_alloys_seed galvanized-bio-steel notes: "Plain bio-steel + a bio-phosphate conversion coat + a bio-zinc hot-dip"',
     'the substrate; fractions not stated'),
    ('galvanized-bio-steel', 'zinc-metal', 'coating', -1, -1, 'coating', 'undetermined',
     'bio_alloys_seed galvanized-bio-steel notes (bio-zinc hot-dip)',
     'fractions not stated; the phosphate conversion coat has no core material yet'),
]


def constituent_rows():
    out = []
    for mat, cname, role, vf, wf, form, basis, src, notes in CONSTITUENTS:
        out.append(dict(name='%s|%s' % (mat, cname), material_name=mat, constituent_name=cname, role=role,
                        volume_fraction=float(vf), weight_fraction=float(wf), form=form, basis=basis, source=src,
                        provenance_id=PROV5, notes=notes))
    return out


def seed_rows():
    """{class: rows} contributed by materialsScience (MSM, MaterialSection, MaterialPropertyValue, MaterialConstituent)."""
    out = {'MaterialsScienceMaterial': [], 'MaterialConstituent': constituent_rows(), 'MaterialSection': [],
           'MaterialPropertyValue': []}
    for prof, (name, aliases, display, category, tags) in NEW_FROM_PROFILES.items():
        out['MaterialsScienceMaterial'].append(dict(
            name=name, display_name=display, material_kind='pure', category=category,
            tags_json=json.dumps(sorted(set(tags) | {'thermal-window'})), aliases_json=json.dumps(sorted({prof} - {name}) + aliases),
            description='Named by ThermalProcessingProfile %r (wax-formulation additive / filler); holds only its melt and '
                        'smoke facts until more is entered.' % prof, provenance_id=PROV))
    out['MaterialsScienceMaterial'].append(dict(
        name='zinc-metal', display_name='Zinc (metal)', material_kind='pure', category='elemental',
        element_symbols_json=json.dumps(['Zn']), tags_json=json.dumps(['metal', 'zinc', 'casting']),
        aliases_json=json.dumps(['zinc']), provenance_id=PROV,
        description='The galvanizing feedstock and the metal a fireclay mold can pour (casting CastingMaterialThermalProfile '
                    'zinc-cast; bio-zinc hot-dip of galvanized-bio-steel). Not zamak (a Zn-Al alloy) and not a plating.'))
    seen = set()
    for row in SEED_THERMAL_PROFILES:
        mat = core_name(row['name'])
        for section, condition, model, values in profile_values(row):
            srow, vrows = section_seed_rows(mat, section, values, condition=condition, model=model,
                                            contributed_by='materialsScience', provenance_id=PROV)
            if srow['name'] not in seen:
                seen.add(srow['name'])
                out['MaterialSection'].append(srow)
            out['MaterialPropertyValue'].extend(vrows)
    return out


def seed_pairs():
    from materialsScience.materials_basis import MaterialsScienceMaterial
    from materialsScience.material_sections import MaterialConstituent, MaterialPropertyValue, MaterialSection
    rows = seed_rows()
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, rows['MaterialsScienceMaterial']),
            ('MaterialConstituent', MaterialConstituent, rows['MaterialConstituent']),
            ('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]


MSCI_MATERIAL_PROCESS_SEED_PAIRS = seed_pairs()
