"""
@module resources.custom.ai_units

AI units (aic-5): deterministic measures of AI work, the same on a CPU, a GPU of any vendor, or an ASIC, and in
terms of the parameters being trained or run. A unit is a fixed quantity of MODEL WORK, never a time and never a
property of hardware; hardware only differs in how many units an hour it delivers, which is computed the same way for
every kind of compute from recorded numbers (no randomness, no lookup at answer time). UNITS_VERSION names this
definition so figures stay comparable across time.

  ATU  AI Training Unit   10^18 PARAMETER-TOKENS of dense training: P parameters trained on T tokens is P*T/1e18 ATU
                          (1B params x 1B tokens = 1 ATU; 100M x 10B = 1 ATU; 7B x 143M = 1 ATU). At the 6
                          FLOPs-per-parameter-per-token rule (Kaplan et al. 2020) one ATU is 6e18 FLOP of model work.
                          A COMPUTE-OPTIMAL model of P params (20 tokens per param, Hoffmann et al. 2022) costs
                          20 * (P/1e9)^2 ATU: 100M = 0.2 ATU, 1B = 20 ATU, 7B = 980 ATU.
  AFTU AI Fine-Tuning Unit
                          10^18 BASE-PARAMETER-TOKENS of QLoRA fine-tuning of a pretrained model: a P-parameter base
                          fine-tuned on T tokens is P*T/1e18 AFTU (1B x 1B tokens = 1 AFTU; 7B x 100M = 0.7 AFTU).
                          Its own unit because its own work: a frozen 4-bit base (0.75 bytes/param) with small trained
                          adapters, about 4 FLOPs per parameter-token (no weight gradients for the base), and its own
                          kernels (dequantising, small adapter matmuls), so its rate is measured apart. Until measured:
                          AFTU an hour = ATU an hour x 6/4 (a prior).
  AIU  AI Inference Unit  10^15 PARAMETER-TOKENS DECODED at int4 (4.5 bits/weight): 1M tokens from a 1B model, or 125k
                          tokens from an 8B one. Decoding reads every weight once per token, so one AIU is
                          1e15 * 0.5625 bytes of weight reads, bound by memory bandwidth.

Units are only half the answer; each device or offer also has a PARAMETER CEILING, from its memory:
  trainable params   usable memory / 16 bytes (Adam, mixed precision; ZeRO paper sec. 3.1)
  runnable params    usable memory / 0.5625 bytes (int4)
An ATU rate is delivered only on models under the trainable ceiling, an AIU rate only under the runnable one.

How many units an hour a compute delivers: its peak x its ACHIEVED efficiency on that software stack. Efficiency,
best evidence first:
  measured   our own reference benchmark run on it (torch-engines /benchmark: owed)
  published  a cited benchmark for that hardware and stack (STACKS below)
  prior      a stated assumption, flagged, for a backend with no published figure
  none       an ASIC or backend with nothing published or measured: its rate is unknown (None), never guessed
Two stacks: `tuned` (the best published result for the hardware: the OPTIMAL benchmark, the headline) and `stock`
(out-of-the-box PyTorch from the public wheels, what our worker image runs untuned).
"""
import math

UNITS_VERSION = 'atu-1/aftu-1/aiu-1 (2026-12-27)'
ATU_PARAM_TOKENS = 1.0e18
FLOPS_PER_PARAM_TOKEN_TRAIN = 6.0
ATU_FLOP = ATU_PARAM_TOKENS * FLOPS_PER_PARAM_TOKEN_TRAIN
AIU_PARAM_TOKENS = 1.0e15
INT4_BYTES_PER_PARAM = 0.5625
AIU_BYTES = AIU_PARAM_TOKENS * INT4_BYTES_PER_PARAM
TRAIN_BYTES_PER_PARAM = 16.0
TOKENS_PER_PARAM_OPTIMAL = 20.0
ATU_TEXT = '1 ATU = 1e18 parameter-tokens of training (e.g. 1B params x 1B tokens); a compute-optimal P-param model = 20(P/1B)^2 ATU'
AFTU_TEXT = '1 AFTU = 1e18 base-parameter-tokens of QLoRA fine-tuning (e.g. 1B base x 1B tokens; 7B x 100M = 0.7)'
AIU_TEXT = '1 AIU = 1e15 parameter-tokens decoded at int4 (e.g. 1M tokens from a 1B model)'
STACK_NAMES = ('tuned', 'stock')

