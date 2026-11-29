"""mat-4 selftest: casting's process facts in the one material model (parity with the mirrors, old ids resolve,
coverage grades). Hand-checked conversions; casting_selftest is untouched.

  PYTHONPATH=<framework>:<framework>/modules python3 -m casting.material_process_selftest

The stub core holds the materials casting points at: materialsScience's own seeds (waxes, bio steels, zinc-metal) and
'pla' stubbed by name (mech contributes it; casting does not import mech).
"""
import sys
from types import SimpleNamespace

from materialsScience import material_coverage as cov
from materialsScience import material_view as mv
from materialsScience.material_vocabulary import canonical
from casting.casting_seed import SEED_MASTER_FEEDSTOCKS, SEED_METAL_THERMAL
from casting.custom import material_process as cmp

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _core_materials():
    from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.material_process_seed import seed_rows as msci_rows
    return SEED_MS_MATERIALS + SEED_BIO_ALLOY_MATERIALS + msci_rows()['MaterialsScienceMaterial'] + [dict(name='pla')]


def _manager(contribute=True):
    tables = {'MaterialsScienceMaterial': {}, 'MaterialSection': {}, 'MaterialPropertyValue': {}}
    for r in _core_materials():
        tables['MaterialsScienceMaterial'][r['name']] = SimpleNamespace(**dict(dict(aliases_json='[]'), **r))
    if contribute:
        for cls, rows in cmp.seed_rows().items():
            for r in rows:
                tables[cls][r['name']] = SimpleNamespace(**dict(dict(aliases_json='[]'), **r))
        tables['CastingMaterialThermalProfile'] = {r['name']: SimpleNamespace(**r) for r in SEED_METAL_THERMAL}
        tables['MasterFeedstockDefinition'] = {r['name']: SimpleNamespace(**r) for r in SEED_MASTER_FEEDSTOCKS}
    return SimpleNamespace(objectTables=tables)


M = _manager()
COUNTS = dict(rows=0, numeric=0, text=0, not_stated=0)


def _held(material, key, condition, section):
    """The value in exactly that section + condition (no fallback), or None."""
    v = mv.view(M, material, sections=[section], condition=condition)
    return (v.get('sections', {}).get(section, {}).get(condition, {}).get('values', {}) or {}).get(key)


def parity_thermal():
    for row in SEED_METAL_THERMAL:
        COUNTS['rows'] += 1
        mat = row['material_ref']
        check('%s: the mirror names core material %s and it resolves' % (row['name'], mat), mv.resolve(M, mat) is not None)
        check('%s: the old row name resolves to %s' % (row['name'], mat), mv.resolve(M, row['name']).name == mat)
        cond = '' if mat in cmp.OWNED else cmp.THERMAL_CONDITION
        for key, column, spelling in cmp.THERMAL_MIGRATION:
            _k, sec, factor, unit = canonical(spelling)
            c = 'casting' if sec == 'process' else cond
            got = _held(mat, key, c, sec)
            want = row[column] * factor
            COUNTS['numeric'] += 1
            check('%s %s: %s %g x %g = %g %s, in %s@%s' % (row['name'], key, column, row[column], factor, want, unit, sec, c or '-'),
                  got is not None and got['value'] == want and got['unit'] == unit, got)
            check('%s %s keeps its basis (%s -> %s, prior %s) and source' % (row['name'], key, row['claim_status'], mv.basis_of(row['claim_status']), row['is_prior']),
                  got is not None and got['basis'] == mv.basis_of(row['claim_status']) and got['is_prior'] == row['is_prior']
                  and row['source_note'] in got['source'], got)


def parity_master():
    for row in SEED_MASTER_FEEDSTOCKS:
        COUNTS['rows'] += 1
        mat = row['material_ref']
        check('%s: material_ref %s resolves, and so does the old row name' % (row['name'], mat),
              mv.resolve(M, mat) is not None and mv.resolve(M, row['name']).name == mat)
        cond = '' if mat in cmp.OWNED else cmp.MASTER_CONDITION
        for key, column, spelling in cmp.MASTER_MIGRATION:
            sec = canonical(key)[1]
            c = cmp.MASTER_CONDITION if sec == 'process' else cond
            got = _held(mat, key, c, sec)
            raw = row[column]
            if spelling == 'text':
                if raw in ('', '[]'):
                    COUNTS['not_stated'] += 1
                    check('%s %s: empty in the row, absent in the core' % (row['name'], key), got is None, got)
                    continue
                COUNTS['text'] += 1
                check('%s %s: text equals the row (%r)' % (row['name'], key, raw[:30]), got is not None and got['text'] == raw, got)
                continue
            _k, _s, factor, unit = canonical(spelling)
            if not raw:
                COUNTS['not_stated'] += 1
                check('%s %s: %s = 0 (not stated) stays absent in %s@%s' % (row['name'], key, column, sec, c or '-'), got is None, got)
                continue
            COUNTS['numeric'] += 1
            want = raw * factor
            check('%s %s: %s %g x %g = %.6g %s' % (row['name'], key, column, raw, factor, want, unit),
                  got is not None and got['value'] == want and got['unit'] == unit, got)
            check('%s %s: no source in the row -> undetermined prior' % (row['name'], key),
                  got is not None and got['basis'] == 'undetermined' and got['is_prior'], got)


