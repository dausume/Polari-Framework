"""
@module experiment_optimization.objects.experiment.StudyFinding

Row class StudyFinding of the experiment_optimization module, one class per file. Arc std (Dustin 2026-12-31: "structure our studies and their approaches as data").
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StudyFinding(treeObject):
    """WHAT A STUDY LED TO: one statement, the tries it rests on, how sure it is and what was changed by it. A later finding replaces it by name; the old one stays."""

    @treeObjectInit
    def __init__(self, name='', study_ref='', statement='', try_refs_json='[]', sure='', changed='', replaced_by_ref='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: Study
        self.study_ref = study_ref
        self.statement = statement
        #: JSON [StudyTry]
        self.try_refs_json = try_refs_json
        #: computed | computed twice | checked by another model | measured
        self.sure = sure
        #: what was done because of it
        self.changed = changed
        #: StudyFinding
        self.replaced_by_ref = replaced_by_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
