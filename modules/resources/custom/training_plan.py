"""
@module resources.custom.training_plan

Training plans (aic-6): one model on one substrate, estimated in AI units (resources.custom.ai_units), with a buffer
on the bare minimum, and an honest verdict on whether it can be done at all.

  plan_training(manager, plan='', **fields)   estimate a saved TrainingPlan row (by name) or fields given inline
  training_plans(manager)                     estimate every saved plan
  record_training_plan(manager, **fields)     save (or update) a plan row
  estimate(plan, offers, readings)            the pure estimate (the selftest's door)

The estimate:
  job         ATU = params x tokens / 1e18 (tokens default tokens_per_param x params); buffered = ATU x buffer (1.2)
  substrate   offer: its ATU an hour on the stack; node: its CPU from its measured reading; isle: every recorded node
              sharded together, at ai-capacity's sharded network efficiency (not the ideal sum); benchmark: a device's
              AcceleratorBenchmark (torch-engines /benchmark): ATU, AFTU and AIU an hour all MEASURED; cluster: different
              members ('offer:a*2, benchmark:box') over link_gbps, the batch split by speed (members_efficiency)
  time        buffered ATU / ATU an hour, read as days / weeks / months of continuous running
  cost        offer only: hourly x hours; monthly: setup + whole months; buy: card + host + electricity
  Two separate questions, for training (ATU) and again for running (AIU):
  FEASIBLE   can it be done AT ALL, given any amount of time?
    infeasible    training: it cannot hold the model (params x 16 bytes > usable memory); running: not even at int4.
                  No amount of time helps; for training, the offers and nodes that could hold it are named
    unknown       its rate is unknown (no stated TFLOP/s or bandwidth, or an ASIC with no stated efficiency)
    feasible      otherwise
  PRACTICAL  is it worth doing as asked? (only asked of a feasible plan). Graded, not a cliff:
    practical       training: within practical_days of continuous running (default 14, a knob)
    practical-slow  past practical_days but within slow_factor x it (default 2: up to 28 days). Slower is worth it
                    when it costs less: the trade-off says against what (the options on record that are faster,
                    cheaper, or both)
    impractical     training: past slow_factor x practical_days; running: under min_tokens_per_s at every precision
    over-limit      training: past max_days or max_usd (the user's own hard limits stay hard)
  TRADE-OFF  for a plan that is not plainly practical, the same job on every offer on record (1, 2 and 4 copies,
    the plan's link and sync): its time and cost, and which are on the frontier (no other option both faster and
    no dearer, or cheaper and no slower). With usd_per_day (what a day sooner is worth to you; 0 = not set) each
    also gets weighed_usd = cost + days x usd_per_day, and the best weighed is named. Nothing is weighed for you.
  So 100M on a few old computers is feasible (it fits, it finishes) and impractical (it takes months).
  The same two questions a third time for FINE-TUNING a pretrained model of `params` (QLoRA, on the training
  substrate, finetune_tokens tokens, default 100M), in its own unit, AFTU (base-parameter-tokens / 1e18): it holds the
  4-bit base at 0.75 bytes/param; its AFTU rate is the substrate's (ai_units.aftu_per_hour), same buffer and limits.
  cluster     count > 1: that many copies of the offer or node over a link_gbps network (default 1 Gb/s). A model one
              copy holds trains data parallel (fp32 gradients all-reduced once per step of step_tokens, 0.5M); a
              larger one sharded (ZeRO-3: 3 x 2P bytes every micro-batch of micro_tokens a member, 16K). Memory adds;
              the rate is count x one copy x compute / (compute + network) at that model's size (cluster_efficiency).
              Cost is count x one copy (the network itself is not priced). Running stays per copy.
  limits      with max_days / max_usd: the largest compute-optimal model the substrate trains within them (buffered)
"""
import math

from resources.custom import ai_units as au
from resources.custom import ai_capacity as ac
from resources.custom import compute_offers as co
from resources.custom import benchmarks as bm

ROW = 'TrainingPlan'
FIELDS = ('name', 'model_name', 'params', 'tokens', 'tokens_per_param', 'substrate_kind', 'substrate', 'stack',
          'buffer', 'headroom', 'max_days', 'max_usd', 'practical_days', 'kwh_price', 'usd_per_eur', 'notes',
          'run_substrate_kind', 'run_substrate', 'min_tokens_per_s', 'finetune_tokens', 'count', 'link_gbps',
          'step_tokens', 'micro_tokens', 'sync_every', 'link_efficiency', 'slow_factor', 'usd_per_day')
DEFAULTS = {'model_name': '', 'params': 0.0, 'tokens': 0.0, 'tokens_per_param': 20.0, 'substrate_kind': 'offer',
            'substrate': '', 'stack': 'tuned', 'buffer': 1.2, 'headroom': 0.7, 'max_days': 0.0, 'max_usd': 0.0,
            'practical_days': 14.0, 'kwh_price': 0.15, 'usd_per_eur': 1.10, 'notes': '',
            'run_substrate_kind': '', 'run_substrate': '', 'min_tokens_per_s': 5.0, 'finetune_tokens': 1e8,
            'count': 1.0, 'link_gbps': 1.0, 'step_tokens': 524288.0, 'micro_tokens': 16384.0, 'sync_every': 1.0,
            'link_efficiency': 0.9, 'slow_factor': 2.0, 'usd_per_day': 0.0}
_NUM = ('params', 'tokens', 'tokens_per_param', 'buffer', 'headroom', 'max_days', 'max_usd', 'practical_days',
        'kwh_price', 'usd_per_eur', 'min_tokens_per_s', 'finetune_tokens', 'count', 'link_gbps', 'step_tokens',
        'micro_tokens', 'sync_every', 'link_efficiency', 'slow_factor', 'usd_per_day')
LINK_EFFICIENCY = ac.DEFAULTS['link_efficiency']   # the share of a link's rate a collective gets (ai-capacity's)
_MIB = 1024.0 * 1024.0
_g = co._g


def _clean(fields):
    p = dict(DEFAULTS)
    p.update({k: v for k, v in fields.items() if k in FIELDS and v not in (None, '')})
    for k in _NUM:
        try:
            p[k] = float(p[k])
        except (TypeError, ValueError):
            return None, '%s is not a number: %r' % (k, p[k])
        if math.isnan(p[k]) or p[k] < 0:
            return None, '%s must be >= 0' % k
    if not p['params'] > 0:
        return None, 'params must be > 0'
    if p['buffer'] < 1:
        return None, 'buffer must be >= 1 (it is a margin on the bare minimum)'
    if not 0 < p['headroom'] <= 1 or not p['usd_per_eur'] > 0 or not p['practical_days'] > 0:
        return None, 'headroom in (0, 1]; usd_per_eur, practical_days > 0'
    if p['substrate_kind'] not in ('offer', 'node', 'isle', 'benchmark', 'cluster'):
        return None, 'substrate_kind must be offer, node, isle, benchmark or cluster'
    if p['substrate_kind'] == 'cluster' and p['count'] > 1:
        return None, 'a cluster lists its members (offer:a*2, ...): count is for one offer, node or benchmark'
    if p['substrate_kind'] != 'isle' and not p['substrate']:
        return None, 'name the substrate (a ComputeOffer name, a node name, or a benchmark: <node>[:accelerator|:cpu])'
    if p['run_substrate_kind'] and p['run_substrate_kind'] not in ('offer', 'node', 'isle', 'benchmark'):
        return None, 'run_substrate_kind must be offer, node, isle or benchmark'
    if p['run_substrate_kind'] and p['run_substrate_kind'] != 'isle' and not p['run_substrate']:
        return None, 'name the run substrate (a ComputeOffer name or a node name)'
    if p['count'] < 1 or p['count'] != int(p['count']):
        return None, 'count must be a whole number >= 1'
    if p['count'] > 1 and p['substrate_kind'] == 'isle':
        return None, 'the isle is already a cluster: count applies to an offer or a node'
    if not (p['link_gbps'] > 0 and p['step_tokens'] > 0 and p['micro_tokens'] > 0):
        return None, 'link_gbps, step_tokens and micro_tokens must be > 0'
    if p['slow_factor'] < 1:
        return None, 'slow_factor must be >= 1 (1 = practical_days is a hard line)'
    if not 0 < p['link_efficiency'] <= 1:
        return None, 'link_efficiency must be in (0, 1] (the share of the link a collective gets; measure it with the worker\'s /collective)'
    if p['sync_every'] < 1 or p['sync_every'] != int(p['sync_every']):
        return None, 'sync_every must be a whole number >= 1 (1 = data parallel, > 1 = local SGD)'
    if not p['min_tokens_per_s'] > 0:
        return None, 'min_tokens_per_s must be > 0'
    if p['stack'] not in au.STACK_NAMES:
        return None, 'stack must be one of %s' % ', '.join(au.STACK_NAMES)
    if not p['tokens']:
        p['tokens'] = p['tokens_per_param'] * p['params']
    if not p['tokens'] > 0:
        return None, 'tokens (or tokens_per_param) must be > 0'
    return p, ''


