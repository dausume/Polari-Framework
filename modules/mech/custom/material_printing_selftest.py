"""dma-8 selftest: printing materials in the one material model (parity, fdm-printing grade, printed abs / asa,
free-text resolution, creep requirement). Hand-checked values; existing material selftests are untouched.

  PYTHONPATH=<framework>:<framework>/modules python3 -m mech.custom.material_printing_selftest

The parity checks read the printable reference classes' constructor defaults (the attributes those classes set);
that import is test-only: the seed itself holds a literal copy and imports nothing from materials_science.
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


def _manager():
    tables = {}
    for cls, rows in mc.core_seed_rows(OPTIONS).items():
        tables[cls] = {r['name']: SimpleNamespace(**r) for r in rows}
    tables['MechMaterialOption'] = {o['name']: SimpleNamespace(**o) for o in OPTIONS}
    return SimpleNamespace(objectTables=tables)


M = _manager()
UNIT_OF = {'nozzle_temp_c': 'degC', 'bed_temp_c': 'degC', 'print_speed_mm_s': 'mm/s', 'drying_temp_c': 'degC', 'drying_time_h': 'h'}


def parity():
    for mat, d in mp.CLASS_DEFAULTS.items():
        mod = importlib.import_module('materials_science.objects.referenceMaterials.threeDimensionalPrintable.%s' % mat)
        params = inspect.signature(getattr(mod, d['cls']).__init__).parameters
        cls_attr = {k: params[k].default for k in d if k != 'cls'}
        check('%s: literal copy equals the %s class defaults' % (mat, d['cls']),
              cls_attr == {k: v for k, v in d.items() if k != 'cls'}, cls_attr)
        for key, attr, spelling in mp.MIGRATION:
            got = mv.value(M, mat, key, condition='fdm-print')
            if got is None or got.get('condition') != 'fdm-print':
                check('%s %s held in process@fdm-print' % (mat, key), False, got)
                continue
            if spelling in ('yes-no', 'text'):
                want = ('yes' if params[attr].default else 'no') if spelling == 'yes-no' else params[attr].default
                check('%s %s: class %s=%r -> %r' % (mat, key, attr, params[attr].default, got['text']), got['text'] == want, got)
                continue
            ckey, _sec, factor, unit = canonical(spelling)
            attrs = attr if isinstance(attr, tuple) else (attr,)
            raw = [params[a].default for a in attrs]
            conv = [x * factor for x in raw]
            held = [got['low'], got['high']] if len(attrs) == 2 else [got['value']]
            shown = ', '.join('%s %s x %g = %g %s' % (a, '%g %s' % (x, UNIT_OF[spelling]), factor, c, unit)
                              for a, x, c in zip(attrs, raw, conv))
            check('%s %s parity: %s' % (mat, key, shown), held == conv and got['unit'] == unit, (held, conv, got['unit']))
            check('%s %s states its basis (no source in the class -> undetermined prior)' % (mat, key),
                  got['basis'] == 'undetermined' and got['is_prior'] and d['cls'] in got['source'], got)
    t = mv.value(M, 'abs', 'dryingTime', condition='fdm-print')
    check('hand check: abs drying 4.0 h = 14400 s', t['value'] == 14400.0 and t['unit'] == 's', t)


def fdm_grade():
    e = cov.evaluate(M, 'pla', 'fdm-printing')
    check('pla grades valid or provisional for fdm-printing (got %s)' % e['status'], e['status'] in ('valid', 'provisional'), e)
    check('pla fdm-printing reads nozzleTemperature from process@fdm-print and names why it is provisional',
          e['status'] != 'provisional' or any(p['property'] == 'nozzleTemperature' and 'prior' in p['why'] for p in e['provisional']), e)
    check('pla optional bed temperature and print speed are seen', set(e['optional_held']) == {'bedTemperature', 'printSpeed'}, e)
    for mat in ('petg', 'abs', 'asa'):
        s = cov.evaluate(M, mat, 'fdm-printing')['status']
        check('%s grades %s for fdm-printing (not invalid)' % (mat, s), s in ('valid', 'provisional'))
    check('a material with no fdm-print route stays invalid for fdm-printing (stainless-316l)',
          cov.evaluate(M, 'stainless-316l', 'fdm-printing')['status'] == 'invalid')
    check('the 80/20 FRP still declares fdm-print not applicable (excluded)', cov.evaluate(M, '8020-frp', 'fdm-printing')['status'] == 'excluded')


def printed_conditions():
    bulk = {'abs': (2.2e9, 0.35, 42e6), 'asa': (2.3e9, 0.35, 45e6)}       # abs: mech registry prior; asa: material_printing prior
    # cite-1 (PRINTED_MATERIAL_DATA_R1): E and tensile in each printed condition are now cited values that replace the
    # bulk x PRINT_FACTORS knob priors (nu stays the bulk knob):
    #   abs XY  PolyLite ABS TDS V5.5 "Young's modulus (X-Y) 2246.6 MPa", "Tensile strength (X-Y) 33.4 MPa"
    #   abs Z   same TDS "(Z) 2080.9 MPa", "(Z) 29.7 MPa"
    #   asa XY  Prusament ASA TDS v1.1 Horizontal "Tensile Modulus 1.6 GPa", "Tensile Yield Strength 42 MPa"
    #   asa Z   Polymaker ASA TDS "(Z) 1965 MPa", "(Z) 32 MPa"
    cited = {('abs', 'printed-XY'): (2246.6e6, 33.4e6), ('abs', 'printed-Z'): (2080.9e6, 29.7e6),
             ('asa', 'printed-XY'): (1.6e9, 42e6), ('asa', 'printed-Z'): (1965e6, 32e6)}
    for mat, (E, nu, uts) in bulk.items():
        for cond, f in mc.PRINT_FACTORS.items():
            el = mv.fem_elastic(M, mat, condition=cond)
            ce, cts = cited[(mat, cond)]
            check('%s %s: E = %.5g Pa cited (replaces the knob %.3g x %s = %.4g Pa)' % (mat, cond, ce, E, f['E'], E * f['E']),
                  el['ok'] and abs(el['E'] - ce) < 1e-3 and el['nu'] == nu, el)
            ts = mv.value(M, mat, 'tensileStrength', condition=cond)
            check('%s %s: tensile = %.4g Pa cited (replaces %.3g x %s), resolved in its own condition' % (
                mat, cond, cts, uts, f['strength']), ts['condition'] == cond and abs(ts['value'] - cts) < 1e-3, ts)
            for key in ('youngsModulus', 'tensileStrength'):
                v = mv.value(M, mat, key, condition=cond)
                check('%s %s %s reports its status (basis %s, prior %s)' % (mat, cond, key, v['basis'], v['is_prior']),
                      v['basis'] in ('cited', 'measured') and v['source'] or v['is_prior'], v)
            g = cov.evaluate(M, mat, 'linear-elastic', cond)
            check('%s %s linear-elastic is provisional and says why' % (mat, cond), g['status'] == 'provisional' and g['provisional'], g)
    asa = [r for r in M.objectTables['MaterialPropertyValue'].values() if r.material_name == 'asa']
    # cite-1: asa now also holds values read from named datasheets; each cited one names its URL and the date read
    check('every asa value is a prior with its basis stated, or cited with its URL and date read (no invented citation)',
          asa and all((r.is_prior and r.basis in ('knob', 'undetermined') and r.notes)
                      or (r.basis == 'cited' and 'https://' in r.source and 'read 2026-11-28' in r.source and r.notes)
                      for r in asa),
          [(r.name, r.basis, r.is_prior) for r in asa if not (r.is_prior and r.basis in ('knob', 'undetermined'))
           and not (r.basis == 'cited' and 'https://' in r.source)])
    check('asa resolves by its long name alias', mv.resolve(M, 'acrylonitrile-styrene-acrylate').name == 'asa')


def text_resolution():
    r = mv.resolve_text(M, 'PLA (generic)')
    check("'PLA (generic)' resolves to pla (matched by %r)" % r.get('matched_by'), r['ok'] and r['material'] == 'pla', r)
    for text, want in (('ABS', 'abs'), ('ASA', 'asa'), ('PETG (standard)', 'petg'), ('aluminum 6061', 'aluminium-6061-t6')):
        check('%r resolves to %s' % (text, want), mv.resolve_text(M, text).get('material') == want, mv.resolve_text(M, text))
    u = mv.resolve_text(M, 'Unobtainium 9000')
    check('unknown text resolves to nothing and says so: %s' % u.get('error'), not u['ok'] and 'names no core material' in u['error'], u)
    q = mv.resolve_text(M, 'PLA (carbon fibre)')
    check('a non-generic qualifier is not dropped (PLA-CF is not PLA)', not q['ok'] and 'not a generic one' in q['error'], q)


def creep():
    e = cov.evaluate(M, 'pla', 'creep')
    names = {x['property'] for x in e['missing']}
    check('a sustained-load check on pla grades invalid for creep', e['status'] == 'invalid', e)
    check('it names the missing data: %s' % ', '.join(sorted(names)), names == {'creepModulus', 'creepRuptureStrength'}, e)
    a = cov.assert_valid(M, 'asa', 'creep', condition='printed-XY')
    check('assert_valid refuses printed asa under sustained load: %s' % a.get('error'), not a['ok'] and 'creepModulus' in a['error'], a)
    grades = {n: cov.evaluate(M, n, 'creep')['status'] for n in M.objectTables['MaterialsScienceMaterial']}
    check('no material grades valid or provisional for creep (no creep data held yet)',
          all(s in ('invalid', 'excluded') for s in grades.values()), {k: v for k, v in grades.items() if v not in ('invalid', 'excluded')})
    check('creep is a requirement row', any(r['name'] == 'creep' for r in cov.requirement_rows()))
    out = cov.refresh_coverage(M, material='petg')
    row = M.objectTables['MaterialCoverage'].get('petg@creep')
    check('refresh_coverage writes petg@creep = invalid', out['ok'] and row and row['status'] == 'invalid', row)


def main():
    for part in (parity, fdm_grade, printed_conditions, text_resolution, creep):
        try:
            part()
        except Exception as exc:                                       # a crash is a failure, named
            import traceback
            traceback.print_exc()
            check('%s ran without error' % part.__name__, False, repr(exc))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
