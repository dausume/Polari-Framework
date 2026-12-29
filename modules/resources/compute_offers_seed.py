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
    dict(name='hetzner-gex45', backend='cuda', kind='rent_monthly', provider='Hetzner', title='Hetzner GEX45 dedicated server (HEL1)',
         currency='EUR', price=214.0, setup_fee=209.0, gpu_name='NVIDIA RTX PRO 4000 Blackwell SFF', gpus=1,
         memory_gb=24.0, tflops_bf16=96.3, mem_gbps=432.0, power_w=0.0, source='hetzner.com GEX45 page (excl. VAT; '
         'no minimum term) via MICROFACTORY_CONFIG_PLAN; GPU bandwidth from the Puget Systems listing; BF16 as '
         'buy-rtx-pro-4000-sff', read_on='2026-12-27',
         verified=False, notes='i5-13500 (20 threads), 64 GB RAM; CUDA; renewable (hydro guarantee of origin 2025-2026). '
                              'BF16 96.3 TFLOP/s DERIVED (NVIDIA: 770 AI TOPS, FP4 sparse, / 8; was 47.9, an FP32 figure).'),
    dict(name='featherless-mi325x-runjob', backend='rocm', kind='rent_hourly', provider='Featherless', title='Featherless GPU Cloud Run Job, 1 GPU',
         currency='USD', price=2.59, gpu_name='AMD Instinct MI325X', gpus=1, memory_gb=256.0, tflops_bf16=1307.4,
         mem_gbps=6000.0, prepaid=True, source='featherless GPU Cloud pricing (beta, 2026-11-22, re-read 2026-12-23) via '
         'MICROFACTORY_CONFIG_PLAN; specs AMD MI325X datasheet', read_on='2026-12-23', verified=True,
         notes='ROCm PyTorch; stops at 24 h; credit set aside for the full time limit; CPU cores per node unknown.'),
    dict(name='featherless-mi325x-instance', backend='rocm', kind='rent_hourly', provider='Featherless', title='Featherless GPU Cloud instance, 1 GPU',
         currency='USD', price=3.29, gpu_name='AMD Instinct MI325X', gpus=1, memory_gb=256.0, tflops_bf16=1307.4,
         mem_gbps=6000.0, prepaid=True, source='as featherless-mi325x-runjob', read_on='2026-12-23', verified=True,
         notes='bills while running, idle or not: stop it when idle.'),
    dict(name='buy-rtx-3090-used', backend='cuda', kind='buy', provider='used market (eBay)', title='NVIDIA RTX 3090 24 GB, used',
         currency='USD', price=1650.0, gpu_name='NVIDIA GeForce RTX 3090', memory_gb=24.0, tflops_bf16=71.2,
         mem_gbps=936.0, power_w=350.0, needs_host=True, host_price=424.95,
         host_note='a refurbished Lenovo ThinkStation P520 (Xeon W-2135, 32 GB, 900 W: two 8-pin cables, rated 1x 295 W + 75 W; PCSP $424.95, seen 2026-12-27; Lenovo P520 power configurator v1.6): the 3090 draws 350 W, over that: power-limit it to about 290 W with nvidia-smi -pl (slower), or find the 1000 W unit (2x 320 W)',
         source='used-price trackers Dec 2026 (pcprice.watch median sold $1,608; gpusold.com about $1,700); specs '
                'NVIDIA GA102 whitepaper Appendix A and RTX Blackwell whitepaper Table 3: Peak BF16 Tensor TFLOPS with '
                'FP32 Accumulate 71.2 dense / 142.4 sparse (35.6 is its FP32 / TF32 rate)', read_on='2026-12-27',
         verified=True, notes='price from third-party trackers (used).'),
    dict(name='buy-arc-pro-b60', backend='xpu', kind='buy', provider='Newegg (ASRock)', title='Intel Arc Pro B60 24 GB',
         currency='USD', price=659.99, gpu_name='Intel Arc Pro B60', memory_gb=24.0, tflops_bf16=98.5,
         mem_gbps=456.0, power_w=200.0, needs_host=True, host_price=770.0, host_note='a new AM5 build (Ryzen 5 7500F, B650, 16 GB DDR5, 650 W, case, 1 TB): about $770 at December 2026 RAM prices (an ESTIMATE: TrueOGame 2026-10-26 part prices + PCGH 2026-12-07 RAM; Resizable BAR standard on AM5): Arc needs Resizable BAR, which the P520 and Precision 5820 lack',
         source='Intel Arc Pro B60 datasheet (24 GB, 456 GB/s, 197 peak INT8 TOPS, 120-200 W TBP); Newegg listing',
         read_on='2026-12-27', verified=False,
         notes='XPU backend (Battlemage). BF16 derived as half the INT8 TOPS on XMX: confirm.'),
    dict(name='buy-rtx-5060-ti-16gb', backend='cuda', kind='buy', provider='retail', title='NVIDIA RTX 5060 Ti 16 GB',
         currency='USD', price=698.0, gpu_name='NVIDIA GeForce RTX 5060 Ti 16GB', memory_gb=16.0, tflops_bf16=47.4,
         mem_gbps=448.0, power_w=180.0, needs_host=True, host_price=424.95, host_note='a refurbished Lenovo ThinkStation P520 (Xeon W-2135, 32 GB, 900 W: two 8-pin cables, rated 1x 295 W + 75 W; PCSP $424.95, seen 2026-12-27; Lenovo P520 power configurator v1.6)',
         source='TechSpot specs and price tracker (448 GB/s, 180 W; $698 on 2026-06-15, launch $429)',
         read_on='2026-12-27', verified=False, notes='the price is a June 2026 snapshot: re-read. BF16 47.4 TFLOP/s DERIVED: 36 SMs x 2.572 GHz x 512, the GeForce Blackwell FP32-accumulate rate per SM per clock (RTX Blackwell whitepaper: RTX 5070 61.7 = 48 x 2.512 x 512).'),
    dict(name='buy-rtx-pro-4000-sff', backend='cuda', kind='buy', provider='retail', title='NVIDIA RTX PRO 4000 Blackwell SFF 24 GB',
         currency='USD', price=1500.0, gpu_name='NVIDIA RTX PRO 4000 Blackwell SFF', memory_gb=24.0, tflops_bf16=96.3,
         mem_gbps=432.0, power_w=70.0, needs_host=False, fits_sff=True,
         source='heise (recommended $1,500; 70 W, slot powered, low profile, PCIe 5.0 x8); Puget Systems (24 GB, 432 GB/s)',
         read_on='2026-12-27', verified=False,
         notes='the GPU of the Hetzner GEX45. Low profile + 70 W: may go in a small-form-factor box with a free x16 slot '
               '(check the box). BF16 96.3 TFLOP/s DERIVED: NVIDIA lists 770 AI TOPS (FP4, sparse); / 8 gives dense '
               'BF16 with FP32 accumulate (the rule reproduces the RTX PRO whitepaper\'s 503.8 for the PRO 6000). Was 47.9: an FP32 figure.'),
    dict(name='buy-arc-pro-b50', backend='xpu', kind='buy', provider='retail', title='Intel Arc Pro B50 16 GB',
         currency='USD', price=349.0, gpu_name='Intel Arc Pro B50', memory_gb=16.0, tflops_bf16=85.0, mem_gbps=224.0,
         power_w=70.0, needs_host=False, fits_sff=True,
         source='Intel Arc Pro B50 datasheet (16 GB GDDR6, 224 GB/s, 128 XMX, 170 INT8 TOPS, 70 W slot powered); '
                'TechPowerUp ($349 SRP); ServeTheHome / StorageReview reviews (low profile, dual slot)',
         read_on='2026-12-27', verified=False,
         notes='XPU backend (Battlemage). BF16 derived as half the INT8 TOPS: confirm. Arc is known to need Resizable '
               'BAR for good performance: check the box (pol-core\'s 2014-era board has none).'),
    dict(name='buy-rtx-3060-12gb-used', backend='cuda', kind='buy', provider='used market (eBay)',
         title='NVIDIA RTX 3060 12 GB, used', currency='USD', price=290.0, gpu_name='NVIDIA GeForce RTX 3060 12GB',
         memory_gb=12.0, tflops_bf16=25.6, mem_gbps=360.0, power_w=170.0, needs_host=True, host_price=424.95,
         host_note='a refurbished Lenovo ThinkStation P520 (Xeon W-2135, 32 GB, 900 W: two 8-pin cables, rated 1x 295 W + 75 W; PCSP $424.95, seen 2026-12-27; Lenovo P520 power configurator v1.6)',
         source='Resale Prices (used eBay average $290, fair $279-301, July 2026); Tom\'s Hardware (new retail near '
                '$500, 2026); 360 GB/s; BF16 DERIVED: 28 SMs x 1.777 GHz x 512 (the GeForce Ampere FP32-accumulate rate per SM '
                'per clock: GA102 whitepaper, RTX 3070 40.6 = 46 x 1.725 x 512)',
         read_on='2026-12-27', verified=False, notes='used price from July 2026 data: re-read. TFLOP/s derived.'),
    # ---- 2026-12-28 (aic-7 rungs: 6, 8, 32, 48, 64, 96 GB). GeForce: 512 BF16 FLOP/SM/clock with FP32 accumulate;
    # RTX PRO: 1024 (NVIDIA RTX Blackwell / RTX PRO Blackwell whitepapers). Derived figures say so (verified False).
    dict(name='buy-rtx-3050-6gb', backend='cuda', kind='buy', provider='retail', title='NVIDIA RTX 3050 6 GB',
         currency='USD', price=169.0, gpu_name='NVIDIA GeForce RTX 3050 6GB', memory_gb=6.0, tflops_bf16=13.5,
         mem_gbps=168.0, power_w=70.0, needs_host=False,
         source='NVIDIA RTX 3050 spec page (18 SMs, 1.47 GHz, 70 W, no power connector); VideoCardz / Notebookcheck '
                '(14 Gbps x 96-bit = 168 GB/s; $169 launch MSRP); TechPowerUp (low-profile cards exist)',
         read_on='2026-12-28', verified=False,
         notes='BF16 DERIVED: 18 x 1.47 x 512. Slot powered; low-profile versions (Gigabyte, MSI) may fit a small box. '
               'The laptop / entry 6 GB rung.'),
    dict(name='buy-rtx-5060-8gb', backend='cuda', kind='buy', provider='retail', title='NVIDIA RTX 5060 8 GB',
         currency='USD', price=299.0, gpu_name='NVIDIA GeForce RTX 5060', memory_gb=8.0, tflops_bf16=38.4,
         mem_gbps=448.0, power_w=145.0, needs_host=True, host_price=424.95, host_note='a refurbished Lenovo ThinkStation P520 (Xeon W-2135, 32 GB, 900 W: two 8-pin cables, rated 1x 295 W + 75 W; PCSP $424.95, seen 2026-12-27; Lenovo P520 power configurator v1.6)',
         source='NVIDIA RTX 5060 family spec page (30 SMs, 2.50 GHz, 614 AI TOPS, 145 W); TechSpot review (448 GB/s, '
                '$299 launch MSRP)', read_on='2026-12-28', verified=False,
         notes='BF16 DERIVED: 30 x 2.497 x 512 (= 614 AI TOPS / 16). The 8 GB rung.'),
    dict(name='buy-rtx-5090', backend='cuda', kind='buy', provider='retail (Amazon)', title='NVIDIA RTX 5090 32 GB',
         currency='USD', price=7289.0, gpu_name='NVIDIA GeForce RTX 5090', memory_gb=32.0, tflops_bf16=209.5,
         mem_gbps=1792.0, power_w=575.0, needs_host=True, host_note='575 W, one 16-pin, a 1000 W+ supply',
         source='NVIDIA RTX Blackwell whitepaper Table 3 (209.5 dense BF16 FP32-accumulate, 1792 GB/s, 575 W); '
                'originalpricing.com (cheapest new $7,289, 2026-12-15; $1,999 launch MSRP, PC Gamer)',
         read_on='2026-12-28', verified=True, notes='priced at the street price seen, not the MSRP nobody sells at.'),
    dict(name='buy-radeon-ai-pro-r9700', backend='rocm', kind='buy', provider='retail', title='AMD Radeon AI PRO R9700 32 GB',
         currency='USD', price=1299.0, gpu_name='AMD Radeon AI PRO R9700', memory_gb=32.0, tflops_bf16=191.4,
         mem_gbps=640.0, power_w=300.0, needs_host=True, host_price=424.95, host_note='a refurbished Lenovo ThinkStation P520 (Xeon W-2135, 32 GB, 900 W: two 8-pin cables, rated 1x 295 W + 75 W; PCSP $424.95, seen 2026-12-27; Lenovo P520 power configurator v1.6): 300 W on a 12V-2x6 plug, by an adapter from the two 8-pin, at the edge of the rating',
         source='ServeTheHome review (64 CUs, 2.92 GHz, 640 GB/s, FP8 382.7 dense, 300 W); Wccftech (191.4); '
                'HotHardware ($1,299 launch); AMD ROCm Linux requirements (gfx1201 listed)',
         read_on='2026-12-28', verified=False,
         notes='BF16 DERIVED: 64 x 2.92 x 1024 (RDNA4), = FP8 dense / 2. ROCm on Linux. 32 GB at a fifth of the 5090.'),
    dict(name='buy-radeon-pro-w7900-ds', backend='rocm', kind='buy', provider='retail',
         title='AMD Radeon PRO W7900 Dual Slot 48 GB', currency='USD', price=3499.0, gpu_name='AMD Radeon PRO W7900',
         memory_gb=48.0, tflops_bf16=122.6, mem_gbps=864.0, power_w=295.0, needs_host=True, host_price=424.95,
         host_note='a refurbished Lenovo ThinkStation P520 (Xeon W-2135, 32 GB, 900 W: two 8-pin cables, rated 1x 295 W + 75 W; PCSP $424.95, seen 2026-12-27; Lenovo P520 power configurator v1.6): 295 W, exactly the rating', source='Gigabyte W7900 page (122.64 peak FP16, 864 GB/s); Tom\'s Hardware '
         '(Dual Slot $3,499); AMD ROCm Linux requirements (gfx1100)', read_on='2026-12-28', verified=False,
         notes='BF16 DERIVED: 96 x 2.495 x 512 (RDNA3 WMMA), matching AMD\'s peak FP16. ROCm on Linux.'),
    dict(name='buy-rtx-pro-5000-48gb', backend='cuda', kind='buy', provider='retail (Connection)',
         title='NVIDIA RTX PRO 5000 Blackwell 48 GB', currency='USD', price=4569.0, gpu_name='NVIDIA RTX PRO 5000 Blackwell',
         memory_gb=48.0, tflops_bf16=258.0, mem_gbps=1344.0, power_w=300.0, needs_host=True, host_price=424.95,
         host_note='a refurbished Lenovo ThinkStation P520 (Xeon W-2135, 32 GB, 900 W: two 8-pin cables, rated 1x 295 W + 75 W; PCSP $424.95, seen 2026-12-27; Lenovo P520 power configurator v1.6): 300 W on a 16-pin, by an adapter from the two 8-pin, at the edge of the rating',
         source='NVIDIA RTX PRO 5000 datasheet (2,064 AI TOPS, 1,344 GB/s, 300 W); a Connection listing at launch ($4,569)',
         read_on='2026-12-28', verified=False, notes='BF16 DERIVED: 2,064 AI TOPS / 8. A 72 GB version is also sold.'),
    dict(name='buy-framework-desktop-395-64gb', backend='rocm', kind='buy', provider='Framework',
         title='Framework Desktop, Ryzen AI Max+ 395, 64 GB unified', currency='USD', price=1959.0,
         gpu_name='AMD Radeon 8060S (Ryzen AI Max+ 395)', memory_gb=64.0, tflops_bf16=59.4, mem_gbps=256.0,
         power_w=120.0, needs_host=False,
         source='Framework configurator (DIY board 64 GB $1,959, 128 GB $3,449, 2026-12-28, out of stock); Framework '
                'Desktop page (256-bit LPDDR5X, 40 CUs); AMD ROCm RDNA3.5 guide (GPU share of RAM set by amd-ttm)',
         read_on='2026-12-28', verified=False,
         notes='a whole computer (Mini-ITX). UNIFIED memory: by default the GPU gets about half; amd-ttm raises it '
               '(most of 64 GB). BF16 DERIVED and a guess: 40 x 2.9 GHz (clock remembered) x 512; 256 GB/s from 8000 '
               'MT/s (273 at 8533). Power not verified (45-120 W configurable). ROCm on Ubuntu only.'),
    dict(name='buy-rtx-pro-6000-96gb', backend='cuda', kind='buy', provider='retail (Connection)',
         title='NVIDIA RTX PRO 6000 Blackwell Workstation 96 GB', currency='USD', price=8565.0,
         gpu_name='NVIDIA RTX PRO 6000 Blackwell', memory_gb=96.0, tflops_bf16=503.8, mem_gbps=1792.0, power_w=600.0,
         needs_host=True, host_note='600 W, 2-slot flow-through, one 16-pin, a 1200 W+ supply',
         source='NVIDIA RTX PRO Blackwell whitepaper Table 4 (503.8 dense BF16 FP32-accumulate, 1792 GB/s, 600 W); '
                'Tom\'s Hardware ($8,565 Connection listing, 2025)', read_on='2026-12-28', verified=False,
         notes='the price is a 2025 listing: Igor\'s Lab later reported $16,000 on NVIDIA\'s store. Re-read.'),
]

