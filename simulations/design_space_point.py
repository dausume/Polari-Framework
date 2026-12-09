"""
@module simulations.design_space_point

DesignSpacePoint (mpe-18): one evaluated point of a DesignSpaceRun: where (point_json), how it was chosen (origin,
parent), and the evaluator's verdict per failure mode (margin, ok, detail, unit). Rows are written as points are
evaluated (so a run survives a crash) and are the run's replay memo; on completion the run's persist policy may
prune non-deciding points (deciding = boundary-search points, points whose nearest neighbour fails differently, the
largest viable). Named '<run>--p<idx>'.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class DesignSpacePoint(treeObject):
    """One evaluated point: coordinates, origin, per-mode margins."""

    @treeObjectInit
    def __init__(self, name='', run_ref='', idx=0, key_json='[]', point_json='{}', origin='', parent=-1, note='',
                 ok=False, first_failure='', modes_json='{}', size_json='{}', extra_json='{}', eval_s=0.0,
                 deciding=False, manager=None):
        self.name = name
        self.run_ref = run_ref
        #: evaluation order within the run (the Explorer's point id)
        self.idx = idx
        #: the Explorer's dedupe key (continuous axes rounded to 1e-12)
        self.key_json = key_json
        self.point_json = point_json
        #: seed | explore | creep | bisect | expand | limit-state ... (the Explorer's origin tag)
        self.origin = origin
        self.parent = parent
        self.note = note
        #: every mode passes
        self.ok = ok
        #: the first failing mode in the evaluator's order ('' = none)
        self.first_failure = first_failure
        #: {mode: {margin, ok, detail, unit}}
        self.modes_json = modes_json
        self.size_json = size_json
        #: evaluator extras (e.g. fieldTier)
        self.extra_json = extra_json
        #: evaluator wall time (s); 0 for points answered from the memo
        self.eval_s = eval_s
        #: kept by a 'deciding' policy
        self.deciding = deciding
