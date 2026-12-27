"""
@module resources.compute_offers_seed

Rent or buy (aic-4): the ComputeOffer rows read so far, and the two analyses as AnalysisDefinition rows with one-call
solutions (the tools_seed shape), so the CLI runs them through /executeSolutionStepped and no route is hand-written.

  resources-compute-offers   -> solution resources-run-compute-offers   (custom/compute_offers.offers_listed)
  resources-compute-compare  -> solution resources-run-compute-compare  (custom/compute_offers.compare_offers)

The seeded offers are readings with their sources: rentals from MICROFACTORY_CONFIG_PLAN (read 2026-12-23 from the
providers' pages), purchases read 2026-12-27. `verified` False marks a figure derived or unconfirmed.
"""
import json

from resources.tools_seed import _solution

SEED_COMPUTE_OFFERS = [
    dict(name='hetzner-gex45', kind='rent_monthly', provider='Hetzner', title='Hetzner GEX45 dedicated server (HEL1)',
         currency='EUR', price=214.0, setup_fee=209.0, gpu_name='NVIDIA RTX PRO 4000 Blackwell SFF', gpus=1,
         memory_gb=24.0, tflops_bf16=0.0, mem_gbps=432.0, power_w=0.0, source='hetzner.com GEX45 page (excl. VAT; '
         'no minimum term) via MICROFACTORY_CONFIG_PLAN; GPU bandwidth from the Puget Systems listing', read_on='2026-12-23',
         verified=True, notes='i5-13500 (20 threads), 64 GB RAM; CUDA; renewable (hydro guarantee of origin 2025-2026). '
                             'FP16 TFLOP/s not stated by NVIDIA\'s pages read: training ceiling not computed.'),
    dict(name='featherless-mi325x-runjob', kind='rent_hourly', provider='Featherless', title='Featherless GPU Cloud Run Job, 1 GPU',
         currency='USD', price=2.59, gpu_name='AMD Instinct MI325X', gpus=1, memory_gb=256.0, tflops_bf16=1307.4,
         mem_gbps=6000.0, prepaid=True, source='featherless GPU Cloud pricing (beta, 2026-11-22, re-read 2026-12-23) via '
         'MICROFACTORY_CONFIG_PLAN; specs AMD MI325X datasheet', read_on='2026-12-23', verified=True,
         notes='ROCm PyTorch; stops at 24 h; credit set aside for the full time limit; CPU cores per node unknown.'),
    dict(name='featherless-mi325x-instance', kind='rent_hourly', provider='Featherless', title='Featherless GPU Cloud instance, 1 GPU',
         currency='USD', price=3.29, gpu_name='AMD Instinct MI325X', gpus=1, memory_gb=256.0, tflops_bf16=1307.4,
         mem_gbps=6000.0, prepaid=True, source='as featherless-mi325x-runjob', read_on='2026-12-23', verified=True,
         notes='bills while running, idle or not: stop it when idle.'),
    dict(name='buy-rtx-3090-used', kind='buy', provider='used market (eBay)', title='NVIDIA RTX 3090 24 GB, used',
         currency='USD', price=1650.0, gpu_name='NVIDIA GeForce RTX 3090', memory_gb=24.0, tflops_bf16=71.0,
         mem_gbps=936.0, power_w=350.0, needs_host=True,
         host_note='full-height, 2-3 slot, 2x 8-pin, a 750 W+ supply: not our small-form-factor boxes',
         source='used-price trackers Dec 2026 (pcprice.watch median sold $1,608; gpusold.com about $1,700); specs '
                'NVIDIA GA102 whitepaper (FP16 tensor, FP32 accumulate, dense) as remembered', read_on='2026-12-27',
         verified=False, notes='price from third-party trackers; TFLOP/s from memory of the whitepaper, confirm.'),
    dict(name='buy-arc-pro-b60', kind='buy', provider='Newegg (ASRock)', title='Intel Arc Pro B60 24 GB',
         currency='USD', price=659.99, gpu_name='Intel Arc Pro B60', memory_gb=24.0, tflops_bf16=98.5,
         mem_gbps=456.0, power_w=200.0, needs_host=True, host_note='full-height card, 120-200 W with an 8-pin: check the box',
         source='Intel Arc Pro B60 datasheet (24 GB, 456 GB/s, 197 peak INT8 TOPS, 120-200 W TBP); Newegg listing',
         read_on='2026-12-27', verified=False,
         notes='XPU backend (Battlemage). BF16 derived as half the INT8 TOPS on XMX: confirm.'),
    dict(name='buy-rtx-5060-ti-16gb', kind='buy', provider='retail', title='NVIDIA RTX 5060 Ti 16 GB',
         currency='USD', price=698.0, gpu_name='NVIDIA GeForce RTX 5060 Ti 16GB', memory_gb=16.0, tflops_bf16=0.0,
         mem_gbps=448.0, power_w=180.0, needs_host=True, host_note='full-height, 8-pin power: check the box',
         source='TechSpot specs and price tracker (448 GB/s, 180 W; $698 on 2026-06-15, launch $429)',
         read_on='2026-12-27', verified=False, notes='the price is a June 2026 snapshot: re-read. FP16 TFLOP/s not read.'),
    dict(name='buy-rtx-pro-4000-sff', kind='buy', provider='retail', title='NVIDIA RTX PRO 4000 Blackwell SFF 24 GB',
         currency='USD', price=1500.0, gpu_name='NVIDIA RTX PRO 4000 Blackwell SFF', memory_gb=24.0, tflops_bf16=0.0,
         mem_gbps=432.0, power_w=70.0, needs_host=False, fits_sff=True,
         source='heise (recommended $1,500; 70 W, slot powered, low profile, PCIe 5.0 x8); Puget Systems (24 GB, 432 GB/s)',
         read_on='2026-12-27', verified=True,
         notes='the GPU of the Hetzner GEX45. Low profile + 70 W: may go in a small-form-factor box with a free x16 slot '
               '(check the box). FP16 TFLOP/s not stated in the pages read.'),
]

