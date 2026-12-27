#    Copyright (C) 2020  Dustin Etts
#    GNU GPLv3 — see LICENSE.

"""ai-11 selftest: the isle holds a Featherless key and makes requests with it.

No network and no real secret: the secret and config files are redirected to a temporary directory and the
outbound HTTP call is replaced by a recorder. Run: PYTHONPATH=. python3 -m polariApiServer.featherless_selftest
"""

import io
import json
import os
import stat
import sys
import tempfile
import urllib.error
from pathlib import Path

PASS = FAIL = 0
FAKE_KEY = 'fl-SELFTEST-not-a-real-key-0123456789'


def check(label, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f'PASS: {label}')
    else:
        FAIL += 1
        print(f'FAIL: {label} {extra}')


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def main():
    from polariApiServer import reasoning_config as rc
    from polariApiServer import featherless_client as fc
    from polariApiServer import outbound
    from polariApiServer import reasoning_provider as rp
    from polariApiServer.providersAPI import providersAPI

    tmp = Path(tempfile.mkdtemp(prefix='fl-selftest-'))
    real = (rc._DATA, rc._CONFIG_FILE, rc._SECRET_FILE, outbound.http_request, os.environ.pop('FEATHERLESS_API_KEY', None),
            os.environ.pop('POLARI_REASONING_PROVIDER', None))
    rc._DATA, rc._CONFIG_FILE, rc._SECRET_FILE = tmp, tmp / 'reasoning_config.json', tmp / 'reasoning_secrets.json'
    sent = []
    replies = []

    def fake_http(kind, name, method, url, headers=None, data=None, timeout=None, lib='requests', **kw):
        sent.append(dict(kind=kind, name=name, method=method, url=url, headers=dict(headers or {}),
                         body=json.loads(data) if data else None, timeout=timeout, lib=lib))
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return _Resp(json.dumps(r).encode())
    outbound.http_request = fake_http
    try:
        st = rc.provider_status('featherless')
        check('ai-11: featherless is a registered provider with a fixed endpoint; not ready without a key '
              'and a model, and it says why',
              'featherless' in rc.PROVIDER_REGISTRY and st['base_url'] == 'https://api.featherless.ai/v1'
              and not st['ready'] and any('FEATHERLESS_API_KEY' in n for n in st['needs'])
              and any('model' in n for n in st['needs']), st)

        rc.set_secret('featherless', FAKE_KEY)
        mode = stat.S_IMODE(os.stat(rc._SECRET_FILE).st_mode)
        st = rc.provider_status('featherless')
        check('ai-11: the key is stored chmod 600 and status reports only a boolean (never the key)',
              mode == 0o600 and st['has_credential'] is True and FAKE_KEY not in json.dumps(rc.all_status()),
              oct(mode))
        check('ai-11: with a key but no model it is still not ready (Featherless loads no default model)',
              not st['ready'] and st['needs'] == ["set model (a Hugging Face id from the provider's catalogue)"],
              st['needs'])

        rc.set_active('featherless', {'model': 'Qwen/Qwen3.8-27B', 'api_key': 'must-not-be-stored'})
        st = rc.provider_status('featherless')
        cfg_text = rc._CONFIG_FILE.read_text()
        check('ai-11: select with a model makes it ready; an api_key in settings is dropped, never written '
              'to the config file',
              st['ready'] and st['settings'] == {'model': 'Qwen/Qwen3.8-27B'}
              and 'must-not-be-stored' not in cfg_text and FAKE_KEY not in cfg_text, st)

        replies.append({'id': 'x', 'choices': [{'message': {'role': 'assistant', 'content': 'pong'}}]})
        out = fc.chat('Qwen/Qwen3.8-27B', [{'role': 'user', 'content': 'ping'}], max_tokens=8)
        s = sent[-1]
        check('ai-11: chat sends POST /v1/chat/completions through the outbound seam (provider/featherless), '
              'bearer key in the header, model by Hugging Face id in the body',
              s['method'] == 'POST' and s['url'] == 'https://api.featherless.ai/v1/chat/completions'
              and (s['kind'], s['name'], s['lib']) == ('provider', 'featherless', 'urllib')
              and s['headers']['Authorization'] == f'Bearer {FAKE_KEY}'
              and s['body'] == {'model': 'Qwen/Qwen3.8-27B', 'messages': [{'role': 'user', 'content': 'ping'}],
                                'max_tokens': 8}
              and out['choices'][0]['message']['content'] == 'pong', s)
        check('ai-11: the key is only in the Authorization header, nowhere in the body or the URL',
              FAKE_KEY not in json.dumps(s['body']) and FAKE_KEY not in s['url'])

        replies.append({'object': 'list', 'data': [
            {'id': 'Qwen/Qwen3.8-27B', 'model_class': 'qwen3-27b', 'context_length': 32768,
             'concurrency_cost': 2, 'is_gated': False, 'owned_by': 'x', 'pricing': {'input': 0.1}}]})
        rows = fc.models()
        check('ai-11: models lists the catalogue, trimmed to the fields the store shows',
              sent[-1]['url'] == 'https://api.featherless.ai/v1/models' and sent[-1]['method'] == 'GET'
              and rows == [{'id': 'Qwen/Qwen3.8-27B', 'model_class': 'qwen3-27b', 'context_length': 32768,
                            'concurrency_cost': 2, 'is_gated': False, 'pricing': {'input': 0.1},
                            'features': None}], rows)

        err_body = json.dumps({'error': f'invalid key {FAKE_KEY}'}).encode()
        replies.append(urllib.error.HTTPError('https://api.featherless.ai/v1/chat/completions', 401, 'no',
                                              {}, io.BytesIO(err_body)))
        try:
            fc.chat('m', [])
            got = None
        except fc.FeatherlessError as e:
            got = e
        check('ai-11: an HTTP error raises FeatherlessError with its status, and the key is scrubbed from '
              'the message even if the server echoes it',
              got is not None and got.status == 401 and FAKE_KEY not in str(got) and '[key]' in str(got),
              str(got))

        # the assistant: one tool round, then text
        replies.extend([
            {'choices': [{'message': {'role': 'assistant', 'content': None, 'tool_calls': [
                {'id': 'c1', 'type': 'function', 'function': {'name': 'no_such_tool', 'arguments': '{}'}}]}}]},
            {'choices': [{'message': {'role': 'assistant', 'content': 'done'}}]}])
        prov = rp.build_provider('featherless')
        n0 = len(sent)
        r = prov.respond('hello', {'class_counts': {'A': 1}, 'object_types': 1})
        second = sent[n0 + 1]['body']['messages']
        check('ai-11: build_provider gives the Featherless assistant; its tool loop sends the tool result '
              'back and returns the shared envelope',
              isinstance(prov, rp.FeatherlessReasoningProvider) and r['reply'] == 'done'
              and r['mode'] == 'model' and r['model'] == 'Qwen/Qwen3.8-27B'
              and second[-1]['role'] == 'tool' and second[-1]['tool_call_id'] == 'c1'
              and second[-2]['tool_calls'][0]['id'] == 'c1' and sent[n0]['body'].get('tools'), r)

        replies.append({'choices': [{'message': {'role': 'assistant', 'content': 'pong'}}]})
        v = rc.validate('featherless', rp.build_provider)
        check('ai-11: validate probes it and answers ok without the key', v['ok'] and FAKE_KEY not in json.dumps(v),
              v)

        class _Req:
            def __init__(self, body):
                self._b = body

            def get_media(self):
                return self._b

        class _Res:
            def set_header(self, *a):
                pass
        api = providersAPI(None)
        replies.append({'data': [{'id': 'a/b'}]})
        res = _Res()
        api.on_post(_Req({'action': 'models', 'provider': 'featherless'}), res)
        res2 = _Res()
        api.on_post(_Req({'action': 'models', 'provider': 'anthropic'}), res2)
        check('ai-11: POST /ai/providers {action: models} lists the Featherless catalogue; refused for other '
              'providers', res.media.get('ok') and res.media['models'][0]['id'] == 'a/b'
              and 'error' in res2.media, (res.media, res2.media))

        rc._SECRET_FILE.unlink()
        try:
            fc.chat('m', [])
            nc = False
        except fc.FeatherlessNotConfigured:
            nc = True
        check('ai-11: with no key stored, a request refuses before any send', nc and not replies)
    finally:
        rc._DATA, rc._CONFIG_FILE, rc._SECRET_FILE, outbound.http_request = real[:4]
        if real[4] is not None:
            os.environ['FEATHERLESS_API_KEY'] = real[4]
        if real[5] is not None:
            os.environ['POLARI_REASONING_PROVIDER'] = real[5]
        for f in tmp.iterdir():
            f.unlink()
        tmp.rmdir()
    print(f'{PASS}/{PASS + FAIL} checks passed')
    return 0 if FAIL == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
