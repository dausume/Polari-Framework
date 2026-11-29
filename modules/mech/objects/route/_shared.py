"""@module mech.objects.route._shared — what the route extension rows share (vocabularies). Slice dma-4,
EMBEDDED_PLAN_SET_REVIEW_R1 R-1 / R-2 / R-3."""

from mech.objects.manufacturing._shared import OPERATION_KINDS

#: MechAssemblyOperation.build_orientation: which PART axis points up (vertical, the layer-stacking direction) on the
#: bed. '' = not a printed step, or not yet chosen. A lattice beam's length is its part z axis (part_source: end faces
#: at z = 0 and z = L), so 'z-up' is a beam standing on its end and 'x-up' / 'y-up' a beam lying flat.
BUILD_ORIENTATIONS = ('', 'x-up', 'y-up', 'z-up')

#: Words accepted for a beam-like part (length along part z) and the axis each means.
ORIENTATION_ALIASES = {'flat': 'y-up', 'lying': 'y-up', 'standing': 'z-up', 'upright': 'z-up'}

#: Route step process -> routing operation kind (R-3: print / cut / drill / tap -> shape; anneal, coating ->
#: condition-change; ordering -> procure; assembly -> join). An unknown process is refused, never guessed
#: (composition would silently store an unknown kind as 'shape').
PROCESS_KINDS = {
    'print': 'shape', 'fdm-print': 'shape', 'cut': 'shape', 'saw-cut': 'shape', 'drill': 'shape', 'tap': 'shape',
    'anneal': 'condition-change', 'coating': 'condition-change',
    'order': 'procure', 'procure': 'procure',
    'assemble': 'join',
}
assert set(PROCESS_KINDS.values()) <= set(OPERATION_KINDS)

#: Processes that deposit layers, so their build orientation sets the material condition.
PRINT_PROCESSES = ('print', 'fdm-print')
