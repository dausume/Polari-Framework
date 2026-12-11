"""
Self-test for two live-admission / restore fixes (2026-12-11, found in the holiday merge tests):

1. A module admitted LIVE (POST /modules/<m>/admit) got only the seed rows of its own classes. Rows it seeds into
   classes it does not own (its AnalysisDefinition / SolutionDefinition rows, core material rows) were dropped by the
   per-module class filter and appeared only at the next boot (`bpc-run-*`, `jig-run-*` "not found" after admit).
   Fix: polariServer._scopedSeed3dPairs(only_classes, admitted_module) adds the pairs that exist only while that
   module is enabled (the list built twice, once with the module hidden via module_gating.hidden_module).
2. DB restore's orphan repair rebuilt a gated-out module's table as a dynamic class and served it (GET /JigStrategy
   200 while jig_generation was off). Fix: createClassAPI skips tables / registry entries whose class is in the code
   (polServer.allDefClassList) but gated out (not in defClassList).

No server boot: stub self / manager objects, a temporary sqlite file.

Run from polari-framework/:
    python3 -m moduleService.selftest_live_admit_seeds
"""
import contextlib
import io
import os
import sqlite3
import sys
import tempfile
import threading
import types

PASS = 0
FAIL = 0


def check(label, condition, detail=''):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f'  ok: {label}')
    else:
        FAIL += 1
        print(f'  FAIL: {label} {detail}')


from polariApiServer import module_gating as G  # noqa: E402
from polariApiServer.polariServer import polariServer as PS  # noqa: E402
from polariApiServer.createClassAPI import createClassAPI as CC  # noqa: E402

print('== hidden_module: per thread, nested, restored ==')
os.environ.pop('POLARI_MODULES', None)
mod = 'jig_generation'
base = G.module_enabled(mod)
with G.hidden_module(mod):
    inside = G.module_enabled(mod)
    seen_other = []
    t = threading.Thread(target=lambda: seen_other.append(G.module_enabled(mod)))
    t.start()
    t.join()
    with G.hidden_module('plant_composites'):
        both = (G.module_enabled(mod), G.module_enabled('plant_composites'))
    after_inner = G.module_enabled('plant_composites')
check('module enabled outside the block (no POLARI_MODULES)', base is True)
check('hidden inside the block', inside is False)
check('another thread still sees it enabled', seen_other == [True], seen_other)
check('nested hide covers both, inner restore keeps the outer', both == (False, False) and after_inner is True)
check('restored after the block', G.module_enabled(mod) is True)

print('== _scopedSeed3dPairs: own classes + the admitted module\'s rows into foreign classes ==')
ANALYSES = [dict(name='jgn-run-a'), dict(name='jgn-run-b')]
MATS = [dict(name='steel-s235')]
OWN = [dict(name='strategy-1')]
PAGES_BASE = [dict(name='page-core')]


def fake_pairs(self):
    on = G.module_enabled('jig_generation')
    pairs = [('DisplayDefinition', object, PAGES_BASE + ([dict(name='page-jig')] if on else [])),
             ('MaterialsScienceMaterial', object, MATS),            # always present: not the module's
             ('Mesh3DDefinition', object, [dict(name='cube')])]
    if on:
        pairs += [('JigStrategy', object, OWN), ('AnalysisDefinition', object, ANALYSES)]
    return pairs


me = types.SimpleNamespace()
me._seed3dPairs = lambda: fake_pairs(me)
me._seedPairKey = PS._seedPairKey
scoped = lambda oc, am=None: PS._scopedSeed3dPairs(me, oc, am)  # noqa: E731
with contextlib.redirect_stdout(io.StringIO()):
    full = scoped(None)
    boot_pass = scoped({'JigStrategy'})
    live = scoped({'JigStrategy'}, 'jig_generation')
names = lambda ps: [p[0] for p in ps]  # noqa: E731
check('monolithic pass: every pair', len(full) == 5, names(full))
check('per-module boot pass (no admitted_module): own class only, as before', names(boot_pass) == ['JigStrategy'],
      names(boot_pass))
