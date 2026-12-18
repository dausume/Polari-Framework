"""@module buildings_structure.buildings_structure_selftest - bld-6: the structure engine proves itself before it answers.

Checks marked [engine] need Pynite. Without it they are NOT RUN, which is reported and is not a pass.
"""
import inspect
import json
import sys
from types import SimpleNamespace

from buildings import buildings_seed as BS
from buildings.objects.building import _shared as BW
from buildings_homes import buildings_homes_seed as H
from buildings_structure import buildings_structure_basis as B, buildings_structure_seed as S
from buildings_structure.custom import pynite_bridge as P
from buildings_structure.objects.structure import _shared as W

_res, _not_run = [], []


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def tables(*drop):
    t = {}
    for pairs in (BS.BUILDINGS_SEED_PAIRS, H.BUILDINGS_HOMES_SEED_PAIRS, S.BUILDINGS_STRUCTURE_SEED_PAIRS):
        for n, _c, rows in pairs:
            t.setdefault(n, {}).update({r['name']: r for r in rows})
    for d in drop:
        t[d] = {}
    return t


def mgr(t):
    return SimpleNamespace(idList=[], objectTables=t)


def main():
    cls = dict(StructureProof=B.StructureProof, StructureMemberCase=B.StructureMemberCase)
    check('1. every seeded row fits its class and has a unique name', all(
        len({r['name'] for r in rows}) == len(rows)
        and all(set(r) - {'_converge'} <= set(inspect.signature(c.__init__).parameters) for r in rows)
        and cls.get(n, c) is c for n, c, rows in S.BUILDINGS_STRUCTURE_SEED_PAIRS))
    src = S.SEED_STRUCTURE_SOURCES[0]
    check('1. the design aid is a source row with its file hash, a listed kind, and what was and was not read',
          len(src['file_sha1']) == 40 and src['source_kind'] in BW.SOURCE_KINDS and src['what_read'] and src['not_read'])
    exp = [(p, e) for p in S.SEED_STRUCTURE_PROOFS for e in json.loads(p['expected_json'])]
    check('2. four proofs, 18 published formulas, each with its figure, its printed form and a listed quantity and form',
          len(S.SEED_STRUCTURE_PROOFS) == 4 and len(exp) == 18 and all(
              p['source_ref'] == S.DA6 and p['figure'] in p['quote'] and e['printed'] and e['quantity'] in W.QUANTITIES
              and e['form'] in W.FORMS and e['num'] > 0 and e['den'] > 0 for p, e in exp))
    check('2. supports are listed words, one per node',
          all(len(json.loads(p['supports_json'])) == len(json.loads(p['spans_json'])) + 1
              and set(json.loads(p['supports_json'])) <= set(W.SUPPORTS) for p in S.SEED_STRUCTURE_PROOFS))
    loose = [e for _p, e in exp if e['tolerance'] != S.EXACT]
    check('3. every tolerance is the arithmetic one (1e-9), except the two formulas the source prints with a rounded '
          'divisor (185), whose tolerance is that rounding and says so',
          len(loose) == 2 and all(e['den'] == 185 and e['tolerance'] == 0.5 / 185 and '185' in e['tolerance_why']
                                  for e in loose))
    check('3. the rounded divisor is honest: the exact one, from the source\'s own deflection formula at its own x, is 184.6, inside 184.5 to 185.5',
          184.5 < 1 / _exact_propped() < 185.5, 1 / _exact_propped())
    an = {a['name']: a for a in S.SEED_STRUCTURE_ANALYSES}
    check('4. two analyses, each naming a read-only function of the bridge, and one solution to run each',
          len(an) == 2 and all(getattr(getattr(P, a['callable_ref'].split(':')[1]), '__name__', '') for a in an.values())
          and len(S.SEED_STRUCTURE_SOLUTIONS) == 2
          and all(any('"%s"' % n in x['definition'] for x in S.SEED_STRUCTURE_SOLUTIONS) for n in an))

    # ---- refusal when the engine is absent (simulated by asking for a module that does not exist) ----
    real = P.ENGINE_IMPORT
    P.ENGINE_IMPORT = 'no_such_engine_module'
    try:
        info = P.engine_info()
        r = P.member_case(mgr(tables()), H.SEED_HOME_MEMBER_CASES[0]['name'])
        pr = P.engine_proofs(mgr(tables()))
    finally:
        P.ENGINE_IMPORT = real
    check('5. engine absent: no result, a refusal that names the engine and the version to install',
          not info['available'] and not r['ok'] and r['verdict'] == 'refused' and 'PyNiteFEA' in r['error']
          and W.ENGINE_VERSION in r['error'] and 'runs' not in r and not pr['ok'] and pr['verdict'] == 'refused')

    # ---- the member cases, as rows ----
    lines = {l['name']: l for l in H.SEED_HOME_ORDER_LINES}
    prods = {p['name'] for p in H.SEED_HOME_PRODUCTS}
    mc = H.SEED_HOME_MEMBER_CASES
    check('6. two joist cases: each names a real buy-list row and product, quotes that row, and says its span is a '
          'bought length and its load a unit load',
          len(mc) == 2 and all(
              c['order_line_ref'] in lines and c['product_ref'] in prods and c['span_quote'] in lines[c['order_line_ref']]['quote']
              and c['span_basis'] == 'bought-length-upper-bound' and c['load_basis'] == 'unit' and c['load_N_per_mm'] == 1.0
              and c['span_basis'] in W.SPAN_BASES and c['load_basis'] in W.LOAD_BASES and c['orientation'] in W.ORIENTATIONS
              and lines[c['order_line_ref']]['product_ref'] == c['product_ref'] for c in mc))
    check('6. spans are the printed feet times 304.8 mm exactly: 16 ft = 4876.8 mm, 20 ft = 6096 mm',
          [c['span_mm'] for c in mc] == [4876.8, 6096.0])
    soft = {v['name']: v for v in H.SEED_HOME_MATERIAL_VALUES if v['name'].startswith('wood-softwood#')}
    e12, eg = soft['wood-softwood#elastic:flexuralModulus:L'], soft['wood-softwood#elastic@green:flexuralModulus:L']
    wood = H.M.WOOD['rows']
    s12 = [r['modulus_of_elasticity_MPa'] for r in wood if r['klass'] == 'softwoods' and r['moisture'] == '12%']
    check('7. the softwood range is the lowest and highest of all 47 softwoods of the table, marked derived, with the '
          'species at each end named: 5500 to 13700 MPa at 12 %, 4400 to 11000 MPa green',
          len(s12) == 47 and (e12['low'], e12['high']) == (min(s12) * 1e6, max(s12) * 1e6) == (5.5e9, 13.7e9)
          and (eg['low'], eg['high']) == (4.4e9, 11.0e9) and e12['basis'] == 'derived'
          and 'Cedar, Northern white' in e12['notes'] and 'Pine, Slash' in e12['notes'], (e12, eg))

    if not P.engine_info()['available']:
        for label in ('8. [engine] the engine reproduces all 18 published formulas',
                      '8. [engine] the proofs analysis answers passes, and fails for a wrong coefficient',
                      '8. [engine] a wrong coefficient is caught, and member results are then refused by the proof\'s name',
                      '8. [engine] with no proofs held, nothing is shown',
                      '9. [engine] the constants that do not enter change nothing',
                      '10. [engine] joist cases run at both ends of the range in both moisture states and match the closed form',
                      '10. [engine] the verdict is unknown and names what is missing',
                      '12. [engine] against IRC 2012: deflection at 2 loads x 4 spacings x 2 limits, closed form matched',
                      '12. [engine] the span table is judged beside it; a bought length cannot fail',
                      '12. [engine] a span the design states itself can fail',
                      '12. [engine] with no code rows held nothing is judged',
                      '11. [engine] a value held for one moisture state is not borrowed for another'):
            _not_run.append(label)
            print('NOT RUN ' + label)
    else:
        engine_checks(mc, e12, eg)
    print('\n%d/%d passed, %d not run%s' % (sum(_res), len(_res), len(_not_run),
                                           ' (engine absent: %s)' % P.engine_info()['why'] if _not_run else ''))
    return 0 if all(_res) else 1


