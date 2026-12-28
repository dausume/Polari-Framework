"""
@module motors.objects.drive_unit.MechanicalDrivePurpose

Row class MechanicalDrivePurpose of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: requests are "for
optimization" and the named purpose "specifies what it is being optimized towards, and when other larger assemblies
are finding their own solutions they will be looking for the latter"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalDrivePurpose(treeObject):
    """WHAT A MECHANICAL DRIVE IS FOR, by name: the thing a larger assembly looks up when it needs a drive (an arm's
    drive unit, a gantry axis, a lift axis, a clock). It points at the MechanicalDriveRequest rows that put numbers on
    it, which are what a search optimises against, and says which result is being pushed up. Not a fixed list: anyone
    may add a use case. Each row says whether it is CONFIRMED (something that exists does it, or an assembly row asks
    for it) or only ASSERTED (someone says a drive would be used this way), and on what. A purpose nobody has put
    numbers on yet is a row with no request, and says where its numbers would come from."""

    @treeObjectInit
    def __init__(self, name='', label='', description='', request_refs_json='[]', optimise_json='{}',
                 material_policy='', looked_up_by='', numbers_from='', status='no-request', standing='asserted',
                 standing_basis='', is_prior=True,
                 provenance_id='', notes='', manager=None):
        #: 'mdp-<what>', e.g. 'mdp-arm-drive-unit'.
        self.name = name
        self.label = label
        self.description = description
        #: MechanicalDriveRequest rows that quantify this purpose; the first is the default.
        self.request_refs_json = request_refs_json
        #: {quantity, point, basis}: which result a search pushes up for this purpose.
        self.optimise_json = optimise_json
        #: reference-allowed | abundant-only | '' (= each request's own).
        self.material_policy = material_policy
        #: which kinds of assembly look this purpose up, in words.
        self.looked_up_by = looked_up_by
        #: where this purpose's numbers come from or would come from, in words.
        self.numbers_from = numbers_from
        #: quantified (at least one request) | no-request.
        self.status = status
        #: confirmed | asserted.
        self.standing = standing
        #: what confirms it, or who asserted it and when.
        self.standing_basis = standing_basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
