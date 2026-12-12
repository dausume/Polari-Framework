"""
@module thermal_schematics.objects.thermal.ThermalWindow

Row class ThermalWindow of the thermal_schematics module (arc tsc, AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalWindow(treeObject):
    """What it is:
    A REQUIRED TEMPERATURE RANGE: a subject (a node name, or a part key every matching node carries) must stay inside
    [t_min_C, t_max_C] (`given` says which ends hold) for a purpose (operate, charge, discharge, store, hold-fit,
    process), always or only in one state (applies_during). basis says where the band comes from: a datasheet, a cited
    limit or standard, or derived - 'cte-clearance' (derivation_json: inner/outer node, materials, length, clearance,
    assembly temperature; the band is computed from the materials' expansion, never typed). near_margin_K: inside the
    band but closer than this to an end grades 'near'."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', subject_ref: str = '', purpose: str = 'operate',
                 applies_during: str = 'always', t_min_C: float = 0.0, t_max_C: float = 0.0, given: str = '',
                 basis: str = '', derivation_json: str = '{}', near_margin_K: float = 5.0, consequence: str = '',
                 source: str = '', is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: 'thermal-window:<key>'
        self.display_name = display_name
        self.subject_ref = subject_ref  #: node name or part key
        self.purpose = purpose  #: PURPOSES
        self.applies_during = applies_during  #: 'always' or a state
        self.t_min_C = t_min_C
        self.t_max_C = t_max_C
        self.given = given  #: 'min,max' | 'min' | 'max' | '' (derived)
        self.basis = basis  #: WINDOW_BASES
        self.derivation_json = derivation_json  #: cte-clearance inputs
        self.near_margin_K = near_margin_K  #: knob: closer than this to an end = near
        self.consequence = consequence  #: mech_faults consequence class
        self.source = source  #: citation
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
