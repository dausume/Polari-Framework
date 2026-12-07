"""mat-4 / mat-5 selftest: waxprint's feedstock and device-part facts in the one material model (parity with the
mirrors, old ids resolve, the MVW constituents, coverage grades). The other waxprint selftests are untouched.

  PYTHONPATH=<framework>:<framework>/modules python3 -m waxprint.material_process_selftest

The stub core holds materialsScience's own seeds (waxes, the thermal-window additives) plus the core materials other
modules contribute that waxprint points at, stubbed by name with the alias the device rows use (brass -> brass-leaded,
aluminum-6061 -> aluminium-6061-t6, as mech's material_core states; cross-checked when mech is importable).
"""
import importlib
import sys
from types import SimpleNamespace

from materialsScience import material_coverage as cov
from materialsScience import material_view as mv
from materialsScience.material_vocabulary import canonical
from waxprint.custom import material_process as wmp
from waxprint.waxprint_seed import SEED_DEVICE_MATERIALS, SEED_FEEDSTOCKS

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


STUBS = [dict(name='brass-leaded', aliases_json='["brass"]'), dict(name='aluminium-6061-t6', aliases_json='["aluminum-6061"]'),
         dict(name='ptfe'), dict(name='stainless-304')]


def _manager(contribute=True):
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.material_process_seed import seed_rows as msci_rows
    tables = {'MaterialsScienceMaterial': {}, 'MaterialSection': {}, 'MaterialPropertyValue': {}, 'MaterialConstituent': {}}
    for r in SEED_MS_MATERIALS + msci_rows()['MaterialsScienceMaterial'] + STUBS:
        tables['MaterialsScienceMaterial'][r['name']] = SimpleNamespace(**dict(dict(aliases_json='[]'), **r))
    if contribute:
        for cls, rows in wmp.seed_rows().items():
            for r in rows:
                tables[cls][r['name']] = SimpleNamespace(**dict(dict(aliases_json='[]'), **r))
        tables['WaxFeedstockDefinition'] = {r['name']: SimpleNamespace(**r) for r in SEED_FEEDSTOCKS}
        tables['DeviceMaterialDefinition'] = {r['name']: SimpleNamespace(**r) for r in SEED_DEVICE_MATERIALS}
    return SimpleNamespace(objectTables=tables)


M = _manager()
COUNTS = dict(rows=0, numeric=0, not_stated=0)


def _held(material, key, condition, section):
    v = mv.view(M, material, sections=[section], condition=condition)
    return (v.get('sections', {}).get(section, {}).get(condition, {}).get('values', {}) or {}).get(key)


def _parity(row, migration, mat, table):
    COUNTS['rows'] += 1
    check('%s %s: core material %s resolves, and so does the old row name' % (table, row['name'], mat),
          mv.resolve(M, mat) is not None and mv.resolve(M, row['name']).name == mat, mv.resolve(M, row['name']))
    cond = '' if mat in wmp.OWNED else wmp.CONDITION
    for key, column in migration:
        _k, sec, factor, unit = canonical(column)
        c = wmp.CONDITION if sec == 'process' else cond
        got = _held(mat, key, c, sec)
        if column not in row:
            COUNTS['not_stated'] += 1
            check('%s %s: the row states no %s, the core holds none in %s@%s' % (table, row['name'], column, sec, c or '-'),
                  got is None or row['name'] not in got['source'], got)
            continue
        COUNTS['numeric'] += 1
        want = row[column] * factor
        check('%s %s: %s %g x %g = %.6g %s in %s@%s' % (table, row['name'], key, row[column], factor, want, unit, sec, c or '-'),
              got is not None and got['value'] == want and got['unit'] == unit, got)
        check('%s %s: PRIOR row, no source -> undetermined prior, its note kept' % (row['name'], key),
              got is not None and got['basis'] == 'undetermined' and got['is_prior'] and row['name'] in got['source'], got)


