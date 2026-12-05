"""
@module polariSubmersion.marks

Submersible isles, step sub-3 (AI-Notes/plans/SUBMERSIBLE_ISLES_PLAN.md sections 2, 5.3 and 5.5; rulings S3, S5).

The mark.  With submersible isles turned on, every module says in its polari-app.json, `app.submersion`:
  submersible  it may be moved into a submersed isle
  constant     it is the same on every isle, surfaced or submerged, and stays through every swap and cycle
A module that says neither is unmarked, and one unmarked module blocks turning submersion on.  No mark is guessed.

From the marks and the manifests alone (nothing boots, no module is imported):
  enable_findings  why submersion cannot be turned on (empty: it can)
  IsleSets         the modules each isle holds: the submersible modules it names, the submersible modules those
                   require, and every constant module
    .holders       the isles that hold a class.  A change to the class is owed to every one of them but its maker.
                   A class no module claims is the core's, and the core is on every isle.
    .overlap       the classes two isles both hold, named in the overlap advisor's words (className + selector)
    .ledger        the change record for one isle, fed by the two answers above

Until the SubmersedIsle rows of sub-5, the isles and the submersible modules each one names come from
POLARI_ISLE_SETS: JSON {"main": [...], "<isle>": [...]}.

Run from polari-framework/ (or `pol modules submersion ...`):
  PYTHONPATH=.:modules python3 -m polariSubmersion.marks list
  PYTHONPATH=.:modules python3 -m polariSubmersion.marks check
  PYTHONPATH=.:modules python3 -m polariSubmersion.marks constant <module>...
  PYTHONPATH=.:modules python3 -m polariSubmersion.marks submersible <module>...
  PYTHONPATH=.:modules python3 -m polariSubmersion.marks unmark <module>...
  PYTHONPATH=.:modules python3 -m polariSubmersion.marks sets '{"main": [], "x": ["gears"]}'
"""
import json
import os
import sys

from polariSubmersion.ledger import Ledger, Refused, isle_name

MARKS = ('submersible', 'constant')
MAIN = 'main'
SETS_ENV = 'POLARI_ISLE_SETS'


def mark_of(manifest):
    mark = ((manifest or {}).get('app') or {}).get('submersion')
    return mark if mark in MARKS else ''


def mark_findings(app):
    """For moduleService.manifests.validate: a mark that is written is one of the two words."""
    mark = (app or {}).get('submersion')
    if mark is None or mark in MARKS:
        return []
    return ['app.submersion must be one of %s, or left out (unmarked)' % (MARKS,)]


def _requires(manifest):
    return [m for m in ((manifest or {}).get('requires') or {}).get('modules') or [] if isinstance(m, str)]


def survey(manifests):
    out = {'submersible': [], 'constant': [], 'unmarked': []}
    for pkg in sorted(manifests):
        out[mark_of(manifests[pkg]) or 'unmarked'].append(pkg)
    return out


def mark_refusal(pkg, mark, manifests):
    """Why this one module cannot carry this mark, or ''."""
    if pkg not in manifests:
        return f'{pkg} is not a module here'
    if mark == 'submersible':
        if manifests[pkg].get('coreRequired'):
            return f'{pkg} is required by the core, so it must be constant'
        needed_by = sorted(p for p, m in manifests.items() if mark_of(m) == 'constant' and pkg in _requires(m))
        if needed_by:
            return f'{pkg} is required by {", ".join(needed_by)}, which {"is" if len(needed_by) == 1 else "are"} constant, so it must be constant too'
    if mark == 'constant':
        needs = sorted(n for n in _requires(manifests[pkg]) if mark_of(manifests.get(n)) == 'submersible')
        if needs:
            return f'{pkg} requires {", ".join(needs)}, marked submersible: a constant module cannot require a submersible one'
    return ''


