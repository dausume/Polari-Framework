"""
@module kirimoto.kirimoto_basis

The INDEX of kirimoto rows (design §7) + the seeds: the store row (an
isle-app container), the instance rows, and the device profiles.

Two slicers are rows here, not two modules (the module keeps its first slicer's name): Kiri:Moto, the slicer for the
Klipper printers of the isle, and PrusaSlicer, which a makerspace's Prusa printers are sliced with and which also
ships a Voron bundle. Each is a `SlicerInstance`; each printer a slicer serves is a `SlicerProfile` named
`<printer>@<slicer>`. `printing_suite.custom.slicers` commands both from these rows.
"""
import json

from kirimoto.objects.kirimoto.SlicerInstance import SlicerInstance  # noqa: F401
from kirimoto.objects.kirimoto.SlicerProfile import SlicerProfile  # noqa: F401

#: the upstream pin — filled after PRINTER_STACK_GATE.md verifies the licence; the store refuses while unpinned
KIRIMOTO_UPSTREAM = {'repo': 'https://github.com/GridSpace/grid-apps', 'commit': 'ff7692241c48c3495da0bb8eb7455f906f3abb2d', 'licence': 'MIT (license.md; 256/275 source headers say All Rights Reserved and defer to license.md — PRINTER_STACK_GATE.md, amber note)'}
KIRIMOTO_IMAGE = 'polari/kirimoto:%s' % (KIRIMOTO_UPSTREAM['commit'][:10] if KIRIMOTO_UPSTREAM['commit'] != '<PIN ME>' else 'unpinned')
#: KIRIMOTO_IMAGE plus what slicing with no screen needs (custom/runner/Dockerfile) — the image a slice runs in
KIRIMOTO_RUNNER_IMAGE = KIRIMOTO_IMAGE.replace('polari/kirimoto:', 'polari/kirimoto-runner:')

#: PrusaSlicer as Debian packages it: a separate program in its own container, commanded through its command line only
PRUSASLICER_UPSTREAM = {'repo': 'https://github.com/prusa3d/PrusaSlicer', 'package': 'prusa-slicer', 'distribution': 'debian trixie', 'version': '2.9.2',
                        'licence': 'AGPL-3.0-or-later (run as a separate program; nothing of it is linked or copied into Polari — PRINTER_STACK_GATE.md)'}
PRUSASLICER_IMAGE = 'polari/prusaslicer:%s' % PRUSASLICER_UPSTREAM['version']

#: start and end code for a Voron under Klipper, as the Voron bundle PrusaSlicer ships writes it (Voron.ini 2.1.0:
#: `start_gcode = print_start EXTRUDER=… BED=…`, `end_gcode = print_end`), in Kiri:Moto's template words. The two macros
#: are the printer's own (printer.cfg); a printer whose macros take other names sets its own lines in device_json.
VORON_KIRI_DEVICE = {'gcodePre': ['print_start EXTRUDER={temp} BED={bed_temp}', 'G90', 'M83'], 'gcodePost': ['print_end'], 'gcodeFan': ['M106 S{fan_speed}']}


def _prusa(printer, bundle, printer_preset, print_preset, filament, bed, notes, process=None):
    return {'name': '%s@prusaslicer' % printer, 'printer': printer, 'bed_x_mm': bed[0], 'bed_y_mm': bed[1], 'bed_z_mm': bed[2], 'nozzle_mm': 0.4,
            'gcode_flavor': 'klipper' if bundle == 'Voron' else 'marlin',
            'device_json': json.dumps({'bundle': bundle, 'printer': printer_preset, 'print': print_preset, 'filament': filament}),
            'process_json': json.dumps(process or {}), 'notes': notes}


_BY_HAND = 'a printer Polari does not drive: the sliced file is carried to it; presets are PrusaSlicer\'s own for this printer (bundle PrusaResearch)'

