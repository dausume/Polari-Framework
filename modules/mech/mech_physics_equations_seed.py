"""
@module mech.mech_physics_equations_seed

arc mpm (mech part math models), Dustin 2026-12-08: "we should be trying to derive ways to convert them into adjustable
math models for the simpler manufacturable parts so that they can be reused in multiple contexts as math definitions."
The same ruling as mag-20 (motors.physics_equations_seed): the closed-form physics is CONFIGURATION, not code.

Two kinds of row:
  EquationDefinition       one formula: LaTeX + what each symbol means (unit), evaluated by the existing no-code
                           executor (polariNoCode.equation_executor, sympy). Named eq-mech-*.
  PartArchetypeDefinition  one manufacturable part's math model: its parameter set (the knobs) + the equations it
                           obeys, by reference, at a level (component / part / assembly). The mech families already
                           point at at-leadscrew / at-belt / at-pulley / at-linear-rail through archetype_ref; those
                           rows did not exist until this file.

The same rows serve every context: the drivetrain check (mgt-2), the network state space (mns-0), the time-domain
simulation (mns-3), and anything later (the clock, shelving drawers, a router gantry).

Conventions (the executor's parser): explicit \\cdot between factors; constants are BOUND symbols (pi is bound by
mech_eq, never left as \\pi to sympy, which keeps it symbolic and returns no number); a subscripted symbol binds by
its LaTeX name ('T_{h}').

What stays in code (policy, as mag-20 drew the line): which formula applies to which drive, refusals and gaps, the
friction / damping KNOBS' values, units, row plumbing, and the time integration.

@consumers mech.custom.mech_drivetrain, mech.custom.mech_network, mech.custom.mech_network_sim, mech_motion_seed
"""
import json
import math

PROV = 'mpm-0'

