"""
@module mech.custom.assembly_jigs

Printed locating jigs for slide-in T-nuts (Dustin 2026-11-29: "always make jig parts whenever slide-in or drop-in nuts
are used"; "steps for how we fasten the jig to ensure the location and rigidity of the nuts"). Generated from scratch,
per member and slot face that carries such nuts, as MathShape primitive rows (boxes, union) interpreted by the existing
FreeCAD interpreter (families/corner_cube.native_shape), the same path every family part takes. No third-party design.

THE FORM: a slot COMB lying on the slot face, in the member's own frame (so identical members get one design, by hash):
  spine   on the face over the nut run, the member's width, JIG['spine_mm'] thick
  lip     hooks over the member's START end face (datum 1: the end face), JIG['lip_depth_mm'] down past the face
  teeth   in the slot opening (datum 2: the slot), between the T-nut stems and from the end face to the first stem: each
          stem sits in a gap of the stem length + 2 x JIG['clearance_mm'], so a nut cannot slide along the slot; the
          slot itself stops it turning (the T-nut is wider than the opening both ways)
It is fitted on the bench right after the T-nuts are slid in (the member alone, both ends open), held by hand by its lip
and its teeth (a clearance fit: no fastener), and WITHDRAWN on the bench before the member goes in, because its lip
covers the end face that seats on the corner part and its spine covers the face the mating parts seat on. After that
the nuts are held at their place by friction only until their screws start: the steps say so.

Every dimension is a stated knob (JIG, basis 'knob'); none is a sourced value. T-nut length and slot opening come from
the rows (the T-nut recipe's length_mm, the slot feature's opening).

-> jig_bodies(manager, model): {jig id: body dict} added to the model as temporary tool bodies (role 'tool').
"""
from mech.custom import fastener_choice as _fc
import json
import math
import os

from mech.custom.library_rows import _all, _g

VERSION = 'asm-jig-1'
#: stated knobs (basis: knob; printed PLA tool, 0.4 mm nozzle multiples where it matters)
#: r10 (Dustin 2026-11-30: "the flanges for gripping seem a bit unrealistically long ... switch to straight alignment
#: edges"): every FENCE (a straight lip or tab bearing on an external reference face) is sized by one stated rule:
#:   thickness = 2 x the printed wall (flat_slot.NUT_WALL_MM 0.8 = 2 nozzle widths of 0.4: a stated convention)
#:   engage    = the depth it reaches down its reference face: a stated knob, enough to register, no more
#: Both unsourced (knobs). Nothing reaches further round a part than its reference face.
FENCE = dict(wall_mm=1.6, engage_mm=3.0, basis='knob (stated; thickness = 2 x NUT_WALL_MM 0.8; engage = registration '
                                               'depth on the reference face)')
JIG = dict(clearance_mm=0.3, spine_mm=3.0, lip_depth_mm=FENCE['engage_mm'], lip_mm=FENCE['wall_mm'],
           tooth_depth_mm=1.8, end_margin_mm=5.0, min_tooth_mm=1.0, material='pla')
#: r10: snap-fit clamps are NOT a default form (Dustin: the single rigid solid "phasing through other parts instead of
#: flexing"). Kept in the registry as a non-default option; enable only with an honest flex contract (see REGISTRY).
JIG_CLAMPS = False


def _jl(t, d):
    try:
        return json.loads(t) if t else d
    except (TypeError, ValueError):
        return d


def _tv(R, v):
    return [sum(R[k][i] * v[k] for k in range(3)) for i in range(3)]


def _rows(name, boxes):
    """MathShape rows (cm) for a union of local boxes [(lo, hi) mm]."""
    rows, refs = [], []
    for k, (lo, hi) in enumerate(boxes):
        n = '%s-b%02d' % (name, k)
        rows.append(dict(name=n, family='primitive', primitive_kind='box', provenance_id=VERSION,
                         parameters_json=json.dumps(dict(size=[(hi[i] - lo[i]) / 10 for i in range(3)],
                                                         center=[(hi[i] + lo[i]) / 20 for i in range(3)]),
                                                    sort_keys=True)))
        refs.append(n)
    bounds = [[min(b[0][i] for b in boxes) / 10 - 0.1, max(b[1][i] for b in boxes) / 10 + 0.1] for i in range(3)]
    rows.append(dict(name=name, family='csg', csg_json=json.dumps(dict(op='union', shapes=refs)), parameters_json='{}',
                     bounds_json=json.dumps(bounds), provenance_id=VERSION))
    return rows


def jig_bodies(manager, model):
    """The jigs a model needs: one per (member, slot face) carrying slide-in T-nuts."""
    from mech.custom.assembly_geometry import sha
    feats = {}

    def feature(n):
        if n not in feats:
            feats[n] = next((f for f in _all(manager, 'MechFeature') if _g(f, 'name') == n), None)
        return feats[n]
    var = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
    bodies = model['bodies']
    runs = {}
    for j in model['joints']:
        if not j['valid'] or not j['fb']:
            continue
        fb = feature(j['fb'])
        if fb is None or _g(fb, 'kind') != 'slot':
            continue
        mem = j['b']
        out = tuple(int(round(x)) for x in _jl(_g(fb, 'dims_json'), {}).get('outward', [0, 1, 0])[:3])
        for f in j['fasteners']:
            b = bodies.get(f)
            if b is None or not (b['variant'] or '').startswith('gen-tslot-nut'):
                continue
            r = runs.setdefault((mem, out), dict(member=mem, out=out, nuts=[],
                                                 opening=float(_jl(_g(fb, 'dims_json'), {}).get('opening', 8.0))))
            if f not in [n['id'] for n in r['nuts']]:
                r['nuts'].append(dict(id=f, variant=b['variant']))
            sc = next((x for x in j['fasteners'] if _fc.is_headed_screw((bodies[x]['variant'] or ''))), None)
            if sc and 'dk' not in r:
                from mech.custom.assembly_geometry import variant_spec
                r['dk'] = float(variant_spec(manager, bodies[sc]['variant'])['spec']['dk'])
    out_bodies = {}
    for (mem, out), r in sorted(runs.items()):
        mb = bodies[mem]
        Rm, pm = mb['rot'], mb['pos']
        dims = _jl(_g(var.get(mb['variant']), 'dims_json'), {})
        w_o = float(dims.get('width' if out[0] else 'height', 30.0))     # extent along the outward axis
        w_u = float(dims.get('height' if out[0] else 'width', 30.0))     # the other section axis
        f = w_o / 2.0
        ai = 0 if out[0] else 1                                           # local index of the outward axis
        ui = 1 - ai
        sgn = out[ai]
        zs = []
        for n in r['nuts']:
            p = _tv(Rm, [bodies[n['id']]['pos'][i] - pm[i] for i in range(3)])
            nl = float(_jl(_g(var.get(n['variant']), 'dims_json'), {}).get('length_mm', 11.5))
            zs.append((p[2], nl))
        zs.sort()
        c, k = JIG['clearance_mm'], JIG

        def box(o_lo, o_hi, u_lo, u_hi, z_lo, z_hi):
            lo, hi = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
            a, b2 = sorted((sgn * o_lo, sgn * o_hi))
            lo[ai], hi[ai] = a, b2
            lo[ui], hi[ui] = u_lo, u_hi
            lo[2], hi[2] = z_lo, z_hi
            return lo, hi
        z_end = zs[-1][0] + zs[-1][1] / 2 + k['end_margin_mm']
        boxes = [box(f, f + k['spine_mm'], -w_u / 2, w_u / 2, -k['lip_mm'], z_end),
                 box(f - k['lip_depth_mm'], f + k['spine_mm'], -w_u / 2, w_u / 2, -k['lip_mm'], 0.0)]
        tw = r['opening'] / 2 - c
        prev = 0.0
        for z, nl in zs + [(z_end + 1e9, 0.0)]:
            a, b2 = prev, min(z - nl / 2 - c, z_end)
            if b2 - a >= k['min_tooth_mm']:
                boxes.append(box(f - k['tooth_depth_mm'], f + 0.01, -tw, tw, a, b2))
            prev = z + nl / 2 + c
        # r8 (Dustin: "it was just missing the holes that would be needed for later fastening screws into the nuts"):
        # a screw-head hole (dk + 2 x SADDLE bore clearance) through the spine at every nut station
        holes = []
        if r.get('dk'):
            r_h = r['dk'] / 2.0 + SADDLE['bore_clear_mm']
            for z, _nl in zs:
                org = [0.0, 0.0, z]
                org[ai] = sgn * (f - k['tooth_depth_mm'] - 0.1)
                e = [0.0, 0.0, 0.0]
                e[ai] = float(sgn)
                holes.append(dict(kind='cylinder', r=round(r_h, 5), h=k['tooth_depth_mm'] + k['spine_mm'] + 0.3,
                                  origin=[round(x, 5) for x in org], axis=e))
        spec_id = sha(dict(v=VERSION, k=JIG, holes=holes, boxes=[[[round(x, 4) for x in b[0]], [round(x, 4) for x in b[1]]]
                                                                 for b in boxes]))[:12]
        name = 'jig:%s' % spec_id
        rows = _rows('jig-%s' % spec_id, boxes)
        jid = 'jig-%s-%s' % (mem, {(1, 0, 0): 'xp', (-1, 0, 0): 'xn', (0, 1, 0): 'yp', (0, -1, 0): 'yn'}.get(out, 'f'))
        out_world = [sum(Rm[i][kk] * out[kk] for kk in range(3)) for i in range(3)]
        out_bodies[jid] = dict(id=jid, variant=name, role='tool', pos=list(pm), rot=Rm, pose_basis='jig: in the member '
                               'frame of %s (in-use pose)' % mem, member=mem, face_out=[round(x, 9) for x in out_world],
                               nuts=[n['id'] for n in r['nuts']], temporary=True,
                               spec=dict(kind='csg', rows=rows, shape_ref='jig-%s' % spec_id) if not holes else
                               dict(kind='cut', base=dict(kind='csg', rows=rows, shape_ref='jig-%s' % spec_id),
                                    tool=_fuse(holes)),
                               design=dict(knobs=JIG, basis='knob (stated; no sourced value)', teeth=len(boxes) - 2,
                                           nut_stations_mm=[round(z, 3) for z, _l in zs], slot_opening_mm=r['opening'],
                                           screw_hole_d_mm=round(r['dk'] + 2 * SADDLE['bore_clear_mm'], 4) if holes
                                           else None,
                                           datum='%s start end face + '
                                           'its slot' % mem))
    return out_bodies


