"""
@module magnetics.custom.material_core

mat-3 (MATERIALS_UNIFICATION_PLAN): magnetics contributes its 33 material options to the ONE material model, the way
mech/custom/material_core.py did for mech (mat-2).

* Every MagneticMaterialOption gets a core MaterialsScienceMaterial (CORE_NAMES). Where the core already has the same
  substance it is REUSED (the four standard composites the options already pointed at, wax-ferrite, sol-gel silica,
  geopolymer, alumina ceramic, galvanized bio-steel, and mech's ndfeb); otherwise magnetics creates it (NEW_CORES),
  with the option id(s) as aliases.
* properties_json becomes section + value rows through the materialsScience vocabulary (canonical SI). Each value
  keeps the option's provenance tag as its basis (basis_of) and in its source,
  'magnetics MagneticMaterialOption <id> (<tag>)', and its note. Every value is a prior (is_prior True): the option
  rows are priors and no value carries a citation. A value the option states as None with provenance 'n/a' becomes a
  declared not-applicable value (reason = its note), not a gap.
* Two contributors never share one (material, section, condition) with different numbers. When a reused core already
  holds a section (the materialsScience L0 values, materialsScience.scale_l0_values) with any of the same keys, or the
  core is owned by another module (mech's ndfeb: magnetics cannot see its rows), the option's section is written
  under condition = the option id, and the option records that condition in msci_condition; material_view reads a
  facet's condition first and falls back to the default state.
* MagneticMaterialOption keeps its properties_json as the mirror (nothing removed or flipped core-first here).

Pure functions; the seed pairs live in magnetics.magnet_core_seed.
"""
import json
import re

PROV = 'mat-3-magnetics'

CORE_NAMES = {
    'opt-magnetite-powder': 'magnetite', 'opt-carbonyl-iron': 'carbonyl-iron', 'opt-maghemite': 'maghemite',
    'opt-nizn-ferrite-powder': 'nizn-ferrite', 'opt-mnzn-ferrite-powder': 'mnzn-ferrite',
    'opt-geopolymer-ferrite': 'geopolymer-ferrite', 'opt-solgel-ferrite': 'sol-gel-ferrite',
    'opt-plain-solgel-mortar': 'sol-gel-silica', 'opt-wax-ferrite': 'wax-ferrite',
    'opt-fired-ferrite-ceramic': 'ferrite-ceramic', 'opt-electrical-steel': 'electrical-steel',
    'opt-srfe12o19': 'strontium-hexaferrite', 'opt-bafe12o19': 'barium-hexaferrite',
    'opt-bonded-hexaferrite-geopolymer': 'hexaferrite-geopolymer-bonded', 'opt-sintered-hexaferrite': 'hexaferrite-sintered',
    'opt-aligned-magnetite-chains': 'aligned-magnetite-chains', 'opt-fe16n2': 'fe16n2', 'opt-mnal-tau': 'mnal-tau',
    'opt-alnico': 'alnico', 'opt-exchange-spring': 'exchange-spring-nanocomposite', 'opt-ndfeb': 'ndfeb',
    'opt-copper-magnet-wire': 'copper', 'opt-aluminum-wire': 'aluminium-conductor',
    'opt-ferrite-cnt-composite': 'ferrite-cnt-composite', 'opt-graphite-composite': 'graphite-composite',
    'opt-cnt-yarn': 'cnt-yarn', 'opt-plain-geopolymer': 'geopolymer', 'opt-fired-ceramic': 'fired-ceramic',
    'opt-hexaferrite-pm-ring': 'hexaferrite-sintered', 'opt-alumina': 'alumina-ceramic',
    'opt-ptfe-graphite-pad': 'ptfe-graphite', 'opt-galvanized-bio-steel': 'galvanized-bio-steel',
    'opt-brass-cuzn': 'brass-cuzn',
    # pms-1 (2026-12-22): measured rows from open papers
    'opt-fe16n2-sps-bulk': 'fe16n2', 'opt-sfo-bonded-aligned': 'hexaferrite-polymer-bonded',
    'opt-sfo-fe-dipolar-bonded': 'hexaferrite-iron-bonded',
    # pms-4 (2026-12-22): advanced SRM cores and nanocomposite conductors
    'opt-go-steel-hi-b': 'grain-oriented-steel', 'opt-fesi-6p5': 'silicon-steel-6p5', 'opt-feco-49-2v': 'iron-cobalt-49',
    'opt-amorphous-fesib': 'amorphous-fesib', 'opt-nanomet': 'nanocrystalline-fecosibpcu',
    'opt-finemet-type': 'nanocrystalline-fesibnbcu', 'opt-smc-iron-epoxy': 'soft-magnetic-composite',
    'opt-no20-thin-steel': 'non-oriented-steel-0p2', 'opt-anisotropic-smc': 'anisotropic-smc',
    'opt-cu-cnt-cucr-bulk': 'cu-cnt-composite', 'opt-cu-graphene-wire': 'graphene-coated-copper',
    'opt-cu-cnt-wire-commercial': 'cu-cnt-composite',
}

