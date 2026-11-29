"""
@module mech.objects.study.MechBeamStrategyResult

Row class MechBeamStrategyResult of the mech module, one class per file. mech-beam-strategy-study
(EMBEDDED_PLAN_SET_REVIEW_R1 §8). See MechBeamStudy for why this pair is new. The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBeamStrategyResult(treeObject):
    """ONE STRATEGY'S RESULT FOR ONE BEAM DUTY, KEPT. name = '<study>@r<revision>:<strategy>' (a strategy with two
    attachment bounds writes one row per bound: '...:S4-full', '...:S4-none'). Holds what the strategy is made of
    (printed and bought parts, fasteners, masses with unknowns named), whether the given access profile or
    capability can make it (per scenario), its stiffness (effective E*I, mid-span deflection against the limit, with
    the joint bounds) and strength (peak tension and compression per part against the material in its printed
    condition, the joints checked), the grade in the coverage words with every prior / knob / missing value named,
    the separate long-term (creep) line, and a plain-words paragraph. Never deleted or edited; a new input revision
    writes new rows."""

    @treeObjectInit
    def __init__(self, name='', study_ref='', revision='', strategy='', bound='', position=0, label='',
                 description='', status='', parts_json='{}', makeability_json='{}', stiffness_json='{}',
                 strength_json='{}', joints_json='{}', checks_json='[]', grade='', gaps_json='{}',
                 long_term_json='{}', explanation='', mass_g=-1.0, delta_mm=-1.0, delta_limit_mm=-1.0,
                 ei_nmm2=-1.0, part_count=-1, bought_count=-1, is_prior=True, provenance_id='', notes='',
                 manager=None):
        #: '<study>@r<revision>:<strategy>[-<bound>]' - the row key.
        self.name = name
        #: The MechBeamStudy row this belongs to ('<study>@r<revision>').
        self.study_ref = study_ref
        #: The input revision (same as the study row's).
        self.revision = revision
        #: Strategy key from the registry (beam_strategy_study.STRATEGIES), e.g. 'S3'.
        self.strategy = strategy
        #: '' | 'full' (fully composite, upper bound) | 'none' (non-composite, lower bound).
        self.bound = bound
        #: Order on the page.
        self.position = position
        #: Title, e.g. 'S3 standing print + tension rod through the core'.
        self.label = label
        #: What the strategy is, in plain words (from the registry).
        self.description = description
        #: evaluated | not-makeable | refused (with the reason in explanation).
        self.status = status
        #: JSON: pieces of beam, added parts, fasteners; printed / bought; masses (unknown named, never 0).
        self.parts_json = parts_json
        #: JSON: per scenario (now, after-sign-offs, once-built ...) the capability, orientation, piece count and
        #: grade from mech-part-feasibility-for-profile, or the one capability's answer.
        self.makeability_json = makeability_json
        #: JSON: effective E*I, mid-span deflection (rigid-joint and knob-joint bounds) against the limit, per scenario.
        self.stiffness_json = stiffness_json
        #: JSON: peak bending stress per part (tension / compression) against the material strength in its printed
        #: condition, the margins, the governing check.
        self.strength_json = strength_json
        #: JSON: splices and joints (positions, middle-of-span flags, joint model, the checks at each).
        self.joints_json = joints_json
        #: JSON list of every check: {check, status pass|fail|not-evaluated, demand, capacity, margin, grade, missing}.
        self.checks_json = checks_json
        #: valid | provisional | invalid (coverage words) for the short-term stiffness and strength result.
        self.grade = grade
        #: JSON: {priors: [...], knobs: [...], missing: [...], open_checks: [...]} each by name.
        self.gaps_json = gaps_json
        #: JSON: the long-term line (creep), graded separately (invalid for every printed strategy until creep data).
        self.long_term_json = long_term_json
        #: One paragraph in plain words: how it works and what limits it.
        self.explanation = explanation
        #: Total mass of the known parts (g); -1 when a part's mass is unknown (named in parts_json).
        self.mass_g = mass_g
        #: Headline mid-span deflection (mm, knob-joint bound in the headline scenario); -1 = not evaluated.
        self.delta_mm = delta_mm
        #: The deflection limit (mm).
        self.delta_limit_mm = delta_limit_mm
        #: Headline effective E*I (N mm^2) of the continuous section; -1 = not evaluated.
        self.ei_nmm2 = ei_nmm2
        #: Parts in the headline scenario (pieces + added parts + fasteners); -1 = unknown.
        self.part_count = part_count
        #: Of those, bought ones; -1 = unknown.
        self.bought_count = bought_count
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
