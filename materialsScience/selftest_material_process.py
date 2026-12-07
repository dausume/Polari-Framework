"""mat-4 / mat-5 selftest: materialsScience's process + composition contribution to the one material model, the
rule-of-mixtures derivation (hand-checked), the dangling-name scan over the process readers, and the coverage grades
of every migrated material before and after (with every module contribution that is importable).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_process

Parts that need a module (casting, waxprint, mech, pspp, printing_suite) import it by name and are SKIPPED, named,
when it is absent; the core parts always run.
"""
import importlib
import io
import contextlib
import json
import sys
from types import SimpleNamespace

from materialsScience import material_coverage as cov
from materialsScience import material_view as mv
from materialsScience import material_process_seed as mps
from materialsScience.material_sections import MaterialConstituent
from materialsScience.thermal_windows import SEED_THERMAL_PROFILES, processing_window, profiles_from_core, profiles_from_rows

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _mod(name):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return importlib.import_module(name)
    except ImportError as exc:
        print('SKIP %s absent (%s)' % (name, exc))
        return None


def _base_materials():
    from materialsScience.bio_alloys_seed import SEED_BIO_ALLOY_MATERIALS
    from materialsScience.dielectric_optics_seed import SEED_DIELECTRIC_MATERIALS
    from materialsScience.materials_basis_seed import SEED_MS_MATERIALS
    from materialsScience.standard_materials_seed import SEED_STANDARD_MATERIALS
    rows = SEED_MS_MATERIALS + SEED_STANDARD_MATERIALS + SEED_DIELECTRIC_MATERIALS + SEED_BIO_ALLOY_MATERIALS
    pot = _mod('aquaponics.pot_materials_seed')
    return rows + (pot.SEED_POT_MATERIALS if pot else [])


def _add(tables, cls, rows):
    t = tables.setdefault(cls, {})
    for r in rows:
        t[r['name']] = SimpleNamespace(**dict(dict(aliases_json='[]'), **r))


def contributions():
    """{who: {class: rows}} for every mat-4 / mat-5 contributor that is importable (materialsScience always)."""
    out = {'materialsScience': mps.seed_rows()}
    for who, mod, fn in (('casting', 'casting.custom.material_process', 'seed_rows'),
                         ('waxprint', 'waxprint.custom.material_process', 'seed_rows'),
                         ('mech-printing', 'mech.custom.material_printing_more', 'seed_rows')):
        m = _mod(mod)
        if m:
            out[who] = getattr(m, fn)()
    return out


def manager(after=True):
    """The core as the server seeds it: base MSM seeds + mech's mat-2 rows (+ every mat-4 / mat-5 contribution and the
    process mirrors when after=True)."""
    tables = {'MaterialsScienceMaterial': {}, 'MaterialSection': {}, 'MaterialPropertyValue': {}, 'MaterialConstituent': {}}
    _add(tables, 'MaterialsScienceMaterial', _base_materials())
    mc, ms = _mod('mech.custom.material_core'), _mod('mech.mech_material_seed')
    if mc and ms:
        for cls, rows in mc.core_seed_rows(ms.SEED_MECH_MATERIAL_OPTIONS).items():
            _add(tables, cls, rows)
        _add(tables, 'MechMaterialOption', ms.SEED_MECH_MATERIAL_OPTIONS)
    if after:
        for who, rows in contributions().items():
            for cls, rs in rows.items():
                _add(tables, cls, rs)
        cs, ws = _mod('casting.casting_seed'), _mod('waxprint.waxprint_seed')
        if cs:
            _add(tables, 'CastingMaterialThermalProfile', cs.SEED_METAL_THERMAL)
            _add(tables, 'MasterFeedstockDefinition', cs.SEED_MASTER_FEEDSTOCKS)
        if ws:
            _add(tables, 'WaxFeedstockDefinition', ws.SEED_FEEDSTOCKS)
            _add(tables, 'DeviceMaterialDefinition', ws.SEED_DEVICE_MATERIALS)
    return SimpleNamespace(objectTables=tables)


M = manager()


# ---------------------------------------------------------------------------------------------------------------

