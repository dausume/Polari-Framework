"""
@module printing_suite.objects.printing.FabMachine

FabMachine — one exact fabrication machine, the one that stands there, not its model.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class FabMachine(treeObject):
    """What it is: one exact machine with a history of its own. Two machines of a model fail at different rates; what is learned about each is kept
    under this row's name and leans on its model until it has enough prints of its own.
    Related concepts: `PrinterDefinition` / `SlicerProfile.printer` (the model, `model` names it), `PrintPartOutcome` (its history), `PrinterPower`.
    How it is measured: typed once by the person who has the machine; `serviced_at` moves when something that matters is changed, and only
    outcomes from then on are its own.
    """

    @treeObjectInit
    def __init__(self, name: str = '', kind: str = 'fdm-printer', model: str = '', site: str = '', in_use: bool = True, serviced_at: str = '', notes: str = ''):
        self.name = name
        self.kind = kind
        self.model = model
        self.site = site
        self.in_use = in_use
        self.serviced_at = serviced_at
        self.notes = notes
