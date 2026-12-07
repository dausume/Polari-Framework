"""
@module mech.objects.route.MechAssemblyOperation

Row class MechAssemblyOperation of the mech module, one class per file. MECH_FREECAD_INTERCHANGE_PLAN §3.4.1 (the
name and meaning), EMBEDDED_PLAN_SET_REVIEW_R1 R-1 (reuse composition routing rows, one thin extension per operation),
slice dma-4. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechAssemblyOperation(treeObject):
    """THE MECH SIDE OF ONE ROUTING STEP: bound one-to-one, by name, to a composition RoutingOperation, and holding
    only what that row lacks. Sequence, kind, summary, the capability it names (capability_rung_ref), join inputs,
    join method and tool use stay on the RoutingOperation and are NOT repeated here.

    dma-4 fills build_orientation. The other fields are reserved, empty, for later slices (J / asi: insertion
    path, camera, step checks, proof record) so their meaning is fixed now."""

    @treeObjectInit
    def __init__(self, name='', routing_operation_ref='', build_orientation='', insertion_path_json='',
                 camera_json='', checks_json='', proof_ref='', is_prior=True, provenance_id='', notes='',
                 manager=None):
        #: Usually the RoutingOperation's own name (one extension per operation).
        self.name = name
        #: composition RoutingOperation name this extends (one-to-one).
        self.routing_operation_ref = routing_operation_ref
        #: For a printed step: which PART axis is vertical on the bed, x-up | y-up | z-up (route/_shared
        #: BUILD_ORIENTATIONS). It sets the material condition a structural check must use (printed-XY / printed-Z,
        #: custom/part_route.printed_condition). '' = not a printed step, or not chosen.
        self.build_orientation = build_orientation
        #: RESERVED (asi): the insertion path of the moving part, for the swept-volume clearance check (R-4).
        self.insertion_path_json = insertion_path_json
        #: RESERVED (asi): the camera for this step's still / video (R-6).
        self.camera_json = camera_json
        #: RESERVED (asi / cft-7): the step checks and their results (interference, path, mobility, fit; named gaps).
        self.checks_json = checks_json
        #: RESERVED (asi): the proof record (a SimulationRun / MechAssemblyRun name) for this step.
        self.proof_ref = proof_ref
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
