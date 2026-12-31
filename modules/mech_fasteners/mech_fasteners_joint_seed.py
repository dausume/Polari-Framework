"""
@module mech_fasteners.mech_fasteners_joint_seed

The screwed joints of the printed shelves as cases, and the kinds of thread tried on them (arc mfn, mfn-5; Dustin 2026-12-30: "simulate
the capabilities of each of the materials and the different kinds of threads and bolts and nuts we need for each case").
"""
import json

PROV = 'mfn-5'
ISLE = 'isle (the shelves\' layout), 2026-12-30: one drawer of the column full of solid steel and left fully out, tightening not counted'


def _kind(name, display, x, suits, notes=''):
    return dict(name='mtk-' + name, display_name=display, pitch_of_coarse=x, suits=suits, source='own choice of pitch on the ISO 60 degree profile'
                if x != 1 else 'ISO coarse pitch', is_prior=x != 1, provenance_id=PROV, notes=notes)


SEED_THREAD_KINDS = [_kind('coarse', 'Coarse', 1.0, 'metal; any bought nut or tap fits'),
                     _kind('coarser', 'One and a half times coarse', 1.5, 'printed plastic and wood', 'KNOB: no bought nut or tap fits.'),
                     _kind('coarsest', 'Twice coarse', 2.0, 'soft or badly layered threads', 'KNOB: no bought nut or tap fits.')]


def _case(name, display, unit, count, at, load, years, head_up, missing=(), source=ISLE, notes='', prior=False):
    return dict(name='mjc-' + name, display_name=display, unit_ref=unit, count=count, at_mm_json=json.dumps(at), load_n=load, load_angle_deg=0.0,
                lever_mm=0.0, years=years, axis_from_vertical_deg=0.0, head_up=head_up, nut_can_turn='no', stack_json=json.dumps([
                    dict(part='sole or top under the head', thickness_mm=5.4, grain='mgr-pla-printed'),
                    dict(part='side, up to the nut', thickness_mm=4.0, grain='mgr-pla-printed')]),
                room_json=json.dumps(dict(head_hole_d=12.6, head_sunk=6.6, hole_d=6.6, nut_slot=[10.3, 7.8], edge_out=8.85, edge_in=5.15)),
                not_stated_json=json.dumps(list(missing)), source=source, is_prior=prior, provenance_id=PROV, notes=notes)


_SIDE = 'sideways load on the screws: nothing locates the sides on the soles yet'
_LIFT = ('own reading of isle\'s masses (2.3 kg empty and 7.8 kg in four full drawers): the whole unit lifted by its top, two of the four screws '
         'carrying it, and as much again for a jerk (KNOB): 10.1 kg x 9.81 / 2 x 2')
SEED_CASES = [
    _case('shelf-2x2-sole-front', 'Two by two shelf: front sole to sides', 'printed panel shelf 2 x 2', 6, [12, 40, 68], 6.5, 10.0, 'no', [_SIDE],
          notes='foot 40 since 2026-12-30: 6.5 N at the worst place (isle); places counted from the shelf\'s front face, the foot reaches out 40 before it.'),
    _case('shelf-2x2-sole-rear', 'Two by two shelf: rear sole to sides', 'printed panel shelf 2 x 2', 2, [97], 0.5, 10.0, 'no', [_SIDE]),
    _case('shelf-2x2-top', 'Two by two shelf: top to sides, lifted by the top', 'printed panel shelf 2 x 2', 4, [20, 85], 99.1, 0.0, 'yes',
          ['isle worked out no load', _SIDE], source=_LIFT, prior=True),
    _case('shelf-framed-sole-front', 'Framed six-drawer shelf: front sole to sides', 'framed six-drawer shelf', 6, [12, 50, 76], 3.7, 10.0, 'no', [_SIDE],
          notes='0.6, 2.4 and 3.7 N.')]

_TS = 'isle (T-slot frame), 2026-12-30: one drawer of a column full of solid steel and left fully out, on one side only; two out for years is not allowed'


