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


# ---- ose-4: every OSE project as rows (OpenDesignProject / OpenDesignSpec / OpenDesignFile) ---------------------
# Data: custom/ose_projects.json (pages read 2026-12-15, every figure verified as an exact quote of the saved page
# text by the build tool) and custom/ose_files.json (the reference geometry store's files as pointers + FreeCAD
# measurements, D-ose-2). Both are generated outside the repo from the store and never hand-edited.

import json as _json
import os as _os
import re as _re

_HERE = _os.path.join(_os.path.dirname(__file__), 'custom')
PROV4 = 'ose-4'
PROV_GAS = 'gas-1'          # arc gas: OpenDesignGasRole rows (D-gas-1)
LIC_OSE_BASIS = ('OSE wiki footer "Content is available under CreativeCommons by-sa4.0 unless otherwise noted"; '
                 'OSE_License_for_Distributive_Economics (CC-BY-SA-4.0 for wiki content and design files); '
                 'D-ose-1 (Dustin 2026-12-11: all OSE projects are CC BY-SA)')

#: ose-1 capabilities -> the project row they describe (tool_ref). Version rows when the capability is a version.
CAPABILITY_PROJECT = {IF: 'ose:induction-furnace', EAF: 'ose:electric-arc-furnace', ALX: 'ose:aluminum-extractor', PF: 'ose:press-forge',
                      RWM: 'ose:rod-and-wire-mill', CEB: 'ose:ceb-press-v17.08', IW: 'ose:ironworker',
                      MILL: 'ose:cnc-circuit-mill', TORCH: 'ose:cnc-torch-table', D3D_PRO2: 'ose:d3d-v20.04',
                      D3D_PRO3: 'ose:d3d-v20.04.27', D3D_MEGA: 'ose:d3d-mega-v23.05', D3D_ECO: 'ose:d3d-v19.04'}

#: Source repositories (store PROVENANCE.json, fetched 2026-12-11) by project.
PROJECT_REPOS = {
    'ose:ceb-press': ['CEB-Press', 'CEB-Press-Belize', 'CEB-Press-Nik', 'OSE-CEB-Press-17.08', 'OSE_CEB_Press_v19.01'],
    'ose:tractor': ['LifeTrac'], 'ose:microtractor': ['microtrac'], 'ose:cnc-torch-table': ['CNC-Torch-Table'],
    'ose:3d-printer': ['3D-Printer-Part-Library', 'Planetary-Geardown', 'RAMPS_1.4'], 'ose:d3d-v19.04': ['D3D_v19.04'],
    'ose:cnc-circuit-mill': ['D3D-Universal-Mill'], 'ose:filament-maker': ['Extruder']}

#: Mech limit group for a spec group, when a capability figure becomes a ManufacturingLimit.
_LIMIT_GROUP = {'dimension': 'dimension', 'rate': 'rate', 'force-torque': 'force-torque', 'power': 'scale',
                'electrical': 'scale', 'thermal': 'scale', 'hydraulic': 'force-torque', 'mass': 'scale'}


def _load(fn):
    p = _os.path.join(_HERE, fn)
    return _json.load(open(p)) if _os.path.exists(p) else {}


_PJ = _load('ose_projects.json')
_FILES = _load('ose_files.json') or []

# ---- arc gas (D-gas-1, Dustin 2026-12-16): gas / fuel streams the pages state -----------------------------------
# Data: custom/gas_roles.json, built by ose-tools merge_gas.py (every quote checked against the saved page).
_GAS = _load('gas_roles.json').get('roles', [])

#: A gas role that MAKES something: the machine produces, converts or splits a stream it puts out.
_GAS_MAKING = ('produce', 'convert', 'split')


def _is_product(g):
    """A put-out stream that is a product, not an emission: flue gas, water vapour and the CO of burning are what a
    burner or fuel cell gives off (a stove making "less carbon monoxide" makes nothing)."""
    return (g['role'] in _GAS_MAKING and g['direction'] == 'out' and g['status'] in ('achieved', 'design')
            and g['gas'] not in ('flue-gas', 'water-vapour')
            and not (g['process_hint'] in ('combustion', 'fuel-cell-oxidation') and g['gas'] == 'carbon-monoxide'))


def _gas_made():
    """Projects whose page states a gas stream they put out (produce / convert / split), built or designed."""
    return {g['project_ref'] for g in _GAS if _is_product(g)}