def _node_rate(r, p):
    return au.rate(float(_g(r, 'cpu_gflops') or 0) * 1e9, float(_g(r, 'mem_gbps') or 0) * 1e9,
                   float(_g(r, 'ram_available_mb') or 0) * _MIB * p['headroom'], 'cpu', p['stack'])


def _substrate(p, offers, readings, benchmarks=()):
    """(description, units, offer row or None, notes) or (None, why)."""
    kind, name = p['substrate_kind'], p['substrate']
    k = {'headroom': p['headroom'], 'stack': p['stack']}
    if kind == 'offer':
        o = next((x for x in offers if _g(x, 'name') == name), None)
        if o is None:
            return None, 'no ComputeOffer named %r' % name
        notes = []
        if _g(o, 'kind') == 'rent_hourly' and 'stops at 24 h' in str(_g(o, 'notes') or ''):
            notes.append('a run stops at 24 h there: the job must checkpoint and resume')
        if not _g(o, 'verified'):
            notes.append('a figure on this offer is derived or remembered: confirm it')
        return _clustered(p, ({'kind': 'offer', 'name': name, 'backend': _g(o, 'backend'), 'title': _g(o, 'title')},
                              co._offer_units(o, k), o, notes))
    if kind == 'cluster':
        return _mixed(p, offers, readings, benchmarks)
    if kind == 'benchmark':
        b = _bench(name, benchmarks)
        if b is None:
            return None, ('no AcceleratorBenchmark for %r (pol resources benchmark --record %s)'
                          % (name, name.split(':')[0]))
        ram = _bench_ram(b, readings)
        if not _g(b, 'memory_gb') and not ram:
            return None, 'a CPU benchmark of %r needs the node\'s compute reading for its memory' % _g(b, 'node_name')
        u = bm.measured_rate(b, p['headroom'], ram)
        notes = ['MEASURED rates (%s); the training step is MLP-only, the fine-tune LoRA-shaped' % _g(b, 'observed_at')]
        return _clustered(p, ({'kind': 'benchmark', 'name': _g(b, 'name'), 'backend': _g(b, 'backend') or 'cpu',
                               'title': _g(b, 'device_name')}, u, None, notes))
    if kind == 'node':
        r = next((x for x in readings if _g(x, 'node_name') == name), None)
        if r is None:
            return None, 'no compute reading for node %r (pol resources compute --record %s)' % (name, name)
        notes = ['measured while busy: this is what was free'] if _g(r, 'busy') else []
        return _clustered(p, ({'kind': 'node', 'name': name, 'backend': 'cpu'}, _node_rate(r, p), None, notes))
    if not readings:
        return None, 'no compute readings recorded for the isle'
    units = [_node_rate(r, p) for r in readings]
    eff, enote = 1.0, 'ideal sum (ai-capacity gave no sharded figure)'
    try:
        cap = ac.capacity([dict(_row_dict(r)) for r in readings], days=7, headroom=p['headroom'])
        sh = (cap.get('training') or {}).get('cluster_equivalent', {}).get('sharded') or {}
        if sh.get('largest_that_fits_efficiency'):
            eff = float(sh['largest_that_fits_efficiency'])
            enote = 'sharded over the network at %.0f%% efficiency (ai-capacity)' % (eff * 100)
    except Exception as exc:                                   # noqa: BLE001 - report, do not fail the estimate
        enote = 'ideal sum (ai-capacity failed: %s)' % exc
    atu_h = sum(u['atu_per_hour'] or 0 for u in units) * eff
    merged = dict(units[0], atu_per_hour=atu_h or None, atu_per_day=atu_h * 24 or None,
                  aftu_per_hour=au.aftu_per_hour(atu_h), aftu_per_day=(au.aftu_per_hour(atu_h) or 0) * 24 or None,
                  trainable_params=sum(u['trainable_params'] for u in units), basis='prior', source=enote)
    return ({'kind': 'isle', 'name': 'isle (%d nodes)' % len(readings), 'backend': 'cpu'}, merged, None, [enote])


def _bench(name, benchmarks):
    """An AcceleratorBenchmark by row name ('<node>:accelerator' | '<node>:cpu'), or by node (its accelerator run
    when it has one, else its CPU run)."""
    rows = list(benchmarks)
    hit = next((b for b in rows if _g(b, 'name') == name), None)
    if hit is not None or ':' in name:
        return hit
    mine = [b for b in rows if _g(b, 'node_name') == name]
    return next((b for b in mine if _g(b, 'target') == 'accelerator'), mine[0] if mine else None)


def _bench_ram(b, readings):
    if _g(b, 'memory_gb'):
        return 0.0
    r = next((x for x in readings if _g(x, 'node_name') == _g(b, 'node_name')), None)
    return float(_g(r, 'ram_available_mb') or 0) * _MIB if r is not None else 0.0


def cluster_efficiency(params, n, one_usable_bytes, one_flops, link_gbps, step_tokens, micro_tokens, sync_every=1,
                       link_efficiency=None):
    """How a cluster of n identical members trains `params`: (strategy, efficiency, compute_s, comm_s).
    The same collectives as ai-capacity: data parallel when one member holds the model (a ring all-reduce of the
    fp32 gradients, 2(n-1)/n x 4P bytes a member, once per optimiser step of step_tokens: Patarasuk & Yuan 2009);
    sharded (ZeRO-3 / FSDP) when it does not (weights all-gathered twice and gradients reduce-scattered,
    3 x 2P x (n-1)/n bytes, every micro-batch of n x micro_tokens: Rajbhandari et al. 2020, sec. 7.2.2).
    Efficiency = compute / (compute + communication), no overlap assumed."""
    return members_efficiency(params, [(one_usable_bytes, one_flops)] * int(n), link_gbps, step_tokens, micro_tokens,
                              sync_every, link_efficiency)


