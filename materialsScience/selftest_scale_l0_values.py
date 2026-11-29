"""mat-3 parity: the MSM scale-row L0 values in the one material model.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_scale_l0_values

For every L0 MaterialScaleDefinition row materialsScience (and the aquaponics pot rows) seeds: every numeric
parameter is either migrated or listed as skipped with its reason; every migrated one reads back through
material_view at its condition / direction, converted by the stated factor; the scale rows themselves are untouched.
"""
import copy
import json
from types import SimpleNamespace

from materialsScience import material_view as mv
from materialsScience import scale_l0_values as l0
from materialsScience.material_vocabulary import VOCAB

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _rows():
    rows = l0.materials_science_scale_rows()
    try:                                                    # the aquaponics pot rows ride the same seed pass
        from aquaponics.pot_materials_seed import SEED_POT_MATERIALS, SEED_POT_SCALE_DEFINITIONS
        rows += list(SEED_POT_SCALE_DEFINITIONS)
        pots = list(SEED_POT_MATERIALS)
    except ImportError:
        pots = []
    return rows, pots


def main():
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS
    rows, pots = _rows()
    before = copy.deepcopy(rows)
    seeds = l0.l0_seed_rows(rows)
    check('the scale rows are not modified (they stay the mirror)', rows == before)
    tables = {'MaterialsScienceMaterial': {m['name']: SimpleNamespace(**m) for m in list(SEED_MS_MATERIALS) + list(SEED_STANDARD_MATERIALS) + pots}}
    for cls, rs in seeds.items():
        tables[cls] = {r['name']: SimpleNamespace(**r) for r in rs}
    M = SimpleNamespace(objectTables=tables)

    l0_rows = [r for r in rows if int(r.get('scale_level', -1)) == 0 and json.loads(r.get('parameters_json') or '{}')]
    unaccounted, migrated, conversions, skipped, ranges = [], 0, 0, 0, 0
    bad = []
    for r in l0_rows:
        params = json.loads(r['parameters_json'])
        mapping, skips = l0.L0_MAP.get(r['name'], {}), l0.L0_SKIPPED.get(r['name'], {})
        for path, raw in l0.numeric_leaves(params).items():
            top = path.split('[')[0]
            if path in skips or top in skips or path.split('.')[0] in skips:
                skipped += 1
                continue
            if path not in mapping:
                unaccounted.append((r['name'], path))
                continue
            m = mapping[path]
            got = mv.value(M, r['material_name'], m['key'], direction=m['direction'], condition=m['condition'])
            unit = VOCAB[m['key']][1]
            if got is None or got['condition'] != m['condition'] or got['unit'] != unit or r['name'] not in got['source']:
                bad.append((r['name'], path, got))
            elif isinstance(raw, list):
                ranges += 1
                if (got['low'], got['high']) != (float(raw[0]) * m['factor'], float(raw[-1]) * m['factor']):
                    bad.append((r['name'], path, raw, got))
            elif abs(got['value'] - float(raw) * m['factor']) > abs(float(raw) * m['factor']) * 1e-12:
                bad.append((r['name'], path, raw, got))
            migrated += 1
            conversions += m['factor'] != 1.0
        for path, m in mapping.items():                       # mapped text parameters
            if VOCAB[m['key']][1] == 'text':
                got = mv.value(M, r['material_name'], m['key'], condition=m['condition'])
                if got is None or got['text'] != params[path]:
                    bad.append((r['name'], path, got))
                migrated += 1
    print('   %d L0 rows with parameters; %d values migrated (%d ranges, %d with a unit conversion); %d numeric '
          'parameters skipped with a reason' % (len(l0_rows), migrated, ranges, conversions, skipped))
    check('every numeric L0 parameter is migrated or skipped with its reason', not unaccounted, unaccounted)
    check('every migrated value reads back at its condition / direction, converted, naming its scale row', not bad, bad[:4])
    check('every L0 material resolves to its core identity', all(mv.resolve(M, r['material_name']) is not None for r in l0_rows))
    check('mapped paths exist on their rows', all(l0._get(json.loads(next(x for x in rows if x['name'] == n)['parameters_json']), p)[1]
                                                  for n, mp in l0.L0_MAP.items() for p in mp if any(x['name'] == n for x in rows)))

    # spot values, by hand
    eps = mv.value(M, 'sol-gel-silica', 'relativePermittivity')
    check('sol-gel silica permittivity 3.9 at 1 MHz / 25 C, with its citation, not a prior',
          eps['value'] == 3.9 and eps['conditions'] == {'frequency_hz': 1e6, 'temperature_c': 25}
          and 'Chandrashekhar' in eps['source'] and not eps['is_prior'])
    check('sol-gel silica xerogel density 1800-2000 kg/m3, aerogel 100-300',
          (mv.value(M, 'sol-gel-silica', 'density', condition='xerogel')['low'], mv.value(M, 'sol-gel-silica', 'density', condition='xerogel')['high'])
          == (1800.0, 2000.0) and mv.value(M, 'sol-gel-silica', 'density', condition='aerogel')['high'] == 300.0)
    hv = mv.value(M, 'alumina-ceramic', 'hardnessHV')
    check('alumina 15-20 GPa Vickers -> 1529.6-2039.4 HV', abs(hv['low'] - 15e3 / 9.80665) < 1e-9 and abs(hv['high'] - 20e3 / 9.80665) < 1e-9)
    check('CNT axial modulus 0.27-1.0 TPa on direction 1', mv.value(M, 'carbon-nanotube', 'youngsModulus', direction='1')['high'] == 1e12)
    check('ferrite soft and hard grades are separate conditions',
          mv.value(M, 'ferrite', 'relativePermeability', condition='soft-grades')['high'] == 15000
          and mv.value(M, 'ferrite', 'coercivity', condition='hard-grades')['low'] == 150e3
          and mv.value(M, 'ferrite', 'relativePermeability') is None)
    check('geopolymer cure 24-168 h in seconds, under process@cure',
          mv.value(M, 'geopolymer', 'cureTime', condition='cure')['high'] == 168 * 3600.0)
    check('a nanoparticle row\'s bulk stand-in is not the particle: only under bulk-stand-in',
          mv.value(M, 'feox-nanoparticle', 'density') is None and mv.value(M, 'feox-nanoparticle', 'density', condition='bulk-stand-in')['value'] == 5170.0)
    check('a value the row gives without a unit is not migrated (pot compressiveStrength)',
          not pots or mv.value(M, 'geopolymer-waterproof', 'compressiveStrength') is None)
    fe = mv.fem_elastic(M, 'silicon')
    check('silicon FEM refuses honestly: E is held (130-188 GPa), nu is not', not fe['ok'] and 'poissonsRatio' in fe.get('missing', []), fe)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
