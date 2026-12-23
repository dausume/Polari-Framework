"""
@module motors.custom.campaign_rsrm

Arc srx (srx-3): the RADIAL 6/4 SRM campaign adapter, run at the SAME task as the axial pilot (campaign_srm: driver,
load, cooling, conditions, winding limit, control policy, drive simulation, hot-spot rating) so the axial and radial
machines compare straight off the two campaigns. Only the machine changes: campaign_srm takes a radial design
through its topology hooks (_geo / _flux_fn / _Mgr), reading this module's view() of the radial geometry under the
axial key names.

Design choices (role design):
  envelope     matched: stator OD 68 mm, so case OD 80 mm (= the axial baseline case: 2 x 34 + 2 x 6) |
               full: stator OD 80 mm, case 92 mm. (The srx-1 card comparison set the radial STATOR OD to the axial
               CASE OD, which flatters the radial machine by the case wall: 'matched' is the fair comparison.)
  split        rotor OD / stator OD: 0.45 | 0.50 | 0.55 (yoke 6 mm x scale, pole depth 7 mm x scale, shaft 8 mm)
  teeth        A: 32 / 36 deg | B: 30 / 32 deg (stator / rotor arc; the axial pilot's two proportions)
  steel        the two screening recipes (material_recipe), as the axial pilot
  scale        1.0 | 1.25 (every length except the gap, lamination gauge and case wall)
  wire_awg     24 | 22
  potting      air | epoxy | alumina-epoxy-31 (thermal only)
  stack        1 (default) | n ganged on one shaft
  stack_mm     the active stack length (default 30 x scale; the axial body is 41 mm at scale 1)
Fixed: the axial pilot's (campaign_srm.FIXED), unchanged.
Not modelled (stated in limits): rotor steel loss (as the axial pilot), end-turn field, the case wall's thermal
resistance (the lumped surface is the stator OD + end faces, as the radial card).
"""
import json
import math
import sys

from motors.custom import campaign_srm as A

NAME, VERSION = 'rsrm-6-4', 'srx-3'
MM = 1e-3
ENVELOPES = {'matched': 68.0, 'full': 80.0}
SPLITS = (0.45, 0.5, 0.55)
TEETH = A.TEETH
SCALES = (1.0, 1.25, 1.5)
WIRE_AWGS = A.WIRE_AWGS
FIXED = A.FIXED
CONTROLS = ({'envelope': 'matched', 'split': 0.5, 'teeth': 'B', 'steel': 'mild-sheet-0.5-radial-normal',
             'potting': 'air', 'scale': 1.0, 'wire_awg': 24},)
LIMITS_ALWAYS = ['radial machine: rotor steel loss not computed (as the axial pilot); the lumped cooling surface is '
                 'the stator OD and end faces (the case wall\'s resistance not added)']


def _gate(name, ok, why):
    return dict(gate=name, ok=ok, why=why)


def view(P):
    """the radial geometry (rsrm.geometry) plus the axial key names campaign_srm reads: tooth width at the coil's
    mean radius (bs x rm), depth = the stack, ht = tooth height, tb = yoke, one coil per tooth, yoke volume"""
    from motors.custom import rsrm as RS
    g = RS.geometry(P)
    g = dict(g, rm=g['coil_rm'], depth=g['L'], ht=g['r_sy'] - g['r_sb'], tb=g['r_so'] - g['r_sy'],
             n_coils=g['ns'], v_return=math.pi * (g['r_so'] ** 2 - g['r_sy'] ** 2) * g['L'])
    return g


def params_for(design, turns, fixed):
    from motors.custom import material_recipe as MR
    from motors.rsrm_seed import BASE
    k = float(design.get('scale', 1.0))
    od = k * ENVELOPES[design['envelope']]
    ts, tr = TEETH[design['teeth']]
    rec = MR.recipe(design['steel'])
    P = dict(BASE)
    P.update(_topology='radial', stator_od_mm=od, rotor_od_mm=float(design['split']) * od,
             stator_yoke_mm=k * BASE['stator_yoke_mm'], rotor_pole_depth_mm=k * BASE['rotor_pole_depth_mm'],
             stack_mm=float(design.get('stack_mm') or k * BASE['stack_mm']), tooth_arc_deg=ts, rotor_arc_deg=tr,
             coil_turns=int(turns), wire_awg=A.awg_of(design, fixed), steel_bh=rec['bh'],
             t_winding_max_c=fixed['t_winding_max_c'], h_w_m2k=fixed['h_w_m2k'],
             steel_lamination_mm=rec['lamination']['gauge_mm'],
             steel_stacking_factor=rec['lamination']['stack_factor'])
    P.pop('fill', None)
    if rec.get('mu_ri'):
        P['steel_mu_ri'] = rec['mu_ri']
    else:
        P.pop('steel_mu_ri', None)
    return P


