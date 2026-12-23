"""
@module shelving.custom.microfactory_jig_lift

mfc-lift (MICROFACTORY_CONFIG_PLAN "Jig lift"): the bottom lift under a floor-screwed jig, forces only.

The lift is hydraulic (plan: "A jig's lift is hydraulic, using the existing openmachines_hydraulics"):
- a SLAVE ram (plunger cylinder, one rod-gland O-ring) under the jig's platform, single acting, lowered by the
  platform's weight;
- fed by a MASTER ram of the same kind, pushed by the standard SRM drive unit (microfactory_tool_press.drive_unit)
  through a lead screw. One drive unit serves vices, lifts and gantries alike (the most adaptive option first,
  Dustin 2026-12-23), and the area ratio of the two rams is the reduction.
- With power off the load is held by the master screw's self-locking. Leakage past the O-rings has no cited rate,
  so how long it holds stays unknown.

Areas and forces use OSE's equations (openmachines_hydraulics: eq-om-cylinder-area, eq-om-cylinder-force).

SEAL FRICTION, Parker O-Ring Handbook ORD 5700 (PARKER below):
- running friction F = fc x L + fh x A (§5.11.2): fc per length of rubbing surface from Figure 5-9 (squeeze and
  hardness), fh per projected seal area from Figure 5-10 (fluid pressure); L and A per size from Table 5-4;
- break-out friction at most 3 x running "for a 70 durometer rubber against an 8 micro-inch surface" (§5.11.1);
- the squeeze of each size's recommended reciprocating gland from Design Chart 5-2-a; the friction uses its MAXIMUM;
- the figures are images: their values were read by pixel from a 400 dpi render (gridline-calibrated), with the read
  tolerance added. Where the text's worked example is larger than the reading, the text's value is used.
The curves' basis is printed on the figures: 15 micro-inch chrome-plated surface, MIL-H-5606 hydraulic oil, room
temperature, speeds over 1 ft/min. A design outside that basis has unknown friction; a feed slower than 1 ft/min is
refused as outside the data, never extrapolated.

Load factors are D-mfc-1 (microfactory_rating): the lifted mass x g x the governing static coefficient (1.25). The
platform's own mass is factored too (a conservative choice, not a reading of the standard).

Pure: numbers in, dict out.
"""
import math

from openmachines import openmachines_hydraulics as OH
from shelving.custom import microfactory_rating as MR
from shelving.custom import microfactory_tool_press as P

STATIC = MR.FACTORS[MR.GOVERNING]['static_test_powered'][0]   # 1.25, D-mfc-1
G_N = MR.G_N

PARKER = ('Parker O-Ring Handbook ORD 5700 (Parker Hannifin Corporation, O-Ring Division; Copyright 2007), '
          'Section V Dynamic O-Ring Sealing, read from the copy at '
          'https://nfc.arizona.edu/sites/default/files/2022-02/parker_o-ring_handbook.pdf (read 2026-12-23)')
LBF = 4.4482216152605          # N, exact (international pound)
IN_MM = 25.4                   # mm, exact
LBF_IN = LBF / IN_MM           # 1 lb/in in N/mm
PSI_MPA = LBF / IN_MM ** 2     # 1 psi in N/mm2 (MPa)
BAR_MPA = 0.1
FT_MIN_MM_S = 12 * IN_MM / 60.0   # 1 ft/min = 5.08 mm/s

#: Figure 5-9, fc per % squeeze (lb/in per %), the lines being straight through the origin. 70 Shore A: the text's
#: worked example "FC = 0.7 x 3.93" at 10 % compression gives 0.070, above the reading 0.0665 + 0.002.
FC_SLOPE = {
    70: (0.070, 'text example, §5.11.2: 10 % compression, 70 durometer -> fc 0.7 (read from Fig 5-9: 0.0665/%)'),
    80: (0.1220 + 0.002, 'read from Fig 5-9: 0.1220/% + read tolerance 0.002'),
    90: (0.160 + 0.002, 'read from Fig 5-9: 0.160/% + read tolerance 0.002 (the line ends at 4.0 lb/in at 25 %)'),
}
FC_MAX_SQUEEZE_PCT = 25.0      # the figure's range
#: Figure 5-10, fh (psi of projected seal area) against fluid pressure (psi): (pressure, fh) as read.
FH_READ = ((27, 11.34), (49, 12.34), (98, 14.16), (151, 15.97), (200, 17.32), (302, 20.65), (498, 25.63),
           (756, 31.65), (1027, 37.88), (1284, 43.51), (1542, 48.83), (1791, 53.77), (2044, 58.48), (2538, 66.54),
           (2898, 70.74))