def members_efficiency(params, members, link_gbps, step_tokens, micro_tokens, sync_every=1, link_efficiency=None):
    """The same for members that differ ([(usable_bytes, achieved FLOP/s), ...]): data parallel when EVERY member
    holds the model, the batch split by speed so they finish a step together (compute = 6P x tokens / sum F);
    else sharded with equal shards, so it holds up to n x the SMALLEST member's memory. None when it cannot hold it."""
    n = len(members)
    if n <= 1:
        return 'single', 1.0, 0.0, 0.0
    fsum = sum(f for _, f in members)
    link = link_gbps * 1e9 / 8.0 * (link_efficiency or LINK_EFFICIENCY)
    need = params * au.TRAIN_BYTES_PER_PARAM
    if all(u >= need for u, _ in members):
        h = max(1, int(sync_every))
        strategy = 'data parallel' if h == 1 else 'local SGD (a sync every %d steps)' % h
        tokens, comm_bytes = step_tokens * h, 2.0 * (n - 1) / n * 4.0 * params
    elif n * min(u for u, _ in members) >= need:
        strategy, tokens, comm_bytes = 'sharded (ZeRO-3 / FSDP)', n * micro_tokens, 3.0 * 2.0 * params * (n - 1) / n
    else:
        return None
    comp = 6.0 * params * tokens / fsum if fsum else float('inf')
    comm = comm_bytes / link
    return strategy, comp / (comp + comm), comp, comm


def _parse_members(spec):
    """'offer:a*2, benchmark:box, node:n' -> [('offer', 'a'), ('offer', 'a'), ('benchmark', 'box'), ('node', 'n')]."""
    out = []
    for part in [x.strip() for x in str(spec or '').split(',') if x.strip()]:
        times = 1
        if '*' in part:
            part, t = part.rsplit('*', 1)
            if not t.strip().isdigit() or int(t) < 1:
                return None, 'a member count must be a whole number >= 1: %r' % part
            times = int(t)
        kind, _, name = part.partition(':')
        if kind not in ('offer', 'node', 'benchmark') or not name:
            return None, 'a member is offer:<name>, node:<name> or benchmark:<node> (optionally *N): %r' % part
        out += [(kind, name.strip())] * times
    if len(out) < 2:
        return None, 'a cluster needs at least two members'
    return out, ''


def _mixed(p, offers, readings, benchmarks):
    """substrate_kind 'cluster': different members (cards, rentals, measured boxes) over one link_gbps network."""
    mem, why = _parse_members(p['substrate'])
    if mem is None:
        return None, why
    subs, rows, notes, backends = [], [], [], set()
    for kind, name in mem:
        sub = _substrate(dict(p, substrate_kind=kind, substrate=name, count=1.0), offers, readings, benchmarks)
        if sub[0] is None:
            return None, 'member %s:%s: %s' % (kind, name, sub[1])
        desc, u, o, n = sub
        if not u.get('atu_per_hour'):
            return None, 'member %s:%s has no known training rate' % (kind, name)
        subs.append((desc, u))
        rows.append(o)
        backends.add(str(desc.get('backend') or 'cpu'))
        notes += [x for x in n if x not in notes]
    vendor = {b if b in ('rocm', 'xpu', 'cpu') else 'cuda' for b in backends}
    members = [(u['trainable_params'] * au.TRAIN_BYTES_PER_PARAM, u['atu_per_hour'] * au.ATU_FLOP / 3600.0)
               for _, u in subs]
    e = members_efficiency(p['params'], members, p['link_gbps'], p['step_tokens'], p['micro_tokens'], p['sync_every'],
                           p['link_efficiency'])
    holds = len(members) * min(m for m, _ in members) / au.TRAIN_BYTES_PER_PARAM
    strat, eff, comp, comm = e if e else ('cannot hold it', 0.0, 0.0, 0.0)
    atu_h = sum(u['atu_per_hour'] for _, u in subs) * eff or None
    merged = dict(subs[0][1], atu_per_hour=atu_h, atu_per_day=atu_h * 24 if atu_h else None,
                  aftu_per_hour=au.aftu_per_hour(atu_h), aftu_per_day=(au.aftu_per_hour(atu_h) or 0) * 24 or None,
                  trainable_params=holds, finetunable_params=au.finetunable_params(holds * au.TRAIN_BYTES_PER_PARAM),
                  efficiency=None, basis='measured' if all(u['basis'] == 'measured' for _, u in subs) else 'mixed',
                  source='%d members over %g Gb/s, %s at %.0f%% network efficiency (derived)' % (
                      len(subs), p['link_gbps'], strat, eff * 100))
    names = ['%s:%s' % m for m in mem]
    desc = {'kind': 'cluster', 'name': ' + '.join(names), 'backend': '+'.join(sorted(backends)), 'count': len(subs),
            'link_gbps': p['link_gbps'], 'members': [d['name'] for d, _ in subs],
            'cluster': {'strategy': strat, 'efficiency': round(eff, 3), 'compute_s_per_step': co._r(comp),
                        'network_s_per_step': co._r(comm),
                        'one_copy_trains_up_to': au.fmt_params(min(m for m, _ in members) / au.TRAIN_BYTES_PER_PARAM)}}
    if len(vendor) > 1:
        notes.append('CROSS-VENDOR (%s): NCCL and RCCL do not talk to each other, so the collectives run over gloo '
                     '(through host memory), and the job must keep one dtype and one model code path on every '
                     'backend; feasible with torch.distributed, slower than one vendor' % ', '.join(sorted(vendor)))
    notes.append('%d members over %g Gb/s: %s, the network takes %.0f%% of each step; the batch is split by speed'
                 % (len(subs), p['link_gbps'], strat, (1 - eff) * 100))
    if e and eff < 0.5:
        notes.append('the link is the bottleneck: a link faster than %g Gb/s, or fewer, larger cards would help'
                     % p['link_gbps'])
    return desc, merged, rows, notes + _sync_note(p, strat)


def _sync_note(p, strat):
    if strat.startswith('local SGD'):
        return ['local SGD syncs every %d steps: the network cost falls by %d, but it converges somewhat slower than '
                'data parallel per token (Lin et al. 2020; Douillard et al. 2023, DiLoCo); the plan does not price '
                'that loss: keep the buffer, or raise it' % (int(p['sync_every']), int(p['sync_every']))]
    return []


def _clustered(p, sub):
    """count > 1: `count` copies of the substrate over a link_gbps network. Memory adds (sharded); the rate is
    count x one copy's x the network efficiency at THIS model's size."""
    n = int(p['count'])
    if n <= 1:
        return sub
    desc, one, o, notes = sub
    one_usable = one['trainable_params'] * au.TRAIN_BYTES_PER_PARAM
    one_flops = (one['atu_per_hour'] or 0) * au.ATU_PARAM_TOKENS * 6.0 / 3600.0
    ce = cluster_efficiency(p['params'], n, one_usable, one_flops, p['link_gbps'], p['step_tokens'],
                            p['micro_tokens'], p['sync_every'], p['link_efficiency'])
    # None: the copies together cannot hold the model, or one copy has no rate; memory still adds (infeasible / unknown)
    strat, eff, comp, comm = ce if ce else ('none (it does not fit, or no rate)', 0.0, None, None)
    atu_h = (one['atu_per_hour'] or 0) * n * eff or None
    merged = dict(one, atu_per_hour=atu_h, atu_per_day=atu_h * 24 if atu_h else None,
                  aftu_per_hour=au.aftu_per_hour(atu_h), aftu_per_day=(au.aftu_per_hour(atu_h) or 0) * 24 or None,
                  trainable_params=one['trainable_params'] * n,
                  source='%s x%d over %g Gb/s, %s at %.0f%% network efficiency (%s)' % (
                      one.get('source') or '', n, p['link_gbps'], strat, eff * 100, 'derived'))
    desc = dict(desc, name='%s x%d' % (desc['name'], n), count=n, link_gbps=p['link_gbps'],
                cluster={'strategy': strat, 'efficiency': round(eff, 3), 'compute_s_per_step': co._r(comp),
                         'network_s_per_step': co._r(comm), 'one_copy_trains_up_to': au.fmt_params(one['trainable_params'])})
    if not ce:
        return desc, merged, o, list(notes) + ['%d copies together cannot train it (it does not fit, or one copy has no '
                                               'rate)' % n]
    notes = list(notes) + ['%d copies over %g Gb/s: %s, the network takes %.0f%% of each step' % (
        n, p['link_gbps'], strat, (1 - eff) * 100)]
    if eff < 0.5:
        notes.append('the link is the bottleneck: a link faster than %g Gb/s, or fewer, larger cards would help'
                     % p['link_gbps'])
    return desc, merged, o, notes + _sync_note(p, strat)


