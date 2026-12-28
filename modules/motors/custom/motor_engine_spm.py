"""
@module motors.custom.motor_engine_spm

Arc mdg (mdg-1): the radial surface-PM family behind motors.custom.motor_engine.

card   motors.custom.spm_radial (analytic, turns back-solved from the stated K_t) with the copper-heat path of
       spm_thermal: the same numbers as the drive unit card.
field  one fixed winding over every speed. The field solves do not depend on speed, so three scans over current (none,
       about the heat limit, the driver limit) give flux linkage and the B(t) every steel loss comes from; each speed is
       then arithmetic. Turns: the ones that give the stated K_t IN THE FIELD, and the copper share that gives the stated
       resistance at those turns, so K_t, resistance and heat agree with one another. A patched design keeps the turns
       and copper share of the design it starts from (the wire is re-chosen to fill a changed slot; card keeps the wire).

Left out by both: magnet eddy loss, cogging, field weakening (i_d = 0), heat of one phase carrying more than its share
at standstill, inductance outside the section (end turns), heat into the mounting.

@consumers motors.custom.motor_engine (MechanicalMotorGenerator mmg-radial-outer-rotor-spm)
"""
import math

import numpy as np

MM = 1e-3
N_CURVE = 6          # speeds in the curve, standstill to no-load
GAPS = ['magnet eddy loss', 'cogging', 'field weakening (i_d = 0)', 'uneven phase heat at standstill',
        'heat into the mounting']


def _body(P, mag, copper_kg, coil_mm):
    """sizes, masses and rotor inertia from the section; the same at both levels of detail"""
    from materialsScience.engines import steel_losses as SL
    from materialsScience.engines.winding_thermal import SOLIDS
    from motors.custom.spm_search import _magnet_kg
    F, L = P['fem_section'], P['active_length_mm'] * MM
    tip, rf = P['stator_tip_radius_mm'], P['stator_tip_radius_mm'] + P['gap_mm']
    spoke = P.get('spoke')
    rm = rf + (spoke['radial_mm'] if spoke else P['magnet_thickness_mm'])
    ro = rm + (0.0 if spoke else P['rotor_back_iron_mm'])

    def ring(a, b, share=1.0):
        return math.pi * (b * b - a * a) * 1e-6 * share * L
    lam_rho = SL.hysteresis_spec(F['bh']).get('density_kg_m3')
    stator = ring(F['bore_radius_mm'], F['yoke_radius_mm']) + ring(F['yoke_radius_mm'], F['shoe_radius_mm'],
                                                                 F['tooth_width_frac']) \
        + ring(F['shoe_radius_mm'], tip, 1 - P['slot_opening_frac'])
    steel_r = ring(rf, rm, 1 - spoke['magnet_frac']) * (lam_rho or 0) if spoke else ring(rm, ro) * SOLIDS['aisi-1010']['rho']
    m_mag = _magnet_kg(P, mag)
    masses = dict(stator_steel_kg=stator * lam_rho if lam_rho else None, copper_kg=copper_kg, magnet_kg=m_mag,
                  rotor_steel_kg=steel_r)
    total = None if None in masses.values() else sum(masses.values())
    a, b = (rf, rm) if spoke else (rm, ro)
    J = None if m_mag is None else 0.5e-6 * (m_mag * (rf * rf + rm * rm) + steel_r * (a * a + b * b))
    return dict(
        dims=dict(outer_d_mm=2 * ro, bore_d_mm=2 * F['bore_radius_mm'], active_length_mm=P['active_length_mm'],
                  length_over_end_turns_mm=P['active_length_mm'] + 2 * coil_mm if coil_mm else None,
                  end_turn_basis='ESTIMATE: one coil side wide at each end'),
        masses=dict(masses, active_kg=total, basis='section area x length; laminations at their grade\'s density, rotor '
                                                 'shell as AISI 1010; shaft, hub, rotor end plate, potting and leads '
                                                 'NOT included'),
        rotor_inertia_kg_m2=J)


