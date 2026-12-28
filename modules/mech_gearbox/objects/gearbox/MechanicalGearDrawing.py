"""
@module mech_gearbox.objects.gearbox.MechanicalGearDrawing

Row class MechanicalGearDrawing of the mech_gearbox module, one class per file. Arc mdg (Dustin 2026-12-28: "a gear
generator and gear generator page similar to those in traditional cad"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechanicalGearDrawing(treeObject):
    """ONE GENERATED GEAR, GEAR PAIR OR PLANETARY STAGE as a drawing and a dimension table: what a CAD gear generator
    gives. Written by the mech-gear analyses (derived state, never hand-edited): the inputs, every derived dimension,
    the outline as SVG and as DXF at one unit per millimetre, and what is not modelled. The page's drawing panel
    lists these rows."""

    @treeObjectInit
    def __init__(self, name='', kind='', label='', params_json='{}', dimensions_json='{}', svg_text='', dxf_text='',
                 shape_rows_json='[]', status='unknown', gaps_json='[]', basis='', is_prior=False, provenance_id='',
                 notes='', manager=None):
        #: 'mgd-<what>', the name given when it was generated.
        self.name = name
        #: gear | internal-gear | pair | internal-pair | planetary-stage.
        self.kind = kind
        #: one line shown over the drawing.
        self.label = label
        #: the inputs as given.
        self.params_json = params_json
        #: per member: diameters, pitches, tooth thickness, span measurement; per mesh: centre distance, operating
        #: pressure angle, contact ratio, ratio.
        self.dimensions_json = dimensions_json
        #: the drawing, in millimetre units, no fixed size (it fills the panel that shows it).
        self.svg_text = svg_text
        #: the same outlines as DXF polylines, 1 unit = 1 mm, for a CAM or CAD import.
        self.dxf_text = dxf_text
        #: the MathShapeDefinition rows (family gear) the same gears are as 3-D math shapes: [{name, parameters_json}].
        self.shape_rows_json = shape_rows_json
        #: ok | refused.
        self.status = status
        self.gaps_json = gaps_json
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