def parity():
    for row in SEED_FEEDSTOCKS:
        check('%s: mirror gained material_ref %r (wax_material_ref %r unchanged)' % (row['name'], row['material_ref'], row['wax_material_ref']),
              bool(row['material_ref']))
        _parity(row, wmp.FEED_MIGRATION, row['material_ref'], 'WaxFeedstockDefinition')
    for row in SEED_DEVICE_MATERIALS:
        _parity(row, wmp.DEVICE_MIGRATION, wmp.device_core(row), 'DeviceMaterialDefinition')
    for row in SEED_FEEDSTOCKS + SEED_DEVICE_MATERIALS:
        check('%s: mirror msci_condition %r = the condition its values sit under' % (row['name'], row.get('msci_condition')),
              row.get('msci_condition') == wmp.CONDITION)
    b = mv.value(M, 'brass-nozzle', 'thermalConductivity')
    check("value('brass-nozzle', 'thermalConductivity') with no condition reads the facet's condition: 110 W/m.K @wax-print",
          b and b['value'] == 110.0 and b['condition'] == 'wax-print', b)
    p = mv.value(M, 'beeswax-pure', 'pelletDiameter', condition='wax-print')
    check('hand check: 3.0 mm pellets = 0.003 m', p and abs(p['value'] - 0.003) < 1e-15, p)
    k = mv.value(M, 'stainless-auger', 'thermalConductivity', condition='wax-print')
    check("stainless-auger's 16 W/m.K sits in stainless-304@wax-print, beside mech's own default value", k and k['value'] == 16.0
          and k['condition'] == 'wax-print', k)
    try:
        mc = importlib.import_module('mech.custom.material_core')
        for alias, core in wmp.DEVICE_CORE.items():
            check('DEVICE_CORE %s -> %s agrees with mech EXTRA_ALIASES' % (alias, core), alias in mc.EXTRA_ALIASES.get(core, []))
    except ImportError:
        print('SKIP mech absent: DEVICE_CORE not cross-checked')


def composition():
    v = mv.view(M, 'mvw-natural-blend')
    fr = {c['name']: c['weight_fraction'] for c in v['constituents']}
    check('MVW blend constituents by mass: beeswax 0.70 (balance), carnauba 0.10, rosin 0.175, grog 1 um 0.025',
          fr == {'beeswax': 0.70, 'carnauba-wax': 0.10, 'pine-rosin': 0.175, 'grog-1um': 0.025}, fr)
    check('the fractions sum to 1', abs(sum(fr.values()) - 1.0) < 1e-12)
    check('every constituent is a core material (pine-rosin and grog-1um are materialsScience\'s new rows)',
          all(mv.resolve(M, n) is not None for n in fr))
    r = mv.rule_of_mixtures(M, 'mvw-natural-blend')
    check('rule of mixtures refuses honestly: the constituents hold no default-state density to convert mass fractions (%s)'
          % r.get('error'), not r['ok'] and 'density' in r['error'], r)
    c = mv.view(M, 'carnauba-rich')['constituents']
    check('carnauba-rich blend records carnauba-wax with no fraction (not stated), not an invented split',
          len(c) == 1 and c[0]['weight_fraction'] < 0 and c[0]['volume_fraction'] < 0, c)


def grades():
    before = _manager(contribute=False)
    rows = []
    for mat, physics, cond in [(m, 'wax-auger-printing', '') for m in ('mvw-natural-blend', 'carnauba-rich-blend', 'candelilla-blend')] + \
            [('beeswax', 'wax-auger-printing', 'wax-print')] + \
            [(m, 'thermal-transient', '') for m in ('tool-steel', 'borosilicate-glass', 'pei')] + \
            [(m, 'service-temperature', '') for m in ('tool-steel', 'borosilicate-glass', 'pei')] + \
            [(m, 'thermal-transient', 'wax-print') for m in ('brass-leaded', 'ptfe', 'stainless-304', 'aluminium-6061-t6')]:
        b = cov.evaluate(before, mat, physics, cond)
        a = cov.evaluate(M, mat, physics, cond)
        rows.append((mat, physics, cond, b.get('status', 'unknown material'), a['status']))
        check('%s %s@%s: %s -> %s (priors: provisional)' % (mat, physics, cond or '-', rows[-1][3], a['status']),
              a['status'] == 'provisional', a)
    for r in rows:
        print('  grade  %-20s %-20s %-10s %-17s -> %s' % r)


def main():
    for part in (parity, composition, grades):
        try:
            part()
        except Exception as exc:                                       # a crash is a failure, named
            import traceback
            traceback.print_exc()
            check('%s ran without error' % part.__name__, False, repr(exc))
    rows = wmp.seed_rows()
    print('counts: %d mirror rows (%d feedstocks + %d device materials), %d numeric values checked, %d "not stated" '
          'checked; contributes %d materials, %d constituents, %d sections, %d values' % (
              COUNTS['rows'], len(SEED_FEEDSTOCKS), len(SEED_DEVICE_MATERIALS), COUNTS['numeric'], COUNTS['not_stated'],
              len(rows['MaterialsScienceMaterial']), len(rows['MaterialConstituent']), len(rows['MaterialSection']),
              len(rows['MaterialPropertyValue'])))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
