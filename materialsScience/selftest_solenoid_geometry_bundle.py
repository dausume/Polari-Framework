"""Selftest: polari.solenoid-geometry.v1 bundles are consistent with the generator they describe.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_geometry_bundle
"""
import json
import tempfile

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    PASSED, FAILED = (PASSED + 1, FAILED) if cond else (PASSED, FAILED + 1)
    print('PASS' if cond else 'FAIL', label, '' if cond else detail)


def main():
    from materialsScience import solenoid_geometry as g
    from materialsScience.solenoid_geometry_bundle import SCHEMA, bundle, write_bundle
    for name in ('latch-12v-6mm-r2', 'demo-24v-40mm-fdm', 'latch-12v-6mm-r2-fdm'):
        b = bundle(name)
        gen = g.generate(name)
        check('%s: schema, every generated part present with a specific type (never the bare class)' % name,
              b['schema'] == SCHEMA and [p['id'] for p in b['parts']] == [p['id'] for p in gen['parts']] and
              all(p['partType'].startswith('Solenoid') and p['partType'] != 'SolenoidStudyPart' for p in b['parts']))
        check('%s: rectangles copied exactly (the physics geometry)' % name,
              all(p['rect'] == q['rect'] for p, q in zip(b['parts'], gen['parts'])))
        gf = next(f for p in b['parts'] for f in (p['features'] or []) if f['kind'] == 'pitch-groove')
        L0 = b['layers'][0]
        check('%s: groove pitch = first layer pitch = helix pitch (%.6g m), groove turns = layer turns' % (
            name, L0['pitch_m']), abs(gf['pitch_m'] - L0['pitch_m']) < 1e-15 and gf['turns'] == L0['n'])
        h, ppt = b['helix']['points_m'], b['helix']['pointsPerTurn']
        starts = b['helix']['layerStarts'] + [len(h) - 1]
        od = b['wire']['od_m']
        cf = b['layers'][0]['crossoverFraction']
        import math as _m
        ends, worst_in, worst_tr = [], 0.0, _m.inf
        for j, L in enumerate(b['layers']):
            n = L['n']
            seg = h[starts[j]:starts[j + 1] + 1]
            lo, hi = L['z_first_m'], L['z_first_m'] + (n - 1) * od
            ends.append(abs(seg[0][2] - (lo if L['direction'] == 'up' else hi)))
            last_layer = j + 1 == len(b['layers'])
            if last_layer:      # the wire stops at the final crossover zone, on its last turn's z
                ends.append(abs(seg[-1][2] - (hi if L['direction'] == 'up' else lo)))
            for k in range(n - 1):
                for s in range(ppt):
                    i2 = (k + 1) * ppt + s
                    if i2 >= len(seg):
                        continue
                    d3 = _m.dist(seg[k * ppt + s], seg[i2])
                    if k < n - 2 or s < ppt * (1 - cf) - 1e-9:
                        worst_in = max(worst_in, abs(d3 - od))
                    else:
                        worst_tr = min(worst_tr, d3)
        n_tot = sum(L['n'] for L in b['layers'])
        we = b['helix']['wireEnd']
        check('%s: every layer starts/ends on its layout turns (max err %.1e m); wire ends at turn %.4f of layer %d '
              '(index %d = last point)' % (name, max(ends), we['turnFraction'], we['layer'], we['index']),
              max(ends) < 1e-12 and we['index'] == len(h) - 1 and len(h) == (n_tot - 1) * ppt + int(ppt * (1 - cf) + 1e-9) + 1)
        # Codex 2026-12-07 finding: neighbours must be ONE OD apart (no overlap) inside a layer, crossover included
        check('%s: same-angle neighbours one OD apart inside layers (worst %.1e m); layer-change minimum %.3f od '
              '(>= 1/sqrt 2, the labelled bulge)' % (name, worst_in, worst_tr / od),
              worst_in < 1e-12 and worst_tr >= od / _m.sqrt(2) - 1e-12)
        check('%s: printable flag honoured (depth 0 when not printable)' % name,
              gf.get('printable') is not False or gf.get('depth_m', 0) == 0)
    # concentric family: spool 1 + two printed shells, series windings
    from materialsScience import solenoid_viability as v, magnet_wire as mw
    from materialsScience.solenoid_geometry_bundle import bundle_multispool
    dd, _ = v.design_from_point(dict(plunger_r_mm=3.0, stroke_mm=6.0, coil_len_over_stroke=3.0,
                                     window_depth_over_r=1.5, wire_d_mm=0.25, fill=0.9, V=12.0, duty=0.2,
                                     force_req_N=0.2))
    outer = [{'wire_d_m': d_, 'wire_od_m': mw.grade_od_m(d_)[0], 'window_depth_m': 3e-3, 'fill': 0.9}
             for d_ in (0.4e-3, 0.5e-3)]
    mb = bundle_multispool(dd, outer, gap_fill='epoxy-832c')
    types = {p['id']: p['partType'] for p in mb['parts']}
    check('concentric: 3 windings (winding, winding-2, winding-3), one per spool, turns sum = series total',
          mb['ok'] and [w['partId'] for w in mb['windings']] == ['winding', 'winding-2', 'winding-3'] and
          sum(w['summary']['turns'] for w in mb['windings']) == mb['series']['turnsTotal'], mb.get('error'))
    check('concentric: part types SolenoidSpoolShell2/3, SolenoidMagnetWire2/3, SolenoidSpoolConcentric2FlangeLower',
          types.get('spool-2-shell') == 'SolenoidSpoolShell2' and types.get('winding-3') == 'SolenoidMagnetWire3'
          and types.get('spool-2-flange-lower') == 'SolenoidSpoolConcentric2FlangeLower', types)
    ok = True
    for w in mb['windings']:
        sid = 'spool-tube' if w['partId'] == 'winding' else 'spool-%d-shell' % w['index']
        gf = next(f for p in mb['parts'] if p['id'] == sid for f in (p['features'] or []) if f['kind'] == 'pitch-groove')
        ok &= abs(gf['pitch_m'] - w['layers'][0]['pitch_m']) < 1e-15 and gf['turns'] == w['layers'][0]['n']
    check('concentric: every spool/shell groove pitch = its own winding\'s first-layer helix pitch', ok)
    # sections: the wire is drawn as wires, the groove as notches
    import math as _m
    for name in ('demo-24v-40mm-fdm', 'latch-12v-6mm-r2'):
        b = bundle(name)
        S = b['sections']['parts']
        w = S['winding']
        od = b['wire']['od_m']
        cs = sorted(map(tuple, w['wireCentres_m']))
        mind = min(_m.dist(cs[i], cs[j]) for i in range(len(cs)) for j in range(i + 1, min(i + 3, len(cs))))
        check('%s section: winding = %d wire circles (one per turn, = wire turns), r %.3f mm each; neighbours >= OD '
              'apart (min %.4f od)' % (name, w['turns'], od / 2 * 1e3, mind / od),
              w['turns'] == b['wire']['turns'] == len(w['rings']) and mind >= od - 1e-12)
        pk = next(p for p in b['parts'] if p['id'] == 'winding')['rect']
        inside = all(pk['r0'] - 1e-12 <= x - od / 2 and x + od / 2 <= pk['r1'] + 1e-12 and
                     pk['z0'] - 1e-12 <= z - od / 2 and z + od / 2 <= pk['z1'] + 1e-12 for x, z in cs)
        check('%s section: every wire circle inside the physics pack rect' % name, inside)
        tube = S['spool-tube']
        gf = next(f for p in b['parts'] if p['id'] == 'spool-tube' for f in p['features'] if f['kind'] == 'pitch-groove')
        ring = tube['rings'][0][2:-2]           # the notch points only (outer face), not the r0 corners
        deep = min(x for x, z in ring if tube['kind'] == 'grooved') if tube['kind'] == 'grooved' else None
        r1 = next(p for p in b['parts'] if p['id'] == 'spool-tube')['rect']['r1']
        check('%s section: spool tube %s (%d notches%s)' % (name, tube['kind'], tube['grooveNotches'],
              ', deepest %.5f mm = depth' % ((r1 - deep) * 1e3) if deep else ''),
              (tube['kind'] == 'grooved') == bool(gf.get('printable')) and
              (not gf.get('printable') or (tube['grooveNotches'] == gf['turns'] and abs(
                  r1 - deep - gf['depth_m']) < 1e-12)))
    # D-frame family: rounded-rectangle crossover turns (the generator's own wire-length model)
    from materialsScience import solenoid_viability_dframe as V
    from materialsScience.solenoid_viability import MATERIAL_SET_DEFAULT
    from materialsScience.solenoid_geometry_bundle import bundle_dframe
    pdf, _ = V.design({'w_p_mm': 17.2, 'depth_over_wp': 2.34, 'stroke_mm': 15.95, 'coil_len_over_stroke': 3.72,
                       'window_over_wp': 1.55, 'wire_d_mm': 0.5, 'fill': 0.79, 'V': 21.0, 'duty': 0.28,
                       'force_req_N': 1.81, 'sheet_epoxy_um': 50.0}, dict(MATERIAL_SET_DEFAULT))
    bd = bundle_dframe(pdf, name='dframe-largest-viable')
    wd = bd['windings'][0]
    check('dframe: wire length from the drawn turns = the generator\'s R model (%.6f m)' % wd['summary']['length_m'],
          bd['ok'] and abs(wd['summary']['lengthFromTurns_m'] - wd['summary']['length_m']) < 1e-9 and
          sum(L['n'] for L in wd['layers']) == bd['wire']['turns'])
    hd, pp, odd = wd['helix']['points_m'], wd['helix']['pointsPerTurn'], bd['wire']['od_m']
    sts = wd['helix']['layerStarts'] + [len(hd) - 1]
    wi, wt = 0.0, _m.inf
    for j, L in enumerate(wd['layers']):
        seg = hd[sts[j]:sts[j + 1] + 1]
        for k in range(L['n'] - 1):
            for s_ in range(pp):
                i2 = (k + 1) * pp + s_
                if i2 >= len(seg):
                    continue
                dd = _m.dist(seg[k * pp + s_], seg[i2])
                if k < L['n'] - 2 or s_ < pp * (1 - wd['helix']['crossoverFraction']) - 1e-9:
                    wi = max(wi, abs(dd - odd))
                else:
                    wt = min(wt, dd)
    check('dframe: in-layer neighbours one OD apart (worst %.1e m); layer change >= od/sqrt2 (%.3f od)' % (wi, wt / odd),
          wi < 1e-12 and wt >= odd / _m.sqrt(2) - 1e-12)
    cr = next(q for q in bd['parts'] if q['id'] == 'winding')['coilRects']
    cc = bd['sections']['parts']['winding']['wireCentres_m']
    check('dframe section: %d wire circles (both coil sides), every one inside a physics coil rect' % len(cc),
          len(cc) == 2 * bd['wire']['turns'] and all(any(
              r['x0'] - 1e-12 <= x - odd / 2 and x + odd / 2 <= r['x1'] + 1e-12 and r['y0'] - 1e-12 <= y - odd / 2
              and y + odd / 2 <= r['y1'] + 1e-12 for r in cr) for x, y in cc))
    with tempfile.TemporaryDirectory() as d:
        r = write_bundle('demo-24v-40mm-fdm', d)
        check('written file round-trips with its sha256', r['ok'] and json.load(open(r['path']))['schema'] == SCHEMA
              and len(r['sha256']) == 64)
    print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
