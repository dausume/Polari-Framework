import copy, unittest
from mech.custom.rendering_materials import validate_rendering_links, physics_material_input

class RenderingLinksTests(unittest.TestCase):
    def setUp(self):
        self.catalog={'polymer':{'properties':{k:{'value':v,'provenance':'vendor','unit':u} for k,v,u in [('density_kg_m3',1050,'kg/m3'),('youngs_modulus_gpa',2,'GPa'),('poisson_ratio',.35,'')]}}}
        self.assignment={'material_option_ref':'polymer','status':'confirmed'}
        self.config={'materials':{'orange':{'material_option_ref':'polymer','formulation_ref':None,'color_origin':'bulk-formulation','base_color_srgb':[1,.2,0,1]}},'assignments':{'part':{'appearance_ref':'orange'}},'physical_assignments':{'part':dict(self.assignment,formulation_ref=None)}}
    def test_color_does_not_modify_mechanics(self):
        before=copy.deepcopy(self.catalog)
        self.config['materials']['orange']['base_color_srgb']=[0,0,1,1]
        self.assertTrue(validate_rendering_links(self.config,self.catalog))
        self.assertEqual(physics_material_input(self.assignment,self.catalog)['properties'],before['polymer']['properties'])
        self.assertEqual(self.catalog,before)
    def test_unknown_material_rejected(self):
        self.config['materials']['orange']['material_option_ref']='invented'
        with self.assertRaises(ValueError):validate_rendering_links(self.config,self.catalog)
    def test_mismatched_material_rejected(self):
        self.config['physical_assignments']['part']['material_option_ref']=None
        with self.assertRaises(ValueError):validate_rendering_links(self.config,self.catalog)
    def test_colored_fdm_requires_characterization(self):
        a=dict(self.assignment,bulk_color_or_filler=True,manufacturing_process='FDM')
        result=physics_material_input(a,self.catalog)
        self.assertFalse(result['ready']);self.assertEqual(len(result['blockers']),2)
        a.update(formulation_ref='actual-formulation-id',formulation_properties_qualified=True,process_properties_qualified=True)
        self.assertTrue(physics_material_input(a,self.catalog)['ready'])
    def test_missing_invalid_and_prior_properties_block(self):
        for value in (-1,float('nan'),None):
            self.catalog['polymer']['properties']['youngs_modulus_gpa']['value']=value
            self.assertFalse(physics_material_input(self.assignment,self.catalog)['ready'])
        self.setUp();self.catalog['polymer']['properties']['youngs_modulus_gpa']['provenance']='textbook-prior'
        self.assertFalse(physics_material_input(self.assignment,self.catalog)['ready'])
    def test_unresolved_glass_not_a_physics_material(self):
        self.assertFalse(physics_material_input({'material_option_ref':None},self.catalog)['ready'])
    def test_formulation_mismatch_rejected(self):
        self.config['physical_assignments']['part']['formulation_ref']='different-recipe'
        with self.assertRaises(ValueError):validate_rendering_links(self.config,self.catalog)

if __name__=='__main__':unittest.main()
