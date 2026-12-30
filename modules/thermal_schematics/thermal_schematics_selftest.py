"""
@module thermal_schematics.thermal_schematics_selftest

Selftest of thermal_schematics (arc tsc): the network engine against closed forms, the cited air data and
correlations, the three test cases (press heat path, a cell box charging, an aluminium bushing in a steel bore), the
honesty rules (a missing value is unknown, never a pass; an unknown emissivity is bracketed over [0, 1]) and the
mech_faults rules over the windows.

    cd modules && PYTHONPATH=..:. python3 thermal_schematics/thermal_schematics_selftest.py
"""
import math
import sys

from mech.custom.material_core_selftest import M as CORE
from materialsScience.engines import thermal_network as tn
from thermal_schematics.custom import thermal_solve as S
from thermal_schematics.custom.thermal_from_press import from_press, schematic_rows
from thermal_schematics.objects.thermal import _data as D

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append(bool(ok))
    print('  [%s] %s %s' % ('PASS' if ok else 'FAIL', name, detail))


def N(k, C=0.0, f=None):
    return dict(key=k, C=C, fixed=f)


def L(k, a, b, g, d=False):
    return dict(key=k, a=a, b=b, g=g if callable(g) else tn.constant_g(g), directed=d)


def engine():
    print('engine')
    r = tn.steady([N('amb', f=20), N('x')], [L('g', 'x', 'amb', 2.0)], [dict(node='x', P=10)])
    check('source through a conductance: T = Ta + P / G', abs(r['temps_C']['x'] - 25.0) < 1e-9 and
          abs(r['balance_W']) < 1e-9)
    r = tn.steady([N('amb', f=20), N('x')], [L('r', 'x', 'amb', tn.radiation_g(0.5))], [dict(node='x', P=100)])
    T = r['temps_C']['x'] + 273.15
    check('radiation balances eps sigma A (T^4 - Ta^4)', abs(0.5 * tn.SIGMA * (T ** 4 - 293.15 ** 4) - 100) < 1e-4)
    h = [dict(key='h', node='x', sense='x', P_max=100, set=80)]
    r = tn.steady([N('amb', f=20), N('x')], [L('g', 'x', 'amb', 1.0)], [], h)
    check('thermostat holds its set point at duty 0.6', abs(r['heaters']['h']['duty'] - 0.6) < 1e-9)
    h = [dict(key='h', node='x', sense='y', P_max=30, set=80)]
    r = tn.steady([N('amb', f=20), N('x'), N('y')], [L('g', 'x', 'y', 1.0), L('g2', 'y', 'amb', 1.0)], [], h)
    check('a heater short of power runs full and misses the set point', r['heaters']['h']['mode'] == 'full' and
          abs(r['temps_C']['y'] - 50) < 1e-9 and not r['heaters']['h']['reaches_set'])
    r = tn.steady([N('amb', f=20), N('x')], [L('g', 'x', 'amb', 1.0)], [dict(node='x', P=100)],
                  [dict(key='h', node='x', sense='x', P_max=50, set=60)])
    check('a heater above its set point is off', r['heaters']['h']['mode'] == 'off' and
          abs(r['temps_C']['x'] - 120) < 1e-9)
    t = tn.transient([N('amb', f=20), N('x', C=500.0)], [L('g', 'x', 'amb', 0.5)], [dict(node='x', P=10)],
                     t_end=2000, dt=0.5, T0={'x': 20})
    exact = 20 + 10 * 2 * (1 - math.exp(-2000 / 1000.0))
    check('implicit Euler RC warm-up within 0.01 K of the closed form', abs(t['final_C']['x'] - exact) < 0.01,
          '%.4f vs %.4f' % (t['final_C']['x'], exact))
    r = tn.steady([N('amb', f=20), N('air'), N('cell')], [L('f', 'amb', 'air', 5.0, True), L('c', 'cell', 'air', 1.0)],
                  [dict(node='cell', P=10)])
    f = [x for x in r['flows'] if x['key'] == 'f'][0]
    check('a fan stream carries the heat out (energy balance, BTU/h)', abs(r['temps_C']['air'] - 22) < 1e-9 and
          abs(r['balance_W']) < 1e-9 and abs(f['Q_BTU_h'] + 10 / tn.W_PER_BTU_H) < 1e-6)
    t = tn.transient([N('amb', f=20), N('x', C=1000)], [L('g', 'x', 'amb', 1.0)], [],
                     [dict(key='h', node='x', sense='x', P_max=200, set=100, band=2)], t_end=3000, dt=1, T0={'x': 20})
    reach = -1000 * math.log(1 - 80 / 200.0)
    check('thermostat warm-up time', abs(t['heaters']['h']['reached_set_s'] - reach) < 3,
          '%s s vs %.1f s' % (t['heaters']['h']['reached_set_s'], reach))
    check('a node with no path to ambient is refused',
          'no heat path' in tn.check([N('amb', f=20), N('x'), N('y')], [L('g', 'x', 'amb', 1)]))