#: reused cores whose identity row another DOMAIN module seeds (magnetics may not import it): always conditioned.
OTHER_MODULE_CORES = {'ndfeb': 'mech (mech.custom.material_core; its aliases already include opt-ndfeb)'}

#: an existing msci_material_ref this slice changes, and why (reported in the plan and the selftest).
CORRECTED_REFS = {
    'opt-alumina': ('alumina-geopolymer', 'alumina-ceramic',
                    'the option is dense sintered alumina (1600 HV, E 370 GPa, a jewel / pin contact); alumina-geopolymer '
                    'is the firebrick feasibility composite. The old link would have hung pure-alumina values on it.'),
}

# name: (display_name, material_kind, category, tags, description)
NEW_CORES = {
    'magnetite': ('Magnetite (Fe3O4)', 'pure', 'filler', ['oxide', 'soft-magnetic', 'powder'], 'Soft-magnetic iron oxide.'),
    'carbonyl-iron': ('Carbonyl / atomized iron', 'pure', 'filler', ['metal', 'soft-magnetic', 'powder'],
                      'Fine iron powder; the filler of powdered-iron cores.'),
    'maghemite': ('Maghemite (gamma-Fe2O3)', 'pure', 'filler', ['oxide', 'magnetic', 'powder'], 'Magnetite oxidation product.'),
    'nizn-ferrite': ('NiZn ferrite', 'pure', 'filler', ['oxide', 'ferrite', 'soft-magnetic'],
                     'Insulating high-frequency soft spinel ferrite (a soft grade of the ferrite family).'),
    'mnzn-ferrite': ('MnZn ferrite', 'pure', 'filler', ['oxide', 'ferrite', 'soft-magnetic'],
                     'Soft spinel ferrite (a soft grade of the ferrite family).'),
    'electrical-steel': ('Electrical (silicon) steel laminations', 'mixture', 'structural', ['metal', 'steel', 'soft-magnetic'],
                         'Benchmark soft-magnetic steel (reference only in magnetics).'),
    'strontium-hexaferrite': ('Strontium hexaferrite (SrFe12O19)', 'pure', 'filler', ['oxide', 'ferrite', 'hard-magnetic'],
                              'Hard hexagonal ferrite (a hard grade of the ferrite family).'),
    'barium-hexaferrite': ('Barium hexaferrite (BaFe12O19)', 'pure', 'filler', ['oxide', 'ferrite', 'hard-magnetic'],
                           'Hard hexagonal ferrite (a hard grade of the ferrite family).'),
    'hexaferrite-geopolymer-bonded': ('Bonded hexaferrite in geopolymer (isotropic)', 'composite', 'composite',
                                      ['composite', 'hard-magnetic', 'castable'], 'Hexaferrite powder bonded in geopolymer.'),
    'hexaferrite-sintered': ('Sintered hexaferrite (ceramic magnet)', 'pure', 'structural', ['ceramic', 'ferrite', 'hard-magnetic'],
                             'Sintered Sr/Ba hexaferrite parts (ring magnets).'),
    'aligned-magnetite-chains': ('Field-aligned magnetite chains (semi-hard)', 'composite', 'composite',
                                 ['composite', 'magnetic', 'castable'], 'Magnetite chained by a field during cure.'),
    'fe16n2': ('alpha"-Fe16N2', 'pure', 'filler', ['metal', 'nitride', 'hard-magnetic', 'theoretical'], 'Iron nitride magnet phase.'),
    'mnal-tau': ('MnAl tau-phase', 'pure', 'filler', ['metal', 'hard-magnetic', 'theoretical'], 'Metastable MnAl magnet phase.'),
    'alnico': ('Alnico', 'mixture', 'structural', ['metal', 'hard-magnetic', 'cast'], 'Al-Ni-Co cast magnet alloy.'),
    'exchange-spring-nanocomposite': ('Exchange-spring nanocomposite', 'composite', 'composite',
                                      ['composite', 'hard-magnetic', 'theoretical'], 'Hard + soft phases coupled at ~10 nm.'),
    'copper': ('Copper', 'pure', 'elemental', ['metal', 'conductor'], 'Copper (magnetics: enamelled magnet wire).'),
    'aluminium-conductor': ('Aluminium conductor (winding wire)', 'pure', 'structural', ['metal', 'aluminium', 'conductor'],
                            'Aluminium winding wire; the alloy is not stated by the option.'),
    'ferrite-cnt-composite': ('Ferrite-CNT composite', 'composite', 'composite', ['composite', 'magnetic', 'conductor'],
                              'Ferrite + CNT sol-gel mortar (magnetic + signal).'),
    'graphite-composite': ('Graphite / carbon-black composite', 'composite', 'composite', ['composite', 'conductor'],
                           'Percolated graphite in a binder (resistive trace).'),
    'cnt-yarn': ('CNT yarn', 'pure', 'filler', ['carbon', 'conductor', 'theoretical'], 'Spun carbon-nanotube yarn.'),
    'fired-ceramic': ('Fired ceramic (structural rung)', 'composite', 'structural', ['ceramic', 'structural'],
                      'Fired ceramic body (Table 8.8 structural rung).'),
    'ptfe-graphite': ('PTFE / graphite', 'composite', 'composite', ['polymer', 'composite', 'tribology'], 'Dry-slide pad compound.'),
    'hexaferrite-polymer-bonded': ('Hexaferrite, polymer-bonded (injection-moulded, aligned)', 'composite', 'composite',
                                   ['composite', 'ferrite', 'hard-magnetic'], 'SrFe12O19 powder in a polymer binder, '
                                   'field-aligned while moulded.'),
    'hexaferrite-iron-bonded': ('Hexaferrite + iron particles, polymer-bonded (hard-soft hybrid)', 'composite',
                                'composite', ['composite', 'ferrite', 'hard-magnetic', 'soft-magnetic', 'hybrid'],
                                'SrFe12O19 with 10 vol% Fe particles, aligned and polymer-bonded; dipolar, not '
                                'exchange-coupled.'),
    'grain-oriented-steel': ('Grain-oriented electrical steel (Goss texture)', 'mixture', 'structural',
                             ['metal', 'steel', 'soft-magnetic', 'anisotropic'], 'Fe-3Si sheet with its easy axis along '
                             'the rolling direction.'),
    'silicon-steel-6p5': ('High-silicon steel, 6.5 % Si', 'mixture', 'structural', ['metal', 'steel', 'soft-magnetic'],
                          'CVD-siliconised thin sheet; high resistivity.'),
    'iron-cobalt-49': ('Iron-cobalt Fe-49Co-2V', 'mixture', 'structural', ['metal', 'soft-magnetic', 'cobalt'],
                       'The highest-saturation soft alloy.'),
    'amorphous-fesib': ('Amorphous Fe-Si-B ribbon', 'mixture', 'structural', ['metal', 'soft-magnetic', 'amorphous'],
                        'Melt-spun glassy ribbon.'),
    'nanocrystalline-fecosibpcu': ('Nanocrystalline Fe-Co-Si-B-P-Cu ribbon (NANOMET type)', 'mixture', 'structural',
                                   ['metal', 'soft-magnetic', 'nanocrystalline'], 'Annealed ribbon, high saturation.'),
    'nanocrystalline-fesibnbcu': ('Nanocrystalline Fe-Si-B-Nb-Cu ribbon (FINEMET type)', 'mixture', 'structural',
                                  ['metal', 'soft-magnetic', 'nanocrystalline'], 'Annealed ribbon, high frequency.'),
    'soft-magnetic-composite': ('Soft magnetic composite (insulated iron powder)', 'composite', 'composite',
                                ['composite', 'metal', 'soft-magnetic', 'pressed'], 'Iron powder with an insulating '
                                'binder, pressed and cured.'),
    'non-oriented-steel-0p2': ('Thin non-oriented electrical steel (0.20 mm)', 'mixture', 'structural',
                               ['metal', 'steel', 'soft-magnetic'], 'Thin-gauge lamination steel.'),
    'anisotropic-smc': ('Field-aligned iron-powder composite (anisotropic SMC)', 'composite', 'composite',
                        ['composite', 'metal', 'soft-magnetic', 'anisotropic', 'theoretical'],
                        'SMC aligned by field pulses before pressing.'),
    'cu-cnt-composite': ('Copper-carbon nanotube composite', 'composite', 'composite', ['composite', 'metal',
                         'conductor', 'carbon'], 'Copper with dispersed or infiltrated carbon nanotubes.'),
    'graphene-coated-copper': ('Graphene-coated copper wire', 'composite', 'composite', ['composite', 'metal',
                               'conductor', 'carbon'], 'CVD graphene on copper wire.'),
    'brass-cuzn': ('Brass (Cu-Zn, clock-pinion alloy)', 'mixture', 'structural', ['metal', 'brass'],
                   'Copper-zinc brass of clock pinions (the hardness note names cold-worked CuZn37).'),
}


