"""@module buildings_ground.buildings_ground_selftest - bld-7: the ground formulae prove themselves on their own manual."""
import inspect
import json
import sys
from types import SimpleNamespace

from buildings.objects.building import _shared as BW
from buildings_ground import buildings_ground_basis as B, buildings_ground_seed as S
from buildings_ground.custom import em1905 as E, ground_checks as G
from buildings_ground.objects.ground import _shared as W

_res = []


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def mgr(proofs=None):
    rows = S.SEED_GROUND_PROOFS if proofs is None else proofs
    return SimpleNamespace(idList=[], objectTables={'GroundProof': {r['name']: r for r in rows}})


def main():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    cls = dict(GroundProof=B.GroundProof, BuildingSource=S.BuildingSource, AnalysisDefinition=AnalysisDefinition,
               SolutionDefinition=SolutionDefinition)
    check('1. every seeded row fits its class and has a unique name; four pairs', all(
        len({r['name'] for r in rows}) == len(rows)
        and all(set(r) - {'_converge'} <= set(inspect.signature(c.__init__).parameters) for r in rows)
        and cls[n] is c for n, c, rows in S.BUILDINGS_GROUND_SEED_PAIRS) and len(S.BUILDINGS_GROUND_SEED_PAIRS) == 4)
    src = S.SEED_GROUND_SOURCES[0]
    check('1. the manual is a source row with its file hash, a listed kind, and what was and was not read',
          len(src['file_sha1']) == 40 and src['source_kind'] in BW.SOURCE_KINDS and src['what_read'] and src['not_read']
          and src['name'] == E.SOURCE)
    pr = S.SEED_GROUND_PROOFS
    check('2. six worked examples of paragraph 4-5, each with its paragraph, the printed line, a listed method and unit '
          'system, and the printed intermediate numbers',
          len(pr) == 6 and all(p['source_ref'] == E.SOURCE and p['paragraph'].startswith('4-5') and 'ksf' in p['quote']
                               and p['method'] in E.METHODS and p['unit_system'] in W.UNIT_SYSTEMS
                               and json.loads(p['printed_parts_json']) and p['printed_q_u'] > 0 for p in pr)
          and sorted(p['method'] for p in pr) == ['hansen', 'hansen', 'meyerhof', 'terzaghi', 'vesic', 'vesic'])
    check('2. every tolerance is the declared rounding one (1 percent on the answer, 2 percent on a printed part) and says why',
          all(p['tolerance'] == 0.01 and p['parts_tolerance'] == 0.02 and 'Declared' in p['tolerance_why'] for p in pr))

    t = G.table_4_4_check()
    check('3. Table 4-4, 26 angles and 312 cells, agrees with the formulae of Tables 4-3, 4-5 and 4-6 in all but one cell: '
          'Hansen N_gamma at 48 deg, printed 368.88 where the formula gives 368.67',
          len(E.TABLE_4_4) == 26 and t['cells'] == 312 and t['passes']
          and [(o[0], o[1], o[2], o[3]) for o in t['disagreeing']] == [(48, 'hansen', 'N_gamma', 368.88)]
          and abs(t['disagreeing'][0][4] - 368.67) < 0.005, t['disagreeing'])
    check('3. Table 4-1 holds 28 angles as printed and the three shapes of Table 4-2',
          len(E.TERZAGHI_TABLE) == 28 and E.TERZAGHI_TABLE[30] == (22.46, 37.16, 19.7)
          and E.TERZAGHI_SHAPE == {'strip': (1.0, 1.0), 'square': (1.3, 0.8), 'circular': (1.3, 0.6)})

    p = G.proofs(mgr())
    by = {r['name'].split(':')[-1]: r for r in p['proofs']}
    worst_q = max(abs(r['relative_difference']) for r in p['proofs'])
    worst_part = max(r['worst_part_difference'] for r in p['proofs'])
    check('4. the formulae reproduce all six printed answers (8, 5.25, 4.69, 5.86, 2.54, 2.94 ksf) and all 63 printed '
          'intermediate numbers; largest differences %.2f%% and %.2f%%' % (100 * worst_q, 100 * worst_part),
          p['ok'] and all(r['passes'] for r in p['proofs']) and len(by) == 6
          and sum(len(r['parts']) for r in p['proofs']) == 63 and worst_q < 0.007 and worst_part < 0.017,
          (p['why'], worst_q, worst_part, sum(len(r['parts']) for r in p['proofs'])))
    check('4. by hand, example b: Vesic 5.858, Hansen 4.684, Meyerhof 5.261 ksf; example a: 1.4 x 5.7 = 7.98',
          abs(by['b-vesic']['computed_q_u'] - 5.858) < 0.001 and abs(by['b-hansen']['computed_q_u'] - 4.684) < 0.001
          and abs(by['b-meyerhof']['computed_q_u'] - 5.261) < 0.001 and abs(by['a-terzaghi']['computed_q_u'] - 7.98) < 1e-9)
    check('4. no worked example uses a part of the formulae marked unproved',
          all(r['unproved'] == [] for r in p['proofs']))

    # the gate is alive: the answer another engine gave for example b (6.54 ksf) is not accepted as the printed one
    wrong = [dict(r, printed_q_u=6.54) if r['name'].endswith('b-vesic') else r for r in pr]
    pw = G.proofs(mgr(wrong))
    rw = G.bearing_capacity(mgr(wrong), '{}')
    check('5. a proof that does not hold fails, is named, and closes the gate: nothing is answered',
          not pw['ok'] and 'b-vesic' in pw['why'] and rw['verdict'] == 'refused' and 'not proved' in rw['refused'])
    r0 = G.bearing_capacity(SimpleNamespace(objectTables={}), '{}')
    check('5. with no proof rows held, nothing is answered', r0['verdict'] == 'refused' and 'no GroundProof' in r0['refused'])

    m = mgr()
    ru = G.bearing_capacity(m, json.dumps({'phi_deg': 30}))
    check('6. a soil is never assumed: missing inputs are asked for by name and the verdict is unknown',
          ru['verdict'] == 'unknown' and ru['missing'] == ['cohesion_kPa', 'depth_m', 'unit_weight_above_kN_m3',
                                                           'unit_weight_below_kN_m3', 'width_m'] and 'methods' not in ru)
    check('6. an input name that is not known is refused, not ignored',
          G.bearing_capacity(m, json.dumps({'phi': 30}))['verdict'] == 'refused'
          and G.bearing_capacity(m, 'not json')['verdict'] == 'refused')

    ft, kcf, ksf, kip = E.M_PER_FT, E.KN_M3_PER_KIP_FT3, E.KPA_PER_KSF, E.KN_PER_KIP
    metric = dict(phi_deg=30, cohesion_kPa=0, width_m=3 * ft, length_m=6 * ft, depth_m=2 * ft,
                  unit_weight_above_kN_m3=0.120 * kcf, unit_weight_below_kN_m3=0.130 * kcf, vertical_load_kN=10 * kip,
                  horizontal_load_kN=2 * kip, water_depth_m=3 * ft)
    rm = G.bearing_capacity(m, json.dumps(metric))
    mm = {x['method']: x for x in rm['methods']}
    check('7. example b asked in metric gives the same three answers (251.9, 224.3, 280.5 kPa), Terzaghi refuses the '
          'inclined load by name, and the range of the methods is reported',
          rm['verdict'] == 'computed' and all(abs(mm[k]['q_u_kPa'] / ksf - by['b-' + k]['computed_q_u']) < 1e-9
                                              for k in ('meyerhof', 'hansen', 'vesic'))
          and abs(mm['vesic']['q_u_kPa'] - 280.5) < 0.05 and abs(mm['hansen']['q_u_kPa'] - 224.3) < 0.05
          and abs(mm['meyerhof']['q_u_kPa'] - 251.9) < 0.05 and mm['terzaghi']['verdict'] == 'refused'
          and 'inclined' in mm['terzaghi']['refused']
          and rm['q_u_kPa_range'] == [mm['hansen']['q_u_kPa'], mm['vesic']['q_u_kPa']], {k: v.get('q_u_kPa') for k, v in mm.items()})
    check('7. the answer says what it does not judge, and gives the net capacity (Equation 4-2) and the ultimate load '
          '(Equation 4-5)',
          'factor of safety' in rm['not_judged'] and 'settlement' in rm['not_judged']
          and abs(mm['vesic']['q_u_net_kPa'] - (mm['vesic']['q_u_kPa'] - 0.120 * kcf * 2 * ft)) < 1e-9
          and abs(mm['vesic']['Q_u_kN'] - mm['vesic']['q_u_kPa'] * 18 * ft * ft) < 1e-6)
    check('7. the unit weight of water is the manual\'s, 0.0625 kip/ft3 = 9.818 kN/m3', abs(E.GAMMA_W - 9.818) < 0.0005)

    base = dict(c=0, B=1.0, D=0.5, gamma_D=18.0, gamma_H=18.0, W=2.0)
    ref = lambda method, **kw: E.bearing(method, **dict(base, **kw)).get('refused', '')     # noqa: E731
    check('8. cases the manual leaves open are refused by name: Hansen and Vesic at phi = 0, Meyerhof between 0 and 10 '
          'deg, an inclined load with a moment, a slope not below phi, Meyerhof on a slope',
          'not computed at phi = 0' in ref('hansen', phi=0, c=50) and 'not computed at phi = 0' in ref('vesic', phi=0, c=50)
          and 'Linear Interpolation' in ref('meyerhof', phi=8) and 'simultaneously' in ref('vesic', phi=30, Q=100, T=10, M_B=5)
          and 'beta < phi' in ref('hansen', phi=20, slope=20) and 'no factor for a ground slope' in ref('meyerhof', phi=30, slope=5))
    check('8. Terzaghi answers only the angles Table 4-1 lists, only strip, square and circular footings, and only D < B',
          'does not list' in ref('terzaghi', phi=31, W=None) and 'strip, a square and a circular' in ref('terzaghi', phi=30)
          and 'less than the minimum width' in ref('terzaghi', phi=30, W=None, D=1.0)
          and E.bearing('terzaghi', **dict(base, phi=30, W=None))['ok'])
    check('8. a horizontal load beyond Q tan(phi) is refused, and so is a water table in a soil with cohesion',
          'exceeds Q tan' in ref('vesic', phi=30, Q=100, T=60) and 'cohesive soil' in ref('vesic', phi=30, c=10, water_depth=0.8))
    rc = E.bearing('vesic', **dict(base, phi=30, c=10))
    rs = E.bearing('hansen', **dict(base, phi=30, W=None))
    rd = E.bearing('vesic', **dict(base, phi=30, D=1.5))
    check('9. parts of the formulae no worked example exercises are computed as printed and listed as unproved: cohesion '
          'with phi > 0, a strip with phi > 0, D greater than B',
          rc['ok'] and any('cohesion term' in u for u in rc['unproved']) and rs['ok']
          and any('strip footing' in u for u in rs['unproved']) and any('greater than width' in u for u in rd['unproved']))
    dry = E.bearing('vesic', **dict(base, phi=30))
    deep = E.bearing('vesic', **dict(base, phi=30, water_depth=0.5 + dry['H']))
    at_base = E.bearing('vesic', **dict(base, phi=30, water_depth=0.5))
    above = E.bearing('vesic', **dict(base, phi=30, water_depth=0.25))
    check('10. water: at or below the failure zone it changes nothing; at the base the soil below is at its submerged '
          'weight (Equation 1-6); above the base the surcharge follows Equation 1-7 and the case is marked unproved',
          abs(dry['H'] - 3 ** 0.5) < 1e-9 and deep['q_u'] == dry['q_u'] and abs(at_base['gamma_H_eff'] - (18.0 - E.GAMMA_W)) < 1e-9
          and at_base['gamma_D_eff'] == 18.0 and abs(above['gamma_D_eff'] - (18.0 - 0.5 * E.GAMMA_W)) < 1e-9
          and above['q_u'] < at_base['q_u'] < dry['q_u'] and above['unproved'] and not at_base['unproved'])
    order = [E.bearing('vesic', **dict(base, phi=a))['q_u'] for a in (20, 25, 30, 35, 40)]
    check('10. capacity grows with the friction angle and falls with a horizontal load',
          order == sorted(order) and E.bearing('vesic', **dict(base, phi=30, Q=100, T=20))['q_u'] < dry['q_u'])

    an = {a['name']: a for a in S.SEED_GROUND_ANALYSES}
    from moduleService.door_reads import read_only_problems
    check('11. two analyses, each a read-only function that reaches no write, and one solution to run each',
          len(an) == 2 and read_only_problems(list(an.values())) == {}
          and all(callable(getattr(G, a['callable_ref'].split(':')[1])) for a in an.values())
          and len(S.SEED_GROUND_SOLUTIONS) == 2
          and all(any('"%s"' % n in x['definition'] for x in S.SEED_GROUND_SOLUTIONS) for n in an)
          and [x['name'] for x in S.SEED_GROUND_SOLUTIONS] == ['bld-ground-run-proofs', 'bld-ground-run-bearing-capacity'])
    check('11. no soil of any site is held: the module seeds a source, proofs, analyses and solutions only',
          [n for n, _c, _r in S.BUILDINGS_GROUND_SEED_PAIRS] == ['BuildingSource', 'GroundProof', 'AnalysisDefinition',
                                                                 'SolutionDefinition'])
    print('%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    sys.exit(main())
