"""
@module motors.objects.drive_unit.MechanicalMotorMaterialRole

Row class MechanicalMotorMaterialRole of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: "common
would be materials for specific purposes"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalMotorMaterialRole(treeObject):
    """ONE MATERIAL ROLE EVERY MOTOR HAS OR MAY HAVE (magnet, conductor, core steel, sheet thickness, anneal, potting,
    coil former): the question "which material here, for this purpose" asked once, whatever the kind of motor. For
    each motor topology it names the MotorVariantAxis row whose options are that role's choices there; a topology
    with no axis for the role is listed as not mapped, in words. The common material search walks these rows and
    never looks at a motor's geometry."""

    @treeObjectInit
    def __init__(self, name='', role='', label='', description='', axes_json='{}', not_mapped_json='{}',
                 decides='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mmr-<role>'.
        self.name = name
        #: magnet | conductor | core-steel | sheet | anneal | potting | former.
        self.role = role
        self.label = label
        self.description = description
        #: {topology: MotorVariantAxis row name}.
        self.axes_json = axes_json
        #: {topology: why this role has no axis there}.
        self.not_mapped_json = not_mapped_json
        #: what the role mostly decides, in words.
        self.decides = decides
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
