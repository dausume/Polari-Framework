"""
@module shelving.custom.motor_brake

A BRAKE THAT SPRINGS SHUT WHEN THE POWER GOES, for the motor shaft of a hoist's drive unit: the fence on the motor's side (heavy_lift.held; the other one sits by the load).

From the unit's rear plate backwards: a steel pot with a ring coil in it, screwed to the plate; a steel armature that cannot turn but slides on pins; a friction disc that turns with the shaft's flat and slides on it; a
cover plate. Springs in the pot push the armature onto the disc and the disc onto the cover: two rubbing faces. Current pulls the armature back against the pot, and the disc runs free. A cut wire, a dead coil or no power
all mean: shut.

  build(order, knobs)   of the brakes that fit, the one that takes the least power -> dict(fits, why_not, best, not_checked)
      order dict(torque_nm (to hold on the shaft, factors in it), mu_low (friction of the faces on their WORST day), mu_basis, gap_mm (the armature's way when new), wear_mm (how much more it grows before the disc is
      changed), across_mm, deep_mm, shaft_mm, supply_v, plate_mm (across the plate it is bolted to), mu_high (friction on their GRIPPIEST day), ratio (of the gears behind it))
  FOUR M4 hold it, in ears outside the pot, right through pot and cover: inside the rim they would cut it and stand in the disc's way. The armature has ears too and slides on their sleeves, which keeps it from turning.
  It is shut at standstill as a rule, on the move only by a power cut. It then stops the rotors, which sit on its own shaft and hold nearly all the inertia; the teeth behind them only stop what hangs there: teeth(). So
  holds_most_nm (at mu_high), and that times the ratio, is the most it can hold, NOT what the teeth bear (econ 2026-12-31).
  The springs are sized for mu_low, the coil for the springs pressed flat at the worn gap with a margin, hot copper, all of the pull lost in the two air gaps between pot and armature (iron taken as perfect up to
  its limit KNOBS['iron_t'], which is therefore set low).

Formulas: disc brake on two faces T = 2 mu N r; a magnet's pull B2 A / 2 mu0 on each pole ring, the same flux through both; ampere-turns = gap x (B1 + B2) / mu0; ring coil of copper. SI inside, mm, N, N m, W
outside. Pure. Nothing built.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

MU0 = 4e-7 * math.pi
#: CHOSEN, not measured: iron_t: flux density allowed in mild steel, T, well under where it saturates; pull: the coil pulls so many times the springs; fill: copper in the coil's window, wound by hand; hot: copper's
#: resistance at some 100 C against 20 C (0.39 % a degree); clear: air each side of coil and disc; spring_rise: how much harder the springs press with the armature drawn back than with it shut; steps in mm
KNOBS = dict(iron_t=1.0, pull=1.5, fill=0.4, hot=1.3, rho=1.72e-8, clear=0.5, spring_rise=1.2, disc=3.0, cover=3.0, armature=(3.0, 4.0), back=(3.0, 4.0), coil=(4.0, 5.0, 6.0, 7.0, 8.0, 10.0), pole=(3.0, 4.0, 5.0, 6.0, 8.0),
             rim=(2.0, 3.0, 4.0, 5.0), steel_kg_m3=7850.0, copper_kg_m3=8960.0, most_a_mm2=5.0, hub=3.0, hole=4.5, wall=2.0)
NOT_CHECKED = ('friction as really found on these faces: measure it, dry and greased', 'how warm the coil gets in its place: the power is told', 'how fast it shuts, and the load falling until then', 'wear, and stops from full '
               'speed: this is a brake for holding', 'stray field and dust at the sensing behind it', 'the knock of backlash or a slack rope when it shuts on the move', 'the iron\'s own share of ampere-turns, the springs\' and pins\' drawing', 'whether the pot is turned or milled: a flat ring groove')


def judge(o, k, back, coil, arm, pole, rim):
    """pot of outer radius across / 2: inner pole ring `pole` wide round the shaft's clearance, coil, outer rim"""
    m, r_out = 1e-3, o['across_mm'] / 2.0
    r0 = o['shaft_mm'] / 2.0 + k['hub'] + k['clear']                       # the hub of the disc and the shaft pass through
    r1, r2 = r0 + pole, r_out - rim
    window = r2 - r1 - 2 * k['clear']
    if window <= 2.0:
        return None
    deep = back + coil + k['clear'] + arm + o['gap_mm'] + k['disc'] + k['cover']
    r_eff = 2.0 / 3.0 * (r_out ** 3 - r1 ** 3) / (r_out ** 2 - r1 ** 2) * m       # evenly pressed ring from the pole to the rim
    shut = o['torque_nm'] / (2.0 * o['mu_low'] * r_eff)                    # what the springs must press with, still at the worn gap
    drawn = shut * k['spring_rise']
    a1, a2 = math.pi * (r1 ** 2 - r0 ** 2) * m * m, math.pi * (r_out ** 2 - r2 ** 2) * m * m
    flux = math.sqrt(2.0 * MU0 * k['pull'] * drawn / (1.0 / a1 + 1.0 / a2))
    b1, b2 = flux / a1, flux / a2
    b_back = flux / (2.0 * math.pi * r1 * m * min(back, arm) * m)          # where the flux turns outward, at the inner pole's edge
    turns_a = (o['gap_mm'] + o['wear_mm']) * m * (b1 + b2) / MU0
    copper = window * coil * k['fill']                                     # mm2
    j = turns_a / copper
    length = 2.0 * math.pi * (r1 + k['clear'] + window / 2.0) * m
    watt = k['rho'] * k['hot'] * (j * 1e6) ** 2 * copper * 1e-6 * length
    amp = watt / o['supply_v']
    turns = turns_a / amp
    kg = (math.pi * (r_out ** 2 - r0 ** 2) * (back + arm) + (a1 + a2) * 1e6 * (coil + k['clear'])) * 1e-9 * k['steel_kg_m3'] + copper * length * 1e-6 * k['copper_kg_m3']
    why = [w for w, bad in (('%.1f mm deep, %.1f there' % (deep, o['deep_mm']), deep > o['deep_mm'] + 1e-9), ('the iron carries %.2f T, %.2f allowed' % (max(b1, b2, b_back), k['iron_t']), max(b1, b2, b_back) > k['iron_t']),
                            ('the coil carries %.1f A/mm2, %.1f allowed' % (j, k['most_a_mm2']), j > k['most_a_mm2'])) if bad]
    return dict(deep_mm=deep, across_mm=o['across_mm'], back_mm=back, coil_mm=coil, armature_mm=arm, pole_mm=pole, rim_mm=rim, coil_ring_mm=(r1 + k['clear'], r2 - k['clear']), r_eff_mm=r_eff * 1e3, springs_n=shut,
                springs_drawn_n=drawn, pull_n=k['pull'] * drawn, iron_t=max(b1, b2, b_back), ampere_turns=turns_a, a_mm2=j, watt_hot=watt, amp_hot=amp, turns=turns, wire_mm=math.sqrt(4.0 * copper / turns / math.pi), kg=kg, why=why)


