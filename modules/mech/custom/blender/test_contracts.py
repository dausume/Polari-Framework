import copy
import json
from pathlib import Path
import tempfile
import unittest
from contracts import beam_assets, bounds_check, fastener_plan, verified, sha

REPO=Path(__file__).resolve().parents[4]


class Contracts(unittest.TestCase):
    def test_thread_travel_and_phase(self):
        p=fastener_plan(REPO)
        self.assertAlmostEqual(p['turns'],4.8)
        for s in p['states']:
            import math
            self.assertAlmostEqual(s['advance_mm'],-s['angle_rad']*p['lead_mm']/(2*math.pi))
        self.assertAlmostEqual(p['states'][-1]['head_z_mm'],12)

    def test_bad_thread_pair(self):
        with self.assertRaisesRegex(ValueError,'Thread feature mismatch'):
            fastener_plan(REPO,nut_ref='iso4032-M4')

    def test_wrong_driver_and_wrench(self):
        for kw in ({'driver_af_mm':2.5},{'spanner_af_mm':6}):
            with self.assertRaisesRegex(ValueError,'size does not match'):
                fastener_plan(REPO,**kw)

    def test_missing_variant_not_invented(self):
        with self.assertRaisesRegex(ValueError,'Missing/ambiguous'):
            fastener_plan(REPO,screw_ref='iso7380-1-M3x35')

    def test_short_screw_and_excess_travel(self):
        for stack in (12,14,1):
            with self.assertRaisesRegex(ValueError,'length/stack'):
                fastener_plan(REPO,stack_mm=stack)

    def test_nonfinite_and_unsupported_hand(self):
        for kw in ({'stack_mm':float('nan')},{'driver_af_mm':float('inf')},{'handedness':'left'},{'starts':2}):
            with self.assertRaises(ValueError):fastener_plan(REPO,**kw)

    def test_scaling_and_nan_refused(self):
        expected=[-7.5,-7.5,0,7.5,7.5,80]
        for bounds in ([x*.001 for x in expected],[x*1000 for x in expected],[float('nan')]*6):
            with self.assertRaises(ValueError):bounds_check(bounds,expected)
        self.assertEqual(bounds_check(expected,expected),0)

    def test_hash_and_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a';p.write_text('source');digest=sha(p)
            self.assertEqual(verified(d,'a',digest),p)
            p.write_text('changed')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):verified(d,'a',digest)
            with self.assertRaises(ValueError):verified(d,'../a',digest)


if __name__=='__main__':unittest.main()
