"""mat-11 selftest: material interactions (self = inherent property, pairs = MaterialInteraction rows), hand-computed.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_interaction

Part 1 runs on a small stub tree whose every number is written here. Part 2 checks the mech friction_json mirror
against the core (mat-11 migration parity); it imports mech's seed (the module that contributes the rows), which is the
one place this core selftest reaches into a module, because the mirror lives there.
"""
import json
from types import SimpleNamespace

from materialsScience import material_view as mv
from materialsScience.material_coverage import TRUSTED
from materialsScience.material_vocabulary import INTERACTION_KINDS, VOCAB, canonical, interaction_property

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _raises(fn):
    try:
        fn()
    except KeyError:
        return True
    return False


def _mgr():
    mats = [dict(name='mat-x', aliases_json='["opt-x"]'), dict(name='mat-y', aliases_json='[]'),
            dict(name='mat-z', aliases_json='[]')]
    secs, vals = [], []
    for cond, (s, k, basis) in (('', (0.30, 0.25, 'cited')), ('printed-XY', (0.45, 0.40, 'measured'))):
        srow, vrows = mv.section_seed_rows('mat-x', 'tribology', [
            dict(property='frictionStaticSelf', value=s, basis=basis, source='hand %s' % cond),
            dict(property='frictionKineticSelf', value=k, basis=basis, source='hand %s' % cond)], condition=cond)
        secs.append(srow)
        vals += vrows
    # mat-y and mat-z each hold a plain frictionCoefficient: no rule may combine them into a pair value
    for m in ('mat-y', 'mat-z'):
        srow, vrows = mv.section_seed_rows(m, 'tribology', [dict(property='frictionCoefficient', value=0.5, source='hand')])
        secs.append(srow)
        vals += vrows
    pairs = [
        # given from y's side on purpose: storage must sort the pair
        mv.interaction_seed_row('mat-y', 'mat-x', 'friction', 'mu_static', 0.20, basis='cited', is_prior=True, source='book prior'),
        mv.interaction_seed_row('mat-x', 'mat-y', 'friction', 'mu_kinetic', 0.15, basis='cited', is_prior=True, source='book prior'),
        mv.interaction_seed_row('mat-x', 'mat-y', 'friction', 'mu_static', 0.25, condition_a='printed-XY', basis='measured',
                                source='rig run 7'),
        mv.interaction_seed_row('mat-x', 'mat-z', 'friction', 'mu_static', low=0.1, high=0.3, basis='knob', source='stated knob'),
        mv.interaction_seed_row('mat-y', 'mat-z', 'friction', 'mu_static', 0.6, basis='undetermined', source=''),
    ]
    T = dict(MaterialsScienceMaterial={m['name']: SimpleNamespace(**m) for m in mats},
             MaterialSection={r['name']: SimpleNamespace(**r) for r in secs},
             MaterialPropertyValue={r['name']: SimpleNamespace(**r) for r in vals},
             MaterialInteraction={r['name']: SimpleNamespace(**r) for r in pairs})
    return SimpleNamespace(objectTables=T)


