"""
@module motors.custom.axf_assembly

Can each axial-flux design actually be put together? (arc gdt / axf, the start of "every motor assembles"). A design
answers only from its params' 'mechanical' block (what its drawings show); a design without one is UNKNOWN with the
list of what an assembly needs, never assumed buildable.

Checks, each with a verdict (passes / fails / unknown) and the numbers:
  completeness        shaft, bearings, bearing seat, axial retention, rotor mount, rotor, stator, casing, and the
                      axial arrangement (the order of parts along the shaft)
  bearing_on_shaft    IS 5692 bearing bore on the shaft's class (tolerancing); no class stated -> unknown, and the
                      fit a mech catalog 12 mm h6 rod would give is shown as a candidate, not applied
  bearing_in_seat     IS 5692 bearing OD in the seat, the seat held to each manufacturing level's tolerance
  rotor_on_shaft      the rotor plate bores (steel, printed) on the shaft
  rotor_in_casing     radial room between the rotor OD and the casing bore, each held to the level
  collar_in_stator    radial room between the collar OD and the stator bore
  magnets_on_rotor    the magnet circle inside the rotor disc
  gap_setting         with set-screw collars the air gap is SET at assembly, not stacked from part thicknesses: what
                      then decides it (setting gauge, rotor axial runout, bearing axial play, stator flatness) and
                      which of those are known
"""
import json

COLLAR_KINDS = ('set-screw-collar', 'clamp-collar')

from motors.custom.axf_levels import LEVELS, level_tolerance

NEEDED = ('shaft', 'bearings', 'bearing_seat', 'axial_retention', 'rotor_mount', 'rotor', 'stator', 'casing')
CANDIDATE_SHAFT = ('rod-12-L300', 'h6')   # mech catalog: family 'rod', standard 'ISO 286 h6'


def _tol():
    try:
        from tolerancing.custom import iso286, iso492
        return iso286, iso492
    except ImportError:
        return None, None


def _check(name, verdict, why, **kw):
    return dict(check=name, verdict=verdict, why=why, **kw)


def _fit(hole_lo, hole_hi, shaft_lo, shaft_hi):
    cmin, cmax = round(hole_lo - shaft_hi, 4), round(hole_hi - shaft_lo, 4)
    kind = 'clearance' if cmin >= 0 else 'interference' if cmax <= 0 else 'transition'
    return dict(min_clearance_mm=cmin, max_clearance_mm=cmax, kind=kind)


def _levels(manager):
    out = []
    for key, cap, label in LEVELS:
        t, lim = level_tolerance(manager, cap)
        out.append((key, label, t, (lim or {}).get('basis') if lim else 'no limit row'))
    return out


def _abutment(designation):
    try:
        from tolerancing.custom.bearing_abutment import abutment
    except ImportError:
        return None
    return abutment(designation)


def shoulder_suggestion(br, ab, lev):
    """The housing shoulder an H7 (slip-fit) seat needs: bore <= Da max at the worst print, clear of the rotating
    inner ring. A knob, shown with each number's source."""
    if not ab:
        return dict(verdict='unknown', why='no maker abutment data for %s' % br.get('designation'))
    clear, clear_basis = (br['inner_land_d_mm'], 'the bearing model\'s inner ring land') if br.get(
        'inner_land_d_mm') else (ab['da_max_tightest_mm'], 'the makers\' da max') if ab.get('da_max_tightest_mm') \
        else (None, '')
    rows = []
    for k, _l, t, basis in lev:
        if t is None:
            rows.append(dict(level=k, verdict='unknown', why='level tolerance %s' % basis))
            continue
        bore = round(ab['Da_max_mm'] - t, 4)
        lo = round(bore - t, 4)
        ok = clear is not None and lo > clear
        rows.append(dict(level=k, shoulder_bore_mm=bore, bore_min_mm=lo, verdict='passes' if ok else 'unknown' if
                         clear is None else 'fails',
                         why='print %g +/- %g: bears on the outer ring (<= Da max %g) and clears %s %s' % (
                             bore, t, ab['Da_max_mm'], clear_basis, clear)))
    return dict(rows=rows, Da_max_mm=ab['Da_max_mm'], fillet='the seat\'s inner corner radius must be <= ra max %g '
                '(%s); a printed corner radius is not measured' % (ab['ra_max_mm'], ', '.join(ab['sources'])),
                sources=ab['sources'])


