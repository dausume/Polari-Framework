"""
@module mech_protection.objects.protection.MechFaultGuard

Row class MechFaultGuard of the mech_protection module (arc mpr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFaultGuard(treeObject):
    """What it is:
    ONE PROTECTION DEVICE FITTED TO A MACHINE: its kind, the load path and member it protects, its trip band (from
    tests or a sizing analysis, with the source), the normal maximum and margin it must never trip at, the energy and
    stroke of the fault, how a trip stops the machine, and its state. A guard on a different quantity than its path
    (motor current on a screw-axis force path) states `path_factor` (path quantity per guard unit). 0 / '' = not
    stated, never a default."""

    @treeObjectInit
    def __init__(self, name: str = '', machine: str = '', kind_ref: str = '', load_path: str = '', fault: str = '',
                 unit: str = '', trip_low: float = 0.0, trip_high: float = 0.0, trip_source: str = '',
                 path_factor: float = 0.0, normal_max: float = 0.0, margin: float = 0.0,
                 protected_member: str = '', protected_capacity: float = 0.0, event_energy_J: float = 0.0,
                 stroke_mm: float = 0.0, detection: str = 'none', coded_resistance_ohm: float = 0.0,
                 in_enable_loop: bool = False, detection_note: str = '', unit_ref: str = '',
                 sizing_json: str = '{}', state: str = 'unknown', inspected_on: str = '', is_prior: bool = False,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'guard:<machine>:<kebab>'
        self.machine = machine  #: the machine / assembly (free text or an assembly row name)
        self.kind_ref = kind_ref  #: MechFaultGuardKind
        self.load_path = load_path  #: the protected chain, e.g. 'press:platen-force'; guards on one path coordinate
        self.fault = fault  #: what goes wrong (over-closure, jam, crash into end of travel, stall ...)
        self.unit = unit  #: unit of trip / normal values: N, N*m, MPa, A, C, mm, s
        self.trip_low = trip_low  #: trip band
        self.trip_high = trip_high
        self.trip_source = trip_source  #: the test or sizing analysis it came from
        self.path_factor = path_factor  #: path-quantity per guard unit (0 = same unit as the path)
        self.normal_max = normal_max  #: highest value in normal running (guard unit)
        self.margin = margin  #: trip_low >= margin x normal_max (stated, >= 1)
        self.protected_member = protected_member
        self.protected_capacity = protected_capacity  #: in the PATH's unit
        self.event_energy_J = event_energy_J  #: sacrificial energy absorbers (crush fuse) only
        self.stroke_mm = stroke_mm
        self.detection = detection  #: DETECTIONS
        self.coded_resistance_ohm = coded_resistance_ohm  #: break-wire value the enable loop expects
        self.in_enable_loop = in_enable_loop  #: the detection opens the HARDWARE enable / e-stop loop
        self.detection_note = detection_note  #: how a geometry lock / motion check stops the machine
        self.unit_ref = unit_ref  #: OrigamiUnit of a folded crush fuse (material_origami)
        self.sizing_json = sizing_json  #: kind-specific sizing inputs (shear pin: material, d, planes, radius)
        self.state = state  #: GUARD_STATES
        self.inspected_on = inspected_on
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
