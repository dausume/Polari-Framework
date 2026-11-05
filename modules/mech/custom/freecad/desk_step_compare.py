"""@module mech.custom.freecad.desk_step_compare
Index fresh desk build, GUI edits, reopened GUI saves and refusal evidence.
CX035_DESK_BUILD, CX035_DESK_GUI_REFERENCE and CX035_DESK_HEADLESS_REFERENCE
select measured directories. Run desk_gui_compare.py before this indexer.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os

source = Path(__file__).resolve()
refs = source.parents[1] / 'reference'
build = Path(os.environ['CX035_DESK_BUILD'])
gui = Path(os.environ['CX035_DESK_GUI_REFERENCE'])
headless = Path(os.environ['CX035_DESK_HEADLESS_REFERENCE'])
previous = Path(os.environ['CX035_DESK_PREVIOUS'])
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
files = {}


def index(path):
    files[str(path)] = dict(sha256=sha(path), bytes=path.stat().st_size)
    return files[str(path)]['sha256']


def read(path):
    index(path)
    return json.loads(path.read_text())


rotation_diagnostic=read(build.parent / 'ROTATION_DIAGNOSTIC.json')
assert not rotation_diagnostic['initial_raw_equal'] and rotation_diagnostic['ledger']['equal']
assert len(set(rotation_diagnostic['ledger']['hashes']))==1
assert rotation_diagnostic['metadata']['strings_preserved']
for path,meta in rotation_diagnostic['files'].items():assert meta['sha256']==index(Path(path))
rotation_refusals=read(build.parent / 'ROTATION_REFUSALS.json')
assert len(rotation_refusals['rejected'])==7 and rotation_refusals['existing_step_unchanged']
assert rotation_refusals['exporter_sha256']==index(source.with_name('desk_proto.py'))
index(build.parent/'rotation-refusals.py')
fresh = read(build / 'REFERENCE.json')
assert fresh['script_sha256'] == index(source.with_name('desk_proto.py'))
for name, digest in fresh['dependencies_sha256'].items():
    assert digest == index(source.with_name(name))
for name, meta in fresh['files'].items():
    assert meta['sha256'] == index(build / name)
model = build / 'desk-proto.FCStd'
comparison = read(gui / 'COMPARE.json')
assert comparison['script_sha256'] == index(source.with_name('desk_gui_compare.py'))
assert comparison['model_sha256'] == sha(model)
assert comparison['fresh_build']['reference_sha256'] == sha(build / 'REFERENCE.json')
assert len(comparison['cases']) == 5
for case in comparison['cases']:
    name = case['case']
    assert case['raw_step_equal'] and case['csv_byte_equality']
    assert case['gui_model_sha256'] == index(gui / name / 'desk.FCStd')
    assert case['raw_step_sha256'] == index(gui / name / 'desk.step') == index(headless / name / 'desk.step')
    for filename, digest in case['csv_sha256'].items():
        assert digest == index(gui / name / filename) == index(headless / name / filename)
for directory, expected_gui in [(gui, 1), (headless, 0)]:
    result = read(directory / 'REFERENCE.json')
    assert result['gui_up'] == expected_gui
    assert result['script_sha256'] == index(source.with_name('desk_gui_probe.py'))
    assert result['step_helper_sha256'] == index(source.with_name('native_step.py'))
    for shot in result['screenshots'].values():
        assert shot['sha256'] == index(Path(shot['path']))
for filename in ['CUT_LIST.csv', 'PRINT_LIST.csv', 'PANEL_LIST.csv', 'HARDWARE_LIST.csv']:
    assert index(previous / filename) == sha(build / filename) == sha(gui / 'default' / filename)
validation = read(build / 'VALIDATION.json')
assert validation['model_sha256'] == sha(model)
assert validation['script_sha256'] == index(source.with_name('desk_validation_probe.py'))
assert validation['exporter_sha256'] == sha(source.with_name('desk_proto.py'))
assert len(validation['rejected']) == 14 and validation['existing_exports_unchanged']
step_check = read(build / 'STEP_CHECK.json')
assert step_check['model_sha256'] == sha(model)
assert step_check['step_sha256'] == sha(build / 'desk-proto.step')
assert step_check['script_sha256'] == index(source.with_name('desk_step_probe.py'))
assert step_check['status'] == 'match'
index(previous / 'desk-proto.FCStd')
index(previous / 'desk-proto.step')
report = dict(date=datetime.now(timezone.utc).isoformat(), engine_version=fresh['engine_version'],
              script_sha256=sha(source), files=files, cases=comparison['cases'],
              model_sha256=sha(model), step_sha256=sha(build / 'desk-proto.step'),
              previous_model=str(previous / 'desk-proto.FCStd'), validation=validation,rotation_diagnostic=rotation_diagnostic,rotation_refusals=rotation_refusals,
              step_check=step_check, acceptance_complete=False,
              canonical_outputs_promoted=all(sha(refs / 'desk' / name) == sha(build / name)
                                             for name in fresh['files']) and sha(refs / 'desk/REFERENCE.json') == sha(build / 'REFERENCE.json'),
              scope='Fresh default build, five GUI Spreadsheet API edits, regenerated GUI saves, raw STEP and four CSV lists; 14 refusal cases and world-space STEP geometry checks. Literal hidden hardware and solver-rank requirements remain separate.')
out = refs / 'desk-step-parity'
out.mkdir(parents=True, exist_ok=True)
(out / 'REFERENCE.json').write_text(json.dumps(report, indent=2) + '\n')
print('Desk exact STEP/CSV cases verified:', len(comparison['cases']))
