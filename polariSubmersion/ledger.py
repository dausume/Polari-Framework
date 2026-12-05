"""
@module polariSubmersion.ledger

Submersible isles, steps sub-1 and sub-2 (AI-Notes/plans/SUBMERSIBLE_ISLES_PLAN.md, sections 5.1 to 5.4).

Row identity and version (sub-1):
  `_isle_key`  the same row on every isle.  A row that existed before submersion was turned on is `base/<id>` (every
               isle holds it under the same id, because every isle started from the same database); a row born later
               on isle X is `X/<id>`, so two isles can never hand out the same key.  Set once, never changed.
  `_version`   1, 2, 3 ... one step per change, counted across all isles.  Applying another isle's change checks it.

The change record (sub-2):
  Every save of a tracked class that changes the row writes one delta in the SAME transaction as the row:
  which row, which fields from what to what, base and new version, why, when, and the isles it is owed to (every
  other isle holding a module that maps to the class).  A save that changes nothing writes nothing.  A row that the
  whole-tree write leaves out is a deletion delta.

  Deltas are written into the surfaced isle's own database (polari_isle_delta), because only there can they share the
  row's transaction.  `Stack.harvest` moves them into the submersion stack (polari_isle_stack, one database for the
  whole isle, on constant storage).  `Stack.apply` gives an isle everything it is owed, in the order the changes were
  made, and strikes the isle from each delta's owed-to list; a delta whose list is empty leaves the stack.

  Nothing is applied silently: a delta whose base version is not the version the target row holds (or whose row the
  target does not hold) is HELD, with every later delta to the same row, and reported.

Off unless POLARI_ISLE_NAME is set: then managedDB behaves byte for byte as before.  When it is set, the tracked
classes and the owed-to lists come from the module marks and manifests (polariSubmersion/marks.py, sub-3); there is
no way to name them by hand, so submersion cannot be turned on around the marks.
"""
from datetime import datetime, timezone
import json
import os

DELTA_TABLE = 'polari_isle_delta'
STACK_TABLE = 'polari_isle_stack'
KEY, VERSION = '_isle_key', '_version'
INFRA = ('_branch_path', '_instance_id', KEY, VERSION)
BASE = 'base'
DELETED = -1


class Refused(Exception):
    """A tracked write or an apply that cannot be done safely.  Said by name, never guessed around."""


def _now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _same(a, b):
    if a is None or b is None:
        return a is None and b is None
    return a == b or str(a) == str(b)


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _auto_id(adapter):
    return 'BIGINT AUTO_INCREMENT PRIMARY KEY' if adapter.dialect == 'mariadb' else 'INTEGER PRIMARY KEY AUTOINCREMENT'


def _insert_ignore(adapter):
    return 'INSERT IGNORE INTO' if adapter.dialect == 'mariadb' else 'INSERT OR IGNORE INTO'


def _rows(cur):
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def isle_name(isle):
    """An isle name is a plain word: it is the first half of a row key."""
    if not isinstance(isle, str) or not isle.strip() or '/' in isle or isle.strip() == BASE:
        raise Refused(f"an isle name is a plain word, not '{isle}'")
    return isle.strip()


