"""
@module maker_kits.objects.kit.KitTrayLoad

Row class KitTrayLoad of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitTrayLoad(treeObject):
    """WHAT LIES WHERE IN ONE TRAY AS IT COMES TO THE MARKED PLACE: one row a thing. With KitTrayPlace this is all an assembling arm needs to take it. Worked out with the store, not measured."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', place_ref='', trayful=None, thing='', from_left_mm=None, from_front_mm=None, room_mm='', grip_over_floor_mm=None, from_drawer='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        #: KitStorageDesign.current_ref
        self.design_ref = design_ref
        #: KitTrayPlace
        self.place_ref = place_ref
        #: 1 = the first tray that comes
        self.trayful = trayful
        #: a part, or a part tray with what it is for
        self.thing = thing
        #: the middle of the thing from the tray's left and front edge, seen from the front of the bench
        self.from_left_mm = from_left_mm
        self.from_front_mm = from_front_mm
        self.room_mm = room_mm
        #: where the gripper's tips were when it was let go, over the tray's floor
        self.grip_over_floor_mm = grip_over_floor_mm
        #: column.drawer it came from
        self.from_drawer = from_drawer
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
