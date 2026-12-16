"""
@module mechanical.custom.app_client

Test-only: the retired /api/mechanical/* door calls (and the Bench PUT the app suites save designs with) answered
in-process - the Bench through the mech-bench-* analyses (mech.custom.bench_client), the app's reads by the very
functions the doors ran (custom/app_rows), with the same {rows} shape and 400 / 404 statuses. The parity suites
(mechanical_rows_selftest) then compare those answers with the rows the app engine writes.
"""
from urllib.parse import parse_qsl

from mech.custom.bench_client import BASE as BENCH, AnalysisClient, _Result

from mechanical.custom import app_rows, design_checks

BASE = '/api/mechanical'


class AppClient:
    def __init__(self, manager):
        self.m = manager
        self.bench = AnalysisClient(manager)

    def _design(self, key, rows_of):
        if not key:
            return _Result(200, {'rows': []})
        try:
            return _Result(200, {'rows': rows_of(app_rows.design_result(self.m, key))})
        except KeyError:
            return _Result(404, {'error': 'No saved design %r.' % key, 'rows': []})
        except ValueError as exc:
            return _Result(400, {'error': str(exc), 'rows': []})

    def simulate_get(self, path, params=None, **_):
        if path.startswith(BENCH):
            return self.bench.simulate_get(path)
        if '?' in path:
            path, q = path.split('?', 1)
            params = dict(parse_qsl(q), **(params or {}))
        what = path[len(BASE):]
        key = (params or {}).get('design') or ''
        if what == '/pieces':
            return _Result(200, {'rows': app_rows.piece_rows(self.m)})
        if what == '/engines':
            return _Result(200, {'rows': app_rows.engine_rows(self.m)})
        if what == '/designs':
            return _Result(200, {'rows': app_rows.design_rows(self.m)})
        if what == '/design-checks':
            return self._design(key, design_checks.check_rows)
        if what == '/design-steps':
            return self._design(key, design_checks.step_rows)
        if what == '/design-dof':
            return self._design(key, design_checks.dof_rows)
        raise AssertionError('no function answers GET %s' % path)

    def simulate_put(self, path, json=None, **_):
        return self.bench.simulate_put(path, json=json)

    def simulate_post(self, path, json=None, **_):
        return self.bench.simulate_post(path, json=json)
