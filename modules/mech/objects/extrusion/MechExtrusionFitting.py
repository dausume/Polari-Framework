"""@module mech.objects.extrusion.MechExtrusionFitting

One flush fitting (joining plate, end cap or slot cover) generated from an extrusion system, with the results of its last evaluation."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionFitting(treeObject):
    """One flush fitting (joining plate, end cap or slot cover) generated from an extrusion system, with the results of its last evaluation."""

    @treeObjectInit
    def __init__(self, name='', label='', listed='yes', listed_under='catalogue', editable='no', kind='', system_ref='', config_json='{}', reference='', at='', status='', problems_json='[]', thickness_mm=0.0, hole_mm=0.0, screw='', head='', hole_count=0, volume_mm3=0.0, mass_g=0.0, material='', identity='', evaluated_at='', material_ref='', material_status='', manager=None):
        self.name = name  #: fitting id
        self.label = label  #: title
        self.listed = listed  #: 'yes' while shown
        self.listed_under = listed_under  #: 'catalogue', or the beam it was made for
        self.editable = editable  #: 'yes' for copies the user may change
        self.kind = kind  #: plate | end-cap | slot-cover
        self.system_ref = system_ref  #: MechExtrusionSystem
        self.config_json = config_json  #: the fitting configuration
        self.reference = reference  #: the published part whose layout it reproduces, or 'rules only'
        self.at = at  #: where on the beam (end caps, covers)
        self.status = status  #: valid | refused
        self.problems_json = problems_json  #: refusals
        self.thickness_mm = thickness_mm  #: plate or cap thickness
        self.hole_mm = hole_mm  #: hole diameter
        self.screw = screw  #: screw it takes
        self.head = head  #: plain | countersunk
        self.hole_count = hole_count  #: holes or screws
        self.volume_mm3 = volume_mm3  #: volume
        self.mass_g = mass_g  #: mass for its material
        self.material = material  #: steel | aluminium | printed
        self.identity = identity  #: sha256 of configuration + generator version
        self.evaluated_at = evaluated_at  #: UTC time of the last evaluation
        self.material_ref = material_ref  #: core material; '' = the material choice's default
        self.material_status = material_status  #: material checks