def _row_dict(r):
    if isinstance(r, dict):
        return r
    return {k: getattr(r, k, None) for k in ac.READING_KEYS + ('node_name', 'name', 'busy', 'observed_at')}


# The network between the members of a cluster, by link tier (research 2026-12-28: used / street ASKING prices, mostly
# from search snippets, not checked: confirm before buying). 1 Gb/s is taken as on every board already. Two members
# connect directly (two cards, one cable); more go through the smallest switch that has a port each, with a cable each.
# A link rate between tiers is priced at the next tier up.
NETWORK_TIERS = (
    {'gbps': 2.5, 'nic': ('a Realtek RTL8125 card', 23.48), 'cable': ('Cat6A', 2.69),
     'switches': ((5, 'a TP-Link TL-SG105-M2', 89.99),)},
    {'gbps': 5, 'nic': ('a Realtek RTL8126 card (PCIe x1)', 20.55), 'cable': ('Cat6A', 2.69),
     'switches': ((4, 'a MikroTik CRS304-4XG-IN', 199.0),)},
    {'gbps': 10, 'nic': ('a used Mellanox ConnectX-3 (SFP+)', 26.09), 'cable': ('an SFP+ DAC', 14.0),
     'switches': ((4, 'a MikroTik CRS305-1G-4S+IN', 122.95), (8, 'a MikroTik CRS309-1G-8S+IN', 269.0))},
    {'gbps': 20, 'nic': ('a used dual-port ConnectX-3, both ports bonded', 26.09), 'cable': ('two SFP+ DACs', 28.0),
     'switches': ((4, 'a MikroTik CRS309-1G-8S+IN (two ports a member)', 269.0),),
     'caveat': 'bonding reaches 20 Gb/s only over several flows: one connection tops out at 10'},
    {'gbps': 25, 'nic': ('a used ConnectX-4 Lx (SFP28; PCIe 3.0 x4 carries one port)', 44.99),
     'cable': ('an SFP28 DAC', 26.0),
     'switches': ((4, 'a MikroTik CRS504-4XQ-IN ($799 list) and a QSFP28 to 4x SFP28 breakout ($38), one cable '
                     'for the four', 837.0 - 4 * 26.0),
                  (8, 'a MikroTik CRS510-8XS-2XQ-IN ($999 list)', 999.0))},
    {'gbps': 40, 'nic': ('a used ConnectX-3 Pro (QSFP+, PCIe 3.0 x8)', 39.99), 'cable': ('a QSFP+ DAC', 19.99),
     'switches': ()},
    {'gbps': 50, 'nic': ('a used ConnectX-4 MCX4131A', 76.59), 'cable': ('a QSFP28 DAC', 39.99), 'switches': ()},
    {'gbps': 100, 'nic': ('a used ConnectX-4 MCX455A (QSFP28, PCIe 3.0 x16)', 99.90), 'cable': ('a QSFP28 DAC', 39.99),
     'switches': ((4, 'a MikroTik CRS504-4XQ-IN ($799 list)', 799.0),)},
)


def network_usd(members, link_gbps):
    """(usd, note) for the network a cluster of `members` machines needs at `link_gbps`; usd None when unpriced."""
    n = int(members)
    if n < 2 or link_gbps <= 1:
        return 0.0, ''
    tier = next((t for t in NETWORK_TIERS if t['gbps'] >= link_gbps), None)
    if tier is None:
        return None, 'the %g Gb/s network between the %d is not priced (tiers up to 100 Gb/s are)' % (link_gbps, n)
    (nic, nic_usd), (cable, cable_usd) = tier['nic'], tier['cable']
    up = ' (priced at the %g Gb/s tier)' % tier['gbps'] if tier['gbps'] != link_gbps else ''
    if n == 2:
        usd, how = 2 * nic_usd + cable_usd, 'two of %s, cabled directly with %s' % (nic, cable)
    else:
        sw = next((x for x in tier['switches'] if x[0] >= n), None)
        if sw is None:
            return None, ('the %g Gb/s network between the %d is not priced: %s' % (tier['gbps'], n,
                          'no switch on record for it (direct links only)' if not tier['switches']
                          else 'more than one %d-port switch' % tier['switches'][-1][0]))
        usd, how = n * (nic_usd + cable_usd) + sw[2], '%d of %s, %s each, and %s' % (n, nic, cable, sw[1])
    note = 'the %g Gb/s network%s: %s, $%.0f (asking prices 2026-12-28, unconfirmed)' % (tier['gbps'], up, how, usd)
    if tier.get('caveat'):
        note += '; ' + tier['caveat']
    return usd, note


def _cost(o, hours, p):
    if isinstance(o, list):                                # a mixed cluster: each member's own cost, summed
        q = dict(p, count=1.0)
        parts = [_cost(x, hours, q) for x in o if x is not None]
        if not parts:
            return None, ''
        why = sorted({w for _, w in parts if w} | ({'members you already own cost only electricity you have '
                                                    'not priced'} if None in o else set()))
        total = sum(c or 0 for c, _ in parts)
        if any(str(_g(x, 'kind') or '').startswith('rent') for x in o if x is not None):
            why.append('the link to a rented machine is the internet, not a network you buy: not priced')
        else:
            net, nwhy = network_usd(len(o), p['link_gbps'])
            total += net or 0.0
            why.append(nwhy)
        return total, '; '.join(w for w in why if w)
    if o is None:
        return None, ''
    kind, cur = _g(o, 'kind'), _g(o, 'currency') or 'USD'
    usd = lambda x: x * (p['usd_per_eur'] if str(cur).upper() == 'EUR' else 1.0)
    price, gpus = float(_g(o, 'price') or 0), max(1, int(_g(o, 'gpus') or 1))
    n = int(p.get('count') or 1)
    if kind == 'rent_hourly':
        return usd(price * gpus * hours) * n, ''
    if kind == 'rent_monthly':
        months = max(1, math.ceil(hours / au.HOURS_PER_MONTH_CONTINUOUS))
        return usd(float(_g(o, 'setup_fee') or 0) + price * months) * n, ''
    if kind == 'buy':
        host = float(_g(o, 'host_price') or 0) if _g(o, 'needs_host') else 0.0
        energy = float(_g(o, 'power_w') or 0) / 1000.0 * hours * p['kwh_price']
        why = ('needs a host that is not priced (%s)' % (_g(o, 'host_note') or 'a box that can take it')
               if _g(o, 'needs_host') and not _g(o, 'host_price') else '')
        net = 0.0
        if n > 1:
            net, nwhy = network_usd(n, p['link_gbps'])
            why = '; '.join(x for x in (why, nwhy) if x)
        return (usd(price + host) + energy) * n + (net or 0.0), why
    return None, ''


