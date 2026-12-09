"""Consumer contract checks for finite, in-range linear force lookup."""
import copy
import unittest
from mech.custom.motion_engine import _table_force_fn

class ForceTableTests(unittest.TestCase):
    def setUp(self):
        self.model=dict(coord='linear', limits=[0,10],force_table=dict(q=[0,10],value=[2,4],per='none'))
    def test_interpolation(self):
        self.assertEqual(_table_force_fn(self.model,.001)(.005,0),3)
    def test_outside_refused(self):
        with self.assertRaises(ValueError): _table_force_fn(self.model,.001)(.011,0)
    def test_nonfinite_refused(self):
        for key in ['q','value']:
            d=copy.deepcopy(self.model);d['force_table'][key][1]=float('nan')
            with self.assertRaises(ValueError): _table_force_fn(d,.001)
    def test_bad_limits(self):
        for lim in [[0,float('nan')],[10,0]]:
            d=copy.deepcopy(self.model);d['limits']=lim
            with self.assertRaises(ValueError): _table_force_fn(d,.001)
    def test_rotary_refused(self):
        self.model['coord']='rotary'
        with self.assertRaises(ValueError): _table_force_fn(self.model,1)
    def test_absent_table_unchanged(self):
        self.assertIsNone(_table_force_fn({},.001))

if __name__=='__main__':unittest.main()