class Ledger:
    """The write side, inside the surfaced isle's instance.  `tracked` and `owed_to` are each a collection or a
    function of the class name (marks.IsleSets gives functions, the selftest gives collections)."""

    def __init__(self, isle, tracked, owed_to, cause=''):
        self.isle = isle_name(isle)
        self._tracks = tracked if callable(tracked) else set(tracked or ()).__contains__
        self._owed = owed_to if callable(owed_to) else (lambda c, m=dict(owed_to or {}): m.get(c, ()))
        self.cause = cause

    @classmethod
    def from_env(cls, env=None, manifests=None):
        """None when POLARI_ISLE_NAME is unset.  Otherwise the ledger the marks allow, or Refused."""
        env = os.environ if env is None else env
        isle = (env.get('POLARI_ISLE_NAME') or '').strip()
        if not isle:
            return None
        from polariSubmersion.marks import IsleSets
        return IsleSets.from_env(env, manifests).ledger(isle, cause=(env.get('POLARI_ISLE_CAUSE') or ''))

    def tracks(self, className):
        return bool(self._tracks(className))

    def owed(self, className):
        return sorted({i for i in self._owed(className) or () if isinstance(i, str) and i and i != self.isle})

    # ---- schema (outside any write transaction: on MariaDB a DDL statement commits) ----
    def ensure(self, conn, adapter, className=None):
        cur = conn.cursor()
        cur.execute(f'CREATE TABLE IF NOT EXISTS {DELTA_TABLE} (seq {_auto_id(adapter)}, isle TEXT, '
                    'class_name TEXT, isle_key TEXT, base_version INTEGER, new_version INTEGER, changes TEXT, '
                    'owed TEXT, cause TEXT, made_at TEXT)')
        if className:
            have = set(adapter.tableColumns(conn, className))
            if 'id' not in have:
                raise Refused(f'{className} has no id column, so its rows cannot be followed across isles')
            for col, kind in ((KEY, 'TEXT'), (VERSION, 'INTEGER')):
                if col not in have:
                    cur.execute(adapter.addColumnSQL(className, col, kind))
        conn.commit()

    # ---- the two write paths ----
    def _key_for(self, old, rowId):
        if old is not None:
            return old.get(KEY) or f'{BASE}/{rowId}'
        return f'{self.isle}/{rowId}'

    def _fetch(self, cur, adapter, className, scope, rowId=None):
        ph = adapter.placeholder
        where, params = [], []
        if rowId is not None:
            where.append(f'id = {ph}'); params.append(rowId)
        if scope:
            where.append(f'_instance_id = {ph}'); params.append(scope)
        cur.execute(f'SELECT * FROM {className}' + (' WHERE ' + ' AND '.join(where) if where else ''), tuple(params))
        return _rows(cur)

    def _delta(self, cur, adapter, className, key, base, new, changes):
        owed = self.owed(className)
        ph = adapter.placeholder
        cur.execute(f'INSERT INTO {DELTA_TABLE} (isle, class_name, isle_key, base_version, new_version, changes, owed, '
                    f'cause, made_at) VALUES ({", ".join([ph] * 9)})',
                    (self.isle, className, key, base, new, json.dumps(changes, default=str, sort_keys=True),
                     json.dumps(owed), self.cause, _now()))

    def _one(self, cur, adapter, className, fields, new, old):
        """(key, version) for the row about to be written; a delta when it changes the row."""
        rowId = new.get('id')
        key = self._key_for(old, rowId)
        base = _int(old.get(VERSION)) if old is not None else 0
        before = old or {}
        changes = {f: [before.get(f), new.get(f)] for f in fields if not _same(before.get(f), new.get(f))}
        if old is not None and not changes:
            return key, base
        self._delta(cur, adapter, className, key, base, base + 1, changes)
        return key, base + 1

    def track_row(self, cur, adapter, className, cols, values, tableColumns, scope=''):
        """The single-row save (REPLACE of the named columns: an unnamed column becomes NULL, so it is diffed as None).
        Returns (cols, values) with the authoritative key and version.  Runs on the caller's cursor: the delta commits
        or rolls back with the row."""
        new = {c: v for c, v in zip(cols, values) if c not in INFRA}
        if new.get('id') in (None, ''):
            raise Refused(f'a {className} row without an id cannot be followed across isles')
        fields = [c for c in tableColumns if c not in INFRA]
        found = self._fetch(cur, adapter, className, scope, new['id'])
        key, version = self._one(cur, adapter, className, fields, new, found[0] if found else None)
        keep = [(c, v) for c, v in zip(cols, values) if c not in (KEY, VERSION)]
        return [c for c, _ in keep] + [KEY, VERSION], [v for _, v in keep] + [key, version]

    def track_class(self, cur, adapter, className, allCols, rows, scope=''):
        """The whole-class write (scoped DELETE, then every row again).  A stored row that is not written again is a
        deletion delta.  Returns (allCols, rows) with key and version."""
        if 'id' not in allCols:
            raise Refused(f'{className} has no id column, so its rows cannot be followed across isles')
        fields = [c for c in allCols if c not in INFRA]
        stored = {r.get('id'): r for r in self._fetch(cur, adapter, className, scope)}
        keepIdx = [i for i, c in enumerate(allCols) if c not in (KEY, VERSION)]
        outCols = [allCols[i] for i in keepIdx] + [KEY, VERSION]
        outRows, seen = [], set()
        for row in rows:
            new = {c: v for c, v in zip(allCols, row) if c not in INFRA}
            if new.get('id') in (None, ''):
                raise Refused(f'a {className} row without an id cannot be followed across isles')
            seen.add(new['id'])
            key, version = self._one(cur, adapter, className, fields, new, stored.get(new['id']))
            outRows.append(tuple(row[i] for i in keepIdx) + (key, version))
        for rowId, old in stored.items():
            if rowId in seen:
                continue
            changes = {f: [old.get(f), None] for f in fields if old.get(f) is not None}
            self._delta(cur, adapter, className, self._key_for(old, rowId), _int(old.get(VERSION)), DELETED, changes)
        return outCols, outRows


