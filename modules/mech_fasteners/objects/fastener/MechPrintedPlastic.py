"""
@module mech_fasteners.objects.fastener.MechPrintedPlastic

Row class MechPrintedPlastic of the mech_fasteners module, one class per file. The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechPrintedPlastic(treeObject):
    """ONE PLASTIC PRODUCT AS PRINTED, with what one source measured on it: by brand and grade, as strength differs between them and
    more between printing directions. What a source does not give stays empty; a product nobody measured is a row with
    nothing in it, and a calculation for it borrows the lowest figure held and says so."""

    @treeObjectInit
    def __init__(self, name='', display_name='', material_ref='', product='', strengths_json='{}', creep_json='[]', angles_json='{}',
                 print_json='{}', samples=None, not_stated_json='[]', source='', is_prior=False,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the core material it is a product of ('pla')
        self.material_ref = material_ref
        #: brand and grade as sold
        self.product = product
        #: MPa: pull_flat (along the layers), pull_edge, pull_standing (across the layers),
        #: pull_along_strands, pull_across_strands (one strand direction throughout), shear_in_layer,
        #: shear_between_layers, crush_flat
        self.strengths_json = strengths_json
        #: [{stress_mpa, hours, temperature_c, direction}]: time to break under steady load
        self.creep_json = creep_json
        #: bars pulled at angles: {angles_deg, turned_in_layer_mpa, turned_across_layers_mpa, pieces}
        self.angles_json = angles_json
        #: how the test pieces were printed
        self.print_json = print_json
        #: pieces per figure
        self.samples = samples
        self.not_stated_json = not_stated_json
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
