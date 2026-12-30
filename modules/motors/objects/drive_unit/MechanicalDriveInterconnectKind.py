"""
@module motors.objects.drive_unit.MechanicalDriveInterconnectKind

Row class MechanicalDriveInterconnectKind of the motors module, one class per file. Arc mdg (Dustin 2026-12-27: "independent
engines for the 3 and designing the interconnects to use those engines together"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalDriveInterconnectKind(treeObject):
    """ONE KIND OF COUPLING BETWEEN TWO PARTS of a mechanical drive: what crosses it, which side supplies each quantity
    and which needs it. The motor, gearbox and encoder engines never import one another; they meet only here.
    A composition InterfaceDefinition says how two parts are HELD (degrees of freedom, retention, failure); this says
    what they EXCHANGE."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', side_a='', side_b='', carries_json='[]', rule='',
                 not_modelled_json='[]',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mdi-<what>-<side a>-<side b>', e.g. 'mdi-ratio-gearbox-encoder'.
        self.name = name
        self.display_name = display_name
        self.description = description
        #: motor | gearbox | encoder | driver | case | load.
        self.side_a = side_a
        #: as side_a.
        self.side_b = side_b
        #: [{quantity, unit, given_by, needed_by}].
        self.carries_json = carries_json
        #: the evaluation in motors.custom.drive_couplings; '' = not modelled, always reported unknown.
        self.rule = rule
        #: what the rule leaves out, named in every result.
        self.not_modelled_json = not_modelled_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
