"""
@module robot_mounts.custom.open_driver

OUR OWN ELECTRIC SCREWDRIVER, one core in two forms (Dustin 2027-01-01): first hand-held, driven by a trigger pull, its planetary gears switched BY HAND; then a robotic form whose gears are switched by SOLENOIDS, one on each side of each
switched gear, one to go up, one to go down. Both forms share designs and parts. Only our own open motors. First the datapoint: our motor mounted straight in the hand-held tool, expected to be unwieldy.

THE CORE (both forms): motor, three planetary stages, clutch, spindle. The first stage always reduces. In each of the other two the RING slides along the axis between two places: forward its outside teeth sit in the case, it stands still and the
stage reduces; back its inside teeth also hold the planet carrier, and the stage turns as one piece, 1 : 1. A spring ball holds it in either place, so nothing needs power to stay. Two rings, two places each: four gears, three where the two stages are alike.
THE SHIFT WINDOW (the one place where the forms differ): a fork in a groove round the ring comes out through a slot in the case as one pin. Hand-held: a thumb slide on the pin. Robotic: a frame with a solenoid before and one behind the pin. Same slot,
same screws, same fork. The two rings stand 19.5 mm apart, less than two solenoids need side by side (solenoids_fit), so the robotic form turns its second window to the other side of the case: the case has windows on both sides.
  Sources, both expired: US 4,791,833 (filed from 1984: sliding ring gear, locked to the case or to the planet carrier, moved by a half-round lever in its groove); US 6,431,289 (2001: two such rings, three speeds or more). Clutch: US 4,721,169 (1986: a
  sprung gear that gives way at a set torque). US 5,897,454 (1996: shifts by itself as torque rises) is a later variant.

  gears(stages, motor)          the four gears: ratio, efficiency, bit speed, torque running and from a standstill, mass, sizes (mech_gearbox's own checks)
  screw(gearset, motor, ...)    running a screw in with one gear and tightening with another: seconds, which gears, or why not
  handheld(...)                 weight, where it balances, what the hand holds against
  solenoid(...)                 ampere-turns of a plain plunger for a pull at a gap

motor: dict(name, d_mm, long_mm, kg, run_nm (without end, at run_rpm), run_rpm, hold_nm (at its worst angle, standing), basis);
  cased: weight, length and width hold its case; burst: hold_nm is for seconds only (BURST), not without end.
NOT here: the energy in the turning rotor, which pushes the tightening past what the motor gives, heat in the hand, noise, the clutch's own design, electrics, strength of the sliding teeth.
mm, kg, N m, N; pure.
"""
import itertools
import math

from assembly_orchestrator.custom import ao_arm_layouts as AL

G = 9.80665
#: econ's simulated figures, 2027-01-01 (srx6-srm-axial-torque-s1, wire AWG 24, 36 V, winding 100 C in a room of 40 C). Nothing built. run_nm of 0.8 from its 22 W at 5400 a minute
MOTORS = {'0.7': dict(name='our axial reluctance motor, scale 0.7', d_mm=71.5, long_mm=29.0, kg=0.40, run_nm=0.0201, run_rpm=5400.0, hold_nm=0.0118, basis='econ, simulated'),
          '0.8': dict(name='our axial reluctance motor, scale 0.8', d_mm=80.0, long_mm=33.0, kg=0.61, run_nm=22.0 / (5400 * 2 * math.pi / 60), run_rpm=5400.0, hold_nm=0.0244, basis='econ, simulated')}
#: several of the 0.7 on one shaft, their rotors set apart evenly over one stroke of 30 degrees, as econ simulated them the same day: what is SURE at the worst angle; block weight and length its estimates. run_nm = count x one motor's
for _n, _hold, _kg, _long in ((3, 0.0533, 2.0, 126.0), (4, 0.0711, 2.6, 160.0), (6, 0.1140, 3.7, 226.0)):
    MOTORS['%d x 0.7' % _n] = dict(MOTORS['0.7'], name='%d of our axial reluctance motors, scale 0.7, rotors spread' % _n, kg=_kg, long_mm=_long, run_nm=_n * 0.0201, hold_nm=_hold, basis='econ, simulated; block estimated')

