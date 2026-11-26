"""@module mechanical.objects.app.MechAppEngine

One engine this app requires (polari-app.json requires.engines), as resolved on this instance by mechanical-refresh-app."""
from objectTreeDecorators import treeObject, treeObjectInit


class MechAppEngine(treeObject):
    """One engine this app requires (polari-app.json requires.engines), as resolved on this instance by mechanical-refresh-app."""

    @treeObjectInit
    def __init__(self, name='', engine='', kind='', location='', state='', used_for='', checked_at='', manager=None):
        self.name = name  #: unique row key
        self.engine = engine  #: engine name from the manifest
        self.kind = kind  #: worker | system
        self.location = location  #: catalog tile (worker) or host path (system)
        self.state = state  #: bound / not deployed / found / missing / refused: <why>
        self.used_for = used_for  #: what the app uses it for
        self.checked_at = checked_at  #: ISO time of the resolution
