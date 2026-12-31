"""
@module maker_projects.custom.open_tools

OPEN TOOLS (Dustin 2026-12-12): every open-source tool design is a first-class tool - a ManufacturingCapability with
its own ManufacturingLimit rows - whether it is bought as a kit or fully built. These are the ones no other module
seeds (voron seeds the Voron 0.2, Voron 2.4 sizes and the Sovol SV08). Each is meant to be fully simulated in time
(MAKER_PROJECTS_PLAN prj-sim); ManufacturingCapability.tool_ref names its simulation model once one exists.

Limit basis: cited (the design's own documents), derived (computed here from cited figures, the formula in notes),
knob (our own design target).
"""
_N = 'research_notes/tool_routes_'


def _tool(name, label, process, licence, source, limits, kind='shape'):
    return dict(name=name, label=label, process=process, operation_kind=kind, licence=licence, source=source,
                limits=limits)


OPEN_TOOLS = [
    _tool('milo-v1.5-cnc', 'Millennium Machines Milo V1.5 desktop CNC mill', 'cnc-mill', 'GPL-3.0',
          'Milo V1.5 FAQ (millenniummachines.github.io, read 2026-12-12; %scnc.md)' % _N,
          {'build_x': (340, 'mm', 'cited'), 'build_y': (160, 'mm', 'cited'), 'build_z': (60, 'mm', 'cited')}),
    _tool('milo-v2.0-cnc', 'Millennium Machines Milo V2.0 desktop CNC mill', 'cnc-mill', 'GPL-3.0',
          'Milo V2.0 docs FAQ (MillenniumMachines/Milo-V2.0, read 2026-12-12; %scnc.md). A separate tool from V1.5 '
          '(different use cases, Dustin 2026-12-12)' % _N,
          {'build_x': (348, 'mm', 'cited'), 'build_y': (210, 'mm', 'cited'), 'build_z': (120, 'mm', 'cited')}),
    _tool('bill-bootstrap-mill', 'Bill the Bootstrap Mill (Expatria Technologies), cast concrete frame', 'cnc-mill', 'CERN-OHL-S-2.0',
          'github.com/Expatria-Technologies/bootstrap-bill-mill README, commit 8701e089, read 2026-12-31: "Machineable travels are '
          '~400mm in X and 300mm in Y / 150mm in Z". The steel-capable tier, the Milo V2.0 the budget one (Dustin 2026-12-31). The '
          'builder shows it cast and assembled; no cut in steel is shown yet. Its documentation may not be reused without permission',
          {'build_x': (400, 'mm', 'cited'), 'build_y': (300, 'mm', 'cited'), 'build_z': (150, 'mm', 'cited')}),
    _tool('voron-trident-350-fdm', 'Voron Trident 350 FDM printer', 'fdm-print', 'GPL-3.0',
          'VoronDesign/Voron-Trident (LICENSE GPL-3.0); size 350 per the kit listings (%svoron24.md). Z height not '
          'read' % _N, {'build_x': (350, 'mm', 'cited'), 'build_y': (350, 'mm', 'cited')}),
    _tool('fabulaser-mini-laser', 'Fabulaser Mini V3 laser cutter (40 W CO2)', 'laser-cut',
          'CERN-OHL-W-2.0 + CC BY-SA 4.0',
          'github.com/fab-machines/Fabulaser-Mini README, author claim (LASER_CUTTERS_SURVEY.md; %slaser_press.md)' % _N,
          {'build_x': (600, 'mm', 'cited'), 'build_y': (400, 'mm', 'cited')}),
    _tool('olsk-small-laser', 'OLSK Small Laser (40 W CO2; derived from the Fabulaser Mini)', 'laser-cut',
          'CERN-OHL-W-2.0; manual CC BY-SA 4.0',
          'github.com/Open-Lab-Starter-Kit/OLSK-Small-Laser, author claim (%slaser_press.md)' % _N,
          {'build_x': (600, 'mm', 'cited'), 'build_y': (400, 'mm', 'cited')}),
    _tool('fast-sheet-press', 'Open-source cold and hot sheet press (Woods, Brooks, Pearce 2024)', 'hot-press',
          'CERN-OHL-S-2.0 (OSHWA CA000055); firmware GPL-3.0',
          'HardwareX 2024, doi 10.1016/j.ohx.2024.e00566; github.com/uwo-fast/desktop-sheet-press (%slaser_press.md). '
          'pressure derived: 4 t bottle jack / 0.093 m2 plate' % _N,
          {'platen_x': (305, 'mm', 'cited'), 'platen_y': (305, 'mm', 'cited'), 'max_temp_C': (350, 'C', 'cited'),
           'pressure_MPa': (0.43, 'MPa', 'derived')}, kind='condition-change'),
    _tool('precious-plastic-sheetpress', 'Precious Plastic Sheetpress (1 m sheets)', 'hot-press', 'CC BY-SA 4.0',
          'onearmy.github.io/academy/build/sheetpress; licence PDF in ONEARMY/precious-plastic-kit (%slaser_press.md). '
          'Force not stated' % _N,
          {'platen_x': (1000, 'mm', 'cited'), 'platen_y': (1000, 'mm', 'cited'), 'max_temp_C': (300, 'C', 'cited')},
          kind='condition-change'),
    _tool('recreus-1x1-sheetpress', 'The Recreus Lab 1x1 m hot sheet press (Precious Plastic derived)', 'hot-press',
          'blueprints open per the seller (Precious Plastic derived, CC BY-SA 4.0)',
          'bazar.preciousplastic.com listing (%slaser_press.md). pressure derived: 15 t jack / 1.21 m2' % _N,
          {'platen_x': (1100, 'mm', 'cited'), 'platen_y': (1100, 'mm', 'cited'), 'pressure_MPa': (0.12, 'MPa', 'derived')},
          kind='condition-change'),
] + [_tool('binderless-hot-press-%d' % w, 'Binderless hot press, %d x %d mm panel at 5 MPa (our design)' % (w, w),
           'hot-press', 'ours (Polari mech_press)',
           'mech_press press_family defaults (panels 200 / 500 / 1000 mm; 5 MPa; 200 C): design targets',
           {'platen_x': (w, 'mm', 'knob'), 'platen_y': (w, 'mm', 'knob'), 'pressure_MPa': (5.0, 'MPa', 'knob'),
            'max_temp_C': (200.0, 'C', 'knob')}, kind='condition-change') for w in (200, 500, 1000)]

_GROUP = {'build_x': 'dimension', 'build_y': 'dimension', 'build_z': 'dimension', 'platen_x': 'dimension',
          'platen_y': 'dimension', 'pressure_MPa': 'force', 'max_temp_C': 'thermal'}


def capability_rows(prov):
    return [dict(name=t['name'], label='%s (open: %s)' % (t['label'], t['licence']), operation_kind=t['operation_kind'],
                 process=t['process'], tool_ref='', is_prior=False, provenance_id=prov, notes=t['source'])
            for t in OPEN_TOOLS]


def limit_rows(prov):
    return [dict(name='%s:%s:%s' % (t['name'], _GROUP[k], k), capability_ref=t['name'], group=_GROUP[k], key=k,
                 kind='value', value=float(v), text_value='', unit=u, basis=b, source=t['source'], is_prior=False,
                 provenance_id=prov, notes='open tool limit')
            for t in OPEN_TOOLS for k, (v, u, b) in t['limits'].items()]
