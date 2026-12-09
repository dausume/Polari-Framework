"""
@module motors.objects.motor_card.MotorCapabilityCard
Row class MotorCapabilityCard of the motors module: one class per file (design §7). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorCapabilityCard(treeObject):
    """The standard card for ANY electric actuator (stepper, Lavet clock stepper, solenoid, ...) at ONE stated
    operating point (Dustin 2026-12-07: define motors by the joules of energy they produce; rotary per full rotation,
    linear per metre; account for the step time).

    Units are chosen so each is "per one":
      energy per actuation  J per step / stroke (the headline)
      energy per unit       J per rotation (rotary; = 2 pi x N m) or J per metre (linear; = N)
      sustained             J per second (W)
    Every value carries its basis in basis_json (cited | graph-read | measured | derived | simulated | estimate |
    knob | undetermined) and its source; -1 means undetermined and is listed in gaps_json. Written by the analysis
    motors-capability-card (cards are derived state: recomputed, never hand-edited)."""

    @treeObjectInit
    def __init__(self, name='', subject_class='', subject_ref='', motor_kind='', force_principle='', flux_path='',
                 output_motion='', output_quantity='', motion='rotary', actuation='',
                 operating_json='{}', energy_per_actuation_j=-1.0, actuation_size=-1.0, actuation_size_unit='',
                 energy_per_unit_j=-1.0, energy_per_unit_label='', step_time_s=-1.0, reset_time_s=-1.0,
                 step_power_w=-1.0, max_rate_motion_hz=-1.0, sustained_rate_hz=-1.0, sustained_limited_by='',
                 sustained_power_w=-1.0, efficiency=-1.0, holding_value=-1.0, holding_unit='', life_h=-1.0,
                 life_actuations=-1.0, basis_json='{}', gaps_json='[]', card_revision='', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        #: the row the card describes, by class and name (MotorCatalogEntry, MotorDesignDefinition, a solenoid
        #: design row, ...): cross-module references are names
        self.subject_class = subject_class
        self.subject_ref = subject_ref
        #: the subject's MotorKindDefinition and its axes, copied so cards group / sort by kind
        self.motor_kind = motor_kind
        self.force_principle = force_principle
        self.flux_path = flux_path
        self.output_motion = output_motion
        self.output_quantity = output_quantity
        #: 'rotary' | 'linear'
        self.motion = motion
        #: what one actuation is: 'full step', 'half-turn step', 'stroke'
        self.actuation = actuation
        #: the operating point: drive voltage / current, duty, ambient, load, microstepping (all stated)
        self.operating_json = operating_json
        #: J of mechanical work per actuation at this operating point
        self.energy_per_actuation_j = energy_per_actuation_j
        #: the size of one actuation: its angle (rad) or travel (m)
        self.actuation_size = actuation_size
        self.actuation_size_unit = actuation_size_unit
        #: J per rotation (rotary) or J per metre (linear, = mean force in N)
        self.energy_per_unit_j = energy_per_unit_j
        self.energy_per_unit_label = energy_per_unit_label
        #: time for one actuation to complete (s), and the reset / return time before the next one can start
        self.step_time_s = step_time_s
        self.reset_time_s = reset_time_s
        #: power during the actuation = energy_per_actuation / step_time (W)
        self.step_power_w = step_power_w
        #: the highest actuation rate the motion itself allows (Hz)
        self.max_rate_motion_hz = max_rate_motion_hz
        #: the rate it can keep up continuously, and which limit set it: 'motion' | 'thermal' | 'life' | 'rating'
        self.sustained_rate_hz = sustained_rate_hz
        self.sustained_limited_by = sustained_limited_by
        #: J per second it can keep delivering (W)
        self.sustained_power_w = sustained_power_w
        #: mechanical J out / electrical J in (0..1) at the sustained point
        self.efficiency = efficiency
        #: static holding torque (N m) or force (N): no work, reported apart from the energy
        self.holding_value = holding_value
        self.holding_unit = holding_unit
        #: continuous-operation life at the sustained rate (h) and in actuations
        self.life_h = life_h
        self.life_actuations = life_actuations
        #: {field: {'basis': ..., 'source': ...}} for every value above
        self.basis_json = basis_json
        #: undetermined fields, each with what would determine it
        self.gaps_json = gaps_json
        self.card_revision = card_revision
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
