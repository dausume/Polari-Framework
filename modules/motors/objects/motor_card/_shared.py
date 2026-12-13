"""
@module motors.objects.motor_card._shared
Shared vocabulary of the motor capability card (arc mcd, Dustin 2026-12-07): "standardize these as core metrics for
stepper motors when analyzing them". See MotorCapabilityCard for the metrics.
"""
CARD_REVISION = 'motor-card-v1'
MOTIONS = ('rotary', 'linear')
BASES = ('cited', 'graph-read', 'measured', 'derived', 'simulated', 'estimate', 'knob', 'undetermined')
#: every card field that must carry a basis entry in basis_json
CARD_FIELDS = ('energy_per_actuation_j', 'energy_per_unit_j', 'step_time_s', 'reset_time_s', 'step_power_w',
               'max_rate_motion_hz', 'sustained_rate_hz', 'sustained_power_w', 'efficiency', 'holding_value',
               'life_h')

# ---- motor kinds (Dustin 2026-12-07: "categorizing the motors by the different kinds of motors they are in terms of
# how they produce their base mechanical drive and in what format ... axial flux ... radial torque or a linear force")
#: the axes a kind is placed on; each value is a closed vocabulary
KIND_AXES = {
    # HOW the force arises
    'force_principle': ('reluctance', 'permanent-magnet', 'hybrid-pm-reluctance', 'lorentz', 'induction',
                        'piezoelectric', 'electrostatic', 'magnetostrictive'),
    # the direction the magnetic flux crosses the working gap (not the output direction)
    'flux_path': ('radial', 'axial', 'transverse', 'claw-pole', 'none'),
    # what comes out
    'output_motion': ('rotary-continuous', 'rotary-stepping', 'linear-stroke', 'linear-continuous'),
    'output_quantity': ('torque', 'force'),
    # how the drive switches the windings
    'commutation': ('stepped-open-loop', 'alternating-pulse', 'single-pulse', 'electronic', 'mechanical-brush',
                    'ac-line'),
    'moving_element': ('inner-rotor', 'outer-rotor', 'disk-rotor', 'plunger', 'coil', 'rod'),
}
#: card motion follows the output quantity: torque -> J per rotation, force -> J per metre
QUANTITY_MOTION = {'torque': 'rotary', 'force': 'linear'}


def _kind(name, display, phases, principle, flux, motion, quantity, commutation, moving, how, examples):
    return {'name': name, 'display_name': display, 'phases': phases, 'force_principle': principle,
            'flux_path': flux, 'output_motion': motion, 'output_quantity': quantity, 'commutation': commutation,
            'moving_element': moving, 'description': how, 'examples': examples, 'is_prior': True,
            'provenance_id': 'mcd-kinds'}


