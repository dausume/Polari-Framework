"""
@module maker_kits.objects.kit.KitTrayPlace

Row class KitTrayPlace of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitTrayPlace(treeObject):
    """THE ONE MARKED PLACE ON A WORKBENCH WHERE A TRAY IS SET, one tray at a time (Dustin 2027-01-01). It belongs to the bench, not to what brings the tray: a person sets it there as well as a gantry, and the arm that assembles knows only this place
    and what lies where in the tray (KitTrayLoad). So bench, tray and arm stay the same with or without a gantry."""

    @treeObjectInit
    def __init__(self, name='', display_name='', tray_size_mm_json='[]', tray_most_kg=None, end='right', from_end_mm=0.0, behind_edge_mm=0.0, feet_mm=0.0, set_by_json='[]', may_be_off_mm=None, is_default=False, basis='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: JSON [along the bench, across, wall]: the standard tray
        self.tray_size_mm_json = tray_size_mm_json
        #: of parts in it
        self.tray_most_kg = tray_most_kg
        #: right | left end of the top, seen from the front, and how far from it
        self.end = end
        self.from_end_mm = from_end_mm
        #: back from the front edge of the top
        self.behind_edge_mm = behind_edge_mm
        #: the tray's floor stands this far over the top, so that a fork can leave
        self.feet_mm = feet_mm
        #: JSON: who may set a tray here
        self.set_by_json = set_by_json
        #: how far off it may stand so that the arm still finds its parts; None = not known
        self.may_be_off_mm = may_be_off_mm
        self.is_default = is_default
        self.basis = basis
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
