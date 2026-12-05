"""
@module islemesh.objects.islemesh.IsleStorageDrive

Row class IsleStorageDrive of the islemesh module, one class per file (design section 7). Filled by
custom/islemesh_storage_profile.py from a device's report; the class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class IsleStorageDrive(treeObject):
    """One drive of one device (isle storage drive list): what connects it, the ceiling that link allows, and
    the speeds `sudo isle storage drive measure` read from it. Filled from the device report's fact
    isle.storage_drives; the newest report of a device replaces its rows. 0.0 = not measured, never a made-up
    number; measured_at '' = never measured."""

    @treeObjectInit
    def __init__(
        self,
        # Unique key: '<device>@<drive id>' (the id is made from the serial; the serial is never reported).
        name: str = '',
        device_name: str = '',
        drive_id: str = '',
        # The kernel's name on that device (sda, nvme0n1); may change between starts.
        drive_name: str = '',
        model: str = '',
        # rotational | solid-state | nvme | unknown
        medium: str = '',
        size_bytes: int = 0,
        # Free space on its mounted partitions.
        free_bytes: int = 0,
        system: bool = False,
        hotplug: bool = False,
        # fixed | dock | flash as recorded on the device; '' = not recorded.
        device_class: str = '',
        # sata | usb | pcie | virtio | mmc | unknown
        bus: str = '',
        link_rate: str = '',
        # MB/s the link allows; 0.0 = not known.
        link_ceiling_mbps: float = 0.0,
        # Drives behind one USB connection carry the same value; '' = a link of its own.
        shared_link: str = '',
        # MB/s of all drives on the shared link read at once.
        shared_link_together_mbps: float = 0.0,
        bridge: str = '',
        sequential_start_mbps: float = 0.0,
        sequential_middle_mbps: float = 0.0,
        sequential_end_mbps: float = 0.0,
        best_sequential_mbps: float = 0.0,
        # 4 KiB reads, one at a time.
        random_reads_per_second: float = 0.0,
        random_median_ms: float = 0.0,
        # link | drive; '' = not measured.
        limited_by: str = '',
        # Other reads or writes ran during the measurement.
        measurement_disturbed: bool = False,
        measured_at: str = '',
        reported_at: str = '',
        is_mock: bool = False,
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.device_name = device_name
        self.drive_id = drive_id
        self.drive_name = drive_name
        self.model = model
        self.medium = medium
        self.size_bytes = size_bytes
        self.free_bytes = free_bytes
        self.system = system
        self.hotplug = hotplug
        self.device_class = device_class
        self.bus = bus
        self.link_rate = link_rate
        self.link_ceiling_mbps = link_ceiling_mbps
        self.shared_link = shared_link
        self.shared_link_together_mbps = shared_link_together_mbps
        self.bridge = bridge
        self.sequential_start_mbps = sequential_start_mbps
        self.sequential_middle_mbps = sequential_middle_mbps
        self.sequential_end_mbps = sequential_end_mbps
        self.best_sequential_mbps = best_sequential_mbps
        self.random_reads_per_second = random_reads_per_second
        self.random_median_ms = random_median_ms
        self.limited_by = limited_by
        self.measurement_disturbed = measurement_disturbed
        self.measured_at = measured_at
        self.reported_at = reported_at
        self.is_mock = is_mock
        self.notes = notes