def thermal_windows_parity():
    n = 0
    for row in SEED_THERMAL_PROFILES:
        m = mv.resolve(M, row['name'])
        check('profile %s resolves to core %s' % (row['name'], m and m.name), m is not None and m.name == mps.core_name(row['name']))
        melt = mv.value(M, row['name'], 'meltingPoint')
        if row.get('melts', True):
            want = (row['melt_low_c'], row['melt_high_c'])
            have = (melt.get('low', melt.get('value')), melt.get('high', melt.get('value'))) if melt else None
            check('%s meltingPoint %g..%g degC (x1)' % (row['name'], *want), have == want, melt)
        else:
            na = [v for v in M.objectTables['MaterialPropertyValue'].values() if v.material_name == m.name
                  and v.property == 'meltingPoint' and v.kind == 'not-applicable']
            check('%s melts=False -> meltingPoint declared not-applicable (%s)' % (row['name'], na and na[0].notes),
                  melt is None and len(na) == 1)
        s = mv.value(M, row['name'], 'smokePoint')
        check('%s smokePoint %g..%g degC' % (row['name'], row['smoke_low_c'], row['smoke_high_c']),
              s and (s.get('low', s.get('value')), s.get('high', s.get('value'))) == (row['smoke_low_c'], row['smoke_high_c']), s)
        basis, prior, _ = mps._basis(row)
        if not row.get('melts', True) and row['smoke_low_c'] == mps.INERT_SMOKE_KNOB:
            basis, prior = 'knob', True
        check('%s smokePoint basis %s (prior %s), source = the provenance note' % (row['name'], basis, prior),
              s['basis'] == basis and s['is_prior'] == prior and row['provenance_note'] in s['source'], s)
        if row.get('mfi_note'):
            f = mv.value(M, row['name'], 'meltFlowNote', condition='melt-process')
            check('%s meltFlowNote in process@melt-process' % row['name'], f and f['text'] == row['mfi_note'], f)
        n += 1
    names = [r['name'] for r in SEED_THERMAL_PROFILES]
    old, new = profiles_from_rows(SEED_THERMAL_PROFILES), profiles_from_core(M, names)
    check('profiles_from_core == profiles_from_rows for all %d profiles' % len(names), old == new,
          {k: (old.get(k), new.get(k)) for k in names if old.get(k) != new.get(k)})
    for combo in (['beeswax', 'carnauba-wax', 'pine-rosin', 'grog-(1-um)'], ['beeswax', 'soy-lecithin'], ['kaolinite-clay'],
                  ['beeswax', 'unobtainium'], ['coconut-wax', 'cork-flour', 'stearin']):
        a = processing_window(combo, old)
        b = processing_window(combo, profiles_from_core(M, combo))
        check('no-volatiles window over the core = over the table for %s: %s' % (combo, a.get('windowC') or a.get('error')), a == b, (a, b))
    print('thermal windows: %d profile rows migrated' % n)


def constituents():
    rows = mps.constituent_rows()
    import inspect
    fields = set(inspect.signature(MaterialConstituent.__init__).parameters)
    for r in rows:
        assert set(r) <= fields, set(r) - fields                     # the row class accepts every field
    check('%d materialsScience constituent rows, each a valid MaterialConstituent' % len(rows), len(rows) == len(mps.CONSTITUENTS))
    every = [r for who, c in contributions().items() for r in c.get('MaterialConstituent', [])]
    bad = [(r['material_name'], r['constituent_name']) for r in every
           if mv.resolve(M, r['material_name']) is None or mv.resolve(M, r['constituent_name']) is None]
    check('every constituent row of every contributor names core materials on both sides (%d rows)' % len(every), not bad, bad)
    for r in every:
        check('%s: fraction basis stated (%s) and a source' % (r['name'], r['basis']), r['basis'] and r['source'])
    for mat in ('beeswax-carnauba-blend', 'wax-ferrite', 'geopolymer-ferrite', 'sol-gel-ferrite', 'alumina-geopolymer'):
        fr = [c['volume_fraction'] for c in mv.view(M, mat)['constituents']]
        check('%s volume fractions %s sum to 1' % (mat, fr), abs(sum(fr) - 1) < 1e-12)
    r = mv.rule_of_mixtures(M, 'ferrite-ceramic')
    check('ferrite-ceramic (matrix unnamed): the rule of mixtures refuses on the incomplete sum: %s' % r.get('error'),
          not r['ok'] and 'sum to 0.4' in r['error'], r)
    g = mv.view(M, 'galvanized-bio-steel')['constituents']
    check('galvanized-bio-steel: plain-bio-steel substrate + zinc-metal coating, fractions not stated',
          {c['name']: c['role'] for c in g} == {'plain-bio-steel': 'matrix', 'zinc-metal': 'coating'}
          and all(c['volume_fraction'] < 0 and c['weight_fraction'] < 0 for c in g), g)


