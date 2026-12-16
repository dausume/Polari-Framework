"""
@module motors.custom.axf_mech_suggest

A SUGGESTED mechanical kit for an axial-flux design that states none (arc gdt / axf, "every motor assembles"). The kit
is a knob: it is shown with every number's basis and with what motors-axf-assembly-check would say if it were
adopted; it is never written into the design. A design adopts it by putting it in its params' 'mechanical' block.

Derivation (each step names its source):
  free inner radius  coreless dual rotor: the smaller of the coil inner edge (coil pitch radius - coil OD / 2) and the
                     magnet inner edge; dual stator (SRM): the tooth inner radius. A design whose casing plates state a
                     centre hole names its own bearing seat: only a bearing of that OD is taken.
  seat wall          4 mm: v1909's printed bearing plate (rim R18 round the R14 bore, bearing_plate.fcstd)
  bearing            mech catalog deep-groove bearings (bearing-ball, not flanged) plus v1909's ordered 6001; fits
                     when OD / 2 + wall <= the free radius; the largest bore wins (stiffest shaft), then the smallest OD
  shaft              the mech rod of that bore (ISO 286 h6); none -> the bearing is skipped
  collars, seat      v1909's pattern as the owner chose it 2026-12-16: four collars (set-screw at 12 mm as v1909;
                     a cited clamp collar where no set-screw one is cited - the owner, same day), the two bearing-seat
                     options kept, ream-h7 with its shoulder selected as the owner's default, v1909's 12 / 15
                     spacer with the 12 mm collars
  printed rotor bore shaft + 0.3: v1909's printed plate (R6.15 on its 12 mm shaft)
  radial rooms       v1909's: 1 mm round the rotor (70 in the 72 spacer) -> casing ring bore = rotor OD + 2;
                     3 mm round the collar (22 in the 28 stator bore) -> stator bore = collar OD + 6, kept inside the
                     coil inner edge; a dual-stator design's hub is its bearing seat (no collar passes through)
Not judged: bearing load and life, shaft deflection, torque transfer rotor -> shaft.
"""
import copy
import json

from motors.axial_flux_seed import V1909_MECHANICAL as V

SEAT_WALL_MM = 4.0
#: v1909's radial rooms: rotor OD 70 in the casing spacer bore 72; collar OD 22 in the stator bore 28
ROTOR_ROOM_MM = round((V['casing']['bore_d_mm'] - V['rotor']['od_mm']) / 2, 3)
COLLAR_ROOM_MM = round((V['stator']['bore_d_mm'] - V['axial_retention']['collar_od_mm']) / 2, 3)
SEAT_WALL_BASIS = 'v1909 bearing_plate.fcstd: rim R18 round the R14 bearing bore'
PRINTED_BORE_OVERSIZE_MM = round(V['rotor']['bore_d_mm']['printed'] - V['rotor']['bore_d_mm']['steel'], 3)
TOPOLOGIES = ('axial-dual-rotor-coreless', 'axial-dual-stator')
#: clamp collars where no set-screw collar of the bore is cited (the owner, 2026-12-16: "clamp collars should be fine")
CLAMP_COLLARS = {
    8.0: dict(part='Ruland MCL-8-F', kind='clamp-collar', collar_od_mm=18.0, collar_width_mm=9.0,
              bore_tol_mm=[0.012, 0.050], face_tir_mm=0.05,
              source='Ruland MCL-8-F product sheet (docs.rs-online.com/09ba/0900766b816574f5.pdf, sha256 '
                     'd8a0cdfec69e34c73565ed26049a17541c0da10d7eb6dead6ddd5802f355a176): 8 bore, 18 OD, 9 wide, '
                     'one piece, bore +0.012 .. +0.050, face to bore TIR <= 0.05'),
}


def _bearings():
    from mech.mech_catalog_seed import SEED_PART_VARIANTS
    out = []
    for v in SEED_PART_VARIANTS:
        if v.get('family_ref') != 'bearing-ball':
            continue
        d = json.loads(v.get('dims_json') or '{}')
        if d.get('flanged'):
            continue
        out.append(dict(designation=v['designation'].replace('Ball bearing ', ''), d_mm=float(d['id']),
                        D_mm=float(d['od']), B_mm=float(d['w']), part_ref=v['name'], source='mech catalog'))
    b = V['bearings']
    out.append(dict(designation=b['designation'], d_mm=b['d_mm'], D_mm=b['D_mm'], B_mm=b['B_mm'], part_ref='',
                    source='v1909 ' + b['source'], **{k: b[k] for k in ('inner_land_d_mm', 'outer_ring_id_mm',
                                                                       'sealing') if k in b}))
    return out


def _rods():
    from mech.mech_catalog_seed import SEED_PART_VARIANTS
    rods = {}
    for v in SEED_PART_VARIANTS:
        if v.get('family_ref') == 'rod':
            d = float(json.loads(v['dims_json'])['d'])
            rods.setdefault(d, v['name'])               # the first (shortest) rod of each diameter
    return rods