FH_READ_TOL_PSI = 0.5
BREAKOUT_RATIO = {70: 3.0}     # §5.11.1, 70 durometer on an 8 micro-inch surface; other hardnesses: not stated
CONDITIONS = ('surface finish 8 micro-inch RMS or finer (break-out rule; the curves are for 15 micro-inch chrome '
              'plate, and a finer finish lowers friction, Table 5-3)', 'MIL-H-5606 hydraulic oil (curve basis)',
              'room temperature (curve basis)', 'stroke speed over 1 ft/min = 5.08 mm/s (curve basis)',
              'load on the ram axis: the guide bushing carries no side load (an off-axis load needs a bushing '
              'check, not modelled)')

#: Design Chart 5-2-a (industrial reciprocating glands): (first size, last size, cross-section in, squeeze % min, max)
GLAND_SERIES = (('006', '012', 0.070, 15, 25), ('104', '116', 0.103, 10, 17), ('201', '222', 0.139, 9, 16),
                ('309', '349', 0.210, 8, 14), ('425', '460', 0.275, 11, 16))

#: Table 5-4, Parker No. 2- size -> (Ap sq in, Lp in, Ar sq in, Lr in), as printed.
TABLE_5_4 = {
    '006': (.03, .79, .03, .39), '007': (.04, .89, .04, .49), '008': (.05, .98, .04, .58), '009': (.05, 1.08, .05,
    .68), '010': (.06, 1.18, .05, .78), '011': (.07, 1.38, .07, .98), '012': (.08, 1.57, .08, 1.17), '013': (.09,
    1.77, .09, 1.37), '014': (.10, 1.97, .10, 1.57), '015': (.11, 2.16, .11, 1.76), '016': (.12, 2.36, .12, 1.96),
    '017': (.14, 2.56, .13, 2.16), '018': (.15, 2.75, .14, 2.35), '019': (.16, 2.95, .16, 2.55), '020': (.17, 3.14,
    .17, 2.75), '021': (.18, 3.34, .18, 2.94), '022': (.19, 3.54, .19, 3.14), '023': (.20, 3.73, .20, 3.33), '024':
    (.21, 3.93, .21, 3.53), '025': (.22, 4.13, .22, 3.73), '026': (.24, 4.32, .23, 3.92), '027': (.25, 4.52, .24,
    4.12), '028': (.26, 4.72, .26, 4.32), '110': (.13, 1.77, .13, 1.17), '111': (.15, 1.97, .15, 1.37), '112': (.17,
    2.16, .17, 1.57), '113': (.19, 2.36, .18, 1.76), '114': (.20, 2.56, .20, 1.96), '115': (.22, 2.75, .22, 2.16),
    '116': (.24, 2.95, .24, 2.35), '117': (.26, 3.14, .25, 2.55), '118': (.28, 3.34, .27, 2.75), '119': (.29, 3.54,
    .29, 2.94), '120': (.31, 3.73, .31, 3.14), '121': (.33, 3.93, .32, 3.33), '122': (.35, 4.13, .34, 3.53), '123':
    (.36, 4.32, .36, 3.73), '124': (.38, 4.52, .38, 3.92), '125': (.40, 4.72, .40, 4.12), '126': (.42, 4.91, .41,
    4.32), '127': (.43, 5.11, .43, 4.51), '128': (.45, 5.30, .45, 4.71), '129': (.47, 5.50, .47, 4.90), '130': (.49,
    5.70, .48, 5.10), '131': (.50, 5.89, .50, 5.30), '132': (.52, 6.09, .52, 5.49), '133': (.54, 6.29, .54, 5.69),
    '134': (.56, 6.48, .55, 5.89), '135': (.58, 6.68, .57, 6.08), '136': (.59, 6.88, .59, 6.28), '137': (.61, 7.07,
    .61, 6.47), '138': (.63, 7.27, .63, 6.67), '139': (.65, 7.46, .64, 6.87), '140': (.66, 7.66, .66, 7.07), '141':
    (.68, 7.86, .68, 7.26), '142': (.70, 8.05, .70, 7.46), '143': (.72, 8.25, .71, 7.65), '144': (.73, 8.45, .73,
    7.85), '145': (.75, 8.64, .75, 8.05), '146': (.77, 8.84, .77, 8.24), '147': (.79, 9.04, .78, 8.44), '148': (.80,
    9.23, .80, 8.64), '149': (.82, 9.43, .82, 8.83), '210': (.34, 3.15, .34, 2.35), '211': (.36, 3.34, .36, 2.54),
    '212': (.39, 3.54, .38, 2.74), '213': (.41, 3.74, .41, 2.94), '214': (.44, 3.93, .43, 3.14), '215': (.46, 4.13,
    .46, 3.33), '216': (.48, 4.33, .48, 3.53), '217': (.51, 4.52, .50, 3.72), '218': (.53, 4.72, .53, 3.92), '219':
    (.56, 4.91, .55, 4.12), '220': (.58, 5.11, .58, 4.31), '221': (.61, 5.31, .60, 4.51), '222': (.63, 5.50, .63,
    4.71), '325': (1.00, 5.90, .99, 4.71), '326': (1.07, 6.29, 1.07, 5.10), '327': (1.14, 6.68, 1.14, 5.49), '328':
    (1.22, 7.07, 1.21, 5.88), '329': (1.29, 7.47, 1.29, 6.28), '330': (1.36, 7.86, 1.36, 6.67), '331': (1.44, 8.25,
    1.43, 7.06), '332': (1.51, 8.65, 1.51, 7.45), '333': (1.58, 9.04, 1.58, 7.85), '334': (1.66, 9.43, 1.65, 8.24),
    '335': (1.73, 9.82, 1.73, 8.63), '336': (1.81, 10.22, 1.80, 9.03), '337': (1.88, 10.61, 1.87, 9.42), '338':
    (1.95, 11.00, 1.95, 9.81), '339': (2.03, 11.40, 2.02, 10.20), '340': (2.10, 11.79, 2.10, 10.59), '341': (2.17,
    12.18, 2.17, 10.99), '342': (2.25, 12.58, 2.24, 11.38), '343': (2.32, 12.97, 2.31, 11.77), '344': (2.39, 13.36,
    2.39, 12.16), '345': (2.47, 13.75, 2.46, 12.56), '346': (2.54, 14.15, 2.54, 12.95), '347': (2.62, 14.54, 2.61,
    13.34), '348': (2.69, 14.93, 2.68, 13.73), '349': (2.76, 15.32, 2.76, 14.13), '425': (3.59, 15.72, 3.57, 14.13),
    '426': (3.69, 16.11, 3.66, 14.52), '427': (3.78, 16.51, 3.76, 14.91), '428': (3.87, 16.90, 3.85, 15.31), '429':
    (3.97, 17.29, 3.95, 15.70), '430': (4.06, 17.68, 4.04, 16.09), '431': (4.16, 18.08, 4.14, 16.48), '432': (4.25,
    18.47, 4.23, 16.88), '433': (4.35, 18.86, 4.32, 17.27), '434': (4.44, 19.25, 4.42, 17.66), '435': (4.53, 19.65,
    4.51, 18.05), '436': (4.63, 20.04, 4.61, 18.45), '437': (4.72, 20.43, 4.70, 18.84), '438': (4.91, 21.22, 4.89,
    19.63), '439': (5.10, 22.00, 5.08, 20.41), '440': (5.29, 22.79, 5.27, 21.20), '441': (5.48, 23.57, 5.46, 21.98),
    '442': (5.67, 24.36, 5.64, 22.77), '443': (5.85, 25.15, 5.83, 23.55), '444': (6.04, 25.93, 6.02, 24.34), '445':
    (6.23, 26.72, 6.21, 25.12), '446': (6.61, 28.29, 6.59, 26.69), '447': (6.98, 29.86, 6.96, 28.26), '448': (7.36,
    31.43, 7.34, 29.84), '449': (7.74, 33.00, 7.72, 31.41), '450': (8.12, 34.57, 8.09, 32.98), '451': (8.49, 36.14,
    8.47, 34.55), '452': (8.87, 37.71, 8.85, 36.12), '453': (9.25, 39.28, 9.22, 37.69), '454': (9.62, 40.85, 9.60,
    39.26), '455': (10.00, 42.42, 9.98, 40.83), '456': (10.38, 43.99, 10.36, 42.40), '457': (10.75, 45.57, 10.73,
    43.97), '458': (11.13, 47.14, 11.11, 45.54), '459': (11.51, 48.71, 11.49, 47.11), '460': (11.89, 50.28, 11.86,
    48.69),
}


