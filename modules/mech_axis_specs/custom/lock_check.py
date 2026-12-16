"""
@module mech_axis_specs.custom.lock_check

mas-lock-check: one MechLockDesign against the load its spec asks it to hold (arc mas-7, D-mas-9 / D-mas-10).

Policy only (every formula is an equation row in axis_equations):
- hold load: the largest m g sin(incline) + process force over the spec's ranges (or the design's hold_load_N);
- material strength from the MechMaterialOption rows (composition.custom.data_refs.material_prop), with its
  provenance: a 'textbook-prior' value is used but named as a gap, and the proof test adds a coupon test;
- a week-long continuous hold (long-term limits are hard): ductile metals at room temperature below yield / SF are
  taken as not creeping; any other material (polymers, wood, elastomers) is 'unknown' until creep data is held;
- fail-safe (D-mas-10): a lock that does not hold by itself must be spring-engaged, else it fails;
- a spring-engaged lock on an inclined axis may have to catch a falling load: the drop energy over its engagement
  pitch is derived (or, behind a passive speed limiter, the energy at the limited speed, D-mas-14); with a catch
  stiffness the peak catch force is derived and compared with the lock's weakest strength (mas-7b), and the drop
  test proves it; without one the catch stays unknown.
mas-7b adds the hook (Winkler-Bach curved beam), the spring-applied brake (n mu F R / r), the wedge / cam grip
(self-tightening margin mu / tan(alpha), contact crush n mu sigma A) and the screw's nut thread shear.
"""
import itertools
import json
import math

from mech_axis_specs.custom.axis_derive import G, _all, _find, _g, _num, _rng, persist
from mech_axis_specs.custom.axis_equations import eq
from mech_axis_specs.objects.axis._shared import PROV, WEEK_H, loads, worst


def _prop(manager, ref, key):
    try:
        from composition.custom.data_refs import material_prop
        return material_prop(manager, ref, key)
    except Exception:  # noqa: BLE001 - composition gated off: the property is unknown
        return None, ''


def _material(manager, ref, gaps):
    """(yield MPa or None, is ductile metal, provenance)"""
    if not ref:
        gaps.append('no material named')
        return None, False, ''
    y, prov = _prop(manager, ref, 'yield_mpa')
    y = _num(y)
    if y is None or y <= 0:
        gaps.append('%s holds no yield strength (brittle or not held)' % ref)
        y = None
    elif prov in ('textbook-prior', 'plan-knob'):
        gaps.append('%s yield %g MPa is a %s value: confirm with a coupon test' % (ref, y, prov))
    fc, _p = _prop(manager, ref, 'fatigue_class')
    return y, str(fc or '').startswith('ductile'), prov


def _pair_mu(manager, a, b, gaps):
    """dry kinetic friction of material a on b, either way round"""
    for x, y in ((a, b), (b, a)):
        fj, _p = _prop(manager, x, 'friction_json')
        pair = (fj or {}).get(y) if isinstance(fj, dict) else None
        mu = _num((pair or {}).get('mu_kinetic'))
        if mu is not None:
            return mu, (pair or {}).get('basis', '')
    gaps.append('no friction held for %s on %s' % (a, b))
    return None, ''


def _check(name, capacity, need, sf, basis):
    if capacity is None:
        return dict(check=name, status='unknown', needed_N=round(need, 3), why=basis)
    m = capacity / need if need > 0 else float('inf')
    return dict(check=name, needed_N=round(need, 3), capacity_N=round(capacity, 3),
                margin=round(m, 3) if math.isfinite(m) else None, status='derived-ok' if m >= sf else 'fails',
                basis=basis)


#: hold_load's answer when the hold load is stated but no spec gives the falling mass and incline
FALL_UNKNOWN = 'unknown'


