"""
@module motors.objects.drive_unit.MechanicalDriveMounting

Row class MechanicalDriveMounting of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: joint-mounted
first, at the shoulder where the weight rests on the gantry; cord-connected for joints whose drive grows too large).
The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalDriveMounting(treeObject):
    """WHERE A DRIVE UNIT SITS RELATIVE TO THE JOINT IT MOVES, and which parts of the request's envelope therefore
    limit it. A request names one (envelope_json 'mounting'); the envelope rule of motors-drive-couplings reads it.
    A mounting whose transmission is not modelled is kept as a named row with status 'named', never left out."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', transmission='', binds_json='{}', status='', basis='',
                 not_modelled_json='[]', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mdm-<where>'.
        self.name = name
        self.label = label
        self.description = description
        #: 'direct' (the unit's output is the joint) | 'cord' (a cord or cable carries the motion to the joint).
        self.transmission = transmission
        #: {diameter_mm, length_mm, mass_g: 'limit' | 'not a limit' | 'not stated', why: {...}} - which envelope
        #: values of the request limit a unit mounted this way.
        self.binds_json = binds_json
        #: 'built' (the couplings check answers for it) | 'named' (its transmission is not modelled yet).
        self.status = status
        self.basis = basis
        self.not_modelled_json = not_modelled_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