# ---- fastening-time holders: through-hole locating pins (Dustin 2026-11-29: "a jig part that is used temporarily to
# ensure alignment when performing screwing is necessary"; "a fixture that can be threaded through") ---------------
#
# WHY PINS, per joint (the other candidate forms, checked against these joints' geometry):
#   in-slot spacer comb  lies in the channel between the nuts; once the member is installed its slot ends are closed
#                        (cube keys, brackets, the next members), so after the screws it is trapped between fastened
#                        nuts: it would be a permanent product part, not a tool. Not used.
#   clip off the end face  the mating part (plate, bracket leg, tile, clamp washer) covers the slot opening exactly
#                        where the nuts are, so no clip can reach a nut stem at fastening time. Not used.
#   through-hole pin     every T-nut joint here has a through hole in its mating part (or a washer hole and a seam
#                        gap) on the screw axis: a printed pin goes through it into the T-nut's own stem hole and holds
#                        the nut on the screw axis; each pin is pulled and replaced by its screw one at a time. USED.
# A pin: shank diameter = the smallest hole it passes (mating bore, washer d1, T-nut stem hole) - 2 x PIN['clearance_mm'];
# it ends PIN['tip_gap_mm'] above the captive nut (it never enters the thread); a collar PIN['collar_mm'] high and
# hole + PIN['collar_over_mm'] wide sits on the mating part's outer face (where the screw head will bear).
PIN = dict(clearance_mm=0.15, tip_gap_mm=0.3, collar_mm=3.0, collar_over_mm=3.0, material='pla')


def _cyl_rows(name, parts):
    """MathShape rows (cm): union of z-axis cylinders [(r_mm, z0_mm, z1_mm)]."""
    rows, refs = [], []
    for k, (r, z0, z1) in enumerate(parts):
        n = '%s-c%02d' % (name, k)
        rows.append(dict(name=n, family='primitive', primitive_kind='cylinder', provenance_id=VERSION,
                         parameters_json=json.dumps(dict(radius=r / 10, height=(z1 - z0) / 10, axis='z',
                                                         center=[0, 0, (z0 + z1) / 20]), sort_keys=True)))
        refs.append(n)
    rmax = max(p[0] for p in parts)
    bounds = [[-rmax / 10 - 0.1, rmax / 10 + 0.1], [-rmax / 10 - 0.1, rmax / 10 + 0.1],
              [min(p[1] for p in parts) / 10 - 0.1, max(p[2] for p in parts) / 10 + 0.1]]
    rows.append(dict(name=name, family='csg', csg_json=json.dumps(dict(op='union', shapes=refs)), parameters_json='{}',
                     bounds_json=json.dumps(bounds), provenance_id=VERSION))
    return rows


def pin_bodies(manager, model):
    """One locating pin per screw that threads into a slide-in T-nut, posed in the screw's own frame (+z = insertion,
    z = 0 = the head's bearing face). -> {pin id: body dict}."""
    from mech.custom.assembly_geometry import sha
    feats = {}

    def feature(n):
        if n not in feats:
            feats[n] = next((f for f in _all(manager, 'MechFeature') if _g(f, 'name') == n), None)
        return feats[n]
    var = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
    bodies = model['bodies']
    out = {}
    for j in model['joints']:
        if not j['valid'] or not j['fasteners']:
            continue
        sc = next((f for f in j['fasteners'] if _fc.is_headed_screw((bodies[f]['variant'] or ''))), None)
        tn = next((f for f in j['fasteners'] if (bodies[f]['variant'] or '').startswith('gen-tslot-nut')), None)
        nut = next((f for f in j['fasteners'] if (bodies[f]['variant'] or '').startswith(('iso4035', 'gen-nut-'))), None)
        wsh = next((f for f in j['fasteners'] if (bodies[f]['variant'] or '').startswith('iso7093')), None)
        if not (sc and tn and nut) or 'pin-' + sc in out:
            continue
        holes = []
        fa = feature(j['fa']) if j['fa'] else None
        if fa is not None and _g(fa, 'kind') == 'bore':
            holes.append(('mating bore', float(_jl(_g(fa, 'dims_json'), {}).get('diameter_mm', 0) or 0)))
        tdims = _jl(_g(var.get(bodies[tn]['variant']), 'dims_json'), {})
        holes.append(('T-nut stem hole', float(tdims.get('hole_diameter_mm', 0) or 0)))
        if wsh:
            holes.append(('washer d1', float(_jl(_g(var.get(bodies[wsh]['variant']), 'dims_json'), {}).get('d1_min', 0))))
        holes = [h for h in holes if h[1] > 0]
        dmin = min(h[1] for h in holes)
        d_pin = round(dmin - 2 * PIN['clearance_mm'], 4)
        ax = bodies[sc]['insert_axis']
        ps = bodies[sc]['pos']
        R_n = bodies[nut]['rot']
        m_n = float(_jl(_g(var.get(bodies[nut]['variant']), 'dims_json'), {}).get('m', 0))
        top = [bodies[nut]['pos'][i] + R_n[i][2] * m_n for i in range(3)]       # the nut face toward the screw head
        tip = sum((top[i] - ps[i]) * ax[i] for i in range(3)) - PIN['tip_gap_mm']
        if tip <= 0:
            continue
        r_col = (dmin + PIN['collar_over_mm']) / 2
        parts = [(d_pin / 2, 0.0, round(tip, 4)), (r_col, -PIN['collar_mm'], 0.0)]
        h = sha(dict(v=VERSION, pin=PIN, parts=[[round(x, 4) for x in p] for p in parts]))[:12]
        pid = 'pin-' + sc
        out[pid] = dict(id=pid, variant='jig:pin-%s' % h, role='tool', pos=list(ps), rot=bodies[sc]['rot'],
                        pose_basis='locating pin in the frame of %s (its screw)' % sc, member=j['b'], screw=sc,
                        tnut=tn, nut=nut, joint=j['name'], temporary=True, insert_axis=list(ax),
                        spec=dict(kind='csg', rows=_cyl_rows('pin-%s' % h, parts), shape_ref='pin-%s' % h),
                        design=dict(knobs=PIN, basis='knob (stated; no sourced value)', shank_d_mm=d_pin,
                                    shank_len_mm=round(tip, 4), smallest_hole=min(holes, key=lambda x: x[1]),
                                    holes=holes, nut_top_mm=round(tip + PIN['tip_gap_mm'], 4),
                                    form='through-hole locating pin', datum='the screw axis through %s' % ', '.join(
                                        h_[0] for h_ in holes)))
    return out


# ---- the strategy registry (2026-11-30: "There are many different kinds of jigs and jig strategies ... accounting for
# their physics") ------------------------------------------------------------------------------------------------
#
# Each strategy: id, stage ('load' = the T-nut loading step, 'fasten' = the step that drives a member's screw set),
# what it is, its datums, its proof checklist, the physics it does and does not cover, and its generator (None when
# not built). select() tries them in REGISTRY order and records, per operation, every one tried with its verdict.
REGISTRY = [
    dict(id='beam-saddle', stage='fasten', generator=None,
         what='one printed part per beam face, beam length or registered on one end/side, with fingers down through '
              'the slot opening beside the mating part to butt every nut stem on both sides',
         datums='the member end face or side face + the slot opening',
         applies='every nut of the set must have the slot opening open to the outside (not under the mating part, a '
                 'washer or any part already there) next to BOTH stem ends: probed by B-rep (a finger-sized box '
                 'swept out of the slot along the face normal)',
         proof=['no interference at each phase', 'driver access with the jig on', 'every not-yet-fastened nut held '
                'both ways along the slot (0.5 mm sweep)', 'fit and withdrawal paths with all screws in'],
         physics=dict(dof='slot axis by form closure (fingers against the stem ends)',
                      torque='the slot (T-nut wider than the opening both ways)',
                      axial_push='not resisted by the fingers (they hold the stems along the slot only)')),
    dict(id='beam-saddle-pin-plate', stage='fasten', generator=None,
         what='S1b: a saddle bridging the mating part, pull-out pegs through the mating bores into the T-nut stem '
              'holes, each peg replaced by its screw through a saddle hole larger than the screw head, so the saddle '
              'lifts off after',
         datums='the member side face + the mating bores', applies='not built in r5: the test is not run',
         proof=['as through-hole pin, plus the saddle lift-off path over the driven heads'],
         physics=dict(dof='slot axis by form closure (pegs)', torque='the slot', axial_push='not resisted')),
    dict(id='through-hole-pin', stage='fasten', generator='pin_bodies',
         what='a printed pin per screw through the mating part\'s hole (and washer) into the T-nut\'s stem hole; '
              'every nut of the set pinned, then each pin pulled and its screw driven, inside the one step',
         datums='the screw axis: the mating bore, the washer hole and the T-nut stem hole',
         applies='each screw of the set passes a hole in the mating part on its axis (or a washer hole over a seam)',
         proof=['pin fit path', 'no interference', 'nut held both ways along the slot by its pin (0.5 mm sweep)',
                'the nut being driven held by its own screw\'s shank', 'pin withdrawal path'],
         physics=dict(dof='slot axis (and across) by form closure: the shank in the T-nut stem hole',
                      torque='the slot (T-nut wider than the opening both ways), not the pin',
                      axial_push='not resisted: the pin stops %g mm above the captive nut; until the thread engages the '
                                 'screw tip can push the nut toward the slot floor' % PIN['tip_gap_mm'])),
    dict(id='beam-jig-go-no-go', stage='load', generator='jig_bodies',
         what='the beam jig: placed straight on from the side (normal to the slot face, never slid along it), lip on '
              'the start end face, teeth in the opening between the nut stems; it seats fully only if every nut is at '
              'its station (go / no-go, proven by B-rep with a displaced nut); held by hand while checked (clamp: '
              'not built, a named gap)',
         datums='the member start end face + the slot opening',
         applies='the member is alone on the bench with the slot face and the start end face free',
         proof=['fit path', 'no interference', 'nuts held both ways (0.5 mm sweep)', 'withdrawal path'],
         physics=dict(dof='slot axis by form closure (teeth against the stems)', torque='no screw at this stage',
                      axial_push='none at this stage')),
    dict(id='first-screw-then-free', stage='fasten', generator=None,
         what='drive one screw first where the mating part is already located; the others follow on its location',
         datums='the first screw', applies='not built: not needed where pins hold every nut',
         proof=['nothing proven for the nuts not yet driven'],
         physics=dict(dof='none for the other nuts (friction)', torque='the slot', axial_push='not resisted')),
    dict(id='snap-fit-clamp', stage='fasten', generator='_try_clamp (non-default: JIG_CLAMPS False)',
         what='snap arms over the beam edges / teeth into the side slots, fused into the jig solid',
         datums='the beam side faces', applies='only when enabled, and only with the flex contract below',
         proof=['arm length / thickness from snap_fit_cantilever with a stated proportion limit (L / t), deflection >= '
                'the undercut it passes', 'the WHOLE solid sweeps its path with zero interference EXCEPT the stated '
                'flex region, which the script must carry as a flex motion'],
         flex_contract=dict(motion=dict(kind='flex', body='<jig id>', region='<arm id>', deflection_mm='y',
                                        axis='<arm bending direction>', phase='fit | remove'),
                            renderer='show the arm bending by y (or a "flexes here" note on the step)',
                            status='designed, not used in r10'),
         physics=dict(dof='lift by the hooks', torque='the slot', axial_push='not resisted')),
    dict(id='friction', stage='fasten', generator=None, what='no jig: the nut is held along the slot by friction only',
         datums='-', applies='always (the fallback of last resort)', proof=['nothing proven: a named gap'],
         physics=dict(dof='none (friction)', torque='the slot', axial_push='not resisted')),
]

