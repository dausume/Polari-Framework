"""mat-4 selftest: nylon / TPU / PHA printing facts in the one material model (parity with the printable reference
classes, fdm-printing grades before and after). material_printing_selftest (dma-8) is untouched.

  PYTHONPATH=<framework>:<framework>/modules python3 -m mech.custom.material_printing_more_selftest

The parity checks read the reference classes' constructor defaults; that import is test-only (the seed holds a
literal copy and imports nothing from materials_science).
"""
import importlib
import inspect
import sys
from types import SimpleNamespace

from materialsScience import material_coverage as cov
from materialsScience import material_view as mv
from materialsScience.material_vocabulary import canonical
from mech.custom import material_core as mc
from mech.custom import material_printing as mp
from mech.custom import material_printing_more as mpm
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as OPTIONS

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _manager(contribute=True):
    tables = {}
    for cls, rows in mc.core_seed_rows(OPTIONS).items():
        tables[cls] = {r['name']: SimpleNamespace(**r) for r in rows}
    if contribute:
        for cls, rows in mpm.seed_rows().items():
            for r in rows:
                assert r['name'] not in tables[cls], ('collides with material_core', r['name'])
                tables[cls][r['name']] = SimpleNamespace(**r)
    tables['MechMaterialOption'] = {o['name']: SimpleNamespace(**o) for o in OPTIONS}
    return SimpleNamespace(objectTables=tables)


M = _manager()
UNIT_OF = {'nozzle_temp_c': 'degC', 'bed_temp_c': 'degC', 'print_speed_mm_s': 'mm/s', 'drying_temp_c': 'degC', 'drying_time_h': 'h'}
COUNTS = dict(numeric=0, text=0)


def parity():
    for mat, d in mpm.CLASS_DEFAULTS.items():
        mod = importlib.import_module('materials_science.objects.referenceMaterials.threeDimensionalPrintable.%s' % mat)
        params = inspect.signature(getattr(mod, d['cls']).__init__).parameters
        cls_attr = {k: params[k].default for k in d if k not in ('cls', 'core')}
        check('%s: literal copy equals the %s class defaults' % (mat, d['cls']),
              cls_attr == {k: v for k, v in d.items() if k not in ('cls', 'core')}, cls_attr)
        core = d['core']
        for key, attr, spelling in mp.MIGRATION:
            got = mv.value(M, core, key, condition='fdm-print')
            if got is None or got.get('condition') != 'fdm-print':
                check('%s (%s) %s held in process@fdm-print' % (core, mat, key), False, got)
                continue
            if spelling in ('yes-no', 'text'):
                COUNTS['text'] += 1
                want = ('yes' if params[attr].default else 'no') if spelling == 'yes-no' else params[attr].default
                check('%s %s: class %s=%r -> %r' % (core, key, attr, params[attr].default, got['text']), got['text'] == want, got)
                continue
            COUNTS['numeric'] += 1
            ckey, _sec, factor, unit = canonical(spelling)
            attrs = attr if isinstance(attr, tuple) else (attr,)
            raw = [params[a].default for a in attrs]
            conv = [x * factor for x in raw]
            held = [got['low'], got['high']] if len(attrs) == 2 else [got['value']]
            shown = ', '.join('%s %g %s x %g = %g %s' % (a, x, UNIT_OF[spelling], factor, c, unit) for a, x, c in zip(attrs, raw, conv))
            check('%s %s parity: %s' % (core, key, shown), held == conv and got['unit'] == unit, (held, conv, got['unit']))
            check('%s %s: no source in the class -> undetermined prior naming the class' % (core, key),
                  got['basis'] == 'undetermined' and got['is_prior'] and d['cls'] in got['source'], got)
    t = mv.value(M, 'pa6', 'dryingTime', condition='fdm-print')
    check('hand check: nylon (PA6) drying 12 h = 43200 s', t['value'] == 43200.0 and t['unit'] == 's', t)
    params = inspect.signature(importlib.import_module(
        'materials_science.objects.referenceMaterials.threeDimensionalPrintable.tpu').TPU.__init__).parameters
    s = mv.value(M, 'tpu', 'hardnessShoreA')
    check("tpu Shore hardness: class '%s' -> %g Shore A" % (params['shoreHardness'].default, s['value']),
          s['value'] == float(params['shoreHardness'].default.rstrip('A')) and s['unit'] == 'Shore A', s)
    e = mv.value(M, 'tpu', 'elongationAtBreak')
    check('tpu elongation at break: class %g %% -> %g %%' % (params['elongationAtBreak'].default, e['value']),
          e['value'] == params['elongationAtBreak'].default and e['unit'] == '%', e)


def identity():
    check("'nylon' is not made an alias of pa6 (nylon also names PA12 / PA66)", mv.resolve(M, 'nylon') is None)
    check('tpu is its own material, not tpu-mdi / tpu-tdi', mv.resolve(M, 'tpu').name == 'tpu'
          and mv.resolve(M, 'thermoplastic-polyurethane').name == 'tpu')
    check('pha resolves by its long name', mv.resolve(M, 'polyhydroxyalkanoate').name == 'pha')
    vals = [r for r in M.objectTables['MaterialPropertyValue'].values() if r.provenance_id == mpm.PROV]
    check('every value of this slice is an undetermined prior (no invented citation): %d values' % len(vals),
          vals and all(r.is_prior and r.basis == 'undetermined' and r.notes for r in vals))


def grades():
    before = _manager(contribute=False)
    rows = []
    for mat in ('pa6', 'tpu', 'pha'):
        b = cov.evaluate(before, mat, 'fdm-printing')
        a = cov.evaluate(M, mat, 'fdm-printing')
        rows.append((mat, b.get('status', 'unknown material'), a['status']))
        check('%s fdm-printing: %s -> %s, reading nozzleTemperature from process@fdm-print' % rows[-1],
              a['status'] == 'provisional' and any(p['property'] == 'nozzleTemperature' and 'prior' in p['why'] for p in a['provisional'])
              and set(a['optional_held']) == {'bedTemperature', 'printSpeed'}, a)
    for r in rows:
        print('  grade  %-5s fdm-printing  %-17s -> %s' % r)


def main():
    for part in (parity, identity, grades):
        try:
            part()
        except Exception as exc:                                       # a crash is a failure, named
            import traceback
            traceback.print_exc()
            check('%s ran without error' % part.__name__, False, repr(exc))
    rows = mpm.seed_rows()
    print('counts: 3 classes (nylon -> pa6, tpu, pha), %d numeric + %d text fdm-print values checked; contributes %d '
          'materials, %d sections, %d values' % (COUNTS['numeric'], COUNTS['text'], len(rows['MaterialsScienceMaterial']),
                                                 len(rows['MaterialSection']), len(rows['MaterialPropertyValue'])))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