_ANALYSES = (
    ('resources-compute-offers', 'offers_listed', {}, 'The ComputeOffer rows (rentals and purchases), with sources. Reads only.'),
    ('resources-compute-compare', 'compare_offers',
     {'months': 'Horizon in months (default 12)',
      'hours_per_month': 'The need as busy hours a month (or one of train_params / atu / work_pflop)',
      'train_params': 'The need as a model to train, in parameters (with train_tokens)',
      'train_tokens': 'Tokens for train_params (default 20 per parameter: compute-optimal)',
      'atu': 'The need as a training job in ATU (1 ATU = 1e18 parameter-tokens)',
      'work_pflop': 'The need as PFLOP of model work (1 ATU = 6000 PFLOP)',
      'stack': 'tuned (best published, the default) | stock (untuned public PyTorch)',
      'headroom': 'Usable fraction of memory (default 0.7)',
      'need_memory_gb': 'GPU memory the work needs (default 0 = any)',
      'kwh_price': 'Electricity, USD per kWh (default 0.15: set your tariff)',
      'usd_per_eur': 'EUR to USD (default 1.10: set it)',
      'resale_fraction': 'Fraction of a purchase recovered at the end (default 0)',
      'train_days': 'For the compute-optimal model an offer trains in that many days (default 7)'},
     'Every ComputeOffer against a stated need: does it meet it, its cost over the horizon (USD), what it adds in AI units (ATU, AIU) and parameters, whether it fits the fixed-budget rule, and where each purchase pays off against each '
     'rental. Reads only; estimates from the rows\' sources, not quotes.'),
)