FINGER_MM = 1.0          # stated: the finger probe's length along the slot


def _probe_spec(centre, sizes):
    return dict(kind='box', size=sizes, origin=[centre[i] - sizes[i] / 2 for i in range(3)])


def select_fastening(pl, geo, worker, present_of):
    """Per fastening operation (op_group 'fasten:...'): try REGISTRY 'fasten' strategies in order, record each verdict
    (B-rep finger probes for the beam saddle). -> {op_group: dict(tried=[...], chosen, why, physics, locating_error)}."""
    from mech.custom import assembly_geometry as ag
    from mech.custom.assembly_motion import world_bbox
    ctx = pl['ctx']
    out = {}
    ops = {}
    for stp in pl['steps']:
        og = stp.get('op_group') or ''
        if og.startswith('fasten:'):
            ops.setdefault(og, []).append(stp)
    var = {_g(v, 'name'): v for v in _all(ctx.m, 'MechPartVariant')}
    for og, grp in ops.items():
        fit = next(x for x in grp if x['kind'] == 'jig-fit')
        if fit.get('solid'):                          # r8: one solid jig with screw-head holes, external references
            sb = ctx.bodies[fit['saddle'][0]]
            dz = sb['design']
            choice = ((geo.get('model') or {}).get('saddle_choice') or {}).get(sb['saddle_group']) or {}
            out[og] = dict(
                tried=[dict(id='beam-saddle', applicable=False, why='S1a fingers: the r5 B-rep probe found the nut '
                            'stem ends covered by the mating part on every join (not re-run)'),
                       dict(id='solid-jig', applicable=True, chosen=True, option=dz.get('option'),
                            options_tried=choice.get('tried', []), why='the first option that fits by B-rep at the '
                            'in-use pose, bears, and comes on straight along the face normal'),
                       dict(id='beam-saddle-pin-plate', applicable=None, chosen=False,
                            why='not a default since r8: no loose parts in the screw holes (Dustin 2026-11-30)'),
                       dict(id='through-hole-pin', applicable=None, chosen=False, why='not a default since r8')],
                chosen='solid-jig', why='Dustin 2026-11-30: one solid jig, screw-head holes, external references',
                clamp=dz['clamp'], saddle=fit['saddle'][0], form=dz['form'],
                physics=dict(dof='the jig: located by %s; the nuts: NOT held by the jig' % dz['datum'][:120],
                             torque='the slot (T-nut wider than the opening both ways)',
                             axial_push='not resisted by the jig (it does not reach the nut): the G19 drop check'),
                locating_error=dict(radial_stack_mm=SADDLE['bore_clear_mm'], screw_lateral_free_mm=None,
                                    verdict='guide only', label='stated-knob arithmetic (G11)',
                                    basis='each hole is the head dk + 2 x %g: the head is guided within %g mm radially '
                                          'of the station as the jig is located by its references; the screw axis '
                                          'itself is set by the mating hole, not by the jig' % (
                                              SADDLE['bore_clear_mm'], SADDLE['bore_clear_mm'])),
                saddle_probe_blocked=None, nuts=None)
            continue
        pins = [b for b in fit['moved'] if ctx.bodies[b].get('screw')]
        tns = [ctx.bodies[p]['tnut'] for p in pins]
        present = [b for b in present_of[fit['id']] if b in geo['bodies']]
        tried = []
        # 1. beam saddle: both stem ends of every nut open to the outside?
        blocked = []
        specs, probes = {}, []
        for tn in tns:
            b = geo['bodies'][tn]
            R = b['rot']
            sl = [R[i][1] for i in range(3)]                 # the T-nut's local y: along the slot
            out_ = [R[i][2] for i in range(3)]               # local z: out of the slot
            td = _jl(_g(var.get(b['variant']), 'dims_json'), {})
            L = float(td['length_mm'])
            mem = ctx.bodies[pins[0]]['member']
            comb = next((ctx.bodies[k] for k in ctx.jigs_of.get(mem, []) if tn in ctx.bodies[k].get('nuts', [])), None)
            if comb is None:                            # no slot row read for this nut: the probe is not run
                blocked.append('%s: no slot opening row read (no bench jig on %s)' % (tn, mem))
                break
            w_ = float(comb['design']['slot_opening_mm']) - 2 * JIG['clearance_mm']
            lip = float(td['slot_lip_mm'])
            for sg in (1, -1):
                c = [b['pos'][i] + sl[i] * sg * (L / 2 + JIG['clearance_mm'] + FINGER_MM / 2) + out_[i] * lip / 2
                     for i in range(3)]
                size = [abs(sl[i]) * FINGER_MM + abs(out_[i]) * (lip - 0.2) + (1 - abs(sl[i]) - abs(out_[i])) * w_
                        for i in range(3)]
                key = ag.spec_key(_probe_spec(c, size))
                specs[key] = _probe_spec(c, size)
                probes.append((tn, sg, key, out_))
        w = worker
        w('build', specs=specs, cache_dir=os.path.join(geo['out_dir'], 'probe-cache'))
        w('place', bodies={'P:%s:%d' % (tn, sg): dict(key=key, pos=[0, 0, 0], rot=[[1, 0, 0], [0, 1, 0], [0, 0, 1]])
                           for tn, sg, key, _o in probes})
        for tn, sg, key, o in probes:
            obst = [p for p in present if p not in tns and p not in pins]
            r = w('sweep', body='P:%s:%d' % (tn, sg), vec=[-x * 40.0 for x in o], obstacles=obst,
                  vol_tol=ag.VOL_TOL_MM3)
            hit = sorted(k for k, v in r['volumes'].items() if v > ag.VOL_TOL_MM3)
            if hit:
                blocked.append('%s %s end: covered by %s' % (tn, '+' if sg > 0 else '-', ', '.join(hit[:2])))
        if blocked:
            tried.append(dict(id='beam-saddle', applicable=False,
                              why='%d of %d nut stem ends cannot be reached from outside: %s' % (
                                  len(blocked), 2 * len(tns), '; '.join(blocked[:3]))))
        else:
            tried.append(dict(id='beam-saddle', applicable=True, built=False,
                              why='every stem end is reachable through the slot opening, but the saddle generator is '
                                  'not built in r5 (named): the next strategy is used'))
        choice = (geo.get('model') or {}).get('saddle_choice') or {}
        sg = ctx.bodies[pins[0]].get('saddle_group')
        rec = choice.get(sg) or next((v for v in choice.values() if pins[0] in v['pins']), None)
        if rec is None:
            tried.append(dict(id='beam-saddle-pin-plate', applicable=None, built=False,
                              why='no saddle candidate was generated for this join (jigs != saddle)'))
        else:
            tried.append(dict(id='beam-saddle-pin-plate', applicable=bool(rec['chosen']), chosen=bool(rec['chosen']),
                              option=rec['chosen'], options_tried=rec['tried'],
                              why=('option "%s" fits (B-rep at the in-use pose)' % rec['chosen']) if rec['chosen'] else
                              'no option fits: ' + ' | '.join('%s: %s' % (t['option'], t['why']) for t in rec['tried'])))
        use_saddle = bool(rec and rec['chosen'])
        tried.append(dict(id='through-hole-pin', applicable=True, chosen=not use_saddle,
                          why=('not needed: the saddle\'s pegs hold every nut' if use_saddle else
                               'the fallback: each screw passes a hole on its axis (pins: %s)' % ', '.join(pins))))
        tried.append(dict(id='first-screw-then-free', applicable=None, chosen=False,
                          why='not needed: the %s hold every nut of the set' % ('pegs' if use_saddle else 'pins')))
        tried.append(dict(id='friction', applicable=True, chosen=False, why='the last resort; not needed'))
        d = [ctx.bodies[p]['design'] for p in pins]
        scr = [ctx.bodies[ctx.bodies[p]['screw']] for p in pins]
        sd = ag.variant_spec(ctx.m, scr[0]['variant'])['spec']       # the screw's built spec (rows): its d
        if use_saddle:
            stack = max(x['stack_mm'] for x in d)
            free = min(x['screw_free_mm'] for x in d)
            basis = ('peg clearance in the upper hole + in the T-nut stem hole (worst peg: %s) vs the screw\'s radial '
                     'freedom in its smallest upper hole (%s mm); the thread lead-in is not modelled' % (
                         ', '.join('%g + %g' % (x['clear_upper_mm'], x['clear_lower_mm']) for x in d[:1]), free))
            sb = ctx.bodies[sg]
            clamp = sb['design']['clamp'] + '; temporary screws: 0'
            phys = dict(dof='along the slot and across by form closure (each peg in its mating hole and T-nut stem '
                            'hole); the saddle across by arm A on the beam side face, lift by the hooks after the hook gap'
                            if len(ctx.saddle_of.get(sg, [])) > 1 else
                            'along the slot and across by form closure (pegs); the saddle itself: hand-held',
                        torque='the slot (T-nut wider than the opening both ways): the pegs and saddle carry none',
                        axial_push='before the thread starts the screw pushes its nut toward the slot floor: the G19 '
                                   'B-rep check (drop, reach, held) on each screw; the pegged nuts rest under their '
                                   'pegs', after_last_peg='the saddle rides by friction along the slot (mu not held) '
                                                          'until removed; it holds no nut then')
            chosen = 'beam-saddle-pin-plate'
        else:
            stack = 2 * PIN['clearance_mm']
            hole = min(x['smallest_hole'][1] for x in d)
            free = (hole - float(sd['d'])) / 2.0
            basis = ('pin clearance %g in the hole + %g in the stem hole (knobs) vs the screw\'s radial freedom (hole %g '
                     '- d %g) / 2' % (PIN['clearance_mm'], PIN['clearance_mm'], hole, sd['d']))
            clamp = 'none: the pins rest by their collars (gravity, a clearance fit); temporary screws: 0'
            phys = dict(next(r for r in REGISTRY if r['id'] == 'through-hole-pin')['physics'])
            chosen = 'through-hole-pin'
        out[og] = dict(tried=tried, chosen=chosen,
                       why='the first applicable BUILT strategy (order: beam-saddle fingers S1a, beam-saddle '
                           'pin-plate S1b, through-hole pin, first-screw-then-free, friction)',
                       clamp=clamp, physics=phys, saddle=sg if use_saddle else None,
                       locating_error=dict(radial_stack_mm=round(stack, 4), screw_lateral_free_mm=round(free, 4),
                                           verdict='within' if stack <= free + 1e-9 else 'exceeds by %.3g mm' % (
                                               stack - free), basis=basis, label='stated-knob arithmetic (G11)'),
                       saddle_probe_blocked=len(blocked), nuts=len(tns))
    import shutil
    shutil.rmtree(os.path.join(geo['out_dir'], 'probe-cache'), ignore_errors=True)
    return out