def stub_checks():
    M = _mgr()
    check('vocabulary: self keys live in tribology with unit "-"', VOCAB['frictionStaticSelf'][:2] == ('tribology', '-')
          and canonical('mu_kinetic_self')[0] == 'frictionKineticSelf')
    check('vocabulary: friction maps its properties to the self keys', interaction_property('friction', 'frictionStaticSelf')
          == 'mu_static' and INTERACTION_KINDS['friction']['properties']['mu_kinetic'][2] == 'frictionKineticSelf')
    check('storage sorts the pair (given y, x -> mat-x~mat-y)',
          'mat-x~mat-y#friction:mu_static' in M.objectTables['MaterialInteraction'])

    r = mv.interaction(M, 'mat-x', 'opt-x', 'friction', 'mu_static')        # alias resolves to the same material
    check('self: x on x (via alias) = its own frictionStaticSelf 0.30, self True',
          r['value'] == 0.30 and r['self'] is True and r['source_row'] == {
              'class': 'MaterialPropertyValue', 'name': 'mat-x#tribology:frictionStaticSelf'}, r)
    check('self: cited, not prior -> valid (coverage TRUSTED rule)', r['credibility'] == 'valid' and 'cited' in TRUSTED, r)
    r = mv.interaction(M, 'mat-x', 'mat-x', 'friction', 'mu_kinetic', condition_a='printed-XY', condition_b='printed-XY')
    check('self: printed-XY condition read from its own section: 0.40 measured, valid',
          (r['value'], r['basis'], r['credibility']) == (0.40, 'measured', 'valid'), r)
    r = mv.interaction(M, 'mat-x', 'mat-x', 'friction', 'mu_static', condition_a='printed-Z', condition_b='printed-Z')
    check('self: printed-Z not held -> general 0.30, provisional with the reason',
          r['value'] == 0.30 and r['credibility'] == 'provisional' and any('printed-Z' in x for x in r['reasons']), r)

    ab = mv.interaction(M, 'mat-x', 'mat-y', 'friction', 'mu_static')
    ba = mv.interaction(M, 'mat-y', 'mat-x', 'friction', 'mu_static')
    check('pair: order-independent (x,y) == (y,x) = 0.20 from the same row',
          ab['value'] == ba['value'] == 0.20 and ab['source_row'] == ba['source_row'] and ab['self'] is False, (ab, ba))
    check('pair: a cited prior grades provisional ("prior (verify)")',
          ab['credibility'] == 'provisional' and ab['reasons'] == ['prior (verify)'], ab)
    r1 = mv.interaction(M, 'mat-x', 'mat-y', 'friction', 'mu_static', condition_a='printed-XY')
    r2 = mv.interaction(M, 'mat-y', 'mat-x', 'friction', 'mu_static', condition_b='printed-XY')
    check('pair: condition specificity: x@printed-XY on y = the measured 0.25 row, either order, valid',
          r1['value'] == r2['value'] == 0.25 and r1['credibility'] == 'valid' and r1['levels'][-1]['conditions'] == ['printed-XY', ''],
          (r1, r2))
    r = mv.interaction(M, 'mat-x', 'mat-y', 'friction', 'mu_static', condition_a='printed-Z')
    check('pair: x@printed-Z not held -> general row 0.20, provisional naming the condition',
          r['value'] == 0.20 and any("'printed-Z' not held" in x for x in r['reasons']), r)
    r = mv.interaction(M, 'mat-x', 'mat-z', 'friction', 'mu_static')
    check('pair: range row -> value = midpoint 0.2, min 0.1, max 0.3; knob grades provisional',
          (r['value'], r['min'], r['max'], r['credibility']) == (0.2, 0.1, 0.3, 'provisional') and 'basis knob' in r['reasons'], r)
    r = mv.interaction(M, 'mat-y', 'mat-z', 'friction', 'mu_static')
    check('pair: an uncited (undetermined) value grades provisional', r['credibility'] == 'provisional'
          and 'basis undetermined' in r['reasons'], r)

    b = mv.interaction(M, 'mat-x', 'mat-y', 'friction')
    check('bundle: property=None -> {mu_static 0.20, mu_kinetic 0.15}, two source rows',
          b['value'] == {'mu_static': 0.20, 'mu_kinetic': 0.15} and len(b['source_row']) == 2 and b['gaps'] == [], b)

    g = mv.interaction(M, 'mat-y', 'mat-z', 'friction', 'mu_kinetic')
    check('missing pair: value None, invalid, the named gap', g['value'] is None and g['credibility'] == 'invalid' and g['gaps'] ==
          ['friction mu_kinetic: no pair value held for mat-y / mat-z'], g)
    g = mv.interaction(M, 'mat-z', 'mat-z', 'friction', 'mu_static', condition_a='printed-XY', condition_b='printed-XY')
    check('missing self: the gap names self or pair and the condition',
          g['value'] is None and g['gaps'] == ['friction mu_static: no self or pair value held for mat-z@printed-XY / mat-z@printed-XY'], g)
    g = mv.interaction(M, 'mat-x', 'mat-y', 'friction', 'mu_static', state='lubricated')
    check('state must match: lubricated is a gap, never the dry row', g['value'] is None and g['gaps'][0].endswith('[lubricated]'), g)
    check('no derived value without a cited rule (y, z both hold frictionCoefficient 0.5)',
          g['derived'] is False and g['derivation'] is None and [lv['level'] for lv in g['levels']] == ['pair', 'derived']
          and g['levels'][-1]['found'] is False, g['levels'])
    g = mv.interaction(M, 'mat-x', 'unobtainium', 'friction')
    check('unknown material: a named gap, no value', g['value'] is None and 'unobtainium' in g['gaps'][0], g)
    check('unknown kind / property raise KeyError', _raises(lambda: mv.interaction(M, 'mat-x', 'mat-y', 'magic'))
          and _raises(lambda: mv.interaction(M, 'mat-x', 'mat-y', 'friction', 'mu_wobble')))


