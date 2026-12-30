"""mat-3 parity of magnetics' contribution to the one material model (MagneticMaterialOption -> core sections).

  PYTHONPATH=<framework>:<framework>/modules python3 -m magnetics.material_core_selftest

For every option and every property of its properties_json: the core view returns the old value after the stated unit
conversion (vocabulary factor), the old-unit reader (material_view.facet_value) returns the old value and provenance
exactly, and every old option id resolves to its core material. Then the coverage grades of the 33 options for the
magnetics requirements.
"""
import json
from types import SimpleNamespace

from materialsScience import material_coverage as cov
from materialsScience import material_view as mv
from materialsScience.material_vocabulary import canonical
from magnetics.custom import material_core as mc
from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS as OPTIONS

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def full_manager():
    """The core as a booted node holds it: materialsScience identities + L0 values, mech's contribution (when the mech
    module is present), magnetics' contribution, the option facets."""
    from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS
    from materialsScience.dielectric_optics_seed import SEED_DIELECTRIC_MATERIALS
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.scale_l0_values import l0_seed_rows, materials_science_scale_rows
    from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS
    tables = {}

    def put(cls, rows):
        for r in rows:
            tables.setdefault(cls, {})[r['name']] = SimpleNamespace(**r)
    put('MaterialsScienceMaterial', list(SEED_MS_MATERIALS) + list(SEED_STANDARD_MATERIALS) + list(SEED_DIELECTRIC_MATERIALS)
        + list(SEED_BIO_ALLOY_MATERIALS))
    contributions = [l0_seed_rows(materials_science_scale_rows())]
    mech = False
    try:
        from mech.custom.material_core import core_seed_rows as mech_rows
        from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS
        contributions.append(mech_rows(SEED_MECH_MATERIAL_OPTIONS))
        put('MechMaterialOption', SEED_MECH_MATERIAL_OPTIONS)
        mech = True
    except ImportError:
        pass
    contributions.append(mc.core_seed_rows(OPTIONS))
    for rows in contributions:
        for cls, rs in rows.items():
            put(cls, rs)
    put('MagneticMaterialOption', OPTIONS)
    return SimpleNamespace(objectTables=tables), mech


M, MECH = full_manager()