def _hourly_usd(o, p):
    if isinstance(o, list):
        rates = [_hourly_usd(x, dict(p, count=1.0)) for x in o]
        return sum(rates) if rates and all(rates) else None
    if o is None or _g(o, 'kind') != 'rent_hourly':
        return None
    cur = _g(o, 'currency') or 'USD'
    return float(_g(o, 'price') or 0) * max(1, int(_g(o, 'gpus') or 1)) * int(p.get('count') or 1) * (
        p['usd_per_eur'] if str(cur).upper() == 'EUR' else 1.0)


def _could_hold(params, p, offers, readings):
    k = {'headroom': p['headroom'], 'stack': p['stack']}
    names = [_g(o, 'name') for o in offers if co._offer_units(o, k)['trainable_params'] >= params]
    names += ['node:%s' % _g(r, 'node_name') for r in readings if _node_rate(r, p)['trainable_params'] >= params]
    return names


def estimate(plan, offers=(), readings=(), benchmarks=(), _weigh=True):
    p, why = _clean(plan)
    if p is None:
        return {'ok': False, 'error': why}
    benchmarks = list(benchmarks)
    sub = _substrate(p, list(offers), list(readings), benchmarks)
    if sub[0] is None:
        return {'ok': False, 'error': sub[1]}
    desc, units, offer, notes = sub
    atu = au.job_atu(p['params'], p['tokens'])
    atu_buf = atu * p['buffer']
    out = {'ok': True, 'plan': p.get('name') or '(inline)', 'model_name': p['model_name'], 'substrate': desc,
           'job': {'params': au.fmt_params(p['params']), 'tokens': au.fmt_params(p['tokens']),
                   'tokens_per_param': round(p['tokens'] / p['params'], 2), 'atu_bare': co._r(atu),
                   'buffer': p['buffer'], 'atu_buffered': co._r(atu_buf),
                   'memory_to_train_gb': round(p['params'] * au.TRAIN_BYTES_PER_PARAM / 1e9, 2)},
           'rate': {'atu_per_day': co._r(units['atu_per_day']), 'stack': p['stack'], 'efficiency': units['efficiency'],
                    'basis': units['basis'], 'source': units['source'],
                    'trains_up_to': au.fmt_params(units['trainable_params'])},
           'notes': notes, 'units': au.ATU_TEXT}
    hours = atu_buf / units['atu_per_hour'] if units['atu_per_hour'] else None
    bare_h = atu / units['atu_per_hour'] if units['atu_per_hour'] else None
    out['time'] = {'bare_text': au.fmt_duration(bare_h, True), 'buffered_text': au.fmt_duration(hours, True),
                   'buffered_hours': co._r(hours), 'buffered_days': co._r(hours / 24) if hours else None}
    cost, cwhy = _cost(offer, hours, p) if hours else (None, '')
    out['cost'] = {'usd_buffered': round(cost, 2) if cost is not None else None, 'note': cwhy}
    # feasible: at all, given any time
    if units['trainable_params'] < p['params']:
        holders = _could_hold(p['params'], p, offers, readings)
        out['feasible'] = {'verdict': 'infeasible', 'why': (
            'it cannot hold %s parameters to train (%.1f GB with Adam; it has room for %s): no amount of time helps'
            % (out['job']['params'], out['job']['memory_to_train_gb'], out['rate']['trains_up_to'])),
            'could_hold_it': holders or ['none of the recorded offers or nodes']}
    elif hours is None:
        out['feasible'] = {'verdict': 'unknown', 'why': 'its ATU rate is unknown (%s)' % (
            'no stated TFLOP/s' if units['efficiency'] else 'no achieved efficiency for its stack: state one')}
    else:
        out['feasible'] = {'verdict': 'feasible', 'why': 'it holds the model and finishes, in %s (buffered)'
                           % out['time']['buffered_text']}
    # practical: worth doing as asked (only for a feasible plan)
    if out['feasible']['verdict'] != 'feasible':
        out['practical'] = {'verdict': 'n/a', 'why': 'not feasible' if out['feasible']['verdict'] == 'infeasible'
                            else 'its time is unknown'}
    else:
        out['practical'] = _judge(p, hours, cost, out['time']['buffered_text'], cwhy)
    # the largest compute-optimal model within the limits (buffered)
    lim = {}
    if units['atu_per_hour']:
        if p['max_days']:
            m = au.optimal_params(units['atu_per_hour'] * p['max_days'] * 24 / p['buffer'], units['trainable_params'])
            lim['largest_in_max_days'] = {'params': au.fmt_params(m['params']), 'bound_by': m['bound_by']}
        rate_usd = _hourly_usd(offer, p)
        if p['max_usd'] and rate_usd:
            m = au.optimal_params(units['atu_per_hour'] * (p['max_usd'] / rate_usd) / p['buffer'],
                                  units['trainable_params'])
            lim['largest_in_max_usd'] = {'params': au.fmt_params(m['params']), 'bound_by': m['bound_by']}
    out['limits'] = lim
    out['running'] = _running(p, offers, readings, benchmarks)
    out['finetune'] = _finetune(p, units, offer, offers, readings)
    if (_weigh == 'always' and out['practical']['verdict'] != 'n/a' or _weigh and out['practical']['verdict'] in
            ('practical-slow', 'impractical', 'over-limit')) and len(offers) > 1:
        out['trade_off'] = trade_offs(p, offers, (hours, cost, _label(p)))
    return out


def _label(p):
    n = int(p['count'])
    return ('%s x%d' % (p['substrate'], n) if n > 1 else p['substrate']) if p['substrate_kind'] != 'isle' else 'the isle'