def data():
    print('cited data')
    a = D.air(40.0)
    check('air at 40 C = the research table row', abs(a['k'] - 0.02735) < 1e-9 and abs(a['nu'] - 1.6999e-05) < 1e-12)
    try:
        D.air(250.0)
        check('no extrapolation past the air table', False)
    except ValueError:
        check('no extrapolation past the air table', True)
    p = D.air(30.0)
    ra = D.G0 * p['beta'] * 20 * 0.1 ** 3 / (p['nu'] ** 2 / p['Pr'])
    nu = (0.825 + 0.387 * ra ** (1 / 6) / (1 + (0.492 / p['Pr']) ** (9 / 16)) ** (8 / 27)) ** 2
    check('Churchill-Chu vertical plate as Jaffer 2023 Eq. 2', abs(D.h_natural_vertical(40, 20, 0.1) - nu * p['k'] / 0.1)
          < 1e-12)
    check('a hot face down sheds less than a hot face up',
          D.CORRELATIONS['natural-horizontal-down'](60, 20, 0.1) < D.CORRELATIONS['natural-horizontal-up'](60, 20, 0.1))
    check('oxidised steel emissivity is NOT held (not found from an acceptable source)',
          'steel-oxidised' not in D.EMISSIVITY)


def press():
    print('test case 1: press heat path')
    r = from_press(CORE, panel='1000x1000', cooling='water-cooled-bolster', water_C=25, write='no')
    q = [f for f in r['cases'][0]['flows'] if f['key'] == 'board'][0]['Q_W']
    check('water-cooled 1x1 m: board heat load = k A dT / t', abs(q - 0.23 * 1.0 * 175 / 0.025) < 1e-6,
          '%.0f W = %.0f BTU/h' % (q, q / tn.W_PER_BTU_H))
    check('water-cooled: hydraulic side clear of 65 C', r['verdict'] == 'clear')
    r = from_press(CORE, panel='1000x1000', cooling='none', write='no')
    oil = [w for w in r['windows'] if w['window'] == 'thermal-window:press-hydraulic-side-oil']
    check('uncooled: hydraulics over 65 C for ANY bolster emissivity', oil and all(
        w['status'] == 'occurs' and 'any emissivity' in w['why'] for w in oil),
          'eps 0..1 bolster %.0f..%.0f C' % (r['cases'][1]['temps_C']['bolster'],
                                             r['cases'][1]['at_emissivity_1']['temps_C']['bolster'])
          if 'at_emissivity_1' in r['cases'][1] else
          '%s' % [c['temps_C']['bolster'] for c in r['cases']])
    r = from_press(CORE, panel='1000x1000', cooling='water-cooled-bolster', write='no')
    check('water cooling with no water temperature is refused, not assumed', not r['ok'] and 'water_C' in r['error'])
    r = from_press(CORE, panel='200x200', cooling='ventilated-gap', gap_flow_m3_h=204, gap_mm=20, write='no')
    check('a stream past the held laminar range is an error, not an extrapolation', not r['ok'] and
          'laminar' in r['error'])
    rows = schematic_rows(CORE, panel='200x200', cooling='none')
    check('generated press schematic names its simplifications', len(rows['schematic']['gaps_json']) > 10)


