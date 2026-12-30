"""
@module printing_suite.print_plan_seed

Rows of the print planner: the shelf's parts sliced on two printers, what similar printers were measured to draw, the planner's dials, its two analyses.
"""
import json

from printing_suite.custom.print_plan import KNOBS
from printing_suite.objects.printing.FabMachine import FabMachine
from printing_suite.objects.printing.PrintPartOutcome import PrintPartOutcome
from printing_suite.objects.printing.PrintPartTime import PrintPartTime
from printing_suite.objects.printing.PrintPlanKnobs import PrintPlanKnobs
from printing_suite.objects.printing.PrinterPower import PrinterPower

PROV = 'arc prt, 2026-12-30'
_YANG = 'Yang and Liu 2023, J. Manufacturing Processes 101, 1275-1300, CC BY 4.0'
#: part, printer model, wait_s, each_s, grams, size, [[number on the plate, seconds the slicer says], ...]
_T = (
    ('screw', 'voron-0.2-120', 322, 377, 1.13, [24.6, 12, 8.6], [[1, 699], [6, 2426], [15, 5981]]),
    ('nut', 'voron-0.2-120', 268, 248, 0.68, [10, 10, 7.5], [[1, 516], [25, 6463]]),
    ('drawer', 'voron-0.2-120', 0, 12233, 81.29, [85, 115, 48], [[1, 12233]]),
    ('side', 'voron-0.2-120', 0, 33526, 229.57, [14, 114, 115], [[1, 33337], [2, 67021], [4, 134104]]),
    ('top', 'voron-0.2-120', 0, 19983, 198.90, [116, 115, 12], [[1, 19983]]),
    ('middle', 'voron-0.2-120', 0, 53470, 455.96, [28, 114, 115], [[1, 53470]]),
    ('back', 'voron-0.2-120', 0, 7499, 68.79, [97, 114, 5], [[1, 7499]]),
    ('front-sole', 'voron-0.2-120', 0, 19170, 190.22, [116, 110, 12], [[1, 19170]]),
    ('rear-sole', 'voron-0.2-120', 0, 7023, 60.61, [116, 35, 12], [[1, 7023]]),
    ('screw', 'prusa-core-one', 104, 291, 1.11, [24.6, 12, 8.6], [[1, 395], [15, 4429], [24, 7077]]),
    ('nut', 'prusa-core-one', 131, 188, 0.68, [10, 10, 7.5], [[1, 319], [12, 2332], [25, 4834]]),
    ('drawer', 'prusa-core-one', 0, 14356, 83.84, [85, 115, 48], [[1, 14339], [2, 28711]]),
    ('side', 'prusa-core-one', 78, 25250, 228.09, [14, 114, 115], [[1, 25328], [2, 50654], [4, 101331], [7, 176830]]),
    ('top', 'prusa-core-one', 8, 17609, 198.41, [116, 115, 12], [[1, 17617], [2, 35226]]),
    ('middle', 'prusa-core-one', 0, 44857, 456.24, [28, 114, 115], [[1, 44857]]),
    ('back', 'prusa-core-one', 0, 6167, 68.67, [97, 114, 5], [[1, 6167]]),
    ('front-sole', 'prusa-core-one', 0, 16905, 190.08, [116, 110, 12], [[1, 16905]]),
    ('rear-sole', 'prusa-core-one', 0, 5836, 60.45, [116, 35, 12], [[1, 5836]]),
    ('drawer', 'voron-2.4-350', 0, 12240, 81.21, [85, 115, 48], [[1, 12218], [4, 48961]]),
    ('side', 'voron-2.4-350', 0, 33337, 229.64, [14, 114, 115], [[1, 33337]]),
    ('middle', 'voron-2.4-350', 0, 53470, 455.96, [28, 114, 115], [[1, 53470]]),
    ('top', 'voron-2.4-350', 0, 19984, 198.90, [116, 115, 12], [[1, 19984]]),
    ('back', 'voron-2.4-350', 0, 7499, 68.79, [97, 114, 5], [[1, 7499]]),
    ('screw', 'voron-2.4-350', 323, 378, 1.12, [24.6, 12, 8.6], [[1, 701], [24, 9384]]),
    ('nut', 'voron-2.4-350', 272, 239, 0.68, [10, 10, 7.5], [[1, 511], [24, 6012]]),
    ('front-sole', 'voron-2.4-350', 0, 19170, 190.22, [116, 110, 12], [[1, 19170]]),
    ('rear-sole', 'voron-2.4-350', 0, 7023, 60.61, [116, 35, 12], [[1, 7023]]),
)
SHELF_2X2 = {'drawer': 4, 'side': 2, 'middle': 1, 'top': 2, 'back': 2, 'screw': 24, 'nut': 24, 'front-sole': 2, 'rear-sole': 2}
_BASIS = ('PrusaSlicer 2.9.2, 0.2 mm layers, 100 % solid, lines, the slicer\'s own PLA and speed presets for this printer (the Voron preset is marked unofficial there). Screw and nut: the real parts; '
          'the others: plain outlines without grooves, slots and holes, so a little heavy. The slicer\'s claim, not a timed print')
