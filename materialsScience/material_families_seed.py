"""
@module materialsScience.material_families_seed

Seed rows of the material family tree (mfr-1; D-mfr-1..5, Dustin 2026-12-10).

FAMILY ROWS are new core materials with material_kind 'family': definitions by rule (class + dominant element, or a
designation window). They hold no measured values; children inherit nothing from them until a value is seeded there.
New intermediate rows (aluminium-6061, aluminium-6105) are the sole precursors of the existing temper rows (D-mfr-3).

Only materials whose family is clear are placed. The rest stay unplaced and are listed by the family-tree analysis (an
honest gap, not a guess): magnets (ndfeb, alnico, mnal-tau, fe16n2), coatings and platings, waxes, woods, composites,
clays and most polymers.
"""
import json

PROV = 'mfr-1'
RULED = 'Dustin 2026-12-10 (D-mfr-1..5)'


def _fam(name, display, cls, description, aliases=(), symbols=()):
    return dict(name=name, display_name=display, description=description, material_kind='family', category='',
                tags_json=json.dumps(['family', cls]), legacy_material_id='', raw_material_name='',
                reference_material_name='', element_symbols_json=json.dumps(list(symbols)),
                aliases_json=json.dumps(list(aliases)), provenance_id=PROV,
                notes='Family definition by rule (mfr-1): holds no measured values of its own.')


def _grade(name, display, description, aliases=(), symbols=()):
    """A designation-level material (the sole precursor of an existing temper row, D-mfr-3)."""
    return dict(name=name, display_name=display, description=description, material_kind='pure', category='structural',
                tags_json=json.dumps(['metal']), legacy_material_id='', raw_material_name='', reference_material_name='',
                element_symbols_json=json.dumps(list(symbols)), aliases_json=json.dumps(list(aliases)),
                provenance_id=PROV, notes='Designation-level row: the untempered alloy; tempers are its children (D-mfr-3).')


def _std_child(name, display, description, parent, cls_tag, symbols=()):
    """mfr-3 (D-mfr-5): a standard-meeting child: the parent narrowed by a requirement set (lineage rule `meets`)."""
    return dict(name=name, display_name=display, description=description, material_kind='pure', category='',
                tags_json=json.dumps([cls_tag, 'standard-meeting']), legacy_material_id='', raw_material_name='',
                reference_material_name=parent, element_symbols_json=json.dumps(list(symbols)),
                aliases_json='[]', provenance_id='mfr-3',
                notes='Standard-meeting child (mfr-3): valid only while every requirement in its lineage rule gives '
                      '"meets" (material-family-check). Holds no values of its own; reads its parent\'s.')


