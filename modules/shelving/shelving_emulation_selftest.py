"""Selftest of the emulated shelves and the real partners they owe.  From modules/: PYTHONPATH=.:.. python3 -m shelving.shelving_emulation_selftest"""
import json
import sys

from shelving.custom import emulations as E
from shelving.shelving_emulation_seed import SEED_SHELVING_EMULATIONS as ROWS

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


due = {r['name']: E.owed(r) for r in ROWS}
check('EVERY EMULATED SHELF OWES A REAL PARTNER: %d rows (%s), each still to be simulated and built in its own material, four of them to be designed too; none is finished, and what is not known about '
      'making it is named' % (len(ROWS), ', '.join(due)), len(ROWS) == 7 and len(due) == 7 and sorted(n for n, d in due.items() if len(d['real']) == 2) == ['emulated-slotted-angle', 'emulated-t-slot', 'emulated-v-slot'] and all(len(d['real']) >= 2 and d['gaps'] and not d['finished'] for d in due.values()), due)
from shelving import shelving_seed  # noqa: E402
pairs = [p for p in shelving_seed.shelving_seed_pairs() if p[0] == 'ShelvingEmulation']
made = [pairs[0][1](**r) for r in pairs[0][2]] if pairs else []
check('the rows are seeded with the module and the class takes every field', len(pairs) == 1 and len(made) == 7 and E.owed(made[0]) == due['emulated-plywood'], pairs)
import importlib  # noqa: E402
capabilities = {t['name'] for t in importlib.import_module('maker_projects.custom.open_tools').OPEN_TOOLS}
patterns = {r['name'] for r in vars(importlib.import_module('material_origami.material_origami_seed')).get('SEED_LINE_PATTERNS')}
steps = json.loads(ROWS[0]['real_steps_json'])
check('PLYWOOD NAMES ITS TOOLS: laser, folding and CNC; the tools and the fold pattern named are rows that exist', len(steps) == 3
      and {s['tool_ref'] for s in steps if s['tool_ref']} <= capabilities and steps[1]['rule_ref'] in patterns, (steps, sorted(patterns)[:3]))
full = dict(ROWS[0], printed_state='tested', real_design_ref='d', real_simulation_ref='s', real_build_ref='b')
check('ONLY THE PAIR IS FINISHED: tested in print alone it is not, with all three real parts it is; built before simulated is refused, and so is a drawn one without a drawing',
      E.owed(full)['finished'] and not E.owed(dict(full, real_design_ref='', real_simulation_ref='', real_build_ref=''))['finished']
      and 'then simulated' in bad(lambda: E.owed(dict(full, real_simulation_ref=''))) and 'no printed design' in bad(lambda: E.owed(dict(ROWS[1], printed_state='drawn', printed_design_ref=''))))
products = importlib.import_module('engineered_items.engineered_items_seed')
items = next(p for p in products.ENGINEERED_ITEMS_SEED_PAIRS if p[0] == 'EngineeredItem')
rows = {r['name']: r for r in items[2]}
check('EACH SHELF IS A PRODUCT ONCE (%d), and those that emulate a building system point at that row' % len(rows), len(rows) == len(items[2]) == 7 and 'item:polari:framed-six-drawer-shelf' in rows
      and all(r['root_ref'] in due for r in rows.values() if r['root_ref']) and all(items[1](**r).level == 'product' for r in items[2]))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
