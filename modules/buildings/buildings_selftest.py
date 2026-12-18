"""@module buildings.buildings_selftest - bld-1: the rows construct, the systems are well formed."""
import inspect
import sys

from buildings import buildings_basis as B, buildings_seed as S
from buildings.objects.building import _shared as W

_res = []


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def main():
    check('1. five row classes, each constructs by name and carries provenance fields',
          len(B.BUILDINGS_CLASSES) == 5 and all(c(name='x').name == 'x' and {'is_prior', 'provenance_id', 'notes'} <= set(
              inspect.signature(c.__init__).parameters) for c in B.BUILDINGS_CLASSES))
    sy = S.SEED_BUILDING_SYSTEMS
    check('1. 15 systems, unique names and order, every field a BuildingSystem field',
          len(sy) == 15 == len({s['name'] for s in sy}) == len({s['order_index'] for s in sy})
          and all(s['name'].startswith('bsys-') and s['display_name'] and s['summary']
                  and set(s) <= set(inspect.signature(B.BuildingSystem.__init__).parameters) for s in sy))
    check('1. the core seeds no building: each kind\'s sub-module does',
          [p[0] for p in S.BUILDINGS_SEED_PAIRS] == ['BuildingSystem'] and W.BUILDING_KINDS == ('home', 'greenhouse'))
    check('1. a cost line with nothing printed is not a zero: amount_stated defaults to False',
          B.BuildingCostLine(name='x').amount_stated is False)
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    sys.exit(main())
