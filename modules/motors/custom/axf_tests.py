"""
@module motors.custom.axf_tests

Arc axf: the low-tech test plan that lets an axial-flux model card leave 'model-not-measured', and the comparison of
a card against measured runs. Tests are MotorVerificationRun rows: kind 'planned' (written here, with the procedure,
the instruments and the card's prediction) and kind 'measured' (entered by whoever runs the test, result_json holding
the measured value under the same key).

The four tests need only a drill, a multimeter, a phone tachometer (or a strobe), a lever, a luggage scale and a
thermometer, so any maker space can run them:
- back-EMF constant k: spin the motor open-circuit with a drill, read one phase's AC voltage (RMS) and the speed;
  k = sqrt(2) V_rms / w (V s/rad = N m/A).
- phase resistance R at a stated temperature (multimeter, 4-wire if R < 1 ohm).
- holding torque at rated current: both phases on (DC, rated current), a lever of known length on the shaft, the
  luggage scale pulling at right angles until the rotor slips; T = F L.
- temperature rise at rated current: all phases on (DC), still air, until the winding temperature stops rising (or
  by resistance: dT = (R_hot / R_cold - 1) / 0.00393); compares with the card's assumed cooling.
A measured value within +-15 % of the prediction counts as agreeing (BAND).
"""
import json

BAND = 0.15
TESTS = (
    ('back-emf', 'torque_constant_nm_a', 'N m/A (= V s/rad)',
     'Open circuit. Spin the shaft with a drill (chuck on the shaft, or a rubber wheel on a rotor rim) at a steady '
     'speed. Read one phase\'s AC voltage (multimeter, RMS) and the shaft speed (phone tachometer app or strobe). '
     'k = sqrt(2) V_rms / (2 pi rev/s). Repeat at three speeds; k should not change with speed.',
     ['drill', 'multimeter (AC volts)', 'phone tachometer or strobe']),
    ('resistance', 'phase_resistance_ohm', 'ohm at 20 C',
     'Motor at room temperature for an hour. Multimeter across each phase\'s two leads; note the room temperature '
     'and correct to 20 C with R20 = R / (1 + 0.00393 (T - 20)).', ['multimeter', 'thermometer']),
    ('holding-torque', 'holding_torque_nm', 'N m',
     'Both phases at the rated DC current (bench supply or the driver at standstill). Clamp a lever of known length '
     'to the shaft; pull its end at right angles with a luggage scale until the rotor slips. T = F x L. Repeat at '
     'four rotor positions; report the lowest.', ['bench supply or driver', 'lever', 'luggage scale', 'ruler']),
    ('temperature-rise', 'temp_rise_k_at_rated', 'K',
     'All phases at the rated DC current, still air, room temperature noted. Measure until the winding temperature '
     'stops rising (or from resistance: dT = (R_hot / R_cold - 1) / 0.00393). Predicted: the card\'s winding limit '
     'minus ambient, from the assumed cooling coefficient.', ['bench supply or driver', 'thermometer or multimeter']),
)


TESTS_RELUCTANCE = (
    ('inductance-aligned', 'aligned_inductance_mh', 'mH',
     'Rotor locked with a segment centred under the phase\'s teeth. Measure the phase inductance with an LCR meter '
     'at 100 Hz to 1 kHz, or apply a low AC voltage (a small mains transformer, fused) and read V and I: '
     'L = sqrt((V / I)^2 - R^2) / (2 pi f).', ['LCR meter, or transformer + two multimeters']),
    ('inductance-unaligned', 'unaligned_inductance_mh', 'mH',
     'As the aligned test with the rotor turned half a rotor pole pitch (segments midway between the phase\'s '
     'teeth). The aligned / unaligned ratio is what makes the torque.', ['LCR meter, or transformer + two multimeters']),
) + tuple(t for t in TESTS if t[0] != 'back-emf')


def _tests(card):
    return TESTS_RELUCTANCE if card.get('force_principle') == 'reluctance' else TESTS


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values())