def _tslot(name, display, count, at, load, years, stack, room, missing, notes, turn='no', head_up='no', stand=0.0, prior=False):
    return dict(name='mjc-tslot-' + name, display_name='T-slot shelf two by two: ' + display, unit_ref='printed T-slot shelf 2 x 2', count=count, at_mm_json=json.dumps(at), load_n=load, load_angle_deg=0.0, lever_mm=0.0, years=years,
                axis_from_vertical_deg=stand, head_up=head_up, nut_can_turn=turn, stack_json=json.dumps(stack), room_json=json.dumps(room), not_stated_json=json.dumps(missing), source=_TS, is_prior=prior, provenance_id='mfn-7', notes=notes)


_PLA = 'mgr-pla-printed'
SEED_CASES += [
    _tslot('stud', 'stud right through a rear post', 6, [15, 100], 24.0, 10.0, [dict(part='sole or top under the nut', thickness_mm=4.0, grain=_PLA), dict(part='post, only pressed', thickness_mm=114.0, grain=_PLA)],
           dict(hole_d=8.6), [], 'M8, a nut at either end; nuts at least 8 high (6.5 carries 21 N).', turn='yes'),
    _tslot('foot', 'front sole into the foot bars', 12, [49, 72], 8.0, 10.0, [dict(part='sole', thickness_mm=5.4, grain=_PLA)], dict(head_hole_d=12.6, head_sunk=6.6, hole_d=6.6, nut_slot=[10.3, 7.8]), [],
           'Takes the foot\'s push off the front stud. 49, not 50: two sockets of a jig need 22.9 between them.'),
    _tslot('rail', 'rail to post, by a bar nut', 16, [15, 100], 1.8, 10.0, [dict(part='rail above its groove', thickness_mm=7.4, grain=_PLA)], dict(head_hole_d=12.6, head_sunk=6.6, hole_d=6.6),
           ['nothing measured: 1.8 N is a unit 5 degrees out of level, by geometry; for a moment 70 N on one screw, isle\'s guess for a hand that pulls askew (149 held)'], 'Only places the rail; the weight stands on rail and foot bar. One bar 70 long for the two screws 49 apart.', stand=90.0)]

def _slot(name, display, system, lead, **k):
    return dict(name='mslot-' + name, display_name=display, system_ref=system, lead_in_deg=lead, lies='standing', is_prior=True, provenance_id='mfn-7', source='extrusion_lattice.SYSTEMS %s, where its sources stand' % system,
                notes='The core and the rest of the section are our own design.', **k)


_P30 = dict(size_mm=30.0, opening_mm=8.0, lip_mm=2.0, depth_mm=9.0, undercut_mm=16.5, bore_mm=6.8, core_d_mm=10.0)
SEED_SLOTS = [_slot('p30-s8', 'T-slot post 30 x 30, slot 8', 'p30-s8', 0.0, **_P30), _slot('p30-s8-v', 'V-slot post 30 x 30, slot 8', 'p30-s8', 45.0, **_P30),
              dict(name='mslot-strut-41', display_name='Printed strut 41 x 41, lips 5', system_ref='', size_mm=41.0, opening_mm=22.0, lip_mm=5.0, depth_mm=36.0, undercut_mm=31.0, lead_in_deg=0.0, bore_mm=None, core_d_mm=None,
                   lies='standing', source='isle\'s starting figures, 2026-12-30: 41 x 41, wall 5; opening 22: own choice', is_prior=True, provenance_id='mfn-7', notes='Plain lips, not turned in as on a steel strut.')]

