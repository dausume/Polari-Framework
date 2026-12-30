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
    _case('shelf-2x2-sole-front', 'Two by two shelf: front sole to sides', 'printed panel shelf 2 x 2', 6, [12, 50, 78], 4.1, 10.0, 'no', [_SIDE],
          notes='0.6, 2.6 and 4.1 N at the three places; the worst is held here.'),
    _case('shelf-2x2-sole-rear', 'Two by two shelf: rear sole to sides', 'printed panel shelf 2 x 2', 2, [97], 0.5, 10.0, 'no', [_SIDE]),
    _case('shelf-2x2-top', 'Two by two shelf: top to sides, lifted by the top', 'printed panel shelf 2 x 2', 4, [20, 85], 99.1, 0.0, 'yes',
          ['isle worked out no load', _SIDE], source=_LIFT, prior=True),
    _case('shelf-old-sole-front', 'Old drawer box: front sole to sides', 'printed drawer box', 6, [12, 50, 78], 3.7, 10.0, 'no', [_SIDE],
          notes='0.6, 2.4 and 3.7 N.')]

SEEDS = {'MechThreadKind': SEED_THREAD_KINDS, 'MechJointCase': SEED_CASES}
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
    ('mech-holder', 'holder_solid:holder', {'holder': 'MechBitHolder', 'shank': 'MechBitShank it is drawn for (blank = the first that goes in)'}, 'The device that holds a bit, drawn as solids for the CAD worker after its row: '
     'sockets, ball lock, collet with its nut and seat, set-screw holder, keyed hub.')]
