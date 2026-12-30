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
    # planar-normal: a flat linear machine, flux crosses the gap normal to the moving plate (srf-mft)
    'flux_path': ('radial', 'axial', 'transverse', 'claw-pole', 'planar-normal', 'none'),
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
    _kind('lavet-clock-stepper', 'Lavet single-phase PM stepper', 1, 'permanent-magnet', 'radial', 'rotary-stepping',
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
    # srf-mft (Dustin 2026-12-21): the categories each principle still lacked; no design rows yet
    _kind('synchronous-reluctance', 'Synchronous reluctance (SynRM)', 3, 'reluctance', 'radial', 'rotary-continuous',
          'torque', 'electronic', 'inner-rotor',
          'A rotor of iron with flux barriers (no magnet, no cage) has a low- and a high-reluctance axis and follows a '
          'sinusoidal rotating field from a distributed 3-phase stator.', 'no design yet'),
    _kind('variable-reluctance-stepper', 'Variable-reluctance stepper', 3, 'reluctance', 'radial', 'rotary-stepping',
          'torque', 'stepped-open-loop', 'inner-rotor',
          'A toothed soft-iron rotor steps to align with each energised stator phase in turn; the open-loop stepping '
          'cousin of the SRM.', 'no design yet'),
    _kind('pm-assisted-synrm', 'PM-assisted synchronous reluctance (PMa-SynRM)', 3, 'hybrid-pm-reluctance', 'radial',
          'rotary-continuous', 'torque', 'electronic', 'inner-rotor',
          'A SynRM rotor with magnets, often ferrite, placed in the flux barriers: reluctance torque plus magnet '
          'torque.', 'no design yet'),
    _kind('flux-switching-pm', 'Flux-switching PM', 3, 'hybrid-pm-reluctance', 'radial', 'rotary-continuous',
          'torque', 'electronic', 'inner-rotor',
          'Magnets and windings both in the stator; a plain toothed iron rotor switches the magnet flux between '
          'coils.', 'no design yet'),
    _kind('doubly-salient-pm', 'Doubly-salient PM (DSPM)', 3, 'hybrid-pm-reluctance', 'radial', 'rotary-continuous',
          'torque', 'electronic', 'inner-rotor',
          'An SRM-like doubly-salient machine with magnets in the stator yoke: the salient rotor switches the magnet '
          'flux linking each phase, so torque is i d(psi_pm)/d(theta) with a bipolar drive (US5304882).',
          'dspm-6s4r-* (srx-2, model)'),
    _kind('polarised-latching-solenoid', 'Polarised (magnet-latching) solenoid', 1, 'hybrid-pm-reluctance', 'axial',
          'linear-stroke', 'force', 'alternating-pulse', 'plunger',
          'A plunger solenoid with a permanent magnet that holds the plunger at the end of stroke without current; '
          'a reverse pulse releases it.', 'no design yet'),
    _kind('transverse-flux-pm', 'Transverse-flux PM', 3, 'permanent-magnet', 'transverse', 'rotary-continuous',
          'torque', 'electronic', 'inner-rotor',
          'Flux loops in planes that contain the direction of motion, around a ring coil per phase; high torque per '
          'volume at low speed.', 'no design yet'),
    _kind('axial-flux-induction', 'Axial-flux induction', 3, 'induction', 'axial', 'rotary-continuous', 'torque',
          'ac-line', 'disk-rotor',
          'A conducting disk rotor beside a stator disk; the rotating field induces disk currents (slip).',
          'no design yet'),
    # srf-mbs: the axial / linear splits the open and expired-patent bases cover (motor_base_sources_data)
    _kind('axial-flux-synrm', 'Axial-flux synchronous reluctance', 3, 'reluctance', 'axial', 'rotary-continuous',
          'torque', 'electronic', 'disk-rotor',
          'A flux-barrier (or axially laminated) disk rotor beside a distributed-winding stator disk.', 'no design yet'),
    _kind('linear-switched-reluctance', 'Linear switched reluctance', 3, 'reluctance', 'radial', 'linear-continuous',
          'force', 'electronic', 'rod',
          'The SRM unrolled: a toothed iron mover pulled phase by phase along a toothed track. Tubular forms cross the '
          'gap radially; flat forms carry the split on their source rows.', 'no design yet'),
    _kind('axial-flux-pma-synrm', 'Axial-flux PM-assisted synchronous reluctance', 3, 'hybrid-pm-reluctance', 'axial',
          'rotary-continuous', 'torque', 'electronic', 'disk-rotor',
          'A flux-barrier disk rotor with magnets in the barriers, beside a stator disk.', 'no design yet'),
    _kind('moving-magnet-linear', 'Moving-magnet linear motor', 3, 'permanent-magnet', 'radial', 'linear-continuous',
          'force', 'electronic', 'rod',
          'A magnet rod or magnet stack moves inside phase coils (tubular): the PM synchronous motor unrolled.',
          'no design yet'),
    _kind('disc-brushed-dc', 'Disc (printed / pancake) brushed DC', 1, 'lorentz', 'axial', 'rotary-continuous',
          'torque', 'mechanical-brush', 'disk-rotor',
          'A flat ironless armature disk between axial field magnets, commutated by brushes.', 'no design yet'),
    _kind('homopolar', 'Homopolar (Faraday disc)', 1, 'lorentz', 'axial', 'rotary-continuous', 'torque',
          'mechanical-brush', 'disk-rotor',
          'Radial current in a conducting disk inside an axial field: steady torque, no commutation, very low voltage.',
          'no design yet'),
    _kind('linear-induction', 'Linear induction motor', 3, 'induction', 'planar-normal', 'linear-continuous', 'force',
          'ac-line', 'rod',
          'The induction motor unrolled: a travelling field induces currents in a conducting plate or tube.',
          'no design yet'),
]
# ---- force principles: the top level of the motor categories (arc srf, Dustin 2026-12-21: "PM vs SRM vs PMa-SynRM vs
# ... and then axial vs radial as categories inside those"). One row per KIND_AXES['force_principle'] value; kinds sit
# under their principle and split by flux_path. The fields record the FOUNDATIONAL design difference (Dustin
# 2026-12-20: "we should account for the foundational design difference"): which parts exist, which physics models
# them, how they are driven, how they behave unpowered, and how their key material is made.
PRINCIPLE_PRIORITIES = ('now', 'later', 'reference')


