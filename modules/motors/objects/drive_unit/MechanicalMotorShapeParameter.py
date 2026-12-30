"""
@module motors.objects.drive_unit.MechanicalMotorShapeParameter

Row class MechanicalMotorShapeParameter of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: searches
specific to a kind of motor include "manipulation of geometries/math-shapes specific to a engine type"). The class
docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalMotorShapeParameter(treeObject):
    """ONE SHAPE NUMBER OF ONE KIND OF MOTOR THAT A SEARCH MAY MOVE: where it sits in the design, what it is, what
    moving it trades against, and which details of the motor model see it at all. Specific to the kind: another kind
    of motor has its own rows. A new manipulation is a new row."""

    @treeObjectInit
    def __init__(self, name='', topology='', key='', path='', label='', unit='', trades='', seen_by_json='[]',
                 default_from='', range_ref='', basis='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'msp-<kind>-<key>'.
        self.name = name
        #: MotorDesignDefinition topology (the MechanicalMotorGenerator it belongs to).
        self.topology = topology
        self.key = key
        #: dotted path in the design params_json, e.g. 'fem_section.yoke_radius_mm'.
        self.path = path
        self.label = label
        self.unit = unit
        #: what moving it trades against, in words.
        self.trades = trades
        #: motor engine details whose model sees this number, e.g. ["card", "field"].
        self.seen_by_json = seen_by_json
        #: where the value comes from when the design does not state it, in words ('' = always stated).
        self.default_from = default_from
        #: 'MotorVariantAxis row:option' holding a searched range for it, when one exists.
        self.range_ref = range_ref
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