SEED_FAMILY_MATERIALS = [
    # ---- enamels (Dustin 2026-12-17): coatings fused or baked onto a surface; wire enamels are the flexible
    #      electrical ones, one child per chemistry / thermal class (rows in mech.custom.material_enamels) ----
    _fam('enamel-family', 'Enamels', 'polymer', 'Coatings baked or fused onto a surface as a continuous film.'),
    _fam('wire-enamel-family', 'Wire enamels (magnet-wire film insulation)', 'polymer',
         'Flexible insulating films on winding wire, rated by thermal class (the temperature of a 20 000 h life). '
         'Rigid insulators baked into a spool are not wire enamels.'),
    # ---- metals ----
    _fam('aluminium-metal', 'Aluminium-dominant metals', 'metal', 'Metals whose largest mass fraction is aluminium.',
         symbols=['Al']),
    _fam('aluminium-wrought-6xxx', 'Aluminium 6xxx wrought alloys', 'metal',
         'Wrought Al-Mg-Si alloys (Aluminum Association 6xxx series).', symbols=['Al', 'Mg', 'Si']),
    _fam('aluminium-cast-alloy', 'Aluminium casting alloys', 'metal', 'Aluminium alloys made for casting (Si-rich).',
         symbols=['Al', 'Si']),
    _grade('aluminium-6061', 'Aluminium 6061', 'AA 6061 (Al-Mg-Si-Cu), any temper not stated.', symbols=['Al', 'Mg', 'Si']),
    _grade('aluminium-6105', 'Aluminium 6105', 'AA 6105 (Al-Mg-Si), any temper not stated.', symbols=['Al', 'Mg', 'Si']),
    _fam('iron-metal', 'Iron-dominant metals', 'metal', 'Metals whose largest mass fraction is iron (steels, irons, '
         'iron aluminides).', symbols=['Fe']),
    _fam('copper-metal', 'Copper-dominant metals', 'metal', 'Copper and copper alloys (brasses).', symbols=['Cu']),
    _fam('brass-family', 'Brasses', 'metal', 'Copper-zinc alloys.', symbols=['Cu', 'Zn']),
    _fam('zinc-metal-family', 'Zinc-dominant metals', 'metal', 'Zinc and zinc alloys (zamak).', symbols=['Zn']),
    _fam('nickel-metal-family', 'Nickel-dominant metals', 'metal', 'Nickel and nickel alloys.', symbols=['Ni']),
    _fam('lead-metal', 'Lead-dominant metals', 'metal', 'Lead and lead alloys.', symbols=['Pb']),
    _fam('tungsten-metal', 'Tungsten-dominant metals', 'metal', 'Tungsten and tungsten alloys.', symbols=['W']),
    _fam('silicon-semimetal', 'Silicon (elemental)', 'semimetal', 'Elemental silicon and its doped forms.',
         symbols=['Si']),
    # ---- oxide ceramics ----
    _fam('aluminium-oxide-ceramic', 'Aluminium oxide ceramics', 'oxide-ceramic',
         'Ceramics whose main oxide is alumina (Al2O3). Separate from aluminium metals (D-mfr-2: class first).',
         symbols=['Al', 'O']),
    _fam('iron-oxide-ceramic', 'Iron oxide ceramics', 'oxide-ceramic', 'Iron oxides and ferrites.', symbols=['Fe', 'O']),
    _fam('ferrite-family', 'Ferrites', 'oxide-ceramic', 'Ferrimagnetic iron oxide ceramics (spinel and hexagonal).',
         symbols=['Fe', 'O']),
    _fam('silicon-oxide', 'Silicon oxides (silica)', 'oxide-ceramic', 'Silica in its crystalline, amorphous and '
         'biogenic forms.', symbols=['Si', 'O']),
    # ---- glass ----
    _fam('silicate-glass', 'Silicate glasses', 'glass', 'Glasses built on a silica network.', symbols=['Si', 'O']),
    # ---- polymers (by polymer family; the dominant element would be C for all of them) ----
    _fam('polyamide', 'Polyamides (nylons)', 'polymer', 'Polymers with amide links in the backbone.'),
    _fam('acetal-family', 'Acetals (polyoxymethylene)', 'polymer', 'Polyoxymethylene homopolymers and copolymers (POM).',
         symbols=['C', 'H', 'O']),
    # ---- mfr-3: standard-meeting children (D-mfr-5) ----
    _std_child('stainless-304-nsf51', 'Stainless 304 (NSF/ANSI 51 food zone)',
               '304 stainless qualified for a food zone under NSF/ANSI 51 (Cr >= 16 %).', 'stainless-304', 'metal',
               symbols=['Fe', 'Cr', 'Ni']),
    _std_child('pom-food-contact-177.2470', 'POM copolymer (21 CFR 177.2470 food contact)',
               'Acetal copolymer conforming to 21 CFR 177.2470: identity and extractives limit, shown by a supplier '
               'declaration.', 'pom', 'polymer', symbols=['C', 'H', 'O']),
    _fam('polylactide', 'Polylactides (PLA)', 'polymer', 'Polylactic acid and its blends.'),
    _fam('thermoplastic-polyurethane', 'Thermoplastic polyurethanes', 'elastomer', 'TPU grades by isocyanate.'),
    _fam('polyethylene', 'Polyethylenes', 'polymer', 'Polyethylene grades by molecular weight and source.'),
]


def _lin(name, parent, cls, rule=None, via='', notes='', basis='ruling', source=RULED, decision='D-mfr-1/2'):
    return dict(name=name, parent_ref=parent, material_class=cls, defining_rule_json=json.dumps(rule or {}),
                via_process=via, basis=basis, source=source, decision_ref=decision, is_prior=True, provenance_id=PROV,
                notes=notes)


SOLE = {'sole_precursor': True}
TEMPER = 'D-mfr-3'