def main():
    print('== mat-3 magnetics: rows ==')
    created = sorted({c for c in mc.CORE_NAMES.values() if c in mc.NEW_CORES})
    reused = sorted({c for c in mc.CORE_NAMES.values() if c not in mc.NEW_CORES})
    check('48 options, every one names its core material', len(OPTIONS) == 48
          and all(o['msci_material_ref'] == mc.CORE_NAMES[o['name']] for o in OPTIONS))
    print('   core materials: %d created by magnetics, %d reused (%s)' % (len(created), len(reused), ', '.join(reused)))
    # pms-1: +3 options (Fe16N2 SPS bulk shares fe16n2; two new bonded-ferrite cores)
    # pms-4: +12 options (9 SRM cores, 3 conductors) -> 11 new cores (the two Cu-CNT rows share one)
    check('created + reused cover all 48 options (39 options -> 36 new cores; the PM ring shares sintered hexaferrite, '
          'the SPS bulk shares Fe16N2, the two Cu-CNT rows share cu-cnt-composite)',
          len(created) == 36 and len(reused) == 9 and sum(1 for c in mc.CORE_NAMES.values() if c in mc.NEW_CORES) == 39)
    check('the reused cores exist as identities of their owners', all(mv.resolve(M, c) is not None for c in reused),
          [c for c in reused if mv.resolve(M, c) is None])
    for opt, (old, new, why) in mc.CORRECTED_REFS.items():
        o = next(x for x in OPTIONS if x['name'] == opt)
        check('corrected link reported: %s %s -> %s' % (opt, old, new), o['msci_material_ref'] == new, why)
    conditioned = {o['name']: o['msci_condition'] for o in OPTIONS if o['msci_condition']}
    print('   options whose values sit under their own condition:', conditioned)
    check('a conditioned option is conditioned under its own id', all(k == v for k, v in conditioned.items()))

    print('== aliases ==')
    check('every old option id resolves to its core material',
          all(getattr(mv.resolve(M, o['name']), 'name', None) == mc.CORE_NAMES[o['name']] for o in OPTIONS),
          [o['name'] for o in OPTIONS if getattr(mv.resolve(M, o['name']), 'name', None) != mc.CORE_NAMES[o['name']]])
    own = [o['name'] for o in OPTIONS if mc.CORE_NAMES[o['name']] in mc.NEW_CORES]
    check('created cores carry the option ids as aliases (no facet needed)',
          all(n in json.loads(M.objectTables['MaterialsScienceMaterial'][mc.CORE_NAMES[n]].aliases_json) for n in own))
    if MECH:
        check("mech's ndfeb already aliases opt-ndfeb", 'opt-ndfeb' in json.loads(M.objectTables['MaterialsScienceMaterial']['ndfeb'].aliases_json))
    bare = SimpleNamespace(objectTables={k: v for k, v in M.objectTables.items() if k != 'MagneticMaterialOption'})
    check('aliases alone (no facet rows) resolve the created cores', all(mv.resolve(bare, n) is not None for n in own))

    print('== parity: every property of every option ==')
    numeric = conversions = text = na = 0
    bad = []
    for o in OPTIONS:
        for key, entry in json.loads(o['properties_json']).items():
            raw, tag = entry.get('value'), entry.get('provenance', '')
            c = canonical(key)
            got = mv.value(M, o['name'], key)
            fv = mv.facet_value(M, o['name'], key)
            if raw is None:
                rows = [v for v in M.objectTables['MaterialPropertyValue'].values() if v.kind == 'not-applicable'
                        and v.property == c[0] and o['name'] in v.source]
                if got is not None or fv is not None or len(rows) != 1 or rows[0].notes != entry.get('note', ''):
                    bad.append((o['name'], key, 'n/a'))
                na += 1
                continue
            if isinstance(raw, (int, float)) and not isinstance(raw, bool):
                ok = (got is not None and got['unit'] == c[3] and abs(got['value'] - raw * c[2]) <= abs(raw * c[2]) * 1e-12
                      and fv == (raw, tag) and got['is_prior'] and got['basis'] == mv.basis_of(tag)
                      and got['source'].endswith('(%s)' % tag) and (got.get('condition') == o['msci_condition'] or
                                                                    got.get('condition') == ''))
                numeric += 1
                conversions += c[2] != 1
            else:
                ok = got is not None and got['text'] == raw and fv == (raw, tag)
                text += 1
            if not ok:
                bad.append((o['name'], key, raw, got, fv))
    print('   %d numeric values (%d with a unit conversion), %d text values, %d declared not-applicable' % (
        numeric, conversions, text, na))
    check('every numeric value reads back converted, with its basis, prior flag and source; facet_value gives the old '
          'number and provenance exactly', not bad, bad[:5])
    check('counts: 48 options hold %d property entries' % (numeric + text + na),
          numeric + text + na == sum(len(json.loads(o['properties_json'])) for o in OPTIONS))

    print('== two contributors, one default state ==')
    ae = mv.value(M, 'alumina-ceramic', 'youngsModulus')
    check('alumina-ceramic default E is still the L0 range (350-400 GPa); opt-alumina reads its own 370 GPa',
          (ae['low'], ae['high']) == (350e9, 400e9) and mv.value(M, 'opt-alumina', 'youngsModulus')['value'] == 370e9)
    check('a conditioned option falls back to the default state for sections it does not condition',
          mv.value(M, 'opt-alumina', 'relativePermeability')['condition'] == '')
    fe = mv.fem_elastic(M, 'opt-alumina')
    check('fem_elastic on the facet uses its condition (E and nu from the option)', fe.get('ok') and fe['E'] == 370e9 and fe['nu'] == 0.22, fe)
    if MECH:
        check("ndfeb: mech's default b_r 1.2 T stays; opt-ndfeb reads 1.3 T",
              mv.value(M, 'ndfeb', 'remanence')['value'] == 1.2 and mv.value(M, 'opt-ndfeb', 'remanence')['value'] == 1.3)
    pm = mv.value(M, 'opt-hexaferrite-pm-ring', 'remanence')
    check('two options with identical values share one row naming both',
          'opt-hexaferrite-pm-ring' in pm['source'] and 'opt-sintered-hexaferrite' in pm['source'])
    check('every value row magnetics wrote is a prior with a basis and a source',
          all(v.is_prior is not False and v.basis in ('cited', 'derived', 'undetermined', 'measured', 'knob') and v.source
              for v in M.objectTables['MaterialPropertyValue'].values() if v.provenance_id == mc.PROV and v.section != 'sourcing'))

    print('== coverage: the magnetics requirements ==')
    physics = ['magnetostatic', 'soft-magnetic-core', 'permanent-magnet', 'core-loss', 'electrical-conduction',
               'failure-criterion', 'linear-elastic', 'mass-inertia']
    tally = {p: {} for p in physics}
    print('   %-34s %s' % ('option', ' '.join('%-12s' % p[:12] for p in physics)))
    for o in OPTIONS:
        row = []
        for p in physics:
            e = cov.evaluate(M, o['name'], p, condition=o['msci_condition'])
            tally[p][e['status']] = tally[p].get(e['status'], 0) + 1
            row.append(e['status'])
        print('   %-34s %s' % (o['name'], ' '.join('%-12s' % s for s in row)))
    for p in physics:
        print('   %-22s %s' % (p, ', '.join('%s %d' % kv for kv in sorted(tally[p].items()))))
    cl = cov.evaluate(M, 'opt-electrical-steel', 'core-loss')
    check('core loss is invalid for every option, naming the Steinmetz coefficients as the gap',
          tally['core-loss'] == {'invalid': 48} and cl['missing'][0]['property'] == 'steinmetzCoefficient', cl)
    check('copper wire: electrical conduction provisional (conductivity stands in for resistivity, a prior)',
          cov.evaluate(M, 'opt-copper-magnet-wire', 'electrical-conduction')['status'] == 'provisional')
    check('no option is "valid" for any magnetics physics: every value is an uncited prior',
          all('valid' not in tally[p] for p in physics))
    ns = cov.evaluate(M, 'opt-maghemite', 'permanent-magnet')
    check('maghemite (only B_sat and density held) names remanence, coercivity and permeability as missing',
          [m['property'] for m in ns['missing']] == ['remanence', 'coercivity', 'relativePermeability'], ns)
    out = cov.refresh_coverage(M, material='opt-alumina')
    rows = M.objectTables['MaterialCoverage']
    check('refresh_coverage writes the option condition as its own graded row',
          out['ok'] and 'alumina-ceramic@linear-elastic@opt-alumina' in rows and 'alumina-ceramic@core-loss' in rows,
          sorted(r for r in rows if r.startswith('alumina'))[:8])
    summary = {}
    for core in sorted(set(mc.CORE_NAMES.values())):
        for p, by in cov.refresh_coverage(M, material=core)['by_physics'].items():
            for st, n in by.items():
                summary.setdefault(p, {}).setdefault(st, 0)
                summary[p][st] += n
    print('   refresh_coverage over the %d core materials of the options (best condition per material):' % len(set(mc.CORE_NAMES.values())))
    for p in physics:
        print('     %-22s %s' % (p, ', '.join('%s %d' % kv for kv in sorted(summary[p].items()))))
    check('refresh_coverage grades every option core for the new requirements',
          all(sum(summary[p].values()) == len(set(mc.CORE_NAMES.values())) for p in ('soft-magnetic-core', 'permanent-magnet',
                                                                                      'core-loss', 'failure-criterion')))
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