def _materials(P, mag, cond):
    return dict(magnet=mag['ref'], conductor=cond['ref'], stator=P['fem_section']['bh'], reference_only=mag['reference_only'],
                magnet_grade_stated=P.get('magnet_grade_stated', True))


def _solve(f, lo, hi, n=50):
    """largest x in [lo, hi] with f true at x, f true then false"""
    if not f(lo):
        return None
    if f(hi):
        return hi
    for _ in range(n):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if f(m) else (lo, m)
    return lo


def _curve(point, w0):
    return [point(w0 * k / (N_CURVE - 1)) for k in range(N_CURVE)] if w0 else []


def open_motor(manager, row, conditions, patch, detail, winding):
    from motors.custom import spm_radial as S
    from motors.custom.motor_winding import conductor_props
    P0 = S._j(row['params_json'])
    ref = P0
    if P0.get('calibrated_from'):
        ref, why = S._design_params(manager, P0['calibrated_from'])
        if ref is None:
            return None, None, why
    P = S._scale(P0, patch)
    if not P.get('fem_section'):
        return None, None, '%r holds no fem_section' % row['name']
    mag, why = S.magnet_props(manager, P['magnet'])
    if mag is None:
        return None, None, why
    cond, why = conductor_props(manager, P['conductor'])
    if cond is None:
        return None, None, why
    if winding and detail == 'card':
        return None, None, 'a free winding needs detail field'
    f = _card if detail == 'card' else _field
    return f(manager, P, ref, mag, cond, conditions, winding)


# ---------------------------------------------------------------- card

def _card(manager, P, ref, mag, cond, C, _winding):
    from motors.custom import spm_radial as S, spm_thermal as TH
    base = S.card(manager, ref)
    if 'calibration' not in base:
        return None, None, base.get('why')
    c = S.card(manager, P, None if P is ref else base['calibration'])
    if c['status'] == 'unknown':
        return None, None, c['why']
    T, E = C['thermal'], P['electrical']
    P = _teeth(P, T)
    H, no_heat = TH.motor_heat(P, c, cond, T) if c['status'] != 'refused' else (None, '; '.join(c['gaps']))
    heat = None if no_heat else next(r for r in H['rows'] if r['cooling'] == C['cooling'])
    kt, p, i_max, cal = c['kt_nm_a_peak'], c['geometry']['p'], c['i_max_a_peak'], c['calibration']
    volts = E['v_limit_ratio'] * C['bus_v'] if C['bus_v'] else None
    lam = kt / (1.5 * p)
    heat_t = round(kt * heat['use'], 4) if heat else None

    def reach(i):
        return S._speed(c['r_ph_ohm'], c['l_ph_h'], lam, i, volts, p) if volts else None

    def point(w):
        iv = _solve(lambda i: reach(i) >= w * (1 - 1e-9), 0.0, i_max) if volts else i_max
        iv = iv or 0.0
        i = min(iv, heat['use']) if heat else None
        q = 1.5 * i * i * c['r_ph_ohm'] * (1 + cond['tcr_per_k'] * (T['limit_c'] - 20)) if heat else None
        return dict(speed_rad_s=w, continuous_torque_nm=kt * i if heat else None, current_a_peak=i,
                    limited_by=None if not heat else 'voltage' if iv < heat['use'] else 'driver' if heat['current'] > i_max
                    else 'heat', heat_w=dict(copper=q, stator_steel=None, rotor=None), efficiency=None,
                    peak_torque_nm=kt * iv)

    def ask(torque, w):
        i = torque / kt if torque is not None else None
        return dict(torque_nm=torque, speed_rad_s=w, current_a_peak=i, driver_ok=None if i is None else i <= i_max,
                    speed_reachable_rad_s=None if i is None else reach(i), heat_limited_torque_nm=heat_t,
                    heat_note='copper heat only, %s; no heat into the mounting' % C['cooling'])
    w0 = reach(0.0)
    B = _body(P, mag, H['winding'].get('copper_kg') if H else None, H['winding']['coil_mm'] if H else None)
    B['dims']['outer_d_mm'] = c['geometry']['rotor_od_m'] * 1e3
    return dict(
        B, model='motors-spm-card + motors-drive-unit-thermal', status='unknown' if no_heat else c['status'],
        materials=_materials(P, mag, cond),
        winding=dict(turns_per_coil=cal['n_ph'] / (P['slots'] / 3), coils=P['slots'], pole_pairs=p, phases=3,
                     copper_share=H and H['winding']['phi'], r_ph_20c_ohm=c['r_ph_ohm'], l_ph_h=c['l_ph_h'],
                     kt_nm_a_peak=kt, basis=cal['basis']),
        limits=dict(driver_i_max_a_peak=i_max, rated_speed_rad_s=E['rated_rad_s'], no_load_speed_rad_s=w0,
                    voltage_peak_v=volts, demag_margin=min(r['demag']['margin'] for r in c['by_mu_r']),
                    demag_area_share=None),
        curve=_curve(point, w0),
        gaps=GAPS + ['steel loss (use detail field)', 'tooth saturation'] + c['gaps'] + ([no_heat] if no_heat else []),
        basis='MODEL, analytic. Resistance at 20 C for voltage, at the limit temperature for heat'), ask, None