def trade_offs(plan, offers, this=None, counts=(1, 2, 4)):
    """The same job (the plan's params, tokens, link, sync) on every offer on record at 1, 2 and 4 copies: time,
    cost, verdict, and the frontier (no other option both faster and no dearer, or cheaper and no slower).
    `this` = (hours, usd, label) of the plan asked about, placed among them. usd_per_day > 0 adds weighed_usd."""
    p, err = (plan, None) if 'slow_factor' in plan else _clean(plan)
    if err:
        return {'ok': False, 'error': err}
    keep = {k: p[k] for k in ('params', 'tokens', 'tokens_per_param', 'stack', 'buffer', 'headroom', 'practical_days',
                              'slow_factor', 'kwh_price', 'usd_per_eur', 'link_gbps', 'step_tokens', 'micro_tokens',
                              'sync_every', 'link_efficiency')}
    opts = []
    for o in offers:
        for n in counts:
            e = estimate(dict(keep, substrate=_g(o, 'name'), count=n), offers, _weigh=False)
            if not e.get('ok') or e['feasible']['verdict'] != 'feasible' or e['cost']['usd_buffered'] is None:
                continue
            cn = e['cost']['note'] or ''                         # an unpriced host or network: not comparable on cost
            if 'host that is not priced' in cn or ('network between' in cn and 'not priced' in cn):
                continue
            opts.append({'option': '%s x%d' % (_g(o, 'name'), n) if n > 1 else _g(o, 'name'), 'kind': _g(o, 'kind'),
                         'hours': e['time']['buffered_hours'], 'time': e['time']['buffered_text'],
                         'usd': e['cost']['usd_buffered'], 'practical': e['practical']['verdict']})
    if this and this[0] and this[1] is not None and not any(x['option'] == this[2] for x in opts):
        opts.append({'option': this[2], 'kind': 'asked', 'hours': co._r(this[0]), 'time': au.fmt_duration(this[0], True),
                     'usd': round(this[1], 2), 'practical': 'asked'})
    beats = lambda y, x: (y['hours'] <= x['hours'] and y['usd'] < x['usd']) or (y['hours'] < x['hours'] and y['usd'] <= x['usd'])
    owned = [x for x in opts if x['kind'] in ('buy', 'asked')]
    for x in opts:
        x['frontier'] = not any(beats(y, x) for y in opts)
        # to own: among bought options only (a rental is cheaper for one job and leaves nothing; a bought card stays)
        x['frontier_to_own'] = x in owned and not any(beats(y, x) for y in owned)
        if p['usd_per_day']:
            x['weighed_usd'] = round(x['usd'] + x['hours'] / 24.0 * p['usd_per_day'], 2)
    opts.sort(key=lambda x: (x.get('weighed_usd', x['usd']), x['hours']))
    front = [x for x in opts if x['frontier']]
    out = {'ok': True, 'options': len(opts), 'options_list': sorted(opts, key=lambda x: x['hours']),
           'frontier': sorted(front, key=lambda x: x['hours']),
           'frontier_to_own': sorted([x for x in opts if x['frontier_to_own']], key=lambda x: x['hours']),
           'usd_per_day': p['usd_per_day'] or None,
           'note': 'cost and time are not weighed unless usd_per_day says what a day sooner is worth; options with an '
                   'unpriced host or network are left out; a rental is priced for this one job and leaves nothing, a '
                   'bought card stays yours (to own: bought options only)'}
    if p['usd_per_day'] and opts:
        out['best_weighed'] = opts[0]['option']
    if this:
        me = next((x for x in opts if x['option'] == this[2]), None)
        if me:
            out['this'] = me
            pool = owned if me in owned else opts
            better = [y for y in pool if beats(y, me)]
            key = 'frontier_to_own' if me in owned else 'frontier'
            out['verdict'] = (('on the frontier%s: nothing on record is both faster and no dearer'
                               % (' to own' if me in owned else '')) if me[key] else
                              'dominated%s: %s is faster or cheaper, and no worse at the other'
                              % (' to own' if me in owned else '', min(better, key=lambda y: (y['usd'], y['hours']))['option']))
            rented = [y for y in opts if y['kind'] not in ('buy', 'asked')]
            if rented and me in owned:
                rq = min(rented, key=lambda y: (y['usd'], y['hours']))
                out['cheapest_rented'] = {'option': rq['option'], 'time': rq['time'], 'usd': rq['usd']}
            quick = [y for y in pool if y['practical'] == 'practical']
            if quick:
                q = min(quick, key=lambda y: y['usd'])
                out['cheapest_practical'] = {'option': q['option'], 'time': q['time'], 'usd': q['usd'],
                                             'costs_more_by_usd': round(q['usd'] - me['usd'], 2),
                                             'saves_days': round((me['hours'] - q['hours']) / 24.0, 2)}
    return out


def _judge(p, hours, cost, text, cwhy=''):
    """The practical axis for a feasible job: practical_days (graded by slow_factor), then max_days / max_usd."""
    slow = p['practical_days'] * p['slow_factor']
    if hours > slow * 24:
        v = {'verdict': 'impractical', 'why': 'takes %s, past %g days of continuous running (%g x the %g-day line)'
             % (text, slow, p['slow_factor'], p['practical_days'])}
    else:
        over = []
        if p['max_days'] and hours > p['max_days'] * 24:
            over.append('takes %s, past the %g-day deadline' % (text, p['max_days']))
        if p['max_usd'] and cost is not None and cost > p['max_usd']:
            over.append('costs $%.0f, past the $%.0f limit' % (cost, p['max_usd']))
        if over:
            v = {'verdict': 'over-limit', 'why': '; '.join(over)}
        elif hours > p['practical_days'] * 24:
            v = {'verdict': 'practical-slow', 'why': 'takes %s: past the %g-day line, within %g days; worth it when it '
                 'costs less (see the trade-off)' % (text, p['practical_days'], slow)}
        else:
            v = {'verdict': 'practical', 'why': 'finishes in %s (buffered), within %g days' % (text, p['practical_days'])}
    if cwhy:
        v['why'] += '; ' + cwhy
    return v


def _finetune(p, units, offer, offers, readings):
    """FINE-TUNE feasibility and practicality, apart from training from scratch: QLoRA on a pretrained base of
    `params`, on the training substrate."""
    usable = units['trainable_params'] * au.TRAIN_BYTES_PER_PARAM
    ceiling = au.finetunable_params(usable)
    aftu = au.finetune_job_aftu(p['params'], p['finetune_tokens'])
    aftu_buf = aftu * p['buffer']
    rate_h = units.get('aftu_per_hour')
    hours = aftu_buf / rate_h if rate_h else None
    out = {'method': 'QLoRA', 'base_params': au.fmt_params(p['params']), 'tokens': au.fmt_params(p['finetune_tokens']),
           'aftu_bare': co._r(aftu), 'aftu_buffered': co._r(aftu_buf), 'aftu_per_day': co._r(rate_h * 24) if rate_h else None,
           'rate_basis': au.FINETUNE_RATE_BASIS, 'units': au.AFTU_TEXT,
           'memory_gb': round(p['params'] * au.QLORA_BYTES_PER_PARAM / 1e9, 2), 'finetunes_up_to': au.fmt_params(ceiling),
           'time': {'bare_text': au.fmt_duration(aftu / rate_h, True) if hours else None,
                    'buffered_text': au.fmt_duration(hours, True), 'buffered_hours': co._r(hours)},
           'basis': au.FINETUNE_BASIS}
    cost, cwhy = _cost(offer, hours, p) if hours else (None, '')
    out['cost'] = {'usd_buffered': round(cost, 2) if cost is not None else None, 'note': cwhy}
    if ceiling < p['params']:
        k = {'headroom': p['headroom'], 'stack': p['stack']}
        holders = [_g(o, 'name') for o in offers
                   if au.finetunable_params(co._offer_units(o, k)['trainable_params'] * au.TRAIN_BYTES_PER_PARAM) >= p['params']]
        holders += ['node:%s' % _g(r, 'node_name') for r in readings
                    if au.finetunable_params(_node_rate(r, p)['trainable_params'] * au.TRAIN_BYTES_PER_PARAM) >= p['params']]
        out['feasible'] = {'verdict': 'infeasible', 'why': 'it cannot hold the 4-bit base (%.1f GB; room for %s): no '
                           'amount of time helps' % (out['memory_gb'], out['finetunes_up_to']),
                           'could_hold_it': holders or ['none of the recorded offers or nodes']}
        out['practical'] = {'verdict': 'n/a', 'why': 'not feasible'}
    elif hours is None:
        out['feasible'] = {'verdict': 'unknown', 'why': 'its AFTU rate is unknown'}
        out['practical'] = {'verdict': 'n/a', 'why': 'its time is unknown'}
    else:
        out['feasible'] = {'verdict': 'feasible', 'why': 'it holds the 4-bit base and finishes, in %s (buffered)'
                           % out['time']['buffered_text']}
        out['practical'] = _judge(p, hours, cost, out['time']['buffered_text'], cwhy)
    return out


