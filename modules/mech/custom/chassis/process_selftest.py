"""Behavioral checks for assembly ordering and bounded screw playback."""
import copy
import math
import unittest
from .process import SCHEMA, replay, screw_motion


def specimen():
    # Deliberately synthetic fixture, not an extracted Voron installation.
    evidence = [{'basis': 'test fixture', 'source': 'process_selftest.py'}]
    def op(name, kind, requires, pre, effects):
        return dict(id=name, kind=kind, requires=requires, part_refs=['beam', 'nut'],
                    preconditions=pre, effects=effects, evidence=evidence)
    return dict(schema=SCHEMA, assembly_ref='test-only', part_refs=['beam', 'nut'],
                initial_facts={'slot_open': True, 'nut_loaded': False}, operations=[
                    op('load', 'insert', [], {'slot_open': True}, {'nut_loaded': True}),
                    op('close', 'close', ['load'], {'nut_loaded': True}, {'slot_open': False}),
                    op('inspect', 'inspect', ['close'], {'slot_open': False}, {'audit_done': True})])


def pair():
    from mech.custom.threads.metric_basic import thread_spec
    def spec(gender):
        return thread_spec('M3', units='mm', pitch_mm=.5, length_mm=4,
                           handedness='RH', gender=gender)
    return dict(external=spec('external'), internal=spec('internal'),
                travel_interval_mm=[0, 4], axis_frame_ref='test-axis', zero_pose_ref='test-zero')


class ProcessTests(unittest.TestCase):
    def test_replay_and_no_input_mutation(self):
        recipe = specimen(); before = copy.deepcopy(recipe)
        result = replay(recipe)
        self.assertTrue(result['final_facts']['audit_done'])
        self.assertFalse(result['states'][0]['physical_completion_verified'])
        self.assertTrue(result['states'][0]['facts']['slot_open'])
        self.assertEqual(recipe, before)

    def test_missing_preload_and_closed_slot(self):
        with self.assertRaisesRegex(ValueError, 'prerequisite'):
            replay(specimen(), ['close'])
        r = specimen(); r['initial_facts']['slot_open'] = False
        with self.assertRaisesRegex(ValueError, 'slot_open'):
            replay(r)
        r = specimen(); r['operations'][0]['effects'] = {}
        with self.assertRaisesRegex(ValueError, 'nut_loaded'):
            replay(r)

    def test_evidence_gate(self):
        r = specimen(); r['operations'][1]['required_evidence'] = ['clearance-sha256:fixture']
        with self.assertRaisesRegex(ValueError, 'physical evidence'):
            replay(r)
        self.assertEqual(len(replay(r, verified_evidence=['clearance-sha256:fixture'])['states']), 3)

    def test_optional_tool_use_preserves_gates_and_validates_selection(self):
        r = specimen()
        r['tool_refs'] = ['calipers']
        op = r['operations'][0]
        op['required_evidence'] = ['measured-width']
        op['tool_use'] = dict(method='tool', tool_refs=['calipers'], approach='Across the open slot.',
                              workholding='Beam flat.', acceptance='Record slot width.')
        with self.assertRaisesRegex(ValueError, 'physical evidence'):
            replay(r)
        self.assertEqual(len(replay(r, verified_evidence=['measured-width'])['states']), 3)
        for field, value in [('tool_refs', ['unknown']), ('method', 'hand'), ('approach', ' ')]:
            bad = copy.deepcopy(r)
            bad['operations'][0]['tool_use'][field] = value
            with self.assertRaises(ValueError):
                replay(bad, verified_evidence=['measured-width'])
        r['tool_refs'] = 'calipers'
        with self.assertRaisesRegex(ValueError, 'tool catalog'):
            replay(r)

    def test_screw_motion(self):
        self.assertAlmostEqual(screw_motion(pair(), 4 * math.pi)['travel_mm'], 1)
        p = pair(); p['external']['handedness'] = p['internal']['handedness'] = 'LH'
        self.assertAlmostEqual(screw_motion(p, -4 * math.pi)['travel_mm'], 1)
        for angle in (float('nan'), float('inf'), -1, 20 * math.pi):
            with self.assertRaises(ValueError):
                screw_motion(pair(), angle)
        for key, value in [('pitch_mm', .4), ('diameter_mm', 2), ('handedness', 'LH'), ('units', 'm'),
                           ('gender', 'external'), ('starts', 2), ('profile', 'rectangular')]:
            p = pair(); p['internal'][key] = value
            with self.assertRaises(ValueError):
                screw_motion(p, 0)

    def test_invalid_graph_and_identity(self):
        r = specimen(); r['operations'][0]['requires'] = ['inspect']
        with self.assertRaisesRegex(ValueError, 'prerequisite'):
            replay(r)
        r = specimen(); r['operations'][0]['part_refs'].append('missing')
        with self.assertRaisesRegex(ValueError, 'part reference'):
            replay(r)
        with self.assertRaisesRegex(ValueError, 'already completed'):
            replay(specimen(), ['load', 'load'])


if __name__ == '__main__':
    unittest.main()
