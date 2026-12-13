"""
@module mech_axis_specs.objects.axis.MechScaleStudy

Row class MechScaleStudy of the mech_axis_specs module (arc mas-11), one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScaleStudy(treeObject):
    """What it is:
    A SWEEP OF ONE LIFT SCENARIO OVER SEVERAL MASSES (Dustin 2026-12-12: "a test of how adaptive of a system we can
    make"). base_spec_ref is the scenario; masses_kg_json the masses (each keeps the base's other values, mass range
    1 .. M); routes_json / motors_json limit the search ([] = every route with a transmission, every catalogue
    motor with a pull-out curve); max_ganged and units_json bound the distributed drives (D-mas-19).
    mas-scale-study writes, per mass and route, the best drive option and the fewest-motor option that meets the
    duty, into result_json."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', base_spec_ref: str = '', masses_kg_json: str = '[]',
                 routes_json: str = '[]', motors_json: str = '[]', max_ganged: int = 4, units_json: str = '[1, 2, 4]',
                 status: str = 'unchecked', result_json: str = '{}', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        self.name = name
        self.display_name = display_name
        self.base_spec_ref = base_spec_ref
        self.masses_kg_json = masses_kg_json
        self.routes_json = routes_json
        self.motors_json = motors_json
        self.max_ganged = max_ganged
        self.units_json = units_json
        self.status = status
        self.result_json = result_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
