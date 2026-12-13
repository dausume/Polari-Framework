"""
@module motors.objects.motor.MotorVerificationRun

Row class MotorVerificationRun of the motors module — one class per file (design §7), split
from motor_basis.py (sap-2c). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit

class MotorVerificationRun(treeObject):
    """One verification run — sim or MEASURED (never seeded; runs
    are observed state). For M0 the comparison target is time
    progression itself."""

    @treeObjectInit
    def __init__(self, name='', design_ref='',
                 kind='sim-quasi-static', steps_commanded=0,
                 steps_taken=0, duration_s=0.0,
                 clock_error_s=0.0, notes='', input_revision='', model_revision='',
                 inputs_json='{}', result_json='{}', result_revision='', manager=None):
        self.name = name
        self.design_ref = design_ref
        #: 'sim-quasi-static' | 'sim-electrical-averaged' | 'sim-electrical-pwm' | 'sim-operating-envelope' | 'planned'
        #: (a test still to run, arc axf: procedure + prediction in inputs_json) | 'measured' — only 'measured' rows
        #: count toward made-and-measured.
        self.kind = kind
        self.steps_commanded = steps_commanded
        self.steps_taken = steps_taken
        self.duration_s = duration_s
        #: Accumulated error vs the expected rotation-from-time
        #: (missed steps / rate) — THE clock metric.
        self.clock_error_s = clock_error_s
        self.notes = notes
        self.input_revision = input_revision
        self.model_revision = model_revision
        self.inputs_json = inputs_json
        self.result_json = result_json
        self.result_revision = result_revision
