"""
@module openmachines.openmachines_seed

ose-1 (suite AI-Notes/plans/OSE_MACHINES_SURVEY.md §4): open machine designs that pass the source licence rule
(commercial use AND derivatives allowed), seeded as rows of mech's classes REFERENCED BY NAME
('mech.mech_capability_basis:ManufacturingCapability', ...), the same pattern as shopprofiles. This module imports
nothing from mech.

SOURCES
  - Open Source Ecology (OSE) wiki: every page footer reads "Content is available under CreativeCommons by-sa4.0
    unless otherwise noted"; OSE_License_for_Distributive_Economics names CC-BY-SA-4.0 for wiki content and design
    files and CERN OHL-S-2.0 for hardware files.
  - Precious Plastic: "Creative Commons Attribution-Sharealike 4.0" (preciousplastic.com/about/open-source).
  - Farm Hack: per-tool licence field, CC BY 4.0 for both tools here.
  All pages were read 2026-12-11. Every figure the pages state is a project's own claim ([V] in the survey), never a
  measurement of ours.

RULES APPLIED
  - A limit is seeded ONLY when a page states the figure. A cited limit carries 'URL (read 2026-12-11): quote'.
  - The one derived limit (the BioBeast press force) has basis `derived`, with its arithmetic and its cited inputs
    in notes.
  - A machine whose page states no numbers is seeded with NO limits, so mech-capability-coverage names it as a gap.
    No zero placeholders.
  - Figures stay in the units the page prints (in, psi, lb/h). The D3D bed sizes are recorded as `bed_x` / `bed_y`,
    NOT `build_x` / `build_y`: a bed is not a print envelope, and the feasibility envelope check must not read one
    as the other.
  - The OSE Aluminum Extractor is seeded WITH A WARNING (D-ose-3, Dustin 2026-12-11, relayed by econ-core: "take it
    for now but flag it with a warning that it is not an ideal solution and comes with risks"). It FAILS byproduct
    closure (D-mfr-9): hydrogen fluoride / fluoride, and inferred perfluorocarbons. No emission tolerance is seeded.
    The survey's §2.1a has the table.
  - Machines are capabilities only. EngineeredItem rows (ose-2) and refinement implementation links (ose-3, which
    need econ's mfr-4 classes) come later.
"""
import importlib

READ = '2026-12-11'
PROV = 'ose-1'

OSE = 'https://wiki.opensourceecology.org/wiki/'
LIC_OSE = ('Licence: CC BY-SA 4.0 (OSE wiki footer "Content is available under CreativeCommons by-sa4.0 unless '
           'otherwise noted"; ' + OSE + 'OSE_License_for_Distributive_Economics, read ' + READ + '). '
           'Attribution and share-alike carry to anything derived.')
LIC_PP = ('Licence: CC BY-SA 4.0 (https://preciousplastic.com/about/open-source, read ' + READ + ': '
          '"Creative Commons Attribution-Sharealike 4.0"). Attribution and share-alike carry to anything derived.')
LIC_FH = ('Licence: CC BY 4.0 (tool licence field, https://www.farmhack.org/tool-licenses/'
          'creative-commons-attribution-40-international-license, read ' + READ + '). Attribution required.')

SRC_IF = OSE + 'Induction_Furnace'
SRC_EAF = OSE + 'Open_Source_Electric_Arc_Furnace'
SRC_ALX = OSE + 'Aluminum_Extractor'
SRC_ALX_CLAYS = OSE + 'Aluminum_Extraction_From_Clays'
SRC_ALX_BOM = OSE + 'Aluminum_Extractor/Bill_of_Materials'
SRC_PF = OSE + 'Press_Forge'
SRC_RWM = OSE + 'Rod_and_Wire_Mill'
SRC_CEB = OSE + 'CEB_Press'
SRC_IW = OSE + 'Ironworker'
SRC_MILL = OSE + 'D3D_CNC_Circuit_Mill'
SRC_D3D = OSE + '3D_Printer_Genealogy'
SRC_TORCH = OSE + 'CNC_Torch_Table'
SRC_PP_PRO = 'https://preciousplastic.com/machines/pro'
SRC_PP_BASIC = 'https://preciousplastic.com/machines/basic'
SRC_BIOBEAST = 'https://www.farmhack.org/tools/livestock-manure-fuel-briquetter-biobeast'
SRC_OAST = 'https://www.farmhack.org/tools/modular-hop-oast-or-tray-drier-herbs'
SRC_ATSDR_F = 'https://wwwn.cdc.gov/TSP/ToxFAQs/ToxFAQsDetails.aspx?faqid=211&toxid=38'
SRC_EPA_GWP = 'https://www.epa.gov/ghgemissions/understanding-global-warming-potentials'

