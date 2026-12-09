"""
@module mech.custom.proof_recompute
@role A stored step proof made by another FreeCAD than the one of this device stays in use; its recompute under the
FreeCAD of now is put on the backend's batch-job queue (simulationLocks: no second ledger) and started by the batch
runner when this device has room (simulationLocks.batch_runner). Rulings (the user, 2026-12-08): "we can schedule recompute jobs that are done lazily, we should be careful
that if they fail we do not overwrite"; "do not wait until someone runs it, more like based in when there are
available resources".

What a recompute may do to what is stored:
  - it never changes or deletes a stored record: its result is a NEW MechAssemblyRun row beside the old one, named
    asm-proof:<hash>@freecad-<version>, whose engine_versions_json.recompute_of names the old row
  - a step whose recompute raises writes no record: the old one stays the served one
  - a recompute that comes out with a worse grade is kept beside the old record but held
    (engine_versions_json.held says why): the old record stays served, and the answer that reuses it names the row
    that disagrees
Served for a set of inputs: the record made by the FreeCAD of now when there is one, else the latest by another.

Knobs (environment):
  POLARI_MECH_STALE_PROOFS      schedule (default) | keep   keep = reuse and schedule nothing
  POLARI_MECH_RECOMPUTE_TRIES   3   after this many failed queue entries for one session under one FreeCAD version,
                                    no further one is scheduled (the stored records stay in use)

@consumers mech.custom.assembly_proof (find_record, step_record, prove_assembly), simulationLocks.runner (the pump
dispatches sim kind 'mech-proof-recompute' to recompute()), mech.mech_proof_recompute_selftest
"""
import os
import threading
import time

from mech.custom import assembly_geometry as ag
from mech.custom import assembly_steps as st
from mech.custom.library_rows import _all, _g

KIND = 'mech-proof-recompute'
RANK = {'invalid': 0, 'provisional': 1, 'valid': 2}
MODE = threading.local()            # .version = the FreeCAD a recompute runs under ('' outside a recompute)
STALE_KNOB, TRIES_KNOB = 'POLARI_MECH_STALE_PROOFS', 'POLARI_MECH_RECOMPUTE_TRIES'


def versions(rec):
    return st._jl(_g(rec, 'engine_versions_json'), {}) or {}


def made_by(rec):
    return str(versions(rec).get('freecad') or '')


def held(rec):
    return str(versions(rec).get('held') or '')


def records_of(manager, ih):
    return [r for r in _all(manager, 'MechAssemblyRun') if _g(r, 'inputs_sha256') == ih]


def pick(recs, current):
    """-> (served, stale, disagrees). served: the record an answer reuses (None when none is stored). stale: it was
    made by another FreeCAD than `current` (or names none) and no recompute under `current` is stored yet. disagrees:
    a held recompute under `current`, when there is one. `current` '' (not known): nothing is stale."""
    live = [r for r in recs if not held(r)]
    if not live:
        return None, False, None
    now = [r for r in live if current and made_by(r) == current]
    served = now[-1] if now else max(live, key=lambda r: str(versions(r).get('at') or ''))
    disagrees = next((r for r in recs if current and held(r) and made_by(r) == current), None)
    return served, bool(current) and not now and disagrees is None, disagrees


