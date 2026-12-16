"""
@module tolerancing.objects.tol.TolProcessCapability

Row class TolProcessCapability of the tolerancing module (arc gdt).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class TolProcessCapability(treeObject):
    """What it is: WHAT ONE PROCESS / MACHINE CAN HOLD: an ISO IT grade or a +/- in mm, with its basis - a knob until measured on a
    test part. Never applied automatically; a check may suggest it."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', process: str = '', machine_ref: str = '', it_grade: int = 0, plus_minus_mm: str = '', basis: str = 'knob', evidence_ref: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.process = process  #: 'fdm-print', 'cnc-mill', 'laser-cut'
        self.machine_ref = machine_ref
        self.it_grade = it_grade  #: 0 = not given
        self.plus_minus_mm = plus_minus_mm
        self.basis = basis  #: CAPABILITY_BASES
        self.evidence_ref = evidence_ref  #: measured coupon / citation
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
