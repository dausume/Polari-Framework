"""
@module mech_screw.objects.screw.MechThreadSize

Row class MechThreadSize of the mech_screw module (arc msr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechThreadSize(treeObject):
    """What it is: ONE THREAD SIZE: its form, nominal diameter d, pitch P, number of starts and hand. Lead = starts x
    P. One row serves a fastener (M8x1.25), a power screw (Tr8x8 = P2, 4 starts) and a thread-making route."""

    @treeObjectInit
    def __init__(self, name: str = '', designation: str = '', form_ref: str = '', d_mm: float = 0.0, pitch_mm: float = 0.0, starts: int = 1, lead_mm: float = 0.0, hand: str = 'right', series: str = '', source: str = '', source_label: str = 'V', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thread:M8x1.25', 'thread:Tr8x8'
        self.designation = designation
        self.form_ref = form_ref  #: MechThreadForm
        self.d_mm = d_mm  #: nominal (major) diameter
        self.pitch_mm = pitch_mm
        self.starts = starts
        self.lead_mm = lead_mm  #: starts x pitch
        self.hand = hand  #: HANDS
        self.series = series  #: 'coarse', 'fine', 'power'
        self.source = source
        self.source_label = source_label
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
