"""
@module resources.objects.inventory.NodeComputeReading

Row class NodeComputeReading of the resources module, one class per file (aic-1). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class NodeComputeReading(treeObject):
    """WHAT ONE DEVICE CAN DO FOR AI, AS LAST MEASURED THERE: its CPU's measured matrix throughput and memory
    bandwidth, its memory, its GPUs and the PyTorch backend it can run, and its network link. A backend in a container cannot measure the
    device, so the reading is taken ON it (`pol resources compute --record <node>`) and kept here, one row per
    device (a new reading replaces the old). resources-ai-capacity reads these rows to say, for TRAINING and for
    RUNNING a model separately, what one computer can do alone (its core AI maximum) and what the devices can do
    clustered (the cluster equivalent): four different capabilities, never one summed number.

    A throughput measured while the device was busy is a reading of what was FREE then, not of the device: `busy`
    says so, and the capacity answer names it."""

    @treeObjectInit
    def __init__(self, name: str = '', node_name: str = '', cpu_model: str = '', cpu_cores: int = 0,
                 cpu_flags: str = '', cpu_gflops: float = 0.0, cpu_gflops_how: str = '', mem_gbps: float = 0.0,
                 load_avg: float = 0.0,
                 busy: bool = False, ram_total_mb: int = 0, ram_available_mb: int = 0, nic_mbps: int = 0,
                 accelerators_json: str = '[]', torch_backend: str = 'cpu', observed_at: str = '',
                 is_prior: bool = False, notes: str = '', manager=None):
        #: '<node>' (unique key: one reading per device).
        self.name = name
        #: PolariNodeMachine name of the device the reading was taken on.
        self.node_name = node_name
        #: /proc/cpuinfo model name.
        self.cpu_model = cpu_model
        #: Logical CPUs the device has (nproc).
        self.cpu_cores = cpu_cores
        #: The AI-relevant instruction sets present, space separated (avx2 avx512f avx512_bf16 amx_bf16 ...).
        self.cpu_flags = cpu_flags
        #: fp32 matrix-multiply throughput measured on the device, GFLOP/s (best of a few 2048x2048 products).
        self.cpu_gflops = cpu_gflops
        #: How cpu_gflops was had: 'measured numpy <ver> <blas>' | 'not measured (<why>)'.
        self.cpu_gflops_how = cpu_gflops_how
        #: Memory bandwidth measured on the device, GB/s (best of five 256 MB copies, read + write; one thread, so a
        #: floor). Running a model is bound by it: every generated token reads every weight once.
        self.mem_gbps = mem_gbps
        #: The 1-minute load average when it was measured.
        self.load_avg = load_avg
        #: True when load_avg was above half the cores: the throughput is what was free, not what the device has.
        self.busy = busy
        self.ram_total_mb = ram_total_mb
        #: MemAvailable when it was read: what a training run could take without pushing anything out.
        self.ram_available_mb = ram_available_mb
        #: Link speed of the fastest wired interface that is up, Mbit/s (0 = unknown or wireless only).
        self.nic_mbps = nic_mbps
        #: The GPUs as `pol resources accelerators` read them, with the verdict of the backend chosen
        #: ([{pci, vendor, deviceId, memoryMb?, tflops?, backend, verdict}]).
        self.accelerators_json = accelerators_json
        #: The PyTorch backend recommended for this device (cu130 | cu126 | rocm | xpu | cpu).
        self.torch_backend = torch_backend
        self.observed_at = observed_at
        #: False: a reading, never a seeded assumption.
        self.is_prior = is_prior
        self.notes = notes