def hand_checks():
    v = mv.value(M, 'carnauba-pellet', 'compressiveStrength', condition='lost-wax-cast')
    check('hand check: carnauba pellets 2.0 MPa = 2.0e6 Pa (in lost-wax-cast)', v and v['value'] == 2.0e6 and v['condition'] == 'lost-wax-cast', v)
    n = mv.value(M, 'pla', 'nozzleDiameter', condition='lost-wax-cast')
    check('hand check: PLA master nozzle 0.4 mm = 4e-4 m', n and abs(n['value'] - 4e-4) < 1e-15, n)
    z = mv.value(M, 'zinc-cast', 'pourTemperature', condition='casting')
    check('hand check: zinc pours at 440 C (419.5 C melt + ~20 C superheat)', z and z['value'] == 440.0, z)
    d = mv.value(M, 'pla', 'density', condition='lost-wax-cast')
    check('pla: casting\'s 1240 kg/m3 sits in its own condition, not in pla\'s default state',
          d and d['condition'] == 'lost-wax-cast' and mv.value(M, 'pla', 'density') is None, d)
    for row, want in [(r, cmp.THERMAL_CONDITION) for r in SEED_METAL_THERMAL] + [(r, cmp.MASTER_CONDITION) for r in SEED_MASTER_FEEDSTOCKS]:
        check('%s: mirror msci_condition %r = the condition its values sit under' % (row['name'], row.get('msci_condition')),
              row.get('msci_condition') == want)
    f = mv.value(M, 'carnauba-pellet', 'density')
    check("value('carnauba-pellet', 'density') with no condition reads the facet's own condition: 997 kg/m3 @lost-wax-cast",
          f and f['value'] == 997.0 and f['condition'] == 'lost-wax-cast', f)
    for owned, m in cmp.OWNED.items():
        for a in m['aliases']:
            check('%s: alias %s resolves' % (owned, a), mv.resolve(M, a).name == owned)
    check('jojoba (coating ref) resolves to jojoba-oil, which holds no invented values',
          mv.resolve(M, 'jojoba').name == 'jojoba-oil' and not [v for v in M.objectTables['MaterialPropertyValue'].values()
                                                              if v.material_name == 'jojoba-oil'])


def grades():
    before = _manager(contribute=False)
    table = []
    for mat, physics, cond in (('zinc-metal', 'casting', 'casting'), ('plain-bio-steel', 'casting', 'casting'),
                               ('carnauba-wax', 'lost-wax-master', 'lost-wax-cast'), ('candelilla-wax', 'lost-wax-master', 'lost-wax-cast'),
                               ('machinable-wax', 'lost-wax-master', ''), ('wax-filament', 'lost-wax-master', ''),
                               ('pla', 'lost-wax-master', 'lost-wax-cast')):
        b = cov.evaluate(before, mat, physics, cond)
        a = cov.evaluate(M, mat, physics, cond)
        table.append((mat, physics, cond, b.get('status', 'unknown material'), a['status']))
        check('%s %s@%s: %s before -> %s after (priors: provisional, never valid)' % (
            mat, physics, cond or '-', b.get('status', 'unknown material'), a['status']), a['status'] == 'provisional', a)
    for r in table:
        print('  grade  %-16s %-16s %-14s %-17s -> %s' % r)
    e = cov.evaluate(M, 'zinc-metal', 'casting')
    check('zinc-metal in its default state still names what is missing (the values are casting\'s, in @casting)',
          e['status'] == 'invalid' and e['missing'], e)


def main():
    for part in (parity_thermal, parity_master, hand_checks, grades):
        try:
            part()
        except Exception as exc:                                       # a crash is a failure, named
            import traceback
            traceback.print_exc()
            check('%s ran without error' % part.__name__, False, repr(exc))
    rows = cmp.seed_rows()
    print('counts: %d mirror rows (%d thermal + %d master), %d numeric + %d text values checked, %d "not stated" checked '
          'absent; contributes %d materials, %d sections, %d values' % (
              COUNTS['rows'], len(SEED_METAL_THERMAL), len(SEED_MASTER_FEEDSTOCKS), COUNTS['numeric'], COUNTS['text'],
              COUNTS['not_stated'], len(rows['MaterialsScienceMaterial']), len(rows['MaterialSection']),
              len(rows['MaterialPropertyValue'])))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