def _source(option_names, tag):
    return 'magnetics MagneticMaterialOption %s (%s)' % (', '.join(option_names), tag)


def option_sections(opt):
    """{section: [canonical value entries]} of one option (properties + sourcing facts). Raises on unknown keys."""
    from materialsScience.material_view import basis_of, normalize_properties
    props = json.loads(opt.get('properties_json') or '{}')
    by_section = {}
    for key, entry in props.items():
        tag = entry.get('provenance', '') if isinstance(entry, dict) else ''
        raw = entry.get('value') if isinstance(entry, dict) else entry
        if raw is None:
            from materialsScience.material_vocabulary import canonical
            c = canonical(key)
            if c is None:
                raise ValueError('%s: property outside the vocabulary: %s' % (opt['name'], key))
            e = dict(property=c[0], section=c[1], kind='not-applicable', unit=c[3], notes=entry.get('note', '') or tag,
                     basis='undetermined', source=_source([opt['name']], tag), is_prior=True, tag=tag)
        else:
            entries, unknown, skipped = normalize_properties({key: entry})
            if unknown:
                raise ValueError('%s: property outside the vocabulary: %s' % (opt['name'], unknown))
            if skipped:
                continue                                    # -1 = no number held
            e = entries[0]
            e.pop('from_key')
            e.update(basis=basis_of(tag), is_prior=True, source=_source([opt['name']], tag), tag=tag)
        by_section.setdefault(e.pop('section'), []).append(e)
    src = [dict(property='realizationLevel', kind='text', text_value=opt.get('realization_level', ''))]
    if opt.get('forms_json') not in (None, '', '[]'):
        src.append(dict(property='forms', kind='text', text_value=opt['forms_json']))
    if opt.get('item_ref'):
        src.append(dict(property='catalogueRef', kind='text', text_value=opt['item_ref']))
    for e in src:
        e.update(basis='cited', is_prior=False, source=_source([opt['name']], 'magnetics catalog'), tag='magnetics catalog')
    by_section.setdefault('sourcing', []).extend(src)
    return by_section


