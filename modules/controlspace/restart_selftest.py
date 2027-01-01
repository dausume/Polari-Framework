"""Selftest: CONTROL DESIGNS AFTER A RESTART. ControlDesign's period_s, frac_bits and report_every have None for a default, so their columns are TEXT and 15 comes back as '15' (econ, on a live boot, 2026-12-31). The module's
own selftests are run on such rows and must say the same as on fresh ones. From modules/: PYTHONPATH=.:.. python3 -m controlspace.restart_selftest"""
import contextlib
import io
import os
import re
import runpy
import sys
import types

from controlspace.custom.control_sim import as_number

SUITES = ('controlspace_rows_selftest', 'controlspace_selftest', 'control_layers_selftest', 'control_compile_selftest', 'control_analyses_selftest', 'control_binding_selftest', 'control_vm_selftest')
HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = ('period_s', 'frac_bits', 'report_every')
ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


real, turned = types.SimpleNamespace, [0]


class Restarted(real):
    """a row as it comes back: those numbers are text"""

    def __init__(self, **k):
        for n in KEYS:
            if n in k and 'name' in k and isinstance(k[n], (int, float)) and not isinstance(k[n], bool):
                k[n] = str(k[n])
                turned[0] += 1
        super().__init__(**k)


def run(suite, rows):
    types.SimpleNamespace = rows
    for m in [m for m in sys.modules if m.startswith('controlspace.') and m.endswith('_selftest') and m != __name__]:
        del sys.modules[m]
        vars(sys.modules['controlspace']).pop(m.rsplit('.', 1)[1], None)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            runpy.run_module('controlspace.' + suite, run_name='__main__')
    except SystemExit:
        pass
    except Exception as exc:  # noqa: BLE001 - the text of whatever broke is the answer
        out.write('\nFAIL broke: %r' % exc)
    finally:
        types.SimpleNamespace = real
    lines = out.getvalue().splitlines()
    return sum(q.startswith('PASS') for q in lines), [q[:200] for q in lines if q.startswith('FAIL')]


found = set()
for f in os.listdir(os.path.join(HERE, 'objects', 'control')):
    if f.endswith('.py'):
        found |= set(re.findall(r'\b([a-z_0-9]+): (?:float|int) = None', open(os.path.join(HERE, 'objects', 'control', f)).read()))
check('the list is that of the classes: %s' % ', '.join(sorted(found)), found == set(KEYS), found)
for s in SUITES:
    if not os.path.exists(os.path.join(HERE, s + '.py')):
        continue
    fresh, before = run(s, real), turned[0]
    again = run(s, Restarted)
    check('%s: %d checks pass on fresh rows, %d after a restart, %d numbers were text' % (s, fresh[0], again[0], turned[0] - before), fresh[0] > 0 and again == fresh and not fresh[1] and turned[0] > before, (fresh[1][:2], again[1][:3]))
check('numbers and words', as_number('15') == 15 and isinstance(as_number('15'), int) and as_number('0.001') == 0.001 and as_number('1e-3') == 0.001 and as_number('') is None and as_number('fast') == 'fast' and as_number(None) is None)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
