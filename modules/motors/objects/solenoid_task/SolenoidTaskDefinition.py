"""
@module motors.objects.solenoid_task.SolenoidTaskDefinition
Row class SolenoidTaskDefinition of the motors module: one class per file. The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class SolenoidTaskDefinition(treeObject):
    """What a solenoid must DO, so a parameter search can optimise a solenoid to it (arc srf, Dustin 2026-12-20: "We
    will want to search a parameter space when optimizing a solenoid to a particular task").

    The task is the requirement, never the design: stroke, the external load over the stroke (the condition corners
    span load_low_n..load_high_n), the least force the return spring must still give at rest, the drive budget (pulse
    ceiling, actuation period, supply and its sag, current limit), the life target, the ambient range, the envelope and
    the winding temperature limit. A value nobody has stated is -1 (no gate), never a guess; each value's basis is in
    basis_json (estimate / knob / cited / derived, with based_on for an estimate). The search campaigns
    (exp:sol-task-*) read the live row through the adapter's resolve_fixed, so editing the row re-versions every
    result."""

    @treeObjectInit
    def __init__(self, name='', display_name='', application='', stroke_mm=-1.0, load_low_n=0.0, load_high_n=0.0,
                 return_force_min_n=-1.0, actuation_period_s=-1.0, pulse_max_ms=-1.0, supply_v=-1.0,
                 supply_sag_frac=0.0, supply_i_max_a=-1.0, life_actuations=-1.0, ambient_low_c=25.0,
                 ambient_high_c=25.0, envelope_r_mm=-1.0, envelope_len_mm=-1.0, orientation='',
                 insulation_limit_c=-1.0, family_ref='', reference_design_json='{}', objectives_json='[]',
                 basis_json='{}', search_bounds_json='{}', cell_ref='', driver_ref='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.application = application
        self.stroke_mm = stroke_mm
        #: external load opposing the pull, N; the condition corners take both ends
        self.load_low_n = load_low_n
        self.load_high_n = load_high_n
        #: the least spring force at rest that still returns the plunger (and what it drives), N
        self.return_force_min_n = return_force_min_n
        self.actuation_period_s = actuation_period_s
        #: the longest pulse the drive may give per actuation, ms
        self.pulse_max_ms = pulse_max_ms
        self.supply_v = supply_v
        #: the low-supply corner is supply_v * (1 - supply_sag_frac)
        self.supply_sag_frac = supply_sag_frac
        self.supply_i_max_a = supply_i_max_a
        self.life_actuations = life_actuations
        self.ambient_low_c = ambient_low_c
        self.ambient_high_c = ambient_high_c
        self.envelope_r_mm = envelope_r_mm
        self.envelope_len_mm = envelope_len_mm
        #: horizontal | plunger-up | plunger-down (gravity on the plunger)
        self.orientation = orientation
        self.insulation_limit_c = insulation_limit_c
        #: MotorFamilyDefinition whose cited limits gate the former and potting ('' = none chosen yet)
        self.family_ref = family_ref
        #: the starting design the geometry block searches around: {geometry base, recipes per part, spring}
        self.reference_design_json = reference_design_json
        #: what the search maximises / minimises, in order
        self.objectives_json = objectives_json
        self.basis_json = basis_json
        #: the geometry block's ranges, {param: [low, high, basis]} for continuous parameters and
        #: {param: {"levels": [...], "basis": ...}} for discrete ones; '{}' = the default latch-pilot ranges. Lets a task
        #: search coil length and wire diameter, and a small task search small (arc srf step 2, Dustin 2026-12-21)
        self.search_bounds_json = search_bounds_json
        #: the ClockCellDefinition the supply comes from and the ClockDriverCircuitDefinition between it and the coil
        #: ('' = the supply_v knob drives the coil directly, as before arc cjg)
        self.cell_ref = cell_ref
        self.driver_ref = driver_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
