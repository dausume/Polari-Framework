"""Compile a review journey from the pinned library, without cloning its BOM.

High-level chassis stages remain the checklist; detailed plans are drill-down
references, not duplicate tasks. Later stages are manual-backed proposals pending
part/feature binding and motion qualification. No step has full simulation coverage.
"""
import argparse
import hashlib
import json
from pathlib import Path
from .checklist import SCHEMA, Session
from . import process

MANUAL_SHA = '69f989092ea63b60a15407ce1c4b4f9e260702330ae00416a059eb705d5170fe'


def build(library):
    library = Path(library)
    source_files = ['planning/chassis-integration.json', 'planning/rail-carrier-detail.json',
                    'planning/rear-z-integration.json',
                    'assemblies/chassis/early-frame/processes/assembly/process.json']
    pins = {name: hashlib.sha256((library / name).read_bytes()).hexdigest() for name in source_files}
    pins['manual:2023-03-03'] = MANUAL_SHA
    chassis = json.loads((library / source_files[0]).read_text())
    process.require(chassis['carrier_source_variant']['selected'] == 'stock-extrusion'
                    and chassis['carrier_source_variant']['alternative_selected'] is False,
                    'only the pinned stock carrier selection is supported')
    steps = []

    def add(name, label, requires, pages, origin='manual-proposal'):
        steps.append({'id': name, 'label': label, 'requires': requires,
                      'manual_pages': pages, 'source_refs': ['manual:2023-03-03'],
                      'coverage': origin, 'simulation_evidence': None})

    add('prepare-base-parts', 'Inventory selected stock variant; prepare base parts and extrusions', [], list(range(8, 17)))
    for s in chassis['stages']:
        add(s['id'], s['label'], s['requires'] or ['prepare-base-parts'],
            s['manual_pages'], 'library-integration-plan')
        steps[-1]['source_refs'].append(chassis['id'] + '#' + s['id'])
        steps[-1]['qualification_needed'] = s.get('qualification_needed', [])
    # Bench-built modules can be reviewed independently before their integration.
    add('belt-carriage-prep', 'Prepare belt clamps and X carriage', ['prepare-base-parts'], [127, 128])
    add('route-belts', 'Route both CoreXY belts and attach the carriage', ['upper-braces', 'belt-carriage-prep'], list(range(129, 135)))
    add('tension-and-travel', 'Check belt tension, routing and XY travel', ['route-belts'], [135, 136])
    add('bed-plate-prep', 'Prepare build plate and mounting hardware', ['prepare-base-parts'], [139, 140, 143, 144])
    add('bed-functional-integration', 'Integrate supplied heater, sensor and protection hardware', ['bed-plate-prep'], [141, 142], 'external-functional-integration')
    add('bed-install', 'Install sprung bed on carrier', ['bed-functional-integration', 'z-drive-install'], [145, 146])
    add('bed-chain-travel', 'Complete cable-chain routing and check bed/gantry clearance', ['bed-install', 'tension-and-travel'], [146, 147, 148])
    add('extruder-preassembly', 'Build extruder mechanism from base parts', ['prepare-base-parts'], list(range(151, 170)))
    add('toolhead-functional-integration', 'Integrate selected supplied hotend, motor and fans', ['extruder-preassembly'], list(range(169, 181)), 'external-functional-integration')
    add('toolhead-install', 'Join toolhead to XY carriage and check movement', ['toolhead-functional-integration', 'tension-and-travel'], [181, 182])
    add('electronics-mounts', 'Fit structural panels and electronics mounts', ['bed-chain-travel', 'toolhead-install'], list(range(185, 195)))
    add('electrical-integration', 'Complete and independently verify electrical integration', ['electronics-mounts'], list(range(195, 206)), 'external-functional-integration')
    add('skirts-and-panels', 'Install skirts, bottom and side panels, spool holder and door', ['electrical-integration'], list(range(208, 227)))
    add('top-hat-preassembly', 'Build top hat frame and panels on the bench', ['prepare-base-parts'], list(range(229, 238)))
    add('top-hat-install', 'Install top hat and check hinges and cam locks', ['skirts-and-panels', 'top-hat-preassembly'], [238, 239, 240])
    add('mechanical-build-review', 'Review complete mechanical assembly and unresolved checks', ['top-hat-install', 'bed-chain-travel', 'toolhead-install'], [241])
    add('commissioning', 'External commissioning and functional acceptance', ['mechanical-build-review'], [], 'external-protocol-required')
    steps[-1]['source_refs'] = ['scope:commissioning-protocol-not-supplied']
    plan = {'schema': SCHEMA, 'assembly_ref': 'voron-v02', 'variant': 'stock-bed-carrier',
            'source_pins': pins, 'steps': steps,
            'detail_plan_refs': source_files[1:3], 'process_ref': source_files[3],
            'preassembly_refs': [p.get('id') for p in chassis['preassemblies']],
            'execution_ready': False,
            'scope': 'Review workflow prototype; not a qualified assembly or commissioning procedure',
            'limitations': [
                'Detail plans overlap; drill-down completion does not auto-complete parent stages.',
                'Early-frame process evidence gates remain authoritative in its own replay.',
                'Temporary H fixtures are reused; checklist references do not create BOM instances.',
                'No full-stage simulation reports are bound; sample animations cannot satisfy these gates.',
                'Later manual proposals require instance/feature binding and detailed operation recipes.',
                'Stock carrier only; variant changes require a new plan or explicit migration.',
                'Electrical and commissioning completion cannot be certified by this checklist.']}
    Session(plan)  # Validate dependencies and existing process compatibility.
    return plan


def load_existing_process(library):
    """Resolve original operation references without relaxing evidence gates."""
    root = Path(library) / 'assemblies/chassis/early-frame/processes/assembly'
    header = json.loads((root / 'process.json').read_text())
    operations = [json.loads(p.read_text())['operation'] for p in sorted((root / 'operations').glob('*.json'))]
    by_id = {op['id']: op for op in operations}
    process.require(len(by_id) == len(operations), 'duplicate source operation')
    process.require(set(by_id) == set(header['operation_refs']), 'source operation reference mismatch')
    return process.validate({'schema': header['existing_contract'],
                             'assembly_ref': header['assembly_ref'],
                             'part_refs': header['part_refs'],
                             'initial_facts': header['initial_facts'],
                             'operations': [by_id[ref] for ref in header['operation_refs']]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    plan = build(args.library)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'voron-v02-checklist.json').write_text(json.dumps(plan, indent=2) + '\n')
    (args.output / 'session-start.json').write_text(json.dumps(Session(plan).snapshot(), indent=2) + '\n')
    lines = ['VORON 0.2 CONTINUOUS BUILD REVIEW — stock carrier',
             'All boxes start unchecked. No full-stage simulation is qualified.', '']
    for n, step in enumerate(plan['steps'], 1):
        lines.extend([f"[ ] {n:02}. {step['label']} ({step['id']})",
                      '     Requires: ' + (', '.join(step['requires']) or 'none'),
                      f"     Manual pages: {step['manual_pages']}; coverage: {step['coverage']}"])
    (args.output / 'BUILD-CHECKLIST.txt').write_text('\n'.join(lines) + '\n')
    print(f"Validated {len(plan['steps'])} checklist milestones; full-stage simulations: 0")


if __name__ == '__main__':
    main()
