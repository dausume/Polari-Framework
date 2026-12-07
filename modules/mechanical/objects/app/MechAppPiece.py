"""@module mechanical.objects.app.MechAppPiece

One piece of the Mechanical assembly app: what it is for, where it opens, and its live count (refreshed by mechanical-refresh-app)."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechAppPiece(treeObject):
    """One piece of the Mechanical assembly app: what it is for, where it opens, and its live count (refreshed by mechanical-refresh-app)."""

    @treeObjectInit
    def __init__(self, name='', title='', what='', route='', count_key='', count=-1, position=0, manager=None):
        self.name = name  #: unique row key
        self.title = title  #: readable piece name
        self.what = what  #: what the piece is for, in plain words
        self.route = route  #: in-app path the page opens
        self.count_key = count_key  #: which live number is counted ('' = none)
        self.count = count  #: live count on this instance; -1 = undetermined
        self.position = position  #: order a person assembles something in
