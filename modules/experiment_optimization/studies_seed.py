"""
@module experiment_optimization.studies_seed

Seed rows of the studies (arc std): approaches, measures, the one-place boundary studies, and the studies of the night of 2026-12-30/31 that were run by scripts, entered with every try, void ones included. Data only; put together in
experiment_optimization_seed.
"""
import json

PROV = 'std-1'


def _r(**k):
    return dict({a: json.dumps(b) if a.endswith('_json') else b for a, b in k.items()}, is_prior=True, provenance_id=PROV)


APPROACHES = [
    _r(name='cases', display_name='Named cases', kind='cases', fits_when='a few combinations are worth knowing by themselves', cannot_show='what lies between them', cost='one run a case'),
    _r(name='grid', display_name='Full grid', kind='grid', fits_when='two or three choices with few values, runs are cheap', cannot_show='anything finer than its steps', cost='the product of all values'),
    _r(name='edge', display_name='Edge by halving', kind='edge', fits_when='one number, passing at its low end, and failing stays failing beyond some value', cannot_show='an island: that it passes again farther out; it takes one edge for granted', cost='two runs and one for each halving'),
    _r(name='one-at-a-time', display_name='One change at a time', kind='other', fits_when='a design is corrected step by step and each step follows from the last', cannot_show='two changes that only help together', cost='one run a step'),
    _r(name='space-edges', display_name='Design space, breaking edges', kind='other', engine_ref='design-space-step', fits_when='several numbers at once, and which failure comes first matters', cannot_show='the best design; it shows where designs break', cost='hundreds of cheap evaluations'),
    _r(name='campaign', display_name='Generated campaign with corners', kind='other', engine_ref='ExperimentCampaign', fits_when='many choices, gates that rule most out before a costly run', cannot_show='designs its choices do not contain', cost='a screen, then the costly run for the leaders'),
    _r(name='baybe', display_name='Bayesian next best try', kind='other', engine_ref='exo-recommend', fits_when='each try is dear, real experiments above all', cannot_show='that nothing better exists', cost='few tries, an engine that is not everywhere'),
    _r(name='replay-in-detail', display_name='The same case in a finer model', kind='other', fits_when='a simple model gave the answer and something rests on it', cannot_show='other cases', cost='one dear run a case')]

_KIT, _PLAN, _MOTOR = 'kit-storage-search', 'mech-arm-drive-plan', 'motors-engine-motor'
MEASURES = [
    _r(name='usd-total', display_name='Cost of material', unit='USD', better='less', where_json={_KIT: 'total_usd'}),
    _r(name='bench-width', display_name='Length of the bench', unit='mm', better='less', where_json={_KIT: 'best.outer_mm.0'}),
    _r(name='weight-total', display_name='Whole weight', unit='kg', better='less', where_json={_KIT: 'best.total_kg'}),
    _r(name='motors', display_name='Motors in the drives', unit='', better='less', where_json={_PLAN: 'totals.motors'}),
    _r(name='drives-weight', display_name='Weight of the drives', unit='kg', better='less', where_json={_PLAN: 'totals.drive_mass_kg'}),
    _r(name='least-margin', display_name='Least margin over what is asked', unit='', better='more', where_json={}),
    _r(name='motor-weight', display_name='Weight of the motor', unit='kg', better='less', where_json={_MOTOR: 'masses.active_kg'}),
    _r(name='hold-torque', display_name='Torque held standing, worst angle', unit='N m', better='more', where_json={_MOTOR: 'hold.hold_torque_worst_nm'})]

