"""
@module motors.objects.motor_control.ControllerCompatibilityRun

Row class ControllerCompatibilityRun (task 2026-12-15: motor / controller / firmware / hardware registry;
motors/custom/control_compat.py).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ControllerCompatibilityRun(treeObject):
    """What it is: ONE COMPATIBILITY ASSESSMENT - equation match, board binding and validated performance reported
    SEPARATELY, with the overall status compatible (verified envelope) | derated (re-evaluated reduced envelope) |
    unverified | incompatible (reason). Never silently downgraded: each step down names why."""

    @treeObjectInit
    def __init__(self, name='', display_name='', model_ref='', algorithm_ref='', firmware_ref='', binding_ref='',
                 stage_ref='', workload_json='{}', equation_match_json='{}', binding_json='{}', timing_json='{}',
                 performance_json='{}', status='unverified', reasons_json='[]', evidence='simulated', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.model_ref = model_ref
        self.algorithm_ref = algorithm_ref
        self.firmware_ref = firmware_ref
        self.binding_ref = binding_ref
        self.stage_ref = stage_ref
        self.workload_json = workload_json  #: speed, load, angle tolerance judged for
        self.equation_match_json = equation_match_json
        self.binding_json = binding_json
        self.timing_json = timing_json  #: budget + per-level capabilities
        self.performance_json = performance_json  #: replayed / measured performance
        self.status = status
        self.reasons_json = reasons_json
        self.evidence = evidence
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
