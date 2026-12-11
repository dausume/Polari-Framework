"""
@module plant_composites.objects.composite.PlantCompositeProcessLimit

Row class PlantCompositeProcessLimit of the plant_composites module (arc bpc).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PlantCompositeProcessLimit(treeObject):
    """What it is:
    ONE PROCESS LIMIT ON THE BINDERLESS HOT PRESS (D-bpc-4 / D-bpc-8): a key, a value, a unit, what it applies to and
    the ruling. These are PROCESS limits, never emission allowances (D-bpc-8). The press-run check reads them; a run
    that breaks a hard limit makes an unqualified product. `value` 0 with status 'open' means the number is not set
    yet (the check reports unknown, never passes it)."""

    @treeObjectInit
    def __init__(self, name: str = '', key: str = '', value: float = 0.0, high: float = 0.0, unit: str = '',
                 setpoint_family: str = 'any', hard: bool = False, status: str = 'proposed', ruling: str = '',
                 reason: str = '', source: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name  #: 'limit:<key>[:<family>]'
        self.key = key  #: see the seed: platen_setpoint_max_C, hard_abort_C, time_above_210C_max_min, ...
        self.value = value
        self.high = high  #: upper end of a setpoint band (0 = single value)
        self.unit = unit
        self.setpoint_family = setpoint_family  #: SETPOINT_FAMILIES
        self.hard = hard  #: True: breaking it disqualifies the product; False: a setpoint / warning
        self.status = status  #: LIMIT_STATUSES
        self.ruling = ruling
        self.reason = reason  #: why the limit exists (one line)
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
