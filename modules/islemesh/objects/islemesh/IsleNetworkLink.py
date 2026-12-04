"""
@module islemesh.objects.islemesh.IsleNetworkLink

Row class IsleNetworkLink of the islemesh module, one class per file (design section 7). Filled by
custom/islemesh_storage_profile.py from a device's report; the class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class IsleNetworkLink(treeObject):
    """One network interface of one device that is up: wired or Wi-Fi, its rate, the MB/s it carries in practice
    and whether isle traffic uses it. Filled from isle.network_links. Rate only; link quality is IsleUplink."""

    @treeObjectInit
    def __init__(
        self,
        # Unique key: '<device>@<interface>'.
        name: str = '',
        device_name: str = '',
        # Names that carry a hardware address are reported as '<prefix>-adapter-<n>'.
        interface: str = '',
        # wired | wifi
        kind: str = '',
        # 0 = not known.
        speed_mbps: int = 0,
        # MB/s in practice; 0.0 = not known.
        ceiling_mbps: float = 0.0,
        carries_isle: bool = False,
        reported_at: str = '',
        is_mock: bool = False,
        notes: str = '',
        manager=None,
    ):
        self.name = name
        self.device_name = device_name
        self.interface = interface
        self.kind = kind
        self.speed_mbps = speed_mbps
        self.ceiling_mbps = ceiling_mbps
        self.carries_isle = carries_isle
        self.reported_at = reported_at
        self.is_mock = is_mock
        self.notes = notes
