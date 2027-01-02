"""
@module motors.custom.gang_block

SEVERAL SMALL MOTORS ON ONE SHAFT AS A BLOCK THAT CAN BE BUILT (Dustin 2027-01-01: a ganged motor block for the first screwdriver, unwieldy or not, as a datapoint). For the double-sided axial reluctance motor of campaign_srm: two discs with teeth and coils, between them a rotor of
steel segments.

  block(dims, count, knobs)   every part with its place along the shaft (0 = front face of the front cap, + toward the back), sizes and how many
  vernier(hub, rotor, stroke_deg, count)   the turns that set the rotors apart with ALIKE parts: two hole circles of different number
  checks(b, current_a, rpm)   shaft whirl, pull of a rotor that sits off the middle, what holds the segments, pressure on the flat

COUNTERSUNK screws hold rotor to hub: the coils stand 1 mm before the rotor, and a head on top would rub on them.
FOUR MOTORS: set them as two alike pairs 15 degrees apart (0, 15, 0, 15), not 7.5: isle's toothed disc has edges every 15 degrees only, and with two phases on at once that gives more (2027-01-01).
WHY THE HOLES: rotors set apart by stroke / count pull evenly (srm_standstill.gang_hold, 'spread'); with the same parts turned back they are 'alike', and one driver can run them all. Both can be measured on one block, with two motors or with four.
ORDER OF BUILDING: from the front cap back: shaft with its collar in the front bearing, then ring, disc, rotor on its hub, disc, motor after motor, each rotor reached from the side before its second disc goes on. The back nut draws hubs and back bearing against the collar: that sets every rotor along the
shaft. Six tie rods between the coils, screwed into the front cap, clamp discs and rings: that sets every air gap. The back bearing slides in its cap; the wave washer behind it pushes the whole shaft forward, harder than rotors off the middle can pull it back (spring_n).
THE FRONT FACE (isle's gear case, 2027-01-01): a round shoulder centres it, six M3 on their own circle clamp it; the shaft ends 7 before the cap, room for the first sun. Two M3 in the rim of each cap hold the grip.
THE SENSOR IN THE FRONT CAP (isle, 2027-01-02: the magnet clutch weakens when warm, so the control must know): a blind hole from the rim, sensor_hole = across, deep, angle; at the angle of the wire slots, so its lead joins theirs.
CLOSED ALL ROUND: discs, rings and caps are the outside; only one slot a motor for its wires is open: in the middle of the distance ring, where past the rotor's rim there is room all round to lead them.
mm, N, N m, kg. Pure. What is chosen is a knob; nothing is made or measured.
"""
import math

MU0, E_STEEL = 4e-7 * math.pi, 2.0e11
KNOBS = dict(shaft_mm=8.0, flat_mm=0.7, end_mm=5.0, end_long_mm=7.0, hub_mm=20.0, flange_mm=29.0, flange_thick_mm=2.6, hub_holes=16, rotor_holes=12, circle_mm=24.0, screw_mm=2.0, screw_head_mm=(3.8, 1.2), between_mm=4.0, ring_wall_mm=2.0, cap_mm=10.0, rods=6, rod_mm=3.0, rod_air_mm=0.55, collar_mm=12.0, back_thread_mm=6.0, back_long_mm=9.0, shoulder_mm=(30.0, 2.0), face_screws=(6, 3.0, 64.0, 7.0), face_hole_mm=9.0, rim_screws=(3.0, 8.0, (255.0, 285.0)), wire_slot=(8.0, 4.0, 75.0), sensor_hole=(4.0, 12.0, 75.0), spring_over_pull=1.3, bearing_mm=(8.0, 22.0, 7.0), lip_mm=1.2, sensor_mm=12.0, former_mm=0.42)
#: WHICH BLOCK IS FOR WHAT: alike but for the front end of the shaft. Never put one in the other's place: the first sun differs
VARIANTS = dict(driver=dict(use='screwdriver: its end runs through the magnet clutch (isle, robot_mounts open_driver_coupling) into the first sun, 18 teeth, module 0.5; that sun turns on it as on a bush', knobs=dict(end_mm=5.0, end_long_mm=13.8, end_flat_mm=(0.5, 5.3))), gripper=dict(use='gripper behind the elbow, one motor: sun of 18 teeth, module 0.4', knobs=dict(end_mm=3.0)))
RHO = dict(steel=7850.0, aluminium=2700.0, copper=8960.0)