def _analysis(name, fn, params, description):
    return dict(name=name, domain='resources', callable_ref='resources.custom.compute_offers:' + fn,
                description=description, params_json=json.dumps(params), enabled=True, is_prior=False,
                provenance_id='resources-compute-offers-v1', notes='Reads ComputeOffer rows only.')


SEED_RESOURCES_OFFER_ANALYSES = [_analysis(n, fn, p, d) for n, fn, p, d in _ANALYSES]
SEED_RESOURCES_OFFER_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES]


# ---------------------------------------------------------------- training plans (aic-6)
SEED_TRAINING_PLANS = [
    dict(name='example-100m-from-scratch', model_name='a 100M dense transformer, from scratch',
         params=1e8, tokens=0.0, tokens_per_param=20.0, substrate_kind='offer', substrate='featherless-mi325x-runjob',
         stack='tuned', buffer=1.2, is_prior=True,
         notes='An example to copy: change the model, the size and the substrate, then run resources-training-plan.'),
    dict(name='example-1b-four-used-3090s', model_name='a 1B dense transformer, from scratch, on four used 3090s',
         params=1e9, tokens=0.0, tokens_per_param=20.0, substrate_kind='offer', substrate='buy-rtx-3090-used',
         count=4, link_gbps=10.0, sync_every=8, stack='tuned', buffer=1.2, is_prior=True,
         notes='The trade-off example (2026-12-28): just past the 14-day line, so practical-slow; evaluate it to see '
               'what is faster, cheaper, or both (two R9700s are a little faster for under half the cost).'),
] + [dict(name=n, model_name=m, params=pp, tokens=0.0, tokens_per_param=20.0, substrate_kind=k, substrate=sub,
          stack='tuned', buffer=1.2, practical_days=pd, is_prior=True, notes='STANDARD TIER (the user, 2026-12-28): ' + nt)
     for n, m, pp, k, sub, pd, nt in (
    # The self-hosted tiers, each the plan that shows it. Verdicts come from the estimate, never from these notes.
    ('tier-1m-any-computer', 'a 1M model, from scratch', 1e6, 'isle', '', 14.0,
     '1M: any computer, or a few normal ones clustered, whatever they are.'),
    ('tier-10m-any-computer', 'a 10M model, from scratch', 1e7, 'isle', '', 14.0,
     '10M: any computer, or a few normal ones clustered, whatever they are.'),
    ('tier-100m-clustered-computers', 'a 100M model, from scratch', 1e8, 'isle', '', 14.0,
     '100M on a few normal computers clustered: feasible, but impractical (weeks to months).'),
    ('tier-100m-one-gpu', 'a 100M model, from scratch', 1e8, 'offer', 'buy-rtx-3060-12gb-used', 14.0,
     '100M on ONE GPU of 6 GB or more: practical (about a day to three); here a used 12 GB RTX 3060.'),
    ('tier-500m-one-24gb-gpu', 'a 500M model, from scratch', 5e8, 'offer', 'buy-rtx-3090-used', 30.0,
     '500M: one 12 GB+ GPU holds it, a 24 GB card trains it in about two weeks (judged at 30 practical days); here '
     'a used RTX 3090. GPUs that do: NVIDIA (CUDA), AMD Radeon PRO / AI PRO (ROCm), Intel Arc Pro (XPU).'),
    ('tier-1b-one-32gb-gpu', 'a 1B model, from scratch', 1e9, 'offer', 'buy-radeon-ai-pro-r9700', 30.0,
     '1B: one 32 GB+ card, about a month (here the $1,299 Radeon AI PRO R9700); a home cluster of consumer cards '
     'is not practical (the network eats the step); or rent.'),
    ('tier-1b-rented', 'a 1B model, from scratch', 1e9, 'offer', 'featherless-mi325x-runjob', 14.0,
     '1B rented by the hour on one MI325X: about four days, in runs that stop at 24 h (checkpoint and resume).'),
    ('tier-7b-finetune-24gb', 'fine-tune a pretrained 7B (QLoRA)', 7e9, 'offer', 'buy-rtx-3090-used', 14.0,
     'Past 1B, self-hosted means FINE-TUNING a pretrained model: 7B on one 24 GB card (training 7B from scratch '
     'is infeasible there, and the plan says so).'),
)]