def _vkey(e):
    return e['property'] + (':' + e.get('direction', '') if e.get('direction') else '')


def _same(a, b):
    if a.get('kind') != b.get('kind') or a.get('tag') != b.get('tag'):
        return False
    if a.get('kind') == 'text':
        return a.get('text_value') == b.get('text_value')
    if a.get('kind') == 'range':
        return a.get('low') == b.get('low') and a.get('high') == b.get('high')
    if a.get('kind') == 'not-applicable':
        return True
    return a.get('value') == b.get('value')


def build(options, held_sections=None):
    """Plan the contribution: {'materials', 'sections': {(core, section, condition): {vkey: entry, '__options': [...]}},
    'conditions': {option: condition}}. held_sections = {(material, section, condition): set(vkeys)} written by other
    contributors (the materialsScience L0 values)."""
    held = {k: set(v) for k, v in (held_sections or {}).items()}
    sections, conditions = {}, {}
    for opt in options:
        name = opt['name']
        core = CORE_NAMES[name]
        for sec, entries in sorted(option_sections(opt).items()):
            keys = {_vkey(e): e for e in entries}
            cond = ''
            if core in OTHER_MODULE_CORES or keys.keys() & held.get((core, sec, ''), set()):
                cond = name
            else:
                mine = sections.get((core, sec, ''))
                if mine is not None and any(k in mine and not _same(mine[k], e) for k, e in keys.items()):
                    cond = name
            if cond:
                conditions[name] = cond
            slot = sections.setdefault((core, sec, cond), {'__options': []})
            slot['__options'].append(name)
            for k, e in keys.items():
                if k in slot:                                   # identical value from a second option: one row, both named
                    slot[k]['source'] = _source(sorted(set(re.findall(r'opt-[\w-]+', slot[k]['source'])) | {name}), e['tag'])
                    if e.get('notes') and e['notes'] not in (slot[k].get('notes') or ''):
                        slot[k]['notes'] = '; '.join(filter(None, [slot[k].get('notes'), e['notes']]))
                else:
                    slot[k] = dict(e)
    materials = {}
    for name, core in CORE_NAMES.items():
        if core in NEW_CORES:
            materials.setdefault(core, []).append(name)
    return dict(materials=materials, sections=sections, conditions=conditions)