def seat_option(o, D, outer, lev, iso286, br=None, ab=None):
    """One bearing-seat design option evaluated on its own (a knob: shown, never applied)."""
    od_lo, od_hi = outer['mean_od_min_mm'], outer['mean_od_max_mm']
    key = o.get('key')
    if key == 'ream-h7' or o.get('tolerance_class'):
        cls = o.get('tolerance_class') or 'H7'
        h = iso286.limits(D, cls)
        f = _fit(h['min_mm'], h['max_mm'], od_lo, od_hi)
        pilots = [dict(level=k, pilot_mm=round(h['min_mm'] - t, 4), stock_max_mm=round(h['max_mm'] - (h['min_mm']
                       - 2 * t), 4)) for k, _l, t, _b in lev if t is not None]
        radial = 'passes' if f['kind'] == 'clearance' else 'fails'
        axial = 'passes' if o.get('axial_stop') else 'fails'
        v = 'fails' if 'fails' in (radial, axial) else 'unknown'
        sh = None if o.get('axial_stop') else shoulder_suggestion(br or {}, ab, lev)
        return dict(key=key, verdict=v, fit=f, pilots=pilots, radial=radial, axial=axial, shoulder_suggestion=sh,
                    why='%g %s (IS 919-1 %.3f .. %.3f): %s %+.3f .. %+.3f mm; printed undersize by the level tolerance '
                        'so the reamer always cuts; axial: %s; how well a reamed print holds %s is not measured' % (
                            D, cls, h['min_mm'], h['max_mm'], f['kind'], f['min_clearance_mm'], f['max_clearance_mm'],
                            o.get('axial_stop') or 'no stop - %s; the outboard collars push each bearing inward, so '
                            'each plate needs a shoulder on its inner face' % o.get('axial_stop_note', 'none'), cls))
    if key == 'retaining-compound' or o.get('max_bond_gap_mm'):
        g = float(o['max_bond_gap_mm'])
        cases = []
        for k, _l, t, basis in lev:
            if t is None:
                cases.append(dict(level=k, verdict='unknown', why='level tolerance %s' % basis))
                continue
            bore = round(od_hi + t, 4)                       # the smallest printed bore still clears the largest OD
            gap = round((bore + t - od_lo) / 2, 4)
            cases.append(dict(level=k, bore_mm=bore, max_radial_gap_mm=gap,
                              verdict='passes' if gap <= g else 'fails',
                              why='print %g +/- %g: clearance always; radial bondline up to %.3f vs %g' % (
                                  bore, t, gap, g)))
        vv = {c['verdict'] for c in cases}
        gapv = 'fails' if 'fails' in vv else 'unknown' if 'unknown' in vv else 'passes'
        v = 'fails' if gapv == 'fails' else 'unknown'
        return dict(key=key, verdict=v, gap=gapv, cases=cases,
                    why='%s, bond gap up to %g mm (%s): %s at the levels that print it; not passed outright: %s' % (
                        o.get('compound'), g, o.get('gap_basis'), gapv, o.get('plastics')))
    return dict(key=key, verdict='unknown', why='an option this check does not know how to evaluate')


def collar_face_check(ret, br, sh, ab):
    """An outboard collar's face must bear on the inner ring only: at least da min across, and clear of the stationary
    parts - the outer ring bore (the bearing's own model) and, on a sealed bearing, the seal (the makers' da max)."""
    cod, d = ret.get('collar_od_mm'), sh.get('d_mm') or br.get('d_mm')
    sp = ret.get('spacer') or {}
    if sp.get('od_mm'):
        cod = sp['od_mm']                                  # the face that touches the bearing is the spacer's
    if not ab:
        return _check('collar_on_inner_ring', 'unknown', 'no maker abutment data for %s' % br.get('designation'))
    if not cod:
        return _check('collar_on_inner_ring', 'unknown', 'the collar OD is not stated (%s)' % ret.get('source', ''))
    limits = []
    if br.get('outer_ring_id_mm'):
        limits.append((br['outer_ring_id_mm'], 'the outer ring bore (the bearing model, %s)' % br.get('sealing', '')))
    if ab.get('da_max_tightest_mm') and 'open' not in (br.get('sealing') or ''):
        limits.append((ab['da_max_tightest_mm'], 'the makers\' da max on a sealed %s' % br.get('designation')))
    if not limits:
        return _check('collar_on_inner_ring', 'unknown', 'neither the bearing\'s ring bore nor a da max is known')
    lim, lim_why = min(limits)
    his = [x for x in (ab.get('da_max_tightest_mm'), br.get('inner_land_d_mm')) if x]
    sp_hi = min(his) if his else lim
    spacer = dict(bore_mm=d, od_range_mm=[ab['da_min_mm'], sp_hi],
                  od_mm=round((ab['da_min_mm'] + sp_hi) / 2.0 * 2) / 2.0,
                  why='bore = the shaft; OD between da min %g and %g (%s) - bears on the inner ring of an open or a '
                      'sealed %s' % (ab['da_min_mm'], sp_hi, 'the makers\' tightest da max' if ab.get(
                          'da_max_tightest_mm') else 'the inner ring land', br.get('designation')))
    face = 'spacer (OD %g, between collar and bearing)' % cod if sp.get('od_mm') else 'collar (OD %g)' % cod
    if cod >= lim:
        return _check('collar_on_inner_ring', 'fails',
                      'the collar face (OD %g) reaches %s (%g): a turning collar rubs a still part; a spacer ring '
                      'between collar and bearing fixes it: %g / %g (suggested, not applied)' % (
                          cod, lim_why, lim, d, spacer['od_mm']), spacer_suggestion=spacer, sources=ab['sources'])
    if cod < ab['da_min_mm']:
        return _check('collar_on_inner_ring', 'fails', 'the collar OD %g is under da min %g: too little face on the '
                      'inner ring' % (cod, ab['da_min_mm']), sources=ab['sources'])
    return _check('collar_on_inner_ring', 'passes', 'the %s face lies between da min %g and %s %g' % (
        face, ab['da_min_mm'], lim_why, lim), sources=ab['sources'])


