"""
@module motors.custom.gang_block

SEVERAL SMALL MOTORS ON ONE SHAFT AS A BLOCK THAT CAN BE BUILT (Dustin 2027-01-01: a ganged motor block for the first screwdriver, unwieldy or not, as a datapoint). For the double-sided axial reluctance motor of campaign_srm: two discs with teeth and coils, between them a rotor of
steel segments.

  block(dims, count, knobs)   every part with its place along the shaft (0 = front face of the front cap, + toward the back), sizes and how many
  vernier(hub, rotor, stroke_deg, count)   the turns that set the rotors apart with ALIKE parts: two hole circles of different number
  checks(b, current_a, rpm)   shaft whirl, pull of a rotor that sits off the middle, what holds the segments, pressure on the flat

WHY THE HOLES: rotors set apart by stroke / count pull evenly (srm_standstill.gang_hold, 'spread'); with the same parts turned back they are 'alike', and one driver can run them all. Both can be measured on one block, with two motors or with four.
ORDER OF BUILDING: from the back cap forward, one disc, rotor, disc after another, each rotor reached from the side before its front disc goes on; the front nut draws hubs and sleeves together, which sets every rotor along the shaft.
mm, N, N m, kg. Pure. What is chosen is a knob; nothing is made or measured.
"""
import math

MU0, E_STEEL = 4e-7 * math.pi, 2.0e11
KNOBS = dict(shaft_mm=8.0, flat_mm=0.7, end_mm=5.0, end_long_mm=16.0, hub_mm=20.0, flange_mm=29.0, flange_thick_mm=2.6, hub_holes=16, rotor_holes=12, circle_mm=24.0, screw_mm=2.5, between_mm=4.0, ring_wall_mm=2.0, case_wall_mm=2.0, cap_mm=10.0, bearing_mm=(8.0, 22.0, 7.0), lip_mm=1.2, sensor_mm=12.0)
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
    disc_od = 2 * (g['ro'] + g['cw'] + 0.6) + 2 * k['ring_wall_mm']
    case_od, cap, step = disc_od + 2 * k['case_wall_mm'], k['cap_mm'], one + k['between_mm']
    ring = one - 2 * g['tb']
    long_ = 2 * cap + count * one + (count - 1) * k['between_mm']
    mid = [cap + one / 2 + i * step for i in range(count)]                                            # of each rotor
    parts = [
        dict(part='front cap', count=1, made='aluminium, turned', od=case_od, long=cap, at=[0.0]),
        dict(part='back cap', count=1, made='aluminium, turned', od=case_od, long=cap, at=[long_ - cap]),
        dict(part='case tube', count=1, made='aluminium tube', od=case_od, bore=disc_od, long=long_ - 2 * cap, at=[cap]),
        dict(part='ball bearing %g x %g x %g' % k['bearing_mm'], count=2, made='standard part', od=k['bearing_mm'][1], bore=k['bearing_mm'][0], long=k['bearing_mm'][2], at=[cap - k['bearing_mm'][2], long_ - cap]),
        dict(part='shaft', count=1, made='steel, turned, one flat', od=k['shaft_mm'], long=long_ + k['end_long_mm'], at=[-k['end_long_mm']]),
        # a hub lies flush with the front of its rotor and its sleeve reaches the next; the last one is the same part cut to the back bearing
        dict(part='hub', count=count - 1, made='aluminium, turned and drilled', od=k['hub_mm'], bore=k['shaft_mm'], long=step, flange=k['flange_mm'], at=[m - g['tr'] / 2 for m in mid[:-1]]),
        dict(part='last hub', count=1, made='as hub, cut shorter', od=k['hub_mm'], bore=k['shaft_mm'], long=one / 2 + g['tr'] / 2, flange=k['flange_mm'], at=[mid[-1] - g['tr'] / 2]),
        dict(part='front sleeve', count=1, made='aluminium, turned', od=12.0, bore=k['shaft_mm'], long=one / 2 - g['tr'] / 2, at=[cap]),
        dict(part='rotor spider', count=count, made='aluminium, milled', od=2 * (g['ro'] + k['lip_mm']), bore=k['hub_mm'] + 0.1, long=g['tr'], at=[m - g['tr'] / 2 for m in mid]),
        dict(part='rotor segment', count=count * g['nr'], made='electrical steel strip 0.5 mm, glued', long=g['tr'], at=[m - g['tr'] / 2 for m in mid]),
        dict(part='stator disc', count=2 * count, made='electrical steel strip wound to a ring', od=disc_od, bore=2 * (g['ri'] - g['cw'] - 0.6), long=g['tb'], at=sorted([m - one / 2 for m in mid] + [m + one / 2 - g['tb'] for m in mid])),
        dict(part='stator tooth', count=2 * count * g['ns'], made='electrical steel strip 0.5 mm, glued', long=g['ht'], at=sorted([m - one / 2 + g['tb'] for m in mid] + [m + one / 2 - g['tb'] - g['ht'] for m in mid])),
        dict(part='coil', count=2 * count * g['ns'], made='%d turns AWG %d on a former' % (g['turns'], g['awg']), long=g['ch'], at=sorted([m - one / 2 + g['tb'] for m in mid] + [m + one / 2 - g['tb'] - g['ch'] for m in mid])),
        dict(part='distance ring', count=count, made='aluminium, turned: its length sets both air gaps', od=disc_od, bore=disc_od - 2 * k['ring_wall_mm'], long=ring, at=[m - ring / 2 for m in mid])]
    if count > 1:
        parts.append(dict(part='ring between motors', count=count - 1, made='aluminium, turned, two slots for wires', od=disc_od, bore=disc_od - 2 * k['ring_wall_mm'], long=k['between_mm'], at=[m + one / 2 for m in mid[:-1]]))
    seg = math.radians(g['segment_arc']) / 2 * (g['ro'] ** 2 - g['ri'] ** 2)
    tooth = math.radians(g['tooth_arc']) / 2 * (g['ro'] ** 2 - g['ri'] ** 2)
    ann = lambda p: math.pi / 4 * (p['od'] ** 2 - p.get('bore', 0.0) ** 2) * p['long']
    for p in parts:
        n = p['part']
        v = dict(ann=ann(p)) if 'od' in p else {}
        mm3 = seg * g['tr'] * g['steel_share'] if n == 'rotor segment' else tooth * g['ht'] * g['steel_share'] if n == 'stator tooth' else v['ann'] * g['steel_share'] if n == 'stator disc' else \
            v['ann'] + math.pi / 4 * (k['flange_mm'] ** 2 - k['hub_mm'] ** 2) * k['flange_thick_mm'] if n in ('hub', 'last hub') else v['ann'] - g['nr'] * seg * g['tr'] if n == 'rotor spider' else v.get('ann', 0.0) * (0.75 if 'cap' in n else 1.0)
        p['kg_each'] = g['coil_kg'] if n == 'coil' else 0.012 if 'bearing' in n else mm3 * 1e-9 * RHO['steel' if 'steel' in p['made'] else 'aluminium']
    return dict(count=count, long_mm=long_, across_mm=case_od, one_mm=one, step_mm=step, rotors_mid_mm=mid, parts=parts, kg=sum(p['count'] * p['kg_each'] for p in parts), segment_kg=seg * g['tr'] * g['steel_share'] * RHO['steel'] * 1e-9, tooth_mm2=tooth, bearings_apart_mm=long_ - 2 * cap + k['bearing_mm'][2],
                turning_kg=sum(p['count'] * p['kg_each'] for p in parts if p['part'] in ('shaft', 'hub', 'last hub', 'front sleeve', 'rotor spider', 'rotor segment')))


