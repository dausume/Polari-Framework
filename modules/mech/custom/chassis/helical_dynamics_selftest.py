import math
import unittest
from .helical_dynamics import simulate, mass_properties


def case(**changes):
    s=dict(units='SI',handedness='RH',mass_kg=2.,axis_inertia_kg_m2=.3,
           lead_m_per_turn=.04,torque_nm=.5,axial_force_n=3.,duration_s=1.,dt_s=.01)
    s.update(changes);return s


class HelicalTests(unittest.TestCase):
    def test_analytic_constant_and_energy(self):
        r=simulate(case());h=.04/(2*math.pi);j=.3+2*h*h;net=.5+3*h
        f=r['states'][-1]
        self.assertAlmostEqual(f['q_rad'],.5*net/j,places=12)
        self.assertAlmostEqual(f['omega_rad_s'],net/j,places=12)
        self.assertAlmostEqual(f['x_m'],h*f['q_rad'],places=14)
        self.assertAlmostEqual(f['kinetic_energy_j'],.5*j*f['omega_rad_s']**2,places=13)
        self.assertAlmostEqual(f['work_energy_residual_j'],0,places=12)
        self.assertAlmostEqual(.5*f['q_rad'],(.5/h)*f['x_m'],places=13)

    def test_handedness_force_and_negative_torque(self):
        rh=simulate(case(axial_force_n=0));lh=simulate(case(handedness='LH',axial_force_n=0))
        self.assertEqual(rh['states'][-1]['q_rad'],lh['states'][-1]['q_rad'])
        self.assertEqual(rh['states'][-1]['x_m'],-lh['states'][-1]['x_m'])
        self.assertLess(simulate(case(torque_nm=-.5,axial_force_n=0))['states'][-1]['q_rad'],0)
        # Positive axial force advances +x for either hand, with opposite rotations.
        for hand in ('RH','LH'):
            self.assertGreater(simulate(case(handedness=hand,torque_nm=0))['states'][-1]['x_m'],0)

    def test_zero_drive_balanced_work(self):
        h=.04/(2*math.pi)
        r=simulate(case(torque_nm=-3*h))
        self.assertEqual(r['states'][-1]['q_rad'],0)

    def test_affine_torque_convergence(self):
        errors=[];energy=[]
        for dt in (.04,.02,.01):
            r=simulate(case(dt_s=dt,torque_rate_nm_per_s=.7));f=r['states'][-1];h=r['signed_lead_m_per_rad'];j=r['effective_inertia_kg_m2']
            q_exact=(.5+3*h)/(2*j)+.7/(6*j)
            errors.append(abs(f['q_rad']-q_exact));energy.append(abs(f['work_energy_residual_j']))
        for seq in (errors,energy):
            self.assertGreater(seq[0],seq[1]);self.assertGreater(seq[1],seq[2]);self.assertGreater(seq[0]/seq[1],1.8)

    def test_refuses_bad_parameters_units_and_reversal(self):
        for key in ('mass_kg','axis_inertia_kg_m2','lead_m_per_turn','duration_s','dt_s'):
            for value in (0,-1,float('nan'),float('inf'),True):
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):simulate(case(**{key:value}))
        for changes in ({'units':'mm'},{'units':None},{'handedness':'left'},
                        {'dt_s':.03},{'torque_rate_nm_per_s':-2}, {'torque_nm':True}, {'q0':1}, {'torque_nm':1e-30,'axial_force_n':0}):
            with self.assertRaises(ValueError):simulate(case(**changes))

    def test_geometry_units_density_and_axis_inertia_conversion(self):
        g={'units':{'volume':'mm3','axis_geometric_inertia':'mm5'},'volume_mm3':1000.,'axis_geometric_inertia_mm5':2000.}
        p=mass_properties(g,density_kg_m3=1000.)
        self.assertAlmostEqual(p['mass_kg'],.001)
        self.assertAlmostEqual(p['axis_inertia_kg_m2'],2e-9)
        self.assertIsNone(p['material_assignment'])
        for density in (0,-1,True,float('inf')):
            with self.assertRaises(ValueError):mass_properties(g,density_kg_m3=density)
        with self.assertRaises(ValueError):mass_properties(dict(g,units='SI'),density_kg_m3=1000)


if __name__=='__main__':unittest.main()