check('live admit: own class + DisplayDefinition (its page) + AnalysisDefinition, in list order',
      names(live) == ['JigStrategy', 'DisplayDefinition', 'AnalysisDefinition'], names(live))
check('live admit: pairs that exist without the module (materials, meshes) are not re-run',
      'MaterialsScienceMaterial' not in names(live) and 'Mesh3DDefinition' not in names(live))
check('seed lists pass through untouched (same objects)', [p for p in live if p[0] == 'AnalysisDefinition'][0][2]
      is ANALYSES)
check('the gate is restored after the scoped build', G.module_enabled('jig_generation') is True)
check('seed pair key: class + names; malformed pair gets a key, never raises',
      PS._seedPairKey(('A', object, [dict(name='x'), 'raw'])) == ('A', ('x', "'raw'"))
      and PS._seedPairKey(('bad',))[0] == '?')

print('== orphan repair + dynamic-class restore skip gated-out code classes ==')


class Gated:            # a code class whose module is gated out here
    pass


class Served:
    pass


Gated.__name__, Served.__name__ = 'JigStrategy', 'MaterialsScienceMaterial'
from polariDBmanagement.sqlite_adapter import SqliteAdapter  # noqa: E402

tmp = tempfile.mkdtemp(prefix='admitseeds-')
ad = SqliteAdapter('t', tmp)
con = sqlite3.connect(ad.dbFilePath)
con.execute('CREATE TABLE JigStrategy (id TEXT, name TEXT)')
con.execute("INSERT INTO JigStrategy VALUES ('1', 'clinch-toggle-press')")
con.commit()
con.close()


def mgr(served, all_):
    return types.SimpleNamespace(db=types.SimpleNamespace(adapter=ad), objectTypingDict={},
                                 polServer=types.SimpleNamespace(defClassList=served, allDefClassList=all_))


buf = io.StringIO()
m = mgr([Served], [Served, Gated])
with contextlib.redirect_stdout(buf):
    CC._repairOrphanedDynamicClasses(m, ad.dbFilePath)
out = buf.getvalue()
check('gated-out table is reported and not repaired', 'gated-out modules' in out and 'JigStrategy' in out
      and 'orphaned' not in out and 'JigStrategy' not in m.objectTypingDict, out)
con = sqlite3.connect(ad.dbFilePath)
check('its rows stay on disk', con.execute('SELECT count(*) FROM JigStrategy').fetchone()[0] == 1)
con.close()

buf = io.StringIO()
m_old = mgr([], [])                       # no catalogue (old manager / class truly unknown): still an orphan
with contextlib.redirect_stdout(buf):
    try:
        CC._repairOrphanedDynamicClasses(m_old, ad.dbFilePath)
    except Exception:                     # the stub manager cannot finish a real repair; detection is the point
        pass
check('a table whose class is NOT in the code is still found as an orphan', 'Found 1 orphaned' in buf.getvalue(),
      buf.getvalue()[:300])

con = sqlite3.connect(ad.dbFilePath)
con.execute('CREATE TABLE _dynamic_class_registry (className TEXT, displayName TEXT, variablesJson TEXT, '
            'registerCRUDE INT, isStateSpaceObject INT, displayFieldsJson TEXT, fieldsPerRow INT, inheritsFromJson TEXT)')
con.execute("INSERT INTO _dynamic_class_registry VALUES ('JigStrategy', 'Jig', '[]', 1, 0, NULL, 1, NULL)")
con.commit()
con.close()
buf = io.StringIO()
m = mgr([Served], [Served, Gated])
with contextlib.redirect_stdout(buf):
    CC.restoreDynamicClasses(m, ad.dbFilePath)
check('registry entry for a gated-out code class is skipped, entry kept',
      'gated-out module class' in buf.getvalue() and 'JigStrategy' not in m.objectTypingDict, buf.getvalue()[:300])

print(f'\n{PASS}/{PASS + FAIL} checks passed')
sys.exit(1 if FAIL else 0)
