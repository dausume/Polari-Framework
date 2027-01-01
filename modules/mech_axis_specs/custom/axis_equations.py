"""
@module mech_axis_specs.custom.axis_equations

The axis-spec physics as EquationDefinition rows (part math models: formulas are configuration, evaluated by the
no-code executor, never re-typed in Python). The code in axis_derive / axis_match keeps only policy: which corners
of the spec ranges to try, which formula applies to which element, refusals and gaps.

Bases: Newton and statics (first principles); the open-belt strand balance (first principles); the bearing basic
life L10 = (C / P)^3 million revolutions for ball bearings (Wikipedia "Rolling-element bearing", "Life calculation
models", CC BY-SA 4.0).
"""
import json

from mech_axis_specs.objects.axis._shared import PROV

SEED_AXIS_EQUATIONS = [
    {'name': 'eq-mech-box-second-moment', 'description': 'Second moment of area of a square closed box: I = (a^4 - (a - 2 t)^4) / 12.', 'latex': r'\frac{a^{4} - (a - 2 \cdot t)^{4}}{12}',
     'symbols': {'a': 'outer side, mm', 't': 'wall, mm'}, 'returns': 'I, mm^4', 'basis': 'square less the square hollow'},
    {'name': 'eq-mech-box-torsion-constant', 'description': 'Torsion constant of a thin-walled square closed box: J = t (a - t)^3 (Bredt: 4 A^2 t / perimeter on the middle line).', 'latex': r't \cdot (a - t)^{3}',
     'symbols': {'a': 'outer side, mm', 't': 'wall, mm'}, 'returns': 'J, mm^4', 'basis': 'Bredt, thin closed section'},
    {'name': 'eq-mech-cantilever-tip-force', 'description': 'Way of the free end of a beam fixed at the other, pushed there: F L^3 / (3 E I).', 'latex': r'\frac{F \cdot L^{3}}{3 \cdot E \cdot I}',
     'symbols': {'F': 'force, N', 'L': 'length, mm', 'E': 'stiffness, MPa', 'I': 'second moment, mm^4'}, 'returns': 'mm', 'basis': 'Euler-Bernoulli beam'},
    {'name': 'eq-mech-cantilever-tip-tilt-moment', 'description': 'Tilt of the free end of a beam fixed at the other, turned there by a moment: M L / (E I).', 'latex': r'\frac{M \cdot L}{E \cdot I}',
     'symbols': {'M': 'moment, N mm', 'L': 'length, mm', 'E': 'stiffness, MPa', 'I': 'second moment, mm^4'}, 'returns': 'rad', 'basis': 'Euler-Bernoulli beam'},
    {'name': 'eq-mech-shaft-twist', 'description': 'Twist of a bar over its length: T L / (G J).', 'latex': r'\frac{T \cdot L}{G \cdot J}',
     'symbols': {'T': 'torque, N mm', 'L': 'length, mm', 'G': 'shear stiffness, MPa', 'J': 'torsion constant, mm^4'}, 'returns': 'rad', 'basis': 'Saint-Venant torsion'},
    {'name': 'eq-mech-simple-beam-mid-force', 'description': 'Sag in the middle of a beam free to turn at both ends, loaded there: F L^3 / (48 E I).', 'latex': r'\frac{F \cdot L^{3}}{48 \cdot E \cdot I}',
     'symbols': {'F': 'force, N', 'L': 'span, mm', 'E': 'stiffness, MPa', 'I': 'second moment, mm^4'}, 'returns': 'mm', 'basis': 'Euler-Bernoulli beam'},
    {'name': 'eq-mech-axis-drive-force',
     'description': 'Force the drive must put on the carriage along the axis: F_e = m (a + g s) + u mu (m g c + N) '
                    '+ F. s, c = sin, cos of the incline; u = +1 moving forward, -1 moving back (friction opposes '
                    'motion); F = process force along the axis.',
     'latex': r'm \cdot (a + g \cdot s) + u \cdot \mu \cdot (m \cdot g \cdot c + N) + F',
     'symbols': {'m': 'moving mass, kg', 'a': 'acceleration, m/s^2 (signed)', 'g': 'gravity, m/s^2',
                 's': 'sin(incline)', 'c': 'cos(incline)', 'u': 'friction direction, +1 / -1',
                 'mu': 'guide friction coefficient', 'N': 'force across the guide, N', 'F': 'process force, N'},
     'returns': 'F_e, N', 'basis': 'Newton; Coulomb friction'},
    {'name': 'eq-mech-belt-pretension-min',
     'description': 'Belt pretension so the slack strand stays taut: T_0 = k F / 2 (k >= 1), F = the largest drive '
                    'force magnitude.',
     'latex': r'\frac{k \cdot F}{2}', 'symbols': {'k': 'pretension factor', 'F': 'peak |drive force|, N'},
     'returns': 'T_0, N', 'basis': 'open-belt strand balance: T1 - T2 = F, T1 + T2 = 2 T0'},
    {'name': 'eq-mech-belt-tight-side',
     'description': 'Tight strand tension: T_1 = T_0 + F / 2.',
     'latex': r'T + \frac{F}{2}', 'symbols': {'T': 'pretension T_0, N', 'F': 'peak |drive force|, N'},
     'returns': 'T_1, N', 'basis': 'open-belt strand balance'},
    {'name': 'eq-mech-belt-slack-side',
     'description': 'Slack strand tension: T_2 = T_0 - F / 2 (must stay >= 0).',
     'latex': r'T - \frac{F}{2}', 'symbols': {'T': 'pretension T_0, N', 'F': 'peak |drive force|, N'},
     'returns': 'T_2, N', 'basis': 'open-belt strand balance'},
    {'name': 'eq-mech-pulley-hub-load',
     'description': 'Resultant of two strand tensions on a pulley wrapped by angle b: R = sqrt(A^2 + B^2 - 2 A B '
                    'cos b) (R = A + B at 180 deg).',
     'latex': r'\sqrt{A^{2} + B^{2} - 2 \cdot A \cdot B \cdot \cos(b)}',
     'symbols': {'A': 'strand tension, N', 'B': 'other strand tension, N', 'b': 'wrap angle, rad'},
     'returns': 'R, N', 'basis': 'vector sum of the strand tensions (law of cosines)'},
    {'name': 'eq-mech-pulley-torque',
     'description': 'Torque at a drive pulley: tau = F D / 2.',
     'latex': r'\frac{F \cdot D}{2}', 'symbols': {'F': 'drive force, N', 'D': 'pitch diameter, m'},
     'returns': 'tau, N m', 'basis': 'moment of the belt force about the axle'},
    {'name': 'eq-mech-pulley-speed',
     'description': 'Pulley speed from belt speed: n = v / (pi D).',
     'latex': r'\frac{v}{\pi \cdot D}', 'symbols': {'v': 'belt speed, m/s', 'D': 'pitch diameter, m'},
     'returns': 'n, rev/s', 'basis': 'kinematics'},
    {'name': 'eq-mech-guide-normal-load',
     'description': 'Load across the guide: W = m g c + N.',
     'latex': r'm \cdot g \cdot c + N',
     'symbols': {'m': 'moving mass, kg', 'g': 'gravity, m/s^2', 'c': 'cos(incline)', 'N': 'applied force, N'},
     'returns': 'W, N', 'basis': 'statics'},
    {'name': 'eq-mech-guide-pitch-moment',
     'description': 'Pitch moment on the carriage (about the lateral axis): M_p = m (a z + g (c x + s z)).',
     'latex': r'm \cdot (a \cdot z + g \cdot (c \cdot x + s \cdot z))',
     'symbols': {'m': 'moving mass, kg', 'a': 'acceleration, m/s^2 (signed)', 'g': 'gravity, m/s^2',
                 'c': 'cos(incline)', 's': 'sin(incline)', 'x': 'CoM offset along the axis, m',
                 'z': 'CoM height above the guide, m'},
     'returns': 'M_p, N m', 'basis': 'statics + d\'Alembert inertia force at the centre of mass'},
    {'name': 'eq-mech-guide-roll-moment',
     'description': 'Roll moment on the carriage (about the axis): M_r = m g c y.',
     'latex': r'm \cdot g \cdot c \cdot y',
     'symbols': {'m': 'moving mass, kg', 'g': 'gravity, m/s^2', 'c': 'cos(incline)',
                 'y': 'CoM lateral offset, m'},
     'returns': 'M_r, N m', 'basis': 'statics'},
    {'name': 'eq-mech-guide-yaw-moment',
     'description': 'Yaw moment on the carriage (about the axis normal to the guide plane): M_y = m (a + g s) y. '
                    'The along-axis drive force acts at the belt line, so a lateral centre of mass twists the '
                    'carriage.',
     'latex': r'm \cdot (a + g \cdot s) \cdot y',
     'symbols': {'m': 'moving mass, kg', 'a': 'acceleration, m/s^2 (signed)', 'g': 'gravity, m/s^2',
                 's': 'sin(incline)', 'y': 'CoM lateral offset from the belt line, m'},
     'returns': 'M_y, N m', 'basis': 'statics + d\'Alembert inertia force at the centre of mass'},
    {'name': 'eq-mech-guide-block-load',
     'description': 'Largest load on one block: P = W / n + M_p / (L r) + M_r / (S q). A moment term is used only '
                    'when the guide has a spacing to turn it into a couple (else the moment stays on the block).',
     'latex': r'\frac{W}{n} + \frac{M}{L \cdot r} + \frac{R}{S \cdot q}',
     'symbols': {'W': 'load across the guide, N', 'n': 'blocks', 'M': 'pitch moment taken as a couple, N m',
                 'L': 'carriage spacing along the axis, m', 'r': 'rails', 'R': 'roll moment taken as a couple, N m',
                 'S': 'rail spacing, m', 'q': 'carriages per rail'},
     'returns': 'P, N', 'basis': 'statics, rigid carriage plate'},
    {'name': 'eq-mech-bearing-basic-life',
     'description': 'Basic rating life of a ball bearing: L10 = (C / P)^3 million revolutions.',
     'latex': r'\left(\frac{C}{P}\right)^{3}',
     'symbols': {'C': 'dynamic load rating, N', 'P': 'equivalent load, N'},
     'returns': 'L10, million revolutions',
     'basis': 'Wikipedia "Rolling-element bearing", Life calculation models (CC BY-SA 4.0): p = 3 for ball bearings'},
    {'name': 'eq-mech-axis-life-travel',
     'description': 'Carriage travel over the life: d = 2 s f 60 h / 10^6 (one stroke = there and back).',
     'latex': r'\frac{2 \cdot s \cdot f \cdot 60 \cdot h}{1000000}',
     'symbols': {'s': 'travel, mm', 'f': 'strokes per minute', 'h': 'running hours'},
     'returns': 'd, km', 'basis': 'kinematics'},
    # ---- locks (mas-7): form-lock strength from material yield --------------------------------------------------
    {'name': 'eq-mech-axis-hold-force',
     'description': 'Force a lock must hold along the axis when the lift stops: F_h = m g s + F (s = sin(incline), '
                    'F = process force still acting).',
     'latex': r'm \cdot g \cdot s + F',
     'symbols': {'m': 'moving mass, kg', 'g': 'gravity, m/s^2', 's': 'sin(incline)', 'F': 'process force, N'},
     'returns': 'F_h, N', 'basis': 'statics'},
    {'name': 'eq-mech-shear-yield-von-mises',
     'description': 'Shear yield strength from tensile yield by the von Mises criterion: tau_y = sigma_y / sqrt(3).',
     'latex': r'\frac{\sigma}{\sqrt{3}}', 'symbols': {'sigma': 'tensile yield, MPa'},
     'returns': 'tau_y, MPa', 'basis': 'von Mises distortion-energy criterion (ductile metals)'},
    {'name': 'eq-mech-pin-shear-capacity',
     'description': 'Load n pins carry in shear before yield: F = n q (pi d^2 / 4) tau (q = shear planes per pin).',
     'latex': r'n \cdot q \cdot \frac{\pi \cdot d^{2}}{4} \cdot \tau',
     'symbols': {'n': 'pins', 'q': 'shear planes per pin (1 single, 2 double)', 'd': 'pin diameter, mm',
                 'tau': 'shear yield, MPa'},
     'returns': 'F, N (mm^2 x MPa)', 'basis': 'average shear stress on the pin section'},
    {'name': 'eq-mech-pin-bearing-capacity',
     'description': 'Load the hole walls carry in bearing before yield: F = n D t sigma (projected area).',
     'latex': r'n \cdot D \cdot t \cdot \sigma',
     'symbols': {'n': 'pins', 'D': 'pin diameter, mm', 't': 'bearing thickness of the seat, mm',
                 'sigma': 'seat tensile yield, MPa'},
     'returns': 'F, N', 'basis': 'projected-area bearing stress, taken at the seat yield'},
    {'name': 'eq-mech-pin-bending-capacity',
     'description': 'Load single-shear pins carry in bending before yield, loaded at arm e: F = n pi d^3 sigma / '
                    '(32 e).',
     'latex': r'n \cdot \frac{\pi \cdot d^{3} \cdot \sigma}{32 \cdot e}',
     'symbols': {'n': 'pins', 'd': 'pin diameter, mm', 'sigma': 'pin tensile yield, MPa',
                 'e': 'arm from the seat face to the load, mm'},
     'returns': 'F, N', 'basis': 'cantilever bending, M = F e, sigma = 32 M / (pi d^3)'},
    {'name': 'eq-mech-tooth-bending-capacity',
     'description': 'Load n engaged teeth carry in root bending before yield: F = n sigma b t^2 / (6 h).',
     'latex': r'n \cdot \frac{\sigma \cdot b \cdot t^{2}}{6 \cdot h}',
     'symbols': {'n': 'teeth engaged', 'sigma': 'tensile yield, MPa', 'b': 'face width, mm',
                 't': 'tooth thickness at the root, mm', 'h': 'height from the root to the load, mm'},
     'returns': 'F, N', 'basis': 'rectangular cantilever, sigma = 6 F h / (b t^2)'},
    {'name': 'eq-mech-tooth-shear-capacity',
     'description': 'Load n engaged teeth carry in root shear before yield: F = 2 n tau b t / 3 (peak shear is 1.5 x '
                    'the average on a rectangle).',
     'latex': r'\frac{2 \cdot n \cdot \tau \cdot b \cdot t}{3}',
     'symbols': {'n': 'teeth engaged', 'tau': 'shear yield, MPa', 'b': 'face width, mm',
                 't': 'tooth thickness at the root, mm'},
     'returns': 'F, N', 'basis': 'rectangular section, tau_max = 1.5 F / (b t)'},
    {'name': 'eq-mech-screw-lead-tangent',
     'description': 'Tangent of a screw\'s lead angle: tan(lambda) = L / (pi d_m).',
     'latex': r'\frac{L}{\pi \cdot D}', 'symbols': {'L': 'lead, mm', 'D': 'mean (pitch) diameter, mm'},
     'returns': 'tan(lambda)', 'basis': 'geometry of the helix (same as mech eq-mech-lead-angle-tangent)'},
    {'name': 'eq-mech-screw-self-lock-margin',
     'description': 'Self-locking margin of a sliding screw: mu\' / tan(lambda) with mu\' = mu / cos(alpha). Above '
                    '1 the load cannot drive the screw back (no vibration); our rule asks for the safety factor.',
     'latex': r'\frac{\mu}{\cos(\alpha) \cdot t}',
     'symbols': {'mu': 'thread pair friction', 'alpha': 'flank half angle, rad', 't': 'tan(lead angle)'},
     'returns': 'margin, dimensionless', 'basis': 'power-screw back-drive condition: tan(lambda) < mu\''},
    {'name': 'eq-mech-drop-energy',
     'description': 'Energy a fail-safe lock must absorb when it catches a falling load after a drop d: E = m g d.',
     'latex': r'm \cdot g \cdot d',
     'symbols': {'m': 'moving mass, kg', 'g': 'gravity, m/s^2', 'd': 'free drop before engagement, m'},
     'returns': 'E, J', 'basis': 'potential energy'},
    # ---- lock kinds owed by mas-7 (mas-7b) -----------------------------------------------------------------------
    {'name': 'eq-mech-curved-beam-neutral-radius-rect',
     'description': 'Neutral-axis radius of a curved beam of rectangular section (radial depth h between the inner '
                    'radius r and the outer radius R): r_n = h / ln(R / r).',
     'latex': r'\frac{h}{\ln(\frac{R}{r})}', 'symbols': {'h': 'radial depth, mm', 'R': 'outer radius, mm',
                                                         'r': 'inner radius, mm'},
     'returns': 'r_n, mm', 'basis': 'Winkler-Bach curved-beam theory (Winkler 1858, public domain)'},
    {'name': 'eq-mech-hook-capacity-curved-beam',
     'description': 'Load a hook of area A carries before its inner fibre yields: the load acts through the centre '
                    'of curvature, so M = F c; inner-fibre stress F/A + F c (r_n - r) / (A z r) with z = c - r_n. '
                    'F = sigma A / (1 + c (r_n - r) / (z r)).',
     'latex': r'\frac{\sigma \cdot A}{1 + \frac{c \cdot (q - r)}{z \cdot r}}',
     'symbols': {'sigma': 'yield, MPa', 'A': 'section area, mm^2', 'c': 'centroid radius, mm',
                 'q': 'neutral radius r_n, mm', 'r': 'inner radius, mm', 'z': 'eccentricity c - r_n, mm'},
     'returns': 'F, N', 'basis': 'Winkler-Bach inner-fibre stress, tension + curved bending'},
    {'name': 'eq-mech-brake-holding-force',
     'description': 'Force a spring-applied friction brake holds at the load radius: n faces x mu x spring force x '
                    'effective friction radius / load radius.',
     'latex': r'\frac{n \cdot \mu \cdot F \cdot R}{r}',
     'symbols': {'n': 'friction faces', 'mu': 'friction of the lining on the disc', 'F': 'spring clamp force, N',
                 'R': 'effective friction radius, mm', 'r': 'radius the load acts at (pulley pitch radius), mm'},
     'returns': 'F_hold, N', 'basis': 'Coulomb friction torque balance'},
    {'name': 'eq-mech-wedge-self-lock-margin',
     'description': 'A wedge or cam driven into its gap by the load self-tightens while tan(alpha) < mu: margin '
                    'mu / tan(alpha).',
     'latex': r'\frac{\mu}{\tan(\alpha)}', 'symbols': {'mu': 'friction on the gripped face',
                                                       'alpha': 'wedge (or cam pressure) angle, rad'},
     'returns': 'margin, dimensionless', 'basis': 'friction-angle condition for a self-locking wedge'},
    {'name': 'eq-mech-friction-grip-crush-capacity',
     'description': 'Load a self-tightening friction grip holds before the contact crushes: the grip needs N = F / '
                    '(n mu), and N may reach sigma A on each face: F = n mu sigma A.',
     'latex': r'n \cdot \mu \cdot \sigma \cdot A',
     'symbols': {'n': 'gripping faces', 'mu': 'friction', 'sigma': 'yield of the softer face, MPa',
                 'A': 'contact area per face, mm^2'},
     'returns': 'F, N', 'basis': 'friction grip with mean contact pressure at yield'},
    {'name': 'eq-mech-thread-strip-capacity',
     'description': 'Axial load that strips a thread by shear over its engaged length: pi D L f tau (f = the '
                    'thread\'s share of the length at the shear diameter).',
     'latex': r'\pi \cdot D \cdot L \cdot f \cdot \tau',
     'symbols': {'D': 'shear diameter (screw major for the nut, minor for the screw), mm', 'L': 'engaged length, mm',
                 'f': 'thread width fraction at that diameter', 'tau': 'shear yield, MPa'},
     'returns': 'F, N', 'basis': 'thread shear area pi D L f'},
    {'name': 'eq-mech-catch-peak-force',
     'description': 'Peak force on a lock that catches a weight w arriving with energy E onto a stiffness k: '
                    'w + sqrt(w^2 + 2 k E).',
     'latex': r'w + \sqrt{w^{2} + 2 \cdot k \cdot E}',
     'symbols': {'w': 'falling weight, N', 'k': 'catch stiffness (lock + absorber in series), N/m',
                 'E': 'energy at contact, J'},
     'returns': 'F_peak, N', 'basis': 'energy balance 1/2 k x^2 = E + w x, F = k x'},
    # ---- passive speed limiters (mas-10) -------------------------------------------------------------------------
    {'name': 'eq-mech-stepper-phase-torque-constant',
     'description': 'Per-phase torque constant of a two-phase hybrid stepper from its holding torque with both '
                    'phases at rated current: k = T / (sqrt(2) I).',
     'latex': r'\frac{T}{\sqrt{2} \cdot I}', 'symbols': {'T': 'holding torque, N m', 'I': 'rated phase current, A'},
     'returns': 'k, N m/A (= V s/rad)', 'basis': 'two phases 90 electrical degrees apart add as sqrt(2)'},
    {'name': 'eq-mech-shorted-winding-torque',
     'description': 'Braking torque of a permanent-magnet motor with its n phases shorted, at rotor speed w: each '
                    'phase drives its back-EMF k w through R + j p w L; T = n k^2 w R / (2 (R^2 + (p w L)^2)). '
                    'It rises with speed, peaks at w = R / (p L), then falls: a load above the peak runs away.',
     'latex': r'\frac{n \cdot k^{2} \cdot w \cdot R}{2 \cdot (R^{2} + (p \cdot w \cdot L)^{2})}',
     'symbols': {'n': 'phases', 'k': 'per-phase torque constant, N m/A', 'w': 'rotor speed, rad/s',
                 'R': 'phase resistance, ohm', 'p': 'electrical cycles per revolution (stepper: rotor teeth)',
                 'L': 'phase inductance, H'},
     'returns': 'T, N m', 'basis': 'sinusoidal back-EMF into a shorted R-L phase, mean power / speed'},
    {'name': 'eq-mech-shorted-winding-peak-torque',
     'description': 'The most braking torque a shorted PM motor gives, at w = R / (p L): n k^2 / (4 p L).',
     'latex': r'\frac{n \cdot k^{2}}{4 \cdot p \cdot L}',
     'symbols': {'n': 'phases', 'k': 'per-phase torque constant, N m/A', 'p': 'electrical cycles per revolution',
                 'L': 'phase inductance, H'},
     'returns': 'T_peak, N m', 'basis': 'maximum of eq-mech-shorted-winding-torque'},
    {'name': 'eq-mech-shorted-winding-terminal-speed',
     'description': 'Rotor speed at which the shorted-winding torque balances a load torque T (the stable, low '
                    'root): (a - sqrt(a^2 - 4 T^2 p^2 L^2 R^2)) / (2 T p^2 L^2), a = n k^2 R / 2.',
     'latex': r'\frac{\frac{n \cdot k^{2} \cdot R}{2} - \sqrt{(\frac{n \cdot k^{2} \cdot R}{2})^{2} - 4 \cdot T^{2} '
              r'\cdot p^{2} \cdot L^{2} \cdot R^{2}}}{2 \cdot T \cdot p^{2} \cdot L^{2}}',
     'symbols': {'n': 'phases', 'k': 'per-phase torque constant, N m/A', 'R': 'phase resistance, ohm',
                 'T': 'load torque at the rotor, N m', 'p': 'electrical cycles per revolution',
                 'L': 'phase inductance, H'},
     'returns': 'w, rad/s', 'basis': 'eq-mech-shorted-winding-torque = T solved for w'},
    {'name': 'eq-mech-load-torque-at-rotor',
     'description': 'Torque a falling force F puts on a rotor turning G times per pulley turn through a pulley '
                    'of radius r and a mechanical advantage M: F r / (G M).',
     'latex': r'\frac{F \cdot r}{G \cdot M}',
     'symbols': {'F': 'falling weight, N', 'r': 'pulley pitch radius, m', 'G': 'rotor turns per pulley turn',
                 'M': 'mechanical advantage of the rope / belt'},
     'returns': 'T, N m', 'basis': 'virtual work, losses ignored (conservative: friction only helps)'},
    {'name': 'eq-mech-load-speed-from-rotor',
     'description': 'Load speed for a rotor speed w: w r / (G M).',
     'latex': r'\frac{w \cdot r}{G \cdot M}',
     'symbols': {'w': 'rotor speed, rad/s', 'r': 'pulley pitch radius, m', 'G': 'rotor turns per pulley turn',
                 'M': 'mechanical advantage'},
     'returns': 'v, m/s', 'basis': 'kinematics'},
    {'name': 'eq-mech-pm-gap-flux-pair',
     'description': 'Flux density across a gap s between two magnets of thickness h (one each side, on back '
                    'iron): B_r 2 h / (2 h + s). An upper bound: leakage and fringing lower it.',
     'latex': r'\frac{B \cdot 2 \cdot h}{2 \cdot h + s}',
     'symbols': {'B': 'remanence B_r, T', 'h': 'magnet thickness, mm', 's': 'total gap (disc + air), mm'},
     'returns': 'B_gap, T', 'basis': 'series magnetic circuit, recoil permeability 1, ideal back iron'},
    {'name': 'eq-mech-eddy-disc-damping',
     'description': 'Rotational damping of a conducting disc of thickness t passing magnet poles of total area A '
                    'at radius R, slow enough that its eddy currents do not push the field out: c = f g t B^2 A '
                    'R^2, f = the share of the induced current that closes usefully (return-path factor).',
     'latex': r'f \cdot g \cdot t \cdot B^{2} \cdot A \cdot R^{2}',
     'symbols': {'f': 'return-path factor', 'g': 'conductivity, S/m', 't': 'disc thickness, m',
                 'B': 'gap flux density, T', 'A': 'pole area, m^2', 'R': 'pole radius, m'},
     'returns': 'c, N m s/rad', 'basis': 'low magnetic Reynolds number eddy brake: J = g v B under the pole'},
    {'name': 'eq-mech-eddy-critical-speed',
     'description': 'Pole speed above which a disc\'s own eddy field pushes the magnet field out and the linear '
                    'law over-predicts: 2 / (u g t), u = mu_0.',
     'latex': r'\frac{2}{u \cdot g \cdot t}',
     'symbols': {'u': 'mu_0 = 4 pi 1e-7, H/m', 'g': 'conductivity, S/m', 't': 'disc thickness, m'},
     'returns': 'v_c, m/s', 'basis': 'magnetic Reynolds number u g t v / 2 = 1'},
    {'name': 'eq-mech-reflected-linear-damping',
     'description': 'Linear damping at the load of a rotational damping c_r on a rotor turning G times per '
                    'pulley turn: c_r (G M / r)^2.',
     'latex': r'c \cdot (\frac{G \cdot M}{r})^{2}',
     'symbols': {'c': 'rotational damping, N m s/rad', 'G': 'rotor turns per pulley turn',
                 'M': 'mechanical advantage', 'r': 'pulley pitch radius, m'},
     'returns': 'c_lin, N s/m', 'basis': 'virtual work'},
    # ---- horizontal transfer (mas-9) ------------------------------------------------------------------------------
    {'name': 'eq-mech-rolling-resistance-force',
     'description': 'Rolling resistance of wheels carrying a weight W: F = C_rr W.',
     'latex': r'c \cdot W', 'symbols': {'c': 'rolling resistance coefficient C_rr', 'W': 'weight carried, N'},
     'returns': 'F, N', 'basis': 'Wikipedia "Rolling resistance" (CC BY-SA 4.0)'},
    {'name': 'eq-mech-sliding-friction-force',
     'description': 'Force to slide a weight W on skids: F = mu W (static to break away, kinetic to keep going).',
     'latex': r'\mu \cdot W', 'symbols': {'mu': 'friction coefficient', 'W': 'weight carried, N'},
     'returns': 'F, N', 'basis': 'Coulomb friction'},
    {'name': 'eq-mech-move-force',
     'description': 'Force to move a mass m against a resistance R while accelerating at a: R + m a.',
     'latex': r'R + m \cdot a', 'symbols': {'R': 'resistance, N', 'm': 'mass, kg', 'a': 'acceleration, m/s^2'},
     'returns': 'F, N', 'basis': 'Newton'},
    {'name': 'eq-mech-move-time-trapezoid',
     'description': 'Time for a move of length x with top speed v and acceleration a (long enough to reach v): '
                    'x / v + v / a.',
     'latex': r'\frac{x}{v} + \frac{v}{a}',
     'symbols': {'x': 'travel, m', 'v': 'top speed, m/s', 'a': 'acceleration, m/s^2'},
     'returns': 't, s', 'basis': 'trapezoidal velocity profile'},
    {'name': 'eq-mech-drive-power',
     'description': 'Shaft power to push a force F at speed v through an efficiency eta: F v / eta.',
     'latex': r'\frac{F \cdot v}{\eta}', 'symbols': {'F': 'force, N', 'v': 'speed, m/s', 'eta': 'efficiency'},
     'returns': 'P, W', 'basis': 'power = force x speed'},
    # ---- drive sizing, distributed drives (mas-11, D-mas-19) -------------------------------------------------------
    {'name': 'eq-mech-screw-effective-radius',
     'description': 'Radius a screw of lead L acts at, for torque = force x radius: L / (2 pi).',
     'latex': r'\frac{L}{2 \cdot \pi}', 'symbols': {'L': 'lead, m'}, 'returns': 'r, m', 'basis': 'virtual work'},
    {'name': 'eq-mech-rotor-speed-from-load',
     'description': 'Rotor revolutions per second for a load speed v through a radius r, a mechanical advantage M '
                    'and a gear ratio G: v G M / (2 pi r).',
     'latex': r'\frac{v \cdot G \cdot M}{2 \cdot \pi \cdot r}',
     'symbols': {'v': 'load speed, m/s', 'G': 'rotor turns per drive turn', 'M': 'mechanical advantage',
                 'r': 'drive radius, m'},
     'returns': 'rps, 1/s', 'basis': 'kinematics'},
    {'name': 'eq-mech-ganged-torque',
     'description': 'Torque n motors ganged on one shaft deliver: n f T, with f the share derate (they never share '
                    'perfectly). (Not d: the LaTeX parser reads d next to cdot as a differential.)',
     'latex': r'n \cdot f \cdot T', 'symbols': {'n': 'motors', 'f': 'gang derate', 'T': 'one motor\'s torque, N m'},
     'returns': 'T_total, N m', 'basis': 'D-mas-19; d is a named knob until a test measures it'},
    {'name': 'eq-mech-unit-share-mass',
     'description': 'Mass the worst of u distributed lift units carries: m s / u, with s the worst-unit share '
                    'factor of a rigid platform.',
     'latex': r'\frac{m \cdot s}{u}', 'symbols': {'m': 'total mass, kg', 's': 'worst-unit share factor',
                                                  'u': 'units'},
     'returns': 'm_unit, kg', 'basis': 'D-mas-19; s is a named knob (statically indeterminate platforms)'},
    {'name': 'eq-mech-screw-critical-speed',
     'description': 'Whirling (critical) speed of a solid round screw of root diameter D and free length L: '
                    'b^2 D / (8 pi L^2) sqrt(E / rho), with b the end-fixity factor (pi pinned-pinned, 3.927 '
                    'fixed-pinned, 4.730 fixed-fixed).',
     'latex': r'\frac{b^{2} \cdot D}{8 \cdot \pi \cdot L^{2}} \cdot \sqrt{\frac{E}{\rho}}',
     'symbols': {'b': 'end-fixity factor', 'D': 'root diameter, m', 'L': 'free length, m',
                 'E': 'Young\'s modulus, Pa', 'rho': 'density, kg/m^3'},
     'returns': 'rps, 1/s', 'basis': 'Euler-Bernoulli beam first bending mode, I / A = D^2 / 16'},
    # ---- scissor lift (mas-12) ------------------------------------------------------------------------------------
    {'name': 'eq-mech-scissor-height',
     'description': 'Platform height of an n-stage scissor with arms of length L at angle t to the base: n L sin(t).',
     'latex': r'n \cdot L \cdot \sin(t)', 'symbols': {'n': 'stages', 'L': 'arm length (pivot to pivot), m',
                                                   't': 'arm angle to the base, rad'},
     'returns': 'h, m', 'basis': 'geometry'},
    {'name': 'eq-mech-scissor-actuator-force',
     'description': 'Horizontal force on the base slider holding a load W on an n-stage scissor at arm angle t '
                    '(virtual work, frictionless pivots, arm mass neglected): n W / tan(t). Peaks when closed.',
     'latex': r'\frac{n \cdot W}{\tan(t)}', 'symbols': {'n': 'stages', 'W': 'load on the platform, N',
                                                       't': 'arm angle to the base, rad'},
     'returns': 'F, N', 'basis': 'virtual work: F dx = W dh, x = L cos t, h = n L sin t'},
    {'name': 'eq-mech-scissor-lift-rate',
     'description': 'Platform speed from the base slider speed v at arm angle t: n v / tan(t).',
     'latex': r'\frac{n \cdot v}{\tan(t)}', 'symbols': {'n': 'stages', 'v': 'slider speed, m/s',
                                                       't': 'arm angle to the base, rad'},
     'returns': 'speed, m/s', 'basis': 'dh/dx = n cot t'},
    {'name': 'eq-mech-scissor-arm-moment',
     'description': 'Largest bending moment in a one-stage scissor arm (at the centre pin) carrying a platform load W '
                    'at arm angle t, arms of length L, load centred: W L cos(t) / 4 (statics of the crossed pair; '
                    'the centre pin then carries W / tan t, the fixed bottom pivot sqrt((W / tan t)^2 + (W / 2)^2)).',
     'latex': r'\frac{W \cdot L \cdot \cos(t)}{4}',
     'symbols': {'W': 'platform load, N', 'L': 'arm length, m', 't': 'arm angle, rad'}, 'returns': 'M, N m',
     'basis': 'free-body equilibrium of both arms (fixed bottom pivot, bottom slider pulled, top roller)'},
    {'name': 'eq-mech-scissor-arm-axial',
     'description': 'Compression along a one-stage scissor arm from its fixed bottom pivot (forces W / tan t across, '
                    'W / 2 up): W cos(t) / tan(t) + W sin(t) / 2.',
     'latex': r'\frac{W \cdot \cos(t)}{\tan(t)} + \frac{W \cdot \sin(t)}{2}',
     'symbols': {'W': 'platform load, N', 't': 'arm angle, rad'}, 'returns': 'P, N',
     'basis': 'pivot reaction projected on the arm axis'},
    {'name': 'eq-mech-euler-buckling-rect',
     'description': 'Euler buckling load of a pinned rectangular bar (thickness b, depth h) about its weak axis over '
                    'length L: pi^2 E b^3 h / (12 L^2).',
     'latex': r'\frac{\pi^{2} \cdot E \cdot b^{3} \cdot h}{12 \cdot L^{2}}',
     'symbols': {'E': 'Young\'s modulus, Pa', 'b': 'thickness, m', 'h': 'depth, m', 'L': 'pinned length, m'},
     'returns': 'P_cr, N', 'basis': 'Euler column, pinned-pinned, I = h b^3 / 12'},
    {'name': 'eq-mech-pin-double-shear-stress',
     'description': 'Mean shear stress in a pin of diameter D carrying F in double shear: 2 F / (pi D^2).',
     'latex': r'\frac{2 \cdot F}{\pi \cdot D^{2}}', 'symbols': {'F': 'pin load, N', 'D': 'pin diameter, m'},
     'returns': 'tau, Pa', 'basis': 'F shared by two shear planes of area pi D^2 / 4'},
    {'name': 'eq-mech-rect-bending-stress',
     'description': 'Peak bending stress of a rectangular bar (thickness b, depth h in the bending plane) under moment '
                    'M: 6 M / (b h^2).',
     'latex': r'\frac{6 \cdot M}{b \cdot h^{2}}',
     'symbols': {'M': 'moment, N m', 'b': 'thickness, m', 'h': 'depth, m'}, 'returns': 'sigma, Pa',
     'basis': 'elastic bending, section modulus b h^2 / 6'},
    {'name': 'eq-mech-screw-tension-capacity',
     'description': 'Axial load a screw carries at first yield of its root section: sigma pi D^2 / 4.',
     'latex': r'\frac{\sigma \cdot \pi \cdot D^{2}}{4}',
     'symbols': {'sigma': 'yield, Pa', 'D': 'root diameter, m'}, 'returns': 'F, N',
     'basis': 'uniform axial stress on the root circle (thread stress concentration not included)'},
    # ---- tension members (mas-2b) --------------------------------------------------------------------------------
    {'name': 'eq-mech-strand-tension',
     'description': 'Working tension of one strand when n strands (falls) share a mass m lifted against gravity g '
                    '(times sin of the incline) with acceleration a: m (g + a) / n.',
     'latex': r'\frac{m \cdot (g + a)}{n}',
     'symbols': {'m': 'mass carried, kg', 'g': 'gravity along the lift, m/s^2', 'a': 'peak acceleration, m/s^2',
                 'n': 'falls sharing the load'},
     'returns': 'T, N', 'basis': 'force balance on the moving block'},
    # ---- contact capacity (mas-2a) --------------------------------------------------------------------------------
    {'name': 'eq-mech-contact-modulus',
     'description': 'Combined contact modulus of two bodies: E* = 1 / ((1 - a^2) / E + (1 - b^2) / F), with a, b '
                    'their Poisson ratios and E, F their Young\'s moduli.',
     'latex': r'\frac{1}{\frac{1 - a^{2}}{E} + \frac{1 - b^{2}}{F}}',
     'symbols': {'a': 'Poisson ratio of body 1', 'E': 'Young\'s modulus of body 1, Pa',
                 'b': 'Poisson ratio of body 2', 'F': 'Young\'s modulus of body 2, Pa'},
     'returns': 'E*, Pa', 'basis': 'Hertz contact (Wikipedia "Contact mechanics", CC BY-SA 4.0)'},
    {'name': 'eq-mech-hertz-line-capacity',
     'description': 'Load a cylinder (radius R, contact length L) can press on a flat before first yield: peak '
                    'pressure sqrt(F E* / (pi L R)) reaches k sigma_y (k = 1.67, Tresca, line contact): '
                    'F = pi L R (k sigma)^2 / E*.',
     'latex': r'\frac{\pi \cdot L \cdot R \cdot (k \cdot \sigma)^{2}}{E}',
     'symbols': {'L': 'contact length (wheel width), m', 'R': 'effective radius, m', 'k': 'yield-onset factor',
                 'sigma': 'yield of the softer body, Pa', 'E': 'contact modulus E*, Pa'},
     'returns': 'F, N', 'basis': 'Hertz line contact; first yield below the surface at p0 = 1.67 sigma_y '
                                 '(Johnson, Contact Mechanics, 1985)'},
    {'name': 'eq-mech-hertz-point-capacity',
     'description': 'Load a sphere (radius R) can press on a flat before first yield: peak pressure (6 F E*^2 / '
                    '(pi^3 R^2))^(1/3) reaches k sigma_y (k = 1.60, point contact): F = pi^3 R^2 (k sigma)^3 / '
                    '(6 E*^2).',
     'latex': r'\frac{\pi^{3} \cdot R^{2} \cdot (k \cdot \sigma)^{3}}{6 \cdot E^{2}}',
     'symbols': {'R': 'effective radius, m', 'k': 'yield-onset factor', 'sigma': 'yield of the softer body, Pa',
                 'E': 'contact modulus E*, Pa'},
     'returns': 'F, N', 'basis': 'Hertz point contact; first yield at p0 = 1.60 sigma_y (Johnson 1985)'},
    {'name': 'eq-mech-vee-flank-load',
     'description': 'Normal load on each flank of a V-wheel (flank half-angle t) carrying a radial load F: '
                    'F / (2 sin t).',
     'latex': r'\frac{F}{2 \cdot \sin(t)}', 'symbols': {'F': 'radial load, N', 't': 'flank half-angle, rad'},
     'returns': 'N per flank, N', 'basis': 'force balance on two symmetric flanks'},
    {'name': 'eq-mech-bearing-pressure',
     'description': 'Mean pressure of a load W on a sliding or resting area A: W / A.',
     'latex': r'\frac{W}{A}', 'symbols': {'W': 'load, N', 'A': 'area, m^2'}, 'returns': 'p, Pa',
     'basis': 'definition'},
    # ---- lift routes (mas-6 / mas-10) ---------------------------------------------------------------------------
    {'name': 'eq-mech-lift-energy',
     'description': 'Work to raise a net weight through a height: E = m g h.',
     'latex': r'm \cdot g \cdot h', 'symbols': {'m': 'net lifted mass, kg', 'g': 'gravity, m/s^2', 'h': 'height, m'},
     'returns': 'E, J', 'basis': 'potential energy'},
    {'name': 'eq-mech-lift-time-power',
     'description': 'Time to deliver a work E through an efficiency eta from a shaft power P: t = E / (eta P). Force '
                    'is bought with time (D-mas-8).',
     'latex': r'\frac{E}{\eta \cdot P}', 'symbols': {'E': 'work at the load, J', 'eta': 'chain efficiency',
                                                     'P': 'continuous shaft power, W'},
     'returns': 't, s', 'basis': 'energy balance'},
    {'name': 'eq-mech-screw-lowering-work-ratio',
     'description': 'Work a motor must put in to drive a self-locking screw DOWN, per unit of load work released: '
                    '(mu\' - t) / (t (1 + mu\' t)), t = tan(lead angle). Positive only when the screw self-locks.',
     'latex': r'\frac{\mu - t}{t \cdot (1 + \mu \cdot t)}',
     'symbols': {'mu': "effective flank friction mu'", 't': 'tan(lead angle)'},
     'returns': 'ratio, dimensionless', 'basis': 'power-screw lowering torque T = W d_m / 2 (mu\' - t) / (1 + mu\' t)'},
    {'name': 'eq-mech-tackle-efficiency',
     'description': 'Efficiency of a rope or belt passing n sheaves, each passing at efficiency q: q^n.',
     'latex': r'q^{n}', 'symbols': {'q': 'efficiency per sheave pass', 'n': 'sheave passes'},
     'returns': 'eta, dimensionless', 'basis': 'losses compound per pass'},
    {'name': 'eq-mech-limiter-damping',
     'description': 'Damping a speed limiter needs so a net weight descends no faster than v: c = m g / v.',
     'latex': r'\frac{m \cdot g}{v}', 'symbols': {'m': 'net falling mass, kg', 'g': 'gravity, m/s^2',
                                                   'v': 'speed limit, m/s'},
     'returns': 'c, N s/m', 'basis': 'terminal speed of a viscous (speed-proportional) brake: c v = m g'},
    {'name': 'eq-mech-catch-energy-limited',
     'description': 'Energy a lock and its absorber take when catching a load already limited to speed v, over the '
                    'absorber stroke s: E = m v^2 / 2 + m g s.',
     'latex': r'\frac{m \cdot v^{2}}{2} + m \cdot g \cdot s',
     'symbols': {'m': 'falling mass, kg', 'v': 'limited speed, m/s', 'g': 'gravity, m/s^2',
                 's': 'absorber stroke, m'},
     'returns': 'E, J', 'basis': 'kinetic + potential energy over the stroke'},
]