_V, _A = (lambda n: dict(parts_list='voron-0.2', kits=n)), (lambda n: dict(parts_list='openarm-own-a', kits=n))
_mix = lambda *p: json.dumps(list(p))                                                    # noqa: E731
_PASS = dict(path='verdict', **{'is': ['found']})
STUDIES = [
    _r(name='one-place-vorons-one-arm', question='For how many Voron 0.2 can one bench with one arm hold everything?', kind='boundary', serves='how far one place goes (track 1 of arc ssa)', subject_refs_json=['voron-0.2', 'openarm-own-a'], approach_ref='edge', analysis_ref=_KIT,
       fixed_json=dict(parts_list='voron-0.2', arms=1), axes_json=[dict(param='kits', low=1, high=17, step=1)], measure_refs_json=['usd-total', 'bench-width', 'weight-total'], passes_json=_PASS, reason_path='decided.0', state='open'),
    _r(name='one-place-own-arms-one-arm', question='For how many of our own arms can one bench with one arm hold everything?', kind='boundary', serves='how far one place goes (track 1 of arc ssa)', subject_refs_json=['openarm-own-a'], approach_ref='edge', analysis_ref=_KIT,
       fixed_json=dict(parts_list='openarm-own-a', arms=1), axes_json=[dict(param='kits', low=1, high=9, step=1)], measure_refs_json=['usd-total', 'bench-width', 'weight-total'], passes_json=_PASS, reason_path='decided.0', state='open'),
    _r(name='one-place-mixes', question='Which mixes of printers and arms still fit one place?', kind='boundary', serves='how far one place goes; test data for every other approach', subject_refs_json=['voron-0.2', 'openarm-own-a'], approach_ref='cases', analysis_ref=_KIT,
       cases_json=[dict(label=t, params=dict(products_json=_mix(*p), arms=a)) for t, p, a in (('1 Voron, 1 own arm, one arm', (_V(1), _A(1)), 1), ('2 Vorons, 1 own arm, one arm', (_V(2), _A(1)), 1), ('5 Vorons, 1 own arm, one arm', (_V(5), _A(1)), 1),
                                                                                       ('5 Vorons, 2 own arms, two arms', (_V(5), _A(2)), 2), ('10 Vorons, 4 own arms, two arms', (_V(10), _A(4)), 2))],
       measure_refs_json=['usd-total', 'bench-width', 'weight-total'], passes_json=_PASS, reason_path='decided.0', state='open'),
    _r(name='arm-drives-true-weights', question='With how many motors do our drives carry the four-joint OpenArm and 1 kg?', kind='check', serves='build arm-openarm-a-rods', subject_refs_json=['arm-openarm-a-rods', 'openarm-own-a'], approach_ref='one-at-a-time',
       measure_refs_json=['motors', 'drives-weight', 'least-margin'], state='done'),
    _r(name='wrist-motor-size', question='How small may the motor of the wrist be?', kind='sensitivity', serves='weight at the end of the arm', subject_refs_json=['srx6-srm-axial-torque-s1', 'majd-openarm-a-rods-joint6'], approach_ref='one-at-a-time', measure_refs_json=['motor-weight', 'hold-torque'],
       follows_ref='arm-drives-true-weights', state='done')]


def _try(study, n, label, status, measures, params=None, void='', analysis='', reasons=None, ref=''):
    return _r(name='try:%s:%s' % (study, n), study_ref=study, label=label, analysis_ref=analysis, params_json=params or {}, inputs_key='entered-' + n, status=status, reasons_json=reasons or {}, measures_json=measures, evidence='simulated', result_ref=ref, void=bool(void), void_reason=void,
              ran_at='2026-12-31')


_a = lambda m, kg, least: {'motors': m, 'drives-weight': kg, 'least-margin': least}      # noqa: E731
_LIGHT = 'the drives were weighed without plates, rods, shafts, bearings and boards: about 4 kg too light'
_AD, _WM = 'arm-drives-true-weights', 'wrist-motor-size'
TRIES = [
    _try(_AD, 'A3', 'no long cords, brackets not weighed', 'passes', _a(6, 8.85, 1.381), void=_LIGHT + '; brackets and joint ends missing', analysis=_PLAN),
    _try(_AD, 'A5', 'forearm counted on top of the maker\'s pieces', 'passes', _a(8, 11.45, 1.506), void='counts pieces twice; ' + _LIGHT, analysis=_PLAN),
    _try(_AD, 'A6', 'the maker\'s pieces taken off', 'passes', _a(6, 8.92, 1.321), void='joint ends not weighed; ' + _LIGHT, analysis=_PLAN),
    _try(_AD, 'A7', 'joint ends of aluminium', 'passes', _a(8, 11.51, 1.484), void=_LIGHT, analysis=_PLAN),
    _try(_AD, 'A8', 'joint ends of steel', 'passes', _a(8, 11.52, 1.476), void=_LIGHT, analysis=_PLAN),
    _try(_AD, 'A9', 'speed reached in 1.7 s instead of 1.5', 'passes', _a(6, 8.97, 1.351), void=_LIGHT, analysis=_PLAN),
    _try(_AD, 'A10', 'whole units weighed, speed reached in 2.0 s', 'passes', _a(6, 9.06, 1.367), analysis=_PLAN),
    _try(_AD, 'B7w', 'seven driven joints, whole units', 'passes', _a(19, 38.95, 1.458), analysis=_PLAN),
    *[_try(_WM, n, t, s, {'motor-weight': kg, 'hold-torque': h}, params=p, reasons=r, analysis=_MOTOR) for n, t, s, kg, h, p, r in (
        ('1.0', 'as it is, 97 mm', 'passes', 1.214, 0.0763, dict(scale=1.0, wire_awg=22), None), ('0.8', '0.8 of the size, 80 mm', 'passes', 0.6085, 0.02436, dict(scale=0.8, wire_awg=22), None),
        ('0.7', '0.7, 71.5 mm', 'fails', 0.3962, 0.0107, dict(scale=0.7, wire_awg=22), {'holds 1.2 N m at the wrist with the gears it has, 1.71 are asked': 1}), ('0.7-24', '0.7 with thinner wire', 'fails', 0.3996, 0.01177, dict(scale=0.7, wire_awg=24), {'holds 1.3 N m at the wrist with the gears it has, 1.71 are asked': 1}),
        ('0.6', '0.6, 63 mm', 'fails', 0.2483, 0.003855, dict(scale=0.6, wire_awg=22), {'holds 0.4 N m at the wrist with the gears it has, 1.71 are asked': 1}))]]