SEED_MATERIAL_LINEAGE = [
    # ---- enamels (Dustin 2026-12-17) ----
    _lin('enamel-family', '', 'polymer', {'coating': 'enamel'}, source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-family', 'enamel-family', 'polymer', {'use': 'magnet-wire film insulation'},
         source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-oleoresinous', 'wire-enamel-family', 'polymer', {'thermal_class_c': 105, 'chemistry': 'oleoresinous'},
         source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-polyvinyl-formal', 'wire-enamel-family', 'polymer', {'thermal_class_c': 105, 'chemistry': 'polyvinyl formal'},
         source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-polyurethane-155', 'wire-enamel-family', 'polymer', {'thermal_class_c': 155, 'chemistry': 'polyurethane'},
         source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-polyurethane-180', 'wire-enamel-family', 'polymer', {'thermal_class_c': 180, 'chemistry': 'polyurethane'},
         source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-polyester-imide-180', 'wire-enamel-family', 'polymer', {'thermal_class_c': 180, 'chemistry': 'polyester-imide'},
         source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-polyester-amide-imide-200', 'wire-enamel-family', 'polymer', {'thermal_class_c': 200, 'chemistry': 'polyester + amide-imide'},
         source='Dustin 2026-12-17', decision='enamel section'),
    _lin('wire-enamel-polyimide-240', 'wire-enamel-family', 'polymer', {'thermal_class_c': 240, 'chemistry': 'polyimide'},
         source='Dustin 2026-12-17', decision='enamel section'),
    # ---- aluminium metals ----
    _lin('aluminium-metal', '', 'metal', {'dominant': 'Al'}),
    _lin('aluminium', 'aluminium-metal', 'metal', {'designation': 'AA 1xxx (commercially pure)'}),
    _lin('aluminium-conductor', 'aluminium', 'metal', {'designation': 'electrical-conductor grade'}),
    _lin('aluminium-wrought-6xxx', 'aluminium-metal', 'metal', {'designation': 'AA 6xxx', 'alloying': ['Mg', 'Si']}),
    _lin('aluminium-6060', 'aluminium-wrought-6xxx', 'metal', {'designation': 'AA 6060'}),
    _lin('aluminium-6061', 'aluminium-wrought-6xxx', 'metal', {'designation': 'AA 6061'}),
    _lin('aluminium-6061-t6', 'aluminium-6061', 'metal', SOLE, via='T6: solution heat treat + artificial age',
         decision=TEMPER, source='Dustin 2026-12-10: "T6 would have the original 6061 as the parent"'),
    _lin('aluminium-6063', 'aluminium-wrought-6xxx', 'metal', {'designation': 'AA 6063'}),
    _lin('aluminium-6105', 'aluminium-wrought-6xxx', 'metal', {'designation': 'AA 6105'}),
    _lin('aluminium-6105-t5', 'aluminium-6105', 'metal', SOLE, via='T5: cooled from shaping + artificial age',
         decision=TEMPER),
    _lin('aluminium-cast-alloy', 'aluminium-metal', 'metal', {'designation': 'casting alloys', 'alloying': ['Si']}),
    _lin('aluminium-diecast', 'aluminium-cast-alloy', 'metal', {'designation': 'die-casting alloy (grade not stated)'}),
    _lin('aluminium-a390', 'aluminium-cast-alloy', 'metal', {'designation': 'A390 (hypereutectic Al-Si)'}),
    # ---- iron metals ----
    _lin('iron-metal', '', 'metal', {'dominant': 'Fe'}),
    _lin('carbon-steel', 'iron-metal', 'metal', {'designation': 'plain carbon steels'}),
    _lin('steel-s235', 'carbon-steel', 'metal', {'designation': 'EN 10025 S235'}),
    _lin('steel-s355', 'carbon-steel', 'metal', {'designation': 'EN 10025 S355'}),
    _lin('steel-sphc', 'carbon-steel', 'metal', {'designation': 'JIS G3131 SPHC'}),
    _lin('steel-cord', 'carbon-steel', 'metal', {'designation': 'high-carbon cord wire'}),
    _lin('tool-steel', 'iron-metal', 'metal', {'designation': 'tool steels (hardened)'}),
    _lin('stainless-steel', 'iron-metal', 'metal', {'min': {'Cr': 10.5}}),
    _lin('stainless-304', 'stainless-steel', 'metal', {'designation': 'UNS S30400'}),
    _lin('stainless-316', 'stainless-steel', 'metal', {'designation': 'UNS S31600'}),
    _lin('stainless-316l', 'stainless-316', 'metal', {'designation': 'UNS S31603: C <= 0.03 % (a narrower 316)'}),
    _lin('stainless-420', 'stainless-steel', 'metal', {'designation': 'UNS S42000'}),
    _lin('stainless-430', 'stainless-steel', 'metal', {'designation': 'UNS S43000'}),
    _lin('stainless-440c', 'stainless-steel', 'metal', {'designation': 'UNS S44004'}),
    _lin('electrical-steel', 'iron-metal', 'metal', {'designation': 'Fe-Si electrical steel', 'alloying': ['Si']}),
    _lin('iron-aluminide', 'iron-metal', 'metal', {'designation': 'Fe3Al-based alloys', 'alloying': ['Al']}),
    _lin('carbonyl-iron', 'iron-metal', 'metal', {'designation': 'carbonyl iron powder (near-pure Fe)'}),
    # ---- copper / zinc / nickel / lead / tungsten ----
    _lin('copper-metal', '', 'metal', {'dominant': 'Cu'}),
    _lin('copper', 'copper-metal', 'metal', {'designation': 'commercially pure copper'}),
    _lin('brass-family', 'copper-metal', 'metal', {'alloying': ['Zn']},
         notes="not 'brass': that is an alias of brass-leaded"),
    _lin('brass-cuzn', 'brass-family', 'metal', {'designation': 'Cu-Zn brass (grade not stated)'}),
    _lin('brass-leaded', 'brass-family', 'metal', {'designation': 'CuZn39Pb3'}),
    _lin('brass-lead-free', 'brass-family', 'metal', {'designation': 'lead-free brass'}),
    _lin('zinc-metal-family', '', 'metal', {'dominant': 'Zn'}),
    _lin('zinc-metal', 'zinc-metal-family', 'metal', {'designation': 'commercially pure zinc'}),
    _lin('zamak', 'zinc-metal-family', 'metal', {'designation': 'Zamak (Zn-Al) die-casting alloys'}),
    _lin('nickel-metal-family', '', 'metal', {'dominant': 'Ni'}),
    _lin('nickel-metal', 'nickel-metal-family', 'metal', {'designation': 'commercially pure nickel'}),
    _lin('lead-metal', '', 'metal', {'dominant': 'Pb'}),
    _lin('lead', 'lead-metal', 'metal', {'designation': 'lead'}),
    _lin('tungsten-metal', '', 'metal', {'dominant': 'W'}),
    _lin('tungsten', 'tungsten-metal', 'metal', {'designation': 'tungsten'}),
    # ---- silicon ----
    _lin('silicon-semimetal', '', 'semimetal', {'dominant': 'Si'}),
    _lin('silicon', 'silicon-semimetal', 'semimetal', {'designation': 'elemental silicon'}),
    _lin('polysilicon-doped', 'silicon', 'semimetal', SOLE, via='doping (B / P / As) of polysilicon', decision=TEMPER,
         notes='doping adds ppm-level dopant: composition kept to the window, so a child, not a relation'),
    # ---- oxide ceramics ----
    _lin('aluminium-oxide-ceramic', '', 'oxide-ceramic', {'dominant': 'Al', 'oxide': 'Al2O3'}),
    _lin('alumina-ceramic', 'aluminium-oxide-ceramic', 'oxide-ceramic', {'designation': 'dense alumina'}),
    _lin('ceramic-glazed', 'alumina-ceramic', 'oxide-ceramic', SOLE, via='glazing + firing', decision=TEMPER,
         notes='was reference_material_name = alumina-ceramic'),
    _lin('iron-oxide-ceramic', '', 'oxide-ceramic', {'dominant': 'Fe', 'oxide': 'FexOy'}),
    _lin('magnetite', 'iron-oxide-ceramic', 'oxide-ceramic', {'designation': 'Fe3O4'}),
    _lin('maghemite', 'iron-oxide-ceramic', 'oxide-ceramic', {'designation': 'gamma-Fe2O3'}),
    _lin('ferrite-family', 'iron-oxide-ceramic', 'oxide-ceramic', {'designation': 'ferrites (spinel + hexagonal)'}),
    _lin('ferrite', 'ferrite-family', 'oxide-ceramic', {'designation': 'ferrite (type not stated)'}),
    _lin('mnzn-ferrite', 'ferrite-family', 'oxide-ceramic', {'designation': 'MnZn spinel ferrite'}),
    _lin('nizn-ferrite', 'ferrite-family', 'oxide-ceramic', {'designation': 'NiZn spinel ferrite'}),
    _lin('barium-hexaferrite', 'ferrite-family', 'oxide-ceramic', {'designation': 'BaFe12O19'}),
    _lin('strontium-hexaferrite', 'ferrite-family', 'oxide-ceramic', {'designation': 'SrFe12O19'}),
    _lin('hexaferrite-sintered', 'ferrite-family', 'oxide-ceramic', {'designation': 'sintered hexaferrite (Ba/Sr)'}),
    _lin('silicon-oxide', '', 'oxide-ceramic', {'dominant': 'O', 'oxide': 'SiO2'},
         notes='by mass O is the largest fraction of SiO2 (53 %); the family is named for the silica network'),
    _lin('silicon-dioxide-thermal', 'silicon-oxide', 'oxide-ceramic', {'designation': 'thermally grown SiO2'}),
    _lin('sol-gel-silica', 'silicon-oxide', 'oxide-ceramic', {'designation': 'sol-gel silica'}),
    _lin('bio-fused-silica', 'silicon-oxide', 'oxide-ceramic', {'designation': 'fused silica from biogenic silica'}),
    _lin('silica-flour', 'silicon-oxide', 'oxide-ceramic', {'designation': 'ground crystalline silica'}),
    # ---- glass ----
    _lin('silicate-glass', '', 'glass', {'network': 'SiO2'}),
    _lin('borosilicate-glass', 'silicate-glass', 'glass', {'designation': 'borosilicate'}),
    _lin('glass-fibre', 'silicate-glass', 'glass', {'designation': 'glass fibre (E-glass type not stated)'}),
    # ---- polymers ----
    _lin('polyamide', '', 'polymer', {'polymer': 'polyamide'}),
    _lin('pa6', 'polyamide', 'polymer', {'designation': 'PA6'}),
    _lin('pa66', 'polyamide', 'polymer', {'designation': 'PA66'}),
    _lin('pa11', 'polyamide', 'polymer', {'designation': 'PA11'}),
    _lin('acetal-family', '', 'polymer', {'polymer': 'acetal'}, decision='mfr-3'),
    _lin('pom', 'acetal-family', 'polymer', {'designation': 'POM (homo- or copolymer not stated)'}, decision='mfr-3'),
    # mfr-3 (D-mfr-5): children defined by the requirements they meet (checked through material_standards)
    _lin('stainless-304-nsf51', 'stainless-304', 'metal', {'meets': ['nsf-ansi-51:food-zone-stainless-cr']},
         decision='D-mfr-5', source='Dustin 2026-12-10 (D-mfr-5); requirement from material_standards'),
    _lin('pom-food-contact-177.2470', 'pom', 'polymer', {'meets': ['cfr-21-177:pom-food-contact-declaration']},
         decision='D-mfr-5', source='Dustin 2026-12-10 (D-mfr-5); requirement from material_standards',
         notes='Valid once a MaterialUseEvidence row holds the supplier declaration; until then the check shows '
               '"needs-evidence". The bought rod / pellet stay feedstock specs (pom@rod-food-contact).'),
    _lin('polylactide', '', 'polymer', {'polymer': 'polylactide'}),
    _lin('pla', 'polylactide', 'polymer', {'designation': 'PLA'}),
    _lin('pla-plus', 'polylactide', 'polymer', {'designation': 'modified PLA ("PLA+", blend not stated)'}),
    _lin('thermoplastic-polyurethane', '', 'elastomer', {'polymer': 'polyurethane (thermoplastic)'}),
    _lin('tpu', 'thermoplastic-polyurethane', 'elastomer', {'designation': 'TPU (Shore 95A)'}),
    _lin('tpu-mdi', 'thermoplastic-polyurethane', 'elastomer', {'designation': 'MDI-based TPU'}),
    _lin('tpu-tdi', 'thermoplastic-polyurethane', 'elastomer', {'designation': 'TDI-based TPU'}),
    _lin('polyethylene', '', 'polymer', {'polymer': 'polyethylene'}),
    _lin('uhmwpe', 'polyethylene', 'polymer', {'designation': 'UHMWPE'}),
    _lin('polyethylene-recycled', 'polyethylene', 'polymer', {'designation': 'recycled PE (grade not stated)'}),
]


def family_seed_pairs():
    from materialsScience.material_families import MaterialLineage
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from materialsScience.material_families_analyses import SEED_FAMILY_ANALYSES, SEED_FAMILY_SOLUTIONS
    return [('MaterialLineage', MaterialLineage, SEED_MATERIAL_LINEAGE),
            ('AnalysisDefinition', AnalysisDefinition, SEED_FAMILY_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_FAMILY_SOLUTIONS)]