# ---- r6 (2026-11-30): the pin-plate saddle (S1b) -------------------------------------------------------------------
#
# Dustin: the beam jig is "aligned with one or both sides of the beam", "does not fit all the way into the beam if the
# nuts are not slotted in correctly", is placed "directly from the side", and is clamped "once it is aligned" by
# something that is not a permanent screw. Where the mating part covers the nuts (every join here: r5's probe), the
# jig is a SADDLE over the mating part:
#   plate   on the head-seat plane of the join's screws (the mating part's outer face, or the washer tops), one bore per
#           screw of diameter dk + 2 x bore clearance: a screw head (and its key) passes it, so the saddle lifts off
#           over the driven heads
#   pegs    one per screw, captive in its bore (a guide part in the bore, a collar above the plate): the shank goes down
#           through the mating hole (and washer) into the T-nut stem hole and BOTTOMS on the captive nut (a depth-step
#           peg). With the nut there the collar stands SADDLE['sight_gap_mm'] above the plate; with no nut it sinks
#           to the plate (the missing-nut detector). A nut off its station by more than the peg's clearance stack
#           stops the peg: it cannot reach its seat (go / no-go).
#   arms    two arms down the beam's side faces with hooks under the far face edges (a snap over the beam edges): arm A
#           is the datum (its inner face on the beam side face: the one fixed stop), arm B has SADDLE['arm_clear_mm']
#           (compliant, no second stop). The hooks are separate bodies: they pass the edges by the arms flexing
#           (contact_forces.snap_fit_cantilever), not by a rigid sweep.
# Sequence inside the served step: pull a peg, drive its screw through the same bore; the next peg; ... The saddle
# comes off in the step after (unclip the hooks, lift along the face normal over the heads).
# Options tried per join, in order: arms + full plate, arms + trimmed plate, plate only (hand-held, named), trimmed
# plate only; none fits -> loose pins (r4 form), named. Every value is a stated knob (no sourced value).
SADDLE = dict(plate_mm=4.0, wall_mm=3.0, trim_wall_mm=1.0, bore_clear_mm=0.5, guide_clear_mm=0.3, sight_gap_mm=1.0,
              collar_mm=3.0, collar_over_mm=1.5, arm_t_mm=2.5, arm_w_mm=8.0, arm_clear_mm=0.3, hook_mm=3.0,
              hook_t_mm=2.0, hook_gap_mm=0.2, barb_x_mm=0.7, barb_t_mm=1.0,
              slot_arm_t_mm=1.5, relieved_over_mm=0.25, tab_len_mm=10.0, tab_depth_mm=3.0, tab_t_mm=1.6, clip_min_mm=1.0, material='pla')
#: the peg's radial clearance in each hole it passes: chosen so the stack (mating hole + stem hole) = 0.2 mm, the
#: nut-on-axis tolerance, and inside the screw's 0.25 mm radial freedom in a 5.5 hole (r5's 0.15 gave 0.3 > 0.25)
PEG = dict(clearance_mm=0.1)


def _lbox(ai, sgn, o_lo, o_hi, u_lo, u_hi, z_lo, z_hi):
    lo, hi = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    a, b = sorted((sgn * o_lo, sgn * o_hi))
    lo[ai], hi[ai] = a, b
    lo[1 - ai], hi[1 - ai] = sorted((u_lo, u_hi))
    lo[2], hi[2] = z_lo, z_hi
    return [round(x, 5) for x in lo], [round(x, 5) for x in hi]