#: the block as econ has DRAWN it (motors/custom/gang_block.py, 2027-01-01): weight and length with its own case, 75 across. burst_nm: what is sure at a standstill at the worst angle with BURST['amps'], the current the motor was simulated up to;
#: two phases at once where both pull the right way, disc exact, econ's lower reading less 5 percent for the shared steel (open_driver_control.both_table; with one phase at a time two motors give 0.073). Four: two like pairs 15 degrees apart. most_nm: the peak over a turn, which loads the teeth.
#: drive_nm: turning, at 3 A from 36 V, up to 5400 a minute (econ: two give 0.088 to 0.092), for the seconds of a screw
for _n, _burst, _most, _kg, _long in ((2, 0.092, 0.1094, 1.44, 82.0), (4, 0.184, 0.2188, 2.67, 148.0)):
    MOTORS['block %d' % _n] = dict(MOTORS['0.7'], name='block of %d of our axial reluctance motors, scale 0.7, rotors spread' % _n, kg=_kg, long_mm=_long, d_mm=75.0, cased=True, run_nm=_n * 0.0201, hold_nm=_burst, most_nm=_most, drive_nm=_n * 0.044, burst=True, basis='econ, simulated and drawn')
#: one motor at a standstill, all heat in one phase: N m at that current, and seconds until the winding is at 100 C, by the temperature it starts from
BURST = dict(amps=3.0, one_nm=0.0291, seconds={40.0: 289.0, 60.0: 151.0, 80.0: 37.0})
#: CORRECTED by econ the same day: run_nm and hold_nm above are for a motor ALONE in still air, both faces free; side by side they get rid of less heat, so in a block they hold for the time of a screw, not without end.
#: endless_nm: sure at a standstill without end in the lowest gear (96 : 1) at the bit, all motors with the same current; share: of one motor's endless current's torque (outer, inner); loss_w: what the warmest motor of the block may lose without end (of four, an inner one; the outer ones 5.2). BURST_W: what one loses at 3 A standing
ENDLESS = {2: dict(endless_nm=2.3, share=(0.77, None), loss_w=5.2), 4: dict(endless_nm=3.3, share=(0.77, 0.51), loss_w=3.4)}
BURST_W = 16.6
PHASES_ON = 1.5                                                     # two phases for half the time, one for the other half


def every_s(seconds, motors):
    """how often a screw of so many seconds may come, for ever, with BURST['amps'] in each phase that is on, all the time (more than it takes). None for a count econ gave no loss of: unknown"""
    w = ENDLESS.get(motors, {}).get('loss_w')
    return None if w is None else seconds * BURST_W * PHASES_ON / w


#: the sliding ring as econ settled it (its slide_ring.py): it lets go of the case BEFORE it meets the carrier, or the tool stops dead. stroke; deep in the case; on the carrier; holding nothing between; ring long; a switched stage takes so much of the axis
RING = dict(stroke_mm=6.0, case_mm=2.5, carrier_mm=3.0, free_mm=0.5, long_mm=13.5, stage_mm=19.5)
ROTOR_KGM2 = 2.5e-5                                                  # one 0.7 rotor, econ


def seat_rpm(name, rotors, angle_deg):
    """the fastest the MOTOR may turn, in any gear, when the screw's head comes down: what the rotors hold, 1/2 J w^2, must not be more than what tightening takes, half the torque times the angle from loose to tight (angle_deg: ASSUMED, 45 by econ).
    The motor must then no longer push; the gears' own small share is left out"""
    return math.sqrt(AL.TIGHTEN_NM[name] * math.radians(angle_deg) / (rotors * ROTOR_KGM2)) * 60.0 / (2 * math.pi)


def solenoids_fit(between_pins_mm, solenoid_mm, pin_mm, stroke_mm):
    """do the solenoids of two neighbouring rings, one before and one behind each pin, go side by side on one side of the case? Each pin needs half its travel and its own half width free both ways -> (fits, mm asked between the pins)"""
    need = 2.0 * solenoid_mm + stroke_mm + pin_mm
    return between_pins_mm >= need, need


def stage(sun, planet, ring, module, face, shift, addendum, planets=3):
    return dict(kind='planetary', configuration='ring-fixed', module_mm=module, face_width_mm=face, sun_teeth=sun, planet_teeth=planet, ring_teeth=ring, planets=planets, sun_shift=shift, planet_shift=-shift, ring_shift=shift,
                tooth_generator='mgt-involute-clear', ring_addendum_coeff=addendum)