def cells():
    print('test case 2: cells charging in a box')
    r = S.solve(CORE, 'thermal:example-18650-box', write='no')
    hot = [w for w in r['windows'] if w['window'] == 'thermal-window:cell-25r-charge' and w['case'] == 'ambient-max']
    check('closed box at 40 C: cells over the 50 C charge limit for any emissivity', hot and
          hot[0]['sides']['above']['status'] == 'occurs', 'margin %s K' % hot[0]['sides']['above']['margin_K'])
    r2 = S.solve(CORE, 'thermal:example-18650-box-fan-heater', write='no')
    cold = r2['cases'][0]
    check('fan + heater: the pad heater holds the cells at 5 C at -10 C ambient', abs(cold['temps_C']['cells'] - 5.0)
          < 1e-6 and 0 < cold['heaters']['pad-heater']['duty'] < 1, 'duty %.2f' % cold['heaters']['pad-heater']['duty'])
    cw = [w for w in r2['windows'] if w['window'] == 'thermal-window:cell-25r-charge']
    check('fan + heater: charge window clear at both ambients', all(w['status'] == 'clear' for w in cw))
    fan = [w for w in r2['windows'] if w['window'] == 'thermal-window:fan-aub0812h' and w['case'] == 'ambient-min']
    check('the fan at its rated minimum grades near', fan and fan[0]['status'] == 'near')
    sch = dict(S._by(CORE, 'ThermalSchematic', 'thermal:example-18650-box'), states='')
    nodes, _g, inactive = S.applicable_windows(CORE, sch, [n for n in S._rows(CORE, 'ThermalNode')
                                                           if n['schematic_ref'] == sch['name']])
    check('a charge window is not graded when the schematic is not charging',
          any(i['window'] == 'thermal-window:cell-25r-charge' for i in inactive))


def fit():
    print('test case 3: thermal expansion fit')
    w = S.windows(CORE, schematic='thermal:example-al-bushing-in-steel')
    r = S.solve(CORE, 'thermal:example-al-bushing-in-steel', write='no')
    g = [x for x in r['windows'] if x['window'] == 'thermal-window:example-bushing-fit'][0]
    t_jam = 20 + 0.015 / (30 * (2.16e-5 - 1.2e-5))
    check('derived band: the fit closes at 20 + c / (L (a_al - a_steel))',
          abs(g['band_if_both_at_one_temperature_C'][1] - t_jam) < 1e-6, '%.1f C' % t_jam)
    check('windows() lists the stated, part and fit windows', w['ok'] and
          {'thermal-window:example-bushing-fit', 'thermal-window:grease-skf-lgmt2'} <= {x['name'] for x in w['windows']})


def honesty():
    print('honesty')
    name = 'thermal:example-18650-box-fan-heater'
    rows = {'schematic': S._by(CORE, 'ThermalSchematic', name), 'windows': [],
            'nodes': [n for n in S._rows(CORE, 'ThermalNode') if n['schematic_ref'] == name],
            'elements': [dict(e, params_json='{"area_m2": 0.0376}') if e['key'] == 'wall-in' else e
                         for e in S._rows(CORE, 'ThermalElement') if e['schematic_ref'] == name]}
    r = S.evaluate(CORE, None, '', bundle=rows)       # wall-in convection has no h and no correlation
    check('an element with no value makes every window unknown (partial grade kept)',
          r['ok'] and all(w['status'] == 'unknown' and 'partial_status' in w for w in r['windows']))
    r = S.solve(CORE, 'thermal:example-al-bushing-in-steel', environment='', mode='', t_end_s='', dt_s='', write='no')
    check('blank solution inputs restore the defaults', r['ok'] and r['mode'] == 'steady')
    r = S.solve(CORE, 'thermal:nope', write='no')
    check('unknown schematic -> error', not r['ok'])


def faults():
    print('mech_faults over the windows')
    from mech_faults.custom.fault_derivation import derive
    r = derive(CORE, thermal='thermal:example-18650-box', write='no')
    st = {(c['rule_ref'], c['status']) for c in r['candidates']}
    check('box: over-temperature while charging is a fault that occurs', ('mfd-rule:thermal-above', 'occurs') in st)
    r = derive(CORE, thermal='thermal:example-al-bushing-in-steel', write='no')
    check('bushing: the fit rule raises fm-mech-thermal-fit-closure', any(
        c['rule_ref'] == 'mfd-rule:thermal-fit' for c in r['candidates']))