def assembly_checks(manager, P):
    M = P.get('mechanical')
    if not isinstance(M, dict):
        return [_check('completeness', 'unknown', 'the design states no mechanical parts: an assembly needs %s, and '
                       'the order of the parts along the shaft' % ', '.join(NEEDED), missing=list(NEEDED))]
    iso286, iso492 = _tol()
    missing = [k for k in NEEDED if not M.get(k)]
    arr = M.get('axial_arrangement')
    if not (isinstance(arr, dict) and arr.get('order')):
        missing.append('axial_arrangement')
    out = [_check('completeness', 'passes' if not missing else 'unknown',
                  'every part an assembly needs is stated, and their order along the shaft%s' % (
                      '' if arr.get('positions') != 'not drawn' else ' (positions not drawn: set at assembly)')
                  if not missing else
                  'not stated: %s%s' % (', '.join(missing), ' (the source draws parts only, not where they sit '
                                        'on the shaft)' if 'axial_arrangement' in missing else ''), missing=missing)]
    sh, br, seat = M.get('shaft') or {}, M.get('bearings') or {}, M.get('bearing_seat') or {}
    d, D = br.get('d_mm'), br.get('D_mm')
    lev = _levels(manager)
    if iso492 is None:
        out.append(_check('bearing_on_shaft', 'unknown', 'the tolerancing module is not installed'))
        return out
    inner, outer = iso492.inner(d), iso492.outer(D)
    # bearing on shaft
    cls = sh.get('tolerance_class')
    if cls:
        s = iso286.limits(sh['d_mm'], cls)
        f = _fit(inner['mean_bore_min_mm'], inner['mean_bore_max_mm'], s['min_mm'], s['max_mm'])
        out.append(_check('bearing_on_shaft', 'passes' if f['min_clearance_mm'] > -0.05 else 'fails',
                          '%s bore on a %g %s shaft%s: %s %+.3f .. %+.3f mm - goes on by hand or a light press; '
                          'whether the inner ring creeps under a rotating load is not judged (the shaft-fit '
                          'recommendations are not in the free set)' % (
                              br.get('designation'), sh['d_mm'], cls,
                              ' (%s)' % sh['part_ref'] if sh.get('part_ref') else '', f['kind'],
                              f['min_clearance_mm'], f['max_clearance_mm']), fit=f, shaft=sh.get('part_ref')))
    else:
        c_ref, c_cls = CANDIDATE_SHAFT
        s = iso286.limits(sh.get('d_mm') or d, c_cls)
        f = _fit(inner['mean_bore_min_mm'], inner['mean_bore_max_mm'], s['min_mm'], s['max_mm'])
        out.append(_check('bearing_on_shaft', 'unknown',
                          'the shaft\'s class is not stated; a mech %s (%s) would give a %s fit %+.3f .. %+.3f mm '
                          '(bearing bore %.3f .. %.3f, IS 5692 Normal) - a candidate, not applied'
                          % (c_ref, c_cls, f['kind'], f['min_clearance_mm'], f['max_clearance_mm'],
                             inner['mean_bore_min_mm'], inner['mean_bore_max_mm']), candidate=dict(shaft=c_ref,
                                                                                                    fit=f)))
    # bearing in its seat, per level
    rows = []
    for key, label, t, basis in lev:
        if t is None or seat.get('made_by') != 'print':
            rows.append(dict(level=key, verdict='unknown', why='level tolerance %s' % basis))
            continue
        b = seat['bore_d_mm']
        f = _fit(b - t, b + t, outer['mean_od_min_mm'], outer['mean_od_max_mm'])
        rows.append(dict(level=key, tolerance_mm=t, fit=f, verdict='fails' if f['kind'] == 'transition' else 'passes',
                         why='seat %g +/- %g on the bearing OD %.3f .. %.3f: %s %+.3f .. %+.3f mm' % (
                             b, t, outer['mean_od_min_mm'], outer['mean_od_max_mm'], f['kind'],
                             f['min_clearance_mm'], f['max_clearance_mm'])))
    verdicts = {r['verdict'] for r in rows}
    h7 = iso286.limits(D, 'H7')
    ref = _fit(h7['min_mm'], h7['max_mm'], outer['mean_od_min_mm'], outer['mean_od_max_mm'])
    as_printed = 'fails' if 'fails' in verdicts else 'unknown' if 'unknown' in verdicts else 'passes'
    ab = _abutment(br.get('designation'))
    opts = [seat_option(o, D, outer, lev, iso286, br, ab) for o in seat.get('options') or []]
    sel = seat.get('selected_option')
    chosen = next((o for o in opts if o['key'] == sel), None)
    verdict = chosen['verdict'] if chosen else as_printed
    out.append(_check('bearing_in_seat', verdict,
                      '%s; as printed, a seat whose range spans both a press and a loose fit does not decide which '
                      'the bearing gets (transition = fails); for comparison an H7 seat (IS 919-1: %.3f .. %.3f) '
                      'gives %s %+.3f .. %+.3f mm%s' % (
                          'option %s selected' % sel if chosen else 'no option selected (options are knobs, never '
                          'applied by the check)', h7['min_mm'], h7['max_mm'], ref['kind'], ref['min_clearance_mm'],
                          ref['max_clearance_mm'], '; options: %s' % ', '.join('%s %s' % (o['key'], o['verdict'])
                                                                              for o in opts) if opts else ''),
                      levels=rows, reference_h7=ref, as_printed=as_printed, options=opts, selected=sel))
    # rotor bore on shaft
    rot = M.get('rotor') or {}
    sd = sh.get('d_mm') or d
    s = iso286.limits(sd, cls or CANDIDATE_SHAFT[1])
    rb = rot.get('bore_d_mm') or {}
    rr = []
    for kind, bore in sorted(rb.items()):
        for key, label, t, basis in lev:
            tt = t if kind == 'printed' else None
            if tt is None:
                rr.append(dict(plate=kind, level=key, verdict='unknown',
                               why='%s bore %g: its tolerance is not stated' % (kind, bore) if kind != 'printed'
                               else 'level tolerance %s' % basis))
                continue
            f = _fit(bore - tt, bore + tt, s['min_mm'], s['max_mm'])
            rr.append(dict(plate=kind, level=key, fit=f, verdict='fails' if f['min_clearance_mm'] < 0 else 'passes',
                           why='%s bore %g +/- %g on the shaft: %s %+.3f .. %+.3f mm (radial wobble up to %.3f)' % (
                               kind, bore, tt, f['kind'], f['min_clearance_mm'], f['max_clearance_mm'],
                               f['max_clearance_mm'] / 2)))
    vv = {r['verdict'] for r in rr}
    out.append(_check('rotor_on_shaft', 'fails' if 'fails' in vv else 'unknown' if 'unknown' in vv else 'passes',
                      'rotor plates on the %s shaft%s' % (cls or CANDIDATE_SHAFT[1],
                                                         '' if cls else ' (candidate class)'), cases=rr))
    # radial rooms
    cas, sta, ret = M.get('casing') or {}, M.get('stator') or {}, M.get('axial_retention') or {}
    for name, outer_bore, inner_od, what in (
            ('rotor_in_casing', cas.get('bore_d_mm'), rot.get('od_mm'), 'rotor OD in the casing spacer bore'),
            ('collar_in_stator', sta.get('bore_d_mm'), ret.get('collar_od_mm'), 'collar OD in the stator bore')):
        if name == 'collar_in_stator' and sta.get('holds_bearing'):
            out.append(_check(name, 'passes', 'no collar passes through the stator: its hub is the bearing seat'))
            continue
        if outer_bore is None or inner_od is None:
            out.append(_check(name, 'unknown', '%s: a size is not stated' % what))
            continue
        cases = []
        for key, label, t, basis in lev:
            if t is None:
                cases.append(dict(level=key, verdict='unknown', why='level tolerance %s' % basis))
                continue
            radial = round((outer_bore - t - (inner_od + t)) / 2, 4)
            cases.append(dict(level=key, min_radial_mm=radial, verdict='passes' if radial > 0 else 'fails'))
        vv = {c['verdict'] for c in cases}
        out.append(_check(name, 'fails' if 'fails' in vv else 'unknown' if 'unknown' in vv else 'passes',
                          '%s: nominal radial room %.2f mm, both held to the level (the parts\' runout on the '
                          'shaft is not included)' % (what, (outer_bore - inner_od) / 2), cases=cases))
    # magnets inside the rotor disc
    r_out = P.get('magnet_pitch_radius_mm', 0) + P.get('magnet_d_mm', 0) / 2.0
    if rot.get('od_mm') and r_out:
        out.append(_check('magnets_on_rotor', 'passes' if r_out < rot['od_mm'] / 2 else 'fails',
                          'magnet circle reaches R %.2f inside the rotor R %.1f' % (r_out, rot['od_mm'] / 2)))
    # collars: where they sit, and what the outboard ones bear on
    if ret.get('kind') in COLLAR_KINDS:
        at = [p.get('at', '') for p in ret.get('placement') or []]
        need = ('outboard of bearing A', 'outboard of bearing B')
        lack = [n for n in need if not any(n in a for a in at)]
        if sum('rotor' in a for a in at) < 2:
            lack.append('the rotor(s): two collars')
        out.append(_check('collar_placement', 'passes' if not lack and ret.get('count') == len(at) else 'unknown',
                          '%d collars: %s' % (len(at), '; '.join(at)) if not lack else
                          'collar placement not stated for: %s' % ', '.join(lack), placement=ret.get('placement')))
        if any('outboard' in a for a in at):
            out.append(collar_face_check(ret, br, sh, _abutment(br.get('designation'))))
    # the gap with collars
    if ret.get('kind') in COLLAR_KINDS:
        tir = ret.get('face_tir_mm')
        links = [dict(link='setting gauge (feeler or shim) thickness', known=False),
                 dict(link='rotor face axial runout on the shaft', known=False,
                      part_known=(dict(collar_face_tir_mm=tir, source=ret.get('source')) if tir else None)),
                 dict(link='bearing axial play (%s, its radial clearance group)' % br.get('designation'), known=False),
                 dict(link='stator face flatness and its seat in the casing', known=False)]
        out.append(_check('gap_setting', 'unknown',
                          'with %s the gap is SET at assembly (slide the rotor on its collar to a %g mm gauge, lock '
                          'the collar), so it does not stack from printed thicknesses; it holds to the links below, '
                          'none of which is fully measured or cited yet%s' % (
                              'set-screw collars' if ret['kind'] == 'set-screw-collar' else 'clamp collars',
                              P.get('gap_mm', 0), ' (the collar face is square to its bore within %g TIR, the maker\'s '
                              'figure: one part of the rotor runout)' % tir if tir else ''),
                          links=links, stack_note='the TolStack axf-v1909-n50-2ph:gap-pair models spacing set by '
                                                  'printed parts; with collars it is the wrong model for v1909'))
    return out


def axf_assembly_check(manager=None, design=''):
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('MotorDesignDefinition') or {}).values())
    pick = [r for r in rows if not design or getattr(r, 'name', '') == design]
    if design and not pick:
        return dict(ok=False, verdict='refused', why='no MotorDesignDefinition %r' % design)
    out, summary = [], {}
    for r in pick:
        try:
            P = json.loads(getattr(r, 'params_json', '') or '{}')
        except ValueError:
            P = {}
        checks = assembly_checks(manager, P)
        worst = 'fails' if any(c['verdict'] == 'fails' for c in checks) else \
            'unknown' if any(c['verdict'] == 'unknown' for c in checks) else 'passes'
        summary[r.name] = worst
        out.append(dict(design=r.name, verdict=worst, checks=checks))
    return dict(ok=True, designs=len(out), summary=summary, results=out,
                basis='each design\'s params mechanical block; fits by IS 5692 / IS 919-1 (tolerancing); level '
                      'tolerances from mech ManufacturingLimit')