class Stack:
    """The submersion stack: every delta some isle still owes.  One database for the whole isle."""

    def __init__(self, connect, adapter):
        self.connect, self.adapter = connect, adapter
        conn = connect()
        try:
            conn.cursor().execute(
                f'CREATE TABLE IF NOT EXISTS {STACK_TABLE} (seq {_auto_id(adapter)}, origin TEXT, origin_seq INTEGER, '
                'class_name TEXT, isle_key TEXT, base_version INTEGER, new_version INTEGER, changes TEXT, owed TEXT, '
                'cause TEXT, made_at TEXT, UNIQUE (origin, origin_seq))'
                if adapter.dialect != 'mariadb' else
                f'CREATE TABLE IF NOT EXISTS {STACK_TABLE} (seq {_auto_id(adapter)}, origin VARCHAR(64), '
                'origin_seq BIGINT, class_name TEXT, isle_key TEXT, base_version INTEGER, new_version INTEGER, '
                'changes LONGTEXT, owed TEXT, cause TEXT, made_at TEXT, UNIQUE KEY origin_once (origin, origin_seq))')
            conn.commit()
        finally:
            conn.close()

    def harvest(self, isleConn, isleAdapter, isle):
        """Move the deltas an isle made into the stack.  Safe to repeat: a delta is taken once (origin, seq), and the
        isle's copy is removed only after the stack has committed it.  Returns how many were taken."""
        cur = isleConn.cursor()
        if DELTA_TABLE not in isleAdapter.listTables(isleConn):
            return 0
        cur.execute(f'SELECT * FROM {DELTA_TABLE} WHERE isle = {isleAdapter.placeholder} ORDER BY seq', (isle,))
        made = _rows(cur)
        if not made:
            return 0
        ph = self.adapter.placeholder
        conn = self.connect()
        try:
            sc = conn.cursor()
            for d in made:
                if not json.loads(d['owed'] or '[]'):
                    continue                        # nobody else holds the class: nothing is owed
                sc.execute(f'{_insert_ignore(self.adapter)} {STACK_TABLE} (origin, origin_seq, class_name, isle_key, '
                           f'base_version, new_version, changes, owed, cause, made_at) VALUES ({", ".join([ph] * 10)})',
                           (isle, d['seq'], d['class_name'], d['isle_key'], d['base_version'], d['new_version'],
                            d['changes'], d['owed'], d['cause'], d['made_at']))
            conn.commit()
        finally:
            conn.close()
        last = made[-1]['seq']
        cur.execute(f'DELETE FROM {DELTA_TABLE} WHERE isle = {isleAdapter.placeholder} AND seq <= '
                    f'{isleAdapter.placeholder}', (isle, last))
        isleConn.commit()
        return len(made)

    def _all(self):
        conn = self.connect()
        try:
            cur = conn.cursor()
            cur.execute(f'SELECT * FROM {STACK_TABLE} ORDER BY seq')
            out = _rows(cur)
        finally:
            conn.close()
        for d in out:
            d['owed'] = json.loads(d['owed'] or '[]')
            d['changes'] = json.loads(d['changes'] or '{}')
        return out

    def backlog(self, isle):
        """Every delta the isle still owes, oldest first."""
        return [d for d in self._all() if isle in d['owed']]

    def size(self):
        deltas = self._all()
        owing = {}
        for d in deltas:
            for i in d['owed']:
                owing[i] = owing.get(i, 0) + 1
        return {'deltas': len(deltas), 'bytes': sum(len(json.dumps(d['changes'])) for d in deltas),
                'oldest': deltas[0]['made_at'] if deltas else '', 'owedBy': dict(sorted(owing.items()))}

    def apply(self, isle, targetConn, targetAdapter, scope=''):
        """Give `isle` everything it is owed, in the order made, into its database.  Returns
        {'applied': n, 'already': n, 'held': [{seq, class, key, why}], 'struck': n}.  The target's writes commit as
        one transaction before any strike, and a repeat is harmless (a row already at the delta's new version is
        counted 'already')."""
        owed = self.backlog(isle)
        tables = set(targetAdapter.listTables(targetConn))
        ph = targetAdapter.placeholder
        q = targetAdapter.quoteIdent
        cur = targetConn.cursor()
        # the key and version columns first, outside the write transaction: an isle that has not saved a tracked
        # class since submersion was turned on does not have them yet
        for cls in sorted({d['class_name'] for d in owed} & tables):
            have = set(targetAdapter.tableColumns(targetConn, cls))
            for col, kind in ((KEY, 'TEXT'), (VERSION, 'INTEGER')):
                if 'id' in have and col not in have:
                    cur.execute(targetAdapter.addColumnSQL(cls, col, kind))
        targetConn.commit()
        applied = already = 0
        held, done, blocked = [], [], set()
        columnsOf = {}
        for d in owed:
            cls, key = d['class_name'], d['isle_key']
            scoped = f' AND _instance_id = {ph}' if scope else ''
            if key.startswith(BASE + '/'):
                # a row from before submersion: the same id on every isle, keyed or not yet
                where = f'(({q(KEY)} = {ph}) OR ({q(KEY)} IS NULL AND id = {ph})){scoped}'
                args = (key, key.split('/', 1)[1]) + ((scope,) if scope else ())
            else:
                where = f'{q(KEY)} = {ph}{scoped}'
                args = (key, scope) if scope else (key,)

            def hold(why):
                held.append({'seq': d['seq'], 'class': cls, 'key': key, 'why': why})
                blocked.add((cls, key))

            if (cls, key) in blocked:
                hold('an earlier change to this row is held')
                continue
            if cls not in tables:
                hold('this isle has no table for the class')
                continue
            if cls not in columnsOf:
                columnsOf[cls] = set(targetAdapter.tableColumns(targetConn, cls))
            cols = columnsOf[cls]
            if KEY not in cols or VERSION not in cols:
                hold('the class is not tracked on this isle (no _isle_key / _version)')
                continue
            cur.execute(f'SELECT * FROM {cls} WHERE {where}', args)
            found = _rows(cur)
            row = found[0] if found else None
            have = _int(row.get(VERSION)) if row else None
            base, new = _int(d['base_version']), _int(d['new_version'])
            fields = {f: v[1] for f, v in d['changes'].items() if f in cols}
            if new == DELETED:
                if row is None:
                    already += 1
                elif have != base:
                    hold(f'the row is at version {have}, the deletion was made at version {base}'); continue
                else:
                    cur.execute(f'DELETE FROM {cls} WHERE {where}', args); applied += 1
            elif row is not None and have == new:
                already += 1
            elif row is None and base == 0:
                names = list(fields) + ([] if 'id' in fields else ['id']) + [KEY, VERSION] + (['_instance_id'] if scope else [])
                vals = [fields[f] for f in fields] + ([] if 'id' in fields else [key.split('/', 1)[1]]) + [key, new] \
                    + ([scope] if scope else [])
                cur.execute(f'INSERT INTO {cls} ({", ".join(q(n) for n in names)}) VALUES ({", ".join([ph] * len(names))})',
                            tuple(vals))
                applied += 1
            elif row is None:
                hold(f'this isle does not hold the row (the change was made at version {base})'); continue
            elif have != base:
                hold(f'the row is at version {have}, the change was made at version {base}'); continue
            else:
                sets = [f'{q(f)} = {ph}' for f in fields] + [f'{q(VERSION)} = {ph}', f'{q(KEY)} = {ph}']
                cur.execute(f'UPDATE {cls} SET {", ".join(sets)} WHERE {where}',
                            tuple(fields.values()) + (new, key) + args)
                applied += 1
            done.append(d)
        targetConn.commit()
        struck = self._strike(isle, done)
        return {'applied': applied, 'already': already, 'held': held, 'struck': struck}

    def _strike(self, isle, done):
        if not done:
            return 0
        ph = self.adapter.placeholder
        conn = self.connect()
        try:
            cur = conn.cursor()
            for d in done:
                rest = [i for i in d['owed'] if i != isle]
                if rest:
                    cur.execute(f'UPDATE {STACK_TABLE} SET owed = {ph} WHERE seq = {ph}', (json.dumps(rest), d['seq']))
                else:
                    cur.execute(f'DELETE FROM {STACK_TABLE} WHERE seq = {ph}', (d['seq'],))
            conn.commit()
        finally:
            conn.close()
        return len(done)
