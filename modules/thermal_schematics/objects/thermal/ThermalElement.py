"""
@module thermal_schematics.objects.thermal.ThermalElement

Row class ThermalElement of the thermal_schematics module (arc tsc, AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalElement(treeObject):
    """What it is:
    ONE ELEMENT OF A THERMAL SCHEMATIC between node_a and node_b (a source or heater uses node_a only): its kind and
    parameters. A directed kind (an airflow) runs from node_a (upstream) into node_b. A heater senses sense_node
    (its thermostat), which is node_a when blank. source_note says where each number came from."""

    @treeObjectInit
    def __init__(self, name: str = '', schematic_ref: str = '', key: str = '', kind_ref: str = '', node_a: str = '',
                 node_b: str = '', sense_node: str = '', params_json: str = '{}', source_note: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<schematic>#<key>'
        self.schematic_ref = schematic_ref
        self.key = key
        self.kind_ref = kind_ref  #: ThermalElementKind
        self.node_a = node_a  #: node key
        self.node_b = node_b  #: node key
        self.sense_node = sense_node  #: heater thermostat node key
        self.params_json = params_json
        self.source_note = source_note
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
