"""
@module experiment_optimization.objects.experiment.StudyMeasure

Row class StudyMeasure of the experiment_optimization module, one class per file. Arc std (Dustin 2026-12-31: "structure our studies and their approaches as data").
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StudyMeasure(treeObject):
    """ONE FIGURE STUDIES ARE JUDGED BY, the same across studies: unit, which way is better, and where it stands in the answer of each analysis that gives it."""

    @treeObjectInit
    def __init__(self, name='', display_name='', unit='', better='', where_json='{}', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.unit = unit
        #: more | less | empty = only told
        self.better = better
        #: JSON {analysis name: path in its answer, parts joined by dots, numbers count into lists}
        self.where_json = where_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