def l0_held_sections():
    """(material, section, condition) -> value keys the materialsScience L0 migration writes."""
    from materialsScience.scale_l0_values import l0_seed_rows, materials_science_scale_rows
    out = {}
    for v in l0_seed_rows(materials_science_scale_rows())['MaterialPropertyValue']:
        cond = v['section_name'].split('@', 1)[1] if '@' in v['section_name'] else ''
        out.setdefault((v['material_name'], v['section'], cond), set()).add(
            v['property'] + (':' + v['direction'] if v['direction'] else ''))
    return out, {s['name'] for s in l0_seed_rows(materials_science_scale_rows())['MaterialSection']}


def annotate_options(options):
    """Fill msci_material_ref (and msci_condition where the option's values sit under its own condition) in place."""
    held, _ = l0_held_sections()
    plan = build(options, held)
    for o in options:
        want = CORE_NAMES[o['name']]
        have = o.get('msci_material_ref') or ''
        if have and have != want and CORRECTED_REFS.get(o['name'], ('',))[0] != have:
            raise ValueError('%s already points at %r, not %r' % (o['name'], have, want))
        o['msci_material_ref'] = want
        o['msci_condition'] = plan['conditions'].get(o['name'], '')
    return options


def core_seed_rows(options):
    """{class: rows} for MaterialsScienceMaterial (new cores only), MaterialSection, MaterialPropertyValue."""
    from materialsScience.material_view import section_seed_rows
    held, l0_section_names = l0_held_sections()
    plan = build(options, held)
    out = {'MaterialsScienceMaterial': [], 'MaterialSection': [], 'MaterialPropertyValue': []}
    for core, opts in sorted(plan['materials'].items()):
        disp, kind, cat, tags, desc = NEW_CORES[core]
        out['MaterialsScienceMaterial'].append(dict(
            name=core, display_name=disp, description=desc + ' Contributed by magnetics (MagneticMaterialOption %s).' % ', '.join(opts),
            material_kind=kind, category=cat, tags_json=json.dumps(sorted(set(tags) | {'magnetics'})),
            aliases_json=json.dumps(sorted(opts)), provenance_id=PROV))
    for (core, sec, cond), slot in sorted(plan['sections'].items()):
        values = [dict((k, v) for k, v in e.items() if k != 'tag') for key, e in slot.items() if key != '__options']
        srow, vrows = section_seed_rows(core, sec, values, condition=cond, model='isotropic' if sec == 'elastic' else '',
                                        contributed_by='magnetics', source=_source(slot['__options'], 'catalog'),
                                        provenance_id=PROV)
        if cond:
            srow['notes'] = 'values as MagneticMaterialOption %s states them (condition = the option id: %s)' % (
                cond, 'the core identity is owned by ' + OTHER_MODULE_CORES[core] if core in OTHER_MODULE_CORES
                else 'the default state already holds these keys from another contributor')
        if srow['name'] not in l0_section_names:                # an L0 section row of the same name already exists
            out['MaterialSection'].append(srow)
        out['MaterialPropertyValue'].extend(vrows)
    return out


