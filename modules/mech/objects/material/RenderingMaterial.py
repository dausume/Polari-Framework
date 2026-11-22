"""Optical representation of a Polari material, never a mechanical property source."""
from objectTreeDecorators import treeObject, treeObjectInit

class RenderingMaterial(treeObject):
    """Many finishes/colors may reference one physical material definition.

    material_option_ref names MechMaterialOption; formulation_ref references an
    existing materials_science.Formulation by ID. An empty reference is unresolved,
    never a new implicit physical material. Bulk pigments/fillers are formulation
    constituents; coatings are separate physical layers. Blender parameters and
    optical priors cannot certify density, stiffness, strength or contact behavior.
    """
    @treeObjectInit
    def __init__(self, name='', material_option_ref='', formulation_ref='',
                 finish_material_ref='', color_origin='visual-preview',
                 optical_properties_json='{}', blender_surface_json='{}',
                 provenance_id='', qualification='preview', manager=None):
        if color_origin not in ('intrinsic','bulk-formulation','surface-coating','visual-preview'):
            raise ValueError('unknown color origin')
        self.name=name
        self.material_option_ref=material_option_ref
        self.formulation_ref=formulation_ref
        self.finish_material_ref=finish_material_ref
        self.color_origin=color_origin
        self.optical_properties_json=optical_properties_json
        self.blender_surface_json=blender_surface_json
        self.provenance_id=provenance_id
        self.qualification=qualification
