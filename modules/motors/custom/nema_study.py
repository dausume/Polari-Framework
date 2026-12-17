"""
@module motors.custom.nema_study

Review item 9 ("NEMA adapter study"; the review's wording was not retained, scope INTERPRETED - see
README_design_campaigns.md). For each campaign design that carries its load: which NEMA face its case fits (the
mount adapter class - a plate from the motor's own bolt circle to that face's pattern, NOT designed here), and how it
compares with the commercial steppers of that frame in the catalogue (motor_catalog_data, datasheet values) AT THE
DESIGN'S OWN SPEED:

  - catalogue torque at speed: linear interpolation on each row's published torque-speed points, only inside the
    published speed range (outside: that row is 'no curve at this speed', never extrapolated);
  - torque per kg and the mass ratio.

Caveats carried in every result: catalogue curves are each at their own datasheet drive (voltage, current, step mode
differ, some above the rated current - see the rows' notes); campaign torques are SIMULATED worst-corner values at a
winding-hot-spot-limited current; holding torque is static and is not compared with a running torque.
"""
import json
import statistics

NEMA_FACE_MM = {'6': 14.0, '8': 20.3, '11': 28.2, '14': 35.2, '16': 39.0, '17': 42.3, '23': 56.4, '24': 60.0,
                '34': 86.0, '42': 110.0}
FACE_SOURCE = ('NEMA ICS 16 nominal face sizes as used across the catalogue rows (NEMA 6 / 16 / 24 faces from the '
               'catalogue makers\' drawings); campaign_srm.NEMA_FACE_MM for 17 / 23 / 34 / 42')


def catalogue():
    from motors import motor_catalog_data as M
    rows = {}
    for r in list(M.CATALOG) + list(getattr(M, 'CATALOG_FRAMES_2026_12_08', [])):
        rows.setdefault(r['name'], r)
    return list(rows.values())


def torque_at(row, speed_rps):
    """the row's published torque at speed_rps by linear interpolation, or None outside its published range"""
    try:
        pts = sorted((float(p['speed_rps']), float(p['torque_nm'])) for p in json.loads(row.get('torque_speed_json')
                                                                                         or '[]'))
    except (TypeError, ValueError, KeyError):
        return None
    if len(pts) < 2 or not (pts[0][0] <= speed_rps <= pts[-1][0]):
        return None
    for (s0, t0), (s1, t1) in zip(pts, pts[1:]):
        if s0 <= speed_rps <= s1:
            return t0 + (t1 - t0) * (speed_rps - s0) / (s1 - s0) if s1 > s0 else t0
    return None


def frame_for(od_mm):
    """the smallest NEMA face that the case fits inside (the adapter class), or None"""
    for f, face in sorted(NEMA_FACE_MM.items(), key=lambda kv: kv[1]):
        if face >= od_mm:
            return f
    return None


def frame_stats(frame, speed_rps, rows=None):
    rows = [r for r in (rows or catalogue()) if str(r.get('nema_frame')) == str(frame)]
    at = [(r['name'], torque_at(r, speed_rps), r.get('mass_kg')) for r in rows]
    known = [(n, t, m) for n, t, m in at if t is not None]
    tq = [t for _, t, _ in known]
    per_kg = [t / m for _, t, m in known if m and m > 0]
    return dict(frame=frame, n_rows=len(rows), n_with_curve_at_speed=len(known), speed_rps=speed_rps,
                torque_at_speed_nm=dict(min=min(tq), median=statistics.median(tq), max=max(tq)) if tq else None,
                torque_per_kg_at_speed=dict(min=min(per_kg), median=statistics.median(per_kg)) if per_kg else None,
                rows_without_curve_at_speed=[n for n, t, _ in at if t is None])