SEED_KIRIMOTO_CATALOG = [{
    'name': 'kirimoto', 'title': 'Kiri:Moto slicer', 'kind': 'mesh-app', 'category': 'printing',
    'description': 'Browser-based slicer (FDM/CNC/laser) as an isle container app at kirimoto.isle; slices the printing suite\'s SliceJobs and sends gcode to the Voron guest\'s Moonraker.',
    'source_ref': KIRIMOTO_IMAGE, 'service': 'kirimoto', 'port': 8080,   # gs-app-server serves /kiri on 8080
    'domain': 'kirimoto.isle', 'published': KIRIMOTO_UPSTREAM['commit'] != '<PIN ME>',
    'notes': 'unpublished until the upstream commit is pinned (licence gate)' if KIRIMOTO_UPSTREAM['commit'] == '<PIN ME>' else ''}]

SEED_SLICER_INSTANCES = [{'name': 'kirimoto', 'domain': 'kirimoto.isle', 'upstream_commit': KIRIMOTO_UPSTREAM['commit'], 'moonraker_targets_json': '["voron-2.4-350"]',
                          'notes': 'the row the isle updates after isle app deploy kirimoto'},
                         {'name': 'prusaslicer', 'domain': '', 'upstream_commit': '', 'version': PRUSASLICER_UPSTREAM['version'], 'moonraker_targets_json': '[]',
                          'notes': 'command line only (no page, so no domain): the %s package of %s in the image %s' % (
                              PRUSASLICER_UPSTREAM['package'], PRUSASLICER_UPSTREAM['distribution'], PRUSASLICER_IMAGE)}]
# the Voron row stays first (kirimoto_selftest reads [0])
SEED_SLICER_PROFILES = [{'name': 'voron-2.4-350@kirimoto', 'printer': 'voron-2.4-350', 'bed_x_mm': 350.0, 'bed_y_mm': 350.0, 'bed_z_mm': 310.0,
                         'nozzle_mm': 0.4, 'gcode_flavor': 'klipper', 'device_json': json.dumps(VORON_KIRI_DEVICE),
                         'notes': 'bed from the seeded PrinterDefinition; start and end code call the printer\'s print_start / print_end macros, as the Voron bundle of PrusaSlicer does'},
                        _prusa('voron-2.4-350', 'Voron', 'Voron_v2_350_afterburner 0.4 nozzle', '0.2mm 0.4nozzle V2', 'Basic PLA @VORON', (350.0, 350.0, 310.0),
                               'presets of the Voron bundle PrusaSlicer ships: the direct-drive V2 350 (the printer row\'s toolhead is a Stealthburner; the bundle\'s plain '
                               '"Voron_v2_350" is the older bowden machine, 5.8 mm retraction); the height limit is this row\'s 310 mm (the bundle says 330)'),
                        _prusa('prusa-mk3s', 'PrusaResearch', 'Original Prusa i3 MK3S & MK3S+', '0.20mm QUALITY @MK3', 'Generic PLA', (250.0, 210.0, 210.0), _BY_HAND),
                        _prusa('prusa-mini', 'PrusaResearch', 'Original Prusa MINI & MINI+', '0.20mm QUALITY @MINI', 'Generic PLA', (180.0, 180.0, 180.0), _BY_HAND),
                        _prusa('prusa-mk4s', 'PrusaResearch', 'Original Prusa MK4S 0.4 nozzle', '0.20mm STRUCTURAL @MK4S 0.4', 'Generic PLA @MK4S', (250.0, 210.0, 220.0), _BY_HAND),
                        _prusa('prusa-core-one', 'PrusaResearch', 'Prusa CORE One 0.4 nozzle', '0.20mm STRUCTURAL @COREONE 0.4', 'Generic PLA @COREONE', (250.0, 220.0, 270.0), _BY_HAND),
                        _prusa('voron-0.2-120', 'Voron', 'Voron_v0 0.4 nozzle', '0.2mm 0.4nozzle V0', 'Basic PLA @VORON', (120.0, 120.0, 115.0),
                               'the bundle marks this preset unofficial: a bowden machine with a V6 nozzle; solid parts need a fill pattern that can be solid, so lines', {'fill_pattern': 'rectilinear'})]

KIRIMOTO_SEED_PAIRS = [('SlicerInstance', SlicerInstance, SEED_SLICER_INSTANCES), ('SlicerProfile', SlicerProfile, SEED_SLICER_PROFILES)]
KIRIMOTO_CLASSES = [cls for _, cls, _ in KIRIMOTO_SEED_PAIRS]
