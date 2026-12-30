"""
@module printing_suite.objects.printing.PrinterPower

PrinterPower — what a printer draws while warming up and while printing.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PrinterPower(treeObject):
    """What it is: power while printing and energy to warm up, for a printer model or, with `machine` set, for one exact machine (which wins).
    Related concepts: `FabMachine`, `PrintPartTime`.
    How it is measured: with a meter at the wall. Until then a row carries figures measured on another, similar printer and says so in `measured_on`.
    `unit` is 'W' or 'VA'; volt-amperes are an upper limit of watts.
    """

    @treeObjectInit
    def __init__(self, name: str = '', model: str = '', machine: str = '', print_power: float = -1.0, warm_wh: float = -1.0, unit: str = 'W',
                 measured_on: str = '', basis: str = '', is_prior: bool = True, notes: str = ''):
        self.name = name
        self.model = model
        self.machine = machine
        self.print_power = print_power
        self.warm_wh = warm_wh
        self.unit = unit
        self.measured_on = measured_on
        self.basis = basis
        self.is_prior = is_prior
        self.notes = notes