def gland_squeeze(size):
    """Design Chart 5-2-a's squeeze range for a size -> (min %, max %) or None when the chart gives no gland for it."""
    n = int(size)
    for a, b, _w, lo, hi in GLAND_SERIES:
        if int(a) <= n <= int(b):
            return lo, hi
    return None


def fh_psi(p_psi):
    """fh from Figure 5-10 at a fluid pressure, plus the read tolerance. Below the first read point the first point is
    used: friction rises with pressure (Table 5-3), so it bounds from above. Beyond the figure -> None."""
    if p_psi is None or p_psi > FH_READ[-1][0]:
        return None
    if p_psi <= FH_READ[0][0]:
        return FH_READ[0][1] + FH_READ_TOL_PSI
    for (p0, f0), (p1, f1) in zip(FH_READ, FH_READ[1:]):
        if p_psi <= p1:
            return f0 + (f1 - f0) * (p_psi - p0) / (p1 - p0) + FH_READ_TOL_PSI


def seal(size, hardness=70, groove='rod', n_seals=1):
    """One ram's seal from the handbook: rubbing length, projected area, fc at the gland's maximum squeeze, and the ram
    (plunger) diameter B = Lr / pi (§5.12: Lr = pi Bmax) with its hydraulic area by eq-om-cylinder-area."""
    if size not in TABLE_5_4:
        return dict(ok=False, size=size, why='size not in Table 5-4')
    sq = gland_squeeze(size)
    if sq is None:
        return dict(ok=False, size=size, why='Design Chart 5-2-a gives no reciprocating gland for this size')
    if hardness not in FC_SLOPE:
        return dict(ok=False, size=size, why='Figure 5-9 has no %s Shore A line' % hardness)
    ap, lp, ar, lr = TABLE_5_4[size]
    length_in, area_in2 = (lr, ar) if groove == 'rod' else (lp, ap)
    b_mm = (lr if groove == 'rod' else lp) / math.pi * IN_MM
    slope, basis = FC_SLOPE[hardness]
    fc_lb_in = slope * sq[1]
    return dict(ok=True, size=size, groove=groove, hardness=hardness, n_seals=n_seals, squeeze_pct=sq,
                diameter_mm=b_mm, area_mm2=OH.evaluate('eq-om-cylinder-area', {'d': b_mm}),
                rub_length_mm=length_in * IN_MM, seal_area_mm2=area_in2 * IN_MM ** 2,
                fc_n_per_mm=fc_lb_in * LBF_IN, fc_basis=basis + '; at the gland\'s maximum squeeze %g %%' % sq[1],
                breakout_ratio=BREAKOUT_RATIO.get(hardness),
                source=PARKER + ': Table 5-4, Design Chart 5-2-a, Figure 5-9')