def free_radius(P, topology):
    """(radius mm, basis, stated seat OD or None)."""
    if topology == 'axial-dual-stator':
        r = P.get('tooth_ri_mm')
        return (float(r), 'tooth inner radius %g' % r, None) if r else (None, 'no tooth_ri_mm', None)
    rc = P.get('coil_pitch_radius_mm', 0) - P.get('coil_od_mm', 0) / 2.0
    rm = P.get('magnet_pitch_radius_mm', 0) - P.get('magnet_d_mm', 0) / 2.0
    if rc <= 0 or rm <= 0:
        return None, 'coil or magnet radii not stated', None
    r = min(rc, rm)
    seat = next((float(c['id_mm']) for c in P.get('casing_parts') or [] if c.get('id_mm') and c['id_mm'] < 2 * r),
                None)
    return r, 'min(coil inner edge %.2f, magnet inner edge %.2f)' % (rc, rm), seat


def candidates(P, topology):
    r, basis, seat = free_radius(P, topology)
    if r is None:
        return r, basis, seat, []
    rods = _rods()
    out = []
    for b in _bearings():
        why = []
        if seat is not None and b['D_mm'] != seat:
            continue
        if b['D_mm'] / 2.0 + SEAT_WALL_MM > r:
            continue
        if b['d_mm'] not in rods:
            why.append('no mech rod of %g mm' % b['d_mm'])
        out.append(dict(b, shaft_ref=rods.get(b['d_mm']), fits=not why, why='; '.join(why) or 'fits'))
    out.sort(key=lambda c: (not c['fits'], -c['d_mm'], c['D_mm']))
    return r, basis, seat, out


def kit(P, topology, pick):
    d = pick['d_mm']
    vr = V['axial_retention']
    if d == vr['collar_bore_mm']:
        col = dict(kind=vr['kind'], collar_od_mm=vr['collar_od_mm'], collar_width_mm=vr['collar_width_mm'],
                   source=vr['source'], spacer=dict(vr['spacer']))
    elif d in CLAMP_COLLARS:
        col = dict(CLAMP_COLLARS[d])
    else:
        col = dict(kind='set-screw-collar', collar_od_mm=None, collar_width_mm=None,
                   source='no cited collar of this bore (mech has no collar family)')
    seat = copy.deepcopy(V['bearing_seat'])
    from tolerancing.custom.bearing_abutment import abutment
    ab = abutment(pick['designation'])
    for o in seat['options']:
        if o['key'] == 'ream-h7':
            o['tool'] = 'reamer %g H7' % pick['D_mm']
            o['axial_stop'] = ('printed shoulder on each seat\'s inner face, bore Da max %g less the level tolerance '
                               '(%s)' % (ab['Da_max_mm'], ', '.join(ab['sources']))) if ab else None
    seat.update(bore_d_mm=pick['D_mm'], seat_length_mm=None,
                selected_option='ream-h7' if ab else None,
                default_decision='as v1909: ream-h7 with the shoulder (the owner\'s default, 2026-12-16)' if ab else
                'no default: no maker abutment data for the shoulder',
                source='suggested: printed seat of the bearing OD (%s)' % (
                    'the design\'s own casing plate hole' if topology != 'axial-dual-stator' else
                    'in the design\'s PLA hub'),
                part='casing plate' if topology != 'axial-dual-stator' else 'stator hub (PLA)')
    if topology == 'axial-dual-stator':
        placement = [dict(at='outboard of bearing A'), dict(at='rotor hub, side A'), dict(at='rotor hub, side B'),
                     dict(at='outboard of bearing B')]
        order = ['collar (outboard A)', 'bearing A in stator A\'s hub', 'collar (rotor side A)', 'rotor',
                 'collar (rotor side B)', 'bearing B in stator B\'s hub', 'collar (outboard B)']
        rotor = dict(od_mm=2 * P['tooth_ro_mm'], basis='segments reach the tooth outer radius (assumed)')
        stator = dict(od_mm=P.get('stator_d_mm'), bore_d_mm=pick['D_mm'], holds_bearing=True,
                      bore_note='the stator hub is the bearing seat; the collars sit between stator and rotor')
    else:
        placement = [dict(at='outboard of bearing A'), dict(at='rotor A hub'), dict(at='rotor B hub'),
                     dict(at='outboard of bearing B')]
        order = ['collar (outboard A)', 'bearing A in casing plate A', 'rotor A + collar', 'stator',
                 'rotor B + collar', 'bearing B in casing plate B', 'collar (outboard B)']
        rotor = dict(od_mm=P.get('rotor_disc_d_mm'))
        rc = P['coil_pitch_radius_mm'] - P['coil_od_mm'] / 2.0
        sb = round((col.get('collar_od_mm') or 0) + 2 * COLLAR_ROOM_MM, 3) if col.get('collar_od_mm') else None
        stator = dict(od_mm=P.get('stator_d_mm'), bore_d_mm=sb if sb and sb < 2 * rc else None,
                      bore_note=('collar OD + 2 x %g (v1909\'s collar room); at most %.1f (the coil inner edge)'
                                 % (COLLAR_ROOM_MM, 2 * rc)) if sb and sb < 2 * rc else
                      'not designed: no collar OD, or it does not fit inside the coil inner edge %.1f' % (2 * rc))
    rotor['bore_d_mm'] = {'printed': round(d + PRINTED_BORE_OVERSIZE_MM, 3)}
    rotor['bore_basis'] = 'shaft + %g: v1909\'s printed rotor plate' % PRINTED_BORE_OVERSIZE_MM
    plates = [c for c in P.get('casing_parts') or [] if c.get('id_mm') == pick['D_mm']]
    ring = [c for c in P.get('casing_parts') or [] if c.get('id_mm', 0) > (rotor['od_mm'] or 0)]
    ring_bore = ring[0]['id_mm'] if ring else (round(rotor['od_mm'] + 2 * ROTOR_ROOM_MM, 3) if rotor.get('od_mm')
                                               else None)
    return {
        'suggested': True,
        'source': 'motors-axf-mechanical-suggest (derived; not adopted)',
        'shaft': dict(d_mm=d, tolerance_class='h6', part_ref=pick['shaft_ref'], length_mm=None,
                      basis='the mech rod of the bearing bore'),
        'bearings': dict(count=2, designation=pick['designation'], d_mm=d, D_mm=pick['D_mm'], B_mm=pick['B_mm'],
                         source=pick['source'], part_ref=pick['part_ref'],
                         **{k: pick[k] for k in ('inner_land_d_mm', 'outer_ring_id_mm', 'sealing') if k in pick}),
        'bearing_seat': seat,
        'axial_retention': dict(col, count=4, collar_bore_mm=d, placement=placement),
        'rotor_mount': dict(kind='printed hub between set-screw collars', basis='v1909 pattern; not drawn'),
        'rotor': rotor,
        'stator': stator,
        'casing': dict(od_mm=(plates[0]['od_mm'] if plates else None), plate_t_mm=(plates[0]['t_mm'] if plates
                       else None), bore_d_mm=ring_bore,
                       note='the design\'s own ring' if ring else 'suggested ring: rotor OD + 2 x %g (v1909\'s rotor '
                       'room: rotor 70 in the 72 spacer)' % ROTOR_ROOM_MM),
        'axial_arrangement': dict(order=order, positions='not drawn', basis='v1909 four-collar pattern'),
    }