#: The warning every Aluminum Extractor row carries (D-ose-3). Selftest pins it.
ALX_WARNING = ('WARNING: NOT AN IDEAL SOLUTION, AND IT CARRIES RISKS (D-ose-3, Dustin 2026-12-11). It FAILS byproduct '
               'closure (D-mfr-9) and does not meet closure; no emission tolerance is set.')
ALX_BYPRODUCTS = (
    'Byproducts that fail closure: '
    '(1) hydrogen fluoride / fluoride, from the main page\'s "closed-loop cycle involving hydroflouric acid", the '
    'BOM\'s "Cryolyte for dissolving alumina" and the Hall cell\'s "little fluoride". It cannot be broken down: '
    'ATSDR (' + SRC_ATSDR_F + ', last reviewed 2014-05-06): "Fluorine cannot be destroyed in the environment; it can '
    'only change its form". If it leaks, HF gas "will be absorbed by rain ... to form hydrofluoric acid, which will '
    'fall to the ground", and "Fluorides will accumulate in plants and animals". HF is "very irritating to the skin, '
    'eyes, and respiratory tract". '
    '(2) perfluorocarbons CF4 / C2F6. INFERRED, not named on the pages: the clays page\'s Hall process uses a carbon '
    'electrode in a fluoride bath. EPA (' + SRC_EPA_GWP + '): PFCs "persist in the atmosphere for hundreds or '
    'thousands of years"; "CF4, with a lifetime of 50,000 years". '
    'Not shown to qualify: chlorine from the AlCl3 variant (only "maybe recycleable"), the HCl leach liquor, and '
    'CO / CO2 from the carbothermal variant. The pages contradict each other (HF on the main page, HCl leaching on the '
    'R&D and clays pages) and state no loop recovery and no safety precautions.')


class _ByName:
    """A seed-pair 'class' for a row class another module owns, named 'pkg.mod:Class' and resolved when called."""

    def __init__(self, ref):
        self.ref = ref
        self.__name__ = ref.rpartition(':')[2]

    def resolve(self):
        mod, _, name = self.ref.partition(':')
        return getattr(importlib.import_module(mod), name)

    def __call__(self, *args, **kwargs):
        return self.resolve()(*args, **kwargs)

    def __repr__(self):
        return '<by name %s>' % self.ref


def _cite(url, quote):
    return '%s (read %s): %s' % (url, READ, quote)


def _cap(name, label, operation_kind, process, src, licence, status, notes=''):
    """status: the maturity as the page states it, quoted."""
    return dict(name=name, label=label, operation_kind=operation_kind, process=process, tool_ref='', is_prior=True,
                provenance_id=PROV,
                notes='Source: %s (read %s). Status as stated: %s. %s%s' % (src, READ, status, licence,
                                                                           (' ' + notes) if notes else ''))


def _lim(cap, group, key, value=0.0, unit='', source='', text='', low=None, high=None, basis=None, notes=''):
    """Cited when a source is given. kind: text if `text`, range if low/high, else value."""
    kind = 'text' if text else ('range' if low is not None else 'value')
    b = basis or ('cited' if source else 'knob')
    return dict(name='%s:%s:%s%s' % (cap, group, key, ('=' + text) if text else ''), capability_ref=cap, group=group,
                key=key, kind=kind, value=float(value), low=float(low or 0.0), high=float(high or 0.0),
                text_value=text, unit='' if text else unit, basis=b, source=source,
                is_prior=b not in ('cited', 'measured', 'derived'), provenance_id=PROV, notes=notes)


