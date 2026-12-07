"""
@module mechanical.mechanical_seed

The Mechanical assembly app's seed rows: its pieces (counts undetermined until mech-run-app-refresh runs) and its two
engines as AnalysisDefinition rows + one-call SolutionDefinition graphs (mech's `_solution` shape), so the page runs
them through the generic /executeSolutionStepped door and reads their results from CRUDE tables.

  mech-app-refresh   -> solution mech-run-app-refresh   (custom/app_engine.refresh_app)
  mech-design-check  -> solution mech-run-design-check  (custom/app_engine.check_design)
"""
import json

from mech.mech_analysis_seed import _solution

from mechanical import mechanical_app_basis as rows

#: the app's pieces, in the order a person assembles something (moved here from mechanical_api.PIECES, which now
#: re-exports this tuple so the old door and the rows can never disagree)
PIECES = (
    ('parts', 'Parts library', '/parts', 'parts',
     'Standard and source-matched parts by category: fasteners, extrusions, rails, inserts; each with its features.'),
    ('generators', 'Part generators', '/parts/customize', 'families',
     'Parametric families (threads, profiles, printed fixtures) previewed and generated through the CAD worker.'),
    ('table', 'Parts table', '/parts/table', 'parts',
     'Every part the Bench can place, searchable, with dimensions and which saved designs use it.'),
    ('bench', 'Assembly Bench', '/assembly-bench', 'designs',
     'Place occurrences, pick feature pairs and a join method, order the joins; saves a revisioned design.'),
    ('checks', 'Design checks', '/display/mechanical?tab=checks', 'designs',
     'Each saved design through the DOF count and the sequence replay; which engine answered each check.'),
    ('motion', 'Motion cases', '/display/mechanical?tab=motion', 'motion_cases',
     'One-DOF motion cases and their runs (drawer, rail, rotary) from the mech motion engine.'),
    ('rendering', 'Display and recording', '/display/mech-rendering', 'render_sessions',
     'Display fidelity, recording jobs and resource checks, independent of the simulation geometry.'),
    # No count: a saved design does not record which app sent it, and a guess by id would miscount.
    ('pot-flow', 'Pot and tower studies (aquaponics)', '/aquaponics/pot-flow', '',
     'A consumer: sized pot candidates open in the Bench as designs. Part of the aquaponics app.'),
)

SEED_MECH_APP_PIECES = [dict(name=key, title=title, what=what, route=route, count_key=count_key.replace('_', ' '),
                             count=-1, position=i)
                        for i, (key, title, route, count_key, what) in enumerate(PIECES)]

_ANALYSES = (
    ('mech-app-refresh', 'refresh_app', {},
     'Refresh the Mechanical app rows: piece counts, the engines it requires as resolved on this instance, and one '
     'summary per saved Bench design.'),
    ('mech-design-check', 'check_design', {'design': 'Bench design id'},
     'Take one saved Bench design through compile, process replay and the DOF count; persist its checks, planned '
     'steps and per-occurrence freedoms. Nominal counts and plans, never physical evidence.'),
)

SEED_MECH_APP_ANALYSES = [dict(
    name=n, domain='mech', callable_ref='mechanical.custom.app_engine:' + fn, description=d, params_json=json.dumps(p),
    enabled=True, is_prior=False, provenance_id='mechanical-app-v1',
    notes='Runs the existing mech engines unchanged; writes result rows only, never a design.')
    for n, fn, p, d in _ANALYSES]
SEED_MECH_APP_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES]


def mechanical_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechAppPiece', rows.MechAppPiece, SEED_MECH_APP_PIECES),
            ('MechAppEngine', rows.MechAppEngine, []),
            ('MechDesignSummary', rows.MechDesignSummary, []),
            ('MechDesignCheck', rows.MechDesignCheck, []),
            ('MechDesignStep', rows.MechDesignStep, []),
            ('MechDesignFreedom', rows.MechDesignFreedom, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MECH_APP_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MECH_APP_SOLUTIONS)]


MECHANICAL_SEED_PAIRS = mechanical_seed_pairs()
