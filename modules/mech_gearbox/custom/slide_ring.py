"""
@module mech_gearbox.custom.slide_ring

A PLANETARY STAGE SWITCHED BY SLIDING ITS RING (Dustin 2027-01-01, by way of isle: a screwdriver whose gears are changed by hand, or by solenoids on a robot). Forward the ring's dogs stand in the case: the stage reduces. Back its own inside teeth also
mesh with teeth cut on the planet carrier: ring and carrier are one, the stage turns as a block, 1:1.

THE RULE THIS MODULE IS FOR: the ring may never be held by both at once. Then sun, carrier and case are one piece and the tool stops dead. So the dogs must have left the case BEFORE the carrier's teeth are met: grip in the case < gap to the carrier, and the
difference is a free stretch in which the ring holds nothing. The stroke is then shared: what is left of it past the gap is the grip on the carrier.

  layout(...)   lengths along the axis, 0 = back face of the planets, + toward the front (the bit)
  dogs(...)     what presses and shears the dogs, from the torque the case takes
  dog_ring(...) a steel ring with the slots for them, set in an aluminium case and kept from turning by pins lying half in the one, half in the other
"""


def layout(face_mm, stroke_mm, case_grip_mm, gap_mm, over_mm=0.5):
    """-> dict(ok, why, ring_long_mm, ring_forward/back (from, to), carrier_teeth (from, to), carrier_grip_mm, free_mm, stage_long_mm: what the stage takes up between its neighbours, without plates)"""
    why = []
    grip = stroke_mm - gap_mm
    free = gap_mm - case_grip_mm
    if free <= 0:
        why.append('over %.2g mm of its way the ring is held by case and carrier at once: the tool would jam' % -free)
    if grip <= 0:
        why.append('the stroke ends before the carrier is met')
    if min(face_mm, case_grip_mm) <= 0:
        why.append('a face and a grip are longer than nothing')
    back, front = -over_mm, face_mm + stroke_mm                                                       # forward: its back edge just behind the planets; its front so far out that it still covers them when it is back
    teeth = (-over_mm - stroke_mm, -over_mm - gap_mm)
    return dict(ok=not why, why=why, ring_long_mm=front - back, ring_forward_mm=(back, front), ring_back_mm=(back - stroke_mm, front - stroke_mm), carrier_teeth_mm=teeth, carrier_grip_mm=grip, free_mm=free, stage_long_mm=front - teeth[0])


def dogs(case_torque_nm, radius_mm, count, wide_mm, high_mm, grip_mm, bearing_share=0.5):
    """bearing_share: how many of them really bear (ASSUMED half, for none is cut exactly)"""
    each = case_torque_nm * 1000.0 / radius_mm / (count * bearing_share)
    return dict(force_each_n=each, pressed_mpa=each / (grip_mm * high_mm), sheared_mpa=each / (wide_mm * grip_mm))


def dog_ring(case_torque_nm, ring_od_mm, dog_high_mm, wall_mm, grip_mm, pins, pin_mm, long_mm, air_mm=0.3):
    """-> sizes of the ring and what its pins press on the case. long_mm: of ring and pins; only grip_mm of it takes the dogs"""
    bore = ring_od_mm + 2 * air_mm
    slots = bore + 2 * dog_high_mm
    od = slots + 2 * wall_mm
    each = case_torque_nm * 1000.0 / (od / 2.0) / pins
    return dict(bore_mm=bore, slots_mm=slots, od_mm=od, long_mm=long_mm, grip_mm=grip_mm, pins=pins, pin_mm=pin_mm, pin_circle_mm=od, force_a_pin_n=each, pressed_on_case_mpa=each / (pin_mm / 2.0 * long_mm), pin_sheared_mpa=each / (pin_mm * long_mm))
