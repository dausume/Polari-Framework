"""
@module mech_screw.custom.split_nut

msr-2: the own printed spring split nut (nut:own-anti-backlash-tr8), after US 4,131,031 (Erikson, Kerk; filed
1977-07-19, expired 1997-07-19): an axially split nut, a spacer keeping the halves aligned, and an open-wound helical
compression spring around the spacer pushing the halves apart, so each bears on the opposite flank ("Total frictional
forces are thus produced solely by the compression spring preload"). The patent states no keying, forces or sizes:
those below are our own design and stated knobs (SPLIT_NUT in mech_screw_seed).

Parts (z along the screw, half A at z in [0, L_h], the set gap, then half B):
  half_a   threaded body (bore = the thread's minor diameter; the thread itself is cut / printed to the form, not
           modelled) with a mounting flange; the spacer is a spigot on half A filling the gap (short of it by the
           assembly overtravel, so the halves can be pushed together to thread on), and two key pins pressed into A
  half_b   threaded body with two key holes the pins slide in (the anti-rotation keys: own, the patent states none);
           the spring sits around the spigot between the two faces
  spring   bought: rate, free and solid length and diameters are stated knobs (no spring-steel rows are held, so it
           is not designed here)

Checks (each with what it reads):
  preload     F_p = k (L_free - gap) >= the reversing axial load, else backlash returns above F_p (the loaded half
              lifts off its flank)
  flank       p = (F + F_p) / (pi d2 h N) on the loaded half (eq-screw-nut-bearing-pressure), N = L_h / P; compared
              with a MechScrewPartRating row for the nut (D-msr-2), else unknown
  shear       thread root shear in the half: tau = (F + F_p) / (pi d L_h w), w the stated width fraction of the nut
              thread at the major diameter [I]; against yield / sqrt(3) (von Mises [I]) of the nut material
  spring      the set length (= the gap) above solid + margin; ID clears the spigot, OD inside the nut body
  wear        axial flank wear the spring takes up before F_p falls to the reversing load: (F_p - F) / k
  drag        drive torque the preload adds: the two halves on opposite flanks,
              T = F_p d2 / 2 [(mu' + tan l) / (1 - mu' tan l) + (mu' - tan l) / (1 + mu' tan l)], mu' = mu / cos(a/2)
              (screw-torque relations, Wikipedia "Leadscrew", CC BY-SA 4.0); mu from the nut / screw friction rows
Not covered (named): PV and wear rate of the printed thread (no rating row), creep of PETG under the constant spring
load (no creep row), the thread's printability at this pitch, the spring's fatigue (bought part).
"""
import math

from polariNoCode.analysis_calls import read_only

from mech_screw.custom.screw_checks import _eq, _g, _num, _rating, _row, _worst, thread_geometry


def _knobs():
    from mech_screw.mech_screw_seed import SPLIT_NUT, SPLIT_NUT_VERSION
    return dict(SPLIT_NUT), SPLIT_NUT_VERSION