def _fuse(specs):
    out = specs[0]
    for s in specs[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def saddle_candidates(manager, model, pins, solid=False):
    """Per join (member, mating part) with locating pins: the saddle options in trial order and the pegs.
    -> {group: dict(member, mate, pins, options=[(label, {body id: body})], pegs={pin id: body}, why_not)}."""
    from mech.custom.assembly_geometry import sha, variant_spec
    var = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')}
    bodies = model['bodies']
    groups = {}
    for pid, p in sorted(pins.items()):
        jn = next((j for j in model['joints'] if j['name'] == p['joint']), None)
        if jn is None:
            continue
        groups.setdefault((p['member'], jn['a']), []).append((pid, p, jn))
    out = {}
    for (mem, mate), lst in sorted(groups.items()):
        gid = 'saddle-%s--%s' % (mem, mate)
        mb = bodies[mem]
        Rm, pm = mb['rot'], mb['pos']
        dims = _jl(_g(var.get(mb['variant']), 'dims_json'), {})
        rec = dict(member=mem, mate=mate, pins=[x[0] for x in lst], options=[], pegs={}, pegs_relieved={}, why_not='')
        out[gid] = rec
        ax = lst[0][1]['insert_axis']
        ol = [round(-x) for x in _tv(Rm, ax)]
        if abs(ol[2]) or sum(abs(x) for x in ol) != 1 or 'width' not in dims or 'height' not in dims:
            rec['why_not'] = 'the screws do not enter a side face of %s (local %s) or its section is not in the rows' % (
                mem, ol)
            continue
        ai = 0 if ol[0] else 1
        sgn = ol[ai]
        w_o = float(dims['width' if ai == 0 else 'height'])
        w_u = float(dims['height' if ai == 0 else 'width'])
        st_ = []
        for pid, p, jn in lst:
            loc = _tv(Rm, [bodies[p['screw']]['pos'][i] - pm[i] for i in range(3)])
            st_.append((sgn * loc[ai], loc[1 - ai], loc[2], pid, p))
        seats = [x[0] for x in st_]
        if max(seats) - min(seats) > 0.01:
            rec['why_not'] = 'the screw heads seat at different heights (%.3f .. %.3f mm): no flat saddle' % (
                min(seats), max(seats))
            continue
        o_s = sum(seats) / len(seats)
        k = SADDLE
        scr = variant_spec(manager, bodies[lst[0][1]['screw']]['variant'])['spec']
        r_b = scr['dk'] / 2.0 + k['bore_clear_mm']
        T = k['plate_mm']
        z_lo, z_hi = min(x[2] for x in st_), max(x[2] for x in st_)
        z_mid = (z_lo + z_hi) / 2.0
        far = -w_o / 2.0 - k['hook_gap_mm']                       # the hook's top face, under the far face
        arm_lo = far - k['hook_t_mm']
        uA, uB = -w_u / 2.0, w_u / 2.0 + k['arm_clear_mm']

        def bores():
            cyl = []
            for o, u, z, pid, p in st_:
                org = [0.0, 0.0, z]
                org[ai] = sgn * (o_s - 0.1)
                org[1 - ai] = u
                e = [0.0, 0.0, 0.0]
                e[ai] = float(sgn)
                cyl.append(dict(kind='cylinder', r=round(r_b, 5), h=T + 0.2, origin=[round(x, 5) for x in org], axis=e))
            return _fuse(cyl)

        def option(label, wall, arms):
            u0 = uA - k['arm_t_mm'] if arms else -w_u / 2.0
            u1 = uB + k['arm_t_mm'] if arms else w_u / 2.0
            boxes = [_lbox(ai, sgn, o_s, o_s + T, u0, u1, z_lo - r_b - wall, z_hi + r_b + wall)]
            if arms:
                za, zb = z_mid - k['arm_w_mm'] / 2.0, z_mid + k['arm_w_mm'] / 2.0
                boxes += [_lbox(ai, sgn, arm_lo, o_s + T, uA - k['arm_t_mm'], uA, za, zb),
                          _lbox(ai, sgn, arm_lo, o_s + T, uB, uB + k['arm_t_mm'], za, zb)]
            h = sha(dict(v=VERSION, k=k, boxes=boxes, rb=r_b, st=[[round(x[0], 4), round(x[1], 4), round(x[2], 4)]
                                                                 for x in st_]))[:12]
            spec = dict(kind='cut', base=dict(kind='csg', rows=_rows('saddle-%s' % h, boxes), shape_ref='saddle-%s' % h),
                        tool=bores())
            datum = ('%s side face (arm A inner face: the one fixed stop, across the slot); along the slot: the pegs in '
                     'the mating holes of %s' % (mem, mate)) if arms else (
                'the pegs in the mating holes of %s (no beam datum: plate only, hand-held)' % mate)
            sb = dict(id=gid, variant='jig:saddle-%s' % h, role='tool', pos=list(pm), rot=Rm, member=mem, temporary=True,
                      pose_basis='pin-plate saddle in the member frame of %s (in-use pose)' % mem, insert_axis=list(ax),
                      spec=spec, joins_to=[mate] + ([mem] if arms else []), saddle_group=gid, mate=mate,
                      design=dict(knobs=k, peg=PEG, basis='knob (stated; no sourced value)', form='pin-plate saddle (S1b)',
                                  option=label, datum=datum, bore_d_mm=round(2 * r_b, 4), screws=len(st_),
                                  clamp='hand-held (named: no clamp fits)',
                                  arm=dict(length_mm=round(o_s + T - arm_lo, 4), t_mm=k['arm_t_mm'],
                                           w_mm=k['arm_w_mm'], deflection_mm=k['hook_mm']) if arms else None))
            res = {gid: sb}
            if arms:
                za, zb = z_mid - k['arm_w_mm'] / 2.0, z_mid + k['arm_w_mm'] / 2.0
                for side, (u_lo, u_hi) in (('a', (uA, uA + k['hook_mm'])), ('b', (w_u / 2.0 - k['hook_mm'], uB))):
                    hb = [_lbox(ai, sgn, arm_lo, far, u_lo, u_hi, za, zb)]
                    hh = sha(dict(v=VERSION, hb=hb))[:12]
                    hid = '%s-hook-%s' % (gid, side)
                    res[hid] = dict(id=hid, variant='jig:hook-%s' % hh, role='tool', pos=list(pm), rot=Rm, member=mem,
                                    temporary=True, pose_basis='snap hook of %s' % gid, insert_axis=list(ax),
                                    spec=dict(kind='csg', rows=_rows('hook-%s' % hh, hb), shape_ref='hook-%s' % hh),
                                    joins_to=[gid], saddle_group=gid, snap=True,
                                    design=dict(knobs=k, basis='knob (stated; no sourced value)', form='snap hook',
                                                datum='under the far face edge of %s' % mem))
            return res
        rec['options'] = [('plate', option('plate', k['wall_mm'], False)),
                          ('trimmed plate', option('trimmed plate', k['trim_wall_mm'], False))]
        if solid:
            # r8 (Dustin: "a jig is one solid part"; holes "slightly larger than the head of the screw" present from the
            # moment it is fitted; located "at external surface references"): no pegs. Trial order: the beam jig
            # (end lip + spine over the mating part, registered on the beam end face, a side tab on the beam side
            # face), at either end, with or without the tab; then the plate jig resting on the mating part.
            Lb = float(dims.get('L', 0) or 0)
            jz = JIG

            def beam_option(label, end, tab):
                if end == 'start':
                    zl, zh = -jz['lip_mm'], z_hi + r_b + k['wall_mm']
                    lip = (-jz['lip_mm'], 0.0)
                    tz = (0.0, k['tab_len_mm'])
                else:
                    zl, zh = z_lo - r_b - k['wall_mm'], Lb + jz['lip_mm']
                    lip = (Lb, Lb + jz['lip_mm'])
                    tz = (Lb - k['tab_len_mm'], Lb)
                boxes = [_lbox(ai, sgn, o_s, o_s + T, -w_u / 2.0, w_u / 2.0, zl, zh),
                         _lbox(ai, sgn, w_o / 2.0 - jz['lip_depth_mm'], o_s + T, -w_u / 2.0, w_u / 2.0, lip[0], lip[1])]
                if tab:
                    boxes.append(_lbox(ai, sgn, w_o / 2.0 - FENCE['engage_mm'], o_s + T, -w_u / 2.0 - FENCE['wall_mm'],
                                       -w_u / 2.0, tz[0], tz[1]))
                h = sha(dict(v=VERSION, k=k, jz=jz, boxes=boxes, rb=r_b, st=[[round(x[0], 4), round(x[1], 4),
                                                                             round(x[2], 4)] for x in st_]))[:12]
                spec = dict(kind='cut', base=dict(kind='csg', rows=_rows('bjig-%s' % h, boxes),
                                                  shape_ref='bjig-%s' % h), tool=bores())
                datum = ('%s %s end face (the lip: along the slot)%s' % (
                    mem, end, ' and its side face (the tab: across the slot)' if tab else '; across the slot: none (no '
                    'tab fits)'))
                return {gid: dict(id=gid, variant='jig:bjig-%s' % h, role='tool', pos=list(pm), rot=Rm, member=mem,
                                  temporary=True, pose_basis='beam fastening jig in the member frame of %s' % mem,
                                  insert_axis=list(ax), spec=spec, joins_to=[mem], saddle_group=gid, mate=mate,
                                  screws=[x[4]['screw'] for x in st_],
                                  design=dict(knobs=k, jig=jz, basis='knob (stated; no sourced value)',
                                              form='beam jig (end lip + spine, screw-head holes)', option=label,
                                              datum=datum, bore_d_mm=round(2 * r_b, 4), screws=len(st_),
                                              clamp='resting (registered on the beam; no clamp)', arm=None))}
            opts = []
            for end in ('start', 'end'):
                if end == 'end' and not Lb:
                    continue
                for tab in (True, False):
                    lb = 'beam jig, %s-end lip%s' % (end, ' + side tab' if tab else '')
                    opts.append((lb, beam_option(lb, end, tab)))
            for lb, op in rec['options']:
                sb = op[gid]
                sb['screws'] = [x[4]['screw'] for x in st_]
                sb['design'] = dict(sb['design'], form='plate jig (screw-head holes), resting on the mating part',
                                    peg=None, datum='none of its own: it rests on %s around the screw heads (it "can '
                                    'just not attach")' % mate, clamp='resting')
                sb['joins_to'] = [mate]
            rec['options'] = opts + rec['options']
        side = {}
        for f in _all(manager, 'MechFeature'):
            if _g(f, 'kind') != 'slot' or _g(f, 'variant_ref') != mb['variant']:
                continue
            fd = _jl(_g(f, 'dims_json'), {})
            ou = [int(round(x)) for x in fd.get('outward', [0, 0, 0])[:3]]
            if ou[1 - ai] and not ou[ai] and 'opening' in fd and 'lip_underside_deg' in fd:
                side[ou[1 - ai]] = dict(opening=float(fd['opening']), deg=float(fd['lip_underside_deg']),
                                        feature=_g(f, 'name'))
        tdims = _jl(_g(var.get(bodies[lst[0][1]['tnut']]['variant']), 'dims_json'), {})
        rec['frame'] = dict(ai=ai, sgn=sgn, w_o=w_o, w_u=w_u, o_s=o_s, T=T, z_mid=z_mid, z_lo=z_lo, z_hi=z_hi, r_b=r_b,
                            side_slots=side, lip=float(tdims['slot_lip_mm']) if 'slot_lip_mm' in tdims else None,
                            L=float(scr['L']),
                            pm=list(pm), Rm=Rm, ax=list(ax),
                            out_world=[round(-x, 9) for x in ax])
        # the pegs: stepped, bottoming on the captive nut, guided in the saddle bore, collar above the plate
        c = PEG['clearance_mm']
        for o, u, z, pid, p in st_:
            d_ = p['design']
            holes = d_['holes']
            up = [hd for nm, hd in holes if nm != 'T-nut stem hole']
            stem = next((hd for nm, hd in holes if nm == 'T-nut stem hole'), None)
            up_min = min(up) if up else stem
            r_u = (up_min - 2 * c) / 2.0
            r_l = min((stem - 2 * c) / 2.0, r_u) if stem else r_u
            z_face = o_s - w_o / 2.0
            tip = d_['nut_top_mm']
            if not (0 < z_face < tip):
                continue
            # the guide stops sight_gap above the mating part, so the peg rests on its nut only (the depth step) and
            # can sink the sight gap with no nut before its collar meets the plate
            parts = [(round(r_l, 4), round(z_face, 4), round(tip, 4)),
                     (round(r_u, 4), -k['sight_gap_mm'], round(z_face, 4)),
                     (round(r_b - k['guide_clear_mm'], 4), -T - k['sight_gap_mm'], -k['sight_gap_mm']),
                     (round(r_b + k['collar_over_mm'] / 2.0, 4), -T - k['sight_gap_mm'] - k['collar_mm'],
                      -T - k['sight_gap_mm'])]
            c_u = (up_min - 2 * r_u) / 2.0
            c_l = ((stem - 2 * r_l) / 2.0) if stem else 0.0
            # r7: a washer is not a datum (it floats on the part, here on a seam): where the only upper hole is a
            # washer, the peg is located on the T-nut stem hole only and the screw's freedom is its stem-hole freedom
            floats = bool(stem) and all('washer' in nm for nm, _h in holes if nm != 'T-nut stem hole') and bool(up)
            # the gauge threshold stays the full stack: the peg passes the washer bore, and the B-rep no-go (r7) showed
            # a stem-only threshold does not hold while the washer is in place; the stem-only figures are reported
            stack = c_u + c_l
            free = (up_min - scr['d']) / 2.0
            stem_only = dict(stack_mm=round(c_l, 4), screw_free_mm=round((stem - scr['d']) / 2.0, 4)) if floats else None
            for tag, r_col in (('', r_b + k['collar_over_mm'] / 2.0), ('relieved', r_b + k['relieved_over_mm'])):
                parts_ = parts[:3] + [(round(r_col, 4), parts[3][1], parts[3][2])]
                hp = sha(dict(v=VERSION, peg=PEG, k=k, parts=parts_))[:12]
                rec['pegs_relieved' if tag else 'pegs'][pid] = dict(
                    p, variant='jig:peg-%s' % hp, saddle_group=gid,
                    pose_basis='depth-step peg of %s in the frame of %s' % (gid, p['screw']),
                    spec=dict(kind='csg', rows=_cyl_rows('peg-%s' % hp, parts_), shape_ref='peg-%s' % hp),
                    design=dict(d_, form='depth-step peg (captive in the saddle bore)%s' % (
                        ', relieved collar %.3g mm over the bore' % (r_col - r_b) if tag else ''), knobs=PEG,
                        saddle=SADDLE, upper_d_mm=round(2 * r_u, 4), lower_d_mm=round(2 * r_l, 4),
                        clear_upper_mm=round(c_u, 4), clear_lower_mm=round(c_l, 4), stack_mm=round(stack, 4),
                        z_face_mm=round(z_face, 4), screw_free_mm=round(free, 4), washer_floats=floats,
                        stack_basis='upper hole %g + stem hole %g' % (round(c_u, 4), round(c_l, 4)),
                        stem_only=stem_only,
                        datum='the screw axis: %s' % ', '.join(nm for nm, _h in holes)))
    return out


def _wbox(variants, b):
    lo, hi = variants[b['variant']]['bbox_mm'][:3], variants[b['variant']]['bbox_mm'][3:]
    pts = [[(lo, hi)[(n >> i) & 1][i] for i in range(3)] for n in range(8)]
    w = [[b['pos'][i] + sum(b['rot'][i][k] * p[k] for k in range(3)) for i in range(3)] for p in pts]
    return [min(x[i] for x in w) for i in range(3)] + [max(x[i] for x in w) for i in range(3)]


def choose_saddles(w, geo, cands, present_at, vol_tol=1e-3, solid=False):
    """Try each join's saddle options in order at the in-use pose against every product body THERE AT THAT JOIN'S FIT
    STEP (present_at: group -> body ids), with the join's pegs in, and the plate also against the join's own screws at
    their driven pose (the heads must sit in the bores): no interference, and the plate bearing on the mating part or
    its washers. The first option that passes is kept (its bodies get their real ids, the join's pins become its
    pegs); none -> the loose pins stay, the reason named. Mutates geo['model']['bodies'] and geo['bodies'].
    -> {group: dict(chosen, tried=[{option, ok, why}], pins, member, mate)}."""
    from mech.custom.assembly_geometry import mv
    model, variants = geo['model'], geo['variants']
    bodies = model['bodies']
    meet = lambda a, b: all(a[i] <= b[i + 3] + 0.01 and b[i] <= a[i + 3] + 0.01 for i in range(3))
    out = {}
    for gid, rec in sorted(cands.items()):
        tried, chosen = [], None
        own = [bodies[p]['screw'] for p in rec['pins'] if p in bodies]
        prod = [k for k in present_at.get(gid, []) if k in bodies and bodies[k]['role'] != 'tool'
                and bodies[k]['variant'] in variants and k not in own]
        boxes = {k: _wbox(variants, bodies[k]) for k in prod + own}
        pegs = ['cand:' + p for p in rec['pegs']]
        if gid not in present_at:
            tried.append(dict(option='-', ok=False, why='the join has no pin fit step in the order'))
        elif rec['why_not'] or len(pegs) != len(rec['pins']):
            tried.append(dict(option='-', ok=False, why=rec['why_not'] or 'a peg could not be formed (the nut top is '
                                                                          'not below the face)'))
        trials = [(n_, label, opt, pk) for pk in (('none',) if solid else ('pegs', 'pegs_relieved'))
                  for n_, (label, opt) in enumerate(rec['options'])] if not tried else []
        if solid:
            rec['none'] = {}
        used_pegs = 'pegs'
        for n_, label, opt, pk in trials:
            if pk == 'pegs_relieved' and not rec.get(pk):
                continue
            pegs = [('cand:' if pk == 'pegs' else 'candr:') + p for p in rec[pk]]
            label = label + (' + relieved peg collars' if pk == 'pegs_relieved' else '')
            cids = ['cand%d:%s' % (n_, b) for b in opt]
            hits, pairs = [], []
            for c in cids + pegs:
                bd = opt.get(c.split(':', 1)[1]) or rec[pk][c.split(':', 1)[1]]
                if bd.get('variant') not in variants:
                    hits.append('%s: no solid' % c)
                    continue
                bx = _wbox(variants, bd)
                pairs += [[c, o] for o in prod + (own if c == cids[0] else []) if meet(bx, boxes[o])]
            pairs += [[a, b] for a in cids for b in pegs]
            res = w('pairs', pairs=pairs, vol_tol=vol_tol, contact_tol=1e-3) if pairs else []
            # r7: the saddle must also come on (and off) straight along the face normal past what is there
            sb_ = opt[cids[0].split(':', 1)[1]]
            ax_ = sb_['insert_axis']
            ext = _wbox(variants, sb_)
            travel = max(abs(ext[i + 3] - ext[i]) for i in range(3)) + 10.0
            obst = [o for o in prod + own if meet([min(ext[i], ext[i] - ax_[i] * travel) for i in range(3)] +
                                                  [max(ext[i + 3], ext[i + 3] - ax_[i] * travel) for i in range(3)],
                                                  boxes[o])]
            sw = w('sweep', body=cids[0], vec=[x * travel for x in ax_], obstacles=obst, vol_tol=vol_tol) if obst \
                else dict(volumes={})
            hits += ['path: %s %.3g mm3' % (o, v) for o, v in sw['volumes'].items() if v > vol_tol]
            bear, on = 0.0, []
            for pr, r in zip(pairs, res):
                if r['common_mm3'] > vol_tol:
                    hits.append('%s x %s %.3g mm3' % (pr[0].split(':', 1)[1], pr[1].split(':', 1)[-1], r['common_mm3']))
                elif pr[0] == cids[0] and (r.get('contact_area_mm2') or 0) > 0 and not pr[1].startswith('cand') \
                        and pr[1] not in own:
                    bear += r['contact_area_mm2']
                    on.append(pr[1])
            ok = not hits and bear > 0
            tried.append(dict(option=label, ok=ok, bearing_mm2=round(bear, 3),
                              why='fits: no interference, bears on %.3g mm2' % bear if ok else (
                                  '; '.join(hits[:4]) if hits else 'the plate does not bear on anything')))
            if ok:
                chosen = (label.replace(' + relieved peg collars', ''), opt)
                used_pegs = pk
                sid = next(iter(opt))
                opt[sid]['joins_to'] = sorted(set(on))       # the replay: it touches what it bears on
                opt[sid]['bears_on'] = sorted(set(on))
                break
        if solid and chosen:
            used_pegs = 'none'
        pegs = [('cand:' if used_pegs == 'pegs' else 'candr:') + p for p in rec[used_pegs]]
        clamp = None
        if chosen:
            if JIG_CLAMPS:
                clamp, ctried = _try_clamp(w, geo, rec, gid, chosen, prod, pegs, vol_tol)
                tried += ctried
            else:
                tried.append(dict(option='clamp', ok=False, why='not a default since r10: rigid jigs with straight '
                                  'fences only (snap-fit is a non-default registry option)'))
        fr = rec.get('frame') or {}
        face = None
        if fr:
            dz = sum(fr['out_world'][i] * (0, 0, -1)[i] for i in range(3))
            face = 'downward' if dz > 0.5 else ('upward' if dz < -0.5 else 'side')
        out[gid] = dict(chosen=chosen[0] if chosen else None, clamp=clamp[0] if clamp else 'hand-held', face=face,
                        tried=tried, pins=rec['pins'], member=rec['member'], mate=rec['mate'])
        if chosen:
            new = dict(chosen[1])
            sid = next(iter(new))
            new[sid] = dict(new[sid], face=face)
            if not clamp:
                blk = [t for t in tried if t['option'].startswith('clamp:') and not t['ok'] and 'mm3' in t['why']]
                if solid and face != 'downward':
                    cl_ = 'resting (no clamp: it lies on %s, located by %s)' % (
                        'the mating part' if 'plate jig' in new[sid]['design']['form'] else 'the beam and the mating part',
                        new[sid]['design']['datum'][:80])
                else:
                    cl_ = 'hand-held (named: %severy clamp form blocked; first blocker: %s)' % (
                        'it would fall off a downward face; ' if solid else '', blk[0]['why'][:160] if blk else
                        'none built fits')
                new[sid]['design'] = dict(new[sid]['design'], clamp=cl_)
            if clamp:
                cl = dict(clamp[1])
                new[sid] = dict(cl.pop(sid), face=face)
                new.update(cl)
                new[sid]['design'] = dict(new[sid]['design'], clamp=clamp[0], arm=clamp[2], datum=clamp[3],
                                          option=new[sid]['design']['option'] + ' + snap arms')
            out[gid]['clamp'] = new[sid]['design']['clamp']
            out[gid]['form'] = new[sid]['design']['form']
            if not solid:
                new.update({pid: dict(rec[used_pegs][pid], id=pid) for pid in rec['pins']})
            for bid, bd in new.items():
                bd = {k: v for k, v in dict(bd, id=bid).items() if k != 'spec'}
                bodies[bid] = bd
                vv = variants[bd['variant']]
                if clamp and bid in clamp[1]:
                    continue                                     # placed by _try_clamp under its real id
                w('place', bodies={bid: dict(key=vv['key'], pos=bd['pos'], rot=bd['rot'])})
                com = [bd['pos'][i] + mv(bd['rot'], vv['com_mm'])[i] for i in range(3)]
                geo['bodies'][bid] = dict(variant=bd['variant'], role=bd['role'], mass_g=vv['mass_g'],
                                          com_world_mm=[round(x, 4) for x in com], pos=bd['pos'], rot=bd['rot'],
                                          pose_basis=bd['pose_basis'])
    model['jigs'] = sorted(k for k, b in bodies.items() if b['role'] == 'tool')
    model['saddle_choice'] = out
    return out


def _register(w, geo, specs):
    """Build generated tool solids after the main build and enter them in geo['variants'] like build_geometry."""
    from mech.custom.assembly_geometry import spec_key, density
    keyed = {n: spec_key(sp) for n, sp in specs.items()}
    built = w('build', specs={keyed[n]: specs[n] for n in specs}, cache_dir=os.path.join(geo['out_dir'], 'parts'),
              timeout=3600)
    ok = True
    for n, k in keyed.items():
        p = built[k]
        if 'error' in p:
            ok = '%s: %s' % (n, str(p['error'])[:200])
            continue
        if n in geo['variants']:
            continue
        rho, rbasis, prov = density(geo['_manager'], SADDLE['material'], '')
        geo['variants'][n] = dict(key=k, volume_mm3=round(p['volume_mm3'], 3), com_mm=[round(x, 4) for x in p['com_mm']],
                                  bbox_mm=[round(x, 4) for x in p['bbox_mm']], valid=p['valid'], solids=p['solids'],
                                  faces=p['faces'], cached=p['cached'], brep=p['brep'], stl=p['stl'],
                                  source='assembly_jigs (generated saddle clamp)', how='generated clamp (boxes; knobs '
                                  'stated)', material=SADDLE['material'], density_basis=rbasis, provisional=prov,
                                  mass_g=round(p['volume_mm3'] * rho, 3) if rho else None, rows_mass_g=-1.0,
                                  rows_mass_basis='no row (a generated tool)')
    return ok


def _try_clamp(w, geo, rec, gid, chosen, prod, pegs, vol_tol):
    """The clamp for a chosen saddle plate, in the research order; built and tried by B-rep against what is there:
      1 snap arms over the beam edges, routed outside the mating part where it overhangs the beam (arm A on the
        beam side face where the mating part does not overhang it: the one fixed stop), hooks under the far face
      2 snap into a free side slot, U-clip, wedge key, band, first screw as clamp, temporary screw: NOT built (named)
    -> ((label, {id: body}, arm, datum) or None, [tried])."""
    from mech.custom.assembly_geometry import mv
    fr, k = rec['frame'], SADDLE
    bodies, variants = geo['model']['bodies'], geo['variants']
    ai, sgn, w_o, w_u = fr['ai'], fr['sgn'], fr['w_o'], fr['w_u']
    Rm, pm = fr['Rm'], fr['pm']
    mb = _wbox(variants, bodies[rec['mate']])
    pts = [[(mb[:3], mb[3:])[(n >> i) & 1][i] for i in range(3)] for n in range(8)]
    loc = [_tv(Rm, [p_[i] - pm[i] for i in range(3)]) for p_ in pts]
    mu_lo, mu_hi = min(x[1 - ai] for x in loc), max(x[1 - ai] for x in loc)
    tried = []
    ovA, ovB = mu_lo < -w_u / 2 - 0.01, mu_hi > w_u / 2 + 0.01
    uA = (mu_lo - k['arm_clear_mm']) if ovA else -w_u / 2.0
    uB = (mu_hi if ovB else w_u / 2.0) + k['arm_clear_mm']
    o_s, T = fr['o_s'], fr['T']
    wall = k['wall_mm'] if chosen[0] == 'plate' else k['trim_wall_mm']
    e0, e1 = fr['z_lo'] - fr['r_b'] - wall, fr['z_hi'] + fr['r_b'] + wall       # the plate's ends along the slot
    zs = [fr['z_mid'], e0 + k['arm_w_mm'] / 2.0, e1 - k['arm_w_mm'] / 2.0]      # arms at the middle, else either end
    for z_arm in zs:
        res_ = _try_clamp_at(w, geo, rec, gid, chosen, prod, pegs, vol_tol, z_arm, uA, uB, ovA, ovB, tried)
        if res_:
            return res_, tried
    tried += _unbuilt_clamps(rec, fr)
    return None, tried


def _unbuilt_clamps(rec, fr):
    """The remaining forms of the research order, each with its stated reason (r7)."""
    k = SADDLE
    reach = [p_['design']['nut_top_mm'] for p_ in rec['pegs'].values()]
    out = [dict(option='clamp: band / strap around the beam', ok=False,
                why='needs a closed path round the beam section at the saddle: the same envelope as the over-edge arms '
                    '(both sides and the far face), which the B-rep found blocked here'),
           dict(option='clamp: wedge key in a free slot', ok=False,
                why='needs a free slot on this beam next to the join and a link from the saddle to it: the side-slot '
                    'tooth form is that link, and it was blocked or had no slot rows')]
    mg = (fr['L'] - max(reach) - k['plate_mm']) if fr.get('L') and reach else None
    out.append(dict(option='clamp: first screw as clamp', ok=False,
                    why=('no screw length known' if mg is None else
                         'a product screw (L %g) through a clamping bore has the %g mm saddle under its head: its tip '
                         'then %s (L - nut-top depth %.2f - plate)' % (
                             fr['L'], k['plate_mm'], 'falls %.2f mm short of the nut' % -mg if mg < 0 else
                             'enters the nut only %.2f mm (not built)' % mg, max(reach)))))
    out.append(dict(option='clamp: temporary screw', ok=False,
                    why='needs a nut station or a thread under the saddle that no product screw of this join uses: '
                        'none exists (every T-nut of the join takes its own screw; the beam slot under the mating part '
                        'holds only those nuts), and no longer screw length is in the rows'))
    out.append(dict(option='hand-held', ok=True, why='kept: nothing above fits (named)'))
    return out


def _try_clamp_at(w, geo, rec, gid, chosen, prod, pegs, vol_tol, z_arm, uA, uB, ovA, ovB, tried):
    from mech.custom.assembly_geometry import mv
    fr, k = rec['frame'], SADDLE
    bodies, variants = geo['model']['bodies'], geo['variants']
    ai, sgn, w_o, w_u = fr['ai'], fr['sgn'], fr['w_o'], fr['w_u']
    Rm, pm = fr['Rm'], fr['pm']
    o_s, T = fr['o_s'], fr['T']
    za, zb = z_arm - k['arm_w_mm'] / 2.0, z_arm + k['arm_w_mm'] / 2.0
    from mech.custom.assembly_geometry import sha
    base = chosen[1][gid]['spec']                       # the chosen plate (cut of its boxes by the bores) + the arms
    ax = fr['ax']
    datum = ('%s side face (arm A inner face on it: the one fixed stop, across the slot); along the slot: the pegs in '
             'the mating holes of %s' % (rec['member'], rec['mate'])) if not ovA else (
        'the pegs in the mating holes of %s (the mating part overhangs the beam on side A, so arm A cannot touch the '
        'beam side; across the slot the pegs locate it)' % rec['mate'])
    own = [bodies[p_]['screw'] for p_ in rec['pins'] if p_ in bodies]
    meet = lambda a, b: all(a[i] <= b[i + 3] + 0.01 and b[i] <= a[i + 3] + 0.01 for i in range(3))
    forms = []
    # 1 over the beam edges: hooks under the far face
    far = -w_o / 2.0 - k['hook_gap_mm']
    lo1 = far - k['hook_t_mm']
    t1 = k['arm_t_mm']
    forms.append(('snap arms over the beam edges', t1, lo1,
                  [('a', [_lbox(ai, sgn, lo1, far, uA, -w_u / 2.0 + k['hook_mm'], za, zb)]),
                   ('b', [_lbox(ai, sgn, lo1, far, w_u / 2.0 - k['hook_mm'], uB, za, zb)])], k['hook_mm'],
                  'the far-face edges (square hook flanks: form closure after the %g mm hook gap)' % k['hook_gap_mm']))
    # 2 into the free side slots: a tooth through the opening with a barb behind the lip on the saddle side
    ss, lip = fr.get('side_slots') or {}, fr.get('lip')
    if lip and -1 in ss and 1 in ss:
        def tooth(sg_u):
            sl = ss[sg_u]
            half = sl['opening'] / 2.0 - k['arm_clear_mm']
            bx = k['barb_x_mm']
            d0 = lip + bx * math.tan(math.radians(sl['deg'])) + k['hook_gap_mm']   # the barb top: clear of the sloped
            d1 = d0 + k['barb_t_mm']                                               # lip underside by the hook gap
            face = sg_u * w_u / 2.0
            uin = face - sg_u * d1                                                 # the tooth's inner end
            uo = (uA if sg_u < 0 else uB)
            return [_lbox(ai, sgn, -half, half, uo, uin, za, zb),
                    _lbox(ai, sgn, half, sl['opening'] / 2.0 + bx, face - sg_u * d0, uin, za, zb)], d1
        ta, da = tooth(-1)
        tb, db = tooth(1)
        lo2 = -(ss[-1]['opening'] / 2.0 - k['arm_clear_mm'])
        forms.append(('snap teeth into the side slots', k['slot_arm_t_mm'], lo2, [('a', ta), ('b', tb)], max(da, db),
                      'the side-slot lips (barb on the saddle side behind a %g deg lip underside: under lift the '
                      'contact is inclined, so the hold depends on friction and arm stiffness: G2 / G16)' %
                      ss[-1]['deg']))
    # 3 U-clip over the mating part's overhanging edges: hooks under the mating part where it overhangs the beam
    mb = _wbox(variants, bodies[rec['mate']])
    pts = [[(mb[:3], mb[3:])[(n >> i) & 1][i] for i in range(3)] for n in range(8)]
    loc = [_tv(Rm, [p_[i] - pm[i] for i in range(3)]) for p_ in pts]
    mo_lo = min(sgn * x[ai] for x in loc)
    mu_lo, mu_hi = min(x[1 - ai] for x in loc), max(x[1 - ai] for x in loc)
    hA = min(k['hook_mm'], (-w_u / 2.0 - mu_lo) - 0.3)
    hB = min(k['hook_mm'], (mu_hi - w_u / 2.0) - 0.3)
    if ovA and ovB and min(hA, hB) >= k['clip_min_mm']:
        top = mo_lo - k['hook_gap_mm']
        lo3 = top - k['hook_t_mm']
        forms.append(('U-clip over the mating part edges', k['arm_t_mm'], lo3,
                      [('a', [_lbox(ai, sgn, lo3, top, uA, mu_lo + hA, za, zb)]),
                       ('b', [_lbox(ai, sgn, lo3, top, mu_hi - hB, uB, za, zb)])], max(hA, hB),
                      'the overhanging edges of %s (%.2f / %.2f mm hooks, square flanks: form closure after the %g mm '
                      'gap); it clamps the saddle to the mating part, not to the beam' % (rec['mate'], hA, hB,
                                                                                     k['hook_gap_mm'])))
    for label, t_arm, lo, hooks_b, defl, hold in forms:
        boxes = [_lbox(ai, sgn, lo, o_s + T, uA - t_arm, uA, za, zb),
                 _lbox(ai, sgn, lo, o_s + T, uB, uB + t_arm, za, zb),
                 _lbox(ai, sgn, o_s, o_s + T, uA - t_arm, -w_u / 2.0, za, zb),
                 _lbox(ai, sgn, o_s, o_s + T, w_u / 2.0, uB + t_arm, za, zb)]
        h = sha(dict(v=VERSION, k=k, boxes=boxes, base=chosen[1][gid]['variant']))[:12]
        arms = _fuse([dict(kind='box', size=[round(b[1][i] - b[0][i], 5) for i in range(3)], origin=b[0])
                      for b in boxes])
        specs = {'jig:saddle-%s' % h: dict(kind='cut', base=dict(kind='fuse', base=base['base'], tool=arms),
                                           tool=base['tool'])}
        # r8b (Dustin: one solid part): the hooks / teeth are FUSED into the jig: ONE body, one B-rep. The arms-only
        # solid (no hooks) is kept as a proof-only shape: the straight-on path is swept with it, because the hooks
        # pass the edge by the arms flexing (snap_fit_cantilever), not rigidly.
        hk = _fuse([dict(kind='box', size=[round(b[1][i] - b[0][i], 5) for i in range(3)], origin=b[0])
                    for _side, hb in hooks_b for b in hb])
        hf = sha(dict(v=VERSION, h=h, hooks=[hb for _s, hb in hooks_b]))[:12]
        specs['jig:saddlefull-%s' % hf] = dict(kind='cut', base=dict(kind='fuse', base=dict(
            kind='fuse', base=base['base'], tool=arms), tool=hk), tool=base['tool'])
        reg = _register(w, geo, specs)
        if reg is not True:
            tried.append(dict(option='clamp: %s (arms at z %.1f)' % (label, z_arm), ok=False,
                              why='a clamp solid failed to build: %s' % reg))
            continue
        cb = {gid: dict(chosen[1][gid], variant='jig:saddlefull-%s' % hf, rigid_variant='jig:saddle-%s' % h,
                        clamp_hooks=dict(gap_mm=k['hook_gap_mm'], holds=hold))}
        for bid, bd in cb.items():
            w('place', bodies={'C:' + bid: dict(key=variants[bd['variant']]['key'], pos=bd['pos'], rot=bd['rot'])})
        pairs = []
        for bid, bd in cb.items():
            bx = _wbox(variants, bd)
            pairs += [['C:' + bid, o] for o in prod + (own if bid == gid else []) if meet(bx, _wbox(variants,
                                                                                                    bodies[o]))]
            pairs += [['C:' + bid, pg] for pg in pegs]
        res = w('pairs', pairs=pairs, vol_tol=vol_tol, contact_tol=1e-3) if pairs else []
        hits = ['%s x %s %.3g mm3' % (pr[0][2:].replace(gid, '') or 'saddle', pr[1], r['common_mm3'])
                for pr, r in zip(pairs, res) if r['common_mm3'] > vol_tol]
        if not hits:                                     # the arms come on straight along the face normal too
            ext = _wbox(variants, cb[gid])
            travel = max(abs(ext[i + 3] - ext[i]) for i in range(3)) + 10.0
            env = [min(ext[i], ext[i] - ax[i] * travel) for i in range(3)] + \
                [max(ext[i + 3], ext[i + 3] - ax[i] * travel) for i in range(3)]
            obst = [o for o in prod + own if meet(env, _wbox(variants, bodies[o]))]
            nm = 'C%s:%s' % (h, gid)
            w('place', bodies={nm: dict(key=variants[cb[gid]['rigid_variant']]['key'], pos=cb[gid]['pos'],
                                        rot=cb[gid]['rot'])})
            sw = w('sweep', body=nm, vec=[x * travel for x in ax], obstacles=obst, vol_tol=vol_tol) if obst \
                else dict(volumes={})
            hits += ['path: %s %.3g mm3' % (o, v) for o, v in sw['volumes'].items() if v > vol_tol]
        if hits:
            tried.append(dict(option='clamp: %s (arms at z %.1f)' % (label, z_arm), ok=False, why='; '.join(hits[:4])))
            continue
        arm = dict(length_mm=round(o_s + T - lo, 4), t_mm=t_arm, w_mm=k['arm_w_mm'], deflection_mm=round(defl, 4),
                   holds_by=hold)
        from mech.custom.assembly_proof import snap_check
        sc_ = snap_check(geo['_manager'], arm)
        if sc_['verdict'] != 'pass':                     # an arm that would yield spreading is not a clamp
            tried.append(dict(option='clamp: %s (arms at z %.1f)' % (label, z_arm), ok=False,
                              why='fits, but the arm strain %s exceeds the allowable %s (snap_fit_cantilever)' % (
                                  sc_['value'], sc_['limit'])))
            continue
        for bid, bd in cb.items():
            w('place', bodies={bid: dict(key=variants[bd['variant']]['key'], pos=bd['pos'], rot=bd['rot'])})
            vv = variants[bd['variant']]
            com = [bd['pos'][i] + mv(bd['rot'], vv['com_mm'])[i] for i in range(3)]
            geo['bodies'][bid] = dict(variant=bd['variant'], role='tool', mass_g=vv['mass_g'],
                                      com_world_mm=[round(x, 4) for x in com], pos=bd['pos'], rot=bd['rot'],
                                      pose_basis=bd['pose_basis'])
        tried.append(dict(option='clamp: %s (arms at z %.1f)' % (label, z_arm), ok=True, why='fits: no interference'))
        return (label + (' (routed outside the mating part)' if ovA or ovB else ''), cb, arm, datum)
    if len(forms) < 2:
        tried.append(dict(option='clamp: snap teeth into the side slots', ok=False, why='the beam has no slot rows on '
                          'both side faces (or no lip row)'))
    return None


# ---- jgn migration step 2 (2026-12-10): the knob sets and REGISTRY above are ALSO rows in jig_generation (JigKnobSet
# rows 'knobs:<SET>@<VERSION>', JigStrategy rows carrying registry_json), seeded from this file. use_rows(manager)
# updates the dicts and the list IN PLACE from the LIVE rows, so every `from mech.custom.assembly_jigs import JIG`
# reference sees the row values; a set or strategy with no live row keeps the value written here (the fallback).
# Step 3 proves identical design hashes on the shelf build; step 4 (moving this code) waits for that proof.
_CODE_DEFAULTS = {n: dict(globals()[n]) for n in ('JIG', 'FENCE', 'PIN', 'SADDLE', 'PEG')}
_CODE_REGISTRY = [dict(r) for r in REGISTRY]


def use_rows(manager):
    """-> {set or 'REGISTRY': 'row <name>' | 'code'}. Re-reads every call (a row edit takes effect on the next build)."""
    tables = getattr(manager, 'objectTables', None) or {}
    src = {}
    for n, default in _CODE_DEFAULTS.items():
        row = next((r for r in (tables.get('JigKnobSet') or {}).values()
                    if _g(r, 'set_name') == n and _g(r, 'version') == VERSION), None)
        try:
            k = json.loads(_g(row, 'knobs_json') or 'null') if row is not None else None
        except (TypeError, ValueError):
            k = None
        d = globals()[n]
        d.clear()
        d.update(default)                            # a row stating only some knobs keeps the code's others
        if isinstance(k, dict) and k:
            d.update(k)
        src[n] = 'row %s' % _g(row, 'name') if isinstance(k, dict) and k else 'code'
    by_id = {}
    for r in (tables.get('JigStrategy') or {}).values():
        try:
            e = json.loads(_g(r, 'registry_json') or '{}')
        except (TypeError, ValueError):
            e = {}
        if e.get('id'):
            by_id[e['id']] = (int(_g(r, 'order', 0) or 0), e)
    REGISTRY[:] = ([e for _o, e in sorted(by_id.values(), key=lambda x: x[0])] if by_id
                   else [dict(r) for r in _CODE_REGISTRY])
    src['REGISTRY'] = 'rows (%d strategies)' % len(by_id) if by_id else 'code'
    return src
