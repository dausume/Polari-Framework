"""
@module mech_belts.mech_belts_selftest

mech_belts (arc mbl-1): the cited reference rows and the read-only checks, called by analysis name.

  PYTHONPATH=.:modules python3 -m mech_belts.mech_belts_selftest
"""
import contextlib
import io
import json
import os
import re
import sys
import types

from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


from mech_belts import mech_belts_seed as S  # noqa: E402

m = types.SimpleNamespace(objectTables={}, idList=[])
for n, _c, rows in S.MECH_BELTS_SEED_PAIRS:
    if n != 'DisplayDefinition':
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
REFS = S.SEED_MBL_REFERENCES
BY = {r['name']: r for r in REFS}


def run(name, **p):
    with contextlib.redirect_stdout(io.StringIO()):
        return call_analysis(m, name, p)


print('== 1. pulleys and sprockets ==')
r = run('mbl-pulley', profile='2M', teeth='20')
check('GT2 (2M curvilinear) 20T: PD = 20 x 2 / pi = 12.732 mm, OD = PD - 2 x 0.254 = 12.224 mm (matches our existing '
      'pulley-gt2-20T rows and Gates)', r['pitch_diameter_mm'] == 12.732 and r['outside_diameter_mm'] == 12.224, r)
check('GT2 has no cited minimum pulley teeth (only an idler rule), so the verdict is unknown, never a pass',
      r['verdict'] == 'unknown' and r['min_teeth'] is None)
check('T5 (DIN 7721) needs at least 10 teeth (BRECOflex): 8T is too few, 12T is ok',
      run('mbl-pulley', profile='T5', teeth='8')['verdict'] == 'too few teeth'
      and run('mbl-pulley', profile='T5', teeth='12')['verdict'] == 'ok')
s = run('mbl-pulley', profile='08B', teeth='17')
check('ISO 606 08B (12.7 mm pitch) sprocket 17T: PD = p / sin(180/17) = 69.116 mm; 8T is below the 9-tooth range',
      s['pitch_diameter_mm'] == 69.116 and run('mbl-pulley', profile='08B', teeth='8')['verdict'] == 'too few teeth')
check('HTD 5M 30T: PD 47.746, OD 46.603 (PLD 0.5715, derived)',
      run('mbl-pulley', profile='5M', teeth='30')['outside_diameter_mm'] == 46.603)
check('unknown profile -> 404; non-numeric teeth -> 400',
      run('mbl-pulley', profile='nope', teeth='20')['status'] == 404
      and run('mbl-pulley', profile='2M', teeth='x')['status'] == 400)

print('\n== 2. a drive with idlers ==')
d = run('mbl-drive-check', profile='2M', teeth_1='20', teeth_2='20', centre_mm='200',
        idlers_json=json.dumps([{'kind': 'inside-flat', 'od_mm': 10}, {'kind': 'backside', 'od_mm': 18}]))
check('20T-20T at 200 mm: pitch length 440 mm = 220 teeth, 180 deg wrap, 10 teeth in mesh',
      d['pitch_length_mm'] == 440.0 and d['belt_teeth'] == 220.0 and d['wrap_small_deg'] == 180.0
      and d['teeth_in_mesh_small'] == 10.0)
check('a 10 mm smooth idler (F623) on the tooth side is too small: Gates smooth-idler rule 25.5 mm; an 18 mm backside '
      'idler passes the 0.5 in rule; the drive fails', d['idlers'][0]['verdict'] == 'too small'
      and '25.5' in d['idlers'][0]['rule'] and d['idlers'][1]['verdict'] == 'ok' and d['verdict'] == 'fails')
d2 = run('mbl-drive-check', profile='T5', teeth_1='12', teeth_2='36', centre_mm='150')
check('T5 12T-36T at 150 mm: ratio 3, wrap on the small pulley < 180 deg, teeth-in-mesh and power rating named as '
      'gaps', d2['ratio'] == 3.0 and d2['wrap_small_deg'] < 180 and any('teeth in mesh' in g for g in d2['gaps'])
      and d2['verdict'] == 'ok')
check('pulleys that overlap at the centre distance are refused; chain drives are refused here (sprockets only)',
      run('mbl-drive-check', profile='2M', teeth_1='60', teeth_2='60', centre_mm='20')['status'] == 422
      and run('mbl-drive-check', profile='08B', teeth_1='17', teeth_2='34', centre_mm='300')['status'] == 422)

print('\n== 3. the families held ==')
fams = {r['family'] for r in REFS}
check('families: trapezoidal inch + metric, HTD / S / R, GT (G), V-belt grooves, poly-V, flat belt, roller chain + '
      'sprocket rule, keys and flanged idlers, open generators (%d families)' % len(fams),
      {'timing_trapezoidal_inch', 'timing_trapezoidal_metric', 'htd', 'gt_g', 'poly_v', 'roller_chain',
       'sprocket_iso606', 'generator'} <= fams)
gens = {json.loads(r['data_json'])['name']: json.loads(r['data_json']) for r in REFS if r['family'] == 'generator'}
check('generators carry their licence and whether they are open by our rule; droftarts (licence not verified) is not '
      'open', gens and gens['droftarts Parametric Pulley'].get('open') is not True and gens['NopSCADlib'].get('open') is True)

print('\n== the module ==')
here = os.path.dirname(os.path.abspath(__file__))
check('every reference row is code-owned (_converge), cites a source or names its table, and has a unique name '
      '(%d rows)' % len(REFS), all('_converge' in r and (r['source'] or r['table']) for r in REFS)
      and len({r['name'] for r in REFS}) == len(REFS))
check('every evidence tag in the rows is V / I / D / A', all(
    set(re.findall(r'"([A-Z])"', r['evidence_json'])) <= set('VIDA') for r in REFS))
src = ''.join(open(os.path.join(here, 'custom', f)).read() for f in os.listdir(os.path.join(here, 'custom'))
              if f.endswith('.py'))
check('no machine paths in the module source', not re.search(r'/home/|/tmp/', src))
check('the checks are read-only analyses with one-node run solutions and a page',
      {a['name'] for a in S.SEED_MBL_ANALYSES} == {'mbl-pulley', 'mbl-drive-check'}
      and len(S.SEED_MBL_SOLUTIONS) == 2 and [n for n, _c, r in S.MECH_BELTS_SEED_PAIRS if n == "DisplayDefinition" and r])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