def _run_target(p, offers, readings, benchmarks=()):
    """(description, bandwidth B/s, bandwidth fraction, usable bytes, basis) of where the model RUNS: the run
    substrate, or the training one. Running needs no cluster: on the isle, the best single node (replicas add streams,
    not a larger or faster model)."""
    kind = p['run_substrate_kind'] or p['substrate_kind']
    name = p['run_substrate'] if p['run_substrate_kind'] else p['substrate']
    if kind == 'cluster':                                  # running needs no cluster: the member that decodes fastest
        mem, why = _parse_members(name)
        if mem is None:
            return None, why
        got = [_run_target(dict(p, run_substrate_kind=k, run_substrate=n), offers, readings, benchmarks) for k, n in set(mem)]
        got = [g for g in got if g[0] is not None]
        if not got:
            return None, 'no member has a known bandwidth'
        return max(got, key=lambda g: (g[1] * g[2], g[3]))
    if kind == 'offer':
        o = next((x for x in offers if _g(x, 'name') == name), None)
        if o is None:
            return None, 'no ComputeOffer named %r' % name
        e = au.efficiency(_g(o, 'backend') or '', p['stack'], _g(o, 'train_efficiency'), _g(o, 'bw_efficiency'))
        return ({'kind': 'offer', 'name': name, 'backend': _g(o, 'backend')}, float(_g(o, 'mem_gbps') or 0) * 1e9,
                e['bw'], float(_g(o, 'memory_gb') or 0) * 1e9 * p['headroom'], e['basis'])
    if kind == 'benchmark':
        b = _bench(name, benchmarks)
        if b is None:
            return None, 'no AcceleratorBenchmark for %r' % name
        u = bm.measured_rate(b, p['headroom'], _bench_ram(b, readings))
        return ({'kind': 'benchmark', 'name': _g(b, 'name'), 'backend': _g(b, 'backend')}, u['decode_bytes_s'], 1.0,
                u['usable_bytes'], 'measured')
    rows = list(readings) if kind == 'isle' else [r for r in readings if _g(r, 'node_name') == name]
    if not rows:
        return None, ('no compute reading for node %r' % name) if kind == 'node' else 'no compute readings for the isle'
    best = max(rows, key=lambda r: float(_g(r, 'mem_gbps') or 0))
    return ({'kind': 'node', 'name': _g(best, 'node_name'), 'backend': 'cpu'}, float(_g(best, 'mem_gbps') or 0) * 1e9,
            au.STACKS['cpu']['bw'], float(_g(best, 'ram_available_mb') or 0) * _MIB * p['headroom'], 'measured')


def _running(p, offers, readings, benchmarks=()):
    """AIU feasibility, apart from training: can the substrate hold the model at some precision, and does it decode
    at least min_tokens_per_s. Picks the highest precision that does both."""
    t = _run_target(p, offers, readings, benchmarks)
    if t[0] is None:
        return {'verdict': 'unknown', 'practical': 'n/a', 'why': t[1]}
    desc, bw, frac, usable, basis = t
    opts = au.run_options(p['params'], bw, frac, usable)
    aiu_h = au.aiu_per_hour(bw, frac)
    out = {'on': desc, 'options': opts, 'aiu_per_hour': co._r(aiu_h), 'min_tokens_per_s': p['min_tokens_per_s'],
           'runs_up_to': au.fmt_params(au.runnable_params(usable)), 'bandwidth_basis': basis}
    fits = [o for o in opts if o['fits']]
    timed = [o for o in fits if o['tokens_per_s']]
    good = [o for o in timed if o['tokens_per_s'] >= p['min_tokens_per_s']]
    if not fits:
        out.update(verdict='infeasible', why='it cannot hold %s parameters even at int4 (%.3g GB; room for %s): no '
                   'setting helps' % (au.fmt_params(p['params']), opts[-1]['memory_gb'], out['runs_up_to']),
                   practical='n/a')
    elif not timed:
        out.update(verdict='unknown', why='it holds it, but its decoding speed is unknown (no stated bandwidth, or '
                   'an ASIC with no stated bandwidth efficiency)', practical='n/a')
    elif not good:
        best = max(timed, key=lambda o: o['tokens_per_s'])
        out.update(verdict='feasible', practical='impractical', quant=best['quant'], tokens_per_s=best['tokens_per_s'],
                   why='it holds it and runs, but at %g tokens/s at best (%s), under the %g asked'
                   % (best['tokens_per_s'], best['quant'], p['min_tokens_per_s']))
    else:
        g = good[0]
        out.update(verdict='feasible', practical='practical', quant=g['quant'], tokens_per_s=g['tokens_per_s'],
                   why='runs at %s, %g tokens/s (%.3g GB)' % (g['quant'], g['tokens_per_s'], g['memory_gb']))
    return out


def _rows(manager, cls):
    return co._rows(manager, cls)


def plan_training(manager, plan='', _weigh=True, **fields):
    if plan:
        row = next((r for r in _rows(manager, ROW) if _g(r, 'name') == plan), None)
        if row is None:
            return {'ok': False, 'error': 'no TrainingPlan named %r' % plan}
        base = {f: _g(row, f) for f in FIELDS}
        base.update({k: v for k, v in fields.items() if v not in (None, '')})
        fields = base
    return estimate(fields, _rows(manager, co.ROW), _rows(manager, 'NodeComputeReading'), _rows(manager, bm.ROW),
                    _weigh=_weigh)


def training_plans(manager):
    out = [plan_training(manager, plan=_g(r, 'name')) for r in _rows(manager, ROW)]
    return {'ok': True, 'plans': sorted(out, key=lambda x: str(x.get('plan'))), 'count': len(out)}


def record_training_plan(manager, **fields):
    if not fields.get('name'):
        return {'ok': False, 'error': 'a plan needs a name'}
    p, why = _clean(fields)
    if p is None:
        return {'ok': False, 'error': why}
    keep = {f: (p[f] if f in p else fields.get(f, '')) for f in FIELDS}
    keep['name'] = fields['name']
    keep['tokens'] = float(fields.get('tokens') or 0)          # 0 stays 0: tokens_per_param decides
    table = ac._table(manager, ROW)
    row = next((r for r in table.values() if _g(r, 'name') == keep['name']), None)
    if row is None:
        if isinstance(manager, ac.SimpleNamespace):
            table[keep['name']] = dict(keep)
        else:
            from resources.objects.inventory.TrainingPlan import TrainingPlan
            TrainingPlan(manager=manager, **keep)
    else:
        for k, v in keep.items():
            if isinstance(row, dict):
                row[k] = v
            else:                                  # a live row: setattr (row[k] = setattr(...) indexed the row)
                setattr(row, k, v)
    ac._persist(manager, 'training-plan')
    return dict(plan_training(manager, plan=keep['name']), saved=keep['name'])


# ---------------------------------------------------------------- the memory ladder (aic-7)
RUNGS_GB = (6, 8, 12, 16, 24, 32, 48, 64, 96)   # 6 / 8 GB: laptop and entry cards (CUDA 7.5+)
LADDER_MODELS = (1e6, 1e7, 1e8, 5e8, 1e9, 2e9, 7e9, 13e9, 30e9, 70e9)


def _list(v, default):
    if v in (None, '', []):
        return list(default)
    if isinstance(v, (list, tuple)):
        return [float(x) for x in v]
    return [float(x) for x in str(v).replace(' ', '').split(',') if x]