SEED_MECH_PHYSICS_EQUATIONS = [
    # ---- thread / screw (at-leadscrew, at-ball-screw) ------------------------------------------------------------
    {'name': 'eq-mech-trapezoidal-mean-diameter',
     'description': 'Pitch (mean) diameter of a trapezoidal thread, ISO 2904: d2 = d - P/2.',
     'latex': r'd - \frac{P}{2}', 'symbols': {'d': 'nominal diameter, mm', 'P': 'pitch, mm'},
     'returns': 'd2, mm', 'basis': 'cited: ISO 2904 basic profile (d2 = d - 0.5 P)'},
    {'name': 'eq-mech-trapezoidal-root-diameter',
     'description': 'Minor (root) diameter of a trapezoidal screw, ISO 2904: d3 = d - (P + 2 a_c). Sets the '
                    'screw\'s load-bearing section.',
     'latex': r'd - (P + 2 \cdot a)', 'symbols': {'d': 'nominal diameter, mm', 'P': 'pitch, mm',
                                                   'a': 'crest clearance a_c, mm (0.25 for 1.5 < P <= 5)'},
     'returns': 'd3, mm', 'basis': 'ISO 2904 form; a_c values as recalled, not checked against the standard text'},
    {'name': 'eq-mech-lead-angle-tangent',
     'description': 'Tangent of a screw\'s lead angle: tan(lambda) = L / (pi d_m).',
     'latex': r'\frac{L}{\pi \cdot D}', 'symbols': {'L': 'lead (travel per rev), mm', 'D': 'mean diameter, mm'},
     'returns': 'tan(lambda), dimensionless', 'basis': 'geometry of the helix'},
    {'name': 'eq-mech-thread-flank-friction',
     'description': 'Effective friction of an inclined thread flank: mu\' = mu / cos(alpha), alpha = half the '
                    'flank angle (15 deg for trapezoidal, 30 deg for ISO metric).',
     'latex': r'\frac{\mu}{\cos(\alpha)}', 'symbols': {'mu': 'friction coefficient of the pair',
                                                        'alpha': 'half flank angle, rad'},
     'returns': "mu', dimensionless", 'basis': 'standard power-screw derivation (Shigley ch. 8)'},
    {'name': 'eq-mech-leadscrew-efficiency',
     'description': 'Forward efficiency of a sliding power screw (torque -> thrust), collar friction excluded: '
                    'eta = tan(lambda) (1 - mu\' tan(lambda)) / (tan(lambda) + mu\').',
     'latex': r'\frac{t \cdot (1 - \mu \cdot t)}{t + \mu}',
     'symbols': {'t': 'tan(lead angle)', 'mu': "effective flank friction mu'"},
     'returns': 'eta, dimensionless', 'basis': 'standard power-screw derivation (Shigley ch. 8)'},
    {'name': 'eq-mech-leadscrew-backdrive-margin',
     'description': 'Back-drive margin of a sliding screw: tan(lambda) - mu\'. Positive = the load can turn the '
                    'screw (not self-locking). The DECISION stays in code; this is the number it reads.',
     'latex': r't - \mu', 'symbols': {'t': 'tan(lead angle)', 'mu': "effective flank friction mu'"},
     'returns': 'margin, dimensionless', 'basis': 'self-locking condition tan(lambda) <= mu\''},
    {'name': 'eq-mech-axial-stiffness-round-bar',
     'description': 'Axial stiffness of a round bar in tension/compression: k = E pi d^2 / (4 L). For a screw use '
                    'the root diameter (the nominal one gives an upper bound).',
     'latex': r'\frac{\pi \cdot E \cdot d^{2}}{4 \cdot L}',
     'symbols': {'E': "Young's modulus, Pa", 'd': 'section diameter, m', 'L': 'free length in the load path, m'},
     'returns': 'k, N/m', 'basis': 'Hooke, k = E A / L'},
    # ---- pulley / belt (at-pulley, at-belt) ---------------------------------------------------------------------
    {'name': 'eq-mech-pulley-travel-per-rev',
     'description': 'Belt travel per pulley revolution: s = z p (teeth x belt pitch).',
     'latex': r'z \cdot p', 'symbols': {'z': 'pulley teeth', 'p': 'belt pitch, mm'},
     'returns': 's, mm per rev', 'basis': 'one tooth of belt per pulley tooth'},
    {'name': 'eq-mech-solid-cylinder-inertia',
     'description': 'Polar moment of inertia of a solid cylinder (a pulley rim, a screw, a coupler, to first '
                    'order): J = pi rho r^4 w / 2.',
     'latex': r'\frac{\pi \cdot \rho \cdot r^{4} \cdot w}{2}',
     'symbols': {'rho': 'density, kg/m^3', 'r': 'radius, m', 'w': 'axial length, m'},
     'returns': 'J, kg m^2', 'basis': 'J = m r^2 / 2'},
    # ---- any rotary -> linear transmission (assembly level) ------------------------------------------------------
    {'name': 'eq-mech-linear-force-from-torque',
     'description': 'Carriage force from motor torque through a reducer i and a linear drive of travel s per rev: '
                    'F = k 2 pi T i eta / s (k motors driving the move together).',
     'latex': r'\frac{2 \cdot \pi \cdot k \cdot T \cdot i \cdot \eta}{s}',
     'symbols': {'k': 'motors driving together', 'T': 'motor torque, N m', 'i': 'reducer ratio',
                 'eta': 'chain efficiency', 's': 'travel per output rev, m'},
     'returns': 'F, N', 'basis': 'power balance T w eta = F v'},
    {'name': 'eq-mech-linear-speed',
     'description': 'Carriage speed from motor speed: v = n s / i.',
     'latex': r'\frac{n \cdot s}{i}', 'symbols': {'n': 'motor speed, rev/s', 's': 'travel per output rev, m',
                                                  'i': 'reducer ratio'},
     'returns': 'v, m/s', 'basis': 'kinematics'},
    {'name': 'eq-mech-reflected-mass',
     'description': 'Rotor inertia seen as extra carriage mass: m_r = k J (2 pi i / s)^2.',
     'latex': r'k \cdot J \cdot \left(\frac{2 \cdot \pi \cdot i}{s}\right)^{2}',
     'symbols': {'k': 'motors', 'J': 'rotor inertia, kg m^2', 'i': 'reducer ratio', 's': 'travel per output rev, m'},
     'returns': 'm_r, kg', 'basis': 'kinetic energy equivalence'},
    {'name': 'eq-mech-axis-force-needed',
     'description': 'Force an axis must make: F = m g v + (m + m_r) a (v = 1 for a vertical axis, 0 otherwise).',
     'latex': r'm \cdot g \cdot v + (m + M) \cdot a',
     'symbols': {'m': 'moving mass, kg', 'g': 'gravity, m/s^2', 'v': '1 vertical / 0 horizontal',
                 'M': 'reflected rotor mass, kg', 'a': 'acceleration, m/s^2'},
     'returns': 'F, N', 'basis': 'Newton'},
    # ---- hybrid stepper (at-stepper-motor) ------------------------------------------------------------------------
    {'name': 'eq-mech-stepper-rotor-teeth',
     'description': 'Rotor teeth of a two-phase hybrid stepper from its full-step angle: N_r = 90 / step angle.',
     'latex': r'\frac{90}{\theta}', 'symbols': {'theta': 'full-step angle, deg'},
     'returns': 'N_r', 'basis': 'two-phase hybrid: 4 full steps per tooth pitch (1.8 deg -> 50 teeth)'},
    {'name': 'eq-mech-stepper-torque-angle',
     'description': 'Torque of a hybrid stepper against its commanded (field) angle: T = T_a sin(N_r e), e = '
                    'command - rotor angle (rad); T_a the available torque at the present speed.',
     'latex': r'T_{a} \cdot \sin(N \cdot e)',
     'symbols': {'T_{a}': 'available torque, N m', 'N': 'rotor teeth', 'e': 'angle error, rad'},
     'returns': 'T, N m', 'basis': 'first-harmonic torque-angle law of a hybrid stepper'},
    {'name': 'eq-mech-stepper-own-frequency',
     'description': 'Natural frequency of a stepper rotor on its own torque stiffness N_r T_h: f = sqrt(N_r T_h / '
                    'J) / 2 pi.',
     'latex': r'\frac{1}{2 \cdot \pi} \cdot \sqrt{\frac{N \cdot T_{h}}{J}}',
     'symbols': {'N': 'rotor teeth', 'T_{h}': 'holding torque, N m', 'J': 'inertia on the rotor, kg m^2'},
     'returns': 'f, Hz', 'basis': 'linearised torque-angle law, k = N_r T_h'},
    {'name': 'eq-mech-damping-from-ratio',
     'description': 'Viscous damping that gives a damping ratio zeta on a torsional spring k = N_r T_h with '
                    'inertia J: c = 2 zeta sqrt(N_r T_h J).',
     'latex': r'2 \cdot \zeta \cdot \sqrt{N \cdot T_{h} \cdot J}',
     'symbols': {'zeta': 'damping ratio', 'N': 'rotor teeth', 'T_{h}': 'holding torque, N m',
                 'J': 'inertia, kg m^2'},
     'returns': 'c, N m s/rad', 'basis': 'c = 2 zeta sqrt(k J)'},
    {'name': 'eq-mech-stepper-copper-power',
     'description': 'Copper heat of a two-phase stepper on a chopper driver at phase current I: P = 2 I^2 R (the '
                    'chopper holds the current at standstill too).',
     'latex': r'2 \cdot I^{2} \cdot R', 'symbols': {'I': 'phase current, A', 'R': 'phase resistance, ohm'},
     'returns': 'P, W', 'basis': 'Joule heating, both phases energised (full-step two-phase-on)'},
    # ---- motor plate (at-motor-plate, 2026-12-08): a flat plate a motor bolts to by its casing face -------------
    {'name': 'eq-mech-motor-plate-pilot-bore',
     'description': 'Bore that takes the motor pilot (centring boss): D_b = D_p + c (c = fit clearance, a knob per '
                    'process).',
     'latex': r'D_{p} + c', 'symbols': {'D_{p}': 'pilot diameter, mm', 'c': 'diametral clearance, mm'},
     'returns': 'D_b, mm', 'basis': 'clearance fit on the pilot'},
    {'name': 'eq-mech-motor-plate-side',
     'description': 'Square plate side: the casing face plus a margin each side for the plate\'s own mounting '
                    'holes: S = S_f + 2 m.',
     'latex': r'S_{f} + 2 \cdot m', 'symbols': {'S_{f}': 'casing face square, mm', 'm': 'margin, mm'},
     'returns': 'S, mm', 'basis': 'geometry'},
    {'name': 'eq-mech-screw-length-max-blind',
     'description': 'Longest screw into a blind tapped hole without bottoming: L_max = t + h - g (clamped '
                    'thickness t, tapped depth h, gap g left at the hole bottom).',
     'latex': r't + h - g', 'symbols': {'t': 'clamped thickness, mm', 'h': 'tapped depth, mm',
                                         'g': 'bottom gap, mm'},
     'returns': 'L_max, mm', 'basis': 'geometry'},
    {'name': 'eq-mech-screw-length-min-engaged',
     'description': 'Shortest screw that engages k diameters of thread: L_min = t + k d.',
     'latex': r't + k \cdot d', 'symbols': {'t': 'clamped thickness, mm', 'k': 'engagement in diameters',
                                            'd': 'nominal diameter, mm'},
     'returns': 'L_min, mm', 'basis': 'engagement rule; k is per material junction (a knob until cited)'},
]

