"""
@module experiment_optimization.custom.baybe_engine

THE ENGINES SEAM for BayBE (Dustin 2026-12-18: "We should have BayBE in there allocated to one of the devices as an
engine on the isle that can be pinged by polari"). BayBE needs torch, which has no musl wheel, so the Alpine backend
image cannot carry it. It resolves through the Polari engines ladder, the same shape as tensormath's torch worker:

  1. BAYESOPT_ENGINES_URL set          -> that worker, ALWAYS (unreachable, or without baybe = refusal; a declared
                                       worker never silently falls back to local)
  2. knob unset, `import baybe` OK  -> this process
  3. nothing local                  -> the isle binding row (EngineProviderBinding 'baybe'), then the topology's
                                       provider for `experiment_optimization.engines`
                                       (`pol allocate experiment_optimization.engines <instance>`)
  4. nothing                        -> refusal naming the knob, the image and the provider module

The worker is polari-rf-node/prf-baybe-engines (python:3.12-slim + CPU torch + baybe; :9890; /capability +
/recommend). It carries the same baybe_solve.py; only plain JSON crosses the wire, never rows.
"""
import json
import os
import time
import urllib.error
import urllib.request

#: must NOT start with BAYBE_: BayBE's settings refuse to import when any unknown BAYBE_* environment variable is set
#: ("Unknown 'BAYBE_*' environment variables"), which broke a host where the knob and baybe are both present
KNOB = 'BAYESOPT_ENGINES_URL'
BINDING = 'baybe'
IMAGE = 'prf-baybe-engines'
PROVIDER_MODULE = 'experiment_optimization.engines'
REMOTE = 'remote'
RECOMMEND_TIMEOUT_S = 600
_CAP_CACHE = {}
_CAP_TTL_S = 30.0


class BaybeEngineError(RuntimeError):
    pass


def knob_url():
    return os.environ.get(KNOB, '').rstrip('/')


def local_available():
    try:
        import baybe  # noqa: F401
        return True, getattr(baybe, '__version__', '')
    except Exception as e:                                   # ImportError, or torch failing to load
        return False, '%s: %s' % (type(e).__name__, e)


def topology_url():
    try:
        from topology.engine_metering import binding_url
        bound = binding_url(BINDING)
        if bound:
            return bound
    except Exception:  # noqa: BLE001
        pass
    try:
        from topology.provider_registry import resolve_provider
        resolved = resolve_provider(PROVIDER_MODULE)
        if resolved.get('ok'):
            return resolved['url'].rstrip('/')
    except Exception:  # noqa: BLE001 - no topology (a selftest, a host tool): the ladder moves on
        pass
    return ''


def _open(method, target, timeout, means=None):
    from polariApiServer import outbound
    kw = dict(timeout=timeout, lib='urllib')
    if means:
        kw['means'] = means
    return outbound.http_request('engine', 'baybe', method, target, **kw)


def remote_capability(url, timeout=5):
    now = time.time()
    cached = _CAP_CACHE.get(url)
    if cached and now - cached[0] < _CAP_TTL_S:
        return cached[1]
    cap = None
    try:
        with _open('GET', '%s/capability' % url, timeout, means='probe') as response:
            cap = json.load(response)
    except Exception:  # noqa: BLE001
        cap = None
    _CAP_CACHE[url] = (now, cap)
    return cap


def _engine(cap):
    return (cap or {}).get('engines', {}).get('baybe', {}) if isinstance(cap, dict) else {}


def resolve(local=None):
    """{'how': 'remote' | 'local' | 'refused', 'where', 'why', 'version'}; local = a (ok, version) pair to use for
    rung 2 instead of probing (the bridge passes its own check)."""
    url = knob_url()
    if url:
        cap = remote_capability(url)
        if cap is None:
            return dict(how='refused', where=url, version='',
                        why='%s=%s is set but the worker is unreachable: refusing (a declared worker never silently '
                            'falls back to local)' % (KNOB, url))
        if not _engine(cap).get('available'):
            return dict(how='refused', where=url, version='',
                        why='%s=%s reached but that worker has no baybe (%s)' % (KNOB, url,
                                                                               _engine(cap).get('error', '')))
        return dict(how=REMOTE, where=url, why='knob', version=str(_engine(cap).get('version', '')))
    ok, ver = local if local is not None else local_available()
    if ok:
        return dict(how='local', where='this process (import baybe)', why='baybe is installed where the framework '
                                                                          'runs', version=str(ver))
    url = topology_url()
    if url:
        cap = remote_capability(url)
        if _engine(cap).get('available'):
            return dict(how=REMOTE, where=url, why='isle binding %r / topology provider %s' % (BINDING,
                                                                                               PROVIDER_MODULE),
                        version=str(_engine(cap).get('version', '')))
    return dict(how='refused', where='', version='',
                why='no BayBE engine: not importable here (%s; the backend image is Alpine, which has no torch '
                    'wheel), no %s worker, no live %s provider. Set %s, or allocate the %s worker on an isle device '
                    '(`pol allocate %s <instance>`)' % (ver, KNOB, PROVIDER_MODULE, KNOB, IMAGE, PROVIDER_MODULE))


def placement():
    return dict(engine='baybe', knob=KNOB, knob_value=knob_url(), binding=BINDING, provider_module=PROVIDER_MODULE,
                resolution=resolve(),
                ladder=['%s (always, or refusal)' % KNOB, 'import baybe in this process',
                        'isle binding %r, then topology provider %s (live only)' % (BINDING, PROVIDER_MODULE),
                        'refusal'],
                worker='polari-rf-node/prf-baybe-engines (docker-compose.baybe-engines.yml, :9890)',
                licence='BayBE Apache-2.0; PyTorch BSD-3-Clause')


def recommend_remote(url, problem, timeout=RECOMMEND_TIMEOUT_S):
    req = urllib.request.Request('%s/recommend' % url, data=json.dumps(problem).encode(),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with _open('POST', req, timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        try:
            return json.load(exc)
        except Exception:  # noqa: BLE001
            raise BaybeEngineError('worker %s: HTTP %s' % (url, exc.code))
    except Exception as exc:  # noqa: BLE001
        raise BaybeEngineError('worker %s unreachable: %s' % (url, exc))


def run(problem, resolution):
    """solve one problem where the resolution says; {'ok': False, 'error'} on any engine failure, never a raise"""
    try:
        if resolution['how'] == REMOTE:
            return recommend_remote(resolution['where'], problem)
        from experiment_optimization.custom.baybe_solve import solve
        return solve(problem)
    except Exception as exc:  # noqa: BLE001
        return dict(ok=False, error='%s: %s' % (type(exc).__name__, exc))