# ---- capability names ------------------------------------------------------------------------------------------

IF, EAF, ALX, PF, RWM = ('ose-induction-furnace', 'ose-welder-arc-furnace', 'ose-aluminum-extractor',
                         'ose-press-forge', 'ose-rod-and-wire-mill')
CEB, IW, MILL, TORCH = 'ose-ceb-press-v17.08', 'ose-ironworker', 'ose-d3d-cnc-circuit-mill', 'ose-cnc-torch-table'
D3D_PRO2, D3D_PRO3, D3D_MEGA, D3D_ECO = ('ose-d3d-v20.04-pro2-fdm', 'ose-d3d-v20.04.27-pro3-fdm',
                                         'ose-d3d-mega-v23.05-fdm', 'ose-d3d-v19.04-eco-fdm')
PP_SHEET, PP_EXT_PRO, PP_EXT, PP_INJ = ('pp-sheetpress-pro', 'pp-extrusion-pro', 'pp-extrusion-basic',
                                        'pp-injection-basic')
BIOBEAST, OAST = 'farmhack-biobeast-briquetter', 'farmhack-hop-oast-tray-drier'

#: Research-stage machines whose pages state no numbers: seeded with no limits (named gaps).
NO_LIMIT_CAPABILITIES = (EAF, PF, RWM, IW, TORCH)