def gates(design, fixed):
    from motors.custom import axf_srm as S, material_recipe as MR, winding_process as W, rsrm as RS
    from motors.custom import winding_insulation as WI, axf_thermal as TH, motor_families as MF
    fx = A.fixed_for(fixed)
    design = A.with_defaults(design, fixed)
    out, der = [], {}
    if design.get('envelope') not in ENVELOPES or float(design.get('split', 0)) not in SPLITS or \
            design.get('teeth') not in TEETH or design.get('potting', 'air') not in A.POTTING or \
            float(design.get('scale', 1.0)) not in SCALES or A.awg_of(design, fixed) not in WIRE_AWGS:
        return [_gate('design', False, 'unknown choice %s' % design)], der
    n_st = design.get('stack', 1)
    if not (isinstance(n_st, (int, float)) and n_st == int(n_st) and 1 <= n_st <= 12):
        return [_gate('design', False, 'stack must be a whole number of units 1..12, got %r' % n_st)], der
    sup = S.topology_support(6, 4, 3)
    out.append(_gate('topology', sup is None, sup or 'verified 6/4 three-phase layout'))
    ts, tr = TEETH[design['teeth']]
    bad = [r['rule'] for r in S.arc_rules(ts, tr, 3, 4) if not r['holds']]
    out.append(_gate('arc rules', not bad, 'fail: %s' % bad if bad else 'self-starting, arcs fit the pole pitch'))
    P0 = params_for(design, 1, fx)
    g = view(P0)
    if not g['ok'] or g['cw'] <= 0.5 * MM or g['ch'] <= 0:
        out.append(_gate('geometry', False, 'radial stack does not close or the slot holds no coil (side %.2f x '
                                            '%.2f mm)' % (g['cw'] / MM, g['ch'] / MM)))
        return out, der
    out.append(_gate('geometry', True, 'coil side %.2f (tangential, at the mean radius) x %.2f mm (radial); slot '
                                       'sector %.1f mm^2' % (g['cw'] / MM, g['ch'] / MM, g['window'] / MM / MM)))
    ins = WI.resolve(design.get('insulation'), A.awg_of(design, fx))
    out.append(_gate('insulation', ins['ok'], ins.get('why') or ins.get('od_basis') or
                     'nominal bought magnet wire (class not stated)'))
    if not ins['ok']:
        return out, der
    per = 2 * (g['bs'] * g['rm'] + g['L'])
    # the coil side is a sector: the rectangle cw x ch at the mean radius has the sector's area (cw = dtheta rm)
    wf = W.fit(dict(build_m=g['cw'], traverse_m=g['ch'], former_perimeter_m=per, lead_length_m=0.15),
               fx['process'], {'awg': A.awg_of(design, fx)}, enamel_od_mm=fx.get('enamel_od_mm'),
               t_hot_c=fx['t_winding_max_c'], od_add_mm=ins['od_add_mm'], od_basis=ins['od_basis'],
               requested_turns=design.get('turns'))
    der['winding'] = wf
    out.append(_gate('winding fit', bool(wf.get('buildable')), wf.get('refusal') or
                     '%d turns / coil, %d layers (slot sector as its mean-radius rectangle; the narrow inner end '
                     'is not resolved)' % (wf['turns'], wf['layers'])))
    if not wf.get('buildable'):
        return out, der
    od = float(P0['stator_od_mm']) + 2 * fx['case_wall_mm']
    face = next((k for k, v in A.NEMA_FACE_MM.items() if v >= od), None)
    out.append(_gate('mount / clearance', od <= fx['max_case_od_mm'],
                     'case OD %.1f mm vs %.0f mm envelope; adapter class %s' % (od, fx['max_case_od_mm'],
                                                                               face or 'none fits')))
    rec = MR.recipe(design['steel'])
    q = MR.qualify(rec) if rec else dict(status='not-local', why=['unknown recipe'])
    out.append(_gate('sourcing', q['status'] != 'not-local', '%s (%s)' % (rec['availability'] if rec else '?',
                                                                         q['status'])))
    # a radial stack: sheets normal to the shaft (punched / cut rings stacked axially); in-plane r-theta flux runs
    # along the sheets. The recipes name the axial machine's orientation; the law is the same in-plane one.
    law, why = MR.region_law(rec, 'axial') if rec else (None, 'no recipe')
    out.append(_gate('material orientation', law is not None, why or 'sheets normal to the shaft (stacked rings): '
                                                                    'radial and tangential flux run along them'))
    ok_drv = fx['driver_topology'] == 'asymmetric-half-bridge' and fx['driver_phases'] >= 3
    out.append(_gate('controller requirement', ok_drv, 'asymmetric half-bridge per phase + rotor angle'))
    pot = ins.get('potting') or design.get('potting', 'air')
    try:
        out.append(_gate('potting', True, '%s (k %.3g W/m K)' % (A.POTTING.get(pot, pot), TH.k_of(pot))))
    except TH.Unknown as exc:
        out.append(_gate('potting', False, 'potting conductivity unknown: %s' % exc))
    frm = ins.get('former') or design.get('former', A.HOT_SPOT_STACK['former'])
    try:
        out.append(_gate('former', True, '%s (k %.3g W/m K)' % (frm, TH.k_of(frm))))
    except TH.Unknown as exc:
        out.append(_gate('former', False, 'former conductivity unknown: %s' % exc))
    fam = MF.check(fx.get('family'), dict(former=frm, potting=pot), fx['t_winding_max_c'],
                   structural_potting=ins['route'] == 'spool-embedded')
    out += [_gate(x['gate'], x['ok'], x['why']) for x in fam['gates']]
    der.update(params=params_for(design, wf['turns'], fx), mount_adapter=face, case_od_mm=od, qualification=q,
               recipe=design['steel'], potting=pot, former=frm, family=fam['family'], insulation=dict(ins),
               family_notes=list(fam['notes']) + list(ins.get('notes') or []) + LIMITS_ALWAYS,
               serviceability='rewindable' if pot == 'air' else 'potted: not rewindable')
    return out, der


def screen(design, der, fixed, corner, numeric):
    return A._evaluate(A.with_defaults(design, fixed), der, fixed, corner, 'screen')


def refine(design, der, fixed, corner, numeric):
    return A._evaluate(A.with_defaults(design, fixed), der, fixed, corner, 'refine')


ADAPTER = sys.modules[__name__]