def _gas_makes():
    """project -> its `makes` from a stated gas stream it puts out (a built or designed unit, never a goal), for
    projects whose page gives no other making process. The process is the stream's physics hint (econ names it)."""
    out = {}
    for g in _GAS:
        if _is_product(g) and g['process_hint']:
            out.setdefault(g['project_ref'], dict(operation_kind='condition-change', process=g['process_hint'],
                                                  from_gas_role=g['name']))
    return out


for _p in _PJ.get('projects', []):
    _gm = _gas_makes().get(_p['name']) if not _p.get('makes') else None
    if _gm:
        _p['makes'] = _gm


def _slug(s):
    return _re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


#: OSE projects published only as GitHub repositories (no wiki page of their own read), written by hand from the
#: repository's README and licence file at the commit fetched into the store on 2026-12-11.
EXTRA_PROJECTS = [
    dict(name='ose:vcs-library', display_name='Village Construction Set part library', kind='part-library', parent='',
         gvcs_category='', stage='', status_stated='',
         summary='Part library for the Village Construction Set 12-foot modules (parts, modules, assemblies, '
                 'structures) with schemas and validators, following the OSE Schema Canon.',
         page_url='https://github.com/OpenSourceEcology/vcs-library', page_revision='9c3f5520c9', read_on='2026-12-11',
         licence_page_note='LICENSE.md: "This library follows the OSE License for open source hardware '
                           'documentation."', notes='Repository commit 9c3f5520c9 (store PROVENANCE.json).'),
    dict(name='ose:openscad-library', display_name='OSE OpenSCAD files', kind='part-library', parent='',
         gvcs_category='', stage='', status_stated='',
         summary='Small OpenSCAD collection (bucket, rotor, tractor interface, warehouse) kept by OSE.',
         page_url='https://github.com/OpenSourceEcology/OpenSCAD', page_revision='c1e08b996b', read_on='2026-12-11',
         licence_page_note='', notes='Repository commit c1e08b996b; no licence file, CC BY-SA 4.0 under D-ose-1.'),
    # OSE's own software on GitHub (org listing read 2026-12-16): design tools, not machines
    dict(name='ose:iconic-cad', display_name='Iconic CAD (OSE fork)', kind='software', parent='',
         gvcs_category='', stage='', status_stated='',
         summary='Web parametric CAD for the Seed Eco-Home wall and foundation libraries, with IFC export; OSE\'s fork '
                 'of Collin DeSantis\'s Iconic CAD.',
         page_url='https://github.com/OpenSourceEcology/iconic-cad', page_revision='b6f48c8fe0', read_on='2026-12-16',
         licence='AGPL-3.0', licence_basis='LICENSE: "GNU AFFERO GENERAL PUBLIC LICENSE Version 3, 19 November 2007"',
         licence_page_note='', related=['ose:seed-eco-home'],
         notes='README: "This is Open Source Ecology\'s fork of Collin DeSantis\'s Iconic CAD"; upstream '
               'gitlab.com/collindesantis/iconic-cad. Not in the reference store.'),
    dict(name='ose:iconic-tutor', display_name='Iconic Tutor', kind='software', parent='',
         gvcs_category='', stage='', status_stated='README: "This early OSE demo includes a house wall-layout lesson, '
                                                   'a motor mounting-plate lesson and a twelve-cabin village lesson."',
         summary='Interactive composition tutor: compose a design from icons, change a source component and inspect '
                 'the FreeCAD result.',
         page_url='https://github.com/OpenSourceEcology/iconic-tutor', page_revision='d01769e1fb', read_on='2026-12-16',
         licence='AGPL-3.0', licence_basis='LICENSE: "GNU AFFERO GENERAL PUBLIC LICENSE Version 3, 19 November 2007"',
         licence_page_note='', notes='Not in the reference store.'),
    dict(name='ose:ose-library-workbench', display_name='OSE Library Workbench (FreeCAD)', kind='software',
         parent='', gvcs_category='', stage='', status_stated='',
         summary='FreeCAD 1.x workbench for browsing, compiling, editing and validating OSE Schema Canon libraries '
                 '(the vcs-library housing and machine entries).',
         page_url='https://github.com/OpenSourceEcology/ose-library-workbench', page_revision='4b08f8fc5a',
         read_on='2026-12-16', licence_page_note='', related=['ose:vcs-library'],
         notes='No licence file; CC BY-SA 4.0 under D-ose-1. Not in the reference store.'),
]


