"""Selftest: ROWS AFTER A RESTART. A number field whose default is None gets a TEXT column, so 1.5 comes back as '1.5' at the next boot (found by econ on a live boot, 2026-12-31; its root lies in the core). Here every
such field of this module's rows is made text, as after a restart, and the module's own selftests are run on them: they must say the same as on fresh rows. From modules/: PYTHONPATH=.:.. python3 -m robot_mounts.restart_selftest"""
import contextlib
import io
import os
import re
import runpy
import sys
import types

from robot_mounts.custom import mount_map as MM

HERE = os.path.dirname(os.path.abspath(__file__))
SUITES = ('robot_mounts_selftest', 'sleeve_mechanism_selftest', 'tool_heads_selftest', 'arm_state_selftest', 'arm_controllers_selftest')
ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


declared = {'float': set(), 'int': set()}
for f in os.listdir(os.path.join(HERE, 'objects', 'mounts')):
    if f.endswith('.py'):
        for n, t in re.findall(r'\b([a-z_0-9]+): (float|int) = None', open(os.path.join(HERE, 'objects', 'mounts', f)).read()):
            declared[t].add(n)
check('THE LIST IS THAT OF THE CLASSES: %d number fields and %d whole ones have None for a default' % (len(declared['float']), len(declared['int'])), declared['float'] == MM.FLOATS and declared['int'] == MM.WHOLES,
      (declared['float'] ^ MM.FLOATS, declared['int'] ^ MM.WHOLES))
real, turned = types.SimpleNamespace, [0]


class Restarted(real):
    """a row as it comes back: those numbers are text"""

    def __init__(self, **k):
        for n, v in list(k.items()):
            if (n in MM.FLOATS or n in MM.WHOLES) and isinstance(v, (int, float)) and not isinstance(v, bool) and 'name' in k:
                k[n] = str(v)
                turned[0] += 1
        super().__init__(**k)


def run(suite, rows):
    types.SimpleNamespace = rows
    for m in [m for m in sys.modules if m.startswith('robot_mounts.') and m.endswith('_selftest') and m != __name__]:
        del sys.modules[m]                                          # they borrow rows from one another: build them anew
        vars(sys.modules['robot_mounts']).pop(m.rsplit('.', 1)[1], None)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            runpy.run_module('robot_mounts.' + suite, run_name='__main__')
    except SystemExit:
        pass
    except Exception as exc:  # noqa: BLE001 - the text of whatever broke is the answer
        out.write('\nFAIL broke: %r' % exc)
    finally:
        types.SimpleNamespace = real
    lines = out.getvalue().splitlines()
    return sum(q.startswith('PASS') for q in lines), [q[:200] for q in lines if q.startswith('FAIL')]


for s in SUITES:
    fresh, before = run(s, real), turned[0]
    again = run(s, Restarted)
    check('%s: %d checks pass on fresh rows, %d after a restart, %d numbers were text' % (s, fresh[0], again[0], turned[0] - before), fresh[0] > 0 and again == fresh and not fresh[1] and turned[0] > before, (fresh[1][:2], again[1][:3]))
check('the restart was real: numbers did come back as text', turned[0] > 0)
check('words stay words, an empty one is nothing', MM._g(dict(mass_kg='heavy'), 'mass_kg') == 'heavy' and MM._g(dict(mass_kg=''), 'mass_kg') is None and MM._g(dict(mass_kg='1.5'), 'mass_kg') == 1.5 and MM._g(dict(name='15'), 'name') == '15'
      and MM._g(dict(lock_positions='4'), 'lock_positions') == 4)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