# Training efficiency (model FLOPs achieved / stated peak dense BF16-FP16 tensor FLOP/s) per backend and stack, and
# the fraction of stated memory bandwidth achieved when decoding. 'asic' has no default: each ASIC offer states its
# own published or measured figure, or its rate is unknown.
STACKS = {
    'cuda': {
        'tuned': 0.40, 'stock': 0.35, 'bw': 0.75, 'basis': 'published',
        'source': 'tuned: Meta, The Llama 3 Herd of Models (2024), sec. 3.3.4: 38-43% BF16 MFU on H100; stock: the '
                  'public wheels carry the same cuBLAS / FlashAttention, taken a little lower; bw: llama.cpp-class '
                  'decoding at roughly 70-80% of peak bandwidth (prior)'},
    'rocm': {
        'tuned': 0.30, 'stock': 0.12, 'bw': 0.65, 'basis': 'published',
        'source': 'tuned: MLPerf Training v5.0, MI325X within 3-8% of H200 on Llama 2 70B LoRA (IEEE Spectrum; AMD '
                  'blog): about H200 throughput (989 TFLOP/s x 0.40) on a 1307 TFLOP/s peak = 0.30; stock: '
                  'SemiAnalysis, MI300X vs H100 vs H200 Part 1: Training (Dec 2024): H100 over 2.5x MI300X\'s training '
                  'TFLOP/s on public ROCm builds: 0.40 x 989 / 2.5 / 1307 = 0.12 (newer ROCm may do better); bw: prior'},
    'xpu': {
        'tuned': 0.25, 'stock': 0.15, 'bw': 0.60, 'basis': 'prior',
        'source': 'no published training-efficiency benchmark found for Intel Arc / Arc Pro (searched 2026-12-27): an '
                  'assumption, to be replaced by measuring'},
    'cpu': {
        'tuned': 0.50, 'stock': 0.50, 'bw': 1.00, 'basis': 'prior',
        'source': 'applied to the MEASURED fp32 matrix throughput (already an achieved figure): only the share of a '
                  'training step that is not matrix work is assumed; bandwidth is the measured copy itself (a floor)'},
    'asic': {
        'tuned': None, 'stock': None, 'bw': None, 'basis': 'none',
        'source': 'no default for an ASIC (TPU, Gaudi, NPU ...): its offer must state a published or measured '
                  'efficiency, else its rate is unknown'},
}


def efficiency(backend, stack='tuned', train_override=None, bw_override=None, override_source=''):
    """{train, bw, basis, source} for a backend and stack. An offer's or device's own figure (measured or
    published, with its source) wins over the backend table."""
    s = STACKS.get(str(backend or '').lower())
    if s is None:
        return {'train': None, 'bw': None, 'basis': 'none', 'source': 'unknown backend %r' % backend}
    train = float(train_override) if train_override else s[stack]
    bw = float(bw_override) if bw_override else s['bw']
    if train_override:
        return {'train': train, 'bw': bw, 'basis': 'stated', 'source': override_source or 'stated on the row'}
    return {'train': train, 'bw': bw, 'basis': s['basis'], 'source': s['source']}


def atu_per_hour(peak_flops, eff):
    """ATU an hour at a peak FLOP/s and an achieved efficiency; None when either is unknown."""
    return peak_flops * eff * 3600.0 / ATU_FLOP if peak_flops and eff else None


def aiu_per_hour(bandwidth_bytes_s, bw_fraction):
    """AIU an hour at a memory bandwidth and an achieved fraction of it; None when either is unknown."""
    return bandwidth_bytes_s * bw_fraction * 3600.0 / AIU_BYTES if bandwidth_bytes_s and bw_fraction else None


def trainable_params(usable_bytes):
    return usable_bytes / TRAIN_BYTES_PER_PARAM if usable_bytes else 0.0


def runnable_params(usable_bytes):
    return usable_bytes / INT4_BYTES_PER_PARAM if usable_bytes else 0.0


def optimal_atu(params):
    """ATU to train a P-parameter model compute-optimally (20 tokens per parameter): 20 P^2 / 1e18."""
    return TOKENS_PER_PARAM_OPTIMAL * params * params / ATU_PARAM_TOKENS


def job_atu(params, tokens):
    return params * tokens / ATU_PARAM_TOKENS


def rate(peak_flops, bandwidth_bytes_s, usable_bytes, backend, stack='tuned', train_override=None, bw_override=None,
         override_source=''):
    """One compute's figures in units, deterministic from its numbers: ATU/hour and AIU/hour on its stack, its
    parameter ceilings, and where the efficiency came from."""
    e = efficiency(backend, stack, train_override, bw_override, override_source)
    atu_h = atu_per_hour(peak_flops, e['train'])
    aiu_h = aiu_per_hour(bandwidth_bytes_s, e['bw'])
    aftu_h = aftu_per_hour(atu_h)
    return {'stack': stack, 'atu_per_hour': atu_h, 'atu_per_day': atu_h * 24 if atu_h else None,
            'aftu_per_hour': aftu_h, 'aftu_per_day': aftu_h * 24 if aftu_h else None,
            'finetunable_params': usable_bytes / 0.75 if usable_bytes else 0.0,
            'aiu_per_hour': aiu_h, 'trainable_params': trainable_params(usable_bytes),
            'runnable_params': runnable_params(usable_bytes), 'efficiency': e['train'], 'bw_fraction': e['bw'],
            'basis': e['basis'], 'source': e['source']}


