import copy,math,unittest
from nut_contracts import validate_nut_bundle,nut_mesh
from mech.custom.threads.metric_basic import thread_spec

class NutContracts(unittest.TestCase):
    def bundle(self,hand='RH'):
        thread=thread_spec('M3',pitch_mm=.5,length_mm=1.8,gender='internal',handedness=hand,units='mm')
        return dict(shape_units='cm',mm_per_shape_unit=10,spec=thread,nut_spec=dict(units='mm',phase_units='rad',thread=copy.deepcopy(thread),profile='square',sides=4,af_mm=5.5,height_mm=1.8,phase_rad=0.),field_ref='nut--field',offset_ref='nut',rows={'MatrixEquationDefinition':[{'name':'nut--field'}]})
    def test_final_field_units_and_physical_hand_refusals(self):
        b=self.bundle();validate_nut_bundle(b,physical_asset=True)
        for change in [dict(field_ref='blank--field'),dict(shape_units='mm'),dict(mm_per_shape_unit=1)]:
            with self.assertRaises(ValueError):validate_nut_bundle(dict(b,**change))
        with self.assertRaises(ValueError):validate_nut_bundle(self.bundle('LH'),physical_asset=True)
        for change in [dict(sides=6),dict(phase_units='deg'),dict(af_mm=float('nan'))]:
            bad=copy.deepcopy(b);bad['nut_spec'].update(change)
            with self.assertRaises(ValueError):validate_nut_bundle(bad)
    def test_polygon_phase_preserves_thread_phase(self):
        b=self.bundle();v,f=nut_mesh(b,segments=24,levels=8)
        rotated=copy.deepcopy(b);rotated['nut_spec']['phase_rad']=math.pi/4;w,g=nut_mesh(rotated,segments=24,levels=8)
        self.assertEqual(f,g);self.assertEqual(v[:216],w[:216]);self.assertNotEqual(v[216:],w[216:])
        self.assertAlmostEqual(max(p[2] for p in v),.0018)
        self.assertEqual(len(v),432)
if __name__=='__main__':unittest.main()
