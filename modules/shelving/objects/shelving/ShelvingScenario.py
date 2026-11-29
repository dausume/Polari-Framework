"""
@module shelving.objects.shelving.ShelvingScenario

Row class ShelvingScenario of the shelving module, one class per file (Dustin 2026-11-29: "we want generalizable
solutions for these supports so we can re-usably define shelves for different scenarios"). The class docstring below
is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingScenario(treeObject):
    """A REUSABLE SHELVING REQUIREMENT: what a shelf must be and carry, not a design. name = the scenario id (chosen by
    the caller). shelving-design-for-scenario reads it, tries the generators' support options in a fixed order and
    records the design it selects with the existing shelving rows; the scenario row keeps a pointer to the latest
    search (search_ref) and its outcome. Editing the requirement and running again makes a new search revision; the
    old search rows stay."""

    @treeObjectInit
    def __init__(self, name='', kind='cubby', outer_size_json='[]', interior_size_json='[]', levels=0,
                 target_load_kg=-1.0, load_kind='uniform', items_json='[]', corner='any', constraint='all printed',
                 capability='', profile='', search_ref='', status='', selected_design_ref='', words='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        #: the scenario id
        self.name = name
        #: cubby | shelf-unit
        self.kind = kind
        #: JSON [width, depth, height] mm wanted ([] = the generator default)
        self.outer_size_json = outer_size_json
        #: JSON [x, y, z] mm of clear box wanted instead ([] = not stated)
        self.interior_size_json = interior_size_json
        #: levels (shelf unit; 0 = the generator default)
        self.levels = levels
        #: target uniform load per level (kg): the cubby floor, each shelf level
        self.target_load_kg = target_load_kg
        #: uniform (the only kind the search checks; others are named)
        self.load_kind = load_kind
        #: JSON [{name, l_mm, w_mm, h_mm, mass_g, upright_only, count}] to stow (inputs, optional)
        self.items_json = items_json
        #: three-way | bracket | any (the corner option preferred)
        self.corner = corner
        #: 'all printed' | 'hybrid allowed' | 'any'
        self.constraint = constraint
        #: ManufacturingCapability (machine) the parts are made on (the shelf unit's tiles and splits)
        self.capability = capability
        #: AccessProfile (who makes it: mech-bom-cost / the manufacturing report)
        self.profile = profile
        #: the latest search (a ShelvingOptionStudy name)
        self.search_ref = search_ref
        #: met | not-met | refused
        self.status = status
        #: the ShelvingDesign the latest search selected (or the best found when not met)
        self.selected_design_ref = selected_design_ref
        #: plain words of the latest outcome
        self.words = words
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