# ---------------------------------------------------------------- field

class _Refuse(Exception):
    pass


def _ok(pair):
    if pair[1]:
        raise _Refuse(pair[1])
    return pair[0]


class _Scans:
    """flux linkage and steel loss of one section against ampere-turns, interpolated between the scanned levels"""

    def __init__(self, P, mag, T, steps=8, refine=6):
        from motors.custom import spm_fem as FE
        self.P, self.mag, self.T, self.n, self.refine = P, mag, T, steps, refine
        self.F, self.p, self.iron = P['fem_section'], int(P['pole_pairs']), dict(bh=P['fem_section']['bh'])
        self.nl = _ok(FE.no_load(P, self.F, mag['b_r_t'], mag['mu_r'][0], self.iron, 3, refine))
        self.at = {}
        self.add(0.0)

    def add(self, at):
        from motors.custom import spm_fem as FE, spm_iron as I
        st = _ok(I.scan(self.P, self.F, self.mag['b_r_t'], self.mag['mu_r'][0], self.iron, self.nl, at, self.n, self.refine))
        z = I.linkage(self.nl, st, self.p, self.n)
        self.at[at] = dict(d=z[0], q=z[1], st=st, demag=max(FE.demag_share(r, self.mag['h_c_a_m']) for r in st['demag']))

    def _at(self, x, f):
        k = sorted(self.at)
        return float(np.interp(x, k, [f(self.at[a]) for a in k]))

    def d(self, x):
        return self._at(x, lambda s: s['d'])

    def q(self, x):
        return self._at(x, lambda s: s['q'])

    def demag(self, x):
        return self._at(x, lambda s: s['demag'])

    def loss(self, w):
        """at one speed: ampere-turns -> (stator steel W, rotor W), the pessimistic bound"""
        from motors.custom import spm_iron as I
        if not w:
            return lambda x: (0.0, 0.0)
        k = sorted(self.at)
        ls = [I.losses(self.P, self.F['bh'], self.at[a]['st'], self.p * w / (2 * math.pi), self.T['sheet_mm'],
                       self.T['shell_sigma_s_m']) for a in k]
        if ls[0].get('stator_high_w') is None:
            raise _Refuse('no steel loss data for %s' % self.F['bh'])
        fe, ro = [r['stator_high_w'] for r in ls], [r['rotor_shell_max_w'] or 0.0 for r in ls]
        return lambda x: (float(np.interp(x, k, fe)), float(np.interp(x, k, ro)))