def memory_rungs(manager=None, rungs='', models='', headroom='', tflops='', gbps='', backend='', stack='',
                 buffer='', practical_days='', finetune_tokens='', min_tokens_per_s='', count='', link_gbps='',
                 step_tokens='', micro_tokens='', sync_every='', offers=None):
    """THE MEMORY LADDER: for each GPU memory rung, what can be trained from scratch, fine-tuned (QLoRA) and run, as
    three verdicts per model size. Memory alone decides FEASIBLE. PRACTICAL needs a speed: give tflops (and gbps for
    running), or read the cards on record at that rung (ComputeOffer rows of that memory), each judged by the same
    rules as a training plan. Per card, added_usd = the card, plus its host when it needs one (a card that goes in a
    computer you have, slot powered, counts the card alone; an unpriced host leaves it None); per rung the cheapest
    added, with what it makes practical. count > 1: each rung is that many such cards over a link_gbps network (training and
    fine-tuning shard over them, paying the network; running is per card, since a copy needs no cluster)."""
    try:
        rungs_l, models_l = _list(rungs, RUNGS_GB), _list(models, LADDER_MODELS)
        k = {'headroom': float(headroom or 0.7), 'buffer': float(buffer or 1.2),
             'practical_days': float(practical_days or 14), 'finetune_tokens': float(finetune_tokens or 1e8),
             'min_tokens_per_s': float(min_tokens_per_s or 5), 'tflops': float(tflops or 0), 'gbps': float(gbps or 0),
             'backend': backend or 'cuda', 'stack': stack or 'tuned', 'count': float(count or 1),
             'link_gbps': float(link_gbps or DEFAULTS['link_gbps']),
             'step_tokens': float(step_tokens or DEFAULTS['step_tokens']),
             'micro_tokens': float(micro_tokens or DEFAULTS['micro_tokens']),
             'sync_every': float(sync_every or 1)}
    except ValueError as exc:
        return {'ok': False, 'error': 'not a number: %s' % exc}
    if not rungs_l or not models_l or any(x <= 0 for x in rungs_l + models_l) or not 0 < k['headroom'] <= 1 \
            or k['buffer'] < 1 or k['count'] < 1 or k['count'] != int(k['count']) \
            or not (k['link_gbps'] > 0 and k['step_tokens'] > 0 and k['micro_tokens'] > 0) \
            or k['sync_every'] < 1 or k['sync_every'] != int(k['sync_every']):
        return {'ok': False, 'error': 'rungs and models > 0; headroom in (0, 1]; buffer >= 1; count a whole number '
                                      '>= 1; link_gbps, step_tokens, micro_tokens > 0; sync_every a whole number >= 1'}
    n = int(k['count'])
    if k['stack'] not in au.STACK_NAMES or k['backend'] not in au.STACKS:
        return {'ok': False, 'error': 'stack: %s; backend: %s' % (', '.join(au.STACK_NAMES), ', '.join(au.STACKS))}
    if offers is None:
        offers = _rows(manager, co.ROW) if manager is not None else []
    out = []
    for gb in sorted(rungs_l):
        usable = gb * 1e9 * k['headroom']
        u = au.rate(k['tflops'] * 1e12, k['gbps'] * 1e9, usable, k['backend'], k['stack']) if k['tflops'] or k['gbps'] \
            else None
        cells = []
        for p in sorted(models_l):
            c = {'params': au.fmt_params(p)}
            eff = 1.0
            if n > 1 and u and u['atu_per_hour']:
                strat, eff, _, _ = cluster_efficiency(p, n, usable, u['atu_per_hour'] * au.ATU_FLOP / 3600.0,
                                                      k['link_gbps'], k['step_tokens'], k['micro_tokens'],
                                                      k['sync_every'])
                c['cluster'] = {'strategy': strat, 'efficiency': round(eff, 3)}
            for axis, fits, job, rate in (
                    ('train', au.trainable_params(usable * n) >= p, au.optimal_atu(p) * k['buffer'],
                     u and u['atu_per_hour'] and u['atu_per_hour'] * n * eff),
                    ('finetune', au.finetunable_params(usable * n) >= p,
                     au.finetune_job_aftu(p, k['finetune_tokens']) * k['buffer'],
                     u and u['aftu_per_hour'] and u['aftu_per_hour'] * n * eff)):
                if not fits:
                    c[axis] = {'feasible': 'infeasible', 'practical': 'n/a'}
                elif rate:
                    h = job / rate
                    c[axis] = {'feasible': 'feasible', 'time': au.fmt_duration(h, True),
                               'practical': 'practical' if h <= k['practical_days'] * 24 else 'impractical'}
                else:
                    c[axis] = {'feasible': 'feasible', 'practical': 'needs a speed'}
            opts = au.run_options(p, k['gbps'] * 1e9, (u or {}).get('bw_fraction') or 0, usable)
            fit = [o for o in opts if o['fits']]
            if not fit:
                c['run'] = {'feasible': 'infeasible', 'practical': 'n/a'}
            elif k['gbps']:
                ok = [o for o in fit if (o['tokens_per_s'] or 0) >= k['min_tokens_per_s']]
                best = ok[0] if ok else max(fit, key=lambda o: o['tokens_per_s'] or 0)
                c['run'] = {'feasible': 'feasible', 'quant': best['quant'], 'tokens_per_s': best['tokens_per_s'],
                            'practical': 'practical' if ok else 'impractical'}
            else:
                c['run'] = {'feasible': 'feasible', 'quant': fit[0]['quant'], 'practical': 'needs a speed'}
            cells.append(c)
        cards = []
        for o in offers:
            if abs(float(_g(o, 'memory_gb') or 0) * max(1, int(_g(o, 'gpus') or 1)) - gb) >= 0.5:
                continue
            prac, slow = {'train': [], 'finetune': [], 'run': []}, []
            for p in sorted(models_l):
                e = estimate({'params': p, 'substrate': _g(o, 'name'), 'headroom': k['headroom'], 'stack': k['stack'],
                              'buffer': k['buffer'], 'practical_days': k['practical_days'],
                              'finetune_tokens': k['finetune_tokens'], 'min_tokens_per_s': k['min_tokens_per_s'],
                              'count': n, 'link_gbps': k['link_gbps'], 'step_tokens': k['step_tokens'],
                              'micro_tokens': k['micro_tokens'], 'sync_every': k['sync_every']},
                             [o])
                if not e.get('ok'):
                    continue
                for axis, v in (('train', e['practical']['verdict']), ('finetune', e['finetune']['practical']['verdict']),
                                ('run', e['running'].get('practical'))):
                    if v == 'practical':
                        prac[axis].append(au.fmt_params(p))
                    elif v == 'practical-slow' and axis == 'train':
                        slow.append(au.fmt_params(p))
            box, _ = _cost(o, 0.0, {'count': 1, 'kwh_price': 0.0, 'usd_per_eur': 1.10, 'link_gbps': 1.0}) \
                if _g(o, 'kind') == 'buy' else (None, '')
            host_unpriced = bool(_g(o, 'needs_host')) and not _g(o, 'host_price')
            cards.append({'name': _g(o, 'name'), 'gpu_name': _g(o, 'gpu_name'), 'kind': _g(o, 'kind'),
                          'added_usd': None if host_unpriced or box is None else round(box, 2),
                          'price': _g(o, 'price'), 'currency': _g(o, 'currency'), 'backend': _g(o, 'backend'),
                          'verified': bool(_g(o, 'verified')), 'practical_up_to': {
                              a: (v[-1] if v else None) for a, v in prac.items()},
                          'slow_up_to': slow[-1] if slow else None})
        bought = [c for c in cards if c['added_usd'] is not None]
        cheapest = min(bought, key=lambda c: c['added_usd'], default=None)
        out.append({'memory_gb': gb, 'count': n,
                    'cheapest_added': ({'name': cheapest['name'], 'usd': cheapest['added_usd'],
                                           'practical_up_to': cheapest['practical_up_to']} if cheapest else None), 'trains_up_to': au.fmt_params(au.trainable_params(usable * n)),
                    'finetunes_up_to': au.fmt_params(au.finetunable_params(usable * n)),
                    'runs_up_to_int4': au.fmt_params(au.runnable_params(usable)),
                    'runs_up_to_bf16': au.fmt_params(usable / au.RUN_BYTES_PER_PARAM['bf16']),
                    'models': cells, 'cards_on_record': cards})
    return {'ok': True, 'knobs': k, 'rungs': out,
            'basis': 'feasible = memory only (train 16 B/param, fine-tune 0.75, run 2 / 1 / 0.5625 at bf16 / int8 / int4, '
                     'all x headroom); practical = the same rules as a training plan at the speed given (compute-optimal '
                     'training, buffered); without a speed, see the cards on record with pol resources train-plan'}
