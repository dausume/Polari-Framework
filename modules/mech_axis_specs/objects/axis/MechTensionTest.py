"""
@module mech_axis_specs.objects.axis.MechTensionTest

Row class MechTensionTest of the mech_axis_specs module (arc mas-2b), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechTensionTest(treeObject):
    """What it is:
    ONE TENSION-MEMBER TEST (belt, rope or cord) - planned or measured. No open source gives the cords inside a GT2
    or HTD belt or the strength of a given rope, so their capacity comes only from our own tests (D-mas-20).
    member_kind belt | rope | cord; member_ref the belt-strip ident (e.g. GT2x6) or a rope ident; target_break_N and
    target_creep_N are what the uses found so far need (written by mas-member-check); samples_json the measured break
    loads, N (>= 3 samples); creep_load_N held for creep_hours with creep_elongation_json [[hour, %], ...] and
    creep_passed. status: planned (targets only) | measured. Allowable working tension = min(lowest break / 5, the
    creep load if held >= 168 h with no break and the last day's elongation <= 10 % of the total)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', member_kind: str = '', member_ref: str = '',
                 target_break_N: float = -1.0, target_creep_N: float = -1.0, uses_json: str = '[]',
                 samples_json: str = '[]', creep_load_N: float = -1.0, creep_hours: float = -1.0,
                 creep_elongation_json: str = '[]', creep_passed: str = '', method_json: str = '{}',
                 tested_on: str = '', status: str = 'planned', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.member_kind = member_kind
        self.member_ref = member_ref
        self.target_break_N = target_break_N
        self.target_creep_N = target_creep_N
        self.uses_json = uses_json
        self.samples_json = samples_json
        self.creep_load_N = creep_load_N
        self.creep_hours = creep_hours
        self.creep_elongation_json = creep_elongation_json
        self.creep_passed = creep_passed
        self.method_json = method_json
        self.tested_on = tested_on
        self.status = status
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
