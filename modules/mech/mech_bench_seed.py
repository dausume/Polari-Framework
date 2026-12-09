"""
@module mech.mech_bench_seed

The Bench store's row classes (no seeded rows: designs are made on the Bench) and its one migration engine as an
AnalysisDefinition + one-call SolutionDefinition, run through the generic /executeSolutionStepped door:

  mech-bench-import-sqlite -> solution mech-run-bench-import-sqlite (custom/bench_rows.import_sqlite)
  mech-bench-{parts,inspect,cad,fixture,compile,replay,save} -> mech-run-bench-* (custom/bench_analyses)
"""
import json

from mech import mech_bench_basis as rows
from mech.mech_analysis_seed import _solution

_BENCH = (
    ('mech-bench-parts', 'bench_parts', {}, 'Every part the Bench can place, with its summary.'),
    ('mech-bench-inspect', 'bench_inspect', {'part': 'part id', 'fixtures': 'generated fixture ids (draft)'},
     'One part: features, possible mates and which saved designs use it.'),
    ('mech-bench-cad', 'bench_cad', {'part': 'generated fixture id'},
     'The FreeCAD macro for a generated fixture (text; the page offers it as a download).'),
    ('mech-bench-fixture', 'bench_fixture', {'params': 'major_diameter, pitch, grip, key_af, clearance (mm)'},
     'Generate a printed screw + keyed insert pair from parameters.'),
    ('mech-bench-compile', 'bench_compile', {'design': 'Bench design', 'objects': 'stored compiled rows (optional)',
                                             'design_name': 'a saved MechBenchDesign name (optional, instead of design)'},
     'Compile a design to mechanical rows and its process plan, or plan stored rows as saved (nothing saved).'),
    ('mech-bench-replay', 'bench_replay', {'design': 'Bench design',
                                           'design_name': 'a saved MechBenchDesign name (optional, instead of design)'},
     'Replay the design\'s join sequence through the process planner (planned, never physical).'),
    ('mech-bench-save', 'bench_save', {'design': 'Bench design', 'revision': 'revision the edit started from'},
     'Validate and save a design as a MechBenchDesign row at revision+1; a stale revision is refused (409).'),
)
_ANALYSES = (
    ('mech-bench-import-sqlite', 'import_sqlite', {},
     'Copy this instance\'s Assembly Bench SQLite file into MechBenchDesign / MechBenchGeneratedPart rows. '
     'Idempotent; never lowers a newer row revision. Run before setting POLARI_BENCH_STORE=rows.'),
)
SEED_BENCH_ANALYSES = [dict(
    name=n, domain='mech', callable_ref='mech.custom.bench_rows:' + fn, description=d, params_json=json.dumps(p),
    enabled=True, is_prior=False, provenance_id='mech-bench-rows-v1', notes='Migration only; writes rows, no files.')
    for n, fn, p, d in _ANALYSES] + [dict(
    name=n, domain='mech', callable_ref='mech.custom.bench_analyses:' + fn, description=d, params_json=json.dumps(p),
    enabled=True, is_prior=False, provenance_id='mech-bench-rows-v1',
    notes='The Bench on rows; replaces the /api/mech/assembly-bench doors.')
    for n, fn, p, d in _BENCH]
SEED_BENCH_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES + _BENCH]
# cpc-2: the inputs and graphs are CODE-owned (compile/replay gained `design_name`), so an instance that already holds these
# rows follows the code on boot (_converge); nothing a person edits lives in these fields.
for _r in SEED_BENCH_ANALYSES:
    _r['_converge'] = ('params_json', 'callable_ref')
for _r in SEED_BENCH_SOLUTIONS:
    _r['_converge'] = ('definition', 'contract_json')


def bench_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from polariApiServer.displayDefinition import DisplayDefinition
    from mech.mech_bench_page import SEED_MECH_BENCH_PAGE_DISPLAYS
    return [('MechBenchDesign', rows.MechBenchDesign, []),
            ('MechBenchGeneratedPart', rows.MechBenchGeneratedPart, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_BENCH_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_BENCH_SOLUTIONS),
            # cpc-2: /display/mech-bench, the configured page over these solutions
            ('DisplayDefinition', DisplayDefinition, SEED_MECH_BENCH_PAGE_DISPLAYS)]
