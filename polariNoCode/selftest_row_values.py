"""
A second boot, without one: every seeded row of the modules named becomes an object of its class with the numbers of its may-be-unknown fields as text, as the database gives them back; the analyses
must answer as they do on the seeds. Run: PYTHONPATH=.:modules:polariApiServer python3 -m polariNoCode.selftest_row_values
"""
import importlib
import json
import sys
import types

from polariNoCode.row_values import may_be_unknown, number, value

_ok = []


def check(what, good, seen=None):
    _ok.append(bool(good))
    print('%s: %s%s' % ('PASS' if good else 'FAIL', what, '' if good else '  %s' % str(seen)[:600]))


def second_boot(module):
    """(manager as after a restart, how many numbers became text)"""
    seeds, basis = (importlib.import_module('%s.%s_%s' % (module, module, x)) for x in ('seed', 'basis'))
    T, n = {}, 0
    for cn, rows in seeds.SEEDS.items():
        cls = getattr(basis, cn)
        T[cn] = {}
        for i, r in enumerate(rows):
            o = object.__new__(cls)
            for k, v in r.items():
                if k in may_be_unknown(cls) and isinstance(v, (int, float)):
                    v, n = str(v), n + 1
                object.__setattr__(o, k, v)
            for k in may_be_unknown(cls) - set(r):
                object.__setattr__(o, k, None)
            T[cn][i] = o
    return types.SimpleNamespace(objectTables=T), n


check('text to number: 1 stays whole, 1.5, 1.7241e-08; None and blank are unknown; a word, nan and inf stay text', [number(x) for x in ('1', '1.5', '1.7241e-08', 'None', '', 'M3', 'nan', 'inf')] == [1, 1.5, 1.7241e-08, None, None, 'M3', 'nan', 'inf'])


class Row:
    def __init__(self, name='', count=None, manager=None):
        self.name, self.count = name, count


check('only fields stated as None are touched: a name of digits stays a name', value(Row('12', '12'), 'name') == '12' and value(Row('12', '12'), 'count') == 12 and value(dict(count='12'), 'count') == '12')
CALLS = {'mech_pulleys': [('arm_suite:arm_suite', {}), ('joint_seat:joint_seat', dict(drive='majd-openarm-a-rods-joint2', hung_kg=4, hung_at_mm=60)), ('rod_pair:rod_pair', dict(torque_nm=8, apart_mm=135, angle_deg=45, hub_mm=30, room_mm=46, reach_mm=98))],
         'mech_fasteners': [('mill_start:mill_start', dict(material_kind='aluminium', cutter_mm=3, flutes=1, rpm_most=24000, wide_share=1))]}
for module, calls in CALLS.items():
    M, n = second_boot(module)
    check('%s: there are numbers that a restart turns into text (%d)' % (module, n), n > 0)
    for ref, kw in calls:
        f = getattr(importlib.import_module('%s.custom.%s' % (module, ref.split(':')[0])), ref.split(':')[1])
        try:
            a, b = (json.dumps(f(m, **kw), sort_keys=True, default=str) for m in (None, M))
        except Exception as e:                                                        # noqa: BLE001 - the failure seen live
            a, b = 1, repr(e)
        check('%s answers the same after a restart' % ref.split(':')[1], a == b, b)
M, _ = second_boot('mech_fasteners')
seeds = importlib.import_module('mech_fasteners.mech_fasteners_seed')
other, asked = [], 0
SAY = dict(size_mm=5, long_mm=16, load_n=20, d_mm=5, cutter_mm=3, flutes=1, rpm_most=24000, wide_share=1, material_kind='aluminium', torque_nm=0.5, load_angle_deg=0, years=1)
for a in seeds.SEED_ANALYSES:
    mod, fn = a['callable_ref'].split(':')
    f, kw = getattr(importlib.import_module(mod), fn), {k: v for k, v in SAY.items() if k in json.loads(a['params_json'])}
    out = []
    for m in (types.SimpleNamespace(objectTables={}), M):
        try:
            out.append(json.dumps(f(m, **kw), sort_keys=True, default=str))
        except Exception as e:                                                        # noqa: BLE001
            out.append(repr(e))
    asked += '"ok": true' in out[0]
    if out[0] != out[1]:
        other.append((a['name'], out[1][:160]))
check('all %d analyses of mech_fasteners, %d of them with an answer, say the same after a restart' % (len(seeds.SEED_ANALYSES), asked), not other, other)
print('%d/%d checks passed' % (sum(_ok), len(_ok)))
sys.exit(0 if all(_ok) else 1)