def _turns(P, ref, mag, cond_ref, T, scans, manager):
    """(turns per coil, copper share, basis) that give the reference design's stated K_t and resistance in the field"""
    from motors.custom import spm_iron as I, spm_radial as S
    E = ref['electrical']
    if ref is not P:
        rmag, why = S.magnet_props(manager, ref['magnet'])
        if rmag is None:
            raise _Refuse(why)
        scans = _Scans(ref, rmag, T)
    n = E['kt_nm_a_peak'] / (1.5 * scans.p * scans.d(0.0))
    half = I.path(ref, T, 0.5, cond_ref)                          # resistance goes as 1 / copper share
    if half is None:
        raise _Refuse('no room for a coil')
    r20 = 0.5 * half['r_turn'] / (1 + cond_ref['tcr_per_k'] * (T['limit_c'] - 20.0)) * ref['slots'] / 3
    phi = r20 * n * n / (E['r_ll_ohm'] / 2.0)
    return n, phi, 'turns from the stated K_t %.4g N m/A in the field, copper share from the stated %.4g ohm line to ' \
                   'line' % (E['kt_nm_a_peak'], E['r_ll_ohm'])


def _field(manager, P, ref, mag, cond, C, winding):
    try:
        return _field_open(manager, P, ref, mag, cond, C, winding)
    except _Refuse as e:
        return None, None, str(e)


