"""
@module islemesh.objects.islemesh.IsleStorageVolume

Row class IsleStorageVolume of the islemesh module, one class per file (design section 7). Filled by
custom/islemesh_storage_profile.py from a device's report; the class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class IsleStorageVolume(treeObject):
    """One named Docker volume of one device: its size, the app (stack or compose project) that labels it, and
    the partition that holds it. What a placement is made of: which data, of which app, sits where."""

    @treeObjectInit
    def __init__(
        self,
        # Unique key: '<device>@<volume name>'.
        name: str = '',
        device_name: str = '',
        volume_name: str = '',
        # Stack namespace or compose project; '' = no app label.
        app: str = '',
        size_bytes: int = 0,
        size_known: bool = False,
        in_use: bool = False,
        # The IsleStoragePartition row's name; '' = not known.
        partition: str = '',
        reported_at: str = '',
        is_mock: bool = False,
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.device_name = device_name
        self.volume_name = volume_name
        self.app = app
        self.size_bytes = size_bytes
        self.size_known = size_known
        self.in_use = in_use
        self.partition = partition
        self.reported_at = reported_at
        self.is_mock = is_mock
        self.notes = notes