# ---------------------------------------------------------------------------------------------------------------
# rule of mixtures, hand-checked: A (rho 1000 kg/m3, E 1 GPa) + B (rho 3000 kg/m3, E 10 GPa), V_B = 0.25
#   rho      = 0.75 x 1000 + 0.25 x 3000           = 1500 kg/m3
#   E_Voigt  = 0.75 x 1 GPa + 0.25 x 10 GPa        = 3.25 GPa
#   1/E_Reuss = 0.75 / 1 GPa + 0.25 / 10 GPa       = 0.775 /GPa  ->  E_Reuss = 1.290323 GPa
#   mass fractions: w_B = V_B rho_B / rho = 0.25 x 3000 / 1500 = 0.5; back: V_B = (0.5/3000) / (0.5/1000 + 0.5/3000) = 0.25

def _stub_mix(fracs, stated=None, fibre=False):
    t = {'MaterialsScienceMaterial': {}, 'MaterialSection': {}, 'MaterialPropertyValue': {}, 'MaterialConstituent': {}}
    _add(t, 'MaterialsScienceMaterial', [dict(name=n) for n in ('mat-a', 'mat-b', 'mix')])
    for name, rho, E in (('mat-a', 1000.0, 1e9), ('mat-b', 3000.0, 10e9)):
        for sec, key, val in (('physical', 'density', rho), ('elastic', 'youngsModulus', E)):
            srow, vrows = mv.section_seed_rows(name, sec, [dict(property=key, value=val, source='hand-check stub')])
            _add(t, 'MaterialSection', [srow])
            _add(t, 'MaterialPropertyValue', vrows)
    for cname, (vf, wf) in fracs.items():
        _add(t, 'MaterialConstituent', [dict(name='mix|' + cname, material_name='mix', constituent_name=cname, volume_fraction=vf,
                                             weight_fraction=wf, role='fibre' if fibre and cname == 'mat-b' else '',
                                             basis='cited', source='hand-check')])
    if stated is not None:
        srow, vrows = mv.section_seed_rows('mix', 'physical', [dict(property='density', value=stated, source='stated datasheet')])
        _add(t, 'MaterialSection', [srow])
        _add(t, 'MaterialPropertyValue', vrows)
    return SimpleNamespace(objectTables=t)