def vernier(hub, rotor, stroke_deg, count):
    """-> dict(step_deg: the finest turn the two circles can take, needed_deg, turns [deg of each rotor], screws: how many holes meet in every one of them, ok)"""
    step = 360.0 / math.lcm(hub, rotor)
    need = stroke_deg / count
    k = need / step
    return dict(step_deg=step, needed_deg=need, turns=[need * i for i in range(count)], screws=math.gcd(hub, rotor), ok=abs(k - round(k)) < 1e-9)


def block(g, count=4, k=KNOBS):
    """g: fmap_geo of the campaign: ri, ro, ht (tooth), tb (disc), gap, tr (rotor), cw (coil build), ns, nr, in mm; arcs bs / br in degrees as tooth_arc, segment_arc"""
    one = 2 * (g['tb'] + g['ht'] + g['gap']) + g['tr']
    # tie rods run between the coils, outside the turning rotor and inside the rings
    rod_r = g['ro'] + k['lip_mm'] + k['rod_air_mm'] + 0.5 + k['rod_mm'] / 2
    inside = rod_r + k['rod_mm'] / 2 + 0.5
    disc_od = 2 * (inside + k['ring_wall_mm'])
    case_od, cap, step = disc_od, k['cap_mm'], one + k['between_mm']
    ring = one - 2 * g['tb']
    long_ = 2 * cap + count * one + (count - 1) * k['between_mm']
    mid = [cap + one / 2 + i * step for i in range(count)]                                            # of each rotor
    parts = [
        dict(part='front cap', count=1, made='aluminium, turned; a hole %g x %g deep from the rim at %g degrees for a temperature sensor' % k['sensor_hole'], od=case_od, long=cap, at=[0.0]),
        dict(part='back cap', count=1, made='aluminium, turned', od=case_od, long=cap, at=[long_ - cap]),
        dict(part='tie rod', count=k['rods'], made='steel, M%g threaded both ends, nut at the back' % k['rod_mm'], od=k['rod_mm'], long=long_ - cap + 8.0 + 4.0, circle=2 * rod_r, at=[cap - 8.0]),
        dict(part='wave washer', count=1, made='spring steel, standard part', od=21.5, bore=15.0, long=0.5, at=[long_ - cap + k['bearing_mm'][2]]),
        dict(part='ball bearing %g x %g x %g' % k['bearing_mm'], count=2, made='standard part', od=k['bearing_mm'][1], bore=k['bearing_mm'][0], long=k['bearing_mm'][2], at=[cap - k['bearing_mm'][2], long_ - cap]),
        dict(part='shaft', count=1, made='steel, turned: %g mm end for the sun, seat, collar of %g, one flat, M%g at the back' % (k['end_mm'], k['collar_mm'], k['back_thread_mm']), od=k['shaft_mm'], long=long_ + k['end_long_mm'] + 2.0, collar=(k['collar_mm'], one / 2 - g['tr'] / 2), at=[-k['end_long_mm']]),
        # a hub lies flush with the front of its rotor and its sleeve reaches the next; the last one is the same part cut to the back bearing
        dict(part='hub', count=count - 1, made='aluminium, turned and drilled', od=k['hub_mm'], bore=k['shaft_mm'], long=step, flange=k['flange_mm'], at=[m - g['tr'] / 2 for m in mid[:-1]]),
        dict(part='last hub', count=1, made='as hub, cut shorter', od=k['hub_mm'], bore=k['shaft_mm'], long=one / 2 + g['tr'] / 2, flange=k['flange_mm'], at=[mid[-1] - g['tr'] / 2]),
dict(part='back nut M%g' % k['back_thread_mm'], count=1, made='standard part', od=10.0, bore=k['back_thread_mm'], long=5.0, at=[long_ - cap + k['bearing_mm'][2] + 0.2]),
        dict(part='rotor spider', count=count, made='aluminium, milled', od=2 * (g['ro'] + k['lip_mm']), bore=k['hub_mm'] + 0.1, long=g['tr'], at=[m - g['tr'] / 2 for m in mid]),
        dict(part='rotor segment', count=count * g['nr'], made='electrical steel strip 0.5 mm, glued', long=g['tr'], at=[m - g['tr'] / 2 for m in mid]),
        dict(part='stator disc', count=2 * count, made='electrical steel strip wound to a ring', od=disc_od, bore=2 * (g['ri'] - g['cw'] - 0.6), long=g['tb'], at=sorted([m - one / 2 for m in mid] + [m + one / 2 - g['tb'] for m in mid])),
        dict(part='stator tooth', count=2 * count * g['ns'], made='electrical steel strip 0.5 mm, glued', long=g['ht'], at=sorted([m - one / 2 + g['tb'] for m in mid] + [m + one / 2 - g['tb'] - g['ht'] for m in mid])),
        dict(part='coil', count=2 * count * g['ns'], made='%d turns AWG %d on a former' % (g['turns'], g['awg']), long=g['ch'], at=sorted([m - one / 2 + g['tb'] for m in mid] + [m + one / 2 - g['tb'] - g['ch'] for m in mid])),
        dict(part='distance ring', count=count, made='aluminium, turned: its length sets both air gaps; a slot %g x %g in its middle for the wires' % k['wire_slot'][:2], od=disc_od, bore=2 * inside, long=ring, at=[m - ring / 2 for m in mid])]
    if count > 1:
        parts.append(dict(part='ring between motors', count=count - 1, made='aluminium, turned', od=disc_od, bore=2 * inside, long=k['between_mm'], at=[m + one / 2 for m in mid[:-1]]))
    seg = math.radians(g['segment_arc']) / 2 * (g['ro'] ** 2 - g['ri'] ** 2)
    tooth = math.radians(g['tooth_arc']) / 2 * (g['ro'] ** 2 - g['ri'] ** 2)
    ann = lambda p: math.pi / 4 * (p['od'] ** 2 - p.get('bore', 0.0) ** 2) * p['long']
    for p in parts:
        n = p['part']
        v = dict(ann=ann(p)) if 'od' in p else {}
        mm3 = seg * g['tr'] * g['steel_share'] if n == 'rotor segment' else tooth * g['ht'] * g['steel_share'] if n == 'stator tooth' else v['ann'] * g['steel_share'] if n == 'stator disc' else \
            v['ann'] + math.pi / 4 * (k['flange_mm'] ** 2 - k['hub_mm'] ** 2) * k['flange_thick_mm'] if n in ('hub', 'last hub') else v['ann'] - g['nr'] * seg * g['tr'] if n == 'rotor spider' else v.get('ann', 0.0) * (0.75 if 'cap' in n else 1.0)
        p['kg_each'] = g['coil_kg'] if n == 'coil' else 0.012 if 'bearing' in n else mm3 * 1e-9 * RHO['steel' if 'steel' in p['made'] else 'aluminium']
    return dict(count=count, rod_circle_mm=2 * rod_r, inside_mm=2 * inside, long_mm=long_, across_mm=case_od, one_mm=one, step_mm=step, rotors_mid_mm=mid, parts=parts, kg=sum(p['count'] * p['kg_each'] for p in parts), segment_kg=seg * g['tr'] * g['steel_share'] * RHO['steel'] * 1e-9, tooth_mm2=tooth, bearings_apart_mm=long_ - 2 * cap + k['bearing_mm'][2],
                turning_kg=sum(p['count'] * p['kg_each'] for p in parts if p['part'] in ('shaft', 'hub', 'last hub', 'rotor spider', 'rotor segment')))