SEED_MOTOR_KINDS = [
    _kind('hybrid-stepper', 'Hybrid stepper', 2, 'hybrid-pm-reluctance', 'radial', 'rotary-stepping', 'torque',
          'stepped-open-loop', 'inner-rotor',
          'A magnetised rotor with toothed iron caps (50 teeth for 1.8 deg) aligns with energised toothed stator poles: '
          'reluctance and permanent-magnet torque together. Flux crosses the air gap radially.',
          'NEMA 8-34 catalogue steppers (Lin, Applied Motion, Anaheim, Oriental, Nanotec, Trinamic, LDO, MOONS\')'),
    _kind('can-stack-pm-stepper', 'Can-stack (claw-pole) PM stepper', 2, 'permanent-magnet', 'claw-pole',
          'rotary-stepping', 'torque', 'stepped-open-loop', 'inner-rotor',
          'A multipole magnet rotor inside two stamped claw-pole coil cups; flux turns from axial in the cup to radial '
          'at the claws. Coarse steps (7.5-18 deg), cheap.', 'tin-can steppers (Haydon Kerk can-stack, many OEMs)'),
    _kind('lavet-clock-stepper', 'Lavet single-phase stepper', 1, 'permanent-magnet', 'radial', 'rotary-stepping',
          'torque', 'alternating-pulse', 'inner-rotor',
          'One coil, a two-pole magnet rotor and asymmetric stator notches: each alternating pulse turns it half a turn '
          'toward the next detent. Flux crosses the gap radially.', 'quartz clock movements; M0 clock-lavet-m0 / m0b'),
    _kind('plunger-solenoid', 'Plunger solenoid', 1, 'reluctance', 'axial', 'linear-stroke', 'force',
          'single-pulse', 'plunger',
          'An iron plunger is pulled into the coil to shorten the magnetic gap (reluctance force). Axisymmetric; the '
          'working gap is crossed axially, and the force is along the axis.',
          'the cheap-spool solenoid viab-3spool(-brass); latch solenoids'),
    _kind('switched-reluctance', 'Switched reluctance motor', 3, 'reluctance', 'radial', 'rotary-continuous',
          'torque', 'electronic', 'inner-rotor',
          'A plain toothed iron rotor (no magnet) is pulled into alignment with the stator phase energised in turn.',
          'M1 reluctance-6s4p-m1'),
    _kind('pm-synchronous', 'PM synchronous / brushless DC', 3, 'permanent-magnet', 'radial', 'rotary-continuous',
          'torque', 'electronic', 'inner-rotor',
          'A magnet rotor follows a field rotated electronically by three phase windings.', 'M2 ferrite-pm-m2'),
    _kind('axial-flux-reluctance', 'Axial-flux reluctance (dual stator)', 3, 'reluctance', 'axial',
          'rotary-continuous', 'torque', 'electronic', 'disk-rotor',
          'A toothed iron disk between two stator disks; flux crosses the gaps axially (along the shaft) and the '
          'output is still torque about the shaft.', 'M3 dual-stator-axial-m3 (reluctance-disk variant first)'),
    _kind('axial-flux-pm', 'Axial-flux permanent magnet', 3, 'permanent-magnet', 'axial', 'rotary-continuous',
          'torque', 'electronic', 'disk-rotor',
          'A magnet disk between stator disks; axial flux, torque about the shaft.', 'M3 ferrite-PM-ring variant'),
    _kind('brushed-dc', 'Brushed DC motor', 1, 'lorentz', 'radial', 'rotary-continuous', 'torque',
          'mechanical-brush', 'inner-rotor',
          'Current in rotor windings in a magnet field (Lorentz force), switched by a brush commutator.',
          'the M2b drill motor class'),
    _kind('voice-coil', 'Voice-coil linear actuator', 1, 'lorentz', 'radial', 'linear-stroke', 'force',
          'electronic', 'coil',
          'A coil in a radial magnet field: force along the axis proportional to current, both directions.',
          'loudspeaker drivers, VCAs'),
    _kind('induction', 'Induction motor', 3, 'induction', 'radial', 'rotary-continuous', 'torque', 'ac-line',
          'inner-rotor', 'A rotating stator field induces rotor currents that drag the rotor along (slip).',
          'squirrel-cage AC motors'),
    _kind('magnetostrictive-actuator', 'Magnetostrictive actuator', 1, 'magnetostrictive', 'axial', 'linear-stroke',
          'force', 'electronic', 'rod',
          'A giant-magnetostrictive rod inside a coil lengthens when magnetised: micrometre strokes, very high '
          'force (arc mcl).', 'Terfenol-D / Galfenol drivers'),
]
#: MotorDesignDefinition.topology -> kind (the design rows are not edited; this is the lookup)
TOPOLOGY_KIND = {'lavet-clock-stepper': 'lavet-clock-stepper', 'radial-reluctance': 'switched-reluctance',
                 'axial-dual-stator': 'axial-flux-reluctance', 'two-phase-pm-stepper': 'hybrid-stepper',
                 'axial-dual-rotor-coreless': 'axial-flux-pm',
                 'two-phase-hybrid-stepper': 'hybrid-stepper'}