#: outside open projects (publisher 'other'; hydrogen / gas research 2026-12-16, GAS_HANDLING_PLAN): pointers with
#: their own licence, or 'reference only' when none is stated or it is unverified. No figures (not page-verified here).
try:
    with open(_os.path.join(_os.path.dirname(__file__), 'custom', 'other_projects.json')) as _fh:
        EXTRA_PROJECTS += _json.load(_fh)['projects']
except FileNotFoundError:
    pass

def _resolve_project(k, names):
    while k and k not in names and k in FILE_PROJECT_FALLBACK:
        k = FILE_PROJECT_FALLBACK[k]
    return k if k in names else ''


def _no_capability_reason(p, names_with_specs, parents_of_capable):
    """Why an OSE project that makes things still gets no ose-4 capability ('' = it gets one)."""
    if p.get('publisher', 'ose') != 'ose':
        return 'an outside design, kept for reference only'
    if p['stage'] == 'planning':
        return 'the GVCS chart places it at Planning'
    if not p['stage'] and p['name'] not in names_with_specs:
        return 'not on the GVCS chart and no page states a figure of a built or designed machine (goals only, or none)'
    if p['name'] in parents_of_capable:
        return 'its versions carry the capabilities; the family\'s figures stay specs'
    return ''


def _project_rows():
    names = {p['name'] for p in _PJ.get('projects', []) + EXTRA_PROJECTS}
    caps_by_project = {_resolve_project(v, names): k for k, v in CAPABILITY_PROJECT.items()}
    with_specs = {s['project_ref'] for s in _PJ.get('specs', [])   # a commercial benchmark is not the machine's own figure
                  if s.get('status') != 'target' and not s.get('key', '').startswith('benchmark_')}
    with_specs |= _gas_made()   # or a gas stream it is stated to put out (arc gas)
    allp = _PJ.get('projects', []) + EXTRA_PROJECTS
    makers = {p['name'] for p in allp if p.get('makes') and not _no_capability_reason(p, with_specs, set())}
    parents_of_capable = {p['parent'] for p in allp if p['name'] in makers or p['name'] in caps_by_project}
    rows = []
    for p in _PJ.get('projects', []) + EXTRA_PROJECTS:
        k = p['name']
        cap = caps_by_project.get(k, '')
        why = ''
        if not cap and p.get('makes'):
            why = _no_capability_reason(p, with_specs, parents_of_capable)
            cap = '' if why else 'ose-' + k.split(':', 1)[1]
        repos = [dict(repo=r, url='https://github.com/OpenSourceEcology/' + r) for r in PROJECT_REPOS.get(k, [])]
        rows.append(dict(
            name=k, display_name=p['display_name'], kind=p['kind'], publisher=p.get('publisher', 'ose'), parent=p['parent'],
            gvcs_category=p['gvcs_category'], stage=p['stage'], status_stated=p['status_stated'],
            summary=p['summary'], page_url=p['page_url'], page_revision=p['page_revision'], read_on=p['read_on'],
            licence=p.get('licence', 'CC BY-SA 4.0'), licence_basis=p.get('licence_basis', LIC_OSE_BASIS), repos_json=_json.dumps(repos),
            related_json=_json.dumps(p.get('related', [])), capability_ref=cap,
            warning=ALX_WARNING if k == 'ose:aluminum-extractor' else '', is_prior=True, provenance_id=PROV4,
            notes=' '.join(x for x in (p.get('licence_page_note', ''), p.get('notes', ''),
                                       ('Makes things (%s), but no capability: %s.' % (p['makes']['process'], why))
                                       if why else '') if x),
            _converge=('display_name', 'kind', 'parent', 'gvcs_category', 'stage', 'status_stated', 'summary',
                       'page_url', 'page_revision', 'read_on', 'licence', 'licence_basis', 'repos_json',
                       'related_json', 'capability_ref', 'warning', 'notes')))
    return rows


