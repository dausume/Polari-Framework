import copy,unittest
from stage_contracts import validate_prepared_binding,validate_stage

class StagingContracts(unittest.TestCase):
    def fixture(self):
        return (dict(path='D/mesh.ply',units='mm',coordinates='source-definition-local',precision='float64'),
            dict(manual_designation='D',product_definition=42,occurrence_key='one'),
            dict(manual_preparation_designation='D',source_product_definition=42,source_occurrence_key='one',placement_policy='world-space mesh + identity instance; source pose metadata only'))
    def test_reject_wrong_units_frame_and_substitution(self):
        asset,binding,occurrence=self.fixture();validate_prepared_binding(asset,binding,occurrence,'D')
        for field,value in [('units','m'),('coordinates','world'),('path','D/REJECTED-export.stl'),('precision','float32')]:
            bad=dict(asset,**{field:value})
            with self.assertRaises(ValueError):validate_prepared_binding(bad,binding,occurrence,'D')
        for field,value in [('manual_preparation_designation','H'),('source_product_definition',43),('source_occurrence_key','two'),('placement_policy','apply twice')]:
            bad=dict(occurrence,**{field:value})
            with self.assertRaises(ValueError):validate_prepared_binding(asset,binding,bad,'D')
    def test_ambiguity_never_becomes_installed_membership(self):
        stage=dict(visible_source_instances=[],ambiguous_membership=[dict(candidate_instances=['one','two'],resolved_instances=[])],trajectory=None,collision_verified=False)
        validate_stage(stage,{'one','two'})
        for change in [dict(visible_source_instances=['one']),dict(trajectory='slide'),dict(collision_verified=True)]:
            with self.assertRaises(ValueError):validate_stage(dict(stage,**change),{'one','two'})
        bad=copy.deepcopy(stage);bad['ambiguous_membership'][0]['resolved_instances']=['one']
        with self.assertRaises(ValueError):validate_stage(bad,{'one','two'})
if __name__=='__main__':unittest.main()
