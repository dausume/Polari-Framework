"""
@module maker_kits.objects.kit.KitSharedFeature

Row class KitSharedFeature of the maker_kits module, one class per file (Dustin 2026-12-30: "keep a list of configurable things that work for both
robots and humans and how/why it works for both"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitSharedFeature(treeObject):
    """ONE THING A DESIGN CAN BE SET TO, JUDGED FOR PEOPLE AND FOR ROBOTS AT ONCE: a handle, a label, a screw drive, a drawer stop. It says HOW each of
    them uses it, WHY that works, and on what evidence. `standing` is 'use' (works for people without pinching, and at least one arm is shown able on
    the figures held), 'use, robots open' (works for people; no arm is shown unable for certain, none is shown able either) or 'do not use' (fails one
    of them; kept, with the reason, so that it is not proposed again). Nothing here has been tried by a person or an arm until `tried` says so."""

    @treeObjectInit
    def __init__(self, name='', label='', kind='', configured_by='', options_json='[]', people_how='', people_why='', robots_how='', robots_why='',
                 robots_json='{}', limits='', standing='', tried='', evidence='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name  #: shared-<slug>
        self.label = label
        self.kind = kind  #: handle | label | fastening | drawer | place | reach
        #: where the choice is made: the module and its setting
        self.configured_by = configured_by
        self.options_json = options_json  #: JSON list of the choices it has
        self.people_how = people_how
        self.people_why = people_why
        self.robots_how = robots_how
        self.robots_why = robots_why
        #: JSON {handler name: 'yes' | 'no' | 'unknown'} where arms are judged one by one ({} = not a matter of the arm)
        self.robots_json = robots_json
        self.limits = limits
        self.standing = standing
        self.tried = tried  #: '' = by nobody yet
        self.evidence = evidence
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
