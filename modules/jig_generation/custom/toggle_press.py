"""
@module jig_generation.custom.toggle_press

The toggle press (strategy jig:clinch-toggle-press): the clinch C-frame (clinch_cframe.frame_checks) with a toggle
between the upper arm and a guided ram that carries the round-clinch punch. A toggle multiplies the force near its
straight position, which a plain screw on a tommy bar cannot reach at clinching forces (jgn-clinch-1 finding: 25 kN
needs ~670 N at a 0.3 m bar). Own design; the mechanisms are expired patents:

  screw-toggle   US161751A (Butterworth, 1875, expired 1892): two toggles, each a pair of links between the frame and
                 the ram, their knees drawn together by one screw (a nut on one knee, a collared box on the other).
                 Each toggle carries F / 2; screw tension Ts = F tan(alpha), alpha the link angle from straight.
  lever-toggle   US3222913A (Otto, 1965, expired 1982), its hand stage only (the air stage is left out): a hand lever
                 fixed to a crank of radius r, a link of length l from the crank pin to the ram. Slider-crank:
                 dF/ds by virtual work, F = T cos(phi) / (r sin(theta + phi)), sin(phi) = r sin(theta) / l.

Both by virtual work (exact for rigid links), plus pin friction (friction-circle: mu x pin radius x pin load x the
pin's relative rotation) and, for the screw, the ISO 16047 torque with the collar term.

Stroke: the toggle reaches full force only near straight. Under load the frame opens by delta (and the links shorten),
so the toggle stops short of straight by that much. The clinch force over the punch stroke is not held (the joint row
gives the peak force only), so:
  passes       the hand force <= 200 N with the FULL force already at w + delta from straight (w = the punch work
               stroke; conservative: the real force rises towards the end);
  needs-check  only at delta (the end of the stroke) is it <= 200 N: depends on the force-stroke curve;
  fails        not even at delta.
Since the loaded toggle stops short of straight it never passes centre under load and releases by itself.

Checks: joint (row), stroke (above), links (net-section compression <= yield, Euler pinned K = 1 about the thin axis),
pins (double shear <= 0.577 yield), screw (VDI 2230 R8 while driving, screw-toggle only; self-locking reported),
frame + fatigue (clinch_cframe.frame_checks), retraction (the ram lifts >= w + loading clearance), fit (the
screw-toggle's open knees stay inside the throat).
Not covered (named): the ram guide (the lever-toggle puts a side force on it, stated), the clevis lugs that hold the
top pins to the frame, the hand lever's own bending, punch and die design, pin and thread wear over many cycles.
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.custom.clinch_cframe import _B, _g, _num, _worst, frame_checks, joint_check
from jig_generation.jig_generation_seed import TOGGLE_PRESS, TOGGLE_PRESS_VERSION
from jig_generation.objects.jig._shared import loads

HAND_FORCE_LIMIT_N = 200.0      # D-plw-12, as material_origami
VARIANTS = ('screw-toggle', 'lever-toggle')
PATENTS = {'screw-toggle': 'US161751A (Butterworth 1875; expired 1892)',
           'lever-toggle': 'US3222913A (Otto 1965; expired 1982), hand stage only'}


def _knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        if _g(r, 'name') == 'knobs:TOGGLE-PRESS@' + TOGGLE_PRESS_VERSION:
            k = loads(_g(r, 'knobs_json', '{}'), {})
            if k:
                return dict(TOGGLE_PRESS, **k), 'live JigKnobSet row'
    return dict(TOGGLE_PRESS), 'seed knob set'


# ---- kinematics (pure; mm, rad, N) ----------------------------------------------------------------------------------
def screw_toggle(F, l, alpha, mu_pin=0.0, r_pin=0.0):
    """double toggle (two toggles, F / 2 each): ram drop from straight s, screw tension Ts (rigid + pin friction).
    Friction: 3 pins per toggle rotate d(alpha), 2 d(alpha), d(alpha) under ~F / (2 cos alpha); by virtual work the
    extra tension is 2 mu r_pin F / (l cos alpha)."""
    s = 2.0 * l * (1.0 - math.cos(alpha))
    Ts = F * math.tan(alpha)
    Tf = 2.0 * mu_pin * r_pin * F / (l * math.cos(alpha)) if l > 0 else 0.0
    return dict(s_mm=s, Ts_ideal_N=Ts, Ts_friction_N=Tf, Ts_N=Ts + Tf)


def lever_toggle(F, r, l, theta, mu_pin=0.0, r_pin=0.0):
    """slider-crank: ram drop from straight s, crank torque T (N mm) for ram force F (rigid + pin friction).
    Friction: the crank pivot rotates d(theta), the crank pin d(theta) + d(phi), the ram pin d(phi), each under
    ~F / cos(phi)."""
    phi = math.asin(min(1.0, r * math.sin(theta) / l))
    s = (r + l) - (r * math.cos(theta) + l * math.cos(phi))
    dsdth = r * math.sin(theta + phi) / math.cos(phi)
    dphi = r * math.cos(theta) / (l * math.cos(phi))
    Tf = mu_pin * r_pin * (F / math.cos(phi)) * (1.0 + (1.0 + dphi) + dphi)
    return dict(s_mm=s, phi_rad=phi, T_ideal_Nmm=F * dsdth, T_friction_Nmm=Tf, T_Nmm=F * dsdth + Tf,
                side_force_N=F * math.tan(phi))


def _angle_for(fn, s_target, hi):
    """the angle (0..hi) whose ram drop from straight is s_target (s rises monotonically from 0); None if beyond."""
    if fn(hi) < s_target:
        return None
    lo = 0.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if fn(mid) < s_target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


@read_only
def toggle_press(manager=None, material_key='', temper='', stack_mm=None, throat_mm=None, joining_force_kN=None,
                 variant='', work_stroke_mm=None, frame_material='', lever_m=None):
    from mech.custom import fastening as fx
    from mech.custom.assembly_geometry import sha
    from mech.custom.assembly_jigs import _fuse, _rows
    from mech.custom.beam_strategy_study import Ledger, read_friction, read_material
    from mech.custom.fastener_classes import class_limit
    from mech_screw.custom.screw_checks import thread_geometry
    s, T = _num(stack_mm), _num(throat_mm)
    if not material_key or not s or s <= 0 or not T or T <= 0:
        return dict(ok=False, error='material_key, stack_mm and throat_mm are required (positive)')
    k, k_src = _knobs(manager)
    var = variant or k['variant']
    if var not in VARIANTS:
        return dict(ok=False, error='variant must be one of %s' % (VARIANTS,))
    assumed = [n for n, v in (('joining_force_kN', joining_force_kN), ('variant', variant),
                              ('work_stroke_mm', work_stroke_mm), ('frame_material', frame_material),
                              ('lever_m', lever_m)) if v in (None, '')]
    fmat = frame_material or k['frame_material']
    led = Ledger()
    checks = {}
    joint, Fk, err = joint_check(manager, material_key, temper, s, joining_force_kN)
    if err:
        return dict(ok=False, error=err)
    joint['force_assumed'] = 'joining_force_kN' in assumed
    checks['joint'] = joint
    F = Fk * 1000.0
    # the punch work stroke: the stack is an upper bound on the punch travel after contact (stated)
    w = _num(work_stroke_mm) or s
    lev = _num(lever_m) or (k['tommy_bar_m'] if var == 'screw-toggle' else k['hand_lever_m'])
    lmat, pmat = k['link_material'], k['pin_material']
    mu_pin = read_friction(manager, led, 'mu_pin', pmat, lmat, 'mu_kinetic') if manager else \
        led.gap('mu_pin', 'no manager: no friction rows')
    E_l = read_material(manager, led, 'link', lmat, 'youngsModulus') if manager else led.gap('link.E', 'no manager')
    fy_l = read_material(manager, led, 'link', lmat, 'yieldStrength') if manager else led.gap('link.fy', 'no manager')
    fy_p = read_material(manager, led, 'pin', pmat, 'yieldStrength') if manager else led.gap('pin.fy', 'no manager')
    r_pin = k['pin_dia_mm'] / 2.0
    # heights and the gap at straight
    z0 = k['die_h_mm'] - k['die_seat_depth_mm']                         # die top: the sheets lie here
    if var == 'screw-toggle':
        l = k['link_l_mm']
        H = 2.0 * l
        link_force = F / 2.0                                            # per toggle, at straight (x 1/cos alpha)
        n_links = 4                                                     # 2 toggles x 2 links (each a plate pair)
    else:
        r, l = k['crank_r_mm'], k['conrod_l_mm']
        H = r + l
        link_force = F
        n_links = 1
    g = z0 + s - w + k['punch_h_mm'] + k['ram_h_mm'] + H
    frame_c, fatigue_c, h, sec = frame_checks(manager, led, F, T, g, k, fmat)
    checks['frame'], checks['fatigue'] = frame_c, fatigue_c
    # elastic take-up: the frame opening plus the links' shortening (series)
    A_net = (k['link_w_mm'] - k['pin_dia_mm']) * k['link_t_mm'] * k['plates_per_link']
    A_gross = k['link_w_mm'] * k['link_t_mm'] * k['plates_per_link']
    d_links = None if E_l is None else link_force * l / (E_l * A_gross) * (2 if var == 'screw-toggle' else 1)
    delta = None if sec is None or d_links is None else sec['delta_mm'] + d_links
    # stroke + hand force
    st = dict(variant=var, work_stroke_mm=w, work_stroke_assumed='work_stroke_mm' in assumed,
              elastic_takeup_mm=None if delta is None else round(delta, 4), lever_m=lev, limit_N=HAND_FORCE_LIMIT_N)
    Ts_max = None
    screw = None
    if delta is None or mu_pin is None:
        st.update(verdict='unknown', missing=[x for x, v in (('frame opening / link modulus', delta),
                                                             ('mu_pin', mu_pin)) if v is None])
    elif var == 'screw-toggle':
        tg = thread_geometry(manager, 'thread:%sx%g' % (k['screw_thread'], k['screw_pitch_mm']))
        if not tg.get('ok'):
            return dict(ok=False, error=tg.get('error'))
        d, P, d2 = tg['d_mm'], tg['pitch_mm'], tg.get('pitch_dia_mm') or (tg['d_mm'] - 0.6495 * tg['pitch_mm'])
        led.read('screw thread', [d, P], 'mm', 'cited', tg['basis'])
        smat = k['screw_material']
        mu_th = read_friction(manager, led, 'mu_thread', smat, smat, 'mu_kinetic')
        a_open = math.radians(k['open_angle_deg'])

        def at(s_):
            a = _angle_for(lambda x: screw_toggle(F, l, x)['s_mm'], s_, a_open)
            if a is None:
                return None
            kin = screw_toggle(F, l, a, mu_pin, r_pin)
            tq = fx.torque_from_preload(kin['Ts_N'], d / 1e3, P / 1e3, mu_th, mu_th, k['collar_dia_mm'] / 1e3)
            return dict(alpha_deg=round(math.degrees(a), 3), screw_tension_N=round(kin['Ts_N'], 1),
                        tension_from_pin_friction_N=round(kin['Ts_friction_N'], 1), torque_Nm=round(tq['value'], 2),
                        hand_force_N=round(tq['value'] / lev, 1))
        if mu_th is None:
            st.update(verdict='unknown', missing=['mu_thread'])
        else:
            start, end = at(w + delta), at(delta)
            st.update(at_work_start=start, at_end=end, model='double toggle by virtual work + pin friction; ISO '
                      '16047 torque with the collar term (D %g mm)' % k['collar_dia_mm'])
            Ts_max = max(x['screw_tension_N'] for x in (start, end) if x)
            ae = math.radians(end['alpha_deg']) if end else 0.0
            st['screw_turns_open_to_end'] = round(2 * l * (math.sin(a_open) - math.sin(ae)) / P, 1)
            st['verdict'] = ('passes' if start and start['hand_force_N'] <= HAND_FORCE_LIMIT_N else
                             'needs-check' if end and end['hand_force_N'] <= HAND_FORCE_LIMIT_N else 'fails')
            lim = class_limit(str(k['screw_class']), d)
            screw = dict(thread=tg['thread'], class_=k['screw_class'], tension_N=Ts_max)
            if not lim.get('ok'):
                screw.update(verdict='unknown', missing=['class limit'])
            else:
                tt = fx.check_screw_tension_tightening(Ts_max, d / 1e3, P / 1e3, mu_th, lim['limit_pa'])
                screw.update(verdict='passes' if tt['demand'] <= tt['capacity'] else 'fails',
                             stress_MPa=round(tt['demand'] / 1e6, 1), limit_MPa=round(tt['capacity'] / 1e6, 1),
                             formula=tt['formula'])
            lead = math.atan(P / (math.pi * d2))
            fric = math.atan(mu_th / math.cos(math.radians(30)))
            screw['self_locking'] = lead < fric
            screw['note'] = ('self-locking: the screw holds the toggle where it stops' if lead < fric else
                             'not self-locking: the load can back-drive the screw')
    else:
        th_max = math.radians(k['lever_sweep_deg'])

        def at(s_):
            th = _angle_for(lambda x: lever_toggle(F, r, l, x)['s_mm'], s_, th_max)
            if th is None:
                return None
            kin = lever_toggle(F, r, l, th, mu_pin, r_pin)
            return dict(theta_deg=round(math.degrees(th), 3), torque_Nm=round(kin['T_Nmm'] / 1e3, 2),
                        torque_from_pin_friction_Nm=round(kin['T_friction_Nmm'] / 1e3, 2),
                        hand_force_N=round(kin['T_Nmm'] / 1e3 / lev, 1),
                        lever_for_limit_m=round(kin['T_Nmm'] / 1e3 / HAND_FORCE_LIMIT_N, 3),
                        ram_side_force_N=round(kin['side_force_N'], 1))
        start, end = at(w + delta), at(delta)
        st.update(at_work_start=start, at_end=end, model='slider-crank by virtual work + pin friction (friction '
                  'circle)')
        st['verdict'] = ('passes' if start and start['hand_force_N'] <= HAND_FORCE_LIMIT_N else
                         'needs-check' if end and end['hand_force_N'] <= HAND_FORCE_LIMIT_N else 'fails')
    if st.get('verdict') == 'needs-check':
        st['reason'] = ('the hand force holds only near the end of the stroke: the clinch force-stroke curve (not '
                        'held) decides; with the full force from contact it fails')
    st['releases'] = 'the loaded toggle stops short of straight by the elastic take-up, so it never passes centre ' \
                     'under load and releases by itself'
    checks['stroke'] = st
    # links and pins
    if fy_l is None or E_l is None:
        checks['links'] = dict(verdict='unknown', missing=[x for x, v in (('E', E_l), ('yield', fy_l)) if v is None])
    else:
        a_w = math.radians(k['open_angle_deg']) if var == 'screw-toggle' else 0.0
        Fl = link_force / math.cos(min(a_w, math.radians(30)))         # the worst link load over the work stroke
        sig = Fl / A_net
        Ib = k['plates_per_link'] * k['link_w_mm'] * k['link_t_mm'] ** 3 / 12.0
        Pcr = math.pi ** 2 * E_l * Ib / l ** 2
        checks['links'] = dict(verdict=_worst(['passes' if sig <= fy_l else 'fails',
                                               'passes' if Fl <= Pcr else 'fails']),
                               link_force_N=round(Fl), net_stress_MPa=round(sig, 1), yield_MPa=fy_l,
                               euler_N=round(Pcr), plates=k['plates_per_link'], plate_mm=[k['link_w_mm'],
                                                                                          k['link_t_mm']],
                               model='net section at the pin hole; Euler pinned-pinned (K = 1) about the thin axis')
    if fy_p is None:
        checks['pins'] = dict(verdict='unknown', missing=['pin yield'])
    else:
        Fl = link_force * (1.0 / math.cos(math.radians(min(k['open_angle_deg'], 30))) if var == 'screw-toggle' else 1)
        tau = Fl / (2.0 * math.pi * r_pin ** 2)
        checks['pins'] = dict(verdict='passes' if tau <= 0.577 * fy_p else 'fails', pin_dia_mm=k['pin_dia_mm'],
                              shear_MPa=round(tau, 1), limit_MPa=round(0.577 * fy_p, 1),
                              model='double shear, von Mises shear limit 0.577 x yield (no bearing / bending)')
    if var == 'screw-toggle':
        checks['screw'] = screw or dict(verdict='unknown', reason='no stroke result')
    # retraction and fit
    if var == 'screw-toggle':
        lift = 2.0 * l * (1.0 - math.cos(math.radians(k['open_angle_deg'])))
        reach = k['toggle_half_spacing_mm'] + l * math.sin(math.radians(k['open_angle_deg'])) + k['link_w_mm'] / 2.0
        checks['fit'] = dict(verdict='passes' if reach + k['load_clear_mm'] <= T else 'fails', knee_reach_mm=round(reach, 1),
                             throat_mm=T, note='the open knees must stay clear of the web')
    else:
        lift = lever_toggle(F, r, l, math.radians(k['lever_sweep_deg']))['s_mm']
    need = w + k['load_clear_mm']
    checks['retraction'] = dict(verdict='passes' if lift >= need else 'fails', ram_lift_mm=round(lift, 2),
                                needed_mm=need, note='open toggle: the punch clears the sheets by the loading clearance')
    # geometry at straight (stated even when a check fails: the depth tried last)
    hd = h if h is not None else k['h_max_mm']
    b = k['plate_t_mm']
    e = T + hd / 2.0
    bo = k['boss_mm']
    xw0, xw1 = e - hd / 2.0, e + hd / 2.0
    frame = [_B(-bo, xw1, -b / 2, b / 2, -hd, 0), _B(xw0, xw1, -b / 2, b / 2, 0, g),
             _B(-bo, xw1, -b / 2, b / 2, g, g + hd)]
    seat = dict(kind='cylinder', r=round(k['die_seat_dia_mm'] / 2.0, 4), h=round(k['die_seat_depth_mm'] + 1, 4),
                origin=[0, 0, round(-k['die_seat_depth_mm'], 4)], axis=[0, 0, 1])
    zr0 = g - H - k['ram_h_mm']
    rw = k['ram_w_mm']
    ram = [_B(-rw / 2, rw / 2, -b / 2, b / 2, zr0, zr0 + k['ram_h_mm'])]
    bore = dict(kind='cylinder', r=round(k['punch_shank_dia_mm'] / 2.0, 4), h=round(k['ram_h_mm'] / 2 + 1, 4),
                origin=[0, 0, round(zr0 - 1, 4)], axis=[0, 0, 1])
    lw, lt = k['link_w_mm'], k['link_t_mm']
    links = []
    xs = (-k['toggle_half_spacing_mm'], k['toggle_half_spacing_mm']) if var == 'screw-toggle' else (0.0,)
    for x in xs:
        for y0, y1 in ((-b / 2 - lt, -b / 2), (b / 2, b / 2 + lt)):
            links.append(_B(x - lw / 2, x + lw / 2, y0, y1, g - H, g))      # the toggle's envelope at straight
    geo = dict(frame=frame, ram=ram, links=links, F=F, var=var, g=g)
    hs = sha(dict(v=TOGGLE_PRESS_VERSION, k=k, geo=geo))[:12]
    parts = dict(frame=dict(spec=dict(kind='cut', base=dict(kind='csg', rows=_rows('tp-frame-%s' % hs, frame),
                                                           shape_ref='tp-frame-%s' % hs), tool=_fuse([seat])),
                            quantity=1, material=fmat),
                 ram=dict(spec=dict(kind='cut', base=dict(kind='csg', rows=_rows('tp-ram-%s' % hs, ram),
                                                         shape_ref='tp-ram-%s' % hs), tool=_fuse([bore])),
                          quantity=1, material=lmat),
                 link_plate=dict(spec=dict(kind='csg', rows=_rows('tp-link-%s' % hs, [_B(-lw / 2, lw / 2, 0, lt, 0,
                                                                                         l + lw)]),
                                           shape_ref='tp-link-%s' % hs),
                                 quantity=(8 if var == 'screw-toggle' else 2), material=lmat,
                                 note='one plate, pin holes %g mm at %g mm centres (holes not cut: drilled to the pins)' % (
                                     k['pin_dia_mm'], l)))
    bought = ['pins %g mm (%s), %d' % (k['pin_dia_mm'], pmat, (6 if var == 'screw-toggle' else 3)),
              'round-clinch punch + die (bought tooling)']
    if var == 'screw-toggle':
        bought.append('screw %sx%g class %s, a knee nut and a collared knee box' % (k['screw_thread'],
                                                                                   k['screw_pitch_mm'],
                                                                                   k['screw_class']))
    else:
        bought.append('hand lever %g m on the crank shaft' % lev)
    verdict = _worst(c['verdict'] for c in checks.values())
    hand = (checks['stroke'].get('at_work_start') or {}) if isinstance(checks['stroke'], dict) else {}
    return dict(ok=True, design='jig:%s' % hs, strategy='jig:clinch-toggle-press', variant=var,
                mechanism=PATENTS[var], knob_set='knobs:TOGGLE-PRESS@' + TOGGLE_PRESS_VERSION, knob_source=k_src,
                generator_version=TOGGLE_PRESS_VERSION, parts=parts, bought=bought, assumed_defaults=assumed,
                design_json=dict(plate_t_mm=b, depth_mm=hd, throat_mm=T, gap_mm=round(g, 2), toggle_h_mm=H,
                                 ram_z_mm=[round(zr0, 2), round(zr0 + k['ram_h_mm'], 2)]),
                routes=dict(hand=dict(route=('turn the screw with a tommy bar' if var == 'screw-toggle' else
                                             'pull the hand lever'), hand_force_N=hand.get('hand_force_N'),
                                      verdict=checks['stroke']['verdict']),
                            machine=dict(route='motor + reducer on the screw / an actuator on the lever (not '
                                               'designed)', force_N=F, verdict='unknown',
                                         why='drive not designed; the stroke torques are stated')),
                checks=checks, verdict=verdict, grade=led.grade(), ledger=led.gaps(),
                not_covered=['the ram guide%s' % ('' if var == 'screw-toggle' else
                                                 ' (side force stated in the stroke check)'),
                             'clevis lugs holding the top pins to the frame', 'the hand lever bending',
                             'punch and die design (bought tooling)', 'pin and thread wear over many cycles'])
