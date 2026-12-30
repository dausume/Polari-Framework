"""
@module mech_fasteners.objects.fastener.MechThreadKind

Row class MechThreadKind of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechThreadKind(treeObject):
    """A KIND OF THREAD TO TRY: the 60 degree profile at a multiple of the coarse pitch. A coarser thread is deeper, prints better and
    strips later, and leaves less core."""

    @treeObjectInit
    def __init__(self, name='', display_name='', pitch_of_coarse=1.0, suits='', source='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: pitch / the coarse pitch of the size
        self.pitch_of_coarse = pitch_of_coarse
        #: what it is for
        self.suits = suits
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
