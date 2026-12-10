"""
@module mech.custom.bench_client

Test-only: the old /api/mech/assembly-bench/* door calls answered by the mech-bench-* analyses (custom/bench_analyses)
against the object tree, and the two read doors from MechBenchDesign rows (what GET /MechBenchDesign serves). The door
(bench_api) was retired 2026-12-09 (Dustin's go); the Bench suite keeps its door-shaped calls through this client, so
it proves the analyses answer exactly what the door did. Moved here from bench_rows_selftest.
"""
from mech.custom import bench_rows

BASE = "/api/mech/assembly-bench"


class _Result:
    def __init__(self, status, payload=None, text=''):
        self.status_code, self.json, self.text = status, payload, text or ('' if payload is None else str(payload))


class AnalysisClient:
    """Test-only: answers the Bench suite's door calls by running the mech-bench-* analyses (custom/bench_analyses)
    against the object tree, and the two read doors from MechBenchDesign rows (what GET /MechBenchDesign serves).
    The suite then proves the analyses behave exactly like the doors they replace."""

    def __init__(self, manager):
        from mech.custom import bench_analyses as a
        self.a, self.m = a, manager

    @staticmethod
    def _answer(result):
        result = dict(result)
        if result.pop('ok'):
            return _Result(200, result)
        return _Result(result.pop('status'), {'error': result['error']})

    def _route(self, method, path, body):
        from mech.custom.bench_design import process_plan, short_id
        rest = path[len(BASE):].strip('/').split('/')
        if rest[0] == 'parts' and len(rest) == 1:
            return self._answer(self.a.bench_parts(self.m))
        if rest[0] == 'parts' and len(rest) == 3 and rest[2] == 'cad':
            out = self.a.bench_cad(self.m, part=rest[1])
            return _Result(200, None, out['text']) if out['ok'] else self._answer(out)
        if rest[0] == 'parts':
            return self._answer(self.a.bench_inspect(self.m, part=rest[1],
                                                     fixtures=(body or {}).get('fixtures') if method == 'POST' else None))
        if rest == ['fixture']:
            return self._answer(self.a.bench_fixture(self.m, params=body))
        if rest == ['compile']:
            return self._answer(self.a.bench_compile(self.m, design=body))
        if rest == ['replay']:
            return self._answer(self.a.bench_replay(self.m, design=body))
        if rest == ['designs']:
            return _Result(200, {'designs': bench_rows.saved(self.m)})
        if rest[0] == 'designs' and method == 'GET':
            try:
                snap = bench_rows.load(self.m, short_id(rest[1]))
            except KeyError:
                return _Result(404, {'error': 'Assembly not found.'})
            return _Result(200, {**snap, 'process': process_plan(snap['objects'])})
        if rest[0] == 'designs' and method == 'PUT':
            design = (body or {}).get('design')
            if not isinstance(design, dict) or design.get('id') != short_id(rest[1]):
                return _Result(400, {'error': 'Assembly identity mismatch.'})
            return self._answer(self.a.bench_save(self.m, design=design, revision=(body or {}).get('revision')))
        raise AssertionError('no analysis answers %s %s' % (method, path))

    def simulate_get(self, path, params=None, **_):
        return self._route('GET', path, None)

    def simulate_post(self, path, json=None, **_):
        return self._route('POST', path, json)

    def simulate_put(self, path, json=None, **_):
        return self._route('PUT', path, json)