def enable_findings(manifests):
    """Why submersible isles cannot be turned on.  Empty: they can."""
    marks = survey(manifests)
    found = []
    if marks['unmarked']:
        found.append('%d of %d modules are not marked submersible or constant: %s'
                     % (len(marks['unmarked']), len(manifests), ', '.join(marks['unmarked'])))
    for pkg in marks['submersible']:
        why = mark_refusal(pkg, 'submersible', manifests)
        if why:
            found.append(why)
    return found


class IsleSets:
    """The isles, and the modules each one holds."""

    def __init__(self, isles, manifests):
        blocked = enable_findings(manifests)
        if blocked:
            raise Refused('submersible isles cannot be turned on: ' + '; '.join(blocked))
        if not isinstance(isles, dict) or MAIN not in isles:
            raise Refused(f"the isles must be named, and one of them is '{MAIN}'")
        self.manifests = manifests
        self.constant = frozenset(survey(manifests)['constant'])
        self._named = {}
        for isle, named in isles.items():
            isle = isle_name(isle)
            if not isinstance(named, (list, tuple)):
                raise Refused(f'isle {isle}: its submersible modules are a list')
            for pkg in named:
                if pkg not in manifests:
                    raise Refused(f'isle {isle} names {pkg}, which is not a module here')
                if pkg in self.constant:
                    raise Refused(f'isle {isle} names {pkg}, which is constant: it is on every isle already')
            self._named[isle] = frozenset(self._closure(named))
        self._owners = {}
        for pkg, manifest in manifests.items():
            for cls in manifest.get('classes') or []:
                self._owners.setdefault(cls, set()).add(pkg)

    @classmethod
    def from_env(cls, env=None, manifests=None):
        env = os.environ if env is None else env
        text = (env.get(SETS_ENV) or '').strip()
        if not text:
            raise Refused(f'{SETS_ENV} does not say which submersible modules each isle holds')
        try:
            isles = json.loads(text)
        except ValueError:
            raise Refused(f'{SETS_ENV} is not JSON')
        if manifests is None:
            from moduleService import manifests as M
            manifests = M.all_manifests()
        return cls(isles, manifests)

    def _closure(self, named):
        """The named modules and every submersible module they require (constant ones are everywhere already)."""
        held, todo = set(), list(named)
        while todo:
            pkg = todo.pop()
            if pkg in held or pkg in self.constant or pkg not in self.manifests:
                continue
            held.add(pkg)
            todo.extend(_requires(self.manifests[pkg]))
        return held

    @property
    def isles(self):
        return sorted(self._named)

    def _check(self, isle):
        if isle not in self._named:
            raise Refused(f"'{isle}' is not one of the isles ({', '.join(self.isles)})")
        return isle

    def submersible_of(self, isle):
        return sorted(self._named[self._check(isle)])

    def modules_of(self, isle):
        return sorted(self._named[self._check(isle)] | self.constant)

    def holders(self, className):
        owners = self._owners.get(className)
        if not owners:
            return self.isles
        return sorted(i for i, named in self._named.items() if owners & (named | self.constant))

    def owed(self, className, isle):
        return [i for i in self.holders(className) if i != isle]

    def tracks(self, className, isle):
        """A class is followed on an isle that holds it when another isle holds it too."""
        holders = self.holders(className)
        return isle in holders and len(holders) > 1

    def ledger(self, isle, cause=''):
        isle = self._check(isle)
        return Ledger(isle, lambda className: self.tracks(className, isle), self.holders, cause=cause)

    # ---- data-model overlap (plan 5.5), in the overlap advisor's words ----
    def classes_of(self, isle):
        held = self._named[self._check(isle)] | self.constant
        return sorted(cls for cls, owners in self._owners.items() if owners & held)

    def write_set(self, isle):
        """What an isle may write, as the advisor's write items.  Class-wide until a run narrows it."""
        return [{'authority': 'local', 'className': cls, 'selector': {'kind': 'class-wide', 'value': ''}, 'dynamic': False}
                for cls in self.classes_of(isle)]

    def overlap(self, a, b):
        """The module classes both isles hold.  Every core class overlaps as well and is not listed by name."""
        from simulationLocks.overlap_advisor import items_overlap
        theirs = {item['className']: item for item in self.write_set(b)}
        return [item['className'] for item in self.write_set(a)
                if item['className'] in theirs and items_overlap(item, theirs[item['className']])]

    def submersible_classes(self, isle):
        """The classes only this isle's own submersible modules bring: what a swap moves in and out."""
        held = self._named[self._check(isle)]
        return sorted(cls for cls, owners in self._owners.items() if owners & held and not owners & self.constant)


