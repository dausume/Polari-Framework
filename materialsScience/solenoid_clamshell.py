"""
@module materialsScience.solenoid_clamshell

swa-1 (SOLENOID_WINDING_ASSEMBLY_PLAN.md; Dustin 2026-12-07 rulings D-swa-1..3): the concentric spool as it is
really BUILT, on top of the radial build of solenoid_multispool.compose (same radii, same windings' turns):

  D-swa-1 clamshell  every shell i >= 2 is TWO printed half-shells (wall + its flange halves), seams on the planes
                     theta = +-pi/2, closing radially around the wound layer; half A carries cantilever snap hooks at
                     both seams, half B the catches
  D-swa-2 leads      every layer is its own wire; BOTH ends leave through radial holes in the flanges of every
                     shell outside it (to terminals, joined in series there): shell j carries 2 (j - 1) holes
  D-swa-3 centre     each layer is wound from its MIDDLE: the wire's midpoint sits in an anchor notch at mid-spool,
          start      half A winds toward the upper flange, half B toward the lower (mirrored in z AND in rotation
                     sense, so current circulates ONE way along the whole wire: checked from the path, not assumed)

Lead path (per half): from the half's last turn the lead rides axially over the pack (r = pack outer + od/2) to the
flange at that end, then runs radially out through the hole stack at its angular station. Checked: the ride clears
the next shell's bore, each flange is thick enough for a hole (hole + 2 printer walls), hole stations fit in half A
between the seams without overlapping, and the snap arm strain is within the allowable (when E / allowable given).

KNOBS (labelled, not cited): HOLE_PLAY (radial play of a lead hole = one printer line width, the printer's slot
minimum), SNAP_* proportions, LEAD_STATION_DEG (the leads' first angular station). Everything else is derived.
"""
import math

HOLE_PLAY_LINES = 1.0          # KNOB: hole diameter = wire OD + this many printer line widths
LEAD_STATION_DEG = 20.0        # KNOB: first lead hole station (half A spans -90 .. +90 deg)
SNAP_PER_SEAM = 2              # KNOB: hooks per seam (one near each end)
SNAP_LEN_OVER_T = 8.0          # KNOB: arm length / arm thickness (a slender arm: low strain)
SNAP_CATCH_LINES = 1.0         # KNOB: catch depth (= arm deflection on closing) in printer line widths


def _half_layout(sg, r_in, z_a, z_b, depth, d, od, turns):
    """winding_layout on the half window [z_a, z_b] (z_a < z_b)."""
    return sg.winding_layout(r_in, z_a, z_b, depth, d, od, turns, 'layered')


def _mirror_layout(lay, z_mid):
    """A layout on the upper half mirrored about z_mid onto the lower half (z_first = each layer's LOWEST turn)."""
    out = dict(lay)
    od = None
    L2 = []
    for L in lay['layers']:
        L2.append(dict(L))
    out['layers'] = L2
    return out


def half_path(sg, lay, od, z_mid, sense, mirror, pts_per_turn):
    """The crossover centreline of one half, starting at the anchor (mid-spool) and winding OUTWARD.
    sense +1: theta increases along the wire from the anchor; mirror: z -> 2 z_mid - z (the lower half)."""
    pts = sg.helix_centreline(lay, od, pts_per_turn)
    # the anchor: both halves start at THE SAME point (the wire's middle, z_mid, theta 0) and ease onto their first
    # turn (one OD/2 away) over the crossover fraction with the same (1 - cos)/2 ramp as every turn step: no kink
    z0 = pts[0][2]
    span = 2 * math.pi * sg.CROSSOVER_FRACTION
    acc, prev, eased = 0.0, None, []
    for x, y, z in pts:
        if prev is not None:
            acc += abs(math.atan2(prev[0] * y - prev[1] * x, prev[0] * x + prev[1] * y))
        prev = (x, y)
        if acc < span - 1e-12:
            w = sg._ramp(acc / span)
            z = z_mid + (z0 - z_mid) * w
        eased.append((x, y, z))
    pts = eased
    out = []
    for x, y, z in pts:
        if sense < 0:
            y = -y                                       # theta -> -theta
        if mirror:
            z = 2 * z_mid - z
        out.append((x, y, z))
    return out


