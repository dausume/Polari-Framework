"""
@module motors.objects.motor_transient.MotorTransientRun

Row class MotorTransientRun of the motors module, one class per file. Arc mfv (mfv-12, Dustin 2026-12-15: animate
the motor in time steps, phases switching, until top speed and / or torque, the gearbox abstracted as an external
load on the rotor). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorTransientRun(treeObject):
    """ONE RUN OF A MOTOR IN TIME from standstill: phase currents, voltages and flux linkages, rotor angle and speed,
    torques, stepped until the speed settles (at the command, or torque-limited below it), stalls, or the time limit.
    The time series lives in a compressed .npz beside the field results (series_file, hashed); this row carries the
    run's inputs (load through the abstracted gearbox), what was reached, the energy balance and the gaps. A MODEL:
    status stays model-not-measured until a bench run is compared."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', controller='', model_ref='', reached='', top_speed_rps=0.0,
                 t_reach_s=-1.0, load_json='{}', summary_json='{}', series_file='', series_dir='', series_sha256='',
                 samples=0, energy_balance=0.0, gaps_json='[]', status='model-not-measured', notes='', manager=None):
        #: '<design>-spinup-<hash of load + command>'.
        self.name = name
        #: MotorDesignDefinition that ran.
        self.design_ref = design_ref
        #: 'srm-angle-switching' (asymmetric half bridge, angle-switched phases, speed PI); FOC belongs to PM designs.
        self.controller = controller
        self.model_ref = model_ref
        #: 'command-speed' | 'torque-limit' | 'stall' | 'time-limit'.
        self.reached = reached
        #: Motor speed when the run ended (rev/s).
        self.top_speed_rps = top_speed_rps
        #: Time the speed settled (s); -1 when it did not.
        self.t_reach_s = t_reach_s
        #: Load through the abstracted gearbox: gear_ratio, gear_eff, output torque / viscous drag / inertia,
        #: bearing friction.
        self.load_json = load_json
        #: Totals: speeds, revolutions, strokes, torques, peak current, firing order, energies.
        self.summary_json = summary_json
        #: The time series (.npz, compressed) and where it is.
        self.series_file = series_file
        self.series_dir = series_dir
        self.series_sha256 = series_sha256
        self.samples = samples
        #: (energy in - copper - load - drag - kinetic - field) / energy in: near 0 when the run conserves energy.
        self.energy_balance = energy_balance
        #: What the model leaves out (JSON list).
        self.gaps_json = gaps_json
        self.status = status
        self.notes = notes