def optimal_params(atu_budget, ceiling_params):
    """The compute-optimal model (20 tokens per parameter) a budget of ATU trains: P = sqrt(ATU x 1e18 / 20), held to
    the memory ceiling. {'params', 'bound_by': 'compute' | 'memory'}."""
    p = math.sqrt(max(atu_budget, 0) * ATU_PARAM_TOKENS / TOKENS_PER_PARAM_OPTIMAL) if atu_budget else 0.0
    return {'params': min(p, ceiling_params), 'bound_by': 'memory' if ceiling_params < p else 'compute'}


def fmt_params(p):
    if not p:
        return '0'
    for div, suf in ((1e12, 'T'), (1e9, 'B'), (1e6, 'M'), (1e3, 'k')):
        if p >= div:
            return '%.3g%s' % (p / div, suf)
    return '%d' % p


HOURS_PER_MONTH_CONTINUOUS = 730.0


def fmt_duration(hours, training=False):
    """A time in the unit a person reads: up to 24 hours in hours, above that in days. For training to a stated
    parameter / token amount or budget (training=True) also: above 7 days in weeks, above 5 weeks in months of
    continuous running (730 h each). Deterministic; None stays None."""
    if hours is None:
        return None
    n = lambda x: '{:,.0f}'.format(x) if x >= 1000 else '%.3g' % x
    if hours <= 24:
        return '%.3g h' % hours if hours >= 0.1 else '%.2g min' % (hours * 60)
    days = hours / 24.0
    if not training or days <= 7:
        return '%s days' % n(days)
    weeks = days / 7.0
    if weeks <= 5:
        return '%s weeks' % n(weeks)
    return '%s months continuous' % n(hours / HOURS_PER_MONTH_CONTINUOUS)


RUN_BYTES_PER_PARAM = {'bf16': 2.0, 'int8': 1.0, 'int4': INT4_BYTES_PER_PARAM}


def run_options(params, bandwidth_bytes_s, bw_fraction, usable_bytes):
    """Running (decoding) a P-parameter model, per precision: does it fit, and its tokens a second (every weight read
    once per token, bound by memory bandwidth). Highest precision first."""
    out = []
    for q in ('bf16', 'int8', 'int4'):
        need = params * RUN_BYTES_PER_PARAM[q]
        tps = (bandwidth_bytes_s * bw_fraction / need) if bandwidth_bytes_s and bw_fraction and need else None
        out.append({'quant': q, 'memory_gb': round(need / 1e9, 3), 'fits': usable_bytes >= need,
                    'tokens_per_s': float('%.4g' % tps) if tps else None})
    return out


# Fine-tuning (QLoRA: a frozen 4-bit base + small trained adapters; Dettmers et al. 2023): the base is read in the
# forward pass and in the backward pass for activation gradients, but needs no weight gradients or optimizer state:
# about 4 of the 6 FLOPs per parameter-token (prior), and 0.75 bytes per base parameter (the ai_capacity rule).
QLORA_BYTES_PER_PARAM = 0.75
FINETUNE_FLOP_FRACTION = 4.0 / 6.0
FINETUNE_BASIS = ('QLoRA (Dettmers et al. 2023): 4-bit frozen base, adapters trained; memory 0.75 B/param; compute '
                  '4/6 of full training per parameter-token (no weight gradients for the base): a prior')


AFTU_PARAM_TOKENS = 1.0e18
FINETUNE_RATE_BASIS = 'prior: ATU an hour x 6/4 (no measured fine-tune benchmark yet)'


def finetune_job_aftu(params, tokens):
    """A QLoRA fine-tune of a P-parameter base on T tokens, in AFTU."""
    return params * tokens / AFTU_PARAM_TOKENS


def aftu_per_hour(atu_h, measured_aftu_h=None):
    """AFTU an hour: a measured figure when there is one, else from the ATU rate by the 4-of-6 FLOPs rule (prior)."""
    if measured_aftu_h:
        return float(measured_aftu_h)
    return atu_h / FINETUNE_FLOP_FRACTION if atu_h else None


def finetunable_params(usable_bytes):
    return usable_bytes / QLORA_BYTES_PER_PARAM if usable_bytes else 0.0
