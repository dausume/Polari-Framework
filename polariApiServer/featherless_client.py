#    Copyright (C) 2020  Dustin Etts
#    GNU GPLv3 — see LICENSE.

"""Featherless serverless inference: the isle's client (ai-11, Dustin 2026-12-23).

The isle holds the key and makes the requests. The key lives where every provider key lives: the
chmod-600, git-ignored secret file of `reasoning_config` (provider name 'featherless'), or the env var
FEATHERLESS_API_KEY. A human enters it through the store's password field (/ai/providers set_auth); no AI
channel carries it, and no read, log, error or outbound record returns it.

No SDK: plain urllib through the outbound seam (`outbound.http_request`, system 'provider' / 'featherless'),
so every send is on the traffic map and under the traffic policy, and TLS is verified.

Facts (featherless.ai/docs, read 2026-12-23):
- OpenAI-compatible at https://api.featherless.ai/v1; `Authorization: Bearer <key>`.
- A model is chosen PER REQUEST by its Hugging Face id (`model`); nothing to load first. Public HF models
  with 100+ downloads become available automatically; fewer -> ask Featherless. Private models: Pay-As-You-Go
  with a connected Hugging Face account, up to 10 slots, compatible classes up to 72B, full safetensors
  weights at fp16 (not LoRA, not GGUF).
- GET /v1/models lists the catalogue (id, model_class, context_length, concurrency_cost, pricing, is_gated).
- Serverless is inference only. Training is Featherless GPU Cloud: a separate console with its own credit and
  its own scoped API keys (see appstore.custom.agent_hosting).
"""

import json
import urllib.error

from polariApiServer import outbound

BASE_URL = 'https://api.featherless.ai/v1'
PROVIDER = 'featherless'
TIMEOUT_S = 120
#: error bodies are cut to this many characters (they never carry the key; this keeps responses small)
ERROR_CHARS = 500


class FeatherlessNotConfigured(RuntimeError):
    """No key stored for 'featherless'."""


class FeatherlessError(RuntimeError):
    """Featherless answered with an HTTP error. `.status` is the code; the message is its (cut) body."""

    def __init__(self, status, message):
        super().__init__(f'featherless HTTP {status}: {message}')
        self.status = status


def _rc():
    from polariApiServer import reasoning_config
    return reasoning_config


def _key(api_key=None):
    key = api_key or _rc().get_secret(PROVIDER)
    if not key:
        raise FeatherlessNotConfigured(
            "no Featherless API key: enter it in the store (Featherless -> bind), which stores it on the backend")
    return key


def _scrub(text, key):
    return text.replace(key, '[key]') if key else text


def request(method, path, body=None, *, api_key=None, auth=True, timeout=TIMEOUT_S, base_url=BASE_URL):
    """One request -> the decoded JSON. Raises FeatherlessNotConfigured, FeatherlessError (HTTP), or the
    transport's URLError."""
    headers = {'Accept': 'application/json'}
    key = _key(api_key) if auth else None
    if key:
        headers['Authorization'] = f'Bearer {key}'
    data = None
    if body is not None:
        data = json.dumps(body).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    url = base_url.rstrip('/') + '/' + path.lstrip('/')
    try:
        with outbound.http_request('provider', PROVIDER, method, url, headers=headers, data=data,
                                   timeout=timeout, lib='urllib') as resp:
            raw = resp.read()
    except urllib.error.HTTPError as err:
        try:
            msg = err.read().decode('utf-8', 'replace')
        except Exception:  # noqa: BLE001
            msg = ''
        raise FeatherlessError(err.code, _scrub(msg, key)[:ERROR_CHARS]) from None
    return json.loads(raw.decode('utf-8')) if raw else {}


def models(**kw):
    """The catalogue, trimmed: id, model_class, context_length, concurrency_cost, is_gated, pricing, features.
    The list is public; the key is sent when one is stored (so gated/private models can show)."""
    has_key = bool(kw.get('api_key') or _rc().get_secret(PROVIDER))
    d = request('GET', '/models', auth=has_key, **kw)
    rows = d.get('data', d) if isinstance(d, dict) else d
    keep = ('id', 'model_class', 'context_length', 'concurrency_cost', 'is_gated', 'pricing', 'features')
    return [{k: r.get(k) for k in keep} for r in (rows or []) if isinstance(r, dict)]


def chat(model, messages, **params):
    """POST /chat/completions. `model` is a Hugging Face id. Any OpenAI parameter passes through
    (max_tokens, temperature, tools, ...). Returns Featherless's JSON."""
    if not model:
        raise ValueError('chat needs a model: a Hugging Face id from the Featherless catalogue')
    api_key = params.pop('api_key', None)
    timeout = params.pop('timeout', TIMEOUT_S)
    return request('POST', '/chat/completions', dict(params, model=model, messages=messages),
                   api_key=api_key, timeout=timeout)


def status():
    """Readiness without a network call: is a key stored, which model is set. Never the key."""
    rc = _rc()
    st = rc.provider_status(PROVIDER)
    return {'provider': PROVIDER, 'base_url': BASE_URL, 'has_key': st['has_credential'],
            'model': st['settings'].get('model'), 'ready': st['ready'], 'needs': st['needs']}
