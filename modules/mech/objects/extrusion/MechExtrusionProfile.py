"""@module mech.objects.extrusion.MechExtrusionProfile

One N x M extrusion profile: its configuration (spec_json) and the results the last evaluation computed from the math definition."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionProfile(treeObject):
    """One N x M extrusion profile: its configuration (spec_json) and the results the last evaluation computed from the math definition."""

    @treeObjectInit
    def __init__(self, name='', label='', listed='yes', editable='no', like='', system_ref='', nx=1, ny=1, length_mm=1000.0, spec_json='{}', status='', problems_json='[]', width_mm=0.0, height_mm=0.0, area_mm2=0.0, mass_kg_per_m=0.0, ixx_mm4=0.0, iyy_mm4=0.0, wx_mm3=0.0, wy_mm3=0.0, slot_count=0, bore_count=0, end_tap='', identity='', evaluated_at='', material_ref='aluminium-6060', process='extrusion', material_status='', e_axial_gpa=-1.0, ei_x_nm2=-1.0, ei_y_nm2=-1.0, manager=None):
        self.name = name  #: profile id
        self.label = label  #: title
        self.listed = listed  #: 'yes' while shown
        self.editable = editable  #: 'yes' for copies the user may change; presets are fixed
        self.like = like  #: the catalogue layout it corresponds to (layout only, not the vendor section)
        self.system_ref = system_ref  #: MechExtrusionSystem
        self.nx = nx  #: cells across (x)
        self.ny = ny  #: cells up (y)
        self.length_mm = length_mm  #: length
        self.spec_json = spec_json  #: the full configuration
        self.status = status  #: valid | refused | not evaluated
        self.problems_json = problems_json  #: requirement failures: rule, element, message
        self.width_mm = width_mm  #: section width
        self.height_mm = height_mm  #: section height
        self.area_mm2 = area_mm2  #: section area
        self.mass_kg_per_m = mass_kg_per_m  #: at 2.70 g/cm3
        self.ixx_mm4 = ixx_mm4  #: second moment about the centroidal x axis
        self.iyy_mm4 = iyy_mm4  #: about the centroidal y axis
        self.wx_mm3 = wx_mm3  #: section modulus x
        self.wy_mm3 = wy_mm3  #: section modulus y
        self.slot_count = slot_count  #: open slots
        self.bore_count = bore_count  #: core bores
        self.end_tap = end_tap  #: thread of each core bore
        self.identity = identity  #: sha256 of configuration + system + generator version
        self.evaluated_at = evaluated_at  #: UTC time of the last evaluation
        self.material_ref = material_ref  #: core material (MaterialsScienceMaterial name or alias); any material defined anywhere
        self.process = process  #: how the section is made: extrusion | pultrusion | fdm-print | casting | machining
        self.material_status = material_status  #: material checks: process route recorded? modulus held? (warnings, not refusals)
        self.e_axial_gpa = e_axial_gpa  #: modulus along the profile axis (E, or E1 of an orthotropic material); -1 = not held
        self.ei_x_nm2 = ei_x_nm2  #: bending stiffness E*Ixx; -1 = unassessed
        self.ei_y_nm2 = ei_y_nm2  #: bending stiffness E*Iyy; -1 = unassessed