def recompute_fields(manager, name, served, grade, current):
    """What step_record needs to write a recompute BESIDE the served record: (row name, the extra keys of
    engine_versions_json), or (None, {}) when a row of that name is already stored (it is never rewritten)."""
    new = '%s@freecad-%s' % (name, current)
    if any(_g(r, 'name') == new for r in _all(manager, 'MechAssemblyRun')):
        return None, {}
    extra = dict(recompute_of=_g(served, 'name'), at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    old = _g(served, 'grade')
    if RANK.get(grade, -1) < RANK.get(old, -1):
        extra['held'] = ('grade %s under FreeCAD %s against %s in %s (FreeCAD %s): kept beside it, not served'
                         % (grade, current, old, _g(served, 'name'), made_by(served) or 'not recorded'))
    return new, extra


# ---- the queue ------------------------------------------------------------------------------------------------------

def session_ref(assembly, down, geometry_order, jigs):
    """One proof session as a queue reference: the assembly and the three choices its step hashes depend on."""
    return '%s|down=%s|order=%s|jigs=%s' % (assembly, ','.join('%g' % x for x in down),
                                           'yes' if geometry_order else 'no', jigs)


def parse_ref(ref):
    assembly, _, rest = str(ref).partition('|')
    kv = dict(x.split('=', 1) for x in rest.split('|') if '=' in x)
    jigs = kv.get('jigs', 'solid')
    return (assembly, tuple(float(x) for x in kv.get('down', '0,0,-1').split(',')), kv.get('order', 'yes') == 'yes',
            {'True': True, 'False': False}.get(jigs, jigs))


def _runs():
    """When a queued recompute runs, in words for the answer."""
    try:
        from simulationLocks.batch_runner import knobs
        if knobs()['mode'] == 'resources':
            return 'by itself, when this device has room (the batch-job runner)'
    except Exception:                                       # noqa: BLE001 - wording only
        pass
    return 'when someone runs the batch-job queue (the batch-job runner is off)'


def schedule(manager, assembly, down, geometry_order, jigs, stale, current, env=None):
    """Put the recompute of this session's stale steps on the batch-job queue (one entry per session; an entry
    already waiting is adopted). Never raises and never runs anything: -> dict(scheduled, entry | why)."""
    env = os.environ if env is None else env
    if (env.get(STALE_KNOB) or 'schedule').strip() != 'schedule':
        return dict(scheduled=False, steps=len(stale), why='%s is not "schedule": the stored results stay in use'
                    % STALE_KNOB)
    ref, tag = session_ref(assembly, down, geometry_order, jigs), 'FreeCAD %s' % current
    try:
        from simulationLocks.sim_queue import _entries, enqueue_entry
        tries = int(env.get(TRIES_KNOB) or 3)
        failed = [e for e in _entries(manager) if e.sim_kind == KIND and e.sim_ref == ref and e.state == 'failed'
                  and tag in (e.notes or '')]
        if len(failed) >= tries:
            return dict(scheduled=False, steps=len(stale), why='%d recompute tries under %s failed (knob %s = %d): '
                        'the stored results stay in use' % (len(failed), tag, TRIES_KNOB, tries))
        e = enqueue_entry(manager, KIND, ref, submitted_by='mech-assembly-step-proof', priority=-1,
                          notes='%d step(s) stored under another FreeCAD, to recompute under %s' % (len(stale), tag))
        return dict(scheduled=True, steps=len(stale), entry=e.name, runs=_runs())
    except Exception as exc:                                # noqa: BLE001 - the proof itself must not fail on this
        return dict(scheduled=False, steps=len(stale), why='the batch-job queue did not take it: %s' % str(exc)[:200])


def recompute(manager, ref):
    """The queued job (simulationLocks.runner dispatches it). Each stale step of the session through its kind's
    solution under the FreeCAD of now; see the module doc for what it may write. ok is False only when stale steps
    were tried and every one failed, or when nothing could start."""
    from mech.custom import assembly_proof as ap
    assembly, down, order, jigs = parse_ref(ref)
    ok, why = ag.freecad_available(manager)
    if not ok:
        return dict(ok=False, error=why, written=0)
    try:
        s = ap.session(manager, assembly, '', down, order, jigs)
    except Exception as exc:                                # noqa: BLE001 - a named failure, nothing written
        return dict(ok=False, error='the session did not build: %s' % str(exc)[:300], written=0)
    if not s.get('ok'):
        return dict(ok=False, error=s.get('error'), written=0)
    current = ag.freecad_install()['version']
    served_now, held_now, failed, order_ok = [], [], [], True
    MODE.version = current
    try:
        for stp in s['plan']['steps']:
            ih = ap.step_inputs_hash(s, stp)
            served, stale, _d = pick(records_of(manager, ih), current)
            if served is not None and stale:
                s['results']['_order_ok'] = order_ok
                try:
                    out = ap.run_solution(manager, ap.SOLUTION_OF[stp['kind']],
                                          dict(assembly=assembly, step=stp['id'], inputs_sha=ih))
                    (held_now if out.get('held') else served_now).append(
                        dict(step=stp['id'], record=out.get('record'), instead_of=_g(served, 'name'),
                             **({'held': out['held']} if out.get('held') else {})))
                except Exception as exc:                    # noqa: BLE001 - this step keeps its stored record
                    failed.append(dict(step=stp['id'], kept=_g(served, 'name'), error=str(exc)[:300]))
                served = pick(records_of(manager, ih), current)[0]
            if served is not None and not (st._jl(_g(served, 'path_json'), {}) or {}).get('clear', True):
                order_ok = False
    finally:
        MODE.version = ''
    written = len(served_now) + len(held_now)
    return dict(ok=bool(written) or not failed, assembly=assembly, freecad=current, written=written,
                served=served_now, held=held_now, failed=failed,
                note='no stored record was changed: each result is a new row beside the one it recomputes')