def seal_friction(s, p_mpa):
    """Running friction of a ram's seals at a pressure: n x (fc L + fh A). None beyond Figure 5-10's range."""
    f = fh_psi(p_mpa / PSI_MPA)
    if f is None:
        return None
    return s['n_seals'] * (s['fc_n_per_mm'] * s['rub_length_mm'] + f * PSI_MPA * s['seal_area_mm2'])


def ram_pressure(s, load_n, breakout=False, check=False):
    """The pressure under a ram that moves load_n against its own seals: p A = load + k F(p), k = 1 running or the
    break-out ratio. Solved by fixed point (F rises slowly with p). check=True also returns the total force by OSE's
    eq-om-cylinder-force (slow: the equation executor). -> dict(p_mpa, seal_n) or ok None / False."""
    k = 1.0
    if breakout:
        if s.get('breakout_ratio') is None:
            return dict(ok=None, why='break-out ratio not stated for %s Shore A' % s['hardness'])
        k = s['breakout_ratio']
    p = load_n / s['area_mm2']
    for _ in range(200):
        f = seal_friction(s, p)
        if f is None:
            return dict(ok=False, why='pressure beyond Figure 5-10 (%.0f psi)' % FH_READ[-1][0])
        q = (load_n + k * f) / s['area_mm2']
        if abs(q - p) < 1e-12:
            break
        p = q
    out = dict(ok=True, p_mpa=p, p_bar=p / BAR_MPA, seal_n=k * f, k=k)
    if check:
        out['force_kn_check'] = OH.evaluate('eq-om-cylinder-force', {'p': p / BAR_MPA, 'A': s['area_mm2']})
    return out