def suggest_for(manager, row):
    from motors.custom.axf_assembly import assembly_checks
    try:
        P = json.loads(getattr(row, 'params_json', '') or '{}')
    except ValueError:
        P = {}
    top = getattr(row, 'topology', '')
    if isinstance(P.get('mechanical'), dict):
        return dict(design=row.name, verdict='not needed', why='the design states its mechanical parts')
    if top not in TOPOLOGIES:
        return dict(design=row.name, verdict='refused', why='topology %r has no derivation rule' % top)
    r, basis, seat, cands = candidates(P, top)
    ok = [c for c in cands if c['fits']]
    if not ok:
        return dict(design=row.name, verdict='unknown', free_radius_mm=r, free_radius_basis=basis,
                    why='no catalog bearing with a mech rod fits (%s)' % basis, candidates=cands)
    M = kit(P, top, ok[0])
    P2 = dict(P, mechanical=M)
    checks = assembly_checks(manager, P2)
    worst = 'fails' if any(c['verdict'] == 'fails' for c in checks) else \
        'unknown' if any(c['verdict'] == 'unknown' for c in checks) else 'passes'
    return dict(design=row.name, verdict='suggested', free_radius_mm=round(r, 3), free_radius_basis=basis,
                stated_seat_od_mm=seat, seat_wall_mm=SEAT_WALL_MM, seat_wall_basis=SEAT_WALL_BASIS,
                pick=ok[0]['designation'], candidates=cands, mechanical=M, if_adopted=worst,
                if_adopted_checks={c['check']: c['verdict'] for c in checks},
                not_judged='bearing load and life, shaft deflection, torque transfer rotor -> shaft')


def axf_mechanical_suggest(manager=None, design=''):
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('MotorDesignDefinition') or {}).values())
    pick = [r for r in rows if not design or getattr(r, 'name', '') == design]
    if design and not pick:
        return dict(ok=False, verdict='refused', why='no MotorDesignDefinition %r' % design)
    out = [suggest_for(manager, r) for r in pick]
    return dict(ok=True, designs=len(out), summary={o['design']: o['verdict'] + (
        ' (%s; if adopted: %s)' % (o['pick'], o['if_adopted']) if o['verdict'] == 'suggested' else '')
        for o in out}, results=out, applied=False,
        basis='a knob: shown, never written into a design (D-knobs); derivation in the module docstring')