def rule_of_mixtures():
    r = mv.rule_of_mixtures(_stub_mix({'mat-a': (0.75, -1), 'mat-b': (0.25, -1)}), 'mix')
    d, e = r['derived']['density'], r['derived']['youngsModulus']
    check('hand check: rho = 0.75 x 1000 + 0.25 x 3000 = 1500 kg/m3 (linear)', abs(d['value'] - 1500.0) < 1e-9 and d['bound'] == 'linear', d)
    check('hand check: E_Voigt = 0.75 x 1 + 0.25 x 10 = 3.25 GPa (upper bound)', abs(e['voigt']['value'] - 3.25e9) < 1e-3
          and e['high'] == e['voigt']['value'] and e['voigt']['bound'] == 'upper', e)
    check('hand check: 1/E_Reuss = 0.75/1 + 0.25/10 = 0.775 /GPa -> 1.290323 GPa (lower bound)',
          abs(e['reuss']['value'] - 1e9 / 0.775) < 1e-3 and e['low'] == e['reuss']['value'] and e['reuss']['bound'] == 'lower', e)
    check('each result is basis derived and lists its two inputs with fractions and sources',
          all(x['basis'] == 'derived' and len(x['inputs']) == 2 and all('volume_fraction' in i and i['source'] for i in x['inputs'])
              for x in (d, e)), (d, e))
    m = mv.rule_of_mixtures(_stub_mix({'mat-a': (-1, 0.5), 'mat-b': (-1, 0.5)}), 'mix')
    vb = {p['constituent']: p['volume_fraction_used'] for p in m['fractions']}
    check('hand check: mass fractions 0.5 / 0.5 -> V_B = (0.5/3000)/(0.5/1000 + 0.5/3000) = 0.25 (%.6f)' % vb['mat-b'],
          abs(vb['mat-b'] - 0.25) < 1e-12 and 'mass fractions' in m['fraction_rule'], m['fraction_rule'])
    check('the mass route gives the same density and bounds (1500 kg/m3, 1.290323..3.25 GPa)',
          abs(m['derived']['density']['value'] - 1500) < 1e-9 and abs(m['derived']['youngsModulus']['high'] - 3.25e9) < 1e-3
          and abs(m['derived']['youngsModulus']['low'] - 1e9 / 0.775) < 1e-3)
    bad = mv.rule_of_mixtures(_stub_mix({'mat-a': (0.75, -1)}), 'mix')
    check('a partial constituent list is refused (fractions sum to 0.75)', not bad['ok'] and '0.75' in bad['error'], bad)
    s = _stub_mix({'mat-a': (0.75, -1), 'mat-b': (0.25, -1)}, stated=1600.0)
    r = mv.rule_of_mixtures(s, 'mix')
    check('a stated density (1600) is kept: the derived 1500 comes back applied False with the stated value beside it',
          r['derived']['density']['applied'] is False and r['derived']['density']['stated']['value'] == 1600.0, r['derived']['density'])
    out = mv.refresh_derived(s, 'mix')
    held = mv.value(s, 'mix', 'density')
    E = mv.value(s, 'mix', 'youngsModulus')
    check('refresh_derived never overwrites the stated density (still 1600, cited)', held['value'] == 1600.0 and held['basis'] == 'cited', held)
    check('refresh_derived writes E as a derived Reuss..Voigt range where nothing was stated',
          E and E['basis'] == 'derived' and (E['low'], E['high']) == (1e9 / 0.775, 3.25e9) and 'mix#elastic:youngsModulus' in out['written'], (E, out))
    again = mv.refresh_derived(s, 'mix')
    check('a re-run updates its own row and still keeps the stated one', again['written'] == ['mix#elastic:youngsModulus']
          and 'mix#physical:density' in again['kept_stated'], again)
    f = mv.refresh_derived(_stub_mix({'mat-a': (0.75, -1), 'mat-b': (0.25, -1)}, fibre=True), 'mix')
    check('a fibre composite gets density but no isotropic E bounds (directional: derive())',
          'mix:youngsModulus' in f['skipped'] and f['written'] == ['mix#physical:density'], f)


# ---------------------------------------------------------------------------------------------------------------