SEED_OPEN_CAPABILITIES = [
    # -- refinement routes (ose-3 links these to econ's mfr-4 RefinementImplementation rows) --
    _cap(IF, 'OSE Induction Furnace (research)', 'condition-change', 'induction-melt', SRC_IF, LIC_OSE,
         '"currently in the research phase of product development"',
         'Talk page figures (crucible 300 mm x 400 mm, coil radius 170 mm) are development notes, not seeded. '
         'Intended route: steel@scrap -> steel@ingot (OPEN_ROUTES_LOCALIZABILITY_PLAN).'),
    _cap(EAF, 'OSE welder-driven electric arc furnace (research)', 'condition-change', 'arc-melt', SRC_EAF, LIC_OSE,
         'none; "As of 2020 this page is mainly on small welder run style devices"',
         'A welder, a carbon rod and 1-2 firebricks; BOM and design sections are empty. No limits (named gap).'),
    _cap(ALX, 'OSE Aluminum Extractor (WARNING: fails byproduct closure)', 'condition-change',
         'clay-aluminium-extraction', SRC_ALX, LIC_OSE, 'none stated; R&D sections marked "speculative"',
         ALX_WARNING + ' ' + ALX_BYPRODUCTS + ' Runs on grid surplus only: starts "after 50.5Hz or 60.5hz", full '
         'power "until 51.0Hz or 61Hz" (main page).'),
    _cap(PF, 'OSE Press Forge (research)', 'shape', 'hot-press-forge', SRC_PF, LIC_OSE,
         '"Currently in the Research Phase of product development"; prototyping waits on the Induction Furnace',
         'Press, die, feeder, roller and control box, on a hydraulic motor and the Power Cube. No limits (named gap).'),
    _cap(RWM, 'OSE Rod and Wire Mill (research)', 'shape', 'rod-wire-roll', SRC_RWM, LIC_OSE,
         '"currently in the research phases"', 'No limits (named gap).'),
    # -- presses and hydraulics --
    _cap(CEB, 'OSE CEB Press "Liberator" v17.08', 'shape', 'compress-earth-block', SRC_CEB, LIC_OSE,
         '"at product release status and is being actively manufactured at Factor e Farm"',
         'Page header "Last updated Jan 2018". The page states no cylinder bore and no press force, so force is a '
         'named gap until CEB_Press_v17.08 is read. Machine mass 1700 lb. The power unit (Power Cube) is not '
         'included.'),
    _cap(IW, 'OSE Ironworker (shear / punch / notch)', 'shape', 'shear-punch-notch', SRC_IW, LIC_OSE,
         '"Ironworker hole puncher, built at OSE in 2010."',
         'FORCE CONFLICT, not seeded: "150 ton" in a blog link and "120 Ton Hole Puncher" in See Also.'),
    # -- CNC and fabrication --
    _cap(MILL, 'OSE D3D CNC Circuit Mill', 'shape', 'pcb-isolation-mill', SRC_MILL, LIC_OSE,
         'built 2018 on the Universal Axis; published in Inventions (MDPI)',
         'Axis lengths are the page\'s design notes, not a measured work envelope.'),
    _cap(TORCH, 'OSE CNC Torch Table (rebooting)', 'shape', 'plasma-cut', SRC_TORCH, LIC_OSE,
         'development "is rebooting"', 'The 2014 goal (1 in steel to 1/16 in over 10 in) is a goal, not a result, '
         'so it is not a limit. GitHub OSE/CNC-Torch-Table-OSE licence not read.'),
    _cap(D3D_PRO2, 'OSE D3D v20.04 (Pro 2)', 'shape', 'fdm-print', SRC_D3D, LIC_OSE,
         'D3D family "low-volume commercial product release" (GVCS_State_of_Completion, 2026)',
         'Bed only; build volume and Z not stated.'),
    _cap(D3D_PRO3, 'OSE D3D v20.04.27 (Pro 3)', 'shape', 'fdm-print', SRC_D3D, LIC_OSE,
         'D3D family "low-volume commercial product release"', 'Bed only; build volume and Z not stated.'),
    _cap(D3D_MEGA, 'OSE D3D Mega v23.05', 'shape', 'fdm-print', SRC_D3D, LIC_OSE,
         'D3D family "low-volume commercial product release"', 'Bed only; heater and Z not stated.'),
    _cap(D3D_ECO, 'OSE D3D v19.04 eco', 'shape', 'fdm-print', SRC_D3D, LIC_OSE,
         'D3D family "low-volume commercial product release"', 'Heatbed power only; bed size not stated.'),
    # -- related open designs (not OSE) --
    _cap(PP_SHEET, 'Precious Plastic Sheetpress (Pro)', 'shape', 'heated-sheet-press', SRC_PP_PRO, LIC_PP,
         'product page (Pro range)',
         'Heated hydraulic press for 1 x 1 m plastic sheets. Platen temperature not stated. As a binderless hot-press '
         'reference only its heated-platen design carries over: at the stated pressure it is about 500x below the '
         '5 MPa target (OSE_MACHINES_SURVEY §3).'),
    _cap(PP_EXT_PRO, 'Precious Plastic Extrusion Pro', 'shape', 'extrude', SRC_PP_PRO, LIC_PP, 'product page (Pro range)'),
    _cap(PP_EXT, 'Precious Plastic Extrusion (Basic)', 'shape', 'extrude', SRC_PP_BASIC, LIC_PP,
         'product page (Basic range)'),
    _cap(PP_INJ, 'Precious Plastic Injection (Basic)', 'shape', 'injection-mold', SRC_PP_BASIC, LIC_PP,
         'product page (Basic range)', 'Hand-lever injection; clamp force and heater temperature not stated.'),
    _cap(BIOBEAST, 'Farm Hack BioBeast briquetter (unheated hydraulic press)', 'shape', 'hydraulic-briquette-press',
         SRC_BIOBEAST, LIC_FH, 'tool page',
         'Frame reference for the plant_composites coupon press (20-50 t): the derived force of about 26.7 tf presses '
         'a 0.052 m2 (about 229 mm square) coupon at 5 MPa. Unheated. Engine 8.5 hp; materials $2,103.'),
    _cap(OAST, 'Farm Hack modular hop oast / tray drier', 'condition-change', 'dry', SRC_OAST, LIC_FH, 'tool page',
         'Fibre-drying step before pressing. Set-point temperature not stated.'),
]

# ---- limits: only what a page states ---------------------------------------------------------------------------

