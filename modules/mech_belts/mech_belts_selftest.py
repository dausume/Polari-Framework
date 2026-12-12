"""
@module mech_belts.mech_belts_selftest

mech_belts (arc mbl-1, open-only since mbl-1b): the open reference rows and the read-only checks, called by analysis name.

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
r = run('mbl-pulley', profile='G2M', teeth='20')
check('G 2M (GT2, FreeCAD Gears profile) 20T: PD = 20 x 2 / pi = 12.732 mm, OD = PD - 2 x 0.254 = 12.224 mm',
      r['pitch_diameter_mm'] == 12.732 and r['outside_diameter_mm'] == 12.224 and 'FreeCAD Gears' in r['source'], r)
check('the trade name GT2 finds the same open row (alias, D-mbl-1)', run('mbl-pulley', profile='GT2', teeth='20')
      ['profile'] == r['profile'])
check('no open minimum-teeth rule is held, so the verdict is unknown, never a pass',
      r['verdict'] == 'unknown' and r['min_teeth'] is None)
check('T5 (NopSCADlib belts.scad) 12T: PD = 12 x 5 / pi = 19.099 mm',
      run('mbl-pulley', profile='T5', teeth='12')['pitch_diameter_mm'] == 19.099)
s = run('mbl-pulley', profile='40', teeth='17')
check('ANSI 40 chain (Wikipedia, 1/2 in pitch) sprocket 17T: PD = p / sin(180/17) = 69.116 mm',
      s['pitch_diameter_mm'] == 69.116, s)
check('H 5M (HTD 5M, FreeCAD Gears, u 0.5715) 30T: PD 47.746, OD 46.603',
      run('mbl-pulley', profile='H5M', teeth='30')['outside_diameter_mm'] == 46.603)
check('unknown profile -> 404; non-numeric teeth -> 400',
      run('mbl-pulley', profile='nope', teeth='20')['status'] == 404
      and run('mbl-pulley', profile='G2M', teeth='x')['status'] == 400)

print('\n== 2. a drive with idlers ==')
d = run('mbl-drive-check', profile='G2M', teeth_1='20', teeth_2='20', centre_mm='200',
        idlers_json=json.dumps([{'kind': 'inside-flat', 'od_mm': 10}]))
check('20T-20T at 200 mm: pitch length 440 mm = 220 teeth, 180 deg wrap, 10 teeth in mesh',
      d['pitch_length_mm'] == 440.0 and d['belt_teeth'] == 220.0 and d['wrap_small_deg'] == 180.0
      and d['teeth_in_mesh_small'] == 10.0)
check('no open idler rule is held, so a 10 mm smooth idler is unknown (the catalogue 25.5 mm rule was removed)',
      d['idlers'][0]['verdict'] == 'unknown' and d['verdict'] != 'ok')
check('pulleys that overlap at the centre distance are refused; chain drives are refused here (sprockets only)',
      run('mbl-drive-check', profile='G2M', teeth_1='60', teeth_2='60', centre_mm='20')['status'] == 422
      and run('mbl-drive-check', profile='40', teeth_1='17', teeth_2='34', centre_mm='300')['status'] == 422)

print('\n== 3. open sources only ==')
LIVE = [r for r in REFS if r['family'] != 'removed']
OPEN = ('FreeCAD Gears', 'NopSCADlib', 'bd_warehouse', 'cq_warehouse', 'BOSL2', 'S-WIKI', 'PD=z*p/pi')
check('every live row cites only open sources or our math (%d rows)' % len(LIVE),
      all(r['family'] == 'generator' or any(o in r['source'] for o in OPEN) for r in LIVE))
BAD = r'Gates|BRECO|Optibelt|Pfeifer|Texas Belting|Tameson|law\.resource|S-IS\d|S-LPP|S-HDV|S-OND|S-TXB|S-TAM|S-PFE|iTeh'
check('no catalogue or no-licence source is named in any row', not any(re.search(BAD, json.dumps(r)) for r in REFS))
gone = [r for r in REFS if r['family'] == 'removed']
check('every pre-mbl-1b row that was not rebuilt is an emptied stub that converges (%d)' % len(gone),
      gone and all(r['data_json'] == '{}' and r['source'] == '' and 'data_json' in r['_converge'] for r in gone))
fams = {r['family'] for r in LIVE}
check('families: curvilinear G and H, trapezoidal metric, belt strips, pulleys and idlers, ANSI chain, keys, '
      'flanged idlers, open generators', {'curvilinear-g', 'curvilinear-h', 'trapezoidal-metric', 'belt-strip',
                                          'pulley', 'idler', 'roller_chain_ansi', 'generator'} <= fams, fams)
gens = [json.loads(r['data_json']) for r in LIVE if r['family'] == 'generator']
check('only generators open by our rule remain', gens and all(g.get('open') is True for g in gens))

print('\n== the module ==')
here = os.path.dirname(os.path.abspath(__file__))
check('every reference row is code-owned (_converge), cites a source, names its table or is a removed stub, and has a unique name '
      '(%d rows)' % len(REFS), all('_converge' in r and (r['source'] or r['table'] or r['family'] == 'removed') for r in REFS)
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
