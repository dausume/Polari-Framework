import unittest
from slot_adapter import timeline

class CanonicalPresentation(unittest.TestCase):
    def test_every_frame_uses_helper_and_exact_endpoint_range(self):
        calls=[]
        class Helper:
            def sample_motion(self,c,z,verified_evidence):calls.append((z,verified_evidence));return {'z':z}
        c={'recipe':{'operations':[{'id':'review','kind':'inspect'},{'id':'load','kind':'insert'}]},'animation_plan':{'bounded_translation':{'start_source_z_mm':12.,'end_source_z_mm':-5.}}}
        frames=timeline(c,Helper(),['checked'])
        self.assertEqual(len(calls),144);self.assertEqual([f['frame'] for f in frames],list(range(1,145)))
        self.assertTrue(all(f['source_z_mm']==12 for f in frames[:25]));self.assertEqual(frames[-1]['source_z_mm'],-5)
        self.assertEqual({f['operation_id'] for f in frames[:24]},{'review'});self.assertEqual({f['operation_id'] for f in frames[24:]},{'load'})
        self.assertTrue(all(z>=-5 and z<=12 and evidence==['checked'] for z,evidence in calls))
        c['recipe']['operations'].reverse()
        with self.assertRaises(ValueError):timeline(c,Helper(),['checked'])
if __name__=='__main__':unittest.main()
