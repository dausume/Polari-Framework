"""
@module product_safety.objects.safety.MaterialRisk

Row class MaterialRisk of the product_safety module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from product_safety.objects.safety._shared import LEVELS, ROUTES, STANDINGS


class MaterialRisk(treeObject):
    """What it is: one health or safety rating of one MaterialForm by one route: breathing, cancer, skin, eyes, swallowing,
    reproduction (unborn child, fertility), fire, environment.
    How it is measured or derived: standing says how far to trust it. A rating that is expected or judged stays marked so
    until a source is read (sourced) or a person confirms it (confirmed, with confirmed_by). A route without a row is unknown,
    never none. air_limit is a legal limit for workplaces, not a safe level."""

    @treeObjectInit
    def __init__(self, name: str = '', form_ref: str = '', route: str = '', level: str = 'unknown', standing: str = 'judged',
                 why: str = '', source: str = '', confirmed_by: str = '', air_limit: float = None, air_limit_unit: str = '',
                 air_limit_note: str = '', air_limit_standing: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        for v, allowed, what in ((route, ROUTES, 'route'), (level, LEVELS, 'level'), (standing, STANDINGS, 'standing')):
            if v not in allowed:
                raise ValueError("%s '%s' is not one of %s" % (what, v, ', '.join(allowed)))
        if standing == 'sourced' and not source:
            raise ValueError('a sourced rating names its source')
        if standing == 'confirmed' and not confirmed_by:
            raise ValueError('a confirmed rating names who confirmed it')
        self.name = name
        self.form_ref = form_ref
        self.route = route
        self.level = level
        self.standing = standing
        self.why = why
        self.source = source
        self.confirmed_by = confirmed_by
        self.air_limit = air_limit
        self.air_limit_unit = air_limit_unit
        self.air_limit_note = air_limit_note
        self.air_limit_standing = air_limit_standing    #: of the number itself, apart from the level
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
