"""
@module materialsScience.material_feedstocks_seed

orl-feed: the first MaterialFeedstock rows (D-orl-16). Seeded only where an existing row STATES the identity:
a price row's own name/item, a casting MasterFeedstockDefinition.material_ref, a magnetics MagneticPowderDefinition
(display name + item_ref), a magnetics option's display name + item_ref. Forms named in a source row only; no form
parameter typed that no row states (gauges stay in each price row's name, the feedstock is the wire).
The three doped-wafer feedstocks are Dustin's stated plan (basis 'ruling', §3.5), with no supplier row yet.
Upserted by name like every seed.
"""
import json

PROV = 'orl-feed'
PLAN = 'OPEN_ROUTES_LOCALIZABILITY_PLAN.md'


def _f(material, form, aliases, source, display, basis='cited', condition='', notes='', spec=''):
    return dict(name='%s@%s%s' % (material, form, '-' + spec if spec else ''), display_name=display, material_name=material, form=form,
                form_params_json='{}', condition=condition, aliases_json=json.dumps(list(aliases)), basis=basis,
                source=source, is_prior=True, provenance_id=PROV, notes=notes)


SEED_MATERIAL_FEEDSTOCKS = [
    _f('pla', 'filament', ['filament-pla', 'pla-filament'], 'supplychain PriceCitation '
       'prusament-pla-galaxy-black-1kg-2026-11-29 (item filament-pla: Prusament PLA, 1 kg spool); casting '
       'MasterFeedstockDefinition pla-filament (material_ref pla, "PLA filament (commercial, Voron)")',
       'PLA filament', notes='diameter not typed: no row states it'),
    _f('carnauba-wax', 'pellet', ['carnauba-pellet'], 'casting MasterFeedstockDefinition carnauba-pellet '
       '(material_ref carnauba-wax, "Carnauba wax pellets (local chain)")', 'Carnauba wax pellets',
       notes='supplychain prices carnauba by the core name (form unstated) - those stay on the material'),
    _f('candelilla-wax', 'pellet', ['candelilla-pellet'], 'casting MasterFeedstockDefinition candelilla-pellet '
       '(material_ref candelilla-wax)', 'Candelilla wax pellets'),
    _f('machinable-wax', 'block', ['machinable-wax-block'], 'casting MasterFeedstockDefinition machinable-wax-block '
       '(material_ref machinable-wax, "Machinable wax block (commercial)")', 'Machinable wax block'),
    _f('wax-filament', 'filament', ['wax-filament-fdm'], 'casting MasterFeedstockDefinition wax-filament-fdm '
       '(material_ref wax-filament, "Wax FDM filament (commercial, Voron)")', 'Wax FDM filament'),
    _f('magnetite', 'powder', ['magnetite-powder', 'magnetite-powder-def'], 'magnetics MagneticPowderDefinition '
       'magnetite-powder-def ("Magnetite (Fe3O4) pigment powder", item_ref magnetite-powder)', 'Magnetite powder'),
    _f('carbonyl-iron', 'powder', ['carbonyl-iron-powder', 'carbonyl-iron-powder-def'], 'magnetics '
       'MagneticPowderDefinition carbonyl-iron-powder-def ("Carbonyl iron powder", item_ref carbonyl-iron-powder)',
       'Carbonyl iron powder'),
    _f('strontium-hexaferrite', 'powder', ['srfe12o19-powder', 'srfe12o19-powder-def'], 'magnetics '
       'MagneticPowderDefinition srfe12o19-powder-def ("Strontium hexaferrite (SrFe12O19) powder", item_ref '
       'srfe12o19-powder)', 'Strontium hexaferrite powder'),
    _f('mnzn-ferrite', 'powder', ['mnzn-ferrite-powder', 'mnzn-ferrite-powder-def'], 'magnetics '
       'MagneticPowderDefinition mnzn-ferrite-powder-def ("MnZn soft-ferrite powder", item_ref mnzn-ferrite-powder)',
       'MnZn ferrite powder'),
    _f('nizn-ferrite', 'powder', ['nizn-ferrite-powder-def'], 'magnetics MagneticPowderDefinition '
       'nizn-ferrite-powder-def ("NiZn soft-ferrite powder")', 'NiZn ferrite powder',
       notes='NOT aliased to mnzn-ferrite-powder: the powder row\'s item_ref points at the MnZn price, which looks '
             'like a data error (flagged for magnetics, ENGINEERED_ITEM_PLAN §9)'),
    _f('copper', 'magnet-wire', ['magnet-wire-copper', 'opt-copper-magnet-wire'], 'supplychain PriceCitation rows '
       'item magnet-wire-copper (bntechgo 30 AWG, appliedmagnets 26/22 AWG, remington 26 AWG); magnetics '
       'MagneticMaterialOption opt-copper-magnet-wire ("Copper magnet wire (enameled)", item_ref magnet-wire-copper, '
       'IACS copper conductivity)', 'Copper magnet wire (enamelled)', condition='enamelled',
       notes='gauge is per price row; the feedstock is the wire'),
    # Dustin's doped-wafer plan (§3.5): stated feedstocks, no supplier rows yet
    _f('silicon', 'wafer', [], 'Dustin 2026-12-08: "Silicon wafers ... will in the short term only be feasible from '
       'commercial feedstock"; %s §3.5' % PLAN, 'Silicon wafer (undoped, commercial)', basis='ruling',
       condition='undoped'),
    _f('aluminium', 'foil', [], 'Dustin 2026-12-08 doped-wafer plan: aluminium foil as a p-type solid dopant '
       'source; %s §3.5' % PLAN, 'Aluminium foil (p-type dopant source)', basis='ruling'),
    _f('borosilicate-glass', 'sheet', [], 'Dustin 2026-12-08 doped-wafer plan: borosilicate glass as an '
       'experimental p-type (boron) solid source sheet; %s §3.5' % PLAN, 'Borosilicate glass sheet (B source)',
       basis='ruling'),
    # the solid-source semiconductor materials: OUTPUTS of the required solid-source diffusion doping process
    # (techtree electronics/silicon-solid-source-doping); no process, route or measurement yet
    _f('silicon', 'wafer', [],
       'Dustin 2026-12-08: solid-source doping must be achievable to produce the solid-source semiconductor '
       'materials; p side from Al foil / borosilicate (B) sheets; %s §3.5' % PLAN,
       'p-type silicon wafer (solid-source diffused)', basis='ruling', condition='p-type, solid-source diffused',
       notes='output of a required process not yet achieved; dopant level / depth undetermined', spec='p'),
    _f('silicon', 'wafer', [],
       'Dustin 2026-12-08 (as wafer-p); n side from phosphate-glass (P) sheets; %s §3.5' % PLAN,
       'n-type silicon wafer (solid-source diffused)', basis='ruling', condition='n-type, solid-source diffused',
       notes='output of a required process not yet achieved', spec='n'),
    _f('silicon', 'wafer', [],
       'Dustin 2026-12-08: dual-sided sandwich (p source above, n source below) gives a p/n wafer in one firing; '
       '%s §3.5' % PLAN, 'p/n silicon wafer (dual-sided solid-source diffusion)', basis='ruling',
       condition='p/n junction, dual-sided solid-source diffused',
       notes='output of a required process not yet achieved', spec='pn'),
]

#: stated feedstocks whose core material does not exist yet (kept, not seeded)
PENDING_MATERIAL_FEEDSTOCKS = [
    _f('phosphate-glass', 'sheet', [], 'Dustin 2026-12-08 doped-wafer plan: n-type (P) source sheet; §3.5',
       'Phosphate glass sheet (P source)', basis='ruling', notes='needs a core phosphate-glass material'),
    _f('aluminium-metaphosphate-glass', 'sheet', [], 'Dustin 2026-12-08 doped-wafer plan: experimental n-type '
       'source; §3.5', 'Aluminium metaphosphate glass sheet', basis='ruling',
       notes='needs a core material; check Al (a p-type dopant) compensating the P'),
]