_BB_BORE_IN, _BB_PSI = 5.0, 3000.0
#: Derived: pi * (5 / 2)^2 = 19.635 in2; x 3000 psi = 58,905 lbf; x 4.44822 N/lbf = 262,022 N = 262.0 kN.
BIOBEAST_FORCE_KN = 3.141592653589793 * (_BB_BORE_IN / 2.0) ** 2 * _BB_PSI * 4.4482216152605 / 1000.0

SEED_OPEN_LIMITS = (
    [_lim(IF, 'scale', 'power_module_small', 5.0, 'kW', _cite(SRC_IF, '"Modular in power units of 5 or 10 kW"')),
     _lim(IF, 'scale', 'power_module_large', 10.0, 'kW', _cite(SRC_IF, '"Modular in power units of 5 or 10 kW"')),
     _lim(ALX, 'rate', 'energy_per_mass', 15.0, 'kWh/kg',
          _cite(SRC_ALX_CLAYS, 'Hall process "needs huge amount electricity (15kwh/kg)"'),
          notes=ALX_WARNING + ' Energy figure is for the Hall electrolysis step only, as the clays page states it.')]
    + [_lim(CEB, 'rate', 'bricks_per_minute', 6.0, 'brick/min',
            _cite(SRC_CEB, '"6 full-sized bricks per minute at 12.5 gallon per minute hydraulic flow"'),
            notes='Standard model at 12.5 gpm; 6-10/min depending on the power unit.'),
       _lim(CEB, 'dimension', 'block_width', 6.0, 'in', _cite(SRC_CEB, 'brick "4"x6"x12"", height adjustable')),
       _lim(CEB, 'dimension', 'block_length', 12.0, 'in', _cite(SRC_CEB, 'brick "4"x6"x12"", height adjustable')),
       _lim(CEB, 'dimension', 'block_height', unit='in', low=2.0, high=4.0,
            source=_cite(SRC_CEB, 'height adjustable 2" to 4"')),
       _lim(CEB, 'tolerance', 'block_height_tol', 1.0 / 16.0, 'in', _cite(SRC_CEB, '"+/-1/16""')),
       _lim(CEB, 'force-torque', 'hydraulic_system_pressure', 2400.0, 'psi', _cite(SRC_CEB, 'system pressure 2400 psi'),
            notes='System pressure, not press force: no cylinder bore stated.')]
    + [_lim(MILL, 'scale', 'min_trace_width', 0.5, 'mm', _cite(SRC_MILL, '"works to 0.5 mm traces"')),
       _lim(MILL, 'dimension', 'travel_x', 11.0, 'in', _cite(SRC_MILL, 'design notes "X axis 11 in"')),
       _lim(MILL, 'dimension', 'travel_y', 13.0, 'in', _cite(SRC_MILL, 'design notes "Y axis 13 in"')),
       _lim(MILL, 'dimension', 'travel_z', 8.0, 'in', _cite(SRC_MILL, 'design notes "Z axis 8 in"'))]
    + [_lim(D3D_PRO2, 'dimension', 'bed_x', 12.0, 'in', _cite(SRC_D3D, 'D3D v20.04 (D3D Pro 2) 12" bed')),
       _lim(D3D_PRO2, 'dimension', 'bed_y', 12.0, 'in', _cite(SRC_D3D, 'D3D v20.04 (D3D Pro 2) 12" bed')),
       _lim(D3D_PRO2, 'scale', 'bed_heater_power', 1200.0, 'W', _cite(SRC_D3D, 'D3D v20.04 1200W heater')),
       _lim(D3D_PRO3, 'dimension', 'bed_x', 18.0, 'in', _cite(SRC_D3D, 'D3D v20.04.27 (Pro 3) 18" bed')),
       _lim(D3D_PRO3, 'dimension', 'bed_y', 18.0, 'in', _cite(SRC_D3D, 'D3D v20.04.27 (Pro 3) 18" bed')),
       _lim(D3D_PRO3, 'scale', 'bed_heater_power', 1800.0, 'W', _cite(SRC_D3D, 'D3D v20.04.27 1800W heater')),
       _lim(D3D_MEGA, 'dimension', 'bed_x', 24.0, 'in', _cite(SRC_D3D, "D3D Mega v23.05 2'x2' bed")),
       _lim(D3D_MEGA, 'dimension', 'bed_y', 24.0, 'in', _cite(SRC_D3D, "D3D Mega v23.05 2'x2' bed")),
       _lim(D3D_ECO, 'scale', 'bed_heater_power', 500.0, 'W', _cite(SRC_D3D, 'D3D v19.04 eco, 500W heatbed'))]
    + [_lim(PP_SHEET, 'dimension', 'sheet_x', 1000.0, 'mm', _cite(SRC_PP_PRO, 'sheets "1x1 m"')),
       _lim(PP_SHEET, 'dimension', 'sheet_y', 1000.0, 'mm', _cite(SRC_PP_PRO, 'sheets "1x1 m"')),
       _lim(PP_SHEET, 'scale', 'power', 15.0, 'kW', _cite(SRC_PP_PRO, '"15 kW"')),
       _lim(PP_SHEET, 'force-torque', 'platen_pressure', 10.0, 'kPa', _cite(SRC_PP_PRO, '"Pressure 10kPa"'),
            notes='As printed on the page; low for a hydraulic press and possibly a typo. Not verified.'),
       _lim(PP_EXT_PRO, 'rate', 'throughput', 20.0, 'kg/h',
            _cite(SRC_PP_PRO, '"up to 20 kg of plastic every hour"')),
       _lim(PP_EXT_PRO, 'scale', 'power', 5.0, 'kW', _cite(SRC_PP_PRO, 'Extrusion Pro "5 KW"')),
       _lim(PP_EXT, 'scale', 'power', 4.0, 'kW', _cite(SRC_PP_BASIC, 'Extrusion "4 KW"')),
       _lim(PP_INJ, 'scale', 'power', 0.8, 'kW', _cite(SRC_PP_BASIC, 'Injection "800 W"'))]
    + [_lim(BIOBEAST, 'force-torque', 'hydraulic_system_pressure', _BB_PSI, 'psi',
            _cite(SRC_BIOBEAST, '"3000 PSI" cylinders')),
       _lim(BIOBEAST, 'dimension', 'cylinder_bore', _BB_BORE_IN, 'in',
            _cite(SRC_BIOBEAST, 'press cylinder 5" bore, 24" stroke')),
       _lim(BIOBEAST, 'dimension', 'cylinder_stroke', 24.0, 'in',
            _cite(SRC_BIOBEAST, 'press cylinder 5" bore, 24" stroke')),
       _lim(BIOBEAST, 'force-torque', 'press_force', round(BIOBEAST_FORCE_KN, 1), 'kN',
            source='derived from the cited bore and pressure: %s' % SRC_BIOBEAST, basis='derived',
            notes='pi x (5 in / 2)^2 = 19.635 in2; x 3000 psi = 58,905 lbf = 262.0 kN = 26.7 tf. Ideal cylinder '
                  'force; no friction or relief-valve margin, and not a page figure.'),
       _lim(BIOBEAST, 'rate', 'throughput', 90.0, 'lb/h', _cite(SRC_BIOBEAST, '90 lb dry briquettes per hour')),
       _lim(OAST, 'scale', 'heater_power', 3.5, 'kW', _cite(SRC_OAST, '"3500 Watt" heater')),
       _lim(OAST, 'rate', 'drying_batch', text='300 lb wet hops 80% -> 10% moisture in 8 h',
            source=_cite(SRC_OAST, '300 lbs wet hops from 80% to 10% moisture in 8 hours'))]
)


def openmachines_seed_pairs():
    def by(cls):
        return _ByName('mech.mech_capability_basis:%s' % cls)
    return [('ManufacturingCapability', by('ManufacturingCapability'), SEED_OPEN_CAPABILITIES),
            ('ManufacturingLimit', by('ManufacturingLimit'), SEED_OPEN_LIMITS)]


OPENMACHINES_SEED_PAIRS = openmachines_seed_pairs()