def _turning(path):
    """Signed total angle and the share of steps turning the other way (for the circulation check)."""
    tot, neg, pos = 0.0, 0, 0
    for (x0, y0, _), (x1, y1, _) in zip(path, path[1:]):
        a = math.atan2(x0 * y1 - y0 * x1, x0 * x1 + y0 * y1)
        tot += a
        if a < -1e-12:
            neg += 1
        elif a > 1e-12:
            pos += 1
    return tot, pos, neg


def _plen(path):
    return sum(math.dist(a, b) for a, b in zip(path, path[1:]))


def build(design, outer, gap_fill=None, shell_coat=None, shell_coat_thickness_m=None, snap_E_pa=None,
          snap_allowable_strain=None, snap_material_source='', pts_per_turn=24, min_bend_d=1.0, slot_leadin_od=4.0,
          slot_min_width_m=0.0):
    """design / outer / gap_fill / shell_coat: as solenoid_multispool.compose. snap_E_pa / snap_allowable_strain:
    the shell material's modulus and allowable strain (from the material rows, solenoid_clamshell_rows); None -> the
    snap check is a named gap. -> {'ok', 'parts', 'layers' (per spool: halves, anchor, leads), 'holes', 'snaps',
    'checks', 'compose', 'labels', 'error'}"""
    from materialsScience import solenoid_geometry as sg
    from materialsScience import solenoid_multispool as M
    from materialsScience import solenoid_spool_fdm as sf
    from materialsScience import magnet_wire as mw
    c = M.compose(design, outer, gap_fill=gap_fill, shell_coat=shell_coat,
                  shell_coat_thickness_m=shell_coat_thickness_m)
    if not c.get('ok'):
        return {'ok': False, 'error': c.get('error'), 'checks': c.get('checks')}
    gen = c['gen']
    printer = design['spool']['printer']
    rules = sf.rules(printer)
    lw = printer['line_width_mm'] * 1e-3
    tf = design['spool_flange_m']
    parts_by = {p['id']: p for p in c['parts']}
    tube = parts_by['spool-tube']['rect']
    z_s0, z_s1 = tube['z0'], tube['z1']
    z_w0, z_w1 = z_s0 + tf, z_s1 - tf                   # the winding window (between the flanges)
    z_mid = (z_w0 + z_w1) / 2
    checks, labels = [], []
    layers, holes, snaps = [], [], []
    n_sp = len(c['layouts'])
    # ---- per spool: centre-start winding (two halves) and the lead ends
    for L in c['layouts']:
        i = L['spool']
        od, d, T = L['wire_od_m'], L['wire_d_m'], L['turns']
        r_in = L['layers'][0]['r_m'] - od / 2
        depth = L['build_m'] + 1e-12
        tA = (T + 1) // 2
        tB = T - tA
        # the window must hold each half in its half window (same per-layer count as the full window, halved)
        lA = _half_layout(sg, r_in, z_mid, z_w1, depth * 4, d, od, tA)
        lB = _half_layout(sg, r_in, z_mid, z_w1, depth * 4, d, od, tB) if tB else None
        ok_fit = lA['ok'] and (lB is None or lB['ok'])
        build_half = max(lA.get('build_m', 9), (lB or lA).get('build_m', 9)) if ok_fit else None
        fits_radially = ok_fit and build_half <= (L['pack']['r1'] - L['pack']['r0']) + od + 1e-12
        checks.append({'check': 'spool %d: centre start: each half (%d / %d turns) fits its half window, build %s vs '
                                'the full-window build %.3f mm (+1 OD allowed for the split)' % (
                                    i, tA, tB, None if build_half is None else '%.3f mm' % (build_half * 1e3),
                                    (L['pack']['r1'] - L['pack']['r0']) * 1e3), 'ok': bool(fits_radially)})
        if not ok_fit:
            return {'ok': False, 'error': 'spool %d half winding does not fit' % i, 'checks': checks}
        pA = half_path(sg, lA, od, z_mid, +1, False, pts_per_turn)
        # half B: mirrored in z, opposite rotation sense FROM THE ANCHOR, so that along the wire from end A to end B
        # (half A reversed, then half B) the circulation keeps one sign
        pB = half_path(sg, lB, od, z_mid, -1, True, pts_per_turn) if lB else []
        whole = list(reversed(pA)) + pB[1:] if pB else list(reversed(pA))
        tot, pos, neg = _turning(whole)
        one_way = min(pos, neg) == 0
        checks.append({'check': 'spool %d: current circulates ONE way along the whole wire, end A -> anchor -> end B '
                                '(%d turns of net rotation, %d steps against)' % (i, round(abs(tot) / (2 * math.pi)),
                                                                                min(pos, neg)), 'ok': one_way})
        # check the two halves' first turns meet at the anchor: one OD apart across the midplane
        gap = math.dist(pA[0], pB[0]) if pB else 0.0
        k1 = next(n for n, q in enumerate(pA) if abs(math.atan2(q[1], q[0])) > 2 * math.pi * sg.CROSSOVER_FRACTION
                  - 1e-9) if len(pA) > 4 else 0
        sep = abs(pA[k1][2] - pB[k1][2]) if pB and k1 < len(pB) else od
        checks.append({'check': 'spool %d: both halves start at the mid-spool anchor (%.1e m apart) and are one OD apart '
                                'once past the anchor ramp (%.4f mm)' % (i, gap, sep * 1e3),
                       'ok': gap < 1e-12 and abs(sep - od) < 1e-12})
        L_len = _plen(pA) + (_plen(pB) if pB else 0.0)
        r_pack1 = r_in + build_half
        layers.append({'spool': i, 'wire_d_m': d, 'wire_od_m': od, 'turns': T, 'turnsA': tA, 'turnsB': tB,
                       'anchor': {'z_m': z_mid, 'r_m': r_in, 'theta_rad': 0.0, 'kind': 'anchor-notch',
                                  'note': 'the wire midpoint sits in a notch at mid-spool; both halves start here'},
                       'halfA': {'layout': lA, 'path_m': pA, 'sense': +1, 'toward': 'upper flange'},
                       'halfB': {'layout': lB, 'path_m': pB, 'sense': -1, 'toward': 'lower flange'},
                       'pathLength_m': L_len, 'packOuter_m': r_pack1, 'z_window': [z_w0, z_w1]})
    # ---- shells: clamshell halves, flange thickness for holes, lead holes, snaps
    hole_d = None
    # one angular STATION per layer, the same in every shell it crosses (a lead runs straight out radially): hole
    # diameter per layer = its wire OD + play; stations spaced by hole/2 + one printer wall + hole/2 at the SMALLEST
    # outer-shell bore (the tightest arc), so they stay apart in every shell
    hole_of = {Ly['spool']: Ly['wire_od_m'] + HOLE_PLAY_LINES * lw for Ly in layers}
    station_of = {}
    if n_sp >= 2:
        r_b2 = parts_by['spool-2-shell']['rect']['r0']
        th = math.radians(LEAD_STATION_DEG)
        for k, Ly in enumerate(layers):
            i = Ly['spool']
            if k:
                prev = layers[k - 1]['spool']
                th += (hole_of[prev] / 2 + rules['wall_min_m'] + hole_of[i] / 2) / r_b2
            station_of[i] = th
    for Ly in layers:
        Ly['station_rad'] = station_of.get(Ly['spool'], math.radians(LEAD_STATION_DEG))
        Ly['hole_d_m'] = hole_of[Ly['spool']]
    for j in range(2, n_sp + 1):
        sid = 'spool-%d' % j
        shell = parts_by[sid + '-shell']
        r_b, r_w0 = shell['rect']['r0'], shell['rect']['r1']
        r_w1 = parts_by[sid + '-flange-lower']['rect']['r1']
        inner = [Ly for Ly in layers if Ly['spool'] < j]
        hole_d = max(hole_of[Ly['spool']] for Ly in inner)
        tf_need = hole_d + 2 * rules['wall_min_m']
        checks.append({'check': 'shell %d: flange thick enough for a lead hole: %.2f mm >= hole %.3f + 2 x printer wall '
                                '%.2f mm' % (j, tf * 1e3, hole_d * 1e3, rules['wall_min_m'] * 1e3),
                       'ok': tf >= tf_need - 1e-12, 'need_m': tf_need})
        last = inner[-1]
        fits = last['station_rad'] + hole_of[last['spool']] / 2 / r_b < math.pi / 2 - (rules['wall_min_m'] / r_b)
        checks.append({'check': 'shell %d: %d lead stations per end fit in half A between the seams (last at %.1f deg '
                                '< 90)' % (j, len(inner), math.degrees(last['station_rad'])), 'ok': fits})
        for Ly in inner:
            for end, z_c in (('upper', z_s1 - tf / 2), ('lower', z_s0 + tf / 2)):
                holes.append({'shell': j, 'half': 'A', 'end': end, 'layer': Ly['spool'],
                              'lead': 'A' if end == 'upper' else 'B', 'theta_rad': Ly['station_rad'], 'z_m': z_c,
                              'r0_m': r_b, 'r1_m': r_w1, 'd_m': hole_of[Ly['spool']], 'axis': 'radial'})
        # snaps: hooks on half A at both seams, SNAP_PER_SEAM along z, arm in the wall (tangential cantilever)
        t_arm = r_w0 - r_b                                  # the shell wall thickness
        L_arm = SNAP_LEN_OVER_T * t_arm
        y = SNAP_CATCH_LINES * lw
        b = min(2 * L_arm, (z_w1 - z_w0) / (2 * SNAP_PER_SEAM))
        strain = 3 * t_arm * y / (2 * L_arm ** 2)
        snap_ok = None
        if snap_allowable_strain is not None:
            snap_ok = strain <= snap_allowable_strain
        P = None
        if snap_E_pa is not None:
            I = b * t_arm ** 3 / 12
            P = 3 * snap_E_pa * I * y / L_arm ** 3
        for seam in (math.pi / 2, -math.pi / 2):
            for s in range(SNAP_PER_SEAM):
                zc = z_w0 + (s + 0.5) * (z_w1 - z_w0) / SNAP_PER_SEAM
                snaps.append({'shell': j, 'seam_theta_rad': seam, 'z_m': zc, 'hook_on': 'A', 'catch_on': 'B',
                              'arm': {'length_m': L_arm, 'thickness_m': t_arm, 'width_m': b, 'deflection_m': y},
                              'strain': strain, 'force_N': P})
        checks.append({'check': 'shell %d: snap arm %.2f x %.2f x %.2f mm, catch %.2f mm: root strain %.4f %s' % (
            j, L_arm * 1e3, b * 1e3, t_arm * 1e3, y * 1e3, strain,
            ('<= allowable %.4f (%s)' % (snap_allowable_strain, snap_material_source) if snap_allowable_strain
             is not None else 'vs allowable: GAP (no material allowable given)')),
            'ok': snap_ok, 'closingForceN': P,
            'engine': 'contact_forces.snap_fit_cantilever closed form (eps = 3 h y / 2 L^2, P = 3 E I y / L^3)'})
    # ---- leads: ride over the pack to the flange, then radially out through the hole stack
    r_out = max(p['rect']['r1'] for p in c['parts'] if p.get('rect') and p['id'] != 'housing'
                and p.get('role') == 'spool')
    leads = []
    for Ly in layers:
        i = Ly['spool']
        nxt = parts_by.get('spool-%d-shell' % (i + 1))
        r_ride = Ly['packOuter_m'] + Ly['wire_od_m'] / 2
        if nxt:
            ok = r_ride + Ly['wire_od_m'] / 2 <= nxt['rect']['r0'] - 1e-12
            checks.append({'check': 'spool %d: leads ride over the pack (r %.3f mm + OD/2) under shell %d bore %.3f mm'
                                    % (i, r_ride * 1e3, i + 1, nxt['rect']['r0'] * 1e3), 'ok': ok})
            # the lead turns from axial to radial at the flange mid-plane and must be inside the next shell's hole by
            # the time its surface reaches that bore: corner radius R <= (g + c) + sqrt(2 g c), g = bore - OD/2 -
            # ride radius, c = (hole - OD) / 2. Needs R >= the minimum bend radius (min_bend_d x d)
            od_i = Ly['wire_od_m']
            c_ = (Ly['hole_d_m'] - od_i) / 2
            g_ = nxt['rect']['r0'] - od_i / 2 - r_ride
            R_need = min_bend_d * Ly['wire_d_m'] / 0.98
            R_fit = (max(g_, 0) + c_) + math.sqrt(2 * max(g_, 0) * c_)
            s_ = (-math.sqrt(2 * c_) + math.sqrt(2 * c_ - 4 * (c_ - R_need))) / 2 if R_need > c_ else 0.0
            g_need = s_ * s_
            checks.append({'check': 'spool %d: the leads can turn radially into shell %d with bend radius %.3f mm >= '
                                    '%g x d = %.3f mm (gap %.3f mm, hole clearance %.3f mm)' % (
                                        i, i + 1, R_fit * 1e3, min_bend_d, min_bend_d * Ly['wire_d_m'] * 1e3,
                                        g_ * 1e3, c_ * 1e3),
                           'ok': R_fit >= R_need - 1e-12, 'gap_short_m': max(0.0, g_need - g_), 'spool': i})
        my_holes = [h for h in holes if h['layer'] == i]
        for half, path in (('A', Ly['halfA']['path_m']), ('B', Ly['halfB']['path_m'])):
            if not path:
                continue
            x, y_, z = path[-1]
            th_end = math.atan2(y_, x)
            end = 'upper' if half == 'A' else 'lower'
            hs = [h for h in my_holes if h['end'] == end]
            th_h = Ly['station_rad']
            z_f = (z_s1 - tf / 2) if end == 'upper' else (z_s0 + tf / 2)
            pts = [list(path[-1])]
            # 1: lift onto the ride radius at the end angle
            pts.append([r_ride * math.cos(th_end), r_ride * math.sin(th_end), z])
            # 2: travel around to the hole station at the ride radius (short arc), then axially to the flange plane
            dth = (th_h - th_end + math.pi) % (2 * math.pi) - math.pi
            for k in range(1, 9):
                th = th_end + dth * k / 8
                pts.append([r_ride * math.cos(th), r_ride * math.sin(th), z])
            pts.append([r_ride * math.cos(th_h), r_ride * math.sin(th_h), z_f])
            # 3: radially out through the hole stack to the terminal radius (outside the outer shell + 5 OD)
            r_term = r_out + 5 * Ly['wire_od_m']
            pts.append([r_term * math.cos(th_h), r_term * math.sin(th_h), z_f])
            leads.append({'layer': i, 'half': half, 'end': end, 'path_m': pts, 'theta_rad': th_h, 'z_m': z_f,
                          'through': [h['shell'] for h in hs], 'terminalRadius_m': r_term})
    # ---- own-flange lead slots: the lead leaves its window over the pack and through a rim notch of its OWN flanges
    slots = []
    for Ly in layers:
        i = Ly['spool']
        own = 'spool-flange-%s' if i == 1 else 'spool-%d-flange-%%s' % i
        for end in ('upper', 'lower'):
            fr = parts_by[own % end]['rect']
            r_ride = Ly['packOuter_m'] + Ly['wire_od_m'] / 2
            # lead-in: the notch opens slot_leadin_od x OD further on the side the lead arrives from (A winds +theta,
            # so it arrives from below the station; B from above), where it rounds from circumferential to axial
            slots.append({'layer': i, 'end': end, 'part': own % end, 'theta_rad': Ly['station_rad'],
                          # wide enough for the lead hole, and for a printed lead-turn holder tooth (slot_min_width_m)
                          'width_m': max(Ly['hole_d_m'], slot_min_width_m),
                          'leadin_m': slot_leadin_od * Ly['wire_od_m'],
                          'leadin_side': -1 if end == 'upper' else +1,
                          'r0_m': r_ride - Ly['hole_d_m'] / 2, 'r1_m': fr['r1'],
                          'z0_m': fr['z0'], 'z1_m': fr['z1'], 'needed': r_ride + Ly['wire_od_m'] / 2 > fr['r0']})
    # ---- parts: the compose parts, each shell split into its two halves (wall + flange halves = one print)
    parts = []
    for p in c['parts']:
        m = p['id']
        if m.startswith('spool-') and (m.endswith('-shell') or '-flange-' in m) and m.split('-')[1].isdigit():
            j = int(m.split('-')[1])
            if m.endswith('-shell'):
                for h in ('a', 'b'):
                    parts.append(dict(p, id='spool-%d-half-%s' % (j, h), partRef='%s/spool-%d-half-%s' % (
                        gen['ref'], j, h), kind='half-shell', half=h.upper(),
                        thetaRange=([-math.pi / 2, math.pi / 2] if h == 'a' else [math.pi / 2, 3 * math.pi / 2]),
                        displayName='spool shell %d half %s (printed: wall + flange halves; %s)' % (
                            j, h.upper(), 'snap hooks' if h == 'a' else 'snap catches'),
                        flanges=[parts_by['spool-%d-flange-lower' % j]['rect'],
                                 parts_by['spool-%d-flange-upper' % j]['rect']],
                        features=list(p.get('features') or []) + [
                            {'kind': 'lead-holes', 'holes': [h_ for h_ in holes if h_['shell'] == j]} if h == 'a'
                            else {'kind': 'lead-holes', 'holes': []},
                            {'kind': 'snap-hooks' if h == 'a' else 'snap-catches',
                             'snaps': [s for s in snaps if s['shell'] == j]}]))
            continue                                         # the flanges are inside the halves
        parts.append(p)
    labels += ['clamshell (D-swa-1), leads out (D-swa-2), centre start (D-swa-3): Dustin 2026-12-07',
               'knobs: hole play %g line width, snap L/t %g, catch %g line width, first lead station %g deg' % (
                   HOLE_PLAY_LINES, SNAP_LEN_OVER_T, SNAP_CATCH_LINES, LEAD_STATION_DEG),
               'wire is kinematic (centreline paths); springback, tension and friction are not modelled']
    ok = all(ch['ok'] is not False for ch in checks)
    return {'ok': ok, 'gen': gen, 'compose': c, 'parts': parts, 'layers': layers, 'holes': holes, 'snaps': snaps,
            'leads': leads, 'slots': slots, 'printerRules': rules, 'holeDiameter_m': hole_d, 'zWindow_m': [z_w0, z_w1],
            'zFlange_m': {'upper': z_s1 - tf / 2, 'lower': z_s0 + tf / 2}, 'flange_m': tf, 'zMid_m': z_mid, 'checks': checks, 'labels': labels,
            'error': '' if ok else 'checks failed: ' + '; '.join(ch['check'] for ch in checks if ch['ok'] is False)}


