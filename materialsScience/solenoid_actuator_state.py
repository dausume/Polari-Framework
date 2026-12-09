"""
@module materialsScience.solenoid_actuator_state

SolenoidActuatorSimState: the electrical and thermal state of one recorded step of the solenoid actuator transient
(engines/solenoid_actuator STATE_FIELDS less the motion ones). The motion of the same step is a MechMotionSimState
row on the SAME SimulationRun (same step and time), so the existing mech motion bindings and graphs apply unchanged;
simulations.simulation_series.build_series reads either class by run (simulation_run_ref), step and time.
Rows are named '<run>-solenoid-<step>' and are written by materialsScience.solenoid_study_rows (import of a finished
study), never seeded.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class SolenoidActuatorSimState(treeObject):
    """One recorded step: coil terminal and branch currents, voltage, flux linkage, inductance, the magnetic force on
    the plunger, coil resistance and power, winding / case / hot-spot temperatures, eddy-branch current and power."""

    simulation_definition_name = 'solenoid-actuator-transient'

    default_initial_field_values = {
        'current_A': 0.0, 'voltage_V': 0.0, 'magnetizing_current_A': 0.0, 'eddy_current_A': 0.0,
        'eddy_power_W': 0.0, 'flux_linkage_Wb': 0.0, 'inductance_H': 0.0, 'force_N': 0.0, 'coil_T_K': 0.0,
        'case_T_K': 0.0, 'hot_spot_T_K': 0.0, 'coil_R_ohm': 0.0, 'power_W': 0.0,
    }

    field_save_policy = {k: 'core' for k in default_initial_field_values}

    @treeObjectInit
    def __init__(self, name='', simulation_run_ref='', step=0, time=0.0, t_s=0.0, current_A=0.0, voltage_V=0.0,
                 magnetizing_current_A=0.0, eddy_current_A=0.0, eddy_power_W=0.0, flux_linkage_Wb=0.0,
                 inductance_H=0.0, force_N=0.0, coil_T_K=0.0, case_T_K=0.0, hot_spot_T_K=0.0, coil_R_ohm=0.0,
                 power_W=0.0, plunger_x_m=0.0, plunger_y_m=0.0, plunger_z_m=0.0, plunger_section_x_m=0.0,
                 plunger_display_json='{}', manager=None):
        self.name = name
        #: core SimulationRun name (what build_series / run_scope filter on)
        self.simulation_run_ref = simulation_run_ref
        self.step = step
        #: seconds (build_series' `times`); t_s is the same value under the series' name
        self.time = time
        self.t_s = t_s
        #: coil terminal current = magnetizing_current_A + eddy_current_A (A)
        self.current_A = current_A
        #: coil terminal voltage, the electrical drive (V)
        self.voltage_V = voltage_V
        self.magnetizing_current_A = magnetizing_current_A
        #: current drawn by the fitted iron eddy network, referred to the coil (A); 0 without one
        self.eddy_current_A = eddy_current_A
        self.eddy_power_W = eddy_power_W
        #: flux linkage (Wb-turn)
        self.flux_linkage_Wb = flux_linkage_Wb
        self.inductance_H = inductance_H
        #: magnetic force on the plunger along +q (N)
        self.force_N = force_N
        #: winding mean temperature (K)
        self.coil_T_K = coil_T_K
        #: case (frame) node temperature (K); equals ambient for an open core
        self.case_T_K = case_T_K
        #: winding hot spot from the winding's own profile (K)
        self.hot_spot_T_K = hot_spot_T_K
        self.coil_R_ohm = coil_R_ohm
        #: electrical power into the coil terminals (W)
        self.power_W = power_W
        #: the plunger's centre at this step in the study frame (m): z = z_rest_centre + q / 1000 (q in mm, the
        #: study's ONE mm -> m conversion, done at import); x = y = 0 (on the axis); section x = r_mid
        self.plunger_x_m = plunger_x_m
        self.plunger_y_m = plunger_y_m
        self.plunger_z_m = plunger_z_m
        self.plunger_section_x_m = plunger_section_x_m
        #: renderer payload of the plunger (as SolenoidStudyPart.display_json); the same on every step of a run
        self.plunger_display_json = plunger_display_json
