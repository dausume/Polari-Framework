"""
@module mech.custom.bench_analyses

The Assembly Bench's operations as AnalysisCall entry points (`fn(manager, **params) -> dict`), seeded in
mech_bench_seed and run through the generic /executeSolutionStepped door. They replace the custom
/api/mech/assembly-bench/* doors (bench_api, retired 2026-12-09 - custom/bench_client keeps the suite's door-shaped calls):

  door (bench_api)                       analysis                 solution
  GET  /parts                            mech-bench-parts         mech-run-bench-parts
  GET|POST /parts/{part}                 mech-bench-inspect       mech-run-bench-inspect      (part, fixtures)
  GET  /parts/{part}/cad                 mech-bench-cad           mech-run-bench-cad          (part) -> macro text
  POST /fixture                          mech-bench-fixture       mech-run-bench-fixture      (params)
  POST /compile                          mech-bench-compile       mech-run-bench-compile      (design)
  POST /replay                           mech-bench-replay        mech-run-bench-replay       (design)
  PUT  /designs/{key}                    mech-bench-save          mech-run-bench-save         (design, revision)
  GET  /designs, GET /designs/{key}      -- none: the generic CRUDE door GET /MechBenchDesign serves the rows

Every operation reads and writes the object tree (custom/bench_rows): designs are MechBenchDesign rows and
generated catalog entries MechBenchGeneratedPart rows. Same payloads as the doors plus `ok`; a refusal is
`{ok: False, error, status}` with the status the door would have answered (400 invalid, 404 unknown, 409 stale).
"""
# a pure read: runs without the single-writer lease (Dustin 2026-12-10, polariNoCode.analysis_calls)
from polariNoCode.analysis_calls import read_only
from mech.custom import bench_rows
from mech.custom.bench_catalog import Catalog, fixture_macro
from mech.custom.bench_design import compile_design, process_plan
from mech.custom import bench_store as store
from mech.custom.bench_store import RevisionConflict
from mech.custom.chassis.process import replay as _replay


def save_design(catalog, design, revision, definitions=(), manager=None):
    """Compile, plan and save through the store (honours POLARI_BENCH_STORE) - moved from the retired bench_api door
    (2026-12-09); parametric_assembly.save_copy publishes generated copies with it."""
    rows = compile_design(catalog, design)
    process = process_plan(rows)
    rev = store.save(design, rows, revision, definitions, manager=manager)
    return {"revision": rev, "objects": rows, "process": process}


def _refuse(exc, status=400):
    return {'ok': False, 'error': str(exc), 'status': 409 if isinstance(exc, RevisionConflict) else status}


def _catalog(manager, extra=()):
    catalog = Catalog(manager)
    bench_rows.restore_catalog(manager, catalog)
    for key in list(bench_rows.live_fixture_ids(manager)) + list(extra or ()):
        catalog.resolve(key)
    return catalog


@read_only
def bench_parts(manager, **_):
    catalog = _catalog(manager)
    return {'ok': True, 'parts': [catalog.summary(k) for k in catalog.parts]}


@read_only
def bench_inspect(manager, part='', fixtures=None, **_):
    try:
        drafts = fixtures or []
        if not isinstance(drafts, list) or len(drafts) > 500:
            raise ValueError('Use up to 500 generated fixture references.')
        catalog = _catalog(manager, drafts)
        return {'ok': True, **catalog.inspect(part), 'used_by': bench_rows.used_by(manager, part)}
    except (ValueError, TypeError) as exc:
        return _refuse(exc)


@read_only
def bench_cad(manager, part='', **_):
    try:
        return {'ok': True, 'filename': part + '.FCMacro', 'content_type': 'text/plain', 'text': fixture_macro(part)}
    except ValueError as exc:
        return _refuse(exc)


@read_only
def bench_fixture(manager, params=None, **_):
    try:
        if not isinstance(params, dict):
            raise ValueError('Expected fixture parameters (major_diameter, pitch, grip, key_af, clearance).')
        catalog = _catalog(manager)
        screw, insert = catalog.add_fixture(params)
        return {'ok': True, 'screw': catalog.summary(screw), 'insert': catalog.summary(insert)}
    except (ValueError, TypeError) as exc:
        return _refuse(exc)


def _named(manager, design, design_name):
    """cpc-2: a saved design picked by NAME (a configured page passes its selected MechBenchDesign row) - its stored body and
    compiled objects; else the design dict as given."""
    if not design_name:
        return design, None
    try:
        saved = bench_rows.load(manager, str(design_name))
    except KeyError:
        raise ValueError('No saved bench design named %r.' % design_name)
    return saved['design'], saved['objects']


@read_only
def bench_compile(manager, design=None, objects=None, design_name='', **_):
    """Compile a design, or - given the `objects` a saved design compiled to - plan those exactly as stored (what
    the door's GET /designs/{key} returned beside the snapshot). cpc-2: `design_name` plans a saved design as stored."""
    try:
        if design_name:
            design, objects = _named(manager, design, design_name)
        if isinstance(objects, dict) and objects:
            return {'ok': True, 'objects': objects, 'process': process_plan(objects)}
        rows = compile_design(_catalog(manager), design)
        return {'ok': True, 'objects': rows, 'process': process_plan(rows)}
    except (ValueError, TypeError) as exc:
        return _refuse(exc)


@read_only
def bench_replay(manager, design=None, design_name='', **_):
    """cpc-2: `design_name` replays a saved design (its stored body)."""
    try:
        design, _objects = _named(manager, design, design_name)
        states = _replay(process_plan(compile_design(_catalog(manager), design)))['states']
        return {'ok': True, 'steps': [s['operation_id'] for s in states], 'physical_completion_verified': False}
    except (ValueError, TypeError) as exc:
        return _refuse(exc)


def bench_save(manager, design=None, revision=None, definitions=(), **_):
    """Compile (validates against the catalog), then save as a MechBenchDesign row at revision+1."""
    try:
        if not isinstance(design, dict) or not design.get('id'):
            raise ValueError('Assembly identity mismatch.')
        catalog = _catalog(manager)
        rows = compile_design(catalog, design)
        rev = bench_rows.save(manager, design, rows, revision, definitions)
        return {'ok': True, 'revision': rev, 'objects': rows, 'process': process_plan(rows)}
    except (ValueError, TypeError) as exc:
        return _refuse(exc)
