"""
@module material_origami.objects.origami.OrigamiFoldCapability

Row class OrigamiFoldCapability of the material_origami module (arc mor).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiFoldCapability(treeObject):
    """What it is: ONE NUMBER ABOUT FOLDING ONE MATERIAL, the shape ManufacturingLimit uses: a key, a value with a
    low / high range, a unit, the material + temper + thickness it holds for, and its source. Keys:
      min_radius_t      minimum inside bend radius in multiples of t (90 deg cold bend); low..high is the handbook
                        range, the check uses HIGH (the table says the small end is "with extreme caution")
      flow_stress_MPa   sigma_f for the fold-torque model (midpoint of yield and UTS) [I]
      slots_allowed     1 / 0: may the line be slotted or lanced in this temper (0 where the radius forbids it); thickness_mm: up to there, 0 = any; no row = unknown
    `thickness_mm` 0 means "any thickness"."""

    @treeObjectInit
    def __init__(self, name: str = '', material_key: str = '', material_ref: str = '', temper: str = '',
                 thickness_mm: float = 0.0, line_pattern_ref: str = '', key: str = '', value: float = 0.0,
                 low: float = 0.0, high: float = 0.0, unit: str = '', source_label: str = 'V', source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.material_key = material_key        #: 'al-6061', 'steel-dc01', 'cu-c110', ... (alloy family)
        self.material_ref = material_ref        #: core material row, when one exists ('' = not linked yet)
        self.temper = temper                    #: 'O', 'T4', 'T6', 'H32', 'annealed', 'soft', 'H02'
        self.thickness_mm = thickness_mm
        self.line_pattern_ref = line_pattern_ref  #: '' = any pattern
        self.key = key
        self.value = value
        self.low = low
        self.high = high
        self.unit = unit
        self.source_label = source_label
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