# ---------------------------------------------------------------- the command

def _load():
    from moduleService import manifests as M
    return M, M.all_manifests()


def _cmd_list(_args):
    _M, manifests = _load()
    marks = survey(manifests)
    for word in ('constant', 'submersible', 'unmarked'):
        print('%s (%d)%s' % (word, len(marks[word]), ':' if marks[word] else ''))
        for pkg in marks[word]:
            needs = _requires(manifests[pkg])
            print('  %-24s %s' % (pkg, ('requires ' + ', '.join(needs)) if needs else ''))
    return 0


def _cmd_check(_args):
    _M, manifests = _load()
    found = enable_findings(manifests)
    for line in found:
        print('BLOCKS: ' + line)
    print('submersible isles can be turned on' if not found else 'submersible isles cannot be turned on')
    return 1 if found else 0


def _cmd_mark(mark, args):
    """`constant a b c`, `submersible a b c`, `unmark a b c`: the word, then the list of modules it goes on."""
    if not args:
        print('usage: %s <module>...' % (mark or 'unmark'))
        return 2
    M, manifests = _load()
    failed = 0
    for pkg in args:
        why = mark_refusal(pkg, mark, manifests) if mark else ('' if pkg in manifests else f'{pkg} is not a module here')
        if why:
            print('REFUSED: ' + why)
            failed = 1
            continue
        app = manifests[pkg].setdefault('app', {})
        if not mark:
            app.pop('submersion', None)
        else:
            app['submersion'] = mark
        M.write(pkg, manifests[pkg])
        print('%s: %s' % (pkg, mark or 'unmarked'))
    return failed


def _cmd_sets(args):
    _M, manifests = _load()
    text = args[0] if args else os.environ.get(SETS_ENV, '')
    try:
        sets = IsleSets.from_env({SETS_ENV: text}, manifests)
    except Refused as e:
        print('REFUSED: %s' % e)
        return 1
    print('constant modules on every isle: %d' % len(sets.constant))
    for isle in sets.isles:
        print('%-16s %d submersible modules (%s), %d classes of their own'
              % (isle, len(sets.submersible_of(isle)), ', '.join(sets.submersible_of(isle)) or 'none',
                 len(sets.submersible_classes(isle))))
    isles = sets.isles
    constant_classes = len(sets.classes_of(isles[0])) - len(sets.submersible_classes(isles[0]))
    print('classes every isle holds (constant modules): %d, plus the core' % constant_classes)
    for i, a in enumerate(isles):
        for b in isles[i + 1:]:
            shared = len(sets.overlap(a, b)) - constant_classes
            print('%s and %s share %d submersible classes' % (a, b, shared))
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    commands = {'list': _cmd_list, 'check': _cmd_check, 'sets': _cmd_sets, 'unmark': lambda a: _cmd_mark('', a)}
    commands.update({word: (lambda a, word=word: _cmd_mark(word, a)) for word in MARKS})
    if not argv or argv[0] not in commands:
        print('usage: python3 -m polariSubmersion.marks list | check | constant <module>... | submersible <module>... | unmark <module>... | sets [<json>]')
        return 2
    return commands[argv[0]](argv[1:])


if __name__ == '__main__':
    sys.exit(main())
