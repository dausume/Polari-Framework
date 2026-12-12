"""
@module mech_faults.objects.faults.MechFaultDerivation

Row class MechFaultDerivation of the mech_faults module (arc mfd).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFaultDerivation(treeObject):
    """What it is:
    ONE RUN OF FAULT DERIVATION over a mechanical network and / or a machine's guards. Each run is a new row with its
    own candidates (never overwritten), so a revised schematic's run sits beside the original's and the two compare."""

    @treeObjectInit
    def __init__(self, name: str = '', network_ref: str = '', machine: str = '', seq: int = 0, rules_applied: int = 0,
                 counts_json: str = '{}', gaps_json: str = '[]', is_prior: bool = False, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name  #: 'mfd-run:<network or machine>:<seq>'
        self.network_ref = network_ref
        self.machine = machine
        self.seq = seq
        self.rules_applied = rules_applied
        self.counts_json = counts_json  #: {status: n}
        self.gaps_json = gaps_json  #: subjects that could not be reached at all
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
