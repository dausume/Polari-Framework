"""
@module experiment_optimization.objects.experiment.StudyApproach

Row class StudyApproach of the experiment_optimization module, one class per file. Arc std (Dustin 2026-12-31: "structure our studies and their approaches as data").
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StudyApproach(treeObject):
    """A WAY OF STUDYING, reusable: how the tries of a study are chosen, what runs them, when it fits and what it cannot show."""

    @treeObjectInit
    def __init__(self, name='', display_name='', kind='', engine_ref='', fits_when='', cannot_show='', cost='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: cases | grid | edge: study-run chooses the tries itself; other: another engine or a person does, and the tries are read or entered
        self.kind = kind
        #: the analysis or class that carries it out where study-run does not
        self.engine_ref = engine_ref
        self.fits_when = fits_when
        self.cannot_show = cannot_show
        self.cost = cost
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
