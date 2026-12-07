import copy,unittest
from stage_membership import apply_resolutions

class ReviewedMembership(unittest.TestCase):
    def plan(self):
        return dict(final_source_instances=['Eupper','Elower','H'],stages=[dict(id=s,visible_source_instances=[],ambiguous_membership=[],trajectory=None,collision_verified=False,external_prerequisites=[]) for s in ['y-rails','temporary-square']])
    def review(self):
        return dict(resolutions=[dict(stage_ids=['y-rails'],membership_status='resolved final-source occurrence membership',resolved_instances=['Eupper'],excluded_instances=['Elower']),dict(stage_ids=['temporary-square'],membership_status='resolved two-member set; temporary rigid poses unresolved',resolved_instances=['H'],temporary_pose=None,trajectory=None,may_use_final_source_pose_as_temporary_placement=False)])
    def test_identity_resolution_does_not_invent_temporary_placement(self):
        p=self.plan();before=copy.deepcopy(p);result=apply_resolutions(p,self.review())
        self.assertEqual(p,before);self.assertEqual(result['stages'][0]['visible_source_instances'],['Eupper'])
        self.assertEqual(result['stages'][1]['visible_source_instances'],['Eupper'])
        self.assertEqual(result['stages'][1]['unresolved_poses'][0]['instance_ref'],'H')
    def test_wrong_identity_and_temporary_pose_rejected(self):
        r=self.review();r['resolutions'][0]['resolved_instances']=['invented']
        with self.assertRaises(ValueError):apply_resolutions(self.plan(),r)
        r=self.review();r['resolutions'][1]['may_use_final_source_pose_as_temporary_placement']=True
        with self.assertRaises(ValueError):apply_resolutions(self.plan(),r)
if __name__=='__main__':unittest.main()