def checks(b, g, current_a, rpm, torque_nm, off_mm=0.1, k=KNOBS):
    """off_mm: how far a rotor sits off the middle between its discs (an ASSUMED making error)"""
    w, L, d = rpm * 2 * math.pi / 60, b['bearings_apart_mm'] / 1e3, k['shaft_mm'] / 1e3
    i = math.pi * d ** 4 / 64 * 0.85                                                                  # the flat and the loose sleeves take nothing off but this
    whirl = math.pi ** 2 * math.sqrt(E_STEEL * i / (b['turning_kg'] / L * L ** 4)) * 60 / (2 * math.pi)
    pull = lambda gap: (MU0 * g['turns'] * current_a / (gap / 1e3)) ** 2 * b['tooth_mm2'] * 1e-6 / (2 * MU0) * 2       # two teeth a phase on each side; steel takes nothing: too much rather than too little
    net = pull(g['gap'] - off_mm) - pull(g['gap'] + off_mm)
    throw = b['segment_kg'] * w * w * (g['ri'] + g['ro']) / 2e3
    chord = 2 * math.sqrt((d / 2) ** 2 - (d / 2 - k['flat_mm'] / 1e3) ** 2)
    flat = torque_nm / b['count'] / (chord ** 2 / 6 * 8e-3) / 1e6                                     # on 8 mm of each hub's flat, pressed like a wedge at its edges
    return dict(whirl_rpm=whirl, whirl_margin=whirl / rpm, pull_one_side_n=pull(g['gap']), pull_off_middle_n=net, pull_all_n=net * b['count'], segment_thrown_n=throw, flat_pressed_mpa=flat)


def geo(P, turns_kg):
    """the dict block() wants from a campaign's derived params"""
    return dict(ri=P['tooth_ri_mm'], ro=P['tooth_ro_mm'], ht=P['tooth_axial_mm'], tb=P['back_disc_mm'], gap=P['gap_mm'], tr=P['segment_axial_mm'], ns=P['stator_teeth'], nr=P['rotor_segments'], tooth_arc=P['tooth_arc_deg'], segment_arc=P['segment_arc_deg'], steel_share=P['steel_stacking_factor'], turns=P['coil_turns'], awg=P['wire_awg'], coil_kg=turns_kg, cw=3.63, ch=6.5)