def checks(b, g, current_a, rpm, torque_nm, off_mm=0.1, k=KNOBS):
    """off_mm: how far a rotor sits off the middle between its discs (an ASSUMED making error)"""
    w, L, d = rpm * 2 * math.pi / 60, b['bearings_apart_mm'] / 1e3, k['shaft_mm'] / 1e3
    i = math.pi * d ** 4 / 64 * 0.85                                                                  # the flat and the loose sleeves take nothing off but this
    whirl = math.pi ** 2 * math.sqrt(E_STEEL * i / (b['turning_kg'] / L * L ** 4)) * 60 / (2 * math.pi)
    pull = lambda gap: (MU0 * g['turns'] * current_a / (gap / 1e3)) ** 2 * b['tooth_mm2'] * 1e-6 / (2 * MU0) * 2       # two teeth a phase on each side; steel takes nothing: too much rather than too little
    net = pull(g['gap'] - off_mm) - pull(g['gap'] + off_mm)
    throw = b['segment_kg'] * w * w * (g['ri'] + g['ro']) / 2e3
    # the spider's rim alone, glue not counted: a strip between two spokes, held at both ends
    span = 2 * g['ro'] * math.sin(math.radians(g['segment_arc']) / 2)
    rim = throw * span / 12.0 / (g['tr'] * k['lip_mm'] ** 2 / 6.0)
    chord = 2 * math.sqrt((d / 2) ** 2 - (d / 2 - k['flat_mm'] / 1e3) ** 2)
    flat = torque_nm / b['count'] / (chord ** 2 / 6 * 8e-3) / 1e6                                     # on 8 mm of each hub's flat, pressed like a wedge at its edges
    n_, d_, circle, deep = k['face_screws']
    held = 0.15 * n_ * 0.7 * 640.0 * 5.03 * circle / 2e3                                              # M3, class 8.8, drawn to 0.7 of yield; friction 0.15 (ASSUMED) alone carries the torque
    strip = math.pi * 2.5 * deep * 0.75 * 100.0                                                       # thread in plain aluminium, 100 MPa in shear (ASSUMED)
    return dict(stiff_n_per_mm=net * b['count'] / off_mm, spring_n=k['spring_over_pull'] * net * b['count'], face_holds_nm=held, thread_margin=strip / (0.7 * 640.0 * 5.03), whirl_rpm=whirl, whirl_margin=whirl / rpm, pull_one_side_n=pull(g['gap']), pull_off_middle_n=net, pull_all_n=net * b['count'], segment_thrown_n=throw, rim_mpa=rim, flat_pressed_mpa=flat)


