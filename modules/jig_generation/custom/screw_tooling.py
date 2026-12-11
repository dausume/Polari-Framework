"""
@module jig_generation.custom.screw_tooling

Screw-thread tooling as generated jigs (D-msr-4 make-routes; arc jgn). Own geometry from mech_screw's thread rows;
MathShape specs for the FreeCAD worker, named by the hash of the generator version, the knobs and the geometry.

thread_gauge   a flat centre gauge with a pitch comb (a long-standing workshop tool; own geometry):
               - the comb: n teeth of the thread's BASIC profile at pitch P (depth = depth_factor P, crest flat =
                 flat_factor P, or for a symmetric form with no flat held, P/2 - h tan(a/2)); it nests in the screw's
                 thread to check pitch and form, and grinds / checks the single-point tool;
               - a V notch of the flank angle on the other edge: sets the threading tool square to the work (ELS
                 single-point threading, hand or machine lathe).
               Checks: the smallest feature (crest flat or root gap) >= the knob's makeable minimum, else the gauge
               fails as 'too fine to make'; trapezoidal factors carry D-msr-3's 'unverified' label.
ball_nut_arbor a tube the ball nut is wound onto off the screw end, so the balls stay in the nut (common practice for
               removing / fitting ball nuts). OD = screw root diameter - 2 clearance; length = nut length + margins;
               a stop shoulder at the far end. The root diameter is NOT held for any shaft row (gap): it comes from the
               shaft row when stated, else a measured value passed in, else no design.
split_nut_clip a printed U clip that holds the two halves of the own spring split nut (mech_screw msr-2) pushed
               together onto the spigot against the spring while the nut is threaded onto the screw, then slides off
               (D-msr-4; strategy jig:anti-backlash-nut-preload). Spine along the nut, two jaws over the end faces with
               a slot for the screw. Checks: the hand force to close the halves (the spring at the assembly length) <=
               200 N (D-plw-12); each jaw a cantilever from the spine to the far side of the bore under the spring
               force: stress against the clip material's yield, and the jaw opening 2 delta <= the stated share of the
               assembly overtravel (the halves must stay closed while the threads pick up).
whirling_ring  a lathe-carriage whirling ring for long external threads, after US 4,278,374 (Wolosianski, expired):
               the ring turns eccentric to the work in the same direction at many times its speed (about 50x there; a
               stated knob here), its axis inclined at the thread's helix angle, the depth taken in stages by cutter
               planes one pitch apart, two diametrically opposed cutters per plane. Ring frame: axis z, eccentricity
               along +x, tilt about x; the work axis crosses plane z at (e, z tan(l)) and its section there is an ellipse
               (r along x, r / cos(l) along y). Each plane's tip radius puts the tip at that plane's depth on the line
               through the work axis point [I]; the bore clears the work's outside over the whole ring length.
Not covered (named): gauge wear / flatness, tool relief angles (the gauge sets the included angle only), the balls'
retention on the arbor (fit to the ball size not held), arbor stiffness.
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.objects.jig._shared import loads

from jig_generation.jig_generation_seed import (ARBOR, ARBOR_VERSION, NUT_CLIP, NUT_CLIP_VERSION, THREAD_GAUGE,
                                              THREAD_GAUGE_VERSION, WHIRL, WHIRL_VERSION)


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _rows(manager, cls):
    return list((((getattr(manager, 'objectTables', None) or {}).get(cls)) or {}).values()) if manager else []


def _row(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _knobs(manager, set_name, version, default):
    r = _row(manager, 'JigKnobSet', 'knobs:%s@%s' % (set_name, version))
    k = loads(_g(r, 'knobs_json', '{}'), {}) if r is not None else {}
    return (dict(default, **k), 'live JigKnobSet row') if k else (dict(default), 'seed knob set')


def _poly_area(pts):
    return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))) / 2.0


@read_only
def thread_gauge(manager=None, thread=''):
    from mech.custom.assembly_geometry import sha
    thread = thread or 'thread:Tr8x8'
    size = _row(manager, 'MechThreadSize', thread)
    if size is None:
        return dict(ok=False, error='unknown thread %r (MechThreadSize rows)' % thread)
    form = _row(manager, 'MechThreadForm', _g(size, 'form_ref'))
    P, a = _num(_g(size, 'pitch_mm')), _num(_g(form, 'flank_angle_deg')) if form is not None else None
    kh, kf = (_num(_g(form, 'depth_factor')) or 0.0, _num(_g(form, 'flat_factor')) or 0.0) if form is not None else (0, 0)
    if not P or not a or not kh:
        return dict(ok=False, error='%s: the form %s holds no flank angle / depth (e.g. a ball groove): no comb'
                    % (thread, _g(size, 'form_ref')))
    k, k_src = _knobs(manager, 'THREAD-GAUGE', THREAD_GAUGE_VERSION, THREAD_GAUGE)
    h = kh * P
    ta = math.tan(math.radians(a / 2.0))
    crest = kf * P if kf else P / 2.0 - h * ta              # symmetric about the pitch line when no flat is held
    base = crest + 2 * h * ta
    gap = P - base
    n = max(int(k['min_teeth']), int((k['min_len_mm'] - 2 * k['end_mm']) // P))
    Lg = n * P + 2 * k['end_mm']
    W, dn = k['plate_w_mm'], k['notch_depth_mm']
    pts = [[0.0, 0.0]]
    for i in range(n):                                       # comb teeth hang below y = 0, centred in each pitch
        xc = k['end_mm'] + (i + 0.5) * P
        pts += [[xc - base / 2, 0.0], [xc - crest / 2, -h], [xc + crest / 2, -h], [xc + base / 2, 0.0]]
    xn = Lg - k['notch_from_end_mm']
    hw = dn * ta
    pts += [[Lg, 0.0], [Lg, W], [xn + hw, W], [xn, W - dn], [xn - hw, W], [0.0, W]]
    pts = [[round(x, 5), round(y, 5)] for x, y in pts]
    spec = dict(kind='prism', points=pts, h=k['plate_t_mm'])
    hsh = sha(dict(v=THREAD_GAUGE_VERSION, k=k, pts=pts))[:12]
    smallest = min(crest, gap)
    feat = dict(verdict='passes' if smallest >= k['min_feature_mm'] else 'fails', crest_flat_mm=round(crest, 4),
                root_gap_mm=round(gap, 4), min_feature_mm=k['min_feature_mm'],
                note='' if smallest >= k['min_feature_mm'] else 'too fine to make by %s: use a bought gauge leaf'
                % k['made_by'])
    verified = bool(_g(form, 'factors_verified', False))
    return dict(ok=True, design='jig:%s' % hsh, strategy='jig:els-single-point-threading', thread=thread,
                form=_g(form, 'name'), knob_set='knobs:THREAD-GAUGE@' + THREAD_GAUGE_VERSION, knob_source=k_src,
                generator_version=THREAD_GAUGE_VERSION, material=k['material'],
                parts=dict(gauge=dict(spec=spec, quantity=1)),
                design_json=dict(pitch_mm=P, flank_angle_deg=a, depth_mm=round(h, 4), teeth=n, length_mm=round(Lg, 4),
                                 width_mm=W, notch_included_deg=a, notch_depth_mm=dn,
                                 volume_mm3=round(_poly_area(pts) * k['plate_t_mm'], 3)),
                checks=dict(makeable=feat, form_factors=dict(verdict='passes' if verified else 'unknown',
                                                             note='' if verified else 'form factors unverified (D-msr-3)')),
                verdict=feat['verdict'] if verified or feat['verdict'] == 'fails' else 'unknown',
                variants=[dict(route='hand', use='held against the tool and the screw by hand'),
                          dict(route='machine', use='sets the single-point tool on the ELS lathe (the same gauge)')],
                not_covered=['gauge wear / flatness', 'tool relief angles (the gauge sets the included angle only)'])


@read_only
def ball_nut_arbor(manager=None, nut='', root_dia_mm=None):
    from mech.custom.assembly_geometry import sha
    nut = nut or 'nut:SFU1610'
    nr = _row(manager, 'MechScrewNut', nut)
    if nr is None:
        return dict(ok=False, error='unknown nut %r (MechScrewNut rows)' % nut)
    if _g(nr, 'nut_kind') != 'ball-nut':
        return dict(ok=False, error='%s is not a ball nut' % nut)
    dims = loads(_g(nr, 'dims_json', '{}'), {})
    length = _num(dims.get('height'))
    shaft = next((s for s in _rows(manager, 'MechScrewShaft') if _g(s, 'thread_size_ref') == _g(nr, 'thread_size_ref')
                  and _num(_g(s, 'root_dia_mm'))), None)
    root, root_src = ((_num(_g(shaft, 'root_dia_mm')), 'shaft row %s' % _g(shaft, 'name')) if shaft is not None else
                      (_num(root_dia_mm), 'measured value passed in') if _num(root_dia_mm) else (None, ''))
    if not root or not length:
        return dict(ok=False, verdict='unknown', nut=nut,
                    error='%s not held: measure the screw root diameter and pass root_dia_mm' % (
                        'root diameter' if not root else 'nut length'),
                    gap='ball-screw root diameter: no shaft row states it (D-msr-2 gap)')
    k, k_src = _knobs(manager, 'ARBOR', ARBOR_VERSION, ARBOR)
    od = root - 2 * k['clearance_mm']
    bore = od - 2 * k['wall_mm']
    L = length + 2 * k['margin_mm']
    so = root + k['stop_over_root_mm']
    tube = dict(kind='cylinder', r=round(od / 2, 4), h=round(L, 4), origin=[0, 0, 0], axis=[0, 0, 1])
    stop = dict(kind='cylinder', r=round(so / 2, 4), h=round(k['stop_len_mm'], 4), origin=[0, 0, round(L, 4)],
                axis=[0, 0, 1])
    body = dict(kind='fuse', base=tube, tool=stop)
    if bore >= k['min_bore_mm']:
        hole = dict(kind='cylinder', r=round(bore / 2, 4), h=round(L + k['stop_len_mm'] + 2, 4), origin=[0, 0, -1],
                    axis=[0, 0, 1])
        spec = dict(kind='cut', base=body, tool=hole)
        vol = math.pi / 4 * ((od ** 2 - bore ** 2) * L + (so ** 2 - bore ** 2) * k['stop_len_mm'])
    else:
        spec, bore = body, 0.0
        vol = math.pi / 4 * (od ** 2 * L + so ** 2 * k['stop_len_mm'])
    hsh = sha(dict(v=ARBOR_VERSION, k=k, root=root, length=length))[:12]
    wall = (od - bore) / 2 if bore else od / 2
    checks = dict(clearance=dict(verdict='passes' if od < root else 'fails', od_mm=round(od, 4), root_mm=root),
                  wall=dict(verdict='passes' if wall >= k['min_wall_mm'] else 'fails', wall_mm=round(wall, 4),
                            min_mm=k['min_wall_mm']),
                  covers_nut=dict(verdict='passes' if L >= length else 'fails', arbor_mm=round(L, 3), nut_mm=length))
    from jig_generation.objects.jig._shared import VERDICTS
    return dict(ok=True, design='jig:%s' % hsh, strategy='jig:ball-nut-loading-arbor', nut=nut,
                knob_set='knobs:ARBOR@' + ARBOR_VERSION, knob_source=k_src, generator_version=ARBOR_VERSION,
                material=k['material'], root_source=root_src, parts=dict(arbor=dict(spec=spec, quantity=1)),
                design_json=dict(od_mm=round(od, 4), bore_mm=round(bore, 4), length_mm=round(L, 3),
                                 stop_od_mm=round(so, 3), volume_mm3=round(vol, 3)),
                checks=checks, verdict=min((c['verdict'] for c in checks.values()), key=VERDICTS.index),
                variants=[dict(route='hand', use='butt the arbor to the screw end, wind the nut across by hand'),
                          dict(route='machine', use='the arbor held coaxial on the gantry axis; the screw turned by its '
                                                    'motor winds the nut across (no new drive)')],
                not_covered=['ball retention on the arbor (ball size not held)', 'arbor stiffness'])


@read_only
def split_nut_clip(manager=None, nut='', axial_load_N=None):
    """The assembly clip for the own spring split nut: sized from the nut design (mech_screw split_nut)."""
    from mech.custom.assembly_geometry import sha
    from jig_generation.objects.jig._shared import VERDICTS
    from mech_screw.custom.split_nut import split_nut
    sn = split_nut(manager, nut=nut, axial_load_N=_num(axial_load_N) or 0)
    if not sn.get('ok'):
        return dict(ok=False, error=sn.get('error'))
    k, k_src = _knobs(manager, 'NUT-CLIP', NUT_CLIP_VERSION, NUT_CLIP)
    dj, sp = sn['design_json'], sn['parts']['spring']
    Lh, La, D = dj['half_len_mm'], dj['assembly_gap_mm'], dj['body_od_mm']
    F = sp['rate_N_per_mm'] * (sp['free_mm'] - La)                 # the spring at the assembly length
    Lin = 2 * Lh + La + k['fit_clearance_mm']                       # inside length between the jaws
    a = D + k['spine_gap_mm']                                       # jaw reach: spine to the far side of the body
    b, t = k['clip_w_mm'], k['jaw_t_mm']
    E = fy = None
    src = []
    if manager is not None:
        from materialsScience import material_view as mv
        for key in ('youngsModulus', 'yieldStrength'):
            v = mv.value(manager, k['material'], key)
            if v and v.get('value'):
                src.append('%s %s (%s)' % (k['material'], key, v.get('source', '')))
                if key == 'youngsModulus':
                    E = v['value'] / 1e6
                else:
                    fy = v['value'] / 1e6
    checks = dict(hand=dict(verdict='passes' if F <= k['hand_force_max_N'] else 'fails', force_N=round(F, 2),
                            max_N=k['hand_force_max_N'], note='the spring at the assembly length (D-plw-12 hand limit)'))
    ac = D / 2.0 + k['spine_gap_mm']                                # the spring force acts about the nut axis
    allow = k['opening_share'] * (sn['design_json']['gap_mm'] - La)
    sig = dl = None
    if E is not None and fy is not None:                            # the jaw thickness: the first step that holds
        t = k['jaw_t_mm']
        while True:
            sig = 6 * F * ac / (b * t * t)
            dl = F * ac ** 3 / (3 * E * b * t ** 3 / 12)
            if (sig <= fy and 2 * dl <= allow) or t >= k['jaw_t_max_mm'] - 1e-9:
                break
            t += k['jaw_t_step_mm']
    if fy is None or E is None:
        checks['jaw'] = dict(verdict='unknown', reason='%s holds no %s' % (k['material'], 'yield' if fy is None
                                                                             else 'modulus'))
    else:
        checks['jaw'] = dict(verdict='passes' if sig <= fy and 2 * dl <= allow else 'fails', stress_MPa=round(sig, 3),
                             yield_MPa=round(fy, 2), opening_mm=round(2 * dl, 4), allowed_mm=round(allow, 4),
                             jaw_t_mm=t, load_arm_mm=ac, reach_mm=a,
                             model='two cantilever jaws from the spine, the spring force at the nut axis [I]; the '
                                   'thickness stepped up from the knob until stress and opening hold', sources=src)
    slot = sn['design_json']['thread_d_mm'] + 2 * k['slot_clearance_mm']     # the screw passes the jaws
    # geometry: spine along z at x = -(D/2 + spine_gap) - spine_t; jaws at z in [-t, 0] and [Lin, Lin + t]
    x0 = -(D / 2.0 + k['spine_gap_mm']) - k['spine_t_mm']
    spine = dict(kind='box', size=[k['spine_t_mm'], b, Lin + 2 * t], origin=[round(x0, 4), -b / 2.0, -t])
    jaw = lambda z: dict(kind='box', size=[round(a + k['spine_t_mm'], 4), b, t], origin=[round(x0, 4), -b / 2.0,
                                                                                          round(z, 4)])  # noqa: E731
    body = dict(kind='fuse', base=dict(kind='fuse', base=spine, tool=jaw(-t)), tool=jaw(Lin))
    cut = lambda z: dict(kind='box', size=[round(D / 2.0 + k['spine_gap_mm'] + slot / 2.0 + 1, 4), slot, t + 2],
                         origin=[round(-slot / 2.0, 4), -slot / 2.0, round(z - 1, 4)])  # noqa: E731
    spec = dict(kind='cut', base=dict(kind='cut', base=body, tool=cut(-t)), tool=cut(Lin))
    hsh = sha(dict(v=NUT_CLIP_VERSION, k=k, nut=sn['design'], Lin=Lin))[:12]
    return dict(ok=True, design='jig:%s' % hsh, strategy='jig:anti-backlash-nut-preload', nut=sn['nut'],
                nut_design=sn['design'], knob_set='knobs:NUT-CLIP@' + NUT_CLIP_VERSION, knob_source=k_src,
                generator_version=NUT_CLIP_VERSION, material=k['material'],
                parts=dict(clip=dict(spec=spec, quantity=1)),
                design_json=dict(inside_len_mm=round(Lin, 3), jaw_reach_mm=a, slot_mm=round(slot, 3),
                                 clip_w_mm=b, jaw_t_mm=t, spring_force_N=round(F, 2)),
                checks=checks, verdict=min((c['verdict'] for c in checks.values()), key=VERDICTS.index),
                variants=[dict(route='hand', use='squeeze the halves onto the spigot, slide the clip on, thread the '
                                                 'nut onto the screw end by two turns, slide the clip off'),
                          dict(route='machine', use='none needed: a one-off assembly step')],
                not_covered=['the threads\' phase between the halves (set by the keys and the spigot stop, not '
                             'checked)', 'clip creep (short hold only)'])


def _ellipse_r(r, lam, th):
    """Radius along direction th of the section of a cylinder of radius r inclined by lam about x."""
    return 1.0 / math.sqrt(math.cos(th) ** 2 / r ** 2 + (math.sin(th) * math.cos(lam)) ** 2 / r ** 2)


@read_only
def whirling_ring(manager=None, thread='', work_length_mm=None):
    """The whirling ring for one external thread (MechThreadSize): planes, tip radii, bore, tilt, speeds."""
    from mech.custom.assembly_geometry import sha
    from jig_generation.objects.jig._shared import VERDICTS
    from mech_screw.custom.screw_checks import thread_geometry
    thread = thread or 'thread:Tr8x8'
    tg = thread_geometry(manager, thread)
    if not tg.get('ok') or not tg.get('depth_mm'):
        return dict(ok=False, error=tg.get('error') or tg.get('gap') or '%s holds no basic depth' % thread)
    k, k_src = _knobs(manager, 'WHIRL', WHIRL_VERSION, WHIRL)
    d, P, d2, h, lead = tg['d_mm'], tg['pitch_mm'], tg['pitch_dia_mm'], tg['depth_mm'], tg['lead_mm']
    lam = math.atan(lead / (math.pi * d2))                      # helix angle at the pitch diameter = the ring tilt
    N = max(1, int(math.ceil(h / k['depth_per_plane_mm'] - 1e-9)))
    e, s_, cl = k['eccentricity_mm'], k['bit_mm'], k['bore_clearance_mm']
    Lr = N * P + 2 * k['ring_margin_mm']
    zs = [-(N - 1) * P / 2.0 + i * P for i in range(N)]       # plane positions, symmetric about the ring mid-plane
    planes = []
    for i, z in enumerate(zs):
        depth = h * (i + 1) / N
        ax, ay = e, z * math.tan(lam)
        ei, th = math.hypot(ax, ay), math.atan2(ay, ax)
        r_tip = ei + _ellipse_r(d / 2.0 - depth, lam, th)
        R = d / 2.0 - depth                                     # engagement: tip circle against the work outside
        ro = _ellipse_r(d / 2.0, lam, th)
        c = (r_tip ** 2 + ei ** 2 - ro ** 2) / (2 * r_tip * ei)
        phi = math.acos(max(-1.0, min(1.0, c)))
        planes.append(dict(plane=i + 1, z_mm=round(z, 4), depth_mm=round(depth, 4), tip_radius_mm=round(r_tip, 4),
                           root_radius_mm=round(R, 4), engaged_fraction=round(2 * phi / (2 * math.pi), 4)))
    # bore: clear the work's outside at both ring faces (the axis is farthest from the ring centre there)
    Rb = max(math.hypot(e, zz * math.tan(lam)) + d / (2.0 * math.cos(lam)) for zz in (-Lr / 2.0, Lr / 2.0)) + cl
    Ro = Rb + k['wall_mm']
    checks = {}
    prot = [Rb - p_['tip_radius_mm'] for p_ in planes]
    checks['bits'] = dict(verdict='passes' if min(prot) > 0 and max(prot) <= k['overhang_max_ratio'] * s_ else 'fails',
                          protrusion_mm=[round(x, 3) for x in prot], max_mm=round(k['overhang_max_ratio'] * s_, 3),
                          note='each bit stands out of the bore to its tip radius; overhang held to a stated ratio of '
                               'the bit section')
    eng = max(p_['engaged_fraction'] for p_ in planes)
    checks['interrupted'] = dict(verdict='passes' if eng <= k['engaged_max'] else 'fails', engaged_fraction=eng,
                                 max=k['engaged_max'], note='the share of a ring turn each bit is in the cut')
    n_ring = k['cut_speed_m_min'] * 1000.0 / (2 * math.pi * planes[-1]['tip_radius_mm'])
    n_work = n_ring / k['speed_ratio']
    feed = lead * n_work
    checks['speeds'] = dict(verdict='passes' if n_ring <= k['ring_rpm_max'] else 'fails', ring_rpm=round(n_ring, 1),
                            work_rpm=round(n_work, 3), carriage_mm_min=round(feed, 2), ring_rpm_max=k['ring_rpm_max'],
                            surface_feed_per_bit_mm=round(math.pi * d / (k['speed_ratio'] * 2), 4),
                            note='cutting speed and ratio are stated knobs: no machinability rows are held for the '
                                 'work material, so the speed is not checked against it')
    checks['cutting_force'] = dict(verdict='unknown', reason='no specific cutting energy rows: the bit load and the '
                                                              'ring drive power are not computed')
    L = _num(work_length_mm)
    ring = dict(kind='cut', base=dict(kind='cylinder', r=round(Ro, 4), h=round(Lr, 4), origin=[0, 0, -Lr / 2.0],
                                      axis=[0, 0, 1]),
                tool=dict(kind='cylinder', r=round(Rb, 4), h=round(Lr + 2, 4), origin=[0, 0, -Lr / 2.0 - 1],
                          axis=[0, 0, 1]))
    for p_ in planes:                                           # two bit pockets per plane, through the wall
        for sgn in (1, -1):
            x0 = Rb - 1 if sgn > 0 else -Ro - 1
            ring = dict(kind='cut', base=ring, tool=dict(kind='box', size=[round(Ro - Rb + 2, 4), s_, s_],
                                                         origin=[round(x0, 4), -s_ / 2.0, round(p_['z_mm'] - s_ / 2.0, 4)]))
    hsh = sha(dict(v=WHIRL_VERSION, k=k, thread=thread))[:12]
    return dict(ok=True, design='jig:%s' % hsh, strategy='jig:whirling-ring', thread=thread,
                knob_set='knobs:WHIRL@' + WHIRL_VERSION, knob_source=k_src, generator_version=WHIRL_VERSION,
                basis='own design after US4278374 (Wolosianski): eccentric same-direction ring, axis at the helix angle, '
                      'staged planes one pitch apart, two opposed cutters per plane (expired)',
                parts=dict(ring=dict(spec=ring, quantity=1, material=k['ring_material']),
                           bit=dict(bought=True, section_mm=s_, length_mm=round(Ro - planes[-1]['tip_radius_mm'], 3),
                                    quantity=2 * N, material='bought HSS tool blank, ground to the thread form')),
                design_json=dict(planes=planes, plane_count=N, tilt_deg=round(math.degrees(lam), 4),
                                 eccentricity_mm=e, bore_dia_mm=round(2 * Rb, 4), ring_od_mm=round(2 * Ro, 4),
                                 ring_len_mm=round(Lr, 4),
                                 cut_time_min=round(L / feed, 2) if L and feed else None),
                checks=checks, verdict=min((c['verdict'] for c in checks.values()), key=VERDICTS.index),
                variants=[dict(route='hand', use='carriage fed by hand at the stated rate (slow, uneven finish)'),
                          dict(route='machine', use='carriage synchronised to the work by the electronic leadscrew')],
                not_covered=['the flank profile a straight-sided bit generates when tilted (interference not checked)',
                             'cutting force, ring drive power, bearing loads (no cutting-energy rows)',
                             'the ring bearing housing on the cross slide (bought / not designed)'])
