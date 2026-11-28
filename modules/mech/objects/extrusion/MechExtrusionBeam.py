"""@module mech.objects.extrusion.MechExtrusionBeam

One extrusion beam: segments of lattice profiles (or machined cut-downs of one) along its axis, with the results of the last evaluation."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechExtrusionBeam(treeObject):
    """One extrusion beam: segments of lattice profiles (or machined cut-downs of one) along its axis, with the results of the last evaluation."""

    @treeObjectInit
    def __init__(self, name='', label='', listed='yes', process='printed', beam_json='{}', length_mm=0.0, segment_count=0, status='', problems_json='[]', mass_kg=0.0, min_ixx_mm4=0.0, min_iyy_mm4=0.0, through_cells='', stock_segment=0, end_taps='', identity='', evaluated_at='', material_ref='aluminium-6060', material_status='', min_ei_x_nm2=-1.0, min_ei_y_nm2=-1.0, manager=None):
        self.name = name  #: beam id
        self.label = label  #: title
        self.listed = listed  #: 'yes' while shown
        self.process = process  #: printed | machined-from-stock
        self.beam_json = beam_json  #: segments: profile_ref or machined {from, remove_cells}, each with length_mm
        self.length_mm = length_mm  #: total length
        self.segment_count = segment_count  #: segments
        self.status = status  #: valid | refused | not evaluated
        self.problems_json = problems_json  #: rule failures: rule, element, message
        self.mass_kg = mass_kg  #: at 2.70 g/cm3
        self.min_ixx_mm4 = min_ixx_mm4  #: smallest segment Ixx (governs bending about x)
        self.min_iyy_mm4 = min_iyy_mm4  #: smallest segment Iyy
        self.through_cells = through_cells  #: cells occupied end to end (empty: no single sub-beam runs the whole length)
        self.stock_segment = stock_segment  #: machined beams: the stock section segment
        self.end_taps = end_taps  #: bores available on the start / end faces
        self.identity = identity  #: sha256 of the resolved beam
        self.evaluated_at = evaluated_at  #: UTC time of the last evaluation
        self.material_ref = material_ref  #: core material (MaterialsScienceMaterial name or alias); any material defined anywhere
        self.material_status = material_status  #: material checks for the beam
        self.min_ei_x_nm2 = min_ei_x_nm2  #: weakest segment E*Ixx; -1 = unassessed
        self.min_ei_y_nm2 = min_ei_y_nm2  #: weakest segment E*Iyy; -1 = unassessed
