"""
@module mech_axis_specs.objects.axis.MechTransferRoute

Row class MechTransferRoute of the mech_axis_specs module (arc mas-9), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechTransferRoute(treeObject):
    """What it is:
    ONE WAY TO MOVE A HELD LOAD SIDEWAYS CHEAPLY once it is lifted and locked (D-mas-11 / D-mas-12). support
    'rolling' names a MechRollingPair (rolling_pair_ref); 'sliding' names two MechMaterialOption rows whose friction
    pair applies (slide_material / slide_counter; kinetic to keep moving, static to break away). drive_json: how it
    is moved (belt or rope pull, hand push) and its efficiency knob. wheels_json: what carries the load (mas-2a):
    count, radius / width, wheel and rail materials, contact 'line' | 'vee' | 'point' | 'skid' | 'none' (+ why). suited_json: the judged envelope (D-mas-16).
    mas-transfer-plan checks every route against a horizontal MechMotionSpec and writes MechRouteFit rows."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', support: str = 'rolling', rolling_pair_ref: str = '',
                 slide_material: str = '', slide_counter: str = '', wheels_json: str = '{}', drive_json: str = '{}', suited_json: str = '{}',
                 strengths_json: str = '[]', weaknesses_json: str = '[]', state: str = 'ready',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.support = support
        self.rolling_pair_ref = rolling_pair_ref
        self.slide_material = slide_material
        self.slide_counter = slide_counter
        self.wheels_json = wheels_json
        self.drive_json = drive_json
        self.suited_json = suited_json
        self.strengths_json = strengths_json
        self.weaknesses_json = weaknesses_json
        self.state = state
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
