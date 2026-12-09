"""orl-feed selftest: MaterialFeedstock rows, their seed, and material_view.feedstocks / feedstock - hand-checked.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_feedstocks
"""
import json
from types import SimpleNamespace

from materialsScience import material_view as mv
from materialsScience.material_feedstocks import FEEDSTOCK_FORMS, feedstock_problems
from materialsScience.material_feedstocks_seed import PENDING_MATERIAL_FEEDSTOCKS, SEED_MATERIAL_FEEDSTOCKS

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _mgr(materials, feeds, options=()):
    return SimpleNamespace(objectTables={
        'MaterialsScienceMaterial': {m['name']: SimpleNamespace(**m) for m in materials},
        'MaterialFeedstock': {f['name']: SimpleNamespace(**f) for f in feeds},
        'MagneticMaterialOption': {o['name']: SimpleNamespace(**o) for o in options}})


def main():
    names = [f['name'] for f in SEED_MATERIAL_FEEDSTOCKS]
    check('%d seeded feedstocks, names unique' % len(names), len(names) == len(set(names)) == 17)
    bad = {f['name']: feedstock_problems(f) for f in SEED_MATERIAL_FEEDSTOCKS + PENDING_MATERIAL_FEEDSTOCKS}
    check('every seeded / pending row is well formed (<material>@<form>, known form, cited or ruled source)',
          not any(bad.values()), {k: v for k, v in bad.items() if v})
    al = [a for f in SEED_MATERIAL_FEEDSTOCKS for a in json.loads(f['aliases_json'])]
    check('no alias names two feedstocks', len(al) == len(set(al)))
    by = {f['name']: f for f in SEED_MATERIAL_FEEDSTOCKS}
    check('PLA filament carries both module names (supplychain filament-pla, casting pla-filament)',
          set(json.loads(by['pla@filament']['aliases_json'])) == {'filament-pla', 'pla-filament'})
    check('NiZn powder is NOT aliased to the MnZn price item (suspected data error kept out)',
          'mnzn-ferrite-powder' not in json.loads(by['nizn-ferrite@powder']['aliases_json']))
    check('the three wafer-plan feedstocks are Dustin\'s ruling, not cited supply',
          all(by[n]['basis'] == 'ruling' for n in ('silicon@wafer', 'aluminium@foil', 'borosilicate-glass@sheet')))
    check('the solid-source semiconductor outputs (silicon@wafer-p / -n / -pn) are seeded as ruled outputs of a '
          'required, not-yet-achieved process',
          all(by['silicon@wafer-%s' % k]['basis'] == 'ruling' and 'solid-source' in by['silicon@wafer-%s' % k]['condition']
              for k in ('p', 'n', 'pn')))
    check('rejects: bad form, name not <material>@<form>, unknown material, missing source',
          feedstock_problems(dict(name='pla@goo', material_name='pla', form='goo', basis='cited', source='x'))
          and feedstock_problems(dict(name='pla-fil', material_name='pla', form='filament', basis='cited',
                                      source='x'))
          and feedstock_problems(dict(name='zz@powder', material_name='zz', form='powder', basis='cited', source='x'),
                                 material_names={'pla'})
          and feedstock_problems(dict(name='pla@filament', material_name='pla', form='filament', basis='cited',
                                      source='')))
    check('forms are a closed list (wafer, foil, magnet-wire present)',
          {'wafer', 'foil', 'magnet-wire'} <= set(FEEDSTOCK_FORMS))
    m = _mgr([dict(name='pla', aliases_json='["pla"]'), dict(name='copper', aliases_json='[]')],
             [by['pla@filament'], by['copper@magnet-wire']])
    r = mv.feedstocks(m, 'pla')
    check('feedstocks(pla) -> [pla@filament] with its aliases',
          r['ok'] and [f['name'] for f in r['feedstocks']] == ['pla@filament']
          and r['feedstocks'][0]['aliases'] == ['filament-pla', 'pla-filament'], r)
    check('feedstock() by any alias: filament-pla / pla-filament / pla@filament -> the same row; '
          'opt-copper-magnet-wire -> copper@magnet-wire',
          {getattr(mv.feedstock(m, x), 'name', None) for x in ('filament-pla', 'pla-filament', 'pla@filament')}
          == {'pla@filament'} and mv.feedstock(m, 'opt-copper-magnet-wire').material_name == 'copper')
    check('unknown material / feedstock refuse honestly',
          mv.feedstocks(m, 'nope')['ok'] is False and mv.feedstock(m, 'nope') is None)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
