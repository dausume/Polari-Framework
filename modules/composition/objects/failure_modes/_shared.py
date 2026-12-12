"""@module composition.objects.failure_modes._shared — what the failure_modes row classes share (constants, seeds, helpers); split from failure_modes_basis.py (sap-2c)."""

LOCI = ('interface', 'bulk', 'element')   # element: a schematic element / system fault (arc mfd, D-mfd-2)
PROV = 'arch-2'
SEED_FAILURE_MODES = [
    # ----- interface locus (die with the interface) -----
    {'name': 'fm-fretting', 'display_name': 'Fretting wear',
     'domain': 'mechanical', 'locus': 'interface',
     'summary': 'micro-slip at a loaded interface wears both faces; '
                'a clock runs 3.2e8 cycles, so any interface that '
                'can micro-move, will',
     'equation_ref': 'eq-archard-wear-volume',
     'evidence_note': 'debris/polish at the contact after a soak '
                      'run; Archard k spans six orders, so evaluate '
                      'a band',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-turn-to-turn-abrasion',
     'display_name': 'Turn-to-turn / crossover abrasion',
     'domain': 'mechanical', 'locus': 'interface',
     'summary': 'adjacent winding turns rub where they cross; '
                'insulation is the wear part and a worn crossing is '
                'a shorted turn',
     'equation_ref': '',
     'evidence_note': 'megger/continuity after vibration soak; '
                      'NOT MODELLED — named gap',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-fastener-back-out',
     'display_name': 'Fastener loosening / back-out',
     'domain': 'mechanical', 'locus': 'interface',
     'summary': 'cyclic load walks a threaded fastener out; preload '
                'decays and the joint goes loose before anything '
                'breaks',
     'equation_ref': '',
     'evidence_note': 'witness-mark rotation after cycling; '
                      'NOT MODELLED — named gap',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-preload-loss',
     'display_name': 'Joint preload loss (settlement/creep)',
     'domain': 'mechanical', 'locus': 'interface',
     'summary': 'embedding and creep relax the clamp; a joint that '
                'was tight ships loose',
     'equation_ref': '',
     'evidence_note': 'retorque check after thermal cycles; '
                      'NOT MODELLED — named gap',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-interface-friction-drag',
     'display_name': 'Interface friction drag',
     'domain': 'mechanical', 'locus': 'interface',
     'summary': 'a separable interface that moves in service costs '
                'torque budget; in a clock-scale machine friction '
                'is a first-order term, not a loss factor',
     'equation_ref': '',
     'evidence_note': 'free-run coast-down vs bound build',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    # ----- bulk locus (what promotion buys them with) -----
    {'name': 'fm-brittle-fracture',
     'display_name': 'Brittle fracture (worst-flaw)',
     'domain': 'mechanical', 'locus': 'bulk',
     'summary': 'a brittle body fails from its WORST FLAW, so the '
                'mean strength is never the design number',
     'equation_ref': 'eq-weibull-survival-derate',
     'evidence_note': 'Weibull modulus from a bend-bar batch',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-subcritical-crack-growth',
     'display_name': 'Subcritical crack growth (static fatigue)',
     'domain': 'mechanical', 'locus': 'bulk',
     'summary': 'cracks grow below critical load; the exponent is '
                'why small margin changes move life by orders',
     'equation_ref': 'eq-scg-life-cycles',
     'evidence_note': 'life at two stress levels brackets n',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-archard-wear',
     'display_name': 'Sliding wear (Archard)',
     'domain': 'mechanical', 'locus': 'bulk',
     'summary': 'a sliding face loses volume with load and '
                'distance; hardness resists it',
     'equation_ref': 'eq-archard-wear-volume',
     'evidence_note': 'profilometry after distance; k is a BAND',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-potted-winding-crack-short',
     'display_name': 'Potting crack → winding short',
     'domain': 'intersectional', 'locus': 'bulk',
     'summary': 'the promoted coil\'s own mode: sol-gel silica is '
                'brittle, a crack propagates through insulation it '
                'is bonded to, and a crack in a potted winding is a '
                'short. This is exactly what the bound stator '
                'traded fretting for',
     'equation_ref': '',
     'evidence_note': 'bend a dipped sample round a 3 mm former — '
                      'the one-afternoon test (mag-24)',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
    {'name': 'fm-bond-line-shear',
     'display_name': 'Adhesive bond line fails in shear',
     'domain': 'mechanical', 'locus': 'interface',
     'summary': 'THE MODE A BONDED PROMOTION KEEPS. A mold-fused '
                'boundary has no interface left to fail — a bonded '
                'one does: the adhesive layer carries the torque '
                'in shear, and it is the weakest material in the '
                'stack even when both parts it joins are strong. '
                'M2\'s magnet ring is bonded to its carrier '
                '(ifm2-ring-carrier), so this is the price of '
                'joining two materials that cannot be poured '
                'together',
     'equation_ref': '',
     'evidence_note': 'bond one ring to one carrier and twist it '
                      'off on the shaft: the torque it takes IS '
                      'the measurement, and it must beat the '
                      'motor\'s pull-out torque with margin',
     'is_prior': True, 'provenance_id': PROV,
     'notes': 'm2-4 named this mode on the interface row before a '
              'FailureModeDefinition existed for it — the marker '
              'layer reported it as modeRowsMissing, which is the '
              'gap-naming machinery catching its own author.'},
    {'name': 'fm-thermal-mismatch-stress',
     'display_name': 'Thermal-expansion mismatch → internal stress',
     'domain': 'thermal', 'locus': 'bulk',
     'summary': 'what WAS an interface clearance becomes locked-in '
                'residual stress after promotion; the mismatch does '
                'not go away, it changes address',
     'equation_ref': '',
     'evidence_note': 'thermal-cycle a promoted sample, look for '
                      'crazing at material boundaries',
     'is_prior': True, 'provenance_id': PROV, 'notes': ''},
]

# ----- element locus: system-level mechanical faults (arc mfd, D-mfd-2, Dustin 2026-12-11). Each is decided at design
# time by an existing analysis (named in evidence_note); equation_ref '' = no single equation row, not "not modelled".
def _el(slug, display, summary, evaluated_by, evidence):
    return {'name': 'fm-mech-' + slug, 'display_name': display, 'domain': 'mechanical', 'locus': 'element',
            'summary': summary, 'equation_ref': '',
            'evidence_note': 'design time: %s. Running machine: %s' % (evaluated_by, evidence),
            'is_prior': True, 'provenance_id': 'mfd-1', 'notes': 'arc mfd rules raise it (mech_faults)'}


SEED_FAILURE_MODES += [
    _el('stall', 'Drive stall', 'the drive cannot deliver the force or torque the load needs, at low speed or above '
        'a speed on its torque-speed curve', 'mech-axis-drivetrain-check (curve x transmission)',
        'commanded motion with no motion: encoder / following error, current at limit'),
    _el('lost-steps', 'Stepper loses steps', 'the rotor falls out of sync with the commanded steps; position is lost '
        'silently on open loop', 'mech-network-simulate (following error past the sync limit)',
        'position check against a reference (home, encoder) disagrees'),
    _el('resonance', 'Ringing / resonance', 'the structure or drive keeps oscillating after a move, or is driven near '
        'an own frequency', 'mech-network-simulate ringing; modal analysis (arc mfd, later)',
        'vibration / noise, settle time, surface marks'),
    _el('back-drive', 'Back-drive / load falls unpowered', 'gravity or a stored load drives the transmission '
        'backwards when the motor is not holding', 'mech-axis-drivetrain-check (vertical, back-drivable drive)',
        'axis drops on power loss or e-stop'),
    _el('jam', 'Jam', 'the motion is blocked by an obstruction, debris or binding', 'not yet modelled (fault '
        'injection, mfd-5)', 'force / current spike with no motion'),
    _el('over-travel', 'Over-travel', 'a moving part runs past its allowed range into a stop or another part',
        'motion-case joint limits (mech motion engine)', 'limit switch, crash into a hard stop'),
    _el('over-closure', 'Over-closure', 'a press or clamp closes past its set gap or load (double feed, wrong '
        'setting, control fault)', 'press test case (mfd-4)', 'load cell or stroke past its set point'),
    _el('overload', 'Overload', 'a member carries more than its capacity', 'part / panel / frame checks '
        '(part-requirements, frame checks)', 'strain, permanent set, cracks'),
    _el('overheat', 'Overheat', 'a part runs past a temperature limit (motor windings, platens, process limits)',
        'thermal checks (solenoid thermal limit, process limit rows)', 'temperature sensor, thermal cutout trip'),
    # arc tsc (2026-12-12): the cold side of a temperature window, and a fit closed by expansion
    _el('under-temperature', 'Under temperature', 'a part is used below the low end of its required window (a cell '
        'charged below its charge range, grease or a seal below its range)', 'tsc-solve (thermal schematic windows)',
        'temperature sensor below the window; charger refusing or derating'),
    _el('thermal-fit-closure', 'Fit closed by thermal expansion', 'two parts with different expansion or temperature '
        'close a running clearance (binding, seizure) or open it past the allowed play', 'tsc-solve (cte-clearance '
        'windows from the core materials)', 'friction / current rising with temperature; play growing when cold'),
    _el('buckling', 'Buckling', 'a slender member in compression loses stability', 'mech-screw-axis-check '
        '(Euler with end fixity)', 'bow, sudden collapse'),
    _el('whirl', 'Shaft whirl', 'a rotating slender shaft is spun near its first critical speed',
        'mech-screw-axis-check (critical speed)', 'vibration rising with speed'),
    _el('over-pressure', 'Over-pressure', 'a hydraulic or pneumatic circuit rises past the rating of its weakest part',
        'mpress-check relief / cylinders / gauge', 'pressure gauge or transducer past the set point; relief venting'),
    _el('hose-burst', 'Hose or fitting burst', 'a hose assembly fails at its burst pressure (4 x working by rating '
        'practice) or from heat, kinking or age', 'mpress-check hose', 'oil spray, sudden pressure loss'),
    _el('pressure-decay', 'Held pressure drifts', 'a held hydraulic pressure falls (leakage, oil cooling) or rises '
        '(oil warming) during a long hold', 'mpress-check oil_thermal', 'pressure trend over the hold'),
    _el('steam-blow', 'Steam blow-out at opening', 'steam trapped in a hot-pressed mat bursts the panel or vents '
        'violently when the press opens', 'mpress-check steam (degas and opening practice)',
        'blisters, delamination, a bang at opening'),
    _el('platen-tilt', 'Platen tilt', 'an off-centre or uneven load tilts the moving platen; the tilt loads guides or '
        'cylinders sideways', 'mpress-check eccentric_load', 'thickness wedge across the panel; scored cylinder rods'),
    _el('operator-overexertion', 'Operator overexertion', 'a hand-driven step needs more force or more repetitions '
        'than a person can safely give', 'mpress-check hand_force / hand_strokes (push / pull guidelines)',
        'strain, skipped strokes, an unfinished press cycle'),
    _el('guard-misses', 'Protection does not act', 'a fitted guard trips in normal running, trips after the member '
        'it protects, or trips without stopping the machine', 'mpr-guard-check / mpr-path-check',
        'damage behind a guard that did not trip; repeated nuisance trips'),
]