@read_only
def split_nut(manager=None, nut='', axial_load_N=None, screw_material='', gap_mm=None):
    """Design and check the own spring split nut for a reversing axial load (N)."""
    from mech.custom.assembly_geometry import sha
    nut = nut or 'nut:own-anti-backlash-tr8'
    nr = _row(manager, 'MechScrewNut', nut)
    if nr is None:
        return dict(ok=False, error='unknown nut %r (MechScrewNut rows)' % nut)
    if _g(nr, 'nut_kind') != 'anti-backlash-split':
        return dict(ok=False, error='%s is not a spring split nut' % nut)
    F = _num(axial_load_N)
    if F is None or F < 0:
        return dict(ok=False, error='axial_load_N (the reversing axial load the nut must hold without backlash) '
                                    'is required')
    tg = thread_geometry(manager, _g(nr, 'thread_size_ref'))
    if not tg.get('ok') or not tg.get('pitch_dia_mm'):
        return dict(ok=False, error=tg.get('error') or tg.get('gap'))
    k, version = _knobs()
    d, P, d2, d3, h = tg['d_mm'], tg['pitch_mm'], tg['pitch_dia_mm'], tg['minor_dia_mm'], tg['depth_mm']
    a2, lead = tg['half_angle_rad'], tg['lead_mm']
    gap = _num(gap_mm) or k['gap_mm']
    Lh = k['half_len_mm']
    N = Lh / P
    Fp = k['spring_rate_N_per_mm'] * (k['spring_free_mm'] - gap)
    checks = {}
    checks['preload'] = dict(verdict='passes' if Fp >= F else 'fails', preload_N=round(Fp, 2), reversing_load_N=F,
                             spring_compression_mm=round(k['spring_free_mm'] - gap, 3),
                             note='above the preload the loaded half lifts off its flank and the backlash returns')
    Fmax = F + Fp
    p = _eq('eq-screw-nut-bearing-pressure', manager, F=Fmax, M=d2, H=h, N=N)
    p_lim, p_src = _rating(manager, nut, 'bearing_pressure_MPa') if manager is not None else (None, '')
    checks['flank'] = dict(verdict=('passes' if p <= p_lim else 'fails') if p_lim else 'unknown',
                           pressure_MPa=round(p, 3), engaged_turns=round(N, 3), flank_load_N=round(Fmax, 2),
                           limit_MPa=p_lim, limit_source=p_src or 'no rating row for the nut (D-msr-2)')
    nmat = _g(nr, 'material_ref') or k['nut_material']
    fy, fy_src = None, 'no manager'
    if manager is not None:
        from materialsScience import material_view as mv
        v = mv.value(manager, nmat, 'yieldStrength')
        fy, fy_src = (v['value'] / 1e6, '%s (%s)' % (v.get('source', ''), v.get('basis', ''))) if v and \
            v.get('value') else (None, 'no yieldStrength for %s' % nmat)
    tau = Fmax / (math.pi * d * Lh * k['thread_width_fraction'])
    if fy is None:
        checks['shear'] = dict(verdict='unknown', tau_MPa=round(tau, 3), reason=fy_src)
    else:
        lim = fy / math.sqrt(3)
        checks['shear'] = dict(verdict='passes' if tau <= lim else 'fails', tau_MPa=round(tau, 3),
                               limit_MPa=round(lim, 3), material=nmat, source=fy_src,
                               model='root shear at the major diameter over w = %.2f of the half length [I]; '
                                     'yield / sqrt(3) [I]' % k['thread_width_fraction'])
    spigot_od = d + 2 * k['spigot_wall_mm']
    # pushed together for threading on, the halves close to the spigot length: the spring must not go solid there
    sp_ok = gap - k['assembly_overtravel_mm'] >= k['spring_solid_mm'] + k['solid_margin_mm']
    id_ok = k['spring_id_mm'] >= spigot_od + k['spring_clearance_mm']
    od_ok = k['spring_od_mm'] <= k['body_od_mm']
    checks['spring'] = dict(verdict='passes' if sp_ok and id_ok and od_ok else 'fails', set_length_mm=gap,
                            assembly_length_mm=round(gap - k['assembly_overtravel_mm'], 3),
                            solid_mm=k['spring_solid_mm'], spigot_od_mm=round(spigot_od, 3),
                            spring_id_mm=k['spring_id_mm'], spring_od_mm=k['spring_od_mm'],
                            body_od_mm=k['body_od_mm'], spring_basis='bought spring: stated knobs, not designed '
                                                                     '(no spring-steel rows held)')
    kr = (k['spring_od_mm'] / 2.0 + k['body_od_mm'] / 2.0) / 2.0
    kh = k['key_pin_dia_mm'] / 2.0 + k['key_clearance_mm']
    k_in, k_out = kr - kh - k['spring_od_mm'] / 2.0, k['body_od_mm'] / 2.0 - kr - kh
    checks['keys'] = dict(verdict='passes' if k_in >= k['spring_clearance_mm'] and k_out >= k['key_wall_mm'] else 'fails',
                          key_radius_mm=round(kr, 3), clear_of_spring_mm=round(k_in, 3), wall_outside_mm=round(k_out, 3),
                          note='two pins outside the spring OD, inside the body skin')
    wear = (Fp - F) / k['spring_rate_N_per_mm']
    checks['wear'] = dict(verdict='passes' if wear >= k['wear_takeup_min_mm'] else 'fails',
                          takeup_mm=round(wear, 3), min_mm=k['wear_takeup_min_mm'],
                          note='axial flank wear absorbed before the preload falls to the reversing load')
    smat = screw_material or k['screw_material']
    mu = None
    if manager is not None:
        from mech.custom.beam_strategy_study import Ledger, read_friction
        mu = read_friction(manager, Ledger(), 'mu_nut', nmat, smat, 'mu_kinetic')
    lam = math.atan(lead / (math.pi * d2))
    if mu is None:
        checks['drag'] = dict(verdict='unknown', reason='no friction row for %s on %s' % (nmat, smat))
    else:
        m_ = mu / math.cos(a2)
        t = math.tan(lam)
        T = Fp * d2 / 2e3 * ((m_ + t) / (1 - m_ * t) + (m_ - t) / (1 + m_ * t))
        checks['drag'] = dict(verdict='passes' if T <= k['drag_torque_max_Nm'] else 'fails', torque_Nm=round(T, 4),
                              max_Nm=k['drag_torque_max_Nm'], mu=mu, lead_angle_deg=round(math.degrees(lam), 3),
                              note='both halves on opposite flanks: one raising, one lowering term')
    # geometry
    bore, body_r = d3 / 2.0, k['body_od_mm'] / 2.0
    fl_r, fl_t = k['flange_od_mm'] / 2.0, k['flange_t_mm']
    key_d = k['key_pin_dia_mm']
    key_r = (k['spring_od_mm'] / 2.0 + k['body_od_mm'] / 2.0) / 2.0            # between the spring and the skin
    cyl = lambda r, h_, z0: dict(kind='cylinder', r=round(r, 4), h=round(h_, 4), origin=[0, 0, round(z0, 4)],
                                 axis=[0, 0, 1])  # noqa: E731
    keys = [(round(key_r * math.cos(t_), 4), round(key_r * math.sin(t_), 4)) for t_ in (0.0, math.pi)]
    spig = gap - k['assembly_overtravel_mm']                # the spacer: in the gap only, short by the overtravel
    a_body = dict(kind='fuse', base=cyl(body_r, Lh, 0), tool=cyl(fl_r, fl_t, 0))
    a_body = dict(kind='fuse', base=a_body, tool=cyl(spigot_od / 2.0, spig, Lh))
    half_a = dict(kind='cut', base=a_body, tool=cyl(bore, Lh + spig + 2, -1))
    b_body = dict(kind='cut', base=cyl(body_r, Lh, Lh + gap), tool=cyl(bore, Lh + 2, Lh + gap - 1))
    for x, y in keys:
        b_body = dict(kind='cut', base=b_body, tool=dict(kind='cylinder', r=round(key_d / 2 + k['key_clearance_mm'], 4),
                                                         h=round(Lh + 2, 4), origin=[x, y, round(Lh + gap - 1, 4)],
                                                         axis=[0, 0, 1]))
    hsh = sha(dict(v=version, k=k, thread=tg['thread'], gap=gap))[:12]
    return dict(ok=True, design='nut-design:%s' % hsh, nut=nut, generator_version=version, thread=tg['thread'],
                basis='own design after US4131031 (Erikson, Kerk; expired 1997-07-19): split nut, spacer, compression '
                      'spring around it; keys, sizes and the bought spring are ours (stated knobs)',
                parts=dict(half_a=dict(spec=half_a, quantity=1, material=nmat),
                           half_b=dict(spec=b_body, quantity=1, material=nmat),
                           key_pin=dict(spec=dict(kind='cylinder', r=round(key_d / 2, 4), h=round(Lh + gap, 4),
                                                  origin=[keys[0][0], keys[0][1], 0.0], axis=[0, 0, 1]),
                                        quantity=2, material='bought dowel pin'),
                           spring=dict(bought=True, rate_N_per_mm=k['spring_rate_N_per_mm'],
                                       free_mm=k['spring_free_mm'], solid_mm=k['spring_solid_mm'],
                                       id_mm=k['spring_id_mm'], od_mm=k['spring_od_mm'], quantity=1)),
                design_json=dict(half_len_mm=Lh, gap_mm=gap, thread_d_mm=d, bore_mm=round(d3, 4), pitch_dia_mm=d2,
                                 body_od_mm=k['body_od_mm'], spigot_od_mm=round(spigot_od, 3), preload_N=round(Fp, 2),
                                 spigot_len_mm=round(spig, 3), assembly_gap_mm=round(spig, 3)),
                checks=checks, verdict=_worst([c['verdict'] for c in checks.values()]),
                not_covered=['PV and wear rate of the printed thread (no rating row, D-msr-2)',
                             'creep of the nut polymer under the constant spring load (no creep row)',
                             'printability of the thread at this pitch', 'spring fatigue (bought part)'])
