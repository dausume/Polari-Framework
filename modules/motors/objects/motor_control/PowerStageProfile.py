"""
@module motors.objects.motor_control.PowerStageProfile

Row class PowerStageProfile (task 2026-12-15: motor / controller / firmware / hardware registry;
motors/custom/control_compat.py).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class PowerStageProfile(treeObject):
    """What it is: ONE POWER STAGE - topology, voltage states per phase, ratings, current-sense placement, gate-
    driver delay and dead time, and an INDEPENDENT fault-to-gates-off path with its deadline."""

    @treeObjectInit
    def __init__(self, name='', display_name='', topology='', phases=0, voltage_states_json='[]', bus_v_max=0.0,
                 i_max_a=0.0, current_sense='', gate_delay_s=0.0, dead_time_s=0.0, fault_trip_s=0.0, source='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.topology = topology  #: 3-half-bridge | asymmetric-half-bridge | dual-h-bridge | low-side-switch
        self.phases = phases
        self.voltage_states_json = voltage_states_json  #: per-phase states: +V, 0, -V
        self.bus_v_max = bus_v_max
        self.i_max_a = i_max_a
        self.current_sense = current_sense  #: low-side | inline | none
        self.gate_delay_s = gate_delay_s  #: gate driver propagation
        self.dead_time_s = dead_time_s
        self.fault_trip_s = fault_trip_s  #: hardware trip to gates off (0 = none)
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