#: the parts' math models. parameter_set_json = the knobs; equation_refs_json = the equations, by name and level.
#: failure modes / roles use the composition catalogue's names; [] where none is held yet (stated, not hidden).
SEED_MECH_PART_ARCHETYPES = [
    {'name': 'at-leadscrew', 'display_name': 'Lead screw (sliding power screw)',
     'summary': 'turns rotation into thrust through a sliding thread; efficiency and back-driving both set by lead '
                'angle against flank friction',
     'parameter_set_json': json.dumps([
         {'name': 'd', 'unit': 'mm', 'summary': 'nominal diameter'},
         {'name': 'pitch', 'unit': 'mm', 'summary': 'thread pitch P'},
         {'name': 'lead', 'unit': 'mm', 'summary': 'travel per rev (pitch x starts)'},
         {'name': 'flank_half_angle', 'unit': 'deg', 'summary': '15 trapezoidal'},
         {'name': 'friction', 'unit': '1', 'summary': 'screw / nut pair friction (KNOB until measured)'},
         {'name': 'free_length', 'unit': 'mm', 'summary': 'length in the load path (stiffness)'},
         {'name': 'material', 'unit': 'MechMaterialOption', 'summary': "Young's modulus, density"}]),
     'equation_refs_json': json.dumps([
         {'name': 'eq-mech-trapezoidal-mean-diameter', 'level': 'component'},
         {'name': 'eq-mech-trapezoidal-root-diameter', 'level': 'component'},
         {'name': 'eq-mech-lead-angle-tangent', 'level': 'component'},
         {'name': 'eq-mech-thread-flank-friction', 'level': 'component'},
         {'name': 'eq-mech-leadscrew-efficiency', 'level': 'part'},
         {'name': 'eq-mech-leadscrew-backdrive-margin', 'level': 'part'},
         {'name': 'eq-mech-axial-stiffness-round-bar', 'level': 'part'},
         {'name': 'eq-mech-solid-cylinder-inertia', 'level': 'part'},
         {'name': 'eq-mech-linear-force-from-torque', 'level': 'assembly'},
         {'name': 'eq-mech-linear-speed', 'level': 'assembly'},
         {'name': 'eq-mech-reflected-mass', 'level': 'assembly'},
         {'name': 'eq-mech-axis-force-needed', 'level': 'assembly'}]),
     'failure_mode_refs_json': json.dumps(['fm-archard-wear']),
     'role_refs_json': json.dumps(['moving', 'sliding']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'efficiency x motor torque gives the thrust', 'refuses_on': 'thrust < force needed'},
         {'step': 2, 'what': 'back-drive margin vs a vertical load', 'refuses_on': 'back-drives with no brake'},
         {'step': 3, 'what': 'root-section stiffness sets the axis resonance', 'refuses_on': 'no material modulus'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'nut wear / PV limit not modelled yet (no PV data held for the nut materials)'},
    {'name': 'at-pulley', 'display_name': 'Timing pulley',
     'summary': 'turns rotation into belt travel, one tooth of belt per tooth',
     'parameter_set_json': json.dumps([
         {'name': 'teeth', 'unit': '1', 'summary': 'z'},
         {'name': 'belt_pitch', 'unit': 'mm', 'summary': 'p (from the belt)'},
         {'name': 'od', 'unit': 'mm', 'summary': 'outside diameter (inertia)'},
         {'name': 'width', 'unit': 'mm', 'summary': 'rim width (inertia)'},
         {'name': 'material', 'unit': 'MechMaterialOption', 'summary': 'density'}]),
     'equation_refs_json': json.dumps([
         {'name': 'eq-mech-pulley-travel-per-rev', 'level': 'component'},
         {'name': 'eq-mech-solid-cylinder-inertia', 'level': 'part'},
         {'name': 'eq-mech-linear-force-from-torque', 'level': 'assembly'},
         {'name': 'eq-mech-linear-speed', 'level': 'assembly'},
         {'name': 'eq-mech-reflected-mass', 'level': 'assembly'},
         {'name': 'eq-mech-axis-force-needed', 'level': 'assembly'}]),
     'failure_mode_refs_json': json.dumps([]),
     'role_refs_json': json.dumps(['moving', 'press-fitted']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'travel per rev sets force and speed', 'refuses_on': 'belt pitch not matched'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'grub-screw hold torque not modelled yet'},
    {'name': 'at-belt', 'display_name': 'Timing belt',
     'summary': 'carries tension between pulleys and the carriage; its stretch is the axis spring',
     'parameter_set_json': json.dumps([
         {'name': 'pitch', 'unit': 'mm', 'summary': 'tooth pitch'},
         {'name': 'width', 'unit': 'mm', 'summary': 'belt width'},
         {'name': 'span_length', 'unit': 'mm', 'summary': 'free span in the load path'},
         {'name': 'specific_stiffness', 'unit': 'N per unit strain',
          'summary': 'NOT HELD: no open datasheet value found; belts are treated as rigid until measured'}]),
     'equation_refs_json': json.dumps([
         {'name': 'eq-mech-pulley-travel-per-rev', 'level': 'assembly'}]),
     'failure_mode_refs_json': json.dumps([]),
     'role_refs_json': json.dumps(['moving']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'span stiffness = specific stiffness / span length',
          'refuses_on': 'specific stiffness not held (gap, stated)'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'the stiffness equation waits for a specific-stiffness value (gap since mns-0)'},
    {'name': 'at-linear-rail', 'display_name': 'Profile rail + carriage',
     'summary': 'guides a carriage along one axis; its friction and load ratings are the model',
     'parameter_set_json': json.dumps([
         {'name': 'series', 'unit': '', 'summary': 'MGN7..15'},
         {'name': 'carriage_length', 'unit': 'mm', 'summary': 'C / H'},
         {'name': 'friction', 'unit': '1', 'summary': 'NOT HELD (0 used: undamped)'},
         {'name': 'dynamic_load_rating', 'unit': 'N', 'summary': 'NOT HELD'}]),
     'equation_refs_json': json.dumps([]),
     'failure_mode_refs_json': json.dumps([]),
     'role_refs_json': json.dumps(['moving', 'sliding']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'carriage load vs rating', 'refuses_on': 'no load rating held (gap)'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'no equations yet: friction and ratings are not held; stated rather than invented'},
    {'name': 'at-motor-frame', 'display_name': 'Motor casing frame (mount standard face)',
     'summary': 'the casing face a motor bolts on by, shared by every motor of a frame whatever kind it is (NEMA ICS '
                '16, IEC 60072, ...); the motor\'s behaviour is a separate model (at-stepper-motor ...)',
     'parameter_set_json': json.dumps([
         {'name': 'mount_standard', 'unit': 'MechMotorMountStandard', 'summary': 'which casing standard'},
         {'name': 'side', 'unit': 'mm', 'summary': 'face square'},
         {'name': 'pilot_dia', 'unit': 'mm', 'summary': 'centring boss'},
         {'name': 'bolt_pitch', 'unit': 'mm', 'summary': 'hole square pitch'},
         {'name': 'holes', 'unit': '', 'summary': 'tapped thread or through diameter'},
         {'name': 'shaft_dia', 'unit': 'mm', 'summary': 'the frame\'s usual shaft (per-motor overrides)'}]),
     'equation_refs_json': json.dumps([]),
     'failure_mode_refs_json': json.dumps([]),
     'role_refs_json': json.dumps(['static-structural']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'the plate / bracket matches the frame face (pilot bore, bolt pattern)',
          'refuses_on': 'face keys do not mate'},
         {'step': 2, 'what': 'shaft fits the pulley / coupler bore', 'refuses_on': 'bore key differs'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'geometry only: no equations yet (bolt preload / flange stiffness would go here)'},
    {'name': 'at-motor-plate', 'display_name': 'Motor plate (flat, on a casing face)',
     'summary': 'a flat plate a motor bolts to by its casing face: pilot bore, the frame\'s bolt square, corner '
                'holes for the plate\'s own mounting; screws into a blind tapped motor hole sized not to bottom',
     'parameter_set_json': json.dumps([
         {'name': 'frame', 'unit': 'motor-frame-*', 'summary': 'the casing face it takes'},
         {'name': 'thickness', 'unit': 'mm', 'summary': 't (knob)'},
         {'name': 'pilot_clearance', 'unit': 'mm', 'summary': 'c (knob)'},
         {'name': 'margin', 'unit': 'mm', 'summary': 'm (knob)'},
         {'name': 'engagement', 'unit': 'diameters', 'summary': 'k (knob, per material junction)'},
         {'name': 'bottom_gap', 'unit': 'mm', 'summary': 'g (knob)'}]),
     'equation_refs_json': json.dumps([
         {'name': 'eq-mech-motor-plate-pilot-bore', 'level': 'part'},
         {'name': 'eq-mech-motor-plate-side', 'level': 'part'},
         {'name': 'eq-mech-screw-length-max-blind', 'level': 'assembly'},
         {'name': 'eq-mech-screw-length-min-engaged', 'level': 'assembly'}]),
     'failure_mode_refs_json': json.dumps([]),
     'role_refs_json': json.dumps(['static-structural']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'pilot bore and bolt square match the frame face', 'refuses_on': 'face keys differ'},
         {'step': 2, 'what': 'a catalogue screw between L_min and L_max', 'refuses_on': 'no length fits: counterbore '
                                                                                      'or another screw, never a '
                                                                                      'shorter engagement'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'step 3 of the NEMA plan (2026-12-08); variants motor-plate-nema-<n> in the catalogue'},
    {'name': 'at-shaft-coupling', 'display_name': 'Shaft coupling (rigid / flexible)',
     'summary': 'joins two coaxial shafts of possibly different diameters; a rigid one passes torque and '
                'misalignment, a flexible one passes torque and takes some misalignment',
     'parameter_set_json': json.dumps([
         {'name': 'bore_1', 'unit': 'mm', 'summary': 'smaller bore'},
         {'name': 'bore_2', 'unit': 'mm', 'summary': 'larger bore'},
         {'name': 'flexible', 'unit': '', 'summary': 'rigid or flexible'}]),
     'equation_refs_json': json.dumps([{'name': 'eq-mech-solid-cylinder-inertia', 'level': 'part'}]),
     'failure_mode_refs_json': json.dumps([]),
     'role_refs_json': json.dumps(['static-structural']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'each bore key matches its shaft', 'refuses_on': 'a bore key differs'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'step 4 of the NEMA plan (2026-12-08); torsional stiffness / rated torque not in the source (gap)'},
    {'name': 'at-stepper-motor', 'display_name': 'Two-phase hybrid stepper motor',
     'summary': 'a torque source locked to its commanded angle by a sinusoidal torque-angle law, capped by the '
                'pull-out curve',
     'parameter_set_json': json.dumps([
         {'name': 'step_angle', 'unit': 'deg', 'summary': 'full step'},
         {'name': 'holding_torque', 'unit': 'N m', 'summary': 'T_h'},
         {'name': 'pull_out_curve', 'unit': 'N m vs rev/s', 'summary': 'available torque by speed'},
         {'name': 'rotor_inertia', 'unit': 'kg m^2', 'summary': 'J'},
         {'name': 'rated_current', 'unit': 'A', 'summary': 'I'},
         {'name': 'phase_resistance', 'unit': 'ohm', 'summary': 'R'},
         {'name': 'damping_ratio', 'unit': '1', 'summary': 'driver / back-EMF damping (KNOB until measured)'}]),
     'equation_refs_json': json.dumps([
         {'name': 'eq-mech-stepper-rotor-teeth', 'level': 'component'},
         {'name': 'eq-mech-stepper-torque-angle', 'level': 'part'},
         {'name': 'eq-mech-stepper-own-frequency', 'level': 'part'},
         {'name': 'eq-mech-damping-from-ratio', 'level': 'part'},
         {'name': 'eq-mech-stepper-copper-power', 'level': 'part'}]),
     'failure_mode_refs_json': json.dumps([]),
     'role_refs_json': json.dumps(['moving', 'current-carrying', 'torque-magnet-active']),
     'selection_procedure_json': json.dumps([
         {'step': 1, 'what': 'pull-out curve x chain vs force needed', 'refuses_on': 'no usable speed'},
         {'step': 2, 'what': 'following error in time', 'refuses_on': 'error > 2 full steps (lost sync)'}]),
     'design_matrix_ref': '', 'is_prior': True, 'provenance_id': PROV,
     'notes': 'microstepping and current rise not modelled (the pull-out curve stands in)'},
]

_BY_NAME = {e['name']: e for e in SEED_MECH_PHYSICS_EQUATIONS}

#: EquationDefinition rows, the shape motors.physics_equations_seed uses
SEED_MECH_EQUATION_ROWS = [
    {'name': e['name'], 'description': e['description'], 'source_class': 'PartArchetypeDefinition',
     'definition': json.dumps({
         'latexExpression': e['latex'], 'operationType': 'evaluate',
         'variableBindings': [{'symbol': s, 'source': {'type': 'runtime'}, 'meaning': meaning}
                              for s, meaning in e['symbols'].items()],
         'resultSpec': {'type': 'scalar'}, 'returns': e['returns'], 'basis': e['basis'], 'provenance': PROV})}
    for e in SEED_MECH_PHYSICS_EQUATIONS]


# ----------------------------------------------------------------------------------------------------------------
def _latex(name, manager=None):
    """the LIVE row's LaTeX when there is one (an edit takes effect without a deploy), else the seed's."""
    if manager is not None:
        for row in ((getattr(manager, 'objectTables', None) or {}).get('EquationDefinition') or {}).values():
            if getattr(row, 'name', '') == name:
                try:
                    lx = json.loads(getattr(row, 'definition', '') or '{}').get('latexExpression')
                except (TypeError, ValueError):
                    lx = None
                if lx:
                    return lx, 'live EquationDefinition row'
    seed = _BY_NAME.get(name)
    if seed is None:
        raise KeyError('no mech equation named %r (known: %s)' % (name, sorted(_BY_NAME)))
    return seed['latex'], 'seed definition'


_COMPILED = {}


def mech_eq_fn(name, args, manager=None):
    """compile an equation row ONCE to a numpy function of `args` (symbol names, LaTeX form for subscripts), for
    hot loops (the simulation calls the torque law ~10^5 times). Parsed by the executor's own LaTeX parser; keyed on
    the LaTeX text, so an edited live row recompiles."""
    lx, _src = _latex(name, manager)
    key = (lx, tuple(args))
    if key not in _COMPILED:
        import sympy
        from polariNoCode.equation_executor import _parse_latex_to_sympy
        expr = _parse_latex_to_sympy(lx)
        syms = {str(s): s for s in expr.free_symbols}
        if 'pi' in syms:
            expr = expr.subs(syms.pop('pi'), sympy.pi)
        unknown = set(syms) - set(args)
        if unknown:
            raise KeyError('%s: symbols %s not among the arguments %s' % (name, sorted(unknown), list(args)))
        _COMPILED[key] = sympy.lambdify([sympy.Symbol(a) for a in args], expr, modules='numpy')
    return _COMPILED[key]


def mech_eq(name, manager=None, **bindings):
    """evaluate an equation row to a float with the given bindings (pi bound automatically; subscripted symbols
    by their LaTeX name: mech_eq('eq-mech-stepper-own-frequency', **{'N': 50, 'T_{h}': 0.63, 'J': 8e-6}))."""
    keys = sorted(bindings)
    return float(mech_eq_fn(name, keys, manager)(*[bindings[k] for k in keys]))


def mech_part_math_seed_pairs():
    from polariApiServer.equationDefinition import EquationDefinition
    from composition.objects.archetype.PartArchetypeDefinition import PartArchetypeDefinition
    return [('EquationDefinition', EquationDefinition, SEED_MECH_EQUATION_ROWS),
            ('PartArchetypeDefinition', PartArchetypeDefinition, SEED_MECH_PART_ARCHETYPES)]
