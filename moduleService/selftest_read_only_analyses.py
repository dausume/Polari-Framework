"""
@module moduleService.selftest_read_only_analyses

Dustin 2026-12-10: a solution whose graph is DirectInvocation -> AnalysisCall -> ReturnValue over analyses declared
`read_only` (polariNoCode.analysis_calls) runs WITHOUT the single-writer lease. This checks every declaration in the
framework: each function marked read_only (by @read_only or moduleService.door_reads.mark_read_only) is scanned,
transitively through framework code, for persistence - a declared read that can reach a write fails here.

Run: PYTHONPATH=.:modules python3 -m moduleService.selftest_read_only_analyses
"""
import importlib
import inspect
import os
import re
import sys

from moduleService.door_reads import reachable_writes
from polariNoCode.analysis_calls import is_read_only

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [' + extra + ']') if extra and not cond else ''))


declaring = []
for base, _dirs, files in os.walk(os.path.join(ROOT, 'modules')):
    for f in files:
        if f.endswith('.py') and not f.endswith('selftest.py'):
            path = os.path.join(base, f)
            text = open(path, encoding='utf-8', errors='replace').read()
            if re.search(r'(?m)^@read_only$|^mark_read_only\(', text):
                declaring.append(os.path.relpath(path, os.path.join(ROOT, 'modules'))[:-3].replace(os.sep, '.'))
marked, bad = 0, {}
for mod_name in sorted(declaring):
    mod = importlib.import_module(mod_name)
    for name, fn in inspect.getmembers(mod, inspect.isfunction):
        if fn.__module__ == mod.__name__ and is_read_only(fn):
            marked += 1
            w = reachable_writes(fn)
            if w:
                bad['%s.%s' % (mod_name, name)] = w[:2]
print('%d modules declare %d read-only analyses' % (len(declaring), marked))
check('read-only declarations found (door reads + configured-page reads)', marked >= 140, str(marked))
check('no function declared read_only can reach a write', not bad, str(bad)[:600])
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