_PLAN_FIELDS = {'params': 'Parameters to train', 'tokens': 'Tokens (0 = tokens_per_param x params)',
                'tokens_per_param': 'Default 20 (compute-optimal)', 'substrate_kind': 'offer | node | isle | benchmark | cluster',
                'substrate': 'ComputeOffer name, node name, benchmark <node>, or cluster members: offer:a*2, benchmark:box, ...', 'stack': 'tuned | stock',
                'buffer': 'Multiplier on the bare minimum (default 1.2)', 'headroom': 'Usable memory fraction (0.7)',
                'max_days': 'Deadline in days (0 = none)', 'max_usd': 'Money limit (0 = none)',
                'practical_days': 'Past this many days of continuous running = impractical, still feasible (14)',
                'kwh_price': 'USD per kWh (0.15)', 'usd_per_eur': 'EUR to USD (1.10)', 'model_name': 'What it is',
                'run_substrate_kind': 'Where it runs: offer | node | isle (blank = where it trains)',
                'run_substrate': 'The run ComputeOffer or node name', 'min_tokens_per_s': 'Slowest acceptable decoding (5)',
                'finetune_tokens': 'Tokens to fine-tune a pretrained model of this size on, QLoRA (100M)',
                'count': 'A cluster of this many copies of the substrate (1)', 'link_gbps': 'The network between them, Gb/s (1)',
                'step_tokens': 'Tokens an optimiser step, data parallel (524288)',
                'micro_tokens': 'Tokens a micro-batch a member, sharded (16384)',
                'sync_every': 'Steps between syncs: 1 = data parallel, > 1 = local SGD (1)',
                'link_efficiency': 'Share of the link a collective gets (0.9; measure with the torch worker /collective)'}