def core_seed_pairs(options):
    from materialsScience.material_sections import MaterialPropertyValue, MaterialSection
    from materialsScience.materials_basis import MaterialsScienceMaterial
    rows = core_seed_rows(options)
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, rows['MaterialsScienceMaterial']),
            ('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue'])]


# ---------------------------------------------------------------------------------------------------------------
# reading (mat-6): core first, the option row second

def option_value(manager, option_name, key):
    """(value in the unit `key` spells, provenance) for a MagneticMaterialOption property: the ONE material model first
    (materialsScience.material_view.facet_value), the option's properties_json when the core holds nothing.
    (None, '') when neither does - callers treat that as unassessed.

    Mirror phase (until mat-10 flips the options core-first, Dustin's call): only a core value this option contributed
    is taken (its source names the option). A value ANOTHER contributor holds for the same core material - e.g. the
    sintered-hexaferrite option's failure_class seen from the PM ring that shares its core - is not used yet: it would
    change existing verdicts, and that change is the flip's to make, not this slice's."""
    try:
        from materialsScience.material_view import facet_value
        hit = facet_value(manager, option_name, key)
    except ImportError:
        hit = None
    if hit is not None and not str(hit[1]).startswith('core:'):
        return hit
    from magnetics.custom.magnet_analysis import _named
    opt = _named(manager, 'MagneticMaterialOption', option_name)
    if opt is None:
        return None, ''
    try:
        props = json.loads(getattr(opt, 'properties_json', '') or '{}')
    except (TypeError, ValueError):
        return None, ''
    entry = props.get(key)
    if not isinstance(entry, dict):
        return None, ''
    return entry.get('value'), entry.get('provenance', '')


def option_value_old(manager, option_name, key):
    """The pre-mat-3 read (properties_json only), kept for the parity checks."""
    from magnetics.custom.magnet_analysis import _named
    opt = _named(manager, 'MagneticMaterialOption', option_name)
    if opt is None:
        return None, ''
    try:
        props = json.loads(getattr(opt, 'properties_json', '') or '{}')
    except (TypeError, ValueError):
        return None, ''
    entry = props.get(key)
    if not isinstance(entry, dict):
        return None, ''
    return entry.get('value'), entry.get('provenance', '')


def core_stub_manager(options=None, extra_tables=None):
    """A manager-less reader's view of the core (FEM seed rows, selftests): the materialsScience identities + L0
    values + magnetics' contribution + the option rows, as SimpleNamespace tables."""
    from types import SimpleNamespace
    from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.scale_l0_values import l0_seed_rows, materials_science_scale_rows
    from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS
    if options is None:
        from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS as options
    tables = {'MaterialsScienceMaterial': {}, 'MaterialSection': {}, 'MaterialPropertyValue': {}}
    for r in list(SEED_MS_MATERIALS) + list(SEED_STANDARD_MATERIALS) + list(SEED_BIO_ALLOY_MATERIALS):
        tables['MaterialsScienceMaterial'][r['name']] = SimpleNamespace(**r)
    for rows in (l0_seed_rows(materials_science_scale_rows()), core_seed_rows(options)):
        for cls, rs in rows.items():
            for r in rs:
                tables.setdefault(cls, {})[r['name']] = SimpleNamespace(**r)
    for cls, rs in (extra_tables or {}).items():
        for r in rs:
            tables.setdefault(cls, {})[r['name']] = SimpleNamespace(**r)
    tables['MagneticMaterialOption'] = {o['name']: SimpleNamespace(**o) for o in options}
    return SimpleNamespace(objectTables=tables)
