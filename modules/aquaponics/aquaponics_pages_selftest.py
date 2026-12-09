"""
Selftest — the aquaponics-pot-shape phase 2 DisplayDefinition page.

Run from polari-framework/:
    python3 -m aquaponics.aquaponics_pages_selftest

Covers: the page seed parses; the hosted componentName matches the
name the frontend registers (string-level contract, same idea as the
msci pages selftest); the page defaults to a REAL seeded pot.
"""

import json

from aquaponics.aquaponics_page import SEED_AQUAPONICS_PAGE_DISPLAYS
from aquaponics.pot_seed import SEED_POTS

PASS, FAIL = '\033[0;32mPASS\033[0m', '\033[0;31mFAIL\033[0m'
_results = []

# The names aquaponics-display-components.ts registers (string
# contract). sim-space-viewer (2026-07-14): the editor alone renders
# nothing — this bare viewer is what actually shows the re-derived
# scene next to it.
# cpc-4 2026-12-08: pot-flow is a configured page now - generic class-rows-table, no bespoke `pot-flow-study`.
REGISTERED_COMPONENTS = {'pot-geometry-editor', 'sim-space-viewer', 'class-rows-table'}


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'  [{PASS if cond else FAIL}] {label}'
          f'{("  " + extra) if extra else ""}')


def _component_names(page):
    defn = json.loads(page['definition'])
    rows = list(defn.get('rows') or []) + [r for tab in defn.get('tabs') or [] for r in tab.get('rows') or []]
    return [item['componentProps']['componentName']
            for row in rows for item in row['items']
            if item.get('type') == 'component']


if __name__ == '__main__':
    print('\nAquaponics pages\n')
    names = [p['name'] for p in SEED_AQUAPONICS_PAGE_DISPLAYS]
    check('pot-geometry page seeded', names == ['pot-geometry', 'pot-flow'],
          f'names={names}')
    for page in SEED_AQUAPONICS_PAGE_DISPLAYS:
        json.loads(page['definition'])
    check('page definition parses', True)
    check('page is a page with a route',
          all(p['isPage'] and p['pageRoute']
              for p in SEED_AQUAPONICS_PAGE_DISPLAYS))
    hosted = {n for p in SEED_AQUAPONICS_PAGE_DISPLAYS
              for n in _component_names(p)}
    check('hosted componentNames match the registered set',
          hosted == REGISTERED_COMPONENTS, f'hosted={sorted(hosted)}')
    by_name = {p['name']: p for p in SEED_AQUAPONICS_PAGE_DISPLAYS}
    defn = json.loads(by_name['pot-geometry']['definition'])
    default_pot = (defn['rows'][0]['items'][0]['componentProps']
                   ['inputs']['potName'])
    seeded_pot_names = {p['name'] for p in SEED_POTS}
    check('page defaults to a REAL seeded pot, not a made-up name',
          default_pot in seeded_pot_names, f'default_pot={default_pot}')

    total, passed = len(_results), sum(_results)
    print(f'\n{passed}/{total} checks passed')
    raise SystemExit(0 if passed == total else 1)
