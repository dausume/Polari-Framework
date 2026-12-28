"""
@module resources.compute_basis

AI capacity per device and of the isle (aic-1): the index of the row class and the three analyses that fill and
read it.

  NodeComputeReading           what one device can do for AI, as last measured there (CPU GFLOP/s, memory, GPUs,
                               PyTorch backend, network link)
  resources-compute-record     a reading taken on a device -> its NodeComputeReading row
  resources-compute-list       the rows as they stand
  AcceleratorBenchmark         what one device ACHIEVED under PyTorch (torch-engines /benchmark), measured (aic-8)
  resources-ai-capacity        the core AI maximum (one computer alone) and the cluster equivalent (replicated and
                               sharded), from the rows

@consumers
  - polariServer.defClassList (auto-CRUDE + persistence)
  - resources.custom.ai_capacity (the analyses and the model)
  - polari-cli scripts/resources.sh (`pol resources compute`, `pol resources ai-capacity`)
"""
from resources.objects.inventory.NodeComputeReading import NodeComputeReading  # noqa: F401
from resources.objects.inventory.ComputeOffer import ComputeOffer  # noqa: F401,E402  (aic-4: rent or buy)
from resources.objects.inventory.TrainingPlan import TrainingPlan  # noqa: F401,E402  (aic-6: training plans)
from resources.objects.inventory.AcceleratorBenchmark import AcceleratorBenchmark  # noqa: F401,E402  (aic-8: measured rates)
