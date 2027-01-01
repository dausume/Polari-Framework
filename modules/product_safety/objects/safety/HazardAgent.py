"""
@module product_safety.objects.safety.HazardAgent

Row class HazardAgent of the product_safety module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from product_safety.objects.safety._shared import GROUPS


class HazardAgent(treeObject):
    """What it is: one substance in one form that can cause cancer or harm the lungs. The form matters: quartz bound in
    stone is not quartz dust.
    How it is measured or derived: iarc_group is copied from the IARC list named in source. 3 means the evidence did not
    allow a class, not that it is safe; '' means IARC has no entry we found. avoid is our own, stricter choice: True also
    for untested fibers."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', form: str = '', iarc_group: str = '', lung_hazard: bool = False,
                 avoid: bool = True, why: str = '', source: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        if iarc_group not in GROUPS:
            raise ValueError("iarc_group '%s' is not one of %s" % (iarc_group, GROUPS))
        self.name = name
        self.title = title
        self.form = form
        self.iarc_group = iarc_group
        self.lung_hazard = lung_hazard
        self.avoid = avoid
        self.why = why
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