def parity_checks():
    from mech.custom import material_core as mc
    from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as OPTIONS
    rows = mc.core_seed_rows(OPTIONS)
    T = {cls: {r['name']: SimpleNamespace(**r) for r in rs} for cls, rs in rows.items()}
    T['MechMaterialOption'] = {o['name']: SimpleNamespace(**o) for o in OPTIONS}
    M = SimpleNamespace(objectTables=T)
    entries = [(o['name'], k, e, json.loads(o['properties_json'])['friction_json'])
               for o in OPTIONS for k, e in sorted(((json.loads(o['properties_json']).get('friction_json') or {}).get('value') or {}).items())]
    n_self = sum(1 for o, k, _e, _f in entries if mc.CORE_NAMES[o] == mc.CORE_NAMES[k.split('@')[0]])
    check('mirror: 65 friction_json entries, 9 of them a material on itself', (len(entries), n_self) == (65, 9), (len(entries), n_self))
    selfs = [v for v in rows['MaterialPropertyValue'] if v['property'].endswith('Self')]
    mirror_self = [v for v in selfs if v['provenance_id'] == 'mat-11-mech-friction']
    others = sorted(v['name'] for v in selfs if v['provenance_id'] != 'mat-11-mech-friction')
    derived = [r for r in rows['MaterialInteraction'] if r['basis'] == 'derived']
    check('core: 18 mirror self values (9 x static + kinetic), plus the 2 cited self values held elsewhere (carbon steel '
          'oiled, jgn; PLA on PLA, mj-4); 80 pair rows (40 pairs x 2; 16 entries were the same pair from its other side) '
          'plus 6 derived aluminium-on-PLA reference estimates (mj-4)',
          len(mirror_self) == 18 and others == ['carbon-steel#tribology@machine-oil:frictionKineticSelf',
                                                'pla#tribology:frictionStaticSelf']
          and len(rows['MaterialInteraction']) == 86 and len(derived) == 6
          and all(r['material_b_ref'] == 'pla' and r['material_a_ref'].startswith('aluminium') for r in derived),
          (len(mirror_self), others, len(rows['MaterialInteraction']), len(derived)))
    bad = []
    governed = {r['name'] for r in rows['MaterialInteraction'] if r['provenance_id'] == 'mj-4-friction'
                and 'supersedes' in r['notes']}
    superseded = []
    for o, k, e, fj in entries:
        counter, _, state = k.partition('@')
        r = mv.interaction(M, o, counter, 'friction', state=state)
        tag = e.get('basis') or fj.get('provenance')
        want_basis = 'knob' if 'knob' in tag else 'cited'
        same = mc.CORE_NAMES[o] == mc.CORE_NAMES[counter]
        pair = '~'.join(sorted((mc.CORE_NAMES[o], mc.CORE_NAMES[counter])))
        if '%s#friction:mu_static' % pair in governed:     # a cited value governs it (mj-4): checked below
            superseded.append((o, k, e))
            continue
        if not (r['value'] == {'mu_static': e['mu_static'], 'mu_kinetic': e['mu_kinetic']} and r['self'] is same
                and r['basis'] == want_basis and r['is_prior'] and r['credibility'] == 'provisional'
                and 'friction_json[%s]' % k in r['source']):
            bad.append((o, k, r['value'], r['basis'], r['source']))
    check('parity: every mirror entry reads back through interaction() with its values, basis (textbook-prior -> cited '
          'prior, plan-knob -> knob prior), self flag and source; all provisional', not bad, bad[:3])
    ok_sup = len(superseded) == 1 and superseded[0][:2] == ('pla', 'steel_carbon')
    for o, k, e in superseded:
        r = mv.interaction(M, o, k, 'friction')
        notes = [x['notes'] for x in rows['MaterialInteraction'] if x['name'].startswith('carbon-steel~pla#friction:')]
        ok_sup = ok_sup and r['value'] == {'mu_static': 0.20, 'mu_kinetic': 0.14} and r['basis'] == 'cited' \
            and not r['is_prior'] and 'doi 10.24874/ti.1546.08.23.10' in r['source'] \
            and sorted(notes) == sorted(['lowest of Fig. 10: 0.23 / 0.18 / 0.14 at 30 / 50 / 70 N; approved by Dustin '
                                         '2026-12-22 (mj-4) [supersedes the cited prior value %g: mech MechMaterialOption '
                                         'pla friction_json[steel_carbon] (textbook-prior)]' % e['mu_kinetic'],
                                         'lowest of Fig. 9: 0.30 / 0.22 / 0.20 at 30 / 50 / 70 N; approved by Dustin '
                                         '2026-12-22 (mj-4) [supersedes the cited prior value %g: mech MechMaterialOption '
                                         'pla friction_json[steel_carbon] (textbook-prior)]' % e['mu_static']])
    check('parity: the one mirror entry a cited value governs (PLA on carbon steel) reads the cited 0.20 / 0.14 (Stoimenov '
          'et al. 2024), not a prior, and each row names the prior it replaced', ok_sup, superseded)
    r = mv.interaction(M, 'steel_carbon', 'steel_carbon', 'friction', state='rolling')
    check('parity: steel@rolling self = 0.03 / 0.02 from the tribology@rolling section',
          r['value'] == {'mu_static': 0.03, 'mu_kinetic': 0.02} and r['self'], r)
    # the furniture pairs (what is held today, nothing invented)
    r = mv.interaction(M, 'pla', 'steel', 'friction', condition_a='printed-XY')
    check('furniture: PLA@printed-XY on steel = the general cited 0.20 / 0.14 (mj-4), provisional only because the '
          'printed-XY condition is not held',
          r['value'] == {'mu_static': 0.20, 'mu_kinetic': 0.14} and r['credibility'] == 'provisional'
          and r['basis'] == 'cited' and not r['is_prior'] and any('printed-XY' in x for x in r['reasons']), r)
    r = mv.interaction(M, 'pla', 'pla', 'friction', condition_a='printed-XY', condition_b='printed-XY')
    st = r['properties']['mu_static']
    check('furniture: PLA on PLA: static = its own cited frictionStaticSelf 0.12 (Santana et al. 2021, mj-4), provisional '
          'because printed-XY falls back to the general value; kinetic still a named gap',
          r['value'] == {'mu_static': 0.12} and st['self'] and st['basis'] == 'cited'
          and st['credibility'] == 'provisional' and 'doi 10.1177/1464420720978997' in st['source']
          and r['gaps'] == ['friction mu_kinetic: no self or pair value held for pla@printed-XY / pla@printed-XY'],
          (r['value'], r['gaps']))
    r = mv.interaction(M, 'aluminium-6063', 'pla', 'friction', 'mu_static')
    dv = json.loads([x for x in rows['MaterialInteraction'] if x['name'] == 'aluminium-6063~pla#friction:mu_static'][0]['derivation_json'])
    check('furniture: aluminium on PLA = 0.20, a DERIVED reference estimate (basis derived, provisional), its rule naming '
          'the PLA-on-steel input and the reason',
          r['value'] == 0.20 and r['basis'] == 'derived' and r['credibility'] == 'provisional'
          and r['reasons'] == ['basis derived'] and dv['inputs'][0]['material'] == 'carbon-steel~pla'
          and 'polymer side' in dv['rule'], (r['value'], r['basis'], r['reasons']))
    r = mv.interaction(M, 'steel', 'carbon-steel', 'friction')
    check('furniture: steel on steel = its own self property 0.74 / 0.57 (prior), self True',
          r['value'] == {'mu_static': 0.74, 'mu_kinetic': 0.57} and r['self'] and r['credibility'] == 'provisional', r)
    r = mv.interaction(M, 'stainless-304', 'pla', 'friction')
    check('furniture: stainless on PLA is a named gap (only carbon steel on PLA is held)', r['value'] is None and len(r['gaps']) == 2)


def main():
    stub_checks()
    parity_checks()
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
