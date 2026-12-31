"""
@module mech_fasteners.objects.fastener.MechPrintedScrewTest

Row class MechPrintedScrewTest of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPrintedScrewTest(treeObject):
    """A PRINTED SCREW SOMEBODY BROKE: size, way of printing, plastic, how it was loaded and at what force or torque it went. What
    the model is held against; a test of the very screw asked goes before the model."""

    @treeObjectInit
    def __init__(self, name='', plastic_ref='', d_mm=None, pitch_mm=None, way='', loaded_by='', results_json='[]',
                 print_json='{}', source='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        #: MechPrintedPlastic; empty = the source does not name it
        self.plastic_ref = plastic_ref
        self.d_mm = d_mm
        self.pitch_mm = pitch_mm
        #: lying | standing
        self.way = way
        #: tightening | pull | twist
        self.loaded_by = loaded_by
        #: the figure of every piece, N (tightening, pull) or N m (twist)
        self.results_json = results_json
        self.print_json = print_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