SEED_PRINT_PART_TIMES = [dict(name='%s@%s' % (p, m), part=p, model=m, wait_s=w, each_s=e, grams=g, size_mm_json=json.dumps(z), slices_json=json.dumps(sl), basis=_BASIS, is_prior=True,
                              notes='PLA 1.24 g/cm3; shelf of 2 x 2 drawers, CORE One and Voron 0.2 bed sizes') for p, m, w, e, g, z, sl in _T]
#: nozzle and bed at the slicer's temperatures put into the paper's fitted lines
SEED_PRINTER_POWER = [
    dict(name='power:voron-0.2-120', model='voron-0.2-120', machine='', print_power=91.0, warm_wh=7.0, unit='VA', measured_on='Monoprice MP Mini Delta, open, heated bed about 110 mm wide', is_prior=True,
         basis=_YANG + ', Table 10: motion 28.3 + rest 14.3 + nozzle at 205 C 22.5 + bed at 60 C 26.0 VA; warm-up from Appendix B',
         notes='another printer of about this size; volt-amperes, so an upper limit of its watts. An enclosure should lower it. Replace with a wall meter reading'),
    dict(name='power:prusa-core-one', model='prusa-core-one', machine='', print_power=205.0, warm_wh=20.0, unit='VA', measured_on='Anycubic i3 Mega, open, bed 210 mm wide', is_prior=True,
         basis=_YANG + ', Table 7: motion 42.5 + rest 28.1 + nozzle at 220 C 48.3 + bed at 60 C 86.5 VA; warm-up from Appendix A, stretched to 40 degrees',
         notes='another printer of about this size; volt-amperes, so an upper limit of its watts. An enclosure should lower it. Replace with a wall meter reading')]
SEED_PRINTER_POWER.append(
    dict(name='power:voron-2.4-350', model='voron-2.4-350', machine='', print_power=225.0, warm_wh=120.0, unit='W', measured_on='Voron 2.4 350 of two owners, hot settings (nozzle 255 C; one warms its bed to 95 C)', is_prior=True,
         basis='forum.vorondesign.com thread 920: 200 to 250 W while printing (post 1), 220 to 250 W (post 2), the middle of 200 to 250 taken; warm-up: about 350 W over the 20 minutes post 2 describes',
         notes='not PLA settings: a bed at 60 C and a nozzle at 205 C draw less, so an upper estimate. Replace with a wall meter reading'))
SEED_PRINT_PLAN_KNOBS = [dict(name='print-plan', knobs_json=json.dumps(KNOBS, sort_keys=True), is_prior=True, basis='chosen: 10 mm between parts for finger tips (isle), 2 mm to the edge; a rate leans on the '
                              'level above as if that were 20 prints; 9 of 10 certainty; a failure is noticed half way; until noted, every failure is taken to stop the plate', notes=PROV)]
_A = (
    ('prt-failure-rates', 'failure_rates', {'model': 'printer model', 'machine': 'one exact machine (FabMachine)', 'part': 'blank = all', 'assume_fail_pct': 'a rate to start from'},
     'How often a part fails on a machine, from the plates counted so far; few prints lean on the machine, its model and all prints; unknown stays unknown.'),
    ('prt-print-plan', 'print_plan',
     {'parts_json': '{"part": how many}', 'model': 'printer model', 'machine': 'one exact machine', 'change_min': 'minutes between two plates, cooling included', 'goal': 'speed, least loss or balance',
      'grams_per_hour': 'for balance: grams of lost plastic an hour saved is worth', 'assume_fail_pct': 'failure rate to start from', 'bed_mm_json': 'blank = from the SlicerProfile',
      'most': 'at most so many on a plate', 'price_per_kwh': 'optional', 'price_per_kg': 'of filament, optional', 'plates_json': 'plates from the plate planner, to compare'},
     'Hours, energy, plates and expected loss to print a set of parts for each packing strategy, and the best number per plate for each part, from failure rates learned per model, machine and part.'),
)
SEED_PRT_ANALYSES = [dict(name=n, domain='printing_suite', callable_ref='printing_suite.custom.print_plan:' + f, description=d, params_json=json.dumps(p, sort_keys=True), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc prt') for n, f, p, d in _A]


def _solution(analysis, params, description):
    from polariNoCode import graph_builder as gb
    name = analysis.replace('prt-', 'prt-run-', 1)
    graph = gb.solution(name, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                        gb.node('Call', 'AnalysisCall', {'analysis': analysis, 'params': {p: gb.var_src(p) for p in params}, 'resultVariable': 'result'}, outs=[['Return']]), gb.ret('Return', 'result'))
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend', 'definition': json.dumps(graph), 'category': '',
            'contract_json': json.dumps({'description': description, 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict'}], 'executionRights': 'invoker'})}


SEED_PRT_SOLUTIONS = [_solution(n, p, d) for n, f, p, d in _A]


def pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('FabMachine', FabMachine, []), ('PrintPartOutcome', PrintPartOutcome, []), ('PrintPartTime', PrintPartTime, SEED_PRINT_PART_TIMES), ('PrinterPower', PrinterPower, SEED_PRINTER_POWER),
            ('PrintPlanKnobs', PrintPlanKnobs, SEED_PRINT_PLAN_KNOBS), ('AnalysisDefinition', AnalysisDefinition, SEED_PRT_ANALYSES), ('SolutionDefinition', SolutionDefinition, SEED_PRT_SOLUTIONS)]
