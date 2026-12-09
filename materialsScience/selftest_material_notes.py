"""orl-0 selftest: MaterialNote rows, their seed, and material_view.notes — hand-computed checks.

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_material_notes
"""
from types import SimpleNamespace

from materialsScience import material_view as mv
from materialsScience.material_notes import NOTE_KINDS, note_problems
from materialsScience.material_notes_seed import PENDING_MATERIAL_NOTES, SEED_MATERIAL_NOTES

PASSED = FAILED = 0


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _mgr(materials, notes, options=()):
    tables = {
        'MaterialsScienceMaterial': {m['name']: SimpleNamespace(**m) for m in materials},
        'MaterialNote': {n['name']: SimpleNamespace(**n) for n in notes},
        'MagneticMaterialOption': {o['name']: SimpleNamespace(**o) for o in options},
    }
    return SimpleNamespace(objectTables=tables)


def _note(name, mat, kind, created, status='open', **kw):
    row = dict(name=name, material_name=mat, kind=kind, title=name, body='b', author='t', created=created,
               basis='undetermined', source='', related_refs_json='[]', status=status, superseded_by='',
               section='', condition='', grade='')
    row.update(kw)
    return row


# --- seed rows are well formed, uniquely named, and pending notes stay out of the seed ---
seed_names = [r['name'] for r in SEED_MATERIAL_NOTES]
check('seed names unique', len(seed_names) == len(set(seed_names)))
for r in SEED_MATERIAL_NOTES + PENDING_MATERIAL_NOTES:
    check('well formed: %s' % r['name'], note_problems(r) == [], note_problems(r))
check('pending notes not seeded', not set(seed_names) & {r['name'] for r in PENDING_MATERIAL_NOTES})
check('seed only targets existing core names (electrical-steel, iron, silicon)',
      {r['material_name'] for r in SEED_MATERIAL_NOTES} == {'electrical-steel', 'iron', 'silicon'})
check('silicon-steel ruling seeded and cites D-orl-14',
      any(r['kind'] == 'ruling' and 'D-orl-14' in r['related_refs_json'] for r in SEED_MATERIAL_NOTES))

# --- note_problems catches the bad cases ---
check('bad kind refused', any('kind' in p for p in note_problems(_note('x', 'm', 'gossip', '2026-01-01'))))
check('cited without source refused',
      any('source' in p for p in note_problems(_note('x', 'm', 'usage', '2026-01-01', basis='cited'))))
check('superseded without successor refused',
      any('superseded_by' in p for p in note_problems(_note('x', 'm', 'usage', '2026-01-01', status='superseded'))))
check('every kind is valid on a clean row', all(note_problems(_note('x', 'm', k, '2026-01-01')) == [] for k in NOTE_KINDS))

# --- material_view.notes: ordering, filters, aliases, closed notes ---
mats = [dict(name='steel-x', aliases_json='["sx"]'), dict(name='other', aliases_json='[]')]
rows = [
    _note('steel-x:note:1', 'steel-x', 'observation', '2026-12-01'),
    _note('steel-x:note:2', 'steel-x', 'warning', '2026-11-01'),
    _note('steel-x:note:3', 'steel-x', 'usage', '2026-12-03'),
    _note('steel-x:note:4', 'steel-x', 'usage', '2026-12-04'),
    _note('steel-x:note:5', 'steel-x', 'ruling', '2026-10-01', status='superseded', superseded_by='steel-x:note:6'),
    _note('steel-x:note:6', 'steel-x', 'ruling', '2026-12-02'),
    _note('steel-x:note:7', 'steel-x', 'process', '2026-12-02', condition='annealed'),
    _note('steel-x:note:8', 'steel-x', 'process', '2026-12-02', condition='as-cut'),
    _note('other:note:1', 'other', 'warning', '2026-12-04'),
]
mgr = _mgr(mats, rows, options=[dict(name='opt-sx', msci_material_ref='steel-x')])

r = mv.notes(mgr, 'steel-x')
order = [n['name'] for n in r['notes']]
# open only (5 dropped): warning(2), ruling(6), usage newest first (4, 3), process (7, 8 same date: stable), observation(1)
check('open notes, reader order', order == ['steel-x:note:2', 'steel-x:note:6', 'steel-x:note:4', 'steel-x:note:3',
                                            'steel-x:note:7', 'steel-x:note:8', 'steel-x:note:1'], order)
check('count matches', r['count'] == 7, r['count'])
check('other material notes excluded', all(n['name'].startswith('steel-x') for n in r['notes']))

r = mv.notes(mgr, 'steel-x', include_closed=True)
check('closed notes last when included', [n['name'] for n in r['notes']][-1] == 'steel-x:note:5')
check('superseded keeps successor', r['notes'][-1]['superseded_by'] == 'steel-x:note:6')

check('alias resolves', mv.notes(mgr, 'sx')['count'] == 7)
check('module option row resolves', mv.notes(mgr, 'opt-sx')['material'] == 'steel-x')
check('kind filter', [n['name'] for n in mv.notes(mgr, 'steel-x', kinds=['usage'])['notes']]
      == ['steel-x:note:4', 'steel-x:note:3'])

scoped = [n['name'] for n in mv.notes(mgr, 'steel-x', condition='annealed')['notes']]
check('condition scope keeps material-wide notes, drops other conditions',
      'steel-x:note:7' in scoped and 'steel-x:note:8' not in scoped and 'steel-x:note:2' in scoped, scoped)

check('unknown material refused', mv.notes(mgr, 'nope')['ok'] is False)

print('%d/%d checks passed' % (PASSED, PASSED + FAILED))
raise SystemExit(1 if FAILED else 0)