def lift_forces(load_n, slave, master):
    """Pressures and the master's push for a factored load at the slave: running and at break-out (both rams
    breaking out together, the worst start)."""
    out = {}
    for case, bo in (('running', False), ('breakout', True)):
        r = ram_pressure(slave, load_n, bo)
        if not r.get('ok'):
            return dict(ok=r.get('ok'), why='slave: ' + r['why'])
        fm = seal_friction(master, r['p_mpa'])
        if fm is None:
            return dict(ok=False, why='master: pressure beyond Figure 5-10')
        k = 1.0 if not bo else master.get('breakout_ratio')
        if k is None:
            return dict(ok=None, why='master: break-out ratio not stated for %s Shore A' % master['hardness'])
        out[case] = dict(p_mpa=r['p_mpa'], p_bar=r['p_bar'], slave_seal_n=r['seal_n'],
                         master_seal_n=k * fm, master_force_n=r['p_mpa'] * master['area_mm2'] + k * fm)
    out['ok'] = True
    return out


def lift(mass_kg, platform_kg, slave, master, sc, unit, stroke_mm):
    """The jig lift raising mass_kg (+ its platform) by stroke_mm: slave and master seals, lead screw sc on the
    master, standard drive unit `unit`. -> requirements, per-speed rows, the chosen row, holding and return."""
    for nm, s in (('slave', slave), ('master', master)):
        if not s.get('ok'):
            return dict(ok=s.get('ok'), why='%s seal: %s' % (nm, s.get('why')))
    if not unit.get('ok'):
        return dict(ok=unit.get('ok'), why='drive unit: %s' % unit.get('why'))
    if mass_kg is None:
        return dict(ok=None, why='mass unknown')
    platform = dict(kg=platform_kg)
    if platform_kg is None:
        platform['why'] = 'platform mass unknown (no design yet): see platform_budget_kg'
    load_n = (mass_kg + (platform_kg or 0.0)) * G_N * STATIC
    f = lift_forces(load_n, slave, master)
    if not f.get('ok'):
        return dict(ok=f.get('ok'), why=f['why'])
    ratio = master['area_mm2'] / slave['area_mm2']
    master_stroke = stroke_mm / ratio
    t_in = P.screw_input_torque(f['breakout']['master_force_n'], sc)
    if t_in is None:
        return dict(ok=None, why='lead screw efficiency unknown: %s' % sc.get('why'))
    rows, refused = [], []
    for r in unit['rows']:
        if not r['ok']:
            continue
        vm = r['out_rpm'] / 60.0 * sc['lead_mm']
        vs = vm * ratio
        if min(vm, vs) <= FT_MIN_MM_S:
            refused.append(dict(rpm=r['rpm'], why='%.2f mm/s is not over 1 ft/min: outside the friction data' % min(vm, vs)))
            continue
        if r['out_torque_nm'] < t_in:
            continue
        t = stroke_mm / vs
        rows.append(dict(rpm=r['rpm'], slave_mm_s=vs, master_mm_s=vm, time_s=t,
                         energy_j=None if r['input_power_w'] is None else r['input_power_w'] * t,
                         torque_margin=r['out_torque_nm'] / t_in - 1.0))
    hold = dict(self_locking=sc.get('self_locking'),
                leak='no cited O-ring leakage rate: how long the load holds with power off is unknown',
                note='the self-locking master screw holds the pressure; it does not stop leakage')
    ret = dict(ok=None, why='platform mass unknown')
    if platform_kg is not None and slave.get('breakout_ratio') is None:
        ret = dict(ok=None, why='break-out ratio not stated for %s Shore A' % slave['hardness'])
    elif platform_kg is not None:
        f0 = seal_friction(slave, 0.0) * slave['breakout_ratio']
        w = platform_kg * G_N
        ret = dict(ok=w > f0, platform_weight_n=w, slave_breakout_at_zero_n=f0,
                   why='' if w > f0 else 'the empty platform cannot break the slave seal out: needs a return spring')
    base = dict(load_n=load_n, factor=STATIC, platform=platform, forces=f, area_ratio=ratio,
                master_stroke_mm=master_stroke, fluid_volume_mm3=slave['area_mm2'] * stroke_mm,
                master_input_torque_nm=t_in, holding=hold, gravity_return=ret, refused_speeds=refused,
                conditions=CONDITIONS, source=PARKER)
    if not rows:
        return dict(base, ok=False, why='no drive-unit speed gives %.4f N m inside the friction data' % t_in)
    key = lambda r: (r['energy_j'] if r['energy_j'] is not None else math.inf, -r['slave_mm_s'])
    ok = True if platform_kg is not None else None
    return dict(base, ok=ok, chosen=min(rows, key=key), rows=rows,
                why='' if ok else platform['why'])


