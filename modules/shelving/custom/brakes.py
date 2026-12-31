"""
@module shelving.custom.brakes

SEVERAL KINDS OF BRAKES FOR ONE JOB (Dustin 2026-12-31: more kinds if possible, a disc with pads as on cars and bikes, magnetic ones, towards winning power back; from open designs and expired patents where there are).

  compare(order)  each kind asked for, for the same shaft -> rows with: stops (does it bring the shaft to rest), stop_s, holds_off (does it hold there with the power off), heat, what it needs, why not
      order dict(job dict(inertia_kgm2, speed_rad_s, hang_nm (what goes on pulling the shaft round, a hung load), least_stop_s (so quickly at most: None = any), hold_nm (to hold at rest, factors in it)),
                 kinds {name: its own dict, see below})

  'spring'  motor_brake: springs shut it, a magnet opens it. Its dict is that builder's order; built for holding
  'pads'    a disc squeezed by two pads. A lever turns a head whose three ball ramps press it forward (US 5529150, Hayes, "Parking brake", filed 1995-05-16, EXPIRED 2015-05-16): "A 500 lb. input on a 4 inch hole center
            provides about 9000 lb. clamping force": so the clamp is the lever's torque over 5.6 mm, losses in it (LEAD_MM). By springs on the lever it is shut without power, and something pulls it open; by a pull alone it
            is not. dict(disc_mm, thick_mm, metal, r_mm (middle of the pads), pad_mm2, mu_low, mu_high, mu_basis, lever_mm, pull_n, sprung (True: springs pull the lever shut), pad_mpa_most, warm_k_most)
  'eddy'    magnets over a turning disc of copper or aluminium: no touch, no wear, NO HOLD AT REST, for its torque falls with the speed. A second ring of magnets, shifted by one pole, puts it out with little force, and
            back on (US 3488535, Baermann, filed 1968-09-05, EXPIRED 1987-01-06). dict(metal, thick_mm, magnet_mm2 (all poles), gap_t (flux density in the gap), r_mm, edge (share of the ideal torque, for the currents must
            turn back outside the poles: 0 to 1), edge_basis, disc_mm, warm_k_most)
  'regen'   the motor itself as a generator: a switched reluctance motor brakes when its phases are fed after the poles have lined up, and its usual half bridges pass the energy back to the supply. Nothing is added but the
            timing and somewhere to put the energy. No hold with the power off, and little torque near standstill. dict(torque_nm (its braking torque at this shaft), least_rad_s, returns (share of the shaft's energy that
            reaches the store), returns_basis, store_f, store_v [now, most])

A hoist needs two fences that hold with the power off (heavy_lift.held): only 'spring' and a sprung 'pads' can be one. 'eddy' and 'regen' spare those from heat and wear. SI at the shaft; mm, T, K. Pure. Nothing built.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from shelving.custom import motor_brake as MB

LEAD_MM = 500.0 * 4.0 / 9000.0 * 25.4                              # US 5529150: 500 lb on 4 inch give 9000 lb
MU0 = 4e-7 * math.pi
#: kg/m3, J/kg K, S/m: usual book figures, not of our own sheets; steel's conductivity left out: it is magnetic, the eddy formula does not hold for it
METALS = {'steel': dict(rho=7850.0, c=490.0, s=None), 'aluminium-5052': dict(rho=2680.0, c=880.0, s=2.0e7), 'copper': dict(rho=8960.0, c=385.0, s=5.8e7)}
NEED = {'pads': {'disc_mm', 'thick_mm', 'metal', 'r_mm', 'pad_mm2', 'mu_low', 'mu_high', 'mu_basis', 'lever_mm', 'pull_n', 'sprung', 'pad_mpa_most', 'warm_k_most'},
        'eddy': {'metal', 'thick_mm', 'magnet_mm2', 'gap_t', 'r_mm', 'edge', 'edge_basis', 'disc_mm', 'warm_k_most'},
        'regen': {'torque_nm', 'least_rad_s', 'returns', 'returns_basis', 'store_f', 'store_v'}}
OPEN = ('US 6527089 (Avid, bicycle caliper, marked expired) and US 5473209 and 5712520 (magnet brakes for shafts, marked expired) were found but not read; no open-hardware caliper with drawings was found on 2026-12-31',)


def _disc_warm(d, joule):
    m = METALS[d['metal']]
    return joule / (math.pi / 4.0 * (d['disc_mm'] * 1e-3) ** 2 * d['thick_mm'] * 1e-3 * m['rho'] * m['c'])


def _stop(job, torque):
    """a steady torque against the inertia and what hangs -> (seconds or None, joule turned to heat, the hung load's own work in it)"""
    net = torque - job['hang_nm']
    if net <= 0:
        return None, None
    t = job['inertia_kgm2'] * job['speed_rad_s'] / net
    return t, torque * job['speed_rad_s'] * t / 2.0


def pads(job, d):
    clamp = d['pull_n'] * d['lever_mm'] / LEAD_MM
    low, high = (2.0 * mu * clamp * d['r_mm'] * 1e-3 for mu in (d['mu_low'], d['mu_high']))
    t, heat = _stop(job, low)
    press = clamp / d['pad_mm2']
    warm = _disc_warm(d, heat) if heat is not None else None
    why = [w for w, bad in (('holds %.2f N m on its worst day, %.2f asked' % (low, job['hold_nm']), low < job['hold_nm']), ('does not stop the hung load on its worst day', t is None),
                            ('the pads bear %.1f MPa, %.1f allowed' % (press, d['pad_mpa_most']), press > d['pad_mpa_most']), ('one stop warms the disc by %.0f K, %.0f allowed' % (warm or 0.0, d['warm_k_most']), (warm or 0.0) > d['warm_k_most'])) if bad]
    return dict(torque_low_nm=low, torque_high_nm=high, clamp_n=clamp, stops=t is not None, stop_s=t, heat_j=heat, warm_k=warm, holds_off=bool(d['sprung']) and low >= job['hold_nm'], back_j=0.0, why=why,
                needs='springs that pull the lever with %.0f N, and a magnet, cable or small drive that pulls it open against them' % d['pull_n'] if d['sprung'] else 'a pull of %.0f N on the lever for as long as it is to hold' % d['pull_n'])


def eddy(job, d):
    """torque = k x speed while the disc is slow against 2 / mu0 s t, where its own currents begin to push the field out"""
    m = METALS[d['metal']]
    if m['s'] is None:
        raise ValueError('brakes: an eddy brake turns a disc of copper or aluminium')
    t, r = d['thick_mm'] * 1e-3, d['r_mm'] * 1e-3
    k = d['edge'] * m['s'] * t * d['magnet_mm2'] * 1e-6 * d['gap_t'] ** 2 * r * r
    v, vc = job['speed_rad_s'] * r, 2.0 / (MU0 * m['s'] * t)
    creep = job['hang_nm'] / k                                      # a hung load sinks on at this speed: never at rest
    tau = job['inertia_kgm2'] / k
    slow = tau * math.log((job['speed_rad_s'] - creep) / (0.1 * job['speed_rad_s'])) if creep < 0.1 * job['speed_rad_s'] else None      # to a tenth of its speed
    heat = job['inertia_kgm2'] * job['speed_rad_s'] ** 2 / 2.0
    warm = _disc_warm(d, heat)
    why = [w for w, bad in (('at %.1f m/s it is too fast for this reckoning, which ends at %.1f' % (v, 0.3 * vc), v > 0.3 * vc), ('does not slow the hung load: it would sink on at %.2f rad/s' % creep, creep >= job['speed_rad_s']),
                            ('one stop warms the disc by %.0f K, %.0f allowed' % (warm, d['warm_k_most']), warm > d['warm_k_most'])) if bad]
    return dict(torque_low_nm=k * job['speed_rad_s'], torque_high_nm=k * job['speed_rad_s'], nm_per_rad_s=k, creeps_rad_s=creep, stops=False, stop_s=None, to_a_tenth_s=slow, heat_j=heat, warm_k=warm, holds_off=False, back_j=0.0, why=why,
                needs='nothing while it brakes; a small push to shift the second ring of magnets when it is to run free. Another brake to stop and hold')


def regen(job, d):
    end = d['least_rad_s']
    if end >= job['speed_rad_s']:
        return dict(stops=False, stop_s=None, holds_off=False, back_j=0.0, heat_j=None, why=['the shaft is never above the %.2f rad/s from which it generates' % end], needs='a faster shaft, or gears')
    net = d['torque_nm'] - job['hang_nm']
    if net <= 0:
        return dict(stops=False, stop_s=None, holds_off=False, back_j=0.0, heat_j=None, why=['brakes with %.2f N m, the hung load pulls with %.2f' % (d['torque_nm'], job['hang_nm'])], needs='more torque, or another brake')
    t = job['inertia_kgm2'] * (job['speed_rad_s'] - end) / net
    shaft = d['torque_nm'] * (job['speed_rad_s'] + end) / 2.0 * t
    back = d['returns'] * shaft
    v0, v1 = d['store_v']
    room = d['store_f'] * (v1 ** 2 - v0 ** 2) / 2.0
    return dict(torque_low_nm=d['torque_nm'], torque_high_nm=d['torque_nm'], stops=False, stop_s=None, to_least_s=t, heat_j=shaft - back, back_j=back, store_j=room, store_v=math.sqrt(v0 ** 2 + 2.0 * min(back, room) / d['store_f']), holds_off=False,
                why=['wins back %.0f J, the store takes %.0f: the rest must go into a resistor' % (back, room)] if back > room else [], needs='power for the motor\'s timing, a store, and another brake to stop and hold')


def on_drum(rope_n, drum_mm, d, rotor_kgm2, speed_rad_s, peak_nm):
    """a pad brake on the rope drum: the second fence of a hoist, on the load's side of the gears. rope_n: the most the rope bears; rotor_kgm2, speed_rad_s: the motor's inertia and speed seen here; peak_nm: what the
    gears are made for. If it bites while the motor still turns, the teeth must stop the rotors: so it has to come later than the brake on the motor. -> dict(ok, why, fence (for heavy_lift), late (must it wait),
    teeth_early_nm, pads)"""
    r = drum_mm * 1e-3
    hung = rope_n * r
    got = pads(dict(inertia_kgm2=rotor_kgm2, speed_rad_s=speed_rad_s, hang_nm=hung, least_stop_s=None, hold_nm=1.25 * hung), d)
    early = got['torque_high_nm'] - hung                            # nearly all of what is braked is the rotors, behind the teeth
    why = got['why'] + ([] if got['holds_off'] else ['it lets go without power: only springs make it a fence'])
    return dict(ok=not why, why=why, late=early > peak_nm, teeth_early_nm=early, pads=got, fence=dict(what='pad brake on the drum', side='load', rope_n=got['torque_low_nm'] / r) if not why else None)


def lowering(kg, high_mm, returns):
    """J won back when a load goes down by itself, turning its motor"""
    return kg * 9.80665 * high_mm * 1e-3 * returns


def compare(order):
    job, kinds = order.get('job') or {}, order.get('kinds') or {}
    if set(order) != {'job', 'kinds'} or set(job) != {'inertia_kgm2', 'speed_rad_s', 'hang_nm', 'least_stop_s', 'hold_nm'} or not kinds or set(kinds) - set(NEED) - {'spring'}:
        raise ValueError('brakes: an order states job (inertia_kgm2, speed_rad_s, hang_nm, least_stop_s, hold_nm) and kinds of spring, %s' % ', '.join(NEED))
    if min(job['inertia_kgm2'], job['speed_rad_s'], job['hold_nm']) <= 0 or job['hang_nm'] < 0 or job['hold_nm'] < job['hang_nm']:
        raise ValueError('brakes: something turns, and what holds it bears at least what hangs')
    out = {}
    for n, d in kinds.items():
        if n == 'spring':
            got = MB.build(d)
            b = got['best']
            if not b:
                out[n] = dict(stops=False, stop_s=None, holds_off=False, back_j=0.0, heat_j=None, why=[got['why_not']], needs='more room')
                continue
            low = MB.holds(b, d['mu_low'])
            t, heat = _stop(job, low)
            out[n] = dict(torque_low_nm=low, torque_high_nm=b['holds_most_nm'], stops=t is not None, stop_s=t, heat_j=heat, holds_off=low >= job['hold_nm'], back_j=0.0, why=[] if low >= job['hold_nm'] else ['holds %.2f N m, %.2f asked' % (low, job['hold_nm'])],
                          needs='%.1f W to stay open' % b['watt_hot'])
        else:
            if set(d) != NEED[n]:
                raise ValueError('brakes: %s states %s' % (n, ', '.join(sorted(NEED[n]))))
            if any(isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0 for v in d.values()) or any(k.endswith('_basis') and not v for k, v in d.items()) or ('metal' in d and d['metal'] not in METALS):
                raise ValueError('brakes: %s: nothing below 0, every basis stated, metals %s' % (n, ', '.join(METALS)))
            if not all(0 < d[k] <= 1 for k in ('edge', 'returns') if k in d) or ('mu_low' in d and not 0 < d['mu_low'] <= d['mu_high']):
                raise ValueError('brakes: %s: shares lie between 0 and 1, the lower friction below the higher' % n)
            out[n] = dict(pads=pads, eddy=eddy, regen=regen)[n](job, d)
        r = out[n]
        if job['least_stop_s'] is not None and r['stops'] and r['stop_s'] > job['least_stop_s']:
            r['why'].append('takes %.2f s to stop, %.2f allowed' % (r['stop_s'], job['least_stop_s']))
        r['ok'] = not r['why']
    hold = [n for n, r in out.items() if r['ok'] and r['holds_off']]
    return dict(kinds=out, hold_with_power_off=hold, spare_them=[n for n, r in out.items() if r['ok'] and n in ('eddy', 'regen')], fits=bool(hold), open_points=list(OPEN),
                not_checked=['friction, edge and returns as really found: samples first', 'how fast each comes on', 'many stops one after another: only one stop\'s warmth is told, none of it lost', 'the ball ramps\' and lever\'s own strength', 'the magnets\' '
                             'pull on the disc and its bearing', 'noise and shudder'])


@read_only
def brakes_compare(manager=None, order_json=''):
    """the analysis shelving-brakes: an order as compare() takes it, as JSON"""
    try:
        return dict(compare(json.loads(order_json) if isinstance(order_json, str) else order_json), ok=True)
    except (TypeError, KeyError, ValueError, AttributeError) as exc:
        return dict(ok=False, error='the order is not right: %s' % exc)