#: 6 : 1 always, then twice the SAME switched stage of 4 : 1, so that ring, fork, planets and slide are one design made twice; the two single rings give the same gear, so there are three speeds.
#: econ's row gbx-driver-switched-96 (2027-01-01): no tooth undercut, all three rings about 49 across, so one bore takes them
STAGES = (stage(18, 36, 90, 0.5, 4.0, 0.0, 0.85),) + 2 * (stage(18, 18, 54, 0.8, 7.0, 0.0, 0.85),)
#: FOR M8 AND 8 TO 10 mm WOOD SCREWS (Dustin 2027-01-01): a third switched stage of 4 : 1, same teeth, four planets, 14 wide, so that suns and planets are those of the stages before, two side by side; only ring and carrier are new (econ's sizing, no row yet).
#: Even load on four planets needs a sun that finds its own middle
STAGES_M8 = STAGES + (stage(18, 18, 54, 0.8, 14.0, 0.0, 0.85, 4),)
#: how much of the axis each switched stage takes, sliding ring included
#: M8: as econ drew it (2027-01-01): 20 from stage to stage, the last carrier ends 73.5 and the third ring forward 76.0 from the front cap's face; half a mm more kept
LONG_MM, LONG_M8_MM = (19.5, 19.5), (20.0, 20.0, 27.5)
#: the steel of all four stages drawn with pins, carriers, rings weighs 0.59 kg (econ), the gear tool's estimate 0.387: every estimate here is raised by that share
DRAWN_KG = 0.59 / 0.387
#: a bit for the 6 mm hexagon of an M8 cap screw on a 1/4 inch shank: most torque, N m (Atlas Copco's product page, seen only through search)
BIT_6MM_NM = 43.0
#: WOOD SCREWS, drive-in torque NOT known: at most what one approval (ETA-11/0024, seen only through search) allows, torsional strength 22 and 40 N m over 1.5
WOOD_MOST_NM = {8: 22.0 / 1.5, 10: 40.0 / 1.5}
#: for one motor alone: more reduction, two different rings, four speeds
STAGES_ONE = (stage(12, 24, 60, 0.5, 4.0, 0.3, 0.77), stage(18, 18, 54, 0.5, 4.0, 0.0, 0.85), stage(10, 38, 86, 0.6, 6.0, 0.42, 0.81))


def gears(stages, motor, least_margin):
    """least_margin: what the weakest tooth must have against bending fatigue with the motor at its running torque. A locked stage turns as one piece: no loss is counted for it, its weight stays"""
    from mech_gearbox.custom import gearbox as GB
    w = motor['run_rpm'] * 2 * math.pi / 60.0
    full, why = GB.answer(None, list(stages), motor['run_nm'], w)
    if why:
        raise ValueError('open_driver: %s' % why)
    out = []
    for down in itertools.product((False, True), repeat=len(stages) - 1):
        a, why = GB.answer(None, [stages[0]] + [s for s, k in zip(stages[1:], down) if k], motor['run_nm'], w)
        if why:
            raise ValueError('open_driver: %s' % why)
        n, e, m = a['ratio'], a['check']['efficiency'], a['check']['min_bending_margin']
        out.append(dict(rings=tuple('reduces' if k else 'locked' for k in down), ratio=n, efficiency=e, rpm=motor['run_rpm'] / n, run_nm=motor['run_nm'] * n * e, drive_nm=motor.get('drive_nm', motor['run_nm']) * n * e, hold_nm=motor['hold_nm'] * n * e, margin=m, ok=m >= least_margin))
    out.sort(key=lambda g: g['ratio'])
    return dict(gears=out, kg=full['masses']['total_kg'] * DRAWN_KG, d_mm=full['dims']['outer_d_mm'], long_mm=full['dims']['length_mm'])


def wood_s_per_turn(gearset, nm):
    """seconds a turn of a wood screw that asks nm all the way, in the fastest gear that gives it turning; None: no gear does"""
    can = [g['rpm'] for g in gearset['gears'] if g['drive_nm'] >= nm]
    return 60.0 / max(can) if can else None


def burst_margin(gear, motor):
    """the weakest tooth's margin in this gear at the motor's PEAK torque instead of run_nm: bending goes with the torque"""
    return gear['margin'] * motor['run_nm'] / motor.get('most_nm', motor['hold_nm'])