FINDINGS = [
    _r(name='find:one-place:no-storage-limit', study_ref='one-place-vorons-one-arm', statement='Room for the parts does not limit one place: the search had stopped at four cabinets, a limit meant for the small-shelf material study only. Without it one bench holds the parts of 30 Voron 0.2 (6.1 m, 1755 USD), '
       'of 20 own arms (6.7 m, 1323 USD) and of 10 Vorons with 4 own arms (5.1 m, 1156 USD). What limits it is reach: with 10 Vorons one arm on the top gets to at most 2 of 24 drawer fronts, at most 8 when it rides a rail along the bench; with 30, 2 and 20 of 67. An upper bound: straight lines, shoulder 400 over the top.', sure='computed', changed='knob cabinets is open; a search that finds nothing now says what decided and whether a limit of its own was met', try_refs_json=[]),
    _r(name='find:one-place:ten-vorons', study_ref='one-place-vorons-one-arm', statement='One bench with one arm holds the parts of 10 Voron 0.2, 2.4 m long, 646 USD of sheet and trays; at 11 no size tried passes.', sure='computed', changed='', try_refs_json=[], replaced_by_ref='find:one-place:no-storage-limit'),
    _r(name='find:one-place:six-arms', study_ref='one-place-own-arms-one-arm', statement='One bench with one arm holds the parts of 6 of our own arms, 2.1 m long, 458 USD of sheet and trays; at 7 no size tried passes.', sure='computed', changed='', try_refs_json=[], replaced_by_ref='find:one-place:no-storage-limit'),
    _r(name='find:one-place:mixes', study_ref='one-place-mixes', statement='5 Vorons and 1 own arm fit one place with one arm (549 USD, 2.4 m); 5 and 2 with two arms at the bench do not. Whether the second lot of parts or the second arm at the bench decides is open.', sure='computed', changed='', try_refs_json=[], replaced_by_ref='find:one-place:no-storage-limit'),
    _r(name='find:arm-drives:six-motors', study_ref=_AD, statement='Six motors carry the four-joint arm and 1 kg when it takes 2.0 s to reach its speed.', try_refs_json=['try:%s:A10' % _AD], sure='computed', changed='task mat-assembly-move-gentle; rows openarm-a-rods; the brackets stay as drawn'),
    _r(name='find:arm-drives:not-seven', study_ref=_AD, statement='Seven driven joints want 19 motors and 39 kg of drives for 1 kg: not a way to go with this motor.', try_refs_json=['try:%s:B7w' % _AD], sure='computed', changed='benches default to the four-joint arm; the seven-joint one is kept as a variant'),
    _r(name='find:arm-drives:weigh-whole', study_ref=_AD, statement='A drive weighs about 1 kg more than its motor and gears; every plan that left this out was wrong.', try_refs_json=['try:%s:%s' % (_AD, n) for n in ('A3', 'A6', 'A9')], sure='computed', changed='planner knob unit_adds_kg; drive rows hold whole and bare weight'),
    _r(name='find:wrist-motor:0.8', study_ref=_WM, statement='At 0.8 of its size the motor still holds 1.6 times what the wrist asks and weighs 0.6 kg less; at 0.7 it no longer does with the gears it has.', try_refs_json=['try:%s:0.8' % _WM, 'try:%s:0.7' % _WM, 'try:%s:0.7-24' % _WM], sure='computed',
       changed='nothing yet: a drive of its own for joint 6 is to be planned')]
ROWS = {'StudyApproach': APPROACHES, 'StudyMeasure': MEASURES, 'Study': STUDIES, 'StudyTry': TRIES, 'StudyFinding': FINDINGS}
#: what a run changes is not brought back to the seed
KEEPS = {'Study': ('state',), 'StudyTry': ('void', 'void_reason')}
ANALYSES = (
    ('study-run', 'study_run', {'study': 'a Study by name', 'most': 'at most so many tries in this call (1)', 'seconds': 'no new try is begun after so many seconds (60)'},
     'The next tries of a study: runs its analysis with the inputs its approach calls for, keeps every attempt as a StudyTry with status, reasons and measures. Call again until done.'),
    ('study-summary', 'study_summary', {'study': 'a Study by name'}, 'A study at a glance: tries side by side, the best, the edge between passing and failing, why tries failed, what was found. Void tries are shown and not counted.'),
    ('study-void', 'study_void', {'study': 'a Study by name', 'tries': 'names or labels, comma between (blank = all that count)', 'reason': 'why they are wrong'}, 'Sets tries aside that were found wrong. They stay, with the reason, and study-run tries the same inputs again.'))