def _principle(name, display, short, magnet, parts, physics, drive, unpowered, make_route, priority, why, how):
    return {'name': name, 'display_name': display, 'short_names': short, 'magnet_needed': magnet, 'parts': parts,
            'physics_model': physics, 'drive': drive, 'unpowered_behaviour': unpowered, 'make_route': make_route,
            'priority': priority, 'priority_reason': why, 'description': how, 'is_prior': True,
            'provenance_id': 'srf-mft'}


SEED_MOTOR_PRINCIPLES = [
    _principle('reluctance', 'Reluctance (no magnet)', 'SRM, SynRM, VR stepper, plunger solenoid', 'none',
               'Soft-iron stator and soft-iron moving part (toothed rotor, flux-barrier rotor or plunger); windings '
               'on the stator only.',
               'Saturating soft iron: force from the change of inductance with position (co-energy).',
               'Phases pulsed in turn by an asymmetric half-bridge (SRM, VR stepper); a 3-phase inverter for SynRM; one '
               'pulse for a solenoid.',
               'No holding force, no back-EMF braking, free to turn when off. A return spring or a second phase sets '
               'the rest position.',
               'Electrical steel sheet, iron powder or cast iron-filled composite: the simplest magnetic materials to '
               'make or source.',
               'now', 'Dustin 2026-12-20: the solenoids and the SRMs, axial and radial, are the priority.',
               'The moving iron is pulled to the position of least magnetic resistance (reluctance). The solenoid is '
               'this principle in a straight line; the SRM is it in rotation.'),
    _principle('permanent-magnet', 'Permanent magnet', 'PMSM, BLDC, AFPM, Lavet stepper, can-stack stepper',
               'rotor (or mover) magnet',
               'A hard-magnet part (sintered or bonded ferrite, or rare earth) plus a magnetising fixture to make it; '
               'soft-iron or coreless stator.',
               'A magnet model with a demagnetisation check at the hot temperature, plus the soft-iron path.',
               '3-phase inverter (sinusoidal / FOC, or six-step for BLDC); alternating single pulses for a Lavet.',
               'Detent (cogging) and holding torque when off; braking when the windings are shorted.',
               'Hard ferrite needs fine oxide powder, a kiln near 1200 C and a magnetiser. Bonded ferrite is weak: '
               '11 % of NdFeB torque against 35 % sintered (axf-4, simulated).',
               'later', 'Dustin 2026-12-20: useful long term, abundant elements but harder materials to make; explore '
               'with the magnet make route shown next to the result.',
               'A magnet rotor follows a field the windings switch around it.'),
    _principle('hybrid-pm-reluctance', 'PM-assisted reluctance (hybrid)',
               'PMa-SynRM, hybrid stepper, flux-switching PM, polarised latching solenoid', 'small or weak magnet',
               'A reluctance iron part with magnets inserted or added (ferrite in flux barriers, an axial magnet '
               'between toothed caps).',
               'Both: saturating iron and a magnet model with demagnetisation check.',
               '3-phase inverter (PMa-SynRM); stepped open loop (hybrid stepper).',
               'Some detent and holding from the magnet.',
               'Mostly soft iron; the magnet can be weak ferrite because the reluctance torque carries much of the load.',
               'later', 'The rare-earth-free route that uses ferrite best; after the pure reluctance machines.',
               'Reluctance torque and magnet torque in the same machine.'),
    _principle('lorentz', 'Lorentz (current in a magnet field)', 'brushed DC, voice coil, coreless disk motor',
               'field magnet',
               'A field magnet and a moving coil (or rotor windings with a brush commutator).',
               'Force = current x flux density x length; the magnet sets the field.',
               'DC through brushes, or a linear amplifier for a voice coil.',
               'No holding force; braking when shorted.',
               'Needs a field magnet like the PM family.',
               'reference', 'Catalogue comparison only for now.',
               'Force on a current-carrying conductor in a magnetic field.'),
    _principle('induction', 'Induction', 'induction motor (radial, axial, linear)', 'none',
               'Wound stator and a conducting rotor cage (aluminium or copper) on a soft-iron core.',
               'Induced rotor currents with slip; eddy-current field model.',
               'AC line or a variable-frequency inverter.',
               'No holding force; free to turn when off.',
               'Cast aluminium or copper cage plus laminated steel.',
               'reference', 'Magnet-free like the SRM but needs a cast cage; reference for now.',
               'A rotating stator field induces rotor currents that drag the rotor along.'),
    _principle('piezoelectric', 'Piezoelectric', 'piezo stack, ultrasonic motor', 'none',
               'A poled ceramic or crystal element.', 'Strain from the electric field.', 'High-voltage drive.',
               'Holds by friction (ultrasonic motors).', 'Poled ceramics (PZT contains lead).', 'reference',
               'Kind listed for completeness.', 'The material changes shape in an electric field.'),
    _principle('electrostatic', 'Electrostatic', 'comb drive, electret motor', 'none',
               'Charged electrodes across a small gap.', 'Force from the electric field energy.',
               'High-voltage drive.', 'No holding force.', 'Conductive plates and an insulating film.', 'reference',
               'Kind listed for completeness.', 'Opposite charges attract across a gap.'),
    _principle('magnetostrictive', 'Magnetostrictive', 'Terfenol-D / Galfenol actuator', 'bias magnet (often)',
               'A magnetostrictive rod inside a coil, usually with a bias magnet.', 'Strain from the magnetic field.',
               'Current drive.', 'No holding force.', 'Terfenol-D uses rare earths; Galfenol is Fe-Ga.', 'reference',
               'Kind listed for completeness.', 'The rod lengthens when magnetised.'),
]