def holds(best, mu):
    """N m that brake holds at a friction of mu"""
    return 2.0 * mu * best['springs_n'] * best['r_eff_mm'] * 1e-3


def teeth(brake_output_nm, rotor_kgm2, behind_kgm2, hung_nm):
    """N m the gears bear when it shuts on the move: what hangs, and what it takes to stop the inertia behind them. All seen at the output, shafts rigid, no slack"""
    return hung_nm + behind_kgm2 * (brake_output_nm - hung_nm) / (rotor_kgm2 + behind_kgm2)


def build(order, k=KNOBS):
    o, need = order, {'plate_mm', 'mu_high', 'ratio', 'torque_nm', 'mu_low', 'mu_basis', 'gap_mm', 'wear_mm', 'across_mm', 'deep_mm', 'shaft_mm', 'supply_v'}
    if set(o) != need or min(o[x] for x in need - {'mu_basis', 'wear_mm'}) <= 0 or o['wear_mm'] < 0 or not o['mu_low'] <= o['mu_high'] < 1.5 or not o['mu_basis']:
        raise ValueError('motor_brake: an order states %s, each above 0 (wear_mm 0 or more), and where the friction is from' % ', '.join(sorted(need)))
    rows = [r for r in (judge(o, k, b, c, a, p, m) for b in k['back'] for c in k['coil'] for a in k['armature'] for p in k['pole'] for m in k['rim']) if r]
    good = sorted((r for r in rows if not r['why']), key=lambda r: (r['watt_hot'], r['kg']))
    circle = o['across_mm'] + 2.0 * k['clear'] + k['hole']
    if circle + k['hole'] + 2.0 * k['wall'] > o['plate_mm'] + 1e-9:
        return dict(fits=False, why_not='its bolts stand on %.1f mm, the plate is %.0f across' % (circle, o['plate_mm']), best=None, tried=len(rows), good=0, not_checked=list(NOT_CHECKED))
    for r in good:
        snap = holds(r, o['mu_high'])
        r.update(bolts=4, bolt='M4', bolt_circle_mm=circle, ears_across_mm=circle + k['hole'] + 2.0 * k['wall'], holds_most_nm=snap, holds_most_output_nm=snap * o['ratio'])
    near = min(rows, key=lambda r: (len(r['why']), r['deep_mm'])) if rows else None
    return dict(fits=bool(good), why_not='' if good else '; '.join(near['why']) if near else 'no room for a coil between shaft and rim', best=good[0] if good else None, tried=len(rows), good=len(good), not_checked=list(NOT_CHECKED))


@read_only
def brake_build(manager=None, order_json=''):
    """the analysis shelving-motor-brake: an order as build() takes it, as JSON"""
    try:
        return dict(build(json.loads(order_json) if isinstance(order_json, str) else order_json), ok=True)
    except (TypeError, KeyError, ValueError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