_PLAN_ANALYSES = (
    ('resources-training-plan', 'plan_training', dict({'plan': 'A saved TrainingPlan name (or give the fields)'}, **_PLAN_FIELDS),
     'Estimate one training plan on its substrate in AI units: the job\'s ATU with the buffer, the time, the cost, and '
     'whether it is feasible at all (given any time) and, apart from that, practical (within practical_days '
     'and the limits); and the same two questions for RUNNING it (AIU) where it is meant to run, and for FINE-TUNING a '
     'pretrained model of that size (QLoRA).'),
    ('resources-training-plans', 'training_plans', {}, 'Estimate every saved TrainingPlan. Reads only.'),
    ('resources-memory-rungs', 'memory_rungs',
     {'rungs': 'GPU memory rungs, GB, comma-separated (6,8,12,16,24,32,48,64,96)',
      'models': 'Model sizes, params, comma-separated (1e6 ... 7e10)', 'headroom': 'Usable fraction (0.7)',
      'tflops': 'A peak BF16 TFLOP/s to judge practicality (blank = feasibility only)',
      'gbps': 'Memory bandwidth GB/s to judge running speed', 'backend': 'cuda | rocm | xpu | cpu',
      'stack': 'tuned | stock', 'buffer': '1.2', 'practical_days': '14', 'finetune_tokens': '1e8',
      'min_tokens_per_s': '5', 'count': 'cards per rung (1)', 'link_gbps': 'network between them, Gb/s (1)',
      'step_tokens': '524288', 'micro_tokens': '16384', 'sync_every': '1 (> 1 = local SGD)'},
     'THE MEMORY LADDER: per GPU memory rung (6 to 96 GB), what can be trained from scratch, fine-tuned and run, as three '
     'feasible / practical verdicts per model size, and the cards on record at that rung. Reads only.'),
    ('resources-training-plan-evaluate', 'evaluate_plan', {'plan': 'A saved TrainingPlan name'},
     'Evaluate a saved plan and KEEP the answer as rows for the page: its TrainingPlanEvaluation (train / fine-tune / '
     'run verdicts, time, cost, the trade-off in words) and, when it is not plainly practical, one TrainingPlanOption '
     'per point of its time-cost trade-off.'),
    ('resources-training-plan-record', 'record_training_plan', dict({'name': 'The plan\'s name'}, **_PLAN_FIELDS),
     'Save (or update) a TrainingPlan row, then estimate it.'),
)


def _plan_analysis(name, fn, params, description):
    mod = 'plan_evaluation' if fn.startswith('evaluate_') else 'training_plan'
    return dict(name=name, domain='resources', callable_ref='resources.custom.%s:%s' % (mod, fn),
                description=description, params_json=json.dumps(params), enabled=True, is_prior=False,
                provenance_id='resources-training-plan-v1', notes='aic-6')


SEED_RESOURCES_PLAN_ANALYSES = [_plan_analysis(n, fn, p, d) for n, fn, p, d in _PLAN_ANALYSES]
SEED_RESOURCES_PLAN_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _PLAN_ANALYSES]
