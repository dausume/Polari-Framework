"""
@module shelving.objects.shelving.ShelvingEmulation

Row class ShelvingEmulation of the shelving module, one class per file (Dustin 2026-12-30: "We should notate for each emulated one
that we need to build one actually made and simulated from the material we are emulating as well"). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingEmulation(treeObject):
    """ONE PRINTED SHELF THAT STANDS IN FOR A REAL BUILDING SYSTEM, AND ITS REAL PARTNER. The print proves that the SHAPES go together; it
    says nothing about the real material. So a row is finished only when a partner has been designed, simulated AND built in the material
    it emulates: real_design_ref, real_simulation_ref and real_build_ref name those three, and an empty one is owed
    (shelving.custom.emulations.owed). A printed result is never entered as a real one."""

    @treeObjectInit
    def __init__(self, name='', display_name='', emulates='', order=0, printed_state='planned', printed_design_ref='', printed_as='',
                 printed_differs_json='[]', real_material_ref='', real_stock='', real_steps_json='[]', real_design_ref='',
                 real_simulation_ref='', real_build_ref='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: the building system it stands for, in words
        self.emulates = emulates
        #: the order in which the variants are taken
        self.order = order
        #: planned | drawn | printed | tested
        self.printed_state = printed_state
        #: what holds the printed design ('' = none yet)
        self.printed_design_ref = printed_design_ref
        #: how the shape is printed (thicker walls than the real stock, and why)
        self.printed_as = printed_as
        #: JSON [words]: where the print is NOT the real thing
        self.printed_differs_json = printed_differs_json
        #: core material name of the real partner ('' = not chosen)
        self.real_material_ref = real_material_ref
        #: the stock the real partner is made from
        self.real_stock = real_stock
        #: JSON [{step, tool_ref, rule_ref, gap}]: how the real partner is made; tool_ref a ManufacturingCapability, rule_ref a row that holds
        #: the rule it works by (e.g. an OrigamiLinePattern); gap = what is not held yet, in words
        self.real_steps_json = real_steps_json
        self.real_design_ref = real_design_ref
        self.real_simulation_ref = real_simulation_ref
        self.real_build_ref = real_build_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