def _spec_rows():
    keep = ('name', 'project_ref', 'group', 'key', 'kind', 'value', 'low', 'high', 'text_value', 'unit', 'basis',
            'source', 'quote', 'notes')
    out = []
    for s in _PJ.get('specs', []):
        r = {k: s.get(k, '') for k in keep}
        r['basis'] = s.get('basis') or 'cited'
        st = s.get('status', '')
        r['notes'] = ('stated as %s. ' % st if st else '') + (s.get('notes') or '')
        r.update(is_prior=False, provenance_id=PROV4, _converge=keep[2:])
        out.append(r)
    return out


#: A file whose project has no row yet (its version page not read) is placed on the nearest project that has one.
FILE_PROJECT_FALLBACK = {'ose:ceb-press-v17.08': 'ose:ceb-press', 'ose:lifetrac-5': 'ose:tractor',
                         'ose:microtrac-v17.10': 'ose:microtractor', 'ose:cnc-torch-table-v19.10': 'ose:cnc-torch-table',
                         'ose:lifetrac-6': 'ose:tractor', 'ose:d3d-v19.04': 'ose:3d-printer',
                         'ose:d3d-mega-v23.05': 'ose:d3d-mega'}


def _file_rows():
    keep = ('name', 'project_ref', 'file_name', 'fmt', 'origin', 'origin_url', 'repo', 'commit', 'store_path', 'sha1',
            'bytes', 'licence', 'assess_state', 'objects', 'error_objects', 'top_solids', 'invalid_shapes',
            'bbox_mm_json', 'triangles', 'measured_with', 'notes')
    out = []
    for f in _FILES:
        r = {k: f.get(k, -1 if k in ('objects', 'error_objects', 'top_solids', 'invalid_shapes', 'triangles') else '')
             for k in keep}
        pr = r['project_ref']
        while pr and pr not in _PNAMES and pr in FILE_PROJECT_FALLBACK:
            pr = FILE_PROJECT_FALLBACK[pr]
        if pr != r['project_ref']:
            r['notes'] = ('placed on %s until %s has a row. ' % (pr, r['project_ref']) + r['notes']).strip()
            r['project_ref'] = pr
        r.update(is_prior=False, provenance_id=PROV4, _converge=keep[1:])
        out.append(r)
    return out


def _new_capabilities(projects):
    """A capability for each OSE project that makes things and has none from ose-1. Its notes carry the stated
    stage; its limits are the project's capability figures that were achieved or are in a released design."""
    names = {p['name'] for p in projects}
    have = {_resolve_project(v, names) for v in CAPABILITY_PROJECT.values()} - {''}
    caps, lims = [], []
    specs = {}
    for s in _PJ.get('specs', []):
        specs.setdefault(s['project_ref'], []).append(s)
    pj = {p['name']: p for p in _PJ.get('projects', []) + EXTRA_PROJECTS}
    for p in projects:
        k, cap = p['name'], p['capability_ref']
        if not cap or k in have:
            continue
        mk = pj[k]['makes']
        status = p['status_stated'] or 'not stated on the page'
        caps.append(dict(_cap(cap, 'OSE %s%s' % (p['display_name'], ' (%s)' % p['stage'] if p['stage'] else ''),
                              mk['operation_kind'], mk['process'], p['page_url'], LIC_OSE, status,
                              (('WARNING: ' + p['warning'] + ' ') if p['warning'] else '') + p['summary']),
                         tool_ref='openmachines.OpenDesignProject:' + k, provenance_id=PROV4,
                         notes_read=p['read_on']))
        for s in specs.get(k, []):
            g = _LIMIT_GROUP.get(s['group'])
            if s.get('about') != 'capability' or s.get('status') == 'target' or not g:
                continue
            lims.append(dict(name='%s:%s:%s' % (cap, g, s['key']) + ('=' + s['text_value'] if s['kind'] == 'text' else ''),
                             capability_ref=cap, group=g, key=s['key'], kind=s['kind'], value=s['value'],
                             low=s['low'], high=s['high'], text_value=s['text_value'], unit=s['unit'], basis='cited',
                             source='%s: "%s"' % (s['source'], s['quote']), is_prior=False, provenance_id=PROV4,
                             notes='From OpenDesignSpec %s (stated as %s).' % (s['name'], s.get('status') or '?')))
    for c in caps:  # the page read date is ose-4's, not ose-1's
        c['notes'] = c['notes'].replace('(read %s)' % READ, '(read %s)' % c.pop('notes_read'))
    return caps, lims


