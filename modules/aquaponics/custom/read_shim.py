"""
@module aquaponics.custom.read_shim

The falcon stand-in the lifted aquaponics door handlers run on (custom/*_read.py, backend-first 2026-12-10), and the two
helpers the doors use to answer from them. A read gets query keys as keyword params and a POST body as `payload` (bytes
from the door, a dict from a solution); a non-200 status comes back on the payload as `http_status`, which the door moves
back onto the response, so the door's answers are unchanged.

@consumers aquaponics.custom.*_read, aquaponics.*_api
"""
import io
import json

import falcon

_REASON = {400: 'Bad Request', 404: 'Not Found', 409: 'Conflict', 422: 'Unprocessable Entity',
           500: 'Internal Server Error', 503: 'Service Unavailable'}


class Request:
    def __init__(self, params, payload=None):
        self.params = dict(params or {})
        # a door whose handler read falcon's req.media passes it deferred (`lambda: req.media`), so falcon still decides
        # an empty / non-JSON / malformed body (400 / 415) at the moment the handler reads it, as before
        self._media = payload if callable(payload) else None
        if self._media:
            payload = None
        raw = payload if isinstance(payload, (bytes, bytearray)) else (b'' if payload is None else json.dumps(payload).encode())
        self._raw = bytes(raw)
        self.bounded_stream = io.BytesIO(self._raw)
        self.content_length = len(self._raw) or None

    def get_param(self, name, default=None):
        return self.params.get(name, default)

    @property
    def media(self):
        """As falcon's req.media: no body and a malformed body are falcon's own 400s."""
        if self._media:
            return self._media()
        if not self._raw:
            raise falcon.MediaNotFoundError('JSON')
        try:
            return json.loads(self._raw)
        except ValueError as exc:
            raise falcon.MediaMalformedError('JSON') from exc


class Response:
    def __init__(self):
        self.status, self.media = None, None

    def out(self):
        media = self.media
        if self.status and not str(self.status).startswith('200') and isinstance(media, dict):
            media = dict(media, http_status=int(str(self.status)[:3]))
        return media


def door_query(request, path):
    """The query string as keyword params (path params win, as falcon's routing did)."""
    return {k: v for k, v in dict(request.params).items() if k not in path}


def door_answer(response, out):
    """The read's payload with its refusal status moved back onto the response (payload unchanged)."""
    if isinstance(out, dict) and 'http_status' in out:
        out = dict(out)
        code = out.pop('http_status')
        response.status = '%d %s' % (code, _REASON.get(code, ''))
    response.media = out
