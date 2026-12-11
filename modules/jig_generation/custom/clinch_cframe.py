"""
@module jig_generation.custom.clinch_cframe

The clinch C-frame (strategy jig:clinch-screw-cframe): a flame-cut steel plate C whose upper arm carries a screw that
drives a round-clinch punch into a die seated in the lower arm (joint-round-clinch, US4459735A, expired). Own design.
MathShape boxes like the other jig generators, named by the hash of the generator version, the knob set and the
geometry. jgn-clinch-1 sizes the frame and the screw; the punch and die are bought tooling (not generated).

Frame: the clinch axis is the z axis (x = y = 0), the sheets lie on the lower arm's top face (z = 0), the gap is
z in [0, g]. The arms run from x = -boss to the web; the web's centroid sits at x = e = throat + h / 2. The plate is
b thick (y in [-b/2, b/2]), the arms and the web are h deep.

Checks:
  joint     the material / temper is allowed for joint-round-clinch (OrigamiJointType row); the stack is within the
            row's stack_mm range; the joining force is the input, else the row's upper bound (assumed, stated).
  screw     axial stress plus the torsion of the thread friction while driving, von Mises (VDI 2230 R8, the same
            check the merge press uses for its rods), against the ISO 898-1 class limit; Euler buckling of the free
            length (gap + stroke) as a fixed-free column (K = 2, conservative).
  torque    ISO 16047: T = F (0.159 P + 0.577 mu d2 + mu_tip D_tip / 2), the tip term at the swivel pad; the hand
            force at the tommy bar = T / lever, against 200 N (D-plw-12); the machine route gets the torque.
  frame     the throat section carries M = F e plus F direct: sigma = F e / Z + F / A <= yield; the opening at the
            clinch axis by Castigliano (bending only): delta = 2 F e^3 / (3 E I) + F e^2 g / (E I) <= the opening
            limit (a knob: it tilts the punch against the die). h is stepped up until both hold, or h_max is reached.
  fatigue   every clinch is a load cycle. enduranceLimitRatio x tensileStrength is a polished-specimen limit: the
            part's limit is lower by surface (flame-cut), size and reliability factors, which are not held. So the
            check never passes on the ratio alone: needs-check, with the combined factor the frame would need
            (peak stress / specimen limit); fails when even the specimen limit is exceeded. With no ratio row it is
            unknown. Either way the frame is not yet shown to survive long-term use.
  opening   g >= stack + punch + die heights + loading clearance (knobs: the tooling is bought, its size not held).
Not covered (named): the punch and die design, the screw's thread wear (PV) over many cycles, the nut thread in the
plate (tapped plate or welded nut), weld design if the C is fabricated rather than cut from one plate.
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.jig_generation_seed import CLINCH_CFRAME, CLINCH_CFRAME_VERSION
from jig_generation.objects.jig._shared import VERDICTS, loads

HAND_FORCE_LIMIT_N = 200.0      # D-plw-12, as material_origami


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        if _g(r, 'name') == 'knobs:CLINCH-CFRAME@' + CLINCH_CFRAME_VERSION:
            k = loads(_g(r, 'knobs_json', '{}'), {})
            if k:
                return dict(CLINCH_CFRAME, **k), 'live JigKnobSet row'
    return dict(CLINCH_CFRAME), 'seed knob set'


def _B(x0, x1, y0, y1, z0, z1):
    return ([round(x0, 4), round(y0, 4), round(z0, 4)], [round(x1, 4), round(y1, 4), round(z1, 4)])


def _worst(vs):
    vs = list(vs)
    return min(vs, key=VERDICTS.index) if vs else 'unknown'


def cframe_section(F, throat, g, b, h, E):
    """throat-section stress (MPa) and opening at the clinch axis (mm) of a solid-plate C, b x h, for force F (N)."""
    e = throat + h / 2.0
    A, Z, I = b * h, b * h * h / 6.0, b * h ** 3 / 12.0
    sigma = F * e / Z + F / A
    delta = 2.0 * F * e ** 3 / (3.0 * E * I) + F * e * e * g / (E * I)
    return dict(e_mm=e, sigma_MPa=sigma, delta_mm=delta, I_mm4=I)


def corner_stress(M, N, R, h, b):
    """inner-fibre stress (MPa) of a curved rectangular bar b x h, inner radius R (mm), under moment M (N mm) and
    direct force N (N): Winkler-Bach, r_n = h / ln(r_o / r_i), e = r_c - r_n, sigma_i = M (r_n - r_i) / (A e r_i)
    + N / A. Tends to M / Z + N / A as R grows."""
    ri, ro = R, R + h
    A = b * h
    rn = h / math.log(ro / ri)
    e = (R + h / 2.0) - rn
    return M * (rn - ri) / (A * e * ri) + N / A


def frame_spec(name, boxes, R, xw0, g, b, holes):
    """the plate C as one solid: boxes, an R fillet in each inner corner (a box less a quarter cylinder), the holes
    cut. Inner corners at (xw0, 0) and (xw0, g)."""
    from mech.custom.assembly_jigs import _fuse, _rows
    base = dict(kind='csg', rows=_rows(name, boxes), shape_ref=name)
    if R and R > 0:
        for zc, z0 in ((R, 0.0), (g - R, g - R)):
            blk = dict(kind='box', size=[R, b, R], origin=[xw0 - R, -b / 2.0, z0])
            cyl = dict(kind='cylinder', r=R, h=b + 2.0, origin=[xw0 - R, -b / 2.0 - 1.0, zc], axis=[0, 1, 0])
            base = dict(kind='fuse', base=base, tool=dict(kind='cut', base=blk, tool=cyl))
    return dict(kind='cut', base=base, tool=_fuse(holes)) if holes else base


def joint_check(manager, material_key, temper, s, joining_force_kN):
    """the joint-round-clinch row check: (check, force kN, error). The force is the input, else the row's upper
    bound (the caller states it as assumed)."""
    from material_origami.custom.origami_checks import _material_entry, _rows as origami_rows
    jt = next((r for r in origami_rows(manager, 'OrigamiJointType') if _g(r, 'name') == 'joint-round-clinch'), None)
    if jt is None:
        return None, None, 'no OrigamiJointType joint-round-clinch row'
    rules = loads(_g(jt, 'geometry_rules_json', '{}'), {})
    me = _material_entry(jt, material_key, temper)
    s_lo, s_hi = (rules.get('stack_mm') or [None, None])[:2]
    f_lo, f_hi = (rules.get('joining_force_kN') or [None, None])[:2]
    Fk = _num(joining_force_kN)
    if Fk is None:
        Fk = f_hi
    vs = ['passes' if me and me.get('allowed') else ('fails' if me else 'unknown')]
    vs.append('unknown' if s_lo is None else ('passes' if s_lo <= s <= s_hi else 'fails'))
    vs.append('unknown' if Fk is None or f_lo is None else ('passes' if f_lo <= Fk <= f_hi else 'needs-check'))
    chk = dict(verdict=_worst(vs), material=material_key, temper=temper,
               allowed=None if me is None else me.get('allowed'), why=(me or {}).get('why', '') if me else
               'material not listed for joint-round-clinch', stack_mm=s, stack_range_mm=[s_lo, s_hi],
               joining_force_kN=Fk, force_range_kN=[f_lo, f_hi], force_source=_g(jt, 'notes') or _g(jt, 'source'),
               force_assumed=False, basis=_g(jt, 'basis_ref'))
    if Fk is None:
        return chk, None, 'no joining force: give joining_force_kN (the joint row holds no range)'
    return chk, Fk, ''


def read_mu(manager, led, label, a, b, lubrication=''):
    """Kinetic friction for a sliding pair -> (mu for driving force, mu for holding): the high and the low bound.
    lubrication names a tribology condition (e.g. 'machine-oil') held on a material against itself; dry otherwise
    (the MechMaterialOption friction rows, one value). A lubricated condition not held is a gap, never the dry value."""
    from mech.custom.beam_strategy_study import read_friction
    if manager is None:
        led.gap(label, 'no manager: no friction rows')
        return None, None
    if not lubrication or lubrication == 'dry':
        mu = read_friction(manager, led, label, a, b, 'mu_kinetic')
        return mu, mu
    from materialsScience import material_view as mv
    v = mv.value(manager, a, 'frictionKineticSelf', condition=lubrication) if a == b else None
    if not v or v.get('condition') != lubrication:
        led.gap(label, 'no %s friction held for %s on %s' % (lubrication, a, b))
        return None, None
    lo, hi = (v['low'], v['high']) if v.get('low') is not None and 'high' in v else (v['value'], v['value'])
    led.read(label, [lo, hi], '-', v.get('basis', ''), v.get('source', ''), material=a, prop='frictionKineticSelf',
             condition=lubrication)
    return float(hi), float(lo)


def frame_checks(manager, led, F, T, g, k, fmat):
    """the plate C under F (N) at throat T, gap g: depth stepped up until stress and opening hold, then fatigue.
    k needs plate_t_mm, h_min_mm, h_max_mm, h_step_mm, opening_max_mm. -> (frame check, fatigue check, h or None,
    section at the depth used or None)."""
    from mech.custom.beam_strategy_study import read_material
    E_f = read_material(manager, led, 'frame', fmat, 'youngsModulus') if manager else led.gap('frame.E', 'no manager')
    fy = read_material(manager, led, 'frame', fmat, 'yieldStrength') if manager else led.gap('frame.fy', 'no manager')
    fu = read_material(manager, led, 'frame', fmat, 'tensileStrength', required=False) if manager else None
    ler = read_material(manager, led, 'frame', fmat, 'enduranceLimitRatio', required=False) if manager else None
    b = k['plate_t_mm']
    R = k.get('corner_r_mm', 0.0) or 0.0
    detail = k.get('fatigue_detail', 'A')                   # the web: plain base metal, no change in geometry
    cdetail = k.get('corner_fatigue_detail', 'C')           # a cut re-entrant corner (FHWA-NHI-16-016 6.3.1.2)

    def category(c, who):
        """(threshold MPa, A MPa^3) of AASHTO detail category c held on the frame material, exact condition only."""
        if manager is None:
            return None
        from materialsScience import material_view as mv
        cond = 'aashto-detail-' + c
        t_ = mv.value(manager, fmat, 'fatigueThreshold', condition=cond)
        a_ = mv.value(manager, fmat, 'fatigueDetailConstant', condition=cond)
        if not (t_ and t_.get('condition') == cond and a_ and a_.get('condition') == cond):
            return None
        th_ = led.read('frame.fatigueThreshold.' + who, t_['value'] / 1e6, 'MPa', t_['basis'], t_['source'],
                       material=fmat, prop='fatigueThreshold', condition=cond)
        return th_, a_['value'] / 1e18                                          # Pa^3 -> MPa^3
    web_cat = category(detail, 'web')
    cor_cat = category(cdetail, 'corner') if R > 0 else None
    # Long-term limits are hard: the depth must hold yield, the opening AND the fatigue thresholds (infinite life)
    # wherever a category is held. A sharp corner (R = 0) has no category: it fails below, whatever the depth.
    h, sec = None, None
    if E_f is not None and fy is not None:
        hh = k['h_min_mm']
        while hh <= k['h_max_mm'] + 1e-9:
            sec = cframe_section(F, T, g, b, hh, E_f)
            sc_ = corner_stress(F * sec['e_mm'], F, R, hh, b) if R > 0 else sec['sigma_MPa']
            fat_ok = ((web_cat is None or sec['sigma_MPa'] <= web_cat[0])
                      and (cor_cat is None or sc_ <= cor_cat[0]))
            if max(sec['sigma_MPa'], sc_) <= fy and sec['delta_mm'] <= k['opening_max_mm'] and fat_ok:
                h = hh
                break
            hh += k['h_step_mm']
    if E_f is None or fy is None:
        frame_c = dict(verdict='unknown', missing=[x for x, v in (('E', E_f), ('yield', fy)) if v is None])
    else:
        hd = h if h is not None else k['h_max_mm']
        sec = cframe_section(F, T, g, b, hd, E_f)
        sec['sigma_corner_MPa'] = corner_stress(F * sec['e_mm'], F, R, hd, b) if R > 0 else None
        frame_c = dict(verdict='passes' if h is not None else 'fails', plate_t_mm=b, depth_mm=hd,
                       corner_r_mm=R, sigma_corner_MPa=None if sec['sigma_corner_MPa'] is None else
                       round(sec['sigma_corner_MPa'], 1),
                       throat_mm=T, gap_mm=g, e_mm=round(sec['e_mm'], 1), sigma_MPa=round(sec['sigma_MPa'], 1),
                       yield_MPa=fy, opening_mm=round(sec['delta_mm'], 4), opening_max_mm=k['opening_max_mm'],
                       reason='' if h is not None else 'no depth up to h_max holds yield, opening and the fatigue '
                                                       'thresholds together',
                       sized_by='yield, opening' + (', fatigue thresholds (web %s%s)' % (
                           detail, ', corner %s' % cdetail if cor_cat else '') if web_cat or cor_cat else ''),
                       model='straight-beam throat section; inner corners as curved bars (Winkler-Bach, the '
                             'web moment F e, conservative); opening by Castigliano, bending only')
    if web_cat is not None:
        th, A_ = web_cat
        web = sec['sigma_MPa']                      # 0 -> sigma at the tension fibre each clinch: range = sigma
        parts_ = dict(web=dict(verdict='passes' if web <= th else 'fails', detail_category=detail,
                               stress_range_MPa=round(web, 1), threshold_MPa=round(th, 1),
                               cycles_to_crack=None if web <= th else round(A_ / web ** 3),
                               note='plain base metal, no change in geometry: category %s applies' % detail))
        sc_ = sec.get('sigma_corner_MPa')
        if sc_ is None:
            parts_['corner'] = dict(verdict='fails', reason='a sharp inner corner (no radius) is a notch: give '
                                                           'corner_r_mm')
        elif cor_cat is None:
            parts_['corner'] = dict(verdict='unknown', stress_range_MPa=round(sc_, 1),
                                    reason='%s holds no AASHTO category %s threshold for the cut corner'
                                           % (fmat, cdetail))
        else:
            thc, Ac = cor_cat
            parts_['corner'] = dict(
                verdict='passes' if sc_ <= thc else 'fails', detail_category=cdetail,
                stress_range_MPa=round(sc_, 1), threshold_MPa=round(thc, 1),
                cycles_to_crack=None if sc_ <= thc else round(Ac / sc_ ** 3),
                note='a radiused re-entrant corner of a cut plate: FHWA-NHI-16-016 6.3.1.2 lists re-entrant '
                     'corners, copes and cuts under category C; the Winkler peak at the corner is compared '
                     '(conservative). The held source states no minimum radius or finish for it.')
        fatigue_c = dict(verdict=_worst(p_['verdict'] for p_ in parts_.values()), detail_category=detail,
                         threshold_MPa=round(th, 1), **parts_,
                         requires='edges flame-cut to the surface finish the category requires (value not held '
                                  'here) or machined; the corner radius cut smooth, no notches; non-weathering steel',
                         model='constant-amplitude fatigue threshold of the AASHTO detail category (infinite life '
                               'below it); finite cycles N = A / S^3 reported above it')
    elif sec is None or fu is None or ler is None:
        fatigue_c = dict(verdict='unknown', reason='%s holds no fatigue detail category %s threshold and no %s: the '
                                                   'frame is not shown to survive repeated clinching (long-term limit)'
                         % (fmat, detail, 'enduranceLimitRatio' if ler is None else 'tensileStrength'))
    else:
        Se = ler * fu                       # a polished rotating-beam specimen's limit, not the part's
        need = sec['sigma_MPa'] / Se
        fatigue_c = dict(verdict='needs-check' if need <= 1 else 'fails',
                         sigma_peak_MPa=round(sec['sigma_MPa'], 1), specimen_endurance_MPa=round(Se, 1),
                         factor_needed=round(need, 3),
                         reason='the ratio row is a specimen endurance limit; the frame passes only if its '
                                'surface x size x reliability factors (not held) are >= factor_needed',
                         model='peak stress against the endurance limit (a 0 -> sigma cycle taken as fully '
                               'reversed)')
    return frame_c, fatigue_c, h, sec


@read_only
def clinch_cframe(manager=None, material_key='', temper='', stack_mm=None, throat_mm=None, joining_force_kN=None,
                  screw_thread='', screw_class='', frame_material='', lever_m=None):
    from mech.custom import fastening as fx
    from mech.custom.assembly_geometry import sha
    from mech.custom.beam_strategy_study import Ledger, read_friction, read_material
    from mech.custom.fastener_classes import class_limit
    from mech_screw.custom.screw_checks import thread_geometry
    s, T = _num(stack_mm), _num(throat_mm)
    if not material_key or not s or s <= 0 or not T or T <= 0:
        return dict(ok=False, error='material_key, stack_mm and throat_mm are required (positive)')
    k, k_src = _knobs(manager)
    assumed = [n for n, v in (('joining_force_kN', joining_force_kN), ('screw_thread', screw_thread),
                              ('screw_class', screw_class), ('frame_material', frame_material), ('lever_m', lever_m))
               if v in (None, '')]
    thread = screw_thread or k['screw_thread']
    cls = screw_class or k['screw_class']
    fmat = frame_material or k['frame_material']
    smat = k['screw_material']
    lev = _num(lever_m) or k['lever_m']
    led = Ledger()
    checks = {}
    joint, Fk, err = joint_check(manager, material_key, temper, s, joining_force_kN)
    if err:
        return dict(ok=False, error=err)
    joint['force_assumed'] = 'joining_force_kN' in assumed
    checks['joint'] = joint
    F = Fk * 1000.0
    # the screw
    tg = thread_geometry(manager, 'thread:%sx%g' % (thread, k['screw_pitch_mm']) if 'x' not in thread else
                         'thread:' + thread)
    if not tg.get('ok'):
        return dict(ok=False, error=tg.get('error'))
    d, P, d3 = tg['d_mm'], tg['pitch_mm'], tg['minor_dia_mm']
    led.read('screw thread', [d, P], 'mm', 'cited', tg['basis'])
    lim = class_limit(str(cls), d)
    lub = k.get('lubrication', '')
    mu_th, _mu_th_lo = read_mu(manager, led, 'mu_thread', smat, smat, lub)
    # the swivel tip bears on its own steel pad, not on the frame
    mu_tip, _ = read_mu(manager, led, 'mu_tip', smat, smat, lub)
    E_s = read_material(manager, led, 'screw', smat, 'youngsModulus') if manager else led.gap('screw.E', 'no manager')
    sc = dict(thread=tg['thread'], class_=cls, d_mm=d, pitch_mm=P)
    if not lim.get('ok') or mu_th is None:
        sc.update(verdict='unknown', missing=[x for x, v in (('class limit', lim.get('ok')), ('mu_thread', mu_th))
                                              if not v])
    else:
        tt = fx.check_screw_tension_tightening(F, d / 1e3, P / 1e3, mu_th, lim['limit_pa'])
        sc.update(verdict='passes' if tt['demand'] <= tt['capacity'] else 'fails',
                  stress_MPa=round(tt['demand'] / 1e6, 1), limit_MPa=round(tt['capacity'] / 1e6, 1),
                  formula=tt['formula'], note='compression while driving: same von Mises magnitude as tension')
    g = k['gap_mm']
    Lf = g + k['stroke_mm']
    if E_s is None:
        sc['buckling'] = dict(verdict='unknown', reason='no Young modulus for %s' % smat)
    else:
        Pcr = math.pi ** 2 * E_s * (math.pi * d3 ** 4 / 64.0) / (2.0 * Lf) ** 2
        sc['buckling'] = dict(verdict='passes' if F <= Pcr else 'fails', critical_N=round(Pcr), free_length_mm=Lf,
                              model='Euler, fixed at the nut, free at the punch (K = 2), minor diameter')
        if sc['verdict'] != 'unknown':
            sc['verdict'] = _worst([sc['verdict'], sc['buckling']['verdict']])
    checks['screw'] = sc
    # torque at the tommy bar
    if mu_th is None or mu_tip is None:
        checks['torque'] = dict(verdict='unknown', missing=[x for x, v in (('mu_thread', mu_th), ('mu_tip', mu_tip))
                                                            if v is None])
        Tq = None
    else:
        tq = fx.torque_from_preload(F, d / 1e3, P / 1e3, mu_th, mu_tip, k['tip_bearing_dia_mm'] / 1e3)
        Tq = tq['value']
        Fh = Tq / lev
        checks['torque'] = dict(verdict='passes' if Fh <= HAND_FORCE_LIMIT_N else 'fails', torque_Nm=round(Tq, 1),
                                hand_force_N=round(Fh, 1), lever_m=lev, limit_N=HAND_FORCE_LIMIT_N,
                                formula=tq['formula'], tip_bearing_dia_mm=k['tip_bearing_dia_mm'])
    frame_c, fatigue_c, h, sec = frame_checks(manager, led, F, T, g, k, fmat)
    checks['frame'], checks['fatigue'] = frame_c, fatigue_c
    b = k['plate_t_mm']
    need = s + k['punch_h_mm'] + k['die_h_mm'] + k['load_clear_mm']
    checks['opening'] = dict(verdict='passes' if g >= need else 'fails', gap_mm=g, needed_mm=need,
                             note='punch and die heights are knobs (bought tooling, size not held)')
    # geometry (stated even when a check fails: the depth tried last)
    hd = h if h is not None else k['h_max_mm']
    e = T + hd / 2.0
    bo = k['boss_mm']
    xw0, xw1 = e - hd / 2.0, e + hd / 2.0
    frame = [_B(-bo, xw1, -b / 2, b / 2, -hd, 0), _B(xw0, xw1, -b / 2, b / 2, 0, g),
             _B(-bo, xw1, -b / 2, b / 2, g, g + hd)]
    holes = [dict(kind='cylinder', r=round(d / 2.0, 4), h=round(hd + 2, 4), origin=[0, 0, round(g - 1, 4)],
                  axis=[0, 0, 1]),
             dict(kind='cylinder', r=round(k['die_seat_dia_mm'] / 2.0, 4), h=round(k['die_seat_depth_mm'] + 1, 4),
                  origin=[0, 0, round(-k['die_seat_depth_mm'], 4)], axis=[0, 0, 1])]
    geo = dict(frame=frame, holes=holes, F=F, thread=tg['thread'])
    hs = sha(dict(v=CLINCH_CFRAME_VERSION, k=k, geo=geo))[:12]
    parts = dict(frame=dict(spec=frame_spec('cc-frame-%s' % hs, frame, k.get('corner_r_mm', 0.0), xw0, g, b, holes),
                            quantity=1, material=fmat,
                            bought='screw %s class %s with a swivel tip; round-clinch punch + die (bought tooling); '
                                   'the screw thread is tapped in the upper arm' % (tg['thread'], cls)))
    verdict = _worst(c['verdict'] for c in checks.values())
    return dict(ok=True, design='jig:%s' % hs, strategy='jig:clinch-screw-cframe',
                knob_set='knobs:CLINCH-CFRAME@' + CLINCH_CFRAME_VERSION, knob_source=k_src,
                generator_version=CLINCH_CFRAME_VERSION, parts=parts, assumed_defaults=assumed,
                design_json=dict(plate_t_mm=b, depth_mm=hd, throat_mm=T, gap_mm=g, boss_mm=bo,
                                 frame_x_mm=[-bo, round(xw1, 2)], frame_z_mm=[-hd, g + hd]),
                routes=dict(hand=dict(route='turn the screw with a tommy bar', torque_Nm=None if Tq is None else
                                      round(Tq, 1), verdict=checks['torque']['verdict']),
                            machine=dict(route='motor + reducer on the screw (not designed)',
                                         torque_Nm=None if Tq is None else round(Tq, 1), force_N=F, verdict='unknown',
                                         why='drive not designed; the torque and force are stated')),
                checks=checks, verdict=verdict, grade=led.grade(), ledger=led.gaps(),
                not_covered=['punch and die design (bought tooling)', 'screw thread wear over many cycles (PV)',
                             'the tapped thread in the plate', 'welds, if the C is fabricated'])
