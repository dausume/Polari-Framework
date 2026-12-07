"""
@module mech.mech_beam_strategy_seed

mech-beam-strategy-study (EMBEDDED_PLAN_SET_REVIEW_R1 §8; Dustin 2026-11-28 "try multiple strategies ... and keep the
different results") as runnable solutions:

  mech-beam-strategy-study   -> mech-run-beam-strategy-study    one beam duty -> every registered strategy evaluated
                                                                 and kept: a MechBeamStudy row '<study>@r<rev>' and
                                                                 one MechBeamStrategyResult row per strategy result
  mech-beam-strategy-compare -> mech-run-beam-strategy-compare  the kept results of one study revision side by side,
                                                                 with plain rankings per single measure (no score)
  mech-beam-fem-cross-check  -> mech-run-beam-fem-cross-check   one solid rectangular cantilever through
                                                                 materialsScience fem_engine against beam theory

Its own seed file (not mech_analysis_seed, whose selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs(). The two row classes ride here with no rows: the analysis writes them.

@consumers mech.mech_motion_seed (seed pairs), mech.mech_beam_strategy_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-beam-strategy-study', 'mech.custom.beam_strategy_study:beam_strategy_study',
     {'study': 'study id; rows are keyed <study>@r<revision> (revision = sha256 of every input)',
      'span_mm': 'clear span between the supports (mm), simply supported',
      'material': 'core material of the printed parts (pla, petg ...): no default',
      'profile': "MechExtrusionProfile of the beam (default '30-4')",
      'access_profile': 'AccessProfile name (scenarios now / after-sign-offs / once-built); or give capability',
      'capability': 'one ManufacturingCapability name instead of a profile',
      'load_kg': 'the load in kg (converted with standard gravity 9.80665 m/s^2); or load_n',
      'load_n': 'the load in N',
      'load_kind': "udl (uniform over the span, default) | point-mid",
      'load_basis': 'where the load comes from (required; an assumption said as one)',
      'deflection_ratio': 'deflection limit = span / ratio (default 200, a knob)',
      'deflection_basis': 'where the limit comes from',
      'forbidden_json': 'JSON [[from_mm, to_mm], ...] where no splice may sit (beam_split zones)',
      'strategies': "comma list of strategy keys ('' = every registered strategy)",
      'knobs_json': 'JSON {knob: value} overriding the stated geometry / process knobs (KNOBS)'},
     'Evaluate several strategies for making one beam (bought aluminium, standing print spliced, flat-printable '
     'slot, post-tensioned with a rod through the core, a flat-printed strongback or a bought metal stiffener '
     'underneath (fully composite and non-composite bounds), smooth or partly slotted sections printed flat) and '
     'keep every result: parts and masses, makeability per scenario, effective E*I and deflection against the limit '
     '(rigid and knob joint bounds), bending stresses against the printed-condition strengths, the joints, the '
     'grade with every prior / knob / missing value named, and a separate long-term (creep) line.'),
    ('mech-beam-strategy-compare', 'mech.custom.beam_strategy_study:beam_strategy_compare',
     {'study': 'the study id', 'revision': "a revision ('' = the latest written)"},
     'The kept results of one beam strategy study revision side by side, with plain factual rankings per single '
     'measure (lightest, stiffest, fewest parts, fewest bought parts, which fail a check). No score, no winner.'),
    ('mech-beam-fem-cross-check', 'mech.custom.beam_strategy_study:beam_fem_cross_check',
     {'material': 'core material', 'condition': "material condition (e.g. printed-Z; '' = unconditioned)",
      'length_mm': 'cantilever length (mm)', 'depth_mm': 'section depth (mm)', 'load_n': 'tip load (N)',
      'refines_json': 'JSON list of fem_engine refine values (mesh)'},
     'One solid rectangular cantilever through materialsScience fem_engine.solve_elasticity_2d (plane stress): '
     'the tip deflection against Euler-Bernoulli and Timoshenko beam theory, per mesh. States that the engine holds '
     'one material per domain, so the composite case is not run.'),
)
SEED_BEAM_STRATEGY_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='beam-strategy-study',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 §8 (Dustin 2026-11-28): beam strategies kept as MechBeamStudy / '
          'MechBeamStrategyResult rows; FEM through materialsScience fem_engine (D-mxc-7).')
    for n, ref, p, d in _OPS]
SEED_BEAM_STRATEGY_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def beam_strategy_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_study_basis import MechBeamStrategyResult, MechBeamStudy
    return [('MechBeamStudy', MechBeamStudy, []),
            ('MechBeamStrategyResult', MechBeamStrategyResult, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_BEAM_STRATEGY_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_BEAM_STRATEGY_SOLUTIONS)]
