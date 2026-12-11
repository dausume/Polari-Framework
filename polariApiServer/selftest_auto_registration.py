"""
@module polariApiServer.selftest_auto_registration

Dustin 2026-12-09: a decorated module row class registers itself on the server unless the decorator setting says
otherwise. Pins: every treeObject subclass is recorded; `polari_register=False` opts out (and is inherited); only
modules/<pkg>/objects/ classes are taken (endpoints, pages, helpers are treeObjects but not rows); a class the hand list
holds is not added twice; a name already registered by another class is reported, never shadowed; legacy dynamic
modules are not taken.
"""
import sys
import types

from objectTreeDecorators import TREE_OBJECT_CLASSES, treeObject
from polariApiServer import auto_registration as A

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('PASS' if cond else 'FAIL', label, '' if cond else extra))


def _cls(name, module, base=treeObject, **kw):
    c = types.new_class(name, (base,), kw)
    c.__module__ = module
    return c


def main():
    print('\nauto registration of decorated module classes\n')
    pkg = sorted(A._module_packages())[0]
    row = _cls('ZzAutoRow', pkg + '.objects.zz.ZzAutoRow')
    check('a treeObject subclass is recorded when defined', row in TREE_OBJECT_CLASSES)
    out = _cls('ZzAutoOptOut', pkg + '.objects.zz.ZzAutoOptOut', polari_register=False)
    child = _cls('ZzAutoOptOutChild', pkg + '.objects.zz.ZzAutoOptOutChild', base=out)
    api = _cls('ZzAutoAPI', pkg + '.zz_api')
    page = _cls('ZzAutoPage', pkg + '.custom.zz_page')
    core = _cls('ZzAutoCore', 'polariApiServer.zz_core')
    held = _cls('ZzAutoHeld', pkg + '.objects.zz.ZzAutoHeld')
    twin = _cls('ZzAutoHeld', pkg + '.objects.zz2.ZzAutoHeld')
    add, skipped = A.auto_classes([held])
    check('a module objects/ row class is taken', row in add)
    check('polari_register=False opts out', out not in add and 'ZzAutoOptOut' in skipped['opted_out'])
    check('the opt-out is inherited', child not in add)
    check('a module endpoint outside objects/ is not taken', api not in add)
    check('a module page/helper outside objects/ is not taken', page not in add)
    check('a core class is left to the hand list', core not in add)
    check('a class the hand list holds is not added twice', held not in add)
    check('a different class with a registered name is reported, not shadowed',
          twin not in add and any(s.endswith('ZzAutoHeld') for s in skipped['name_taken']))
    legacy = [p for p in ('materials_science', 'agro_forestry')]
    check('legacy dynamic modules are not module packages here', not (set(legacy) & A._module_packages()))
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