def _exact_propped():
    """Largest deflection coefficient of the propped cantilever from the source's own Dx formula at its own x."""
    x = (1 + 33 ** 0.5) / 16
    return x / 48 * (1 - 3 * x ** 2 + 2 * x ** 3)


def engine_checks(mc, e12, eg):
    info = P.engine_info()
    p = P.proofs_of(S.SEED_STRUCTURE_PROOFS)
    n = sum(len(x['checks']) for x in p['proofs'])
    worst = max(c['relative_error'] for x in p['proofs'] for c in x['checks'] if c['tolerance'] == S.EXACT)
    check('8. [engine] Pynite %s (pinned %s) reproduces all 18 published formulas; worst exact one off by %.1e'
          % (info['version'], info['pinned'], worst), info['at_pinned_version'] and p['ok'] and n == 18, p['failed'])
    ep = P.engine_proofs(mgr(tables()))
    check('8. [engine] the proofs analysis answers passes with all four proofs and the engine version; with a wrong '
          'coefficient it answers fails and names the proof',
          ep['ok'] and ep['verdict'] == 'passes' and ep['count'] == 4 and ep['engine']['version'] == info['version']
          and not ep['failed'], ep.get('failed'))
    bad = dict(S.SEED_STRUCTURE_PROOFS[0])
    e = json.loads(bad['expected_json'])
    e[2] = dict(e[2], den=380)
    bad['expected_json'] = json.dumps(e)
    t = tables()
    t['StructureProof'] = dict(t['StructureProof'], **{bad['name']: bad})
    P._PROOF_CACHE.clear()
    ep = P.engine_proofs(mgr(t))
    check('8. [engine] the proofs analysis answers fails for it', not ep['ok'] and ep['verdict'] == 'fails' and ep['failed'] == [bad['name']])
    r = P.member_case(mgr(t), mc[0]['name'])
    check('8. [engine] a wrong coefficient (5/380 for 5/384) is caught, and member results are then refused by the '
          'proof\'s name', not r['ok'] and r['verdict'] == 'refused' and bad['name'] in r['error'] and 'runs' not in r, r.get('error'))
    P._PROOF_CACHE.clear()
    r = P.member_case(mgr(tables('StructureProof')), mc[0]['name'])
    check('8. [engine] with no proofs held, nothing is shown', not r['ok'] and r['verdict'] == 'refused' and 'unproved' in r['error'])
    a = [c['got'] for x in S.SEED_STRUCTURE_PROOFS for c in P.run_proof(x)]
    b = [c['got'] for x in S.SEED_STRUCTURE_PROOFS for c in P.run_proof(x, filler=777.0)]
    check('9. [engine] the constants that do not enter (G, Poisson, density, Iy, J) change nothing when set to 777', a == b)
    P._PROOF_CACHE.clear()
    m = mgr(tables())
    ok, detail = True, ''
    for c in mc:
        r = P.member_case(m, c['name'])
        L, w = c['span_mm'], c['load_N_per_mm']
        want = {('12%', 'low'): (5500.0, 38.1, 285.8), ('12%', 'high'): (13700.0, 38.1, 285.8),
                ('Green', 'low'): (4400.0, 39.7, 292.1), ('Green', 'high'): (11000.0, 39.7, 292.1)}
        got = {(x['moisture'], x['modulus_end']): x for x in r.get('runs', [])}
        if set(got) != set(want):
            ok, detail = False, sorted(got)
            break
        for k, (E, bb, d) in want.items():
            I = bb * d ** 3 / 12
            defl, sig, tau = 5 * w * L ** 4 / (384 * E * I), (w * L ** 2 / 8) / (bb * d ** 2 / 6), 1.5 * (w * L / 2) / (bb * d)
            x = got[k]
            if not (abs(x['midspan_deflection_mm'] / defl - 1) < 1e-9 and abs(x['bending_stress_MPa'] / sig - 1) < 1e-9
                    and abs(x['shear_stress_MPa'] / tau - 1) < 1e-9 and (x['b_mm'], x['d_mm'], x['E_MPa']) == (bb, d, E)):
                ok, detail = False, (k, x, defl, sig, tau)
    check('10. [engine] each joist case runs at both ends of the softwood range, dry on the dry least size and green on '
          'the green least size, and deflection, bending stress and shear stress match the closed forms', ok, detail)
    r = P.member_case(m, mc[0]['name'])
    check('10. [engine] the verdict is unknown and names what is missing: a design span, a design load, design values, '
          'the room use and finish, the joist spacing; the clear-wood values are carried for scale and marked as not design values',
          r['ok'] and r['verdict'] == 'unknown' and len(r['missing']) == 5 and 'bought-length' in r['missing'][0]
          and 'room use' in r['missing'][3] and 'spacing' in r['missing'][4]
          and 'unit' in r['missing'][1] and 'grade' in r['missing'][2] and r['proofs_passed'] == 4
          and all('Not design values' in x['clear_wood_reference']['note'] for x in r['runs'])
          and r['runs'][0]['clear_wood_reference']['modulus_of_rupture_MPa'] == [45.0, 112.0], r)
    code = r['code']
    ck = {(x['live_load_kPa'], x['spacing_mm'], x['limit']): x for x in code['deflection_checks']}
    L = mc[0]['span_mm']
    worst = 5 * (1.916e-3 * 304.8) * L ** 4 / (384 * 4400.0 * (39.7 * 292.1 ** 3 / 12))
    a, b = ck[(1.916, 304.8, 'L/360')], ck[(1.916, 609.6, 'L/360')]
    check('12. [engine] against IRC 2012 the first joist is judged at 2 loads x 4 spacings x 2 limits. At 40 psf and '
          '304.8 mm spacing its worst deflection (softest green softwood) matches the closed form and meets L/360 even '
          'at its full bought length; at 609.6 mm the softwood range straddles the limit, so that one is unknown',
          len(ck) == 16 and abs(a['deflection_range_mm'][1] / worst - 1) < 1e-9 and a['verdict'] == 'meets'
          and abs(a['allowed_deflection_mm'] - L / 360) < 1e-9 and 0 < a['margin_worst'] < 1 and b['verdict'] == 'unknown'
          and b['margin_worst'] < 0 < b['margin_best'], (a, b))
    check('12. [engine] the span table is judged beside it (74 of 128 cells allow 4876.8 mm) and no check fails, because '
          'a bought length is only an upper bound on the span',
          code['span_table']['cells_allowing'] == 74 and code['span_table']['verdict'] == 'unknown'
          and code['span_table']['span_is_upper_bound'] and not any(x['verdict'] == 'fails' for x in code['deflection_checks'])
          and code['source'] == 'bsrc-icc-irc-2012')
    t = tables()
    t['StructureMemberCase'] = {k: dict(v, span_basis='stated-in-design', span_mm=7200.0) for k, v in t['StructureMemberCase'].items()}
    r2 = P.member_case(mgr(t), mc[0]['name'])['code']
    check('12. [engine] a span the design states itself can fail: 7200 mm is longer than every cell of the table, and '
          'at 40 psf and 609.6 mm spacing even the stiffest softwood breaks L/360',
          r2['span_table']['verdict'] == 'fails' and any(
              x['verdict'] == 'fails' and x['margin_best'] < 0 for x in r2['deflection_checks']
              if (x['live_load_kPa'], x['spacing_mm'], x['limit']) == (1.916, 609.6, 'L/360')), r2['span_table'])
    sl, sl2 = code['span_tables']['room-sleeping'], r2['span_tables']['room-sleeping']
    check('12. [engine] the sleeping-area table is judged beside the living-area one: 95 of its 128 cells allow '
          '4876.8 mm, and 7200 mm, which fails the living-area table, is still allowed in 10 sleeping-area cells',
          set(code['span_tables']) == {'room-not-sleeping', 'room-sleeping'} and code['span_tables']['room-not-sleeping'] == code['span_table']
          and (sl['cells'], sl['cells_allowing'], sl['clause']) == (128, 95, 'Table R502.3.1(1)')
          and (sl2['verdict'], sl2['cells_allowing']) == ('unknown', 10), (sl, sl2))
    r3 = P.member_case(mgr(tables('BuildingCodeValue')), mc[0]['name'])
    check('12. [engine] with no code rows held nothing is judged, and the answer says the code limits are missing',
          r3['ok'] and r3['code'] is None and any('no BuildingCodeValue' in x for x in r3['missing']))
    t = tables()
    t['MaterialSection'] = {k: v for k, v in t['MaterialSection'].items() if '@green' not in k}
    r = P.member_case(mgr(t), mc[0]['name'])
    check('11. [engine] a value held for one moisture state is not borrowed for another: without green rows the green '
          'runs are skipped and said so', r['ok'] and {x['moisture'] for x in r['runs']} == {'12%'}
          and len(r['skipped']) == 1 and 'Green' in r['skipped'][0], r.get('skipped'))


if __name__ == '__main__':
    sys.exit(main())
