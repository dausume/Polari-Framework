"""
@module resources.objects.inventory.ComputeOffer

Row class ComputeOffer of the resources module, one class per file (aic-4). The class docstring below is the
explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ComputeOffer(treeObject):
    """ONE WAY TO GET MORE AI COMPUTE THAN THE ISLE HAS: a rental (by the hour, prepaid or not, or by the month) or a
    purchase (a GPU card, and the host it needs when it cannot go in a box we have). resources-compute-compare puts
    every offer against a stated need: does it meet it, what it costs over the horizon, what it would add by
    ai_capacity's rules, and where buying pays off against renting.

    Every price and spec names its `source` and the day it was `read_on`; a figure derived or remembered rather than
    read from the maker's or seller's page has `verified` false. Prices move: a row is a reading, re-read it before
    buying. Anyone can add a row (auto-CRUD); the seeded ones are the offers read on 2026-12-23 / 2026-12-27."""

    @treeObjectInit
    def __init__(self, name: str = '', kind: str = 'buy', provider: str = '', title: str = '', currency: str = 'USD',
                 price: float = 0.0, setup_fee: float = 0.0, gpu_name: str = '', gpus: int = 1,
                 backend: str = '', memory_gb: float = 0.0, tflops_bf16: float = 0.0, mem_gbps: float = 0.0, train_efficiency: float = 0.0,
                 bw_efficiency: float = 0.0, efficiency_source: str = '', power_w: float = 0.0,
                 needs_host: bool = False, host_price: float = 0.0, host_note: str = '', prepaid: bool = False,
                 fits_sff: bool = False, source: str = '', read_on: str = '', verified: bool = False,
                 is_prior: bool = True, notes: str = '', manager=None):
        #: unique key, e.g. 'hetzner-gex45', 'buy-rtx-3090-used'.
        self.name = name
        #: rent_hourly | rent_monthly | buy  (compute_offers.KINDS)
        self.kind = kind
        self.provider = provider
        self.title = title
        #: USD | EUR
        self.currency = currency
        #: rent_hourly: per GPU-hour; rent_monthly: per month; buy: the card.
        self.price = price
        #: rent_monthly: one-time setup fee.
        self.setup_fee = setup_fee
        self.gpu_name = gpu_name
        self.gpus = gpus
        #: cuda | rocm | xpu | cpu | asic: the software stack it trains on (ai_units.STACKS gives its achieved
        #: efficiency, unless train_efficiency states a measured or published one).
        self.backend = backend
        #: GPU memory per GPU, GB.
        self.memory_gb = memory_gb
        #: Peak dense BF16 tensor TFLOP/s per GPU, FP32 accumulate (the mixed-precision training rate) (0 = not stated: the offer cannot be timed for work, nor its training
        #: ceiling computed).
        self.tflops_bf16 = tflops_bf16
        #: GPU memory bandwidth, GB/s (running a model is bound by it).
        self.mem_gbps = mem_gbps
        #: Achieved fraction of tflops_bf16 when training (0 = the backend's figure). REQUIRED for an ASIC: without
        #: it the ASIC's ATU rate is unknown, never guessed.
        self.train_efficiency = train_efficiency
        #: Achieved fraction of mem_gbps when decoding (0 = the backend's figure).
        self.bw_efficiency = bw_efficiency
        #: Where train_efficiency / bw_efficiency come from (a benchmark run or a publication).
        self.efficiency_source = efficiency_source
        #: Board power, W (buy: the electricity it costs while working).
        self.power_w = power_w
        #: buy: True when no box we have can take the card (size, power connector, power supply).
        self.needs_host = needs_host
        #: buy: the host's price when needs_host (0 = not priced yet: the offer is then not counted as meeting a need).
        self.host_price = host_price
        self.host_note = host_note
        #: rent_hourly: True when billed from prepaid credit whose amount we set (fits the budget rule).
        self.prepaid = prepaid
        #: buy: low profile and slot powered, so it may go in our small-form-factor boxes (check the box's slot).
        self.fits_sff = fits_sff
        self.source = source
        #: ISO day the price and specs were read.
        self.read_on = read_on
        self.verified = verified
        self.is_prior = is_prior
        self.notes = notes