def _g(r, k, d=None):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _predicted(card, key):
    if key == 'temp_rise_k_at_rated':
        return round(card.get('t_winding_max_c', 50.0) - card.get('t_ambient_c', 25.0), 2)
    return card.get(key if key != 'phase_resistance_ohm' else 'phase_resistance_ohm_20c')


def plan_tests(manager, card):
    """write (or refresh) the four planned MotorVerificationRun rows for a card's design"""
    from motors.objects.motor.MotorVerificationRun import MotorVerificationRun
    out = []
    for slug, key, unit, how, tools in _tests(card):
        name = 'axf-test-%s-%s' % (card['design'].replace('axf-', '', 1), slug)
        inputs = dict(test=slug, quantity=key, unit=unit, predicted=_predicted(card, key), band=BAND,
                      procedure=how, instruments=tools, model_ref=card['model_ref'],
                      enter_result_as={'kind': 'measured', 'result_json': {key: '<value>', 'notes': '<conditions>'}})
        row = next((r for r in _rows(manager, 'MotorVerificationRun') if _g(r, 'name') == name), None)
        if row is None:
            MotorVerificationRun(manager=manager, name=name, design_ref=card['design'], kind='planned',
                                 inputs_json=json.dumps(inputs), result_json='{}',
                                 notes='arc axf: planned test; a measured run is a new row of kind measured')
            out.append((name, 'created'))
        elif _g(row, 'kind') == 'planned':
            row.inputs_json = json.dumps(inputs)
            out.append((name, 'updated'))
        else:
            out.append((name, 'kept (%s)' % _g(row, 'kind')))
    return out


def compare_measured(manager, card):
    """measured MotorVerificationRun rows of this design vs the card: per quantity the latest measured value, the
    prediction and whether it lies in the band. -> (status, comparisons)"""
    keys = {t[1]: t[0] for t in _tests(card)}
    found = {}
    for r in _rows(manager, 'MotorVerificationRun'):
        if _g(r, 'design_ref') != card['design'] or _g(r, 'kind') != 'measured':
            continue
        try:
            res = json.loads(_g(r, 'result_json') or '{}')
        except ValueError:
            continue
        for k in keys:
            if isinstance(res.get(k), (int, float)):
                found[k] = (float(res[k]), _g(r, 'name'))
    comps = []
    for k, (val, run) in sorted(found.items()):
        pred = _predicted(card, k)
        ok = bool(pred) and abs(val - pred) <= BAND * abs(pred)
        comps.append(dict(quantity=k, measured=val, predicted=pred, run=run, agrees=ok,
                          ratio=round(val / pred, 3) if pred else None))
    if not comps:
        return 'model-not-measured', comps
    if any(not c['agrees'] for c in comps):
        return 'model-contradicted-by-test', comps
    if {'torque_constant_nm_a', 'phase_resistance_ohm'} <= {c['quantity'] for c in comps}:
        return 'model-checked-against-test', comps
    return 'model-partly-checked', comps


def axf_test_plan(manager, design='', **_):
    """analysis motors-axf-test-plan: compute the design's card (PM: FEM-corrected; SRM: axf-5), write its planned tests and
    compare any measured runs"""
    from motors.custom.axial_flux import axf_pm_card
    from motors.custom.axf_srm import TOPOLOGY as SRM_TOPOLOGY, axf_srm_card
    d = next((r for r in ((getattr(manager, 'objectTables', None) or {}).get('MotorDesignDefinition') or {}).values()
              if _g(r, 'name') == (design or 'axf-v1909-n50-2ph')), None)
    if d is not None and _g(d, 'topology') == SRM_TOPOLOGY:
        card = axf_srm_card(manager, design=design, write='yes')
    else:
        card = axf_pm_card(manager, design=design or 'axf-v1909-n50-2ph', write='yes')
    if 'error' in card:
        return card
    return dict(design=card['design'], card=card.get('row'), status=card.get('status'),
                planned=plan_tests(manager, card), comparisons=card.get('measured', []))
