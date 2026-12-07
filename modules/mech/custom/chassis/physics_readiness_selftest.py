import copy
import json
import os
from pathlib import Path
import unittest
from .physics_readiness import assess


class ReadinessTests(unittest.TestCase):
    def test_actual_source_refusal_not_empty_conflict_success(self):
        bundle=json.loads(Path(os.environ['CHASSIS_SOURCE_ROWS']).read_text())
        before=copy.deepcopy(bundle)
        result=assess(bundle)
        self.assertFalse(result['dof_result']['ok'])
        self.assertIn('no ground_instance',result['dof_result']['refusal'])
        self.assertEqual(result['existing_fit_conflicts'],[])
        self.assertFalse(result['physics_ready'])
        self.assertFalse(result['empty_conflicts_mean_ready'])
        counts={x['kind']:x.get('count') for x in result['blockers']}
        self.assertEqual(counts['collision-representation-unapproved'],123)
        self.assertEqual(counts['material-unassigned'],123)
        self.assertEqual(counts['mass-unknown'],50)
        self.assertEqual(bundle,before)

    def test_falsely_approved_collision_refused(self):
        bundle=json.loads(Path(os.environ['CHASSIS_SOURCE_ROWS']).read_text())
        bundle['geometry_bindings'][0]['collision_approved']=True
        with self.assertRaises(ValueError):assess(bundle)


if __name__=='__main__':unittest.main()
