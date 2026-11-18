import copy
import json
from pathlib import Path
import tempfile
import unittest
from contracts import beam_assets, bounds_check, fastener_plan, verified, sha, geometry_digest, validate_playback_plan,check_spin,validate_fixture

REPO=Path(__file__).resolve().parents[4]


class Contracts(unittest.TestCase):
    def test_fixture_transform_membership_and_hash(self):
        base={'schema':'polari.ideal-corner-fixture.v1','rows':{
            'MechAssembly':[{'name':'assembly'}],
            'MechPartInstance':[{'name':n,'assembly_ref':'assembly','variant_ref':'beam',
                'placement_json':json.dumps({'origin':[0,0,0],'rotation':[1,0,0,0]})} for n in ('A','B')]}}
        assets=[{'row_ref':'MechPartVariant:beam'}]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fixture.json';path.write_text(json.dumps(base));digest=sha(path)
            validate_fixture(base,digest,path,assets)
            for change in ('nonfinite','short-origin','nonunit','wrong-assembly','wrong-variant'):
                bad=copy.deepcopy(base);r=bad['rows']['MechPartInstance'][0];p=json.loads(r['placement_json'])
                if change=='nonfinite':p['origin'][0]=float('nan')
                if change=='short-origin':p['origin']=[0,0]
                if change=='nonunit':p['rotation']=[2,0,0,0]
                if change=='wrong-assembly':r['assembly_ref']='other'
                if change=='wrong-variant':r['variant_ref']='other'
                r['placement_json']=json.dumps(p);path.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):validate_fixture(bad,sha(path),path,assets)
            with self.assertRaisesRegex(ValueError,'hash'):validate_fixture(base,digest,path,assets)

    def test_empty_truncated_and_reordered_playback_rejected(self):
        p=fastener_plan(REPO)
        for states in ([],p['states'][:-1],list(reversed(p['states']))):
            changed=copy.deepcopy(p);changed['states']=states
            with self.assertRaises(ValueError):validate_playback_plan(changed,p)

    def test_detached_driver_spin_rejected(self):
        with self.assertRaisesRegex(ValueError,'rotation is detached'):check_spin(-2,0,-2)

    def test_same_bounds_interior_mutation_changes_geometry_digest(self):
        verts=[(0,0,0),(1,1,1),(.5,.5,.5)];faces=[(0,1,2)]
        digest=geometry_digest(verts,faces);verts[2]=(.6,.5,.5)
        self.assertNotEqual(digest,geometry_digest(verts,faces))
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
