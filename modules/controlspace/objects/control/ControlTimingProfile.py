"""
@module controlspace.objects.control.ControlTimingProfile

Row class ControlTimingProfile of the controlspace module, one class per file (cs-13). Its fields are exactly
controlspace.custom.control_timing.FIELDS (the selftest holds them equal).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControlTimingProfile(treeObject):
    """What it is: THE TIMING OF ONE IMPLEMENTATION OF A CONTROL LOOP, as simplified numbers. A loop on a real
    microcontroller takes time to do what the control systems ask: to compute one period (less when the controller is
    compiled into the firmware, more when a loaded program is interpreted), to take a new program over its link, to run
    one out of its kept library, to go onto its compiled core and back. This row keeps those times for one specific
    build on one specific board, and, once it is bound, for one joint of one specific arm.

    Why: the detailed side profiles the real setup; the simplified simulation side then uses the same simple
    controllers, limited in timing the way the real arm is. Only seconds travel: no waveform and no register.

    Fields: `arm`, `joint` and `binding_name` say what it is a profile of (empty = not bound yet). `board` and
    `implementation_json` say which build (clock, tick, baud, capacities, the core design, the hash of its files).
    `timings_json` is the list: each entry an action (step | part | load | select | use-core | use-program |
    restart-hold | restart-drive | keep), for a step its design and form (compiled | interpreted), its seconds, and its basis.
    Seconds null means NOT MEASURED, never 0. `pose_set` names the arm sample set that limits the poses.
    `measured_on` says what was measured: a simulated chip is not the real one.

    Related concepts: ControlDesign (what is timed); ControlBinding (the loop on its board); ControlProgramPart (the
    actions that are timed).
    """

    @treeObjectInit
    def __init__(self, name: str = '', arm: str = '', joint: str = '', binding_name: str = '', board: str = '',
                 implementation_json: str = '{}', timings_json: str = '[]', pose_set: str = '', measured_on: str = '',
                 notes: str = '', is_prior: bool = False, provenance_id: str = '', manager=None):
        self.name = name
        self.arm = arm  # the specific arm (empty = not bound to one yet)
        self.joint = joint  # the joint of that arm
        self.binding_name = binding_name  # the ControlBinding it profiles
        self.board = board
        self.implementation_json = implementation_json  # the build's own facts
        self.timings_json = timings_json  # [{action, design, form, seconds (null = not measured), cycles, basis}]
        self.pose_set = pose_set  # the arm sample set that limits the poses
        self.measured_on = measured_on  # what the timings were measured on
        self.notes = notes
        self.is_prior = is_prior
        self.provenance_id = provenance_id