SEEDS = {'MechSlotProfile': SEED_SLOTS, 'MechThreadKind': SEED_THREAD_KINDS, 'MechJointCase': SEED_CASES}
ANALYSES = [('mech-joint-fasteners', 'joint_choice:joint_fasteners', {
    'case': 'MechJointCase (or give load_n, load_angle_deg, years)', 'load_n': 'on one screw (blank = the case\'s)', 'load_angle_deg': '0 along the '
    'screw, 90 sideways', 'years': '0 = minutes', 'screws': 'JSON list of MechMaterialGrain (blank = all)', 'nuts': 'JSON list of '
    'MechMaterialGrain (blank = the screw\'s own)', 'threads': 'JSON list of MechThreadKind (blank = all)', 'sizes': 'JSON list (blank = 6 to 16)',
    'detail': 'yes: every size and thread tried', 'rule': 'MechPrintedScrewRule (margins, room)'},
    'For one joint: which size, thread and height of nut each material needs, what gives way first, and what is not known. Screw core, both '
    'threads and the seat under the head, each against its material\'s strength in that direction.'),
    ('mech-stud', 'stud_pin:stud', {'d_mm': 'thread size', 'length_mm': 'whole length', 'thread_low_mm': 'threaded from one end (blank = twice the size, at most half)', 'thread_high_mm': 'and from the '
     'other', 'pitch_mm': 'blank = coarse', 'bed_flat': 'yes | no (blank = the rule, for printed ones)', 'grain': 'MechMaterialGrain (blank = printed PLA)', 'load_n': 'load it must carry (optional)',
     'load_angle_deg': '0 along it, 90 sideways', 'years': 'how long', 'file': 'yes: the solid', 'form': 'glb | stl', 'detail': 'of the generator', 'rule': 'MechPrintedScrewRule'},
     'A stud, threaded from both ends, for two nuts and no head: drawn, weighed and, for a load, judged in any material held.'),
    ('mech-pin', 'stud_pin:pin', {'d_mm': 'the hole it goes in', 'length_mm': 'its length under the head', 'head_d_mm': 'a head to stop it (blank = none)', 'head_h_mm': 'its height', 'fit_gap_mm': 'thinner than '
     'its hole by (blank = the rule)', 'bed_flat': 'yes | no', 'grain': 'MechMaterialGrain (blank = printed PLA)', 'load_n': 'sideways load (optional)', 'years': 'how long', 'file': 'yes: the solid',
     'form': 'glb | stl', 'detail': 'of the generator', 'rule': 'MechPrintedScrewRule'}, 'A plain pin with pointed ends that takes the sideways load off the screws: drawn, weighed and judged in any material held.'),
    ('mech-slot-joint', 'slot_joint:slot_joint', {'profile': 'MechSlotProfile', 'at': 'slot (default): a bar nut in the slot | end: a screw into the post\'s bore | through: a stud right through it, a nut at either end', 'size_mm': 'screw size', 'screws': 'screws in one bar nut (2)',
     'pitch_mm': 'between them', 'engaged_mm': 'end: how deep the screw goes in', 'post': 'MechMaterialGrain of the post', 'nut': 'of the nut (blank = printed PLA)', 'screw': 'of the screw (blank = the nut\'s)', 'load_n': 'pull on one '
     'screw (optional)', 'years': 'how long', 'rule': 'MechPrintedScrewRule'}, 'What a screw holds in a slotted post: the lips, the nut, its thread, the screw; or the thread cut in the post\'s end. With the nut as a solid.'),
    ('mech-nut-block', 'slot_joint:nut_block', {'size_mm': 'screw size', 'nut_flats_mm': 'of the nut (blank = the printed one\'s)', 'nut_high_mm': 'of the nut', 'floor_mm': 'under the nut', 'wide_mm': 'of the block', 'long_mm': 'of the block',
     'nut_grain': 'MechMaterialGrain of the block (blank = printed PLA)', 'load_n': 'pull (optional)', 'years': 'how long', 'rule': 'MechPrintedScrewRule'}, 'A block that holds a nut behind a thin wall, such as a slotted angle\'s leg: '
     'drawn, and what it holds.'),
    ('mech-holder', 'holder_solid:holder', {'holder': 'MechBitHolder', 'shank': 'MechBitShank it is drawn for (blank = the first that goes in)'}, 'The device that holds a bit, drawn as solids for the CAD worker after its row: '
     'sockets, ball lock, collet with its nut and seat, set-screw holder, keyed hub.')]
