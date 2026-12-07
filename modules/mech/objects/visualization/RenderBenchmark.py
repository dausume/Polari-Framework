"""Measurements for the exact configuration fingerprint and device. End-to-end realtime p95 includes full-fidelity solver work when motion_source is simulation."""
from objectTreeDecorators import treeObject, treeObjectInit


class RenderBenchmark(treeObject):
    @treeObjectInit
    def __init__(self, name='',
                 session_ref='',
                 configuration_sha256='',
                 resource_ref='',
                 observed_at='',
                 frame_count=0,
                 realtime_p95_ms=-1.0,
                 render_seconds_per_frame=-1.0,
                 simulation_seconds_per_step=-1.0,
                 peak_ram_mib=-1.0,
                 peak_gpu_mib=-1.0,
                 bytes_per_image=-1.0,
                 playback_p95_ms=-1.0,
                 playback_peak_ram_mib=-1.0,
                 playback_peak_gpu_mib=-1.0,
                 context_losses=0, manager=None):
        self.name = name
        self.session_ref = session_ref
        self.configuration_sha256 = configuration_sha256
        self.resource_ref = resource_ref
        self.observed_at = observed_at
        self.frame_count = frame_count
        self.realtime_p95_ms = realtime_p95_ms
        self.render_seconds_per_frame = render_seconds_per_frame
        self.simulation_seconds_per_step = simulation_seconds_per_step
        self.peak_ram_mib = peak_ram_mib
        self.peak_gpu_mib = peak_gpu_mib
        self.bytes_per_image = bytes_per_image
        self.playback_p95_ms = playback_p95_ms
        self.playback_peak_ram_mib = playback_peak_ram_mib
        self.playback_peak_gpu_mib = playback_peak_gpu_mib
        self.context_losses = context_losses