def hold_load(manager, design, gaps):
    given = _num(_g(design, 'hold_load_N'))
    spec = _find(manager, 'MechMotionSpec', _g(design, 'spec_ref'))
    if given is not None and given > 0:
        # a stated hold load sets the static checks; the falling-load catch still needs the moving mass and incline,
        # from the spec when there is one, else it is unknown - never left out (review 2026-12-15)
        if spec is not None:
            _lo, m_hi = _rng(_g(spec, 'mass_kg_json'), 'moving mass', gaps, zero_ok=False)
            if m_hi is not None:
                return given, (m_hi, math.sin(math.radians(_num(_g(spec, 'incline_deg'), 0.0)))), None
        return given, FALL_UNKNOWN, None
    if spec is None:
        return None, None, 'no MechMotionSpec %r and no hold_load_N' % _g(design, 'spec_ref')
    m_lo, m_hi = _rng(_g(spec, 'mass_kg_json'), 'moving mass', gaps, zero_ok=False)
    if m_hi is None:
        return None, None, 'the spec has no moving mass range'
    f_lo, f_hi = _rng(_g(spec, 'process_force_N_json'), 'process force', gaps)
    s = math.sin(math.radians(_num(_g(spec, 'incline_deg'), 0.0)))
    f = max(abs(eq('eq-mech-axis-hold-force', manager, m=m, g=G, s=s, F=pf))
            for m, pf in itertools.product((m_lo, m_hi), (f_lo, f_hi)))
    return f, (m_hi, s), None


