"""One session-specific display level override for a source occurrence."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderPartOverride(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 session_ref='',
                 part_ref='',
                 level_ref='balanced', manager=None):
        self.name = name
        self.session_ref = session_ref
        self.part_ref = part_ref
        self.level_ref = level_ref