def screw(gearset, name, long_mm, turn_share, shift_s, seat):
    """Run in with the fastest gear that gives turn_share of the tightening torque; the last turn slowly, so that the head comes down with the motor at `seat` a minute (seat_rpm); change; tighten half a turn at no more than that, with the fastest gear
    that gives all the torque AT A STANDSTILL at the rotor's worst angle, for a screw is tight as it stops. turn_share, shift_s (one change of gear): ASSUMED by the caller. one_gear_s: the same screw in the tightening gear alone"""
    nm, by = AL.TIGHTEN_NM[name], sorted(gearset['gears'], key=lambda g: -g['rpm'])
    fast = next((g for g in by if g['ok'] and g['drive_nm'] >= nm * turn_share), None)
    slow = next((g for g in by if g['ok'] and g['hold_nm'] >= nm), None)
    if slow is None:
        return dict(ok=False, why='%s asks %g N m, the lowest gear is sure of %.2f' % (name, nm, max(g['hold_nm'] for g in by)))
    turns = long_mm / AL.PITCH_MM[name]
    slowly = lambda g: min(g['rpm'], seat / g['ratio'])
    run = lambda g: (turns - 1.0) / g['rpm'] * 60.0 + 60.0 / slowly(g)
    return dict(ok=True, run_in=fast['ratio'], tighten=slow['ratio'], seconds=run(fast) + (shift_s if fast is not slow else 0.0) + 30.0 / slowly(slow), one_gear_s=run(slow) + 30.0 / slowly(slow), tighten_rpm=slowly(slow))


def handheld(motor, gearset, extras, shell_mm, shell_rho, air_mm, shift_mm, grip):
    """motor at the back, gears before it, on one axis; a pistol grip below.
      extras    [(name, kg, long_mm along the axis or None (sits in the grip))] before the gears, in order. ASSUMED by the caller
      shell_mm, shell_rho    wall and density (kg/mm3) of the case round motor and gears; air_mm between motor and case; shift_mm: how much longer the gears are for the two rings' travel
      grip      dict(kg, high_mm, down_mm (from the case's underside to the middle of the hand))
    -> dict(kg, long_mm, d_mm, balance_mm (from the back end), grip_at_mm (under the balance point, if there is room), tip_mm (from the grip to the bit's end), turned_nm (what the wrist holds when the tool points straight down), arm_mm (bit's axis to
    the hand's middle), hand_n (per N m at the bit), parts)"""
    cased = motor.get('cased', False)
    D, x, parts = motor['d_mm'] + (0.0 if cased else 2 * air_mm + 2 * shell_mm), 0.0, []
    tube = lambda d, L, ends: math.pi * (d - shell_mm) * L * shell_mm * shell_rho + ends * math.pi * d * d / 4.0 * shell_mm * shell_rho
    L = motor['long_mm'] + (0.0 if cased else 2 * air_mm + 2 * shell_mm)
    parts += [('motor', motor['kg'], x + L / 2.0)] + ([] if cased else [('motor case', tube(D, L, 2), x + L / 2.0)])
    x += L
    L = gearset['long_mm'] + shift_mm
    d = gearset['d_mm'] + 2 * shell_mm
    parts += [('gears', gearset['kg'], x + L / 2.0), ('gear case', tube(d, L, 1), x + L / 2.0)]
    x += L
    low = []
    for name, kg, long in extras:
        if long is None:
            low.append((name, kg))
            continue
        parts.append((name, kg, x + long / 2.0))
        x += long
    top = sum(p[1] for p in parts)
    bal = sum(p[1] * p[2] for p in parts) / top
    below = grip['kg'] + sum(k for _, k in low)
    arm = D / 2.0 + grip['down_mm']
    return dict(kg=top + below, long_mm=x, d_mm=D, balance_mm=bal, tip_mm=x - bal, arm_mm=arm, turned_nm=top * G * arm / 1000.0, hand_n=1000.0 / arm, parts=[(n, round(k, 3)) for n, k, _ in parts] + [(n, round(k, 3)) for n, k in low] + [('grip', grip['kg'])])


def solenoid(pull_n, gap_mm, pole_mm):
    """ampere-turns for a flat-faced plunger pole_mm across to pull with pull_n over gap_mm of air: F = mu0 (NI)^2 A / (2 g^2). Ideal: iron and leakage left out, so more is needed"""
    return gap_mm / 1000.0 * math.sqrt(2.0 * pull_n / (4e-7 * math.pi * math.pi * (pole_mm / 2000.0) ** 2))