def compare(label, od_mm, mass_kg, torque_nm, speed_rpm, rows=None):
    f = frame_for(od_mm)
    out = dict(design=label, case_od_mm=od_mm, mass_kg=mass_kg, torque_nm=torque_nm, speed_rpm=speed_rpm,
               adapter_frame=f, evidence='simulated design vs datasheet catalogue')
    if f is None:
        out['note'] = 'larger than every catalogued NEMA face: no adapter class'
        return out
    st = frame_stats(f, speed_rpm / 60.0, rows)
    out['catalogue'] = st
    tq = st['torque_at_speed_nm']
    if tq:
        out['torque_ratio_to_catalogue_min'] = torque_nm / tq['min'] if tq['min'] else None
        out['torque_ratio_to_catalogue_median'] = torque_nm / tq['median'] if tq['median'] else None
        if mass_kg:
            out['torque_per_kg'] = torque_nm / mass_kg
    else:
        out['note'] = 'no catalogue row of NEMA %s publishes a curve at %.0f rpm: not compared' % (f, speed_rpm)
    out['adapter'] = ('plate from the design\'s own bolt circle to the NEMA %s face pattern (%.1f mm face, case OD '
                      '%.1f mm): NOT designed here' % (f, NEMA_FACE_MM[f], od_mm))
    return out


#: rotary campaigns only (their score is torque); the solenoid is linear (score = actuations per joule)
ROTARY_PREFIXES = ('exp:srm', 'exp:pm')


def from_campaign(res, statuses=('finalist', 'promoted')):
    """rows to compare from a design_campaign_cli result JSON (SRM: derived case OD; PM: the larger of the stator
    and rotor discs, NO casing wall added - stated). Non-rotary campaigns give no rows."""
    out = []
    if not str(res.get('campaign', '')).startswith(ROTARY_PREFIXES):
        return out
    for c in res.get('candidates', []):
        if c.get('status') not in statuses:
            continue
        der = c.get('derived') or {}
        corners = [k for k in (c.get('corners') or []) if (k.get('result') or {}).get('ok')]
        if not corners:
            continue
        r0 = corners[0]['result']
        speed = max(float(k['corner'].get('speed_rpm', 0.0)) for k in corners)
        torque = c.get('refined_score') if c.get('refined_score') is not None else c.get('score')
        if der.get('case_od_mm'):
            od, od_basis = float(der['case_od_mm']), 'case OD (active radii + case wall)'
        else:
            P = der.get('params') or {}
            od = max(float(P.get('stator_d_mm') or 0), float(P.get('rotor_disc_d_mm') or 0))
            od_basis = 'max(stator, rotor disc) diameter, NO casing wall'
        row = compare(json.dumps(c.get('design'), sort_keys=True), od, r0.get('mass_kg'), torque, speed)
        row.update(campaign=res.get('campaign'), status=c.get('status'), od_basis=od_basis,
                   torque_basis='worst-corner %s torque, top speed of the corners' % (
                       'refined' if c.get('refined_score') is not None else 'screened'))
        out.append(row)
    return out


def to_markdown(rows):
    head = ['# NEMA adapter study (review item 9, scope interpreted)', '',
            '**SIMULATED designs vs DATASHEET catalogue rows** (each catalogue curve at its own drive; see the rows\' '
            'notes). Catalogue torque interpolated only inside each published curve.', '',
            '| campaign | design | status | case OD mm | adapter frame | torque N m @ rpm | catalogue min / median N m '
            '(n) | ratio to min | design N m/kg | catalogue median N m/kg |',
            '|---|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        st = r.get('catalogue') or {}
        tq = st.get('torque_at_speed_nm') or {}
        pk = st.get('torque_per_kg_at_speed') or {}
        head.append('| %s | %s | %s | %.1f | %s | %.4g @ %.0f | %s | %s | %s | %s |' % (
            r.get('campaign'), r['design'], r.get('status'), r['case_od_mm'], r.get('adapter_frame') or '-',
            r['torque_nm'] or 0, r['speed_rpm'],
            '%.3g / %.3g (%d)' % (tq['min'], tq['median'], st['n_with_curve_at_speed']) if tq else
            r.get('note', '-'),
            '%.3g' % r['torque_ratio_to_catalogue_min'] if r.get('torque_ratio_to_catalogue_min') else '-',
            '%.3g' % r['torque_per_kg'] if r.get('torque_per_kg') else '-',
            '%.3g' % pk['median'] if pk.get('median') else '-'))
    return '\n'.join(head) + '\n'
