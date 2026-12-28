"""
@module motors.objects.drive_unit.MechanicalStatorToothGenerator

Row class MechanicalStatorToothGenerator of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: "generate
multiple types of stator teeth using different stator teeth generators"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalStatorToothGenerator(treeObject):
    """ONE SHAPE OF STATOR TOOTH AND HOW IT IS GENERATED: the function that settles the design's tooth parameters, the
    function that lays the tooth and the coil sides beside it into the field section, the parameters it takes, and
    the motor kinds it fits. A design names one (stator_tooth_generator in its params; blank = the default row), so
    another tooth shape is another row, and one not built yet is a row that says what is missing."""

    @treeObjectInit
    def __init__(self, name='', label='', tooth_kind='', applies_to_json='[]', prepare_ref='', regions_ref='',
                 parameters_json='{}', refuses='', status='not-built', is_default=False, source='', gaps_json='[]',
                 basis='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mst-<what>'.
        self.name = name
        self.label = label
        #: parallel-shoe | straight | tapered | ...
        self.tooth_kind = tooth_kind
        #: topologies (MotorDesignDefinition.topology) it fits.
        self.applies_to_json = applies_to_json
        #: 'package.module:function' (params, knobs) -> params with this tooth's own parameters settled, or raises
        #: ValueError naming what is missing.
        self.prepare_ref = prepare_ref
        #: 'package.module:function' laying one tooth and its coil sides into the unrolled field section.
        self.regions_ref = regions_ref
        #: {parameter: {default, meaning, basis}}.
        self.parameters_json = parameters_json
        self.refuses = refuses
        #: built | not-built.
        self.status = status
        #: the one a design that names none gets.
        self.is_default = is_default
        self.source = source
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