SEED_OPEN_PROJECTS = _project_rows()
_PNAMES = {p['name'] for p in SEED_OPEN_PROJECTS}
from openmachines.openmachines_units import with_metric as _with_metric  # noqa: E402
SEED_OPEN_SPECS = _with_metric(_spec_rows())   # spec-metric: metric_* beside the printed value
SEED_OPEN_FILES = _file_rows()


def _gas_rows():
    keep = ('name', 'project_ref', 'role', 'direction', 'gas', 'feed', 'process_hint', 'composition', 'status',
            'source', 'quote', 'notes')
    return [dict({k: g.get(k, '') for k in keep}, is_prior=False, provenance_id=PROV_GAS, _converge=keep[1:])
            for g in _GAS if g['project_ref'] in _PNAMES]


SEED_OPEN_GAS_ROLES = _gas_rows()


SEED_OSE4_CAPABILITIES, SEED_OSE4_LIMITS = _new_capabilities(SEED_OPEN_PROJECTS)

_names = {p['name'] for p in SEED_OPEN_PROJECTS}
for _c in SEED_OPEN_CAPABILITIES:  # ose-1 capabilities point at their project row once it exists
    _pk = _resolve_project(CAPABILITY_PROJECT.get(_c['name'], ''), _names)
    if _pk:
        _c['tool_ref'] = 'openmachines.OpenDesignProject:' + _pk
    _c['_converge'] = ('label', 'tool_ref', 'notes')


# ---- mpm-2 (arc mpm, D-mpm-2): shared module groups, from quoted page statements ------------------------------------
from openmachines.openmachines_modules import module_rows  # noqa: E402
SEED_MODULE_GROUPS, SEED_MODULE_USES, MODULE_GROUPS_BY_PROJECT = module_rows(
    _load('module_uses.json').get('uses', []), {p['name'] for p in SEED_OPEN_PROJECTS})

# ---- mpm-3 (arc mpm): machine BOMs as shared stock sections, parts and part uses ------------------------------------
from openmachines.openmachines_parts import part_rows  # noqa: E402
SEED_STOCK_SECTIONS, SEED_MACHINE_PARTS, SEED_PART_USES = part_rows(_load('bom_parts.json'),
                                                                    {p['name'] for p in SEED_OPEN_PROJECTS})

# ---- mpm-1 (arc mpm, D-mpm-1): which machines are needed most -----------------------------------------------------
from openmachines.openmachines_priority import SEED_PRIORITY_WEIGHTS, priority_rows  # noqa: E402
SEED_MACHINE_PRIORITIES = priority_rows(SEED_OPEN_PROJECTS, SEED_OPEN_CAPABILITIES + SEED_OSE4_CAPABILITIES,
                                        _PJ.get('specs', []), SEED_OPEN_FILES,
                                        makes={p['name']: p.get('makes') for p in _PJ.get('projects', []) + EXTRA_PROJECTS},
                                        groups_by_project=MODULE_GROUPS_BY_PROJECT)


# ---- mcat-1 (Dustin 2026-12-16): the category tree (GVCS category -> machine family) -------------------------------
from openmachines.openmachines_categories import category_rows  # noqa: E402
SEED_MACHINE_CATEGORIES, SEED_CATEGORY_ASSIGNMENTS = category_rows(
    SEED_OPEN_PROJECTS, {k: v['categories'] for k, v in _load('wiki_categories.json').get('pages', {}).items()},
    _json.loads(SEED_PRIORITY_WEIGHTS[0]['process_tiers_json']),
    {p['name']: p.get('makes') for p in _PJ.get('projects', []) + EXTRA_PROJECTS},
    SEED_OPEN_CAPABILITIES + SEED_OSE4_CAPABILITIES)


# ---- mpm-4 (arc mpm): hydraulic modules as parameter spaces (quoted equations, archetypes, stated values) -----------
from openmachines import openmachines_hydraulics as _H  # noqa: E402
SEED_OM_EQUATIONS = _H.equation_rows()
SEED_OM_ARCHETYPES = _H.archetype_rows()
SEED_MODULE_PARAMETERS = _H.observation_rows(
    SEED_OPEN_SPECS, {a['project_ref'] for a in SEED_CATEGORY_ASSIGNMENTS if a['family_ref'].endswith('/power-cube')})