def geo(P, turns_kg):
    """the dict block() wants from a campaign's derived params"""
    return dict(ri=P['tooth_ri_mm'], ro=P['tooth_ro_mm'], ht=P['tooth_axial_mm'], tb=P['back_disc_mm'], gap=P['gap_mm'], tr=P['segment_axial_mm'], ns=P['stator_teeth'], nr=P['rotor_segments'], tooth_arc=P['tooth_arc_deg'], segment_arc=P['segment_arc_deg'], steel_share=P['steel_stacking_factor'], turns=P['coil_turns'], awg=P['wire_awg'], coil_kg=turns_kg, cw=3.63, ch=6.5)


def cooling(b, g, loss_w, h_w_m2k=10.0, coil_k_w=2.06, rise_k=60.0, across_mm=71.5):
    """HOW MUCH LESS A MOTOR MAY DO WITHOUT END WHEN IT STANDS IN A BLOCK. The simulation cools one motor by its two faces and its rim in still air; in a block a face toward a neighbour gives nothing off, and only the outermost ones have a cap to do it.
    loss_w: what one motor alone may lose at a standstill; coil_k_w: from its coils to its steel. Torque goes as the loss (current squared; the steel is far from full). -> [dict(motor, area_share, loss_w, torque_share)] front to back.
    Heat from motor to motor and into gear case and grip: NOT counted. Short bursts hardly change: there the heat stays in the copper"""
    one, out = b['one_mm'], []
    face, rim = math.pi / 4 * across_mm ** 2, math.pi * across_mm * one
    for i in range(b['count']):
        a = (rim + face * ((i == 0) + (i == b['count'] - 1))) / (rim + 2 * face)
        r = lambda share: 1.0 / (h_w_m2k * (rim + 2 * face) * 1e-6 * share) + coil_k_w
        out.append(dict(motor=i + 1, area_share=a, loss_w=min(loss_w, rise_k / r(a)), torque_share=min(1.0, rise_k / r(a) / loss_w)))
    return out


def winding(g, count, turn_mm=61.92, lead_mm=300.0, bare_mm=0.5106, over_mm=0.5356, per_layer=11):
    """what winding a block takes: each coil in layers on a mandrel the shape of a tooth, the whole no wider than half the room between two teeth. Two coils a phase on each disc, four in series; six ends a motor"""
    coils = 2 * count * g['ns']
    one = g['turns'] * turn_mm + lead_mm
    layers = math.ceil(g['turns'] / per_layer)
    half = g['ri'] * math.sin(math.radians((360.0 / g['ns'] - g['tooth_arc']) / 2))
    return dict(coils=coils, turns=g['turns'], layers=layers, per_layer=per_layer, build_mm=layers * over_mm, room_mm=half, left_for_insulation_mm=half - layers * over_mm, wire_m_each=one / 1e3, wire_m=coils * one / 1e3, copper_kg=coils * one * math.pi / 4 * bare_mm ** 2 * 8.96e-6, ends_a_motor=6, high_mm=per_layer * over_mm)


def variant(name, g, count):
    """a block for a stated use -> block(...) with its shaft end named"""
    v = VARIANTS[name]
    k = dict(KNOBS, **v['knobs'])
    b = block(g, count, k)
    out = dict(b, variant=name, use=v['use'], shaft_end_mm=k['end_mm'])
    if k.get('end_flat_mm'):                                                                          # a flat on the thin end, deep x long from the cap face: it turns the clutch's first disc; lengthwise washer, second disc, sun and carrier keep that disc in, so no screw
        deep, long = k['end_flat_mm']
        r = k['end_mm'] / 2
        chord = 2 * math.sqrt(r * r - (r - deep) ** 2)
        out['end_flat'] = dict(deep_mm=deep, long_mm=long, chord_mm=chord, mpa_per_nm=1e3 / (chord ** 2 / 6 * (long - 0.2)))
    return out