def fins():
    """arc tsc-fin: the general fin law, the motor cards' numbers kept, and a part wrapped with fins solved."""
    print('fins (arc tsc-fin)')
    from materialsScience.engines import fin_array as FA
    d = dict(fin_height_m=0.015, fin_thickness_m=0.0015, pitch_m=0.005)
    c = FA.cell('straight', 20.0, 154.0, d)
    m = math.sqrt(2 * 20.0 / (154.0 * 0.0015))
    check('straight fin: eta = tanh(m Lc) / (m Lc)', abs(c['eta'] - math.tanh(m * 0.01575) / (m * 0.01575)) < 1e-12)
    big = FA.cell('annular', 20.0, 154.0, dict(d, base_radius_m=10.0))['eta']
    check('annular fin on a huge radius tends to the straight fin', abs(big - c['eta']) < 1e-4, '%.6f vs %.6f'
          % (big, c['eta']))
    small = FA.cell('annular', 20.0, 154.0, dict(d, base_radius_m=0.01))['eta']
    check('annular fin on a small radius is less efficient than straight', small < c['eta'])
    k, t = FA.k_layered([(154.0, 0.0001), (0.182, 0.0012), (154.0, 0.0001)])
    check('layered fin: k_eff = sum(k t) / sum(t)', abs(k - (2 * 154 * 0.0001 + 0.182 * 0.0012) / 0.0014) < 1e-12
          and abs(t - 0.0014) < 1e-15)
    lg = FA.cell('straight', 20.853113176264184, 154.0, d, 'legacy-area')
    check('legacy tip keeps the srx-6 fan case (h_eff 137.88 W/m2K)', abs(20.853113176264184 * lg['multiplier']
                                                                          - 137.88083676659252) < 1e-6)
    from motors.custom import axf_thermal as AT
    R, si = AT.sink_resistance(0.01, 0.05, lambda hf, p: 2 * hf / p, {'material': 'al-6061'}, 20.0)
    check('motor sink_resistance goes through the fin law', abs(R - 1 / (20.0 * 0.01 * FA.cell(
        'straight', 20.0, AT.k_of('al-6061'), d, 'legacy-area')['multiplier'])) < 1e-12)
    r = S.solve(CORE, 'thermal:example-finned-board', write='no')
    fin = [x for x in r['cases'][0].get('resolved', r.get('resolved', [])) if x.get('key') == 'fins-still'] \
        if isinstance(r.get('cases'), list) and r['cases'] else []
    check('finned board solves at both ambients', r.get('ok') and len(r['cases']) == 2, str(r.get('error', '')))
    hot = r['cases'][-1]['temps_C']['board'] if r.get('ok') else None
    check('a 10 W board with 15 mm fins in still air stays well under 100 C', hot is not None and hot < 100,
          '%.1f C at the hot ambient' % (hot or -1))
    b = S.build(CORE, 'thermal:example-finned-board', 35.0)
    rs = [x for x in b['resolved'] if x['key'] == 'fins-still']
    check('the still-air finned surface says it is an upper bound', rs and rs[0]['h_note'].startswith('UPPER BOUND'))
    so = D.fin_gap_optimum(D.air(25.0)['k'] and 55.0, 25.0, 0.1)
    check('fin-channel optimum gap 2.714 L Ra_L^-1/4 is millimetres at L = 100 mm, dT 30 K (paper: 7.52 mm)',
          0.005 < so < 0.010, '%.2f mm' % (so * 1e3))
    el_small = D.h_fin_channel_vertical(55.0, 25.0, 0.06, 0.0005)
    el_wide = D.h_fin_channel_vertical(55.0, 25.0, 0.06, 0.05)
    plate = D.h_natural_vertical(55.0, 25.0, 0.06)
    check('fin channel: a choked gap sheds far less than a plate, a wide gap approaches it', el_small < 0.2 * plate
          and abs(el_wide / plate - 1) < 0.35, 'h %.2f / %.2f vs plate %.2f' % (el_small, el_wide, plate))
    rc = S.solve(CORE, 'thermal:example-finned-board-channel', write='no')
    hc = rc['cases'][-1]['temps_C']['board'] if rc.get('ok') else None
    check('counting the fin channel runs the board hotter than the plate upper bound', hc is not None and hc > hot,
          '%.1f C vs %.1f C' % (hc or -1, hot or -1))
    wrap = S._by(CORE, 'ThermalFinWrap', 'thermal-fin-wrap:example-motor-housing')
    fc = S.fin_field_check(CORE, wrap)
    check('fins in a magnetic field: each layer\'s permeability and resistivity read or flagged unknown',
          fc['near_field'] == 'magnetic' and fc['layers'] and fc['flags'], '; '.join(fc['flags']))
    bad = dict(S._by(CORE, 'ThermalFinArray', 'thermal-fins:al-h15-t1.5-p5'), name='thermal-fins:x',
               layers_json='[{"material": "no-such-material", "thickness_m": 0.001}]')
    lay, _r, why = S.fin_layers(CORE, bad)
    check('a fin layer without k is unknown, never assumed', lay is None and 'k' in why, why)


if __name__ == '__main__':
    fins()
    engine()
    data()
    press()
    cells()
    fit()
    honesty()
    faults()
    print('\n%d/%d checks passed' % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)