def dangling_scan():
    """Every material name the process readers use resolves to a core material (name, alias, or a facet row that
    points at one). Fields that name a module table instead (casting stages: CeramicSample / fill-state names) must
    resolve to the core or to that table."""
    refs = [('materialsScience thermal_windows SEED_THERMAL_PROFILES.name', [r['name'] for r in SEED_THERMAL_PROFILES])]
    from materialsScience.materials_basis_seed import SEED_MS_SCALE_DEFINITIONS
    from materialsScience.standard_materials_seed import SEED_STANDARD_SCALE_DEFINITIONS
    refs.append(('materialsScience scale rows .material_name', [r['material_name'] for r in SEED_MS_SCALE_DEFINITIONS + SEED_STANDARD_SCALE_DEFINITIONS]))
    every = [r for c in contributions().values() for r in c.get('MaterialConstituent', [])]
    refs.append(('MaterialConstituent (all contributors) .material_name / .constituent_name',
                 [r['material_name'] for r in every] + [r['constituent_name'] for r in every]))
    cs, co, ws, ms = (_mod('casting.casting_seed'), _mod('casting.objects.coatings._shared'), _mod('waxprint.waxprint_seed'),
                      _mod('mech.mech_material_seed'))
    if cs:
        refs += [('casting SEED_METAL_THERMAL.material_ref (+ row names)', [r['material_ref'] for r in cs.SEED_METAL_THERMAL]
                  + [r['name'] for r in cs.SEED_METAL_THERMAL]),
                 ('casting SEED_MASTER_FEEDSTOCKS.material_ref (+ row names)', [r['material_ref'] for r in cs.SEED_MASTER_FEEDSTOCKS]
                  + [r['name'] for r in cs.SEED_MASTER_FEEDSTOCKS])]
    if co:
        refs.append(('casting SEED_MOLD_COATINGS.coating_material_ref', [r['coating_material_ref'] for r in co.SEED_MOLD_COATINGS]))
    if ws:
        refs += [('waxprint SEED_DEVICE_MATERIALS.material_ref (+ row names)', [r['material_ref'] for r in ws.SEED_DEVICE_MATERIALS]
                  + [r['name'] for r in ws.SEED_DEVICE_MATERIALS]),
                 ('waxprint SEED_FEEDSTOCKS.wax_material_ref / .material_ref (+ row names)',
                  [r['wax_material_ref'] for r in ws.SEED_FEEDSTOCKS] + [r['material_ref'] for r in ws.SEED_FEEDSTOCKS]
                  + [r['name'] for r in ws.SEED_FEEDSTOCKS])]
    if ms:
        refs.append(('mech SEED_MECH_MATERIAL_OPTIONS.msci_material_ref', [r['msci_material_ref'] for r in ms.SEED_MECH_MATERIAL_OPTIONS]))
    total = 0
    for label, names in refs:
        missing = sorted({n for n in names if n and mv.resolve(M, n) is None})
        total += len(set(names))
        check('%s: %d names, all resolve' % (label, len(set(names))), not missing, missing)
    for name, core in (('brass', 'brass-leaded'), ('aluminum-6061', 'aluminium-6061-t6'), ('tool-steel', 'tool-steel'),
                       ('borosilicate-glass', 'borosilicate-glass'), ('pei', 'pei'), ('zinc-metal', 'zinc-metal'),
                       ('zinc-cast', 'zinc-metal'), ('graphite', 'graphite-powder'), ('grog-(1-um)', 'grog-1um')):
        r = mv.resolve(M, name)
        if r is not None or (cs and ws):
            check('dangling name %s -> %s' % (name, core), r is not None and r.name == core, r and r.name)
    ch, cer, fill = _mod('casting.chain_seed'), _mod('pspp.objects.ceramics_samples._shared'), _mod('casting.objects.fill_sim._shared')
    if ch:
        tables = set()
        if cer:
            tables |= {r['name'] for r in cer.SEED_CERAMIC_SAMPLES}
        if fill:
            tables |= set(fill.FILL_MATERIAL_PRIORS)
        tables |= {'plastic-clay'}                     # the press-fill literal of casting simulate_fill
        names = {s[k] for s in ch.SEED_CASTING_STAGES for k in ('mold_material_ref', 'cast_material_ref', 'target_material_ref') if s.get(k)}
        loose = sorted(n for n in names if mv.resolve(M, n) is None and n not in tables)
        table_only = sorted(n for n in names if mv.resolve(M, n) is None and n in tables)
        check('casting stage refs: each resolves to the core or to the module table it names (%d names; table-only, not core: '
              '%s)' % (len(names), ', '.join(table_only)), not loose, loose)
    print('dangling scan: %d distinct reader names checked' % total)


# ---------------------------------------------------------------------------------------------------------------

