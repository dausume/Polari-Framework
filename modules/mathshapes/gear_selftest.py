"""
Selftest for the gear math object beyond the plain spur gear: the
internal (ring) gear, helical and herringbone teeth, the fit
clearance, and the rotation a train is put in mesh with.

Run from polari-framework/:  python3 -m mathshapes.gear_selftest

The plain spur gear's own checks stay in mathshapes.winding_selftest
(gr-3). What is proven here: the new knobs leave a plain gear's
mesh exactly what it was; every new solid is a closed, outward-
facing mesh whose volume is the one the math object states; the
clearance is a true offset of the flank (measured, not assumed);
and the refusals name the knob that clears them.
"""

import hashlib
import json
import math
import types

from mathshapes.custom.gear_geometry import (
    gear_coherence, gear_mesh, gear_profile, gear_twist, gear_volume,
)

_results = []


def check(label, cond, extra=''):
    _results.append((label, bool(cond)))
    print(f'{"PASS" if cond else "FAIL"}: {label}'
          + (f' — {extra}' if extra and not cond else ''))


def mesh_facts(pts, tris):
    """(signed volume, number of edges that are NOT shared by
    exactly two triangles running in opposite directions)."""
    edges, vol = {}, 0.0
    for a, b, c in tris:
        pa, pb, pc = pts[a], pts[b], pts[c]
        vol += (pa[0] * (pb[1] * pc[2] - pb[2] * pc[1])
                - pa[1] * (pb[0] * pc[2] - pb[2] * pc[0])
                + pa[2] * (pb[0] * pc[1] - pb[1] * pc[0])) / 6.0
        for u, v in ((a, b), (b, c), (c, a)):
            edges[(u, v)] = edges.get((u, v), 0) + 1
    bad = sum(1 for (u, v), n in edges.items()
              if n != 1 or edges.get((v, u), 0) != 1)
    return vol, bad


def _dist_to_polyline(p, line):
    best = float('inf')
    for i in range(len(line) - 1):
        (x0, y0), (x1, y1) = line[i], line[i + 1]
        dx, dy = x1 - x0, y1 - y0
        ll = dx * dx + dy * dy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, (
            (p[0] - x0) * dx + (p[1] - y0) * dy) / ll))
        best = min(best, math.hypot(p[0] - x0 - t * dx,
                                    p[1] - y0 - t * dy))
    return best


