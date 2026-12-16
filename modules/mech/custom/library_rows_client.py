"""
@module mech.custom.library_rows_client

Test-only client for the parts-library suites: answers the calls the retired read-only doors (category_api,
implementation_api - removed 2026-12-09 on Dustin's go, replaced by the MechLibrary* / MechImplementation* rows and the
mech-library-* analyses) used to answer, from those analyses and rows. Same simulate_get / status_code / json / content
shape as a falcon TestClient, so the suites assert the same contract without any door.
"""
import base64
from types import SimpleNamespace

from mech.custom import library_rows as lib


class _Result:
    def __init__(self, status, payload=None, content=b'', content_type='', headers=None):
        self.status_code, self.json, self.content = status, payload, content
        self.content_type, self.headers = content_type, headers or {}


class LibraryClient:
    """Test-only: answers the library suites' door calls by running the mech-library-* analyses against a stub object
    tree, and the two listing doors from rows (refresh, then the rows rebuilt into the door's payload)."""

    def __init__(self):
        self.m = SimpleNamespace(objectTables={})

    def _download(self, out, extra=None):
        if not out['ok']:
            return _Result(out['status'], {'ok': False, 'error': out['error']})
        data = out['text'].encode('utf-8') if 'text' in out else base64.b64decode(out['data_base64'])
        return _Result(200, None, data, out['content_type'],
                       {'content-disposition': 'attachment; filename="%s"' % out['filename'], **(extra or {})})

    def simulate_get(self, path, **_):
        if path.startswith('solution:'):          # a row's download_url: the solution the page's Download runs
            from urllib.parse import parse_qsl
            name, _, q = path[len('solution:'):].partition('?')
            a = dict(parse_qsl(q))
            if name == 'mech-run-library-definition':
                return self._download(lib.library_definition(self.m, **a))
            if name == 'mech-run-library-asset':
                out = lib.library_asset(self.m, **a)
                return self._download(out, {'etag': '"%s"' % out.get('sha256', '')})
            raise AssertionError('no analysis answers %s' % path)
        rest = path.strip('/').split('/')[2:]
        if rest == ['part-categories']:
            out = lib.refresh_library(self.m)['categories']
            return _Result(200, lib.categories_view(self.m)) if out['ok'] else _Result(503, {'ok': False, 'error': out['error']})
        if rest == ['implementations']:
            out = lib.refresh_library(self.m)['implementations']
            return _Result(200, lib.implementations_view(self.m)) if out['ok'] else _Result(503, {'ok': False, 'error': out['error']})
        if rest[0] == 'part-categories' and rest[2] == 'definitions':
            return self._download(lib.library_definition(self.m, category=rest[1], definition=rest[3]))
        if rest[0] == 'implementations' and rest[2] == 'assets':
            out = lib.library_asset(self.m, group=rest[1], implementation=rest[3])
            return self._download(out, {'etag': '"%s"' % out.get('sha256', '')})
        raise AssertionError('no analysis answers GET %s' % path)
