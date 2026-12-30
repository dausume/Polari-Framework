"""
@module motors.objects.drive_unit.MechanicalDriveInterconnect

Row class MechanicalDriveInterconnect of the motors module, one class per file. Arc mdg (Dustin 2026-12-27: "independent
engines for the 3 and designing the interconnects to use those engines together"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalDriveInterconnect(treeObject):
    """ONE COUPLING AS ONE DRIVE UNIT MAKES IT: the kind, the unit, and the arrangement chosen (what is fixed to what).
    The numbers that cross it are computed (motors-drive-couplings), not stored."""

    @treeObjectInit
    def __init__(self, name='', display_name='', unit_ref='', kind_ref='', arrangement='', basis='', interface_ref='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: '<unit>/<kind>'.
        self.name = name
        self.display_name = display_name
        #: the MechanicalDriveUnitDefinition.
        self.unit_ref = unit_ref
        #: the MechanicalDriveInterconnectKind.
        self.kind_ref = kind_ref
        #: in words; '' when the source does not show it.
        self.arrangement = arrangement
        #: where the arrangement is read from.
        self.basis = basis
        #: composition InterfaceDefinition of the physical joint, when one is held.
        self.interface_ref = interface_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
