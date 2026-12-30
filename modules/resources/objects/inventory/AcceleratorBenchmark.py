"""
@module resources.objects.inventory.AcceleratorBenchmark

Row class AcceleratorBenchmark of the resources module, one class per file (aic-8). The class docstring below is
the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class AcceleratorBenchmark(treeObject):
    """WHAT ONE DEVICE ACHIEVED UNDER PYTORCH, MEASURED (the torch-engines worker's POST /benchmark, recorded with
    `pol resources benchmark --record <node>`): matrix TFLOP/s, copy and decode GB/s, a real training step (ATU an
    hour) and the fine-tune shape (AFTU an hour), on its GPU or its CPU. One row per device and target (a new run
    replaces the old). A training plan on substrate_kind 'benchmark' reads its rates from here, so its ATU / AFTU /
    AIU are MEASURED, not a published or prior efficiency times a peak.

    The benchmark is MLP-only (no attention) and its fine-tune is LoRA-shaped (no 4-bit dequantisation): the notes
    carry both, and the plan says so."""

    @treeObjectInit
    def __init__(self, name: str = '', node_name: str = '', target: str = 'accelerator', device_name: str = '',
                 backend: str = '', torch_version: str = '', dtype: str = '', size: str = '', memory_gb: float = 0.0,
                 matmul_tflops: float = 0.0, copy_gbps: float = 0.0, decode_gbps: float = 0.0,
                 train_params: int = 0, train_tflops: float = 0.0, train_efficiency_vs_matmul: float = 0.0,
                 atu_per_hour: float = 0.0, aftu_per_hour: float = 0.0, aftu_per_atu: float = 0.0,
                 aiu_per_hour: float = 0.0, observed_at: str = '', is_prior: bool = False, notes: str = '',
                 manager=None):
        #: '<node>:<target>' (unique key: one run per device and target).
        self.name = name
        #: PolariNodeMachine name of the device it ran on.
        self.node_name = node_name
        #: accelerator | cpu
        self.target = target
        #: What torch called the device (a GPU's name, or 'cpu').
        self.device_name = device_name
        #: The image's TORCH_BACKEND: cu130 | cu126 | rocm | xpu | cpu.
        self.backend = backend
        self.torch_version = torch_version
        self.dtype = dtype
        self.size = size
        #: The accelerator's total memory, GB (0 on the CPU: the node's reading says its RAM).
        self.memory_gb = memory_gb
        self.matmul_tflops = matmul_tflops
        self.copy_gbps = copy_gbps
        #: The bandwidth decoding gets (a weight matrix times one vector).
        self.decode_gbps = decode_gbps
        self.train_params = train_params
        self.train_tflops = train_tflops
        self.train_efficiency_vs_matmul = train_efficiency_vs_matmul
        #: MEASURED units an hour.
        self.atu_per_hour = atu_per_hour
        self.aftu_per_hour = aftu_per_hour
        self.aftu_per_atu = aftu_per_atu
        self.aiu_per_hour = aiu_per_hour
        self.observed_at = observed_at
        self.is_prior = is_prior
        self.notes = notes
