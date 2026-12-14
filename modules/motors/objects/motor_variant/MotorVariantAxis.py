"""
@module motors.objects.motor_variant.MotorVariantAxis

Row class MotorVariantAxis of the motors module, one class per file. Arc mrg (mrg-3v, Dustin 2026-12-13: "we do not
want to be eliminating these variants, let's account for critical variations in design and material like adding
potting and fins vs not, and switching different materials and sheet depth"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorVariantAxis(treeObject):
    """ONE AXIS OF DESIGN OR MATERIAL VARIATION for a motor topology: potting, former / plate material, cooling,
    steel, sheet thickness. Each option is a named patch onto a design's params_json (deep-merged), with its basis,
    source and availability. A sweep takes the cartesian product of chosen axes over a base design and keeps EVERY
    combination as a MotorVariantRun row, including the unknown and refused ones (never eliminated)."""

    @treeObjectInit
    def __init__(self, name='', display_name='', topologies_json='[]', axis_key='', options_json='[]',
                 default_option='', description='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'axf-<axis>' e.g. 'axf-potting', 'axf-sheet'.
        self.name = name
        self.display_name = display_name
        #: MotorDesignDefinition topologies this axis applies to, e.g. ["axial-dual-stator"].
        self.topologies_json = topologies_json
        #: Short key used in variant codes and axis_values_json, e.g. 'potting'.
        self.axis_key = axis_key
        #: [{value, label, patch: {params patch, deep-merged}, availability (_shared.AVAILABILITY), basis, source,
        #:   notes}] in order coarse/plain -> refined.
        self.options_json = options_json
        #: The option a base design is taken to have when the axis is not swept.
        self.default_option = default_option
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
