"""
@module motors.objects.motor_field.MotorFieldRender

Row class MotorFieldRender of the motors module, one class per file. Arc mfv (mfv-8, Dustin 2026-12-13: render the
motors via Blender, export glTF renderable in Polari, isolate electric and magnetic fields with their magnitudes and
vector components, thermal and force views, "render like most multiphysics engines do"). The class docstring is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorFieldRender(treeObject):
    """ONE VIEWABLE NODE of a motor field render: a field layer (|B|, B axial, B circumferential, |H|, mu_r, J,
    regions) as a textured sheet, the flux lines, the B arrows, or a part set. Every node of one field result lives in
    ONE glTF binary with its textures embedded (Dustin 2026-12-13: store glTF with textures applied, three.js loads it
    with no conversion); a viewer toggles nodes and may drop textures when other features take priority.
    Values are never rendered from anything but the FieldResultSet named in field_result_ref; the wrap label of a 2-D
    section shown on the 3-D motor travels in labels_json."""

    @treeObjectInit
    def __init__(self, name='', display_name='', design_ref='', field_result_ref='', layer='', field='',
                 component=-1, unit='', range_json='[]', colour_map='', scale='', display_mode='', asset_dir='',
                 delivery='realtime-gltf', glb_file='', glb_node='', glb_sha256='', texture_px_json='[]',
                 still_file='', colourbar_file='',
                 triangles=0, bytes=0,
                 budget_json='{}', labels_json='[]', renderer='', provenance_id='', notes='', manager=None):
        #: '<field result>-<layer>' e.g. 'axf-srm-6s4r-lam05-mild-field-aligned--<run id>-B_mag'.
        self.name = name
        self.display_name = display_name
        #: MotorDesignDefinition the field was solved for.
        self.design_ref = design_ref
        #: FieldResultSet row (VTU + manifest) the colours come from.
        self.field_result_ref = field_result_ref
        #: 'B_mag' | 'B_axial' | 'B_circ' | 'H_mag' | 'mu_r' | 'J_z' | 'regions' | 'flux_lines' | 'arrows_B' |
        #: 'parts_full' | 'parts_cutaway'.
        self.layer = layer
        #: The field array in the result (e.g. 'B_T') and the component index (-1 = scalar or magnitude).
        self.field = field
        self.component = component
        self.unit = unit
        #: [lo, hi] of the colour scale in `unit` (log scales give the linear values).
        self.range_json = range_json
        self.colour_map = colour_map
        #: 'mag' 0..max | 'div' symmetric about zero | 'log' | 'cat' (regions).
        self.scale = scale
        #: 'colour-map' | 'flux-lines' | 'vector-arrows' | 'parts'.
        self.display_mode = display_mode
        #: 'realtime-gltf' (fits the browser realtime profile: the glb node is the asset) or 'playback-video' (over
        #: it: no glTF is kept for it; it is rendered as a recorded video and played back, Dustin 2026-12-13).
        self.delivery = delivery
        #: Directory of the render set (relative to the field results directory) and its files.
        self.asset_dir = asset_dir
        self.glb_file = glb_file
        #: The glTF node (or node-name prefix for part sets, e.g. 'parts-cutaway/') this view shows.
        self.glb_node = glb_node
        self.glb_sha256 = glb_sha256
        #: [width, height] of the layer's embedded texture (field layers only).
        self.texture_px_json = texture_px_json
        self.still_file = still_file
        self.colourbar_file = colourbar_file
        #: Triangles of this node; bytes of the whole glb.
        self.triangles = triangles
        self.bytes = bytes
        #: {view combination: {triangles, texture_gpu_bytes}} for views that include this node.
        self.budget_json = budget_json
        #: Honesty labels: the wrap label, the solver's validity and warnings.
        self.labels_json = labels_json
        #: e.g. 'Blender 3.6.23 (Workbench stills, glTF 2.0 export)'.
        self.renderer = renderer
        self.provenance_id = provenance_id
        self.notes = notes