_BY_NAME = {e['name']: e for e in SEED_AXIS_EQUATIONS}

SEED_AXIS_EQUATION_ROWS = [
    {'name': e['name'], 'description': e['description'], 'source_class': 'PartArchetypeDefinition',
     'definition': json.dumps({
         'latexExpression': e['latex'], 'operationType': 'evaluate',
         'variableBindings': [{'symbol': s, 'source': {'type': 'runtime'}, 'meaning': meaning}
                              for s, meaning in e['symbols'].items()],
         'resultSpec': {'type': 'scalar'}, 'returns': e['returns'], 'basis': e['basis'], 'provenance': PROV}),
     '_converge': ('description', 'definition')}
    for e in SEED_AXIS_EQUATIONS]

_COMPILED = {}


def _latex(name, manager=None):
    """the live row's LaTeX when the instance holds one (an edit takes effect without a deploy), else the seed's"""
    for row in ((getattr(manager, 'objectTables', None) or {}).get('EquationDefinition') or {}).values():
        if (row.get('name') if isinstance(row, dict) else getattr(row, 'name', '')) == name:
            raw = row.get('definition') if isinstance(row, dict) else getattr(row, 'definition', '')
            try:
                lx = json.loads(raw or '{}').get('latexExpression')
            except (TypeError, ValueError):
                lx = None
            if lx:
                return lx
    if name not in _BY_NAME:
        raise KeyError('no axis equation named %r' % name)
    return _BY_NAME[name]['latex']


def eq(name, manager=None, **bindings):
    """evaluate one equation row to a float (pi bound automatically), compiled once per LaTeX text"""
    lx = _latex(name, manager)
    args = tuple(sorted(bindings))
    key = (lx, args)
    if key not in _COMPILED:
        import sympy
        from polariNoCode.equation_executor import _parse_latex_to_sympy
        expr = _parse_latex_to_sympy(lx)
        syms = {str(s): s for s in expr.free_symbols}
        if 'pi' in syms:
            expr = expr.subs(syms.pop('pi'), sympy.pi)
        missing = set(syms) - set(args)
        if missing:
            raise KeyError('%s needs %s' % (name, sorted(missing)))
        _COMPILED[key] = sympy.lambdify([sympy.Symbol(a) for a in args], expr, modules='math')
    return float(_COMPILED[key](*[bindings[a] for a in args]))
