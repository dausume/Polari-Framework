"""
@module motors.objects.drive_unit.MechanicalMotorShapeTrend

Row class MechanicalMotorShapeTrend of the motors module, one class per file. Arc mdg (Dustin 2026-12-28: searches
specific to a motor are "tracking trends of manipulation leading to better results in particular use cases"). The
class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalMotorShapeTrend(treeObject):
    """ONE OBSERVED TREND: for this kind of motor, at this design, for this use case, moving this shape number by a
    small share moved the result by this share. A record of model runs, kept so the next search starts from what
    earlier ones saw. It holds only where it was taken (the base design, the request, the model detail)."""

    @treeObjectInit
    def __init__(self, name='', topology='', parameter_ref='', purpose_ref='', request_ref='', unit_ref='',
                 design_ref='', base_patch_json='{}', detail='', quantity='', base_value=None, step=None,
                 base_result=None, result_lower=None, result_higher=None, sensitivity=None, direction='unknown',
                 status='unknown', why='', others_json='{}', runs=0, basis='', is_prior=False, provenance_id='',
                 notes='', manager=None):
        #: 'mmt-<unit>-<purpose>-<parameter key>-<detail>'.
        self.name = name
        self.topology = topology
        #: MechanicalMotorShapeParameter row.
        self.parameter_ref = parameter_ref
        #: MechanicalDrivePurpose and the MechanicalDriveRequest it was scored against.
        self.purpose_ref = purpose_ref
        self.request_ref = request_ref
        self.unit_ref = unit_ref
        self.design_ref = design_ref
        #: materials or other patch on the design the trend was taken at ({} = as built).
        self.base_patch_json = base_patch_json
        #: motor engine detail: card | field.
        self.detail = detail
        #: what was scored, in words.
        self.quantity = quantity
        self.base_value = base_value
        #: the share the number was moved by, each way.
        self.step = step
        self.base_result = base_result
        self.result_lower = result_lower
        self.result_higher = result_higher
        #: d ln(result) / d ln(number): +1 = one per cent more of the number gives one per cent more result.
        self.sensitivity = sensitivity
        #: raise | lower | none | peak-here | unknown: which way to move the number for a better result.
        self.direction = direction
        #: ok | noisy (two step sizes disagree) | not-seen (this detail's model does not see the number) | refused
        #: | unknown.
        self.status = status
        self.why = why
        #: {other result: sensitivity}, e.g. magnet mass, no-load speed.
        self.others_json = others_json
        #: motor engine runs behind the row.
        self.runs = runs
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
