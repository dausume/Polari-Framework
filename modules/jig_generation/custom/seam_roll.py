"""
@module jig_generation.custom.seam_roll

jgn-seamroll-1: a hand-cranked roll pass set forming the Pittsburgh lock pocket (D-msj-7; strategy
jig:seam-roll-pass-set).

Sources:
  US 2,436,383 (Dettman; filed 1946-05-27, issued 1948-02-24, expired): five roll pairs; the order of the folds and the
    angles it states: pass 1 the edge turned up about 45 deg with a V formed beside it (the offset is NOT formed in pass 1
    or the edge stretches and tears); pass 2 the offset (more than 45, less than 90 deg) with a flat section parallel to
    the sheet, the V deepened; pass 3 a right angle, one V leg vertical and the other about 30 deg from it; pass 4 the
    V folded back under the flat section at about 45 deg; pass 5 the V flattened inside the offset.
  NAVEDTRA 14251 Steelworker vol. 2 (US Navy, public domain): Pittsburgh pocket allowance W + W + 3/16 in, the mating
    flange narrower than W (1/16 in less, NAVEDTRA 14119 ch. 12).
  Yang et al., Materials 2023 16 7608 (CC BY 4.0): roll gap t + 0.1 mm and 100 mm stand spacing for thin galvanised
    strip with 70 mm rolls (one study: stated knobs, not limits).
Where Dettman gives a range or no number (the pass 2 offset, the V in passes 1-2) the schedule holds a stated knob.

Folds (angle each reaches at the end of each pass, deg; knob PASSES):
  offset  body -> pocket wall (ends at 90)          flat    wall -> flat section (ends at 90)
  vee     the V apex (ends flattened, 180)          under   flat section -> V folded under (ends 180)

Checks:
  radius   every fold's inside radius against the origami min-radius row (the final hem: a stated teardrop radius; a
           fully closed hem at r = 0 fails a 0.5 t row and is not relaxed)
  crank    plastic work per unit sheet length in each pass, m * sum |d theta| (m = plastic moment per width from the
           origami rows), times the roll radius = the roll torque; all stands engaged at once; hand force at the crank
           through the stated gear ratio. Friction, elastic bending and the curve in pass 1 are not included, so this is
           a LOWER bound: above 200 N it fails, below it needs-check (a bench test is owed), never passes.
  shaft    torsion of the most loaded roll shaft, 16 T / (pi d^3), against the shaft material's yield / sqrt(3) [I]
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.custom.screw_tooling import _knobs, _num

IN = 25.4


@read_only
def seam_roll(manager=None, material_key='', temper='', thickness_mm=None, pocket_w_mm=None, sheet_len_mm=None):
    """The Pittsburgh roll pass set for one sheet material / thickness."""
    from mech.custom.assembly_geometry import sha
    from jig_generation.jig_generation_seed import SEAM_ROLL, SEAM_ROLL_VERSION
    from jig_generation.objects.jig._shared import VERDICTS
    from material_origami.custom.origami_checks import HAND_FORCE_LIMIT_N, _cap, _eq
    t = _num(thickness_mm)
    if not material_key or not t or t <= 0:
        return dict(ok=False, error='material_key and a positive thickness_mm are required')
    k, k_src = _knobs(manager, 'SEAM-ROLL', SEAM_ROLL_VERSION, SEAM_ROLL)
    W = _num(pocket_w_mm) or k['pocket_w_mm']
    passes, folds = k['passes'], ('offset', 'flat', 'vee', 'under')
    n = len(passes)
    checks = {}
    # radius: each fold at its roll nose radius; the last hem at the stated teardrop radius
    rmin_t, rsrc = _cap(manager, material_key, temper, 'min_radius_t', t)
    radii = {f: k['nose_radius_t'] * t for f in folds}
    radii['vee'] = k['hem_radius_t'] * t
    if rmin_t is None:
        checks['radius'] = dict(verdict='unknown', reason=rsrc)
    else:
        bad = [f for f in folds if radii[f] < rmin_t * t - 1e-9]
        checks['radius'] = dict(verdict='fails' if bad else 'passes', min_radius_mm=round(rmin_t * t, 4),
                                radii_mm={f: round(r, 4) for f, r in radii.items()}, too_tight=bad, source=rsrc,
                                note='a fully closed hem (r = 0) would fail this row; the hem is left as a teardrop')
    # crank: plastic work per pass
    sigma, ssrc = _cap(manager, material_key, temper, 'flow_stress_MPa')
    R = k['roll_dia_mm'] / 2.0
    per_pass, prev = [], dict.fromkeys(folds, 0.0)
    for i, p in enumerate(passes):
        dth = sum(abs(p[f] - prev[f]) for f in folds)
        per_pass.append(dict(stand=i + 1, angles_deg=dict(p), turned_deg=round(dth, 3)))
        prev = p
    if sigma is None:
        checks['crank'] = dict(verdict='unknown', reason='no flow stress row (%s)' % ssrc)
        T_tot = T_max = None
    else:
        m = _eq('eq-origami-plastic-moment-per-width', manager, S=sigma, t=t)    # N mm / mm
        for pp in per_pass:
            pp['roll_torque_Nm'] = round(m * math.radians(pp['turned_deg']) * R / 1000.0, 4)
        T_tot = sum(pp['roll_torque_Nm'] for pp in per_pass)
        T_max = max(pp['roll_torque_Nm'] for pp in per_pass)
        F = T_tot / (k['gear_ratio'] * k['crank_m'])
        checks['crank'] = dict(verdict='fails' if F > HAND_FORCE_LIMIT_N else 'needs-check',
                               lower_bound_force_N=round(F, 2), limit_N=HAND_FORCE_LIMIT_N,
                               roll_torque_total_Nm=round(T_tot, 4), moment_per_width_Nmm_per_mm=round(m, 4),
                               flow_stress_MPa=sigma, source=ssrc, gear_ratio=k['gear_ratio'], crank_m=k['crank_m'],
                               owed='friction, elastic bending and the pass-1 curve: a bench test of the crank torque')
    # shaft torsion
    fy = None
    if manager is not None:
        from materialsScience import material_view as mv
        v = mv.value(manager, k['shaft_material'], 'yieldStrength')
        fy = v['value'] / 1e6 if v and v.get('value') else None
    if T_max is None or fy is None:
        checks['shaft'] = dict(verdict='unknown', reason='no roll torque' if T_max is None else
                               'no yield for %s' % k['shaft_material'])
    else:
        tau = 16 * T_max * 1000.0 / (math.pi * k['shaft_dia_mm'] ** 3)
        checks['shaft'] = dict(verdict='passes' if tau <= fy / math.sqrt(3) else 'fails', tau_MPa=round(tau, 3),
                               limit_MPa=round(fy / math.sqrt(3), 2), shaft_dia_mm=k['shaft_dia_mm'],
                               note='the most loaded stand; the plastic torque only (a lower bound like the crank)')
    # geometry: side plates and roll blanks (profiles cut to the pass angles, not modelled)
    gap = t + k['roll_gap_over_t_mm']
    sp, pw = k['stand_pitch_mm'], k['plate_t_mm']
    L = (n - 1) * sp + 2 * k['plate_end_mm']
    H = 2 * k['roll_dia_mm'] + gap + 2 * k['plate_end_mm']
    yc_lo, yc_hi = k['plate_end_mm'] + R, k['plate_end_mm'] + R + 2 * R + gap
    xs = [k['plate_end_mm'] + i * sp for i in range(n)]
    plate = dict(kind='box', size=[round(L, 4), round(H, 4), pw], origin=[0, 0, 0])
    for x in xs:
        for y in (yc_lo, yc_hi):
            plate = dict(kind='cut', base=plate, tool=dict(kind='cylinder', r=round(k['shaft_dia_mm'] / 2 + 0.1, 4),
                                                           h=pw + 2, origin=[round(x, 4), round(y, 4), -1],
                                                           axis=[0, 0, 1]))
    roll = dict(kind='cut', base=dict(kind='cylinder', r=R, h=k['roll_w_mm'], origin=[0, 0, 0], axis=[0, 0, 1]),
                tool=dict(kind='cylinder', r=k['shaft_dia_mm'] / 2.0, h=k['roll_w_mm'] + 2, origin=[0, 0, -1],
                          axis=[0, 0, 1]))
    blank = 2 * W + 3 / 16.0 * IN
    hsh = sha(dict(v=SEAM_ROLL_VERSION, k=k, m=material_key, tp=temper, t=t, W=W))[:12]
    Ls = _num(sheet_len_mm)
    return dict(ok=True, design='jig:%s' % hsh, strategy='jig:seam-roll-pass-set', knob_set='knobs:SEAM-ROLL@' +
                SEAM_ROLL_VERSION, knob_source=k_src, generator_version=SEAM_ROLL_VERSION,
                basis='own design: pass order and stated angles from US2436383 (expired); allowances NAVEDTRA 14251 / '
                      '14119 (public domain); roll gap and stand pitch after Yang 2023 (CC BY 4.0)',
                parts=dict(side_plate=dict(spec=plate, quantity=2, material=k['plate_material']),
                           roll_blank=dict(spec=roll, quantity=2 * n, material=k['roll_material'],
                                           note='profile cut to the stand\'s pass angles (not modelled)'),
                           shaft=dict(bought=True, dia_mm=k['shaft_dia_mm'], quantity=2 * n),
                           gear_train=dict(bought=True, ratio=k['gear_ratio'], note='couples every stand to the '
                                                                                     'crank (not designed)')),
                design_json=dict(stands=per_pass, roll_gap_mm=round(gap, 4), stand_pitch_mm=sp, roll_dia_mm=2 * R,
                                 pocket_w_mm=round(W, 4), pocket_allowance_mm=round(blank, 4),
                                 flange_mm=round(W - IN / 16.0, 4), frame_len_mm=round(L, 4),
                                 crank_turns=round(Ls / (2 * math.pi * R) * k['gear_ratio'], 2) if Ls else None),
                checks=checks, verdict=min((c['verdict'] for c in checks.values()), key=VERDICTS.index),
                variants=[dict(route='hand', use='crank; the sheet edge fed against the entry guide'),
                          dict(route='machine', use='a motor on the crank shaft (torque: the crank lower bound)')],
                not_covered=['roll profiles (each stand\'s groove to its pass angles)', 'friction and elastic work '
                             '(the crank force is a lower bound)', 'edge stretch / tearing (Dettman: why the offset '
                             'waits for pass 2), springback overbend', 'the gear train and frame stiffness'])