def _field_open(manager, P, ref, mag, cond, C, winding):
    from motors.custom import spm_iron as I
    from motors.custom.motor_winding import conductor_props
    T, E = C['thermal'], P['electrical']
    if 'sheet_mm' not in T:
        raise _Refuse('the heat path states no sheet thickness (sheet_mm)')
    if not C['bus_v']:
        raise _Refuse('no bus voltage')
    same = P == ref

    P, ref = _teeth(P, T), _teeth(ref, T)
    ref = P if same else ref
    S1, p = _Scans(P, mag, T), int(P['pole_pairs'])
    volts, i_max = E['v_limit_ratio'] * C['bus_v'], E.get('driver_i_max_a_peak', E['i_max_a_peak'])
    cool = next(c for c in T['cooling'] if c['name'] == C['cooling'])
    n = None
    if winding:
        phi, how = winding['copper_share'], 'free: copper share given, as many turns as the bus allows at %.4g rad/s' \
                                            % winding['design_speed_rad_s']
    else:
        n, phi, how = _turns(P, ref, mag, _ok(conductor_props(manager, ref['conductor'])), T, S1, manager)
        if P['slots'] != ref['slots']:
            raise _Refuse('another slot count needs a free winding: the turns of the base design do not carry over')
    if phi >= T['max_copper_share']:
        raise _Refuse('the winding does not fit: copper share %.2f' % phi)
    H = I.path(P, T, phi, cond)
    if H is None:
        raise _Refuse('no room for a coil')
    r1 = P['slots'] / 3 * H['r_turn']                                          # phase ohm per turn^2, hot
    cold = I.allowed_at(H, T, cool, 0.0, 0.0)[0]
    S1.add(cold)

    def volts_per_turn(at, w):
        return math.hypot(p * w * S1.d(at) + r1 * at, p * w * S1.q(at))

    def heat_at(loss):
        """(ampere-turns where the hot spot meets the limit, case C) at one speed; 0 when the steel alone is too hot"""
        at, tc = cold, None
        for _ in range(12):
            new, _q, tc = I.allowed_at(H, T, cool, *loss(at))
            if new is None:
                return 0.0, tc
            if abs(new - at) < 1e-6 * cold:
                break
            at = new
        return at, tc
    if winding:
        w_d = winding['design_speed_rad_s']
        n = volts / volts_per_turn(heat_at(S1.loss(w_d))[0], w_d)
    top = n * i_max
    if abs(top / cold - 1) > 0.02:
        S1.add(top)

    def em(at):
        return 1.5 * p * S1.d(at) * at

    def shaft(at, w, loss):
        return em(at) - (sum(loss(at)) / w if w else 0.0)

    def most_at(w):
        return _solve(lambda a: n * volts_per_turn(a, w) <= volts * (1 + 1e-9), 0.0, top) or 0.0

    def point(w):
        loss = S1.loss(w)
        hot, tc = heat_at(loss)
        va = most_at(w)
        at = min(hot, va)
        fe, ro = loss(at)
        cu, tq = H['heat_per_at2'] * at * at, max(0.0, shaft(at, w, loss))
        return dict(speed_rad_s=w, continuous_torque_nm=tq, current_a_peak=at / n,
                    limited_by='heat' if at == hot else 'voltage' if va < top * (1 - 1e-9) else 'driver',
                    heat_w=dict(copper=cu, stator_steel=fe, rotor=ro), case_c=tc if at == hot else None,
                    efficiency=tq * w / (tq * w + cu + fe + ro) if tq * w else 0.0,
                    peak_torque_nm=max(0.0, shaft(va, w, loss)), demag_area_share=S1.demag(at))

    def ask(torque, w):
        loss = S1.loss(w or 0.0)
        at = None
        if torque is not None and shaft(top, w or 0.0, loss) >= torque:
            at = top if torque >= shaft(top, w or 0.0, loss) else _solve(lambda a: shaft(a, w or 0.0, loss) <= torque,
                                                                         0.0, top)
        hot = min(heat_at(loss)[0], top)
        i = at / n if at is not None else None
        # beyond the driver: the current it would take, at the flux of the driver limit
        over = None if torque is None or at is not None else (torque / em(top)) * i_max
        return dict(torque_nm=torque, speed_rad_s=w, current_a_peak=i if over is None else over,
                    driver_ok=None if torque is None else over is None,
                    # 0 = the bus cannot push this current through the hot winding even at standstill
                    speed_reachable_rad_s=(_solve(lambda x: n * volts_per_turn(at, x) <= volts, 0.0, 1e5) or 0.0)
                    if at is not None else None,
                    heat_limited_torque_nm=max(0.0, shaft(hot, w or 0.0, loss)),
                    heat_note='copper and steel heat, %s; no heat into the mounting' % C['cooling']
                              + ('' if w else '; no speed stated: steel loss left out'))
    w0 = volts / (n * p * S1.d(0.0))
    wire = phi * _coil(P, T) / n
    copper = P['slots'] * n * H['mlt_m'] * wire * 1e-6 * cond['density_kg_m3']
    peak_dm = S1.demag(top)
    return dict(
        _body(P, mag, copper, _coil(P, T) / _height(P)),
        model='motors.custom.motor_engine_spm field', status='bound' if peak_dm > 0.01 or len(mag['mu_r']) > 1 else 'ok',
        materials=_materials(P, mag, cond),
        winding=dict(turns_per_coil=n, coils=P['slots'], pole_pairs=p, phases=3, copper_share=phi,
                     r_ph_20c_ohm=r1 * n * n / (1 + cond['tcr_per_k'] * (T['limit_c'] - 20.0)),
                     l_ph_h=S1.q(cold) * n * n / cold,
                     kt_nm_a_peak=1.5 * p * S1.d(0.0) * n, wire_area_mm2=wire, basis=how),
        limits=dict(driver_i_max_a_peak=i_max, rated_speed_rad_s=E['rated_rad_s'], no_load_speed_rad_s=w0,
                    voltage_peak_v=volts, demag_margin=None, demag_area_share=peak_dm),
        curve=_curve(point, w0), gaps=GAPS + ['end-turn inductance'],
        basis='MODEL, 2-D saturating field, scanned at %s ampere-turns; steel loss at its pessimistic bound; resistance at '
              'the limit temperature' % ', '.join('%.4g' % a for a in sorted(S1.at))), ask, None


def _teeth(P, T):
    """the published models do not show the tooth width: a design that states none takes the heat path's"""
    from motors.custom import spm_fem
    F = P['fem_section']
    return spm_fem.tooth_prepared(dict(P, fem_section=dict(F, tooth_width_frac=F.get('tooth_width_frac',
                                                                                    T['tooth_width_frac']))))


def _height(P):
    return P['fem_section']['shoe_radius_mm'] - P['fem_section']['yoke_radius_mm']


def _coil(P, T):
    """copper window of one coil side, mm2 (as spm_iron.path)"""
    F = P['fem_section']
    pitch = math.pi * (F['shoe_radius_mm'] + F['yoke_radius_mm']) / P['slots']
    return ((1 - F['tooth_width_frac']) * pitch / 2 - T['liner_mm']) * _height(P)
