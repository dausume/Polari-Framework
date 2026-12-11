"""
@module mech_screw.objects.screw.MechScrewPartRating

Row class MechScrewPartRating of the mech_screw module (arc msr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScrewPartRating(treeObject):
    """What it is: ONE RATING NUMBER FOR ONE EXACT PART (D-msr-2): a ball nut's C or C0, a polymer nut's PV limit,
    a screw's lead deviation or accuracy class, a measured backlash or friction. Only from that part's own datasheet
    or certificate [V], or our own measurement [D]; never a general table. With no row the check is 'unknown'."""

    @treeObjectInit
    def __init__(self, name: str = '', part_ref: str = '', key: str = '', value: float = 0.0, text_value: str = '', unit: str = '', condition: str = '', source: str = '', source_label: str = 'V', checked_on: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.part_ref = part_ref  #: MechScrewNut / MechScrewShaft name
        self.key = key  #: RATING_KEYS
        self.value = value
        self.text_value = text_value  #: class names
        self.unit = unit
        self.condition = condition  #: temperature, lubrication, speed
        self.source = source  #: datasheet URL / certificate id / test id
        self.source_label = source_label
        self.checked_on = checked_on
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