# ---- mpm-5 (arc mpm): the compression and sharing report ------------------------------------------------------------
from openmachines import openmachines_footprint as _FP  # noqa: E402
from openmachines.openmachines_modules import COUNTED as _COUNTED  # noqa: E402
_fp_machines = _FP.machine_rows(SEED_STOCK_SECTIONS, SEED_MACHINE_PARTS, SEED_PART_USES, SEED_OPEN_FILES)
_fp_family = {a['project_ref']: 'mgrp:' + a['family_ref'].rsplit('/', 1)[-1] for a in SEED_CATEGORY_ASSIGNMENTS}
SEED_FOOTPRINTS = (_fp_machines + _FP.module_group_rows(_fp_machines, SEED_MODULE_USES, _COUNTED, _fp_family)
                   + _FP.class_rows([('OpenDesignSpec', SEED_OPEN_SPECS), ('MachinePartUse', SEED_PART_USES),
                                     ('MachinePart', SEED_MACHINE_PARTS), ('MachineStockSection', SEED_STOCK_SECTIONS),
                                     ('MachineModuleUse', SEED_MODULE_USES),
                                     ('MachineModuleParameter', SEED_MODULE_PARAMETERS)]))

def _mpm4_pairs():
    """Equations always (EquationDefinition is core); archetypes only when composition is enabled."""
    pairs = [('EquationDefinition', _ByName('polariApiServer.equationDefinition:EquationDefinition'), SEED_OM_EQUATIONS)]
    try:
        from polariApiServer.module_gating import module_enabled
        if not module_enabled('composition'):
            return pairs
    except Exception:                                       # noqa: BLE001 - gating absent: treat as all modules on
        pass
    return pairs + [('PartArchetypeDefinition', _ByName('composition.archetype_basis:PartArchetypeDefinition'),
                     SEED_OM_ARCHETYPES)]


from openmachines.openmachines_fits import fit_seed_pairs  # noqa: E402 - mpm-11 rows of tolerancing's classes
from openmachines.openmachines_joints import joint_seed_pairs  # noqa: E402 - join-5 rows of composition's class
from openmachines.openmachines_items import ose2_seed_pairs  # noqa: E402 - ose-2 rows of engineered_items' classes


def openmachines_seed_pairs():
    def by(cls):
        return _ByName('mech.mech_capability_basis:%s' % cls)
    from openmachines import openmachines_basis as b
    return [('ManufacturingCapability', by('ManufacturingCapability'), SEED_OPEN_CAPABILITIES + SEED_OSE4_CAPABILITIES),
            ('ManufacturingLimit', by('ManufacturingLimit'), SEED_OPEN_LIMITS + SEED_OSE4_LIMITS),
            ('OpenDesignProject', b.OpenDesignProject, SEED_OPEN_PROJECTS),
            ('OpenDesignSpec', b.OpenDesignSpec, SEED_OPEN_SPECS),
            ('OpenDesignFile', b.OpenDesignFile, SEED_OPEN_FILES),
            ('OpenDesignGasRole', b.OpenDesignGasRole, SEED_OPEN_GAS_ROLES),
            ('MachinePriorityWeights', b.MachinePriorityWeights, SEED_PRIORITY_WEIGHTS),
            ('MachinePriority', b.MachinePriority, SEED_MACHINE_PRIORITIES),
            ('MachineModuleGroup', b.MachineModuleGroup, SEED_MODULE_GROUPS),
            ('MachineModuleUse', b.MachineModuleUse, SEED_MODULE_USES),
            ('MachineStockSection', b.MachineStockSection, SEED_STOCK_SECTIONS),
            ('MachinePart', b.MachinePart, SEED_MACHINE_PARTS),
            ('MachinePartUse', b.MachinePartUse, SEED_PART_USES),
            ('MachineCategory', b.MachineCategory, SEED_MACHINE_CATEGORIES),
            ('MachineCategoryAssignment', b.MachineCategoryAssignment, SEED_CATEGORY_ASSIGNMENTS),
            ('MachineModuleParameter', b.MachineModuleParameter, SEED_MODULE_PARAMETERS),
            ('MachineFootprint', b.MachineFootprint, SEED_FOOTPRINTS)] + _mpm4_pairs() + ose2_seed_pairs(SEED_OPEN_PROJECTS, _ByName) + fit_seed_pairs(_ByName) + joint_seed_pairs(_ByName)


OPENMACHINES_SEED_PAIRS = openmachines_seed_pairs()
