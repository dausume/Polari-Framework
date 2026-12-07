"""
@module mech.objects.study.MechBeamStudy

Row class MechBeamStudy of the mech module, one class per file. mech-beam-strategy-study (EMBEDDED_PLAN_SET_REVIEW_R1
§8). The class docstring below is the explanation.

WHY A NEW CLASS (the smallest pair, justified): no existing row holds "one beam duty, several ways to make it, every
answer kept". mechanical's MechDesignCheck / MechDesignSummary are keyed to a Bench design (design_ref, a Bench
revision number) and hold one free-text question and answer per row, with no grade, no gaps and no per-scenario
makeability; MechMotionRun is one motion case under one load case riding a SimulationRun time series;
materialsScience's FormulationSearchRun / FormulationCandidateResult rank material formulations by a score, which
this study deliberately does not compute. A study row plus a strategy-result row is the least that keeps the duty,
its revision and each strategy's numbers as separate small objects cross-referenced by name.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechBeamStudy(treeObject):
    """ONE BEAM DUTY STUDIED AT ONE INPUT REVISION. name = '<study>@r<revision>' (revision = sha256[:12] of every
    input: the duty, the strategy knobs and every value read from the tree). Kept, never deleted or edited: the same
    inputs rewrite the same values; changed inputs make a new row beside it. Its strategy results are
    MechBeamStrategyResult rows naming it in study_ref."""

    @treeObjectInit
    def __init__(self, name='', study='', revision='', sequence=0, label='', duty_json='{}', inputs_json='{}',
                 result_refs_json='[]', comparison_json='{}', summary='', created_at='', is_prior=True,
                 provenance_id='', notes='', manager=None):
        #: '<study>@r<revision>' - the row key.
        self.name = name
        #: The study id the caller gave, e.g. 'shelf-540-pla-dustin'. Every revision of it shares this.
        self.study = study
        #: sha256[:12] of the canonical JSON of all inputs (inputs_json).
        self.revision = revision
        #: 1 for the first revision of this study written, 2 for the next ... (the comparison's "latest").
        self.sequence = sequence
        #: Title shown on pages.
        self.label = label
        #: JSON: span, support, load (kind, total N, basis), deflection limit (ratio, basis), material, profile,
        #: access profile or capability, forbidden zones.
        self.duty_json = duty_json
        #: JSON: every input that decided the results (parameters, knobs with their basis, the values read with
        #: their basis) - what the revision hashes.
        self.inputs_json = inputs_json
        #: JSON list of the MechBeamStrategyResult names of this revision, in strategy order.
        self.result_refs_json = result_refs_json
        #: JSON: the side-by-side table and the plain factual rankings per single measure (no score, no winner).
        self.comparison_json = comparison_json
        #: One line, plain words.
        self.summary = summary
        #: ISO time the row was first written (not rewritten on an identical rerun).
        self.created_at = created_at
        #: True: most printed-material values behind it are priors (the results say which).
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
