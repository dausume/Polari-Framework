"""
@module material_standards.objects.standard.MaterialUseContext

Row class MaterialUseContext of the material_standards module - one class per file (design §7); arc msd.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MaterialUseContext(treeObject):
    """What it is: ONE PLACE OR USE A PART'S MATERIAL CAN BE IN, as the standards name it (food zone, splash zone,
    non-food zone, incidental food contact, inside a sealed enclosure). A context `implies` broader ones (a food zone is
    food contact), so a requirement written for food contact also applies in a food zone. `exposure_scenario_ref` may
    point at a pspp ExposureScenario for the environment (temperature, water, chemicals)."""

    @treeObjectInit
    def __init__(self, name: str = '', display_name: str = '', description: str = '', implies_json: str = '[]',
                 term_source: str = '', exposure_scenario_ref: str = '', basis: str = 'cited', is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'food-zone', 'splash-zone', 'non-food-zone', 'food-contact', ...
        self.display_name = display_name
        self.description = description
        self.implies_json = implies_json    #: broader contexts this one is also in
        self.term_source = term_source      #: the edition that uses the term (and whether its definition was read)
        self.exposure_scenario_ref = exposure_scenario_ref
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
