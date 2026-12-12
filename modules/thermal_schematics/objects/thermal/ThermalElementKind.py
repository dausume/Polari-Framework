"""
@module thermal_schematics.objects.thermal.ThermalElementKind

Row class ThermalElementKind of the thermal_schematics module (arc tsc, AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalElementKind(treeObject):
    """What it is:
    ONE KIND OF THERMAL ELEMENT, the way a resistor or a source is a kind in a circuit: its role (conductance between
    two nodes, a directed fluid stream, a heat source, a thermostat heater), the law it follows in words, and the
    parameters it takes (params_doc_json: name -> meaning, with where a missing value is read from)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', role: str = '', law: str = '',
                 params_doc_json: str = '{}', symbol_key: str = '', basis_note: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thermal-el:<key>'
        self.display_name = display_name
        self.role = role  #: ROLES
        self.law = law  #: the formula in words
        self.params_doc_json = params_doc_json  #: param -> meaning
        self.symbol_key = symbol_key  #: drawing symbol
        self.basis_note = basis_note  #: where the law comes from
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