_ANALYSES = (
    ('resources-compute-offers', 'offers_listed', {}, 'The ComputeOffer rows (rentals and purchases), with sources. Reads only.'),
    ('resources-compute-compare', 'compare_offers',
     {'months': 'Horizon in months (default 12)',
      'hours_per_month': 'The need as GPU-busy hours a month (or give work_pflop)',
      'work_pflop': 'The need as total compute, PFLOP (hours per offer = work / its TFLOP/s x mfu)',
      'need_memory_gb': 'GPU memory the work needs (default 0 = any)',
      'kwh_price': 'Electricity, USD per kWh (default 0.15: set your tariff)',
      'usd_per_eur': 'EUR to USD (default 1.10: set it)',
      'resale_fraction': 'Fraction of a purchase recovered at the end (default 0)',
      'mfu': 'Fraction of stated TFLOP/s achieved (default 0.4)',
      'quant': 'For what an offer adds when running a model: bf16 | int8 | int4',
      'min_tokens_per_s': 'For what an offer adds when running a model (default 5)',
      'train_days': 'For what an offer adds when training (default 7)'},
     'Every ComputeOffer against a stated need: does it meet it, its cost over the horizon (USD), what it adds by '
     'ai_capacity\'s rules, whether it fits the fixed-budget rule, and where each purchase pays off against each '
     'rental. Reads only; estimates from the rows\' sources, not quotes.'),
)


def _analysis(name, fn, params, description):
    return dict(name=name, domain='resources', callable_ref='resources.custom.compute_offers:' + fn,
                description=description, params_json=json.dumps(params), enabled=True, is_prior=False,
                provenance_id='resources-compute-offers-v1', notes='Reads ComputeOffer rows only.')


SEED_RESOURCES_OFFER_ANALYSES = [_analysis(n, fn, p, d) for n, fn, p, d in _ANALYSES]
SEED_RESOURCES_OFFER_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES]
