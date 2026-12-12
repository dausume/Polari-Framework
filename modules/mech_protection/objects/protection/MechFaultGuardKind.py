"""
@module mech_protection.objects.protection.MechFaultGuardKind

Row class MechFaultGuardKind of the mech_protection module (arc mpr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechFaultGuardKind(treeObject):
    """What it is:
    ONE KIND OF MACHINE FAULT PROTECTION (shear pin, crush fuse, ball-detent torque limiter, slip clutch, relief valve,
    fuse, breaker, current limit, limit switch, hard stop, watchdog ...): what it trips on, how it resets, whether it
    stops the energy by itself, which detections it accepts, the sizing analysis for it, and the firmware technique
    it leans on (firmwarefaults Technique rows) when the detection is in firmware. Functional descriptions only: trip
    values belong to the guard instance and its tests."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', trips_on: str = '', reset: str = 'replace',
                 stops_energy: bool = False, detections_json: str = '[]', description: str = '',
                 sizing_analysis: str = '', firmware_techniques_json: str = '[]', limits_note: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'guard-kind:<kebab>'
        self.display_name = display_name
        self.trips_on = trips_on  #: TRIPS_ON
        self.reset = reset  #: RESETS
        self.stops_energy = stops_energy  #: the device itself cuts the energy (fuse, breaker, switch in the loop)
        self.detections_json = detections_json  #: DETECTIONS this kind may use
        self.description = description
        self.sizing_analysis = sizing_analysis  #: AnalysisDefinition that sizes it ('' = trip band from tests only)
        self.firmware_techniques_json = firmware_techniques_json  #: firmwarefaults Technique names
        self.limits_note = limits_note  #: what the kind does NOT protect against
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
