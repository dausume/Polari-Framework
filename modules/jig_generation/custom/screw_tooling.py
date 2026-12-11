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
Not covered (named): gauge wear / flatness, tool relief angles (the gauge sets the included angle only), the balls'
retention on the arbor (fit to the ball size not held), arbor stiffness.
"""
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.objects.jig._shared import loads

from jig_generation.jig_generation_seed import ARBOR, ARBOR_VERSION, THREAD_GAUGE, THREAD_GAUGE_VERSION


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