def build_fixed(design, outer, max_rounds=4, **kw):
    """build(), then apply the DERIVED fixes for the two assembly findings and rebuild until they pass:
      flange too thin for a lead hole  -> every flange = hole + 2 printer walls (rounded up to 0.01 mm)
      a lead cannot ride over its pack -> that spool's window deepened by the shortfall (the next shell moves out)
    Each adjustment is recorded (what, from, to, why). The physics of the adjusted design must be re-run: the window
    and the radial build change."""
    import copy
    d, o = copy.deepcopy(design), copy.deepcopy(outer)
    adj = []
    b = build(d, o, **kw)
    for _ in range(max_rounds):
        fails = [ch for ch in b.get('checks') or [] if ch['ok'] is False]
        if not fails:
            break
        changed = False
        need_tf = max([ch['need_m'] for ch in fails if 'need_m' in ch] or [0.0])
        if need_tf > d['spool_flange_m'] + 1e-12:
            new = math.ceil(need_tf / 1e-5 - 1e-9) * 1e-5
            grow = 2 * (new - d['spool_flange_m'])
            adj.append({'what': 'spool_flange_m (every flange)', 'from_m': d['spool_flange_m'], 'to_m': new,
                        'why': 'lead hole + 2 printer walls'})
            # keep the winding window (and so every spool's turns): the bobbin grows by the two flanges' increase
            adj.append({'what': 'coil_len_m (bobbin length; window and turns kept)', 'from_m': d['coil_len_m'],
                        'to_m': d['coil_len_m'] + grow, 'why': 'the thicker flanges must not shrink the window'})
            d['coil_len_m'] += grow
            d['spool_flange_m'] = new
            changed = True
        for ch in fails:
            if ch.get('gap_short_m'):
                i = ch['spool']
                short = math.ceil(ch['gap_short_m'] / 1e-5 + 1e-9) * 1e-5
                k = i - 2
                if k >= 0:
                    adj.append({'what': 'outer[%d].window_depth_m (spool %d)' % (k, i), 'from_m': o[k]['window_depth_m'],
                                'to_m': o[k]['window_depth_m'] + short,
                                'why': 'the leads turn into shell %d with at least the minimum bend radius' % (i + 1)})
                    o[k]['window_depth_m'] += short
                    # keep the TURNS (the window only gains clearance; it must not fill with more wire)
                    o[k].setdefault('turns', next(Ly['turns'] for Ly in b['layers'] if Ly['spool'] == i))
                else:
                    adj.append({'what': 'window_depth_m (spool 1)', 'from_m': d['window_depth_m'],
                                'to_m': d['window_depth_m'] + short,
                                'why': 'the leads turn into shell 2 with at least the minimum bend radius'})
                    d['window_depth_m'] += short
                changed = True
                continue
            if 'leads ride over the pack' in ch['check']:
                i = int(ch['check'].split()[1].rstrip(':'))
                L = next(Ly for Ly in b['layers'] if Ly['spool'] == i)
                nxt = next(p for p in b['compose']['parts'] if p['id'] == 'spool-%d-shell' % (i + 1))
                short = L['packOuter_m'] + L['wire_od_m'] - nxt['rect']['r0']
                short = math.ceil(short / 1e-5 + 1e-9) * 1e-5
                k = i - 2
                if k >= 0:
                    adj.append({'what': 'outer[%d].window_depth_m (spool %d)' % (k, i),
                                'from_m': o[k]['window_depth_m'], 'to_m': o[k]['window_depth_m'] + short,
                                'why': 'the leads ride over the pack under shell %d' % (i + 1)})
                    o[k]['window_depth_m'] += short
                    # keep the TURNS (the window only gains clearance; it must not fill with more wire)
                    o[k].setdefault('turns', next(Ly['turns'] for Ly in b['layers'] if Ly['spool'] == i))
                    changed = True
        if not changed:
            break
        b = build(d, o, **kw)
    b['adjustments'] = adj
    b['physicsRerunNeeded'] = bool(adj)
    b['designAdjusted'] = d
    b['outerAdjusted'] = o
    return b
