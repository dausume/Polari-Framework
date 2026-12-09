"""
@module mech.objects.mech_motor_mount.MechMotorMountStandard
Row class MechMotorMountStandard of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechMotorMountStandard(treeObject):
    """One CASING / MOUNT standard for electric motors (Dustin 2026-12-08: "NEMA series is a standardized electric
    motor bracketing format and not a motor itself ... categorize electric motors by their bracketing/casing").

    Three layers, kept apart:
      mount standard  this row: how the casing bolts to a machine (NEMA ICS 16 face frames, NEMA MG 1, IEC 60072,
                      or a de facto hobby format), whatever kind of motor is inside
      frame size      a variant of the MechPartFamily named by family_ref (the face geometry only: flange, pilot,
                      bolt pattern, default shaft; no body length)
      motor           motors.MotorCatalogEntry, pointing back by mount_standard + mount_frame; its KIND (hybrid
                      stepper, servo, BLDC, DC ...) is a separate axis (motor_kind)
    coverage says honestly how much of the standard is held: 'populated' | 'partial' | 'listed, no dims'."""

    @treeObjectInit
    def __init__(self, name='', display_name='', standard_body='', standard_ref='', mount_form='', size_naming='',
                 typical_motor_kinds_json='[]', family_ref='', frames_json='[]', coverage='listed, no dims',
                 sources_json='[]', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: 'NEMA' | 'IEC' | 'de facto' (no standards body: a trade convention)
        self.standard_body = standard_body
        self.standard_ref = standard_ref
        #: how the casing mounts, in words (face flange, foot, clamp, screw circle ...)
        self.mount_form = mount_form
        #: how a size is named in this standard
        self.size_naming = size_naming
        self.typical_motor_kinds_json = typical_motor_kinds_json
        #: the MechPartFamily holding this standard's frame geometry ('' = none yet)
        self.family_ref = family_ref
        #: the frame sizes held (family size keys)
        self.frames_json = frames_json
        self.coverage = coverage
        self.sources_json = sources_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
