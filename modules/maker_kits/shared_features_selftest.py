"""Selftest of maker_kits.custom.shared_features.  From modules/: PYTHONPATH=.:.. python3 -m maker_kits.shared_features_selftest"""
import importlib
import json
import sys

from maker_kits.custom import handles as H
from maker_kits.custom import shared_features as F

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(name):
    try:
        F.refuse_unless_shared(name)
    except ValueError as exc:
        return str(exc)
    return ''


stand = {f['name']: f['standing'] for f in F.FEATURES}
for f in F.FEATURES:
    print('  %-17s %s' % (f['standing'], f['label']))
check('EVERY ROW SAYS HOW AND WHY FOR BOTH, on what evidence, and what stays open; none claims to have been tried', len(stand) == len(F.FEATURES)
      and all(all(f[k] for k in ('people_how', 'people_why', 'robots_how', 'robots_why', 'configured_by', 'evidence', 'limits')) and json.loads(f['options_json']) and f['standing'] in F.STANDINGS
              and f['tried'] == '' for f in F.FEATURES), stand)
check('NO KNOBS: both kinds are refused with the reason and what to take instead ("%s")' % bad('shared-handle-round-knob')[:140], all('pinch' in bad('shared-handle-' + n) and 'hook-slot' in bad('shared-handle-' + n)
      for n in ('round-knob', 'knob-with-two-flats')) and not any('knob' in n for n in F.allowed()))
check('BEST SHOWN FIRST: the hook slot, which one arm is shown able to use, then the bars, whose arms are not known', F.allowed('handle') == ['shared-handle-hook-slot-in-the-front', 'shared-handle-bar-pull', 'shared-handle-thick-bar-pull'], F.allowed('handle'))
P = importlib.import_module('shelving.custom.printed_unit')
l = P.loads(P.unit(**P.FIRST))
check('the pull it is judged by is that of the drawer as it stands (%.2f N)' % H.pull_needed(l['contents_n'] + l['drawer_n'], 0.12), abs(H.pull_needed(l['contents_n'] + l['drawer_n'], 0.12) - F.START_N) < 0.1)
seed = importlib.import_module('maker_kits.maker_kits_seed')
pair = [p for p in seed.MAKER_KITS_SEED_PAIRS if p[0] == 'KitSharedFeature']
check('the list is seeded as rows, and what is not on it is refused', len(pair) == 1 and len(pair[0][2]) == len(F.FEATURES) and pair[0][1](**{k: v for k, v in pair[0][2][0].items() if k != '_converge'}).name in stand
      and 'not on the list' in bad('shared-door-bell'))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
