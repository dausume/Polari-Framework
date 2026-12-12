"""
@module material_origami.objects.origami.OrigamiCrushFuse

Row class OrigamiCrushFuse of the material_origami module (arc mor-2).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiCrushFuse(treeObject):
    """What it is:
    ONE ONE-TIME CRUSH FUSE (Dustin 2026-12-11): a folded unit that never crushes in normal running and collapses on
    a fault (press over-closure, axis over-travel, missed blow), capping the force the machine sees at its plateau.
    It must say how a crushed fuse stops the machine: a coded break-wire in the hardware enable loop and / or a
    geometry lock. Plateau values come from crush tests (none held for folded wood yet). 0 / '' = not stated."""

    @treeObjectInit
    def __init__(self, name: str = '', assembly_ref: str = '', unit_ref: str = '', fault: str = '',
                 plateau_force_low_N: float = 0.0, plateau_force_high_N: float = 0.0, plateau_source: str = '',
                 stroke_mm: float = 0.0, event_energy_J: float = 0.0, normal_max_force_N: float = 0.0,
                 margin: float = 0.0, protected_capacity_N: float = 0.0, protected_member: str = '',
                 detection: str = 'none', coded_resistance_ohm: float = 0.0, in_enable_loop: bool = False,
                 geometry_lock_note: str = '', state: str = 'unknown', inspected_on: str = '',
                 is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'fuse:<kebab>'
        self.assembly_ref = assembly_ref
        self.unit_ref = unit_ref  #: OrigamiUnit name (role crush-fuse)
        self.fault = fault  #: the fault it guards (press over-closure, over-travel, ...)
        self.plateau_force_low_N = plateau_force_low_N  #: crush plateau band from tests
        self.plateau_force_high_N = plateau_force_high_N
        self.plateau_source = plateau_source
        self.stroke_mm = stroke_mm  #: usable crush stroke (before densification)
        self.event_energy_J = event_energy_J  #: energy of the fault event it must absorb
        self.normal_max_force_N = normal_max_force_N  #: highest force it sees in normal running
        self.margin = margin  #: plateau_low must be >= margin x normal_max (stated, >= 1)
        self.protected_capacity_N = protected_capacity_N  #: weakest member on the protected load path
        self.protected_member = protected_member
        self.detection = detection  #: DETECTIONS
        self.coded_resistance_ohm = coded_resistance_ohm  #: break-wire value the enable loop expects (no jumpering)
        self.in_enable_loop = in_enable_loop  #: wired in series in the HARDWARE enable / e-stop loop
        self.geometry_lock_note = geometry_lock_note  #: how a short fuse stops the machine reaching its position
        self.state = state  #: FUSE_STATES
        self.inspected_on = inspected_on
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
