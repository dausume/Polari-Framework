"""Selftest of maker_kits.custom.handles.  From modules/: PYTHONPATH=.:.. python3 -m maker_kits.handles_selftest"""
import importlib
import sys

from maker_kits.custom import handles as H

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


P = importlib.import_module('shelving.custom.printed_unit')
u = P.unit(**P.FIRST)
l = P.loads(u)
MU = 0.12                                   # PLA on PLA at rest, Santana et al. 2021, doi 10.1177/1464420720978997 (as in mech_step_settle_selftest)
start, end = H.pull_needed(l['contents_n'] + l['drawer_n'], MU), H.pull_needed(l['front_n'] + l['rear_n'], MU)
check('THE PULL A FULL DRAWER ASKS: %.1f N to start it, %.1f N as it comes right out, where the tail presses up and the front down (friction 0.12)' % (start, end), 2 < start < 3 and end > 4 * start, (start, end))
by = {h['name']: h for h in H.PROPOSED}
res = {n: H.who(h, end) for n, h in by.items()}
light = {n: H.who(h, start) for n, h in by.items()}
for n, r in res.items():
    print('  %-24s people %-3s  accessible %-5s  robots for certain: %s; not known: %d; no: %d' % (n, r['people']['verdict'], r['accessible'], ', '.join(light[n]['sure']) or '-', len(r['not_known']),
                                                                                          len(r['robots']) - len(r['sure']) - len(r['not_known'])))
check('A ROUND KNOB SUITS FINGERS BUT IS NOT ACCESSIBLE (it must be pinched); a bar or slot with room for two fingers is both', res['round knob']['people']['verdict'] == 'yes'
      and res['round knob']['accessible'] is False and all(res[n]['accessible'] and res[n]['people']['verdict'] == 'yes' for n in ('bar pull', 'hook slot in the front')) and res['flat tab']['people']['verdict'] == 'no')
so = light['hook slot in the front']['robots']['handler-so-101'], res['hook slot in the front']['robots']['handler-so-101']
check('ONE ARM\'S ANSWER DEPENDS ON THE LOAD: the SO-101 (3 N) starts the full drawer by the slot (%s) and cannot bring it right out (%s: %s)' % (so[0]['verdict'], so[1]['verdict'], so[1]['why'][0]), so[0]['verdict'] == 'yes' and so[1]['verdict'] == 'no')
omx = H.suits(by['bar pull'], next(r for r in H.HANDLERS if r['name'] == 'handler-openmanipulator-x'), start)
check('A JAW THAT DOES NOT CLOSE FAR ENOUGH IS A NO (OpenManipulator-X on a 12 mm bar: %s); what a maker does not state is never a yes' % omx['why'][0], omx['verdict'] == 'no' and light['thick bar pull']['robots']['handler-openmanipulator-x']['verdict'] == 'unknown'
      and all(g['verdict'] != 'yes' for r in light.values() for n, g in r['robots'].items() if next(x for x in H.HANDLERS if x['name'] == n)['pull_N'] < 0))
small, stiff = H.who(H.handle('pea', 'knob', 8, 20, 0, 8, 40, 'shape'), start), H.who(by['round knob'], 19.0)
check('REFUSED OR NO: a knob too small, a pull too hard, a slot with a width, a kind not known', small['people']['verdict'] == 'no' and stiff['people']['verdict'] == 'no'
      and bad(lambda: H.handle('x', 'slot', 5, 5, 5, 5, 5, 'shape')) and bad(lambda: H.handle('x', 'rope', 5, 5, 5, 5, 5, 'shape')))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
