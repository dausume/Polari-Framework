"""@module mech.custom.freecad.fixture_step_compare
Index fresh fixture builds and their exact native GUI/headless STEP checks.
Run with Python and CX035_STEP_BUILD_ROOT after both fixture_step_probe modes.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os

source = Path(__file__).resolve()
root = Path(os.environ['CX035_STEP_BUILD_ROOT'])
refs = source.parents[1] / 'reference'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
files = {}


def index(path):
    files[str(path)] = dict(sha256=sha(path), bytes=path.stat().st_size)
    return files[str(path)]['sha256']


def read(path):
    index(path)
    return json.loads(path.read_text())


modes = {mode: read(root / mode / 'RESULT.json') for mode in ['gui', 'reopened']}
for mode, result in modes.items():
    assert result['script_sha256'] == index(source.with_name('fixture_step_probe.py'))
    assert result['gui_up'] == (mode == 'gui')
    for name, record in result['files'].items():
        assert record['sha256'] == index(root / mode / name)

cases = []
for name in ['mfx-1', 'mfx-2', 'mfx-3']:
    directory = root / name
    build = read(directory / 'REFERENCE.json')
    assert build['script_sha256'] == index(source.with_name(name.replace('-', '') + '.py'))
    assert build['step_helper_sha256'] == index(source.with_name('native_step.py'))
    for filename, record in build['files'].items():
        assert record['sha256'] == index(directory / filename)
    assert build['step_normalization'] == 'none'
    records = {mode: next(row for row in result['rows'] if row['name'] == name) for mode, result in modes.items()}
    assert records['gui']['input_sha256'] == sha(directory / (name + '.FCStd'))
    assert records['reopened']['input_sha256'] == sha(root / 'gui' / (name + '.FCStd'))
    for record in records.values():
        assert record['canonical_build_equal'] and record['repeat_equal']
        assert record['result']['sha256'] == build['raw_step_sha256'] == sha(directory / (name + '.step'))
    previous = read(refs / name / 'COMPARE.json')
    current = read(directory / 'COMPARE.json')
    delta = max(abs(previous['geometry'][part]['volume_mm3'] - geometry['volume_mm3']) for part, geometry in current['geometry'].items())
    cases.append(dict(name=name, raw_step_sha256=build['raw_step_sha256'], records=records,
                      previous_reference_max_part_volume_delta_mm3=delta))

mfx3 = read(root / 'mfx-3/REFERENCE.json')
assert mfx3['baseplate_model_sha256'] == sha(root / 'mfx-2/mfx-2.FCStd')
refusals = read(root / 'REFUSALS.json')
assert len(refusals['rejected']) == 5 and all(refusals[key] for key in ['existing_export_unchanged', 'writer_settings_restored', 'repeat_equal'])
index(root / 'refusals.py')
for phase in ['before', 'after']:
    for kind in ['catalog', 'assembly', 'motion', 'analysis']:
        index(root / (phase + '-' + kind + '.txt'))
index(root / 'conformance.txt')
index(source.with_name('native_extrusions.py'))
report = dict(date=datetime.now(timezone.utc).isoformat(), script_sha256=sha(source),
              engine_version=modes['gui']['engine_version'], build_root=str(root), cases=cases, files=files,
              refusals=refusals, fresh_baseplate_dependency=True, acceptance_complete=False,
              canonical_outputs_promoted=all(
                  sha(refs / name / filename) == sha(root / name / filename)
                  for name in ['mfx-1', 'mfx-2', 'mfx-3']
                  for filename in [name + '.FCStd', name + '.step', 'REFERENCE.json']),
              scope='Fresh revised builders, GUI saves and reopened GUI saves with native regeneration. Exact raw geometry-only STEP; no output rewriting. Canonical-output promotion is checked separately from dependency audits and remaining handoff gates.')
out = refs / 'canonical-step-build'
out.mkdir(parents=True, exist_ok=True)
(out / 'REFERENCE.json').write_text(json.dumps(report, indent=2) + '\n')
print('Three fixture STEP hashes match fresh build, GUI and reopened GUI; repeat exports match.')
