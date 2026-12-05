"""
@module islemesh.objects.islemesh.IsleStoragePartition

Row class IsleStoragePartition of the islemesh module, one class per file (design section 7). Filled by
custom/islemesh_storage_profile.py from a device's report; the class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class IsleStoragePartition(treeObject):
    """One partition of one drive of one device, with or without storage roles: its size, free space, roles
    and the Docker volumes it holds. Filled from isle.storage_drives; references its IsleStorageDrive by name."""

    @treeObjectInit
    def __init__(
        self,
        # Unique key: '<device>@<filesystem identifier>' ('<device>@<partition name>' without one).
        name: str = '',
        device_name: str = '',
        # The IsleStorageDrive row's name.
        drive: str = '',
        partition_name: str = '',
        filesystem_uuid: str = '',
        filesystem: str = '',
        size_bytes: int = 0,
        available_bytes: int = 0,
        # False = not mounted, so free space was not read.
        available_known: bool = False,
        mounted: bool = False,
        system: bool = False,
        # Comma-separated storage roles; '' = none.
        roles: str = '',
        role_state: str = '',
        # Comma-separated datasets bound to it.
        datasets: str = '',
        # Bytes in the Docker volumes it holds.
        volume_bytes: int = 0,
        reported_at: str = '',
        is_mock: bool = False,
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.device_name = device_name
        self.drive = drive
        self.partition_name = partition_name
        self.filesystem_uuid = filesystem_uuid
        self.filesystem = filesystem
        self.size_bytes = size_bytes
        self.available_bytes = available_bytes
        self.available_known = available_known
        self.mounted = mounted
        self.system = system
        self.roles = roles
        self.role_state = role_state
        self.datasets = datasets
        self.volume_bytes = volume_bytes
        self.reported_at = reported_at
        self.is_mock = is_mock
        self.notes = notes
