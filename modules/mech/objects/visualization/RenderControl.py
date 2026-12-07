"""One numeric control bound to a session, camera or resource budget; engine writes the target object."""
from objectTreeDecorators import treeObject, treeObjectInit

class RenderControl(treeObject):
    @treeObjectInit
    def __init__(self, name='', session_ref='', view_ref='', owner_kind='session', target_ref='', field='', label='', value=0.0, unit='', signed=False, enabled=True, manager=None):
        self.name = name
        self.session_ref = session_ref
        self.view_ref = view_ref
        self.owner_kind = owner_kind
        self.target_ref = target_ref
        self.field = field
        self.label = label
        self.value = value
        self.unit = unit
        self.signed = signed
        self.enabled = enabled