def lock_check(manager, lock='', **_):
    d = _find(manager, 'MechLockDesign', lock)
    if d is None:
        return dict(ok=False, status=404, knob='lock', error='no MechLockDesign %r' % lock)
    kind = _find(manager, 'MechLockKind', _g(d, 'kind_ref'))
    if kind is None:
        return dict(ok=False, status=422, knob='lock', error='%s names no MechLockKind (%r)' % (lock, _g(d, 'kind_ref')))
    gaps = []
    need, fall, refusal = hold_load(manager, d, gaps)
    if refusal:
        return dict(ok=False, status=422, knob='lock', error=refusal)
    sf = _num(_g(d, 'safety_factor'), 2.0) or 2.0
    geo = loads(_g(d, 'geometry_json'), {}) or {}
    k = _g(kind, 'name')
    checks = []
    missing = [x for x in loads(_g(kind, 'geometry_keys_json'), []) or [] if _num(geo.get(x)) is None]
    if missing:
        return dict(ok=False, status=422, knob='geometry_json', error='%s needs %s' % (k, missing))
    y, ductile, _p = _material(manager, _g(d, 'material_ref'), gaps)
    ys, ductile_s, _ps = (None, True, '')
    if _g(d, 'seat_material_ref'):
        ys, ductile_s, _ps = _material(manager, _g(d, 'seat_material_ref'), gaps)
    tau = eq('eq-mech-shear-yield-von-mises', manager, sigma=y) if y else None
    pitch_mm = None

    if k == 'mas-lock-pin-index':
        n, q, dia, t = (geo[x] for x in ('pins', 'shear_planes', 'pin_d_mm', 'seat_thickness_mm'))
        pitch_mm = _num(geo.get('hole_pitch_mm'))
        checks.append(_check('pin shear', eq('eq-mech-pin-shear-capacity', manager, n=n, q=q, d=dia, tau=tau)
                             if tau else None, need, sf, 'eq-mech-pin-shear-capacity, tau = yield / sqrt(3)'))
        checks.append(_check('seat bearing', eq('eq-mech-pin-bearing-capacity', manager, n=n, D=dia, t=t, sigma=ys)
                             if ys else None, need, sf, 'eq-mech-pin-bearing-capacity at the seat yield'))
        if int(q) == 1:
            e = _num(geo.get('arm_mm'))
            checks.append(_check('pin bending (single shear)',
                                 eq('eq-mech-pin-bending-capacity', manager, n=n, d=dia, sigma=y, e=e)
                                 if (y and e) else None, need, sf, 'eq-mech-pin-bending-capacity; needs arm_mm'))
    elif k == 'mas-lock-pawl-ratchet':
        n, b, t, h = (geo[x] for x in ('teeth_engaged', 'face_width_mm', 'tooth_root_mm', 'tooth_height_mm'))
        pitch_mm = _num(geo.get('tooth_pitch_mm'))
        taus = eq('eq-mech-shear-yield-von-mises', manager, sigma=ys) if ys else None
        checks.append(_check('ratchet tooth bending', eq('eq-mech-tooth-bending-capacity', manager, n=n, sigma=ys,
                                                         b=b, t=t, h=h) if ys else None, need, sf,
                             'eq-mech-tooth-bending-capacity on the ratchet (seat) material'))
        checks.append(_check('ratchet tooth shear', eq('eq-mech-tooth-shear-capacity', manager, n=n, tau=taus, b=b,
                                                       t=t) if taus else None, need, sf,
                             'eq-mech-tooth-shear-capacity'))
        pt, ph = _num(geo.get('pawl_tip_root_mm')), _num(geo.get('pawl_tip_height_mm'))
        checks.append(_check('pawl tip bending', eq('eq-mech-tooth-bending-capacity', manager, n=1, sigma=y, b=b,
                                                    t=pt, h=ph) if (y and pt and ph) else None, need, sf,
                             'eq-mech-tooth-bending-capacity on the pawl; needs pawl_tip_root_mm / _height_mm'))
        pd, pq = _num(geo.get('pivot_d_mm')), _num(geo.get('pivot_planes'), 2)
        pm, _pd, _pp = _material(manager, geo.get('pivot_material') or 'steel_carbon', gaps)
        ptau = eq('eq-mech-shear-yield-von-mises', manager, sigma=pm) if pm else None
        checks.append(_check('pawl pivot pin shear', eq('eq-mech-pin-shear-capacity', manager, n=1, q=pq, d=pd,
                                                        tau=ptau) if (pd and ptau) else None, need, sf,
                             'eq-mech-pin-shear-capacity; needs pivot_d_mm'))
    elif k == 'mas-lock-self-locking-screw':
        lead, dm = geo['lead_mm'], geo['mean_d_mm']
        alpha = math.radians(_num(geo.get('flank_half_angle_deg'), 15.0))
        fj, prov = _prop(manager, _g(d, 'seat_material_ref'), 'friction_json')
        pair = (fj or {}).get(_g(d, 'material_ref')) if isinstance(fj, dict) else None
        mu = _num((pair or {}).get('mu_kinetic'))
        tl = eq('eq-mech-screw-lead-tangent', manager, L=lead, D=dm)
        if mu is None:
            checks.append(dict(check='self-locking', status='unknown',
                               why='no friction held for %s on %s' % (_g(d, 'seat_material_ref'),
                                                                      _g(d, 'material_ref'))))
        else:
            mg = eq('eq-mech-screw-self-lock-margin', manager, mu=mu, alpha=alpha, t=tl)
            checks.append(dict(check='self-locking: mu\' / tan(lead angle) >= %g' % sf, tan_lead=round(tl, 4),
                               mu=mu, margin=round(mg, 3), status='derived-ok' if mg >= sf else 'fails',
                               basis='eq-mech-screw-self-lock-margin with the dry kinetic friction of the pair '
                                     '(%s)' % (pair or {}).get('basis', prov)))
            gaps.append('dry friction used: a lubricated thread has less, so test with the lubricant it will run '
                        'with; vibration lowers it further')
        nl, dmaj = _num(geo.get('nut_length_mm')), _num(geo.get('major_d_mm'))
        dmin = _num(geo.get('minor_d_mm'))
        f = _num(geo.get('thread_width_fraction'), 0.5)
        taus = eq('eq-mech-shear-yield-von-mises', manager, sigma=ys) if ys else None
        checks.append(_check('nut thread strip (shear at the screw major diameter)',
                             eq('eq-mech-thread-strip-capacity', manager, D=dmaj, L=nl, f=f, tau=taus)
                             if (nl and dmaj and taus) else None, need, sf,
                             'eq-mech-thread-strip-capacity on the nut material; needs nut_length_mm, major_d_mm'))
        checks.append(_check('screw thread strip (shear at the screw minor diameter)',
                             eq('eq-mech-thread-strip-capacity', manager, D=dmin, L=nl, f=f, tau=tau)
                             if (nl and dmin and tau) else None, need, sf,
                             'eq-mech-thread-strip-capacity on the screw material; needs minor_d_mm'))
        if nl and 'thread_width_fraction' not in geo:
            gaps.append('thread width fraction 0.5 at the shear diameter (a trapezoidal thread has about 0.63: '
                        'conservative)')
        gaps.append('flank wear (bearing pressure x sliding speed) is not checked: a holding screw barely moves')
    elif k == 'mas-lock-hook':
        n, ri, h, b = (geo[x] for x in ('hooks', 'inner_radius_mm', 'section_depth_mm', 'section_width_mm'))
        ro, c = ri + h, ri + h / 2.0
        rn = eq('eq-mech-curved-beam-neutral-radius-rect', manager, h=h, R=ro, r=ri)
        one = eq('eq-mech-hook-capacity-curved-beam', manager, sigma=y, A=h * b, c=c, q=rn, r=ri, z=c - rn) if y \
            else None
        checks.append(dict(_check('hook inner-fibre yield (curved beam)', n * one if one else None, need, sf,
                                  'eq-mech-curved-beam-neutral-radius-rect + eq-mech-hook-capacity-curved-beam, '
                                  'rectangular section, load through the centre of curvature'),
                           neutral_radius_mm=round(rn, 3)))
        bd = _num(geo.get('bar_d_mm'))
        checks.append(_check('bar bearing under the hook', eq('eq-mech-pin-bearing-capacity', manager, n=n, D=bd,
                                                              t=b, sigma=ys) if (bd and ys) else None, need, sf,
                             'eq-mech-pin-bearing-capacity of the hook face on the bar; needs bar_d_mm and a seat '
                             'material'))
        gaps.append('the bar\'s own bending between its supports is the bar\'s check, not the hook\'s')
    elif k == 'mas-lock-spring-brake':
        n, fs, reff, rl = (geo[x] for x in ('friction_faces', 'spring_force_N', 'friction_radius_mm',
                                            'load_radius_mm'))
        mu, basis = _pair_mu(manager, _g(d, 'material_ref'), _g(d, 'seat_material_ref'), gaps)
        checks.append(_check('brake holding force at the load radius',
                             eq('eq-mech-brake-holding-force', manager, n=n, mu=mu, F=fs, R=reff, r=rl)
                             if mu is not None else None, need, sf,
                             'eq-mech-brake-holding-force with the dry kinetic friction of lining on disc (%s)'
                             % basis))
        gaps.append('friction falls with oil, water or heat: keep the lining dry and shielded; the holding test '
                    'runs with the lining as installed')
        gaps.append('spring relaxation and lining compression set lower the clamp force over time: re-test the '
                    'holding force after the week-long hold')
        checks.append(dict(check='lining wear per emergency stop', status='unknown',
                           why='no wear rate held for the lining material: count stops, inspect the lining'))
    elif k == 'mas-lock-wedge-cam':
        n, ang, area = (geo[x] for x in ('gripping_faces', 'wedge_angle_deg', 'contact_area_mm2'))
        mu, basis = _pair_mu(manager, _g(d, 'material_ref'), _g(d, 'seat_material_ref'), gaps)
        if mu is None:
            checks.append(dict(check='self-tightening', status='unknown', why='no friction for the pair'))
        else:
            mg = eq('eq-mech-wedge-self-lock-margin', manager, mu=mu, alpha=math.radians(ang))
            checks.append(dict(check='self-tightening: mu / tan(angle) >= %g' % sf, mu=mu, margin=round(mg, 3),
                               status='derived-ok' if mg >= sf else 'fails',
                               basis='eq-mech-wedge-self-lock-margin (%s); the back face is taken as rolling or '
                                     'much lower friction' % basis))
        soft = min([v for v in (y, ys) if v] or [0]) or None
        checks.append(_check('contact crush (softer face at yield)',
                             eq('eq-mech-friction-grip-crush-capacity', manager, n=n, mu=mu, sigma=soft, A=area)
                             if (mu is not None and soft) else None, need, sf,
                             'eq-mech-friction-grip-crush-capacity'))
        gaps.append('a self-tightening grip can jam: the release force is proven by test, not derived')
    else:
        checks.append(dict(check='strength', status='unknown', why='derivation owed for %s' % k))

    # fail-safe (D-mas-10)
    holds_itself = k == 'mas-lock-self-locking-screw'
    if not holds_itself:
        checks.append(dict(check='fail-safe: spring-engaged, power to release',
                           status='derived-ok' if _g(d, 'spring_engaged') in (True, 'true', 'True', 1) else 'fails',
                           basis='D-mas-10'))
    # week-long hold (long-term limits are hard)
    load_bearing = [(_g(d, 'material_ref'), ductile)] + ([(_g(d, 'seat_material_ref'), ductile_s)]
                                                         if _g(d, 'seat_material_ref') else [])
    creepy = [ref for ref, duct in load_bearing if not duct]
    checks.append(dict(check='one-week continuous hold (creep)',
                       status='unknown' if creepy else 'derived-ok',
                       why=('no creep data held for %s: a polymer / wood / elastomer under a held load creeps'
                            % creepy) if creepy else 'ductile metals at room temperature below yield / SF'))
    # catching a falling load
    drop = None
    if k in ('mas-lock-hook', 'mas-lock-spring-brake', 'mas-lock-wedge-cam'):
        pitch_mm = _num(geo.get('engagement_travel_mm'))
    if fall == FALL_UNKNOWN and not holds_itself:
        checks.append(dict(check='catch a falling load', status='unknown',
                           why='hold_load_N is stated but no MechMotionSpec gives the moving mass and incline: '
                               'name spec_ref to check the catch'))
    elif fall and fall[1] > 0 and not holds_itself:
        if pitch_mm:
            w = fall[0] * G * fall[1]
            free = eq('eq-mech-drop-energy', manager, m=fall[0], g=G, d=pitch_mm / 1000.0)
            vlim = _num(geo.get('limiter_speed_mm_s'))
            drop = eq('eq-mech-catch-energy-limited', manager, m=fall[0], v=vlim / 1000.0, g=G, s=0.0) \
                if vlim else free
            row = dict(check='catch a falling load (fail-safe engagement)', drop_mm=pitch_mm,
                       free_drop_energy_J=round(free, 3), contact_energy_J=round(drop, 3),
                       limited_by=('passive speed limiter at %g mm/s (D-mas-14)' % vlim) if vlim else
                       'nothing: a free drop over one engagement pitch')
            kc = _num(geo.get('catch_stiffness_N_per_mm'))
            caps = [c['capacity_N'] for c in checks if c.get('capacity_N') is not None]
            if kc and caps:
                peak = eq('eq-mech-catch-peak-force', manager, w=w, k=kc * 1000.0, E=drop)
                m_ = min(caps) / peak
                row.update(catch_stiffness_N_per_mm=kc, peak_force_N=round(peak, 3), weakest_capacity_N=min(caps),
                           margin=round(m_, 3), status='derived-ok' if m_ >= sf else 'fails',
                           basis='eq-mech-catch-peak-force against the weakest derived strength; a drop test '
                                 'proves it')
                if not vlim:
                    gaps.append('no passive speed limiter: the catch is a free drop (D-mas-14 asks for one)')
            else:
                row.update(status='unknown', why='the catch force needs catch_stiffness_N_per_mm (lock + absorber '
                                                 'in series) and a derived strength; else a drop test')
            checks.append(row)
        else:
            checks.append(dict(check='catch a falling load', status='unknown',
                               why='no engagement travel given (hole_pitch_mm / tooth_pitch_mm / '
                                   'engagement_travel_mm)'))
    gaps = list(dict.fromkeys(gaps))
    status = worst([c['status'] for c in checks])
    proof = dict(static=dict(what='hold %g x the hold load for 10 min' % sf, load_N=round(sf * need, 3),
                             pass_=['no permanent set', 'releases freely']),
                 endurance=dict(what='hold the full load continuously', duration_h=WEEK_H,
                                pass_=['no creep movement beyond what the axis allows'], record=['creep movement']),
                 coupon=dict(what='tensile coupons of each load-bearing material as built (printed: in the print '
                                  'orientation of the part)', record=['yield'])
                 if any('coupon' in g for g in gaps) else None)
    if drop is not None:
        proof['drop'] = dict(what='release the max mass onto the lock from one engagement pitch, at the limited '
                                  'speed if a limiter is fitted', contact_energy_J=round(drop, 3),
                             repeats=10, pass_=['holds every time', 'no permanent set'])
    res = dict(lock=lock, kind=k, hold_load_N=round(need, 3), safety_factor=sf, checks=checks, gaps=gaps,
               proof_test=proof, status=status)
    if isinstance(d, dict):
        d.update(status=status, result_json=json.dumps(res, sort_keys=True))
    else:
        d.status = status
        d.result_json = json.dumps(res, sort_keys=True)
    persist(manager, 'mas-lock-check %s' % lock)
    return dict(ok=True, **res)
