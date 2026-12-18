"""
@module motors.axf_page_selftest

The axial-flux motor page (/display/motor-axf): the card is computed by the engine its topology needs and read back from
its stored MotorModelEntry with the output power derived (P = 2 pi n T); refusals carry words; every solution and graph the
page names is seeded; every per-design panel waits for a picked design. The SRM engine (about 47 s) is stood in for by a
recording stub here - its own selftests cover it.

Run: PYTHONPATH=.:modules python3 -m motors.axf_page_selftest
"""
import json
import math
import sys
from types import SimpleNamespace as NS

from motors.axial_flux_seed import SEED_AXF_DESIGNS, SEED_AXF_ANALYSES, SEED_AXF_SOLUTIONS
from motors.axf_page import SEED_AXF_GRAPHS, SEED_AXF_PAGE_DISPLAYS
from motors.custom import axf_page_reads as R
import motors.custom.axf_srm as SRM

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


designs = {d['name']: NS(**{k: v for k, v in d.items() if not k.startswith('_')}) for d in SEED_AXF_DESIGNS}
m = NS(objectTables={'MotorDesignDefinition': dict(designs), 'MotorModelEntry': {}})

# --- axf_card: dispatch by topology ---
calls = []
real = SRM.axf_srm_card
SRM.axf_srm_card = lambda manager, design='', write='yes', **kw: calls.append((design, write, kw)) or {
    'design': design, 'curve': [], 'status': 'model-not-measured'}
try:
    out = R.axf_card(m, design='axf-srm-6s4r-lam05-mild', write='no', bus_v='24', ignored='x')
finally:
    SRM.axf_srm_card = real
check('an SRM design goes to the SRM card, with write and the card knobs passed and nothing else',
      out['ok'] and calls == [('axf-srm-6s4r-lam05-mild', 'no', {'bus_v': '24'})], (out, calls))
pm = R.axf_card(m, design='axf-v1909-n50-2ph', write='no')
check('a PM design goes to the PM card; its refusal (no magnet row on a bare manager) comes back as ok:false with its words',
      pm['ok'] is False and 'remanence' in pm['error'], pm)
check('an unknown design and a blank design are refused with words',
      'no MotorDesignDefinition' in R.axf_card(m, design='nope')['error'] and 'pass design' in R.axf_card(m)['error'])
m.objectTables['MotorDesignDefinition']['odd'] = NS(name='odd', topology='radial')
check('a topology with no axial-flux engine is refused, naming both engines',
      'no axial-flux card engine' in R.axf_card(m, design='odd')['error'])

# --- axf_stored_card ---
check('a design with no stored card says to press Compute the card',
      'Compute the card' in R.axf_stored_card(m, design='axf-srm-6s4r-steel')['error'])
curve = [{'speed_rps': 0.0, 'torque_nm': 0.03}, {'speed_rps': 2.0, 'torque_nm': 0.025}, {'speed_rps': 4.0}]
m.objectTables['MotorModelEntry'] = {
    'v': NS(name='axf-model-srm-6s4r-steel-variant-x', design_ref='axf-srm-6s4r-steel', torque_speed_json='[]'),
    'own': NS(name='axf-model-srm-6s4r-steel', design_ref='axf-srm-6s4r-steel', display_name='SRM steel (model)',
              status='model-not-measured', holding_torque_nm=0.03, torque_speed_json=json.dumps(curve),
              validity='MODEL, NOT MEASURED.', gaps_json='["hysteresis missing"]')}
s = R.axf_stored_card(m, design='axf-srm-6s4r-steel')
check('the design\'s own row is read (not a variant row naming the same design)', s['row'] == 'axf-model-srm-6s4r-steel', s)
check('the curve keeps complete points only and derives P = 2 pi n T and rpm',
      len(s['curve']) == 2 and s['curve'][1]['out_w'] == round(2 * math.pi * 2.0 * 0.025, 4)
      and s['curve'][1]['speed_rpm'] == 120.0 and s['curve'][0]['out_w'] == 0.0, s['curve'])
check('headline, validity and gaps are the stored ones', s['card']['holding_torque_nm'] == 0.03
      and s['card']['display_name'] == 'SRM steel (model)' and s['validity'].startswith('MODEL')
      and s['gaps'] == ['hysteresis missing'] and set(s['card']) == set(R.HEADLINE))
m.objectTables['MotorModelEntry'].pop('own')
check('without the own row, another row naming the design is read', R.axf_stored_card(m, design='axf-srm-6s4r-steel')['row']
      == 'axf-model-srm-6s4r-steel-variant-x')

# --- the seeds ---
sol = {r['name'] for r in SEED_AXF_SOLUTIONS}
check('both reads are seeded as analyses with solutions',
      {'motors-axf-card', 'motors-axf-stored-card'} <= {r['name'] for r in SEED_AXF_ANALYSES}
      and {'motors-run-axf-card', 'motors-run-axf-stored-card'} <= sol)
page = json.loads(SEED_AXF_PAGE_DISPLAYS[0]['definition'])
items = [i for r in page['rows'] for i in r['items']]
inputs = [i['componentProps']['inputs'] for i in items]
named = set()
for inp in inputs:
    for k in ('path', 'dataPath'):
        if str(inp.get(k, '')).startswith('solution:'):
            named.add(inp[k][len('solution:'):].split('?')[0])
    for a in inp.get('rowActions', []):
        named.add(a['body_template']['solutionName'])
check('every solution the page names is seeded (%d)' % len(named), named and named <= sol, named - sol)
check('every graph the page names is seeded', {i['graphName'] for i in inputs if 'graphName' in i}
      == {g['name'] for g in SEED_AXF_GRAPHS})
per_design = [i for i in inputs if i.get('path') or i.get('dataPath')]
check('every panel reads the picked design and waits until one is picked',
      all('design={scope:design}' in (i.get('path') or i.get('dataPath')) and i.get('emptyText') for i in per_design))
check('the page opens a design from ?design= and the table sets that scope',
      page.get('scope_from_query') == ['design'] and inputs[0].get('selectScope') == 'design')
check('the graphs plot speed against torque and against the derived power',
      [(json.loads(g['definition'])['graphConfig']['xDimension'], json.loads(g['definition'])['graphConfig']['yDimensions'])
       for g in SEED_AXF_GRAPHS] == [('speed_rps', ['torque_nm']), ('speed_rps', ['out_w'])])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
