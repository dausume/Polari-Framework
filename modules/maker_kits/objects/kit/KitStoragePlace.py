"""
@module maker_kits.objects.kit.KitStoragePlace

Row class KitStoragePlace of the maker_kits module, one class per file.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class KitStoragePlace(treeObject):
    """WHERE A PART LIES IN A KEPT STORE: box, column, drawer counted from the bottom, tray, and the corner of its place in it."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', part='', pieces=None, box=None, column=None, drawer=None, tray='', from_left_mm=None, from_front_mm=None, place_mm='', high_mm=None, shares_with='', robot_grip_json='', words='', is_prior=False, provenance_id='', notes='', manager=None):
        self.name = name
        #: KitStorageDesign.current_ref
        self.design_ref = design_ref
        self.part = part
        self.pieces = pieces
        self.box = box
        self.column = column
        #: counted from the bottom
        self.drawer = drawer
        #: the lift-out tray it lies in; blank = straight in the drawer
        self.tray = tray
        #: corner of its place, in the tray or the drawer
        self.from_left_mm = from_left_mm
        self.from_front_mm = from_front_mm
        #: wide x deep of the place
        self.place_mm = place_mm
        #: of the drawer
        self.high_mm = high_mm
        #: other parts in the same place
        self.shares_with = shares_with
        #: JSON where a robot closes its jaw, from the tray's corner; blank = poured or laid loose, for a hand
        self.robot_grip_json = robot_grip_json
        self.words = words
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