def main():
    SPUR = {'module': 2.0, 'teeth': 18, 'face_width': 8.0,
            'bore_radius': 2.6, 'center': [1, 2, 3], 'axis': 'x'}

    print('== suite: the new knobs leave a plain spur gear alone ==')
    g = gear_coherence(SPUR)
    pts, tris = gear_mesh(g['object'])
    digest = hashlib.sha256(json.dumps(
        [pts, tris, gear_volume(g['object'])]).encode()).hexdigest()
    check('a plain 18-tooth gear meshes to exactly the points and '
          'triangles it did before the ring/helix/clearance knobs '
          'existed (pinned digest)',
          digest.startswith('23e6e373bde5746b'), digest[:16])
    check('its derived block carries no new keys (nothing changed '
          'for the rows that exist)',
          set(g['derived']) == {
              'pitchRadius', 'baseRadius', 'tipRadius',
              'rootRadius', 'module', 'toothThicknessAtPitch',
              'tipLand', 'undercutLimitTeeth'})
    vol, bad = mesh_facts(pts, tris)
    check('the plain gear is a closed mesh whose volume is the one '
          'the math object states',
          bad == 0 and abs(abs(vol) - gear_volume(g['object']))
          < 1e-3 * abs(vol), f'{bad} open edges, {vol}')
    big = gear_coherence({'module': 1.0, 'teeth': 60,
                          'face_width': 5.0, 'bore_radius': 3.0})
    radii = [math.hypot(p[0], p[1])
             for p in gear_profile(big['object'])]
    check('a HIGH tooth count (base circle inside the root circle) '
          'starts its flank at the root circle — the outline never '
          'dips below the root',
          big['object']['r_b'] < big['object']['r_f']
          and abs(min(radii) - big['object']['r_f']) < 1e-9,
          f'min r {min(radii)}')

    print('== suite: fit clearance — every surface steps back ==')
    C = 0.15
    gc = gear_coherence({**SPUR, 'fit_clearance': C})
    o0, o1 = g['object'], gc['object']
    check('tip and root both step back by the clearance',
          abs(o0['r_a'] - o1['r_a'] - C) < 1e-12
          and abs(o0['r_f'] - o1['r_f'] - C) < 1e-12
          and gc['derived']['fitClearance'] == C)
    check('the tooth at the pitch circle thins by 2c / cos(alpha) '
          '(the arc a flank offset of c takes)',
          abs(g['derived']['toothThicknessAtPitch']
              - gc['derived']['toothThicknessAtPitch']
              - 2 * C / math.cos(o0['alpha'])) < 1e-6)
    # MEASURED: the offset flank is c away from the theoretical one
    # along its whole length (dense theoretical flank, tooth 0).
    fine = gear_profile(o0, flank_samples=400)[:401]
    cut = gear_profile(o1, flank_samples=12)[:13]
    inside = [p for p in cut
              if o0['r_b'] + 0.3 < math.hypot(p[0], p[1])
              < o1['r_a'] - 0.05]
    gaps = [_dist_to_polyline(p, fine) for p in inside]
    check('MEASURED on the drawn flank: every point of the cut '
          'flank lies the clearance away from the theoretical '
          'flank (a true offset, within 2 micrometres)',
          len(gaps) >= 6
          and all(abs(d - C) < 2e-3 for d in gaps),
          f'{[round(d, 4) for d in gaps]}')
    check('a clearance that eats the whole tooth tip refuses, '
          'naming fit_clearance',
          (lambda r: not r['ok']
           and 'fit_clearance' in r['refusals'][0])(
              gear_coherence({**SPUR, 'fit_clearance': 1.2})))
    check('a negative clearance refuses',
          not gear_coherence({**SPUR, 'fit_clearance': -0.1})['ok'])

    print('== suite: the internal (ring) gear ==')
    RING = {'kind': 'internal', 'module': 1.5, 'teeth': 54,
            'face_width': 10.0, 'rim_thickness': 4.0}
    r = gear_coherence(RING)
    d = r.get('derived', {})
    check('an internal gear coheres: tips INSIDE the pitch circle '
          '(r_p - m), roots outside (r_p + 1.25 m), the rim beyond',
          r['ok'] and abs(d['pitchRadius'] - 40.5) < 1e-9
          and abs(d['tipRadius'] - 39.0) < 1e-9
          and abs(d['rootRadius'] - 42.375) < 1e-9
          and abs(d['rimRadius'] - 46.375) < 1e-9
          and d['kind'] == 'internal' and d['tipLand'] > 0,
          str(r.get('refusals')))
    prof = gear_profile(r['object'])
    radii = [math.hypot(p[0], p[1]) for p in prof]
    check('its outline is the OPENING: radius runs from the tooth '
          'tips out to the roots, 54 times round',
          abs(min(radii) - 39.0) < 1e-9
          and abs(max(radii) - 42.375) < 1e-9
          and sum(1 for i in range(len(radii))
                  if radii[i - 1] < 40.5 <= radii[i]) == 54)
    pts, tris = gear_mesh(r['object'])
    vol, bad = mesh_facts(pts, tris)
    check('the ring is a closed mesh, faces outward, and its '
          'volume is rim disc minus opening, times the face',
          bad == 0 and vol > 0
          and abs(vol - gear_volume(r['object'])) < 2e-3 * vol,
          f'{bad} open edges, mesh {vol}, object '
          f'{gear_volume(r["object"])}')
    check('the space of the ring at the pitch circle is as wide as '
          'the tooth of the external gear it meshes with (same '
          'module, no shift): pi m / 2',
          abs(d['spaceWidthAtPitch'] - math.pi * 1.5 / 2) < 1e-6)
    low = gear_coherence({**RING, 'teeth': 30})
    check('a ring whose tooth tips reach inside its own base '
          'circle refuses, naming the addendum that clears it and '
          'the tooth count that needs none',
          not low['ok'] and 'addendum_coeff <= 0.90' in
          low['refusals'][0] and '>= 34 teeth' in low['refusals'][0],
          str(low.get('refusals')))
    check('and coheres once the tips are shortened to that value',
          gear_coherence({**RING, 'teeth': 30,
                          'addendum_coeff': 0.9})['ok'])
    check('no rim stated refuses, naming both rim knobs and where '
          'the roots sit',
          (lambda q: not q['ok'] and 'rim_radius' in q['refusals'][0]
           and 'rim_thickness' in q['refusals'][0])(
              gear_coherence({k: v for k, v in RING.items()
                              if k != 'rim_thickness'})))
    check('a rim inside the tooth roots refuses',
          not gear_coherence({**RING, 'rim_thickness': None,
                              'rim_radius': 42.0})['ok'])
    check('a bore on an internal gear refuses (its opening is the '
          'tooth circle)',
          not gear_coherence({**RING, 'bore_radius': 3.0})['ok'])
    rc = gear_coherence({**RING, 'fit_clearance': C})
    check('clearance on a ring steps the material back too: tips '
          'and roots move OUT by c, the space widens',
          rc['ok']
          and abs(rc['derived']['tipRadius'] - 39.0 - C) < 1e-9
          and abs(rc['derived']['rootRadius'] - 42.375 - C) < 1e-9
          and rc['derived']['spaceWidthAtPitch']
          > d['spaceWidthAtPitch'])
    check('an unknown kind refuses, naming the kinds',
          (lambda q: not q['ok'] and 'internal' in q['refusals'][0])(
              gear_coherence({**SPUR, 'kind': 'bevel'})))

    print('== suite: helical and herringbone teeth ==')
    HB = {**SPUR, 'center': [0, 0, 0], 'axis': 'z',
          'helix_angle_deg': 25.0, 'herringbone': True}
    h = gear_coherence(HB)
    ho = h['object']
    k = 8.0 * math.tan(math.radians(25.0)) / 18.0
    check('a herringbone gear coheres and states its form, hand, '
          'the turn of each half and an EVEN slice count',
          h['ok'] and h['derived']['toothForm'] == 'herringbone'
          and h['derived']['hand'] == 'right'
          and abs(h['derived']['twistDeg']
                  - math.degrees(k / 2)) < 1e-5
          and h['derived']['slices'] % 2 == 0
          and h['derived']['slices'] >= 2)
    check('the V: bottom and top slices sit at the same angle, the '
          'middle slice is turned by the half-face twist from them',
          abs(gear_twist(ho, 0.0) - gear_twist(ho, 1.0)) < 1e-12
          and abs(gear_twist(ho, 0.5)) < 1e-12
          and abs(gear_twist(ho, 0.0) + k / 2) < 1e-12)
    pts, tris = gear_mesh(ho)
    vol, bad = mesh_facts(pts, tris)
    n = len(gear_profile(ho))
    check('the herringbone solid is a closed mesh of stacked '
          'slices with the plain gear\'s volume (a twist moves no '
          'material)',
          bad == 0 and len(pts) == (ho['slices'] + 3) * n
          and abs(abs(vol) - gear_volume(g['object']))
          < 5e-3 * abs(vol),
          f'{bad} open edges, {vol} vs {gear_volume(g["object"])}')
    top = [p for p in pts if abs(p[2] - 4.0) < 1e-9][:n]
    bot = [p for p in pts if abs(p[2] + 4.0) < 1e-9][:n]
    check('top and bottom outlines of the herringbone are the SAME '
          'outline (it prints flat on either face)',
          all(abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9
              for a, b in zip(top, bot)))
    hx = gear_coherence({**HB, 'herringbone': False})
    check('a plain helical gear turns steadily: top is ahead of '
          'bottom by the whole-face twist, right-hand for a '
          'positive angle',
          hx['ok'] and hx['derived']['toothForm'] == 'helical'
          and abs(gear_twist(hx['object'], 1.0)
                  - gear_twist(hx['object'], 0.0) - k) < 1e-12)
    left = gear_coherence({**HB, 'helix_angle_deg': -25.0})
    check('a negative angle is the left hand (the mate of an '
          'external gear), mirrored turn',
          left['derived']['hand'] == 'left'
          and abs(gear_twist(left['object'], 0.0)
                  + gear_twist(ho, 0.0)) < 1e-12)
    check('herringbone without an angle refuses, naming '
          'helix_angle_deg',
          (lambda q: not q['ok']
           and 'helix_angle_deg' in q['refusals'][0])(
              gear_coherence({**SPUR, 'herringbone': True})))
    check('a lean of 45 degrees or more refuses',
          not gear_coherence({**SPUR, 'helix_angle_deg': 50})['ok'])
    rh = gear_coherence({'kind': 'internal', 'module': 1.5,
                         'teeth': 54, 'face_width': 10.0,
                         'rim_thickness': 4.0, 'fit_clearance': C,
                         'helix_angle_deg': -25.0,
                         'herringbone': True})
    pts, tris = gear_mesh(rh['object'])
    vol, bad = mesh_facts(pts, tris)
    check('a herringbone RING with clearance is a closed, outward '
          'mesh with the volume its math object states',
          rh['ok'] and bad == 0 and vol > 0
          and abs(vol - gear_volume(rh['object'])) < 5e-3 * vol,
          f'{bad} open edges, {vol} vs '
          f'{gear_volume(rh["object"])}')

    print('== suite: the generated root (rounded rack tip) ==')
    from mathshapes.custom.gear_geometry import _inv_at
    from mathshapes.custom.gear_root import root_fillet
    for c_fit in (0.0, C):
        gr = gear_coherence({**SPUR, 'root_fillet_coeff': 0.38,
                             'fit_clearance': c_fit})
        o = gr['object']
        fil = root_fillet(o, 6)
        offs = (math.pi / 36 - c_fit / o['r_b']
                + math.tan(o['alpha']) - o['alpha'])
        check(f'clearance {c_fit:g}: the fillet starts ON the root '
              f'circle and ends exactly on the involute (same '
              f'radius, same angle) at or above the base circle',
              abs(fil[0][0] - o['r_f']) < 1e-9
              and fil[-1][0] >= o['r_b']
              and abs(fil[-1][1] - (offs - _inv_at(
                  o['r_b'], fil[-1][0]))) < 1e-9,
              f'{fil[0]}, {fil[-1]}')
    gr = gear_coherence({**SPUR, 'root_fillet_coeff': 0.38})
    check('the standard rack (0.38) on 18 teeth: the involute '
          'starts just above the base circle, and the derived '
          'block says where (formRadius) and the rounding used',
          gr['derived']['baseRadius'] < gr['derived']['formRadius']
          < gr['derived']['baseRadius'] + 0.01
          and abs(gr['derived']['rootFilletRadius'] - 0.76) < 1e-9)
    pts, tris = gear_mesh(gr['object'])
    vol, bad = mesh_facts(pts, tris)
    check('a gear with a generated root is a closed mesh, and it '
          'has LESS material than the plain root left in the '
          'corners (the room a mating tip needs)',
          bad == 0 and abs(abs(vol) - gear_volume(gr['object']))
          < 1e-3 * abs(vol)
          and gear_volume(gr['object']) < gear_volume(g['object']),
          f'{bad} open edges')
    check('a rounding too small for the tooth count refuses as '
          'UNDERCUT, naming the rounding that clears it',
          (lambda q: not q['ok'] and 'UNDERCUTS' in q['refusals'][0]
           and '>= 0.30' in q['refusals'][0])(
              gear_coherence({**SPUR, 'root_fillet_coeff': 0.2})))
    check('a rounding wider than the rack tip refuses with the '
          'largest that fits; on an internal gear it refuses too',
          'between 0 and 0.47' in gear_coherence(
              {**SPUR, 'root_fillet_coeff': 0.6})['refusals'][0]
          and not gear_coherence(
              {**RING, 'root_fillet_coeff': 0.38})['ok'])

    print('== suite: the bore (what goes into the centre) ==')
    HEX = {'module': 2.0, 'teeth': 18, 'face_width': 8.0,
           'bore_sides': 6, 'bore_across_flats': 6.35,
           'rotation_deg': 10.0}
    gh = gear_coherence(HEX)
    hp, ht = gear_mesh(gh['object'])
    hn = len(gear_profile(gh['object']))
    reach = [math.hypot(p[0], p[1]) for p in hp[-hn:]]
    check('a hex bore coheres and derives its corner radius from '
          'the width across flats',
          gh['ok'] and gh['derived']['boreSides'] == 6
          and gh['derived']['boreAcrossFlats'] == 6.35
          and abs(gh['derived']['boreCornerRadius']
                  - 3.175 / math.cos(math.pi / 6)) < 1e-6)
    check('its wall runs from the flats (half the width) out to the '
          'corners, and the solid is a closed mesh',
          abs(min(reach) - 3.175) < 2e-3
          and abs(max(reach) - 3.175 / math.cos(math.pi / 6)) < 2e-3
          and mesh_facts(hp, ht)[1] == 0,
          f'{min(reach):.4f}..{max(reach):.4f}')
    check('the volume the object states is the volume of the mesh '
          '(the hexagon removed, not a disc)',
          abs(gear_volume(gh['object']) - mesh_facts(hp, ht)[0])
          < 1e-6 * gear_volume(gh['object']),
          f'{gear_volume(gh["object"])} vs {mesh_facts(hp, ht)[0]}')
    check('a round bore is unchanged by the new knobs (same volume '
          'as the disc removed)',
          abs(gear_volume(gear_coherence(
              {**SPUR, 'bore_radius': 3.0})['object'])
              - (gear_volume(gear_coherence(
                  {**SPUR, 'bore_radius': 1e-9})['object'])
                 - math.pi * 9.0 * SPUR['face_width'])) < 1e-6)
    check('both bores stated at once refuses; a bore whose corners '
          'pass the tooth roots refuses; fewer than 3 sides refuses',
          'state the bore once' in gear_coherence(
              {**HEX, 'bore_radius': 2.0})['refusals'][0]
          and 'corners of the bore' in gear_coherence(
              {**HEX, 'bore_across_flats': 60.0})['refusals'][0]
          and 'bore_sides must be' in gear_coherence(
              {**HEX, 'bore_sides': 2})['refusals'][0])
    check('a straight-sided bore refuses on a one-way helix (it '
          'would be twisted) and coheres on a herringbone',
          'spur and herringbone' in gear_coherence(
              {**HEX, 'helix_angle_deg': 20.0})['refusals'][0]
          and gear_coherence({**HEX, 'helix_angle_deg': 20.0,
                              'herringbone': True})['ok'])
    hb, hbt = gear_mesh(gear_coherence(
        {**HEX, 'helix_angle_deg': 20.0,
         'herringbone': True})['object'])
    check('and on that herringbone the hex is the same at the bottom '
          'and the top (closed mesh)',
          mesh_facts(hb, hbt)[1] == 0)

    print('== suite: rotation, and the shape door ==')
    turned = gear_coherence({**SPUR, 'center': [0, 0, 0],
                             'axis': 'z', 'rotation_deg': 10.0})
    p0 = gear_profile(g['object'])[5]
    p1 = gear_profile(turned['object'])[5]
    check('rotation_deg turns the whole outline about the axis',
          abs(math.atan2(p1[1], p1[0]) - math.atan2(p0[1], p0[0])
              - math.radians(10.0)) < 1e-9
          and turned['derived']['rotationDeg'] == 10.0)
    from mathshapes.custom.shape_analysis import (
        sample_surface, shape_properties,
    )
    rows = {
        'ring': types.SimpleNamespace(
            name='ring', family='gear',
            parameters_json=json.dumps(
                {**RING, 'helix_angle_deg': -25.0,
                 'herringbone': True, 'fit_clearance': C})),
    }
    mgr = types.SimpleNamespace(
        objectTables={'MathShapeDefinition': rows})
    props = shape_properties(mgr, 'ring')
    surf = sample_surface(mgr, 'ring', n=32)
    check('through the shape door a ring row gives its volume, a '
          'box out to the RIM, and a herringbone surface',
          props.get('ok') and surf.get('ok')
          and abs(props['boundingBox'][0][1]
                  - props['derived']['rimRadius']) < 1e-3
          and 'herringbone' in surf['method']
          and mesh_facts(surf['points'], surf['triangles'])[1] == 0,
          str(props.get('error') or surf.get('error')))

    failed = [label for label, ok in _results if not ok]
    print(f'\n{len(_results) - len(failed)}/{len(_results)} checks '
          f'passed' + (f'; FAILED: {failed}' if failed else ''))
    raise SystemExit(1 if failed else 0)


if __name__ == '__main__':
    main()