GRADED = [  # (material, physics, condition) - every migrated material against what its process reader needs
    ('pla', 'fdm-printing', ''), ('petg', 'fdm-printing', ''), ('abs', 'fdm-printing', ''), ('pa6', 'fdm-printing', ''),
    ('tpu', 'fdm-printing', ''), ('pha', 'fdm-printing', ''), ('asa', 'fdm-printing', ''),
    ('zinc-metal', 'casting', 'casting'), ('plain-bio-steel', 'casting', 'casting'),
    ('carnauba-wax', 'lost-wax-master', 'lost-wax-cast'), ('candelilla-wax', 'lost-wax-master', 'lost-wax-cast'),
    ('machinable-wax', 'lost-wax-master', ''), ('wax-filament', 'lost-wax-master', ''), ('pla', 'lost-wax-master', 'lost-wax-cast'),
    ('mvw-natural-blend', 'wax-auger-printing', ''), ('beeswax', 'wax-auger-printing', 'wax-print'),
    ('carnauba-rich-blend', 'wax-auger-printing', ''), ('candelilla-blend', 'wax-auger-printing', ''),
    ('brass-leaded', 'thermal-transient', 'wax-print'), ('tool-steel', 'thermal-transient', ''),
    ('ptfe', 'thermal-transient', 'wax-print'), ('stainless-304', 'thermal-transient', 'wax-print'),
    ('aluminium-6061-t6', 'thermal-transient', 'wax-print'), ('borosilicate-glass', 'thermal-transient', ''),
    ('pei', 'thermal-transient', ''), ('pei', 'service-temperature', ''),
    ('beeswax', 'melt-processing-window', ''), ('carnauba-wax', 'melt-processing-window', ''),
    ('pine-rosin', 'melt-processing-window', ''), ('grog-1um', 'melt-processing-window', ''),
    ('soy-lecithin', 'melt-processing-window', ''),
]
ORDER = ['valid', 'provisional', 'excluded', 'invalid', 'unknown']


def grades():
    before = manager(after=False)
    rows = []
    for mat, physics, cond in GRADED:
        if mv.resolve(M, mat) is None:
            print('SKIP grade %s (its contributor is absent)' % mat)
            continue
        b = cov.evaluate(before, mat, physics, cond)
        a = cov.evaluate(M, mat, physics, cond)
        bs = b.get('status', 'unknown') if b.get('ok') else 'unknown'
        rows.append((mat, physics, cond or '-', bs, a['status']))
        check('%s %s@%s: %s -> %s (not worse)' % rows[-1], ORDER.index(a['status']) <= ORDER.index(bs), a)
    for r in rows:
        print('  grade  %-20s %-22s %-14s %-12s -> %s' % r)
    moved = [r for r in rows if r[3] in ('invalid', 'unknown') and r[4] == 'provisional']
    check('%d of %d graded pairs moved from invalid / unknown to provisional; none is valid (every migrated value is a '
          'prior or undetermined, or the slot is a stand-in)' % (len(moved), len(rows)),
          moved and not any(r[4] == 'valid' for r in rows if r[1] not in ('melt-processing-window',)))


def no_collisions():
    seen, dup = {}, []
    for who, rows in contributions().items():
        for cls, rs in rows.items():
            for r in rs:
                if (cls, r['name']) in seen:
                    dup.append((cls, r['name'], seen[(cls, r['name'])], who))
                seen[(cls, r['name'])] = who
    mc, ms = _mod('mech.custom.material_core'), _mod('mech.mech_material_seed')
    if mc and ms:
        for cls, rs in mc.core_seed_rows(ms.SEED_MECH_MATERIAL_OPTIONS).items():
            for r in rs:
                if (cls, r['name']) in seen:
                    dup.append((cls, r['name'], seen[(cls, r['name'])], 'mech material_core'))
    for r in _base_materials():
        if ('MaterialsScienceMaterial', r['name']) in seen:
            dup.append(('MaterialsScienceMaterial', r['name'], seen[('MaterialsScienceMaterial', r['name'])], 'base seed'))
    check('no two contributors write a row of the same name (%d rows contributed)' % len(seen), not dup, dup)
    counts = {who: {cls: len(rs) for cls, rs in rows.items()} for who, rows in contributions().items()}
    print('contributed rows: %s' % json.dumps(counts, sort_keys=True))


def main():
    for part in (thermal_windows_parity, constituents, rule_of_mixtures, dangling_scan, no_collisions, grades):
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