def platform_budget_kg(mass_kg, slave, master, sc, unit, stroke_mm, hi_kg=1e4):
    """The heaviest platform the lift can still raise with mass_kg on it (bisection on feasibility)."""
    def can(pk):
        r = lift(mass_kg, pk, slave, master, sc, unit, stroke_mm)
        return bool(r.get('rows'))
    if not can(0.0):
        return None
    lo, hi = 0.0, hi_kg
    if can(hi):
        return hi
    for _ in range(60):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if can(mid) else (lo, mid)
    return lo


def lift_series(mass_kg, platform_kg, sizes, sc, unit, stroke_mm, hardness=70):
    """Every slave x master size pair -> the lift result, feasible ones first by energy."""
    out = []
    for a in sizes:
        for b in sizes:
            r = lift(mass_kg, platform_kg, seal(a, hardness), seal(b, hardness), sc, unit, stroke_mm)
            out.append(dict(slave=a, master=b, result=r))
    key = lambda x: (0 if x['result'].get('rows') else 1,
                     (x['result'].get('chosen') or {}).get('energy_j') or math.inf)
    return sorted(out, key=key)


def payload_capacity_n(platform_kg, slave, master, sc, unit, stroke_mm, hi_kg=1e4):
    """The largest force the lift can deliver to a payload on its platform, at the static-test level (the heaviest
    payload it raises x g x 1.25). Unknown platform -> None. -> dict(ok, capacity_n, payload_kg)."""
    if platform_kg is None:
        return dict(ok=None, capacity_n=None, why='platform mass unknown')

    def can(m):
        return bool(lift(m, platform_kg, slave, master, sc, unit, stroke_mm).get('rows'))
    if not can(0.0):
        return dict(ok=False, capacity_n=0.0, why='cannot raise its own platform')
    lo, hi = 0.0, hi_kg
    if can(hi):
        lo = hi
    else:
        for _ in range(60):
            mid = (lo + hi) / 2.0
            lo, hi = (mid, hi) if can(mid) else (lo, mid)
    return dict(ok=True, payload_kg=lo, capacity_n=lo * G_N * STATIC,
                basis='heaviest payload the lift raises with this platform, x g x %g' % STATIC)


def force_tolerance_n(load_n, slave, master):
    """The lift run FORCE-controlled (its drive torque-limited): standing still, the seals can each carry anything up
    to their break-out friction, so the platform force is uncertain by the slave's break-out plus the master's
    break-out scaled by the area ratio. A LOWER BOUND: the drive's torque-control error has no source."""
    f = lift_forces(load_n, slave, master)
    if not f.get('ok'):
        return dict(ok=f.get('ok'), tol_n=None, why=f['why'])
    b = f['breakout']
    tol = b['slave_seal_n'] + b['master_seal_n'] * slave['area_mm2'] / master['area_mm2']
    return dict(ok=True, tol_n=tol, kind='lower bound',
                why='seal break-out band only; the drive\'s torque-control error is unknown')
