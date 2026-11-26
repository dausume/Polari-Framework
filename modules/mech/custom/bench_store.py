"""Atomic design snapshots and a reverse occurrence index for the bench.

Two backends behind one set of functions (saved, used_by, live_fixture_ids, load, restore_catalog, save):
  rows    custom/bench_rows - MechBenchDesign / MechBenchGeneratedPart rows in the object tree (Polari persists them);
          the DEFAULT, so the doors, the mech-run-bench-* solutions and the Mechanical app all see the same designs
  sqlite  this file's private SQLite store (the original; kept, selectable)
Knob: POLARI_BENCH_STORE=sqlite|rows. `rows` needs the manager, so every function takes `manager=` and refuses
honestly when rows is selected without one (never a silent fall-back to SQLite). An instance that saved designs in SQLite
before this change moves them with the mech-run-bench-import-sqlite solution (idempotent).
"""

import json
import os
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class RevisionConflict(ValueError):
    pass


def backend():
    value = (os.environ.get("POLARI_BENCH_STORE") or "rows").strip().lower()
    if value not in ("sqlite", "rows"):
        raise ValueError("POLARI_BENCH_STORE must be sqlite or rows, not %r." % value)
    return value


def _rows(manager):
    if manager is None or getattr(manager, "objectTables", None) is None:
        raise RuntimeError(
            "POLARI_BENCH_STORE=rows needs the Polari manager (object tree); this caller passed none. "
            "Pass manager=, or set POLARI_BENCH_STORE=sqlite.")
    from mech.custom import bench_rows
    return bench_rows


def saved(manager=None):
    return _rows(manager).saved(manager) if backend() == "rows" else _sqlite_saved()


def used_by(part, manager=None):
    return _rows(manager).used_by(manager, part) if backend() == "rows" else _sqlite_used_by(part)


def live_fixture_ids(manager=None):
    return _rows(manager).live_fixture_ids(manager) if backend() == "rows" else _sqlite_live_fixture_ids()


def load(key, manager=None):
    return _rows(manager).load(manager, key) if backend() == "rows" else _sqlite_load(key)


def restore_catalog(catalog, manager=None):
    if backend() == "rows":
        return _rows(manager).restore_catalog(manager, catalog)
    return _sqlite_restore_catalog(catalog)


def save(design, objects, revision, definitions=(), manager=None):
    if backend() == "rows":
        return _rows(manager).save(manager, design, objects, revision, definitions)
    return _sqlite_save(design, objects, revision, definitions)


@contextmanager
def database():
    data_root = (
        Path("/data")
        if Path("/data").is_dir() and os.access("/data", os.W_OK)
        else Path.home() / ".local/share"
    )
    default = Path(os.environ.get("XDG_DATA_HOME", data_root)) / "polari/assembly-bench.sqlite3"
    path = Path(os.environ.get("POLARI_ASSEMBLY_BENCH_DB", default))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS designs (id TEXT PRIMARY KEY, name TEXT, revision INTEGER, body TEXT, objects TEXT)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS uses (part TEXT, design TEXT, occurrence TEXT, PRIMARY KEY(part, design, occurrence))"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS generated_catalog "
                "(kind TEXT, name TEXT, definition TEXT, PRIMARY KEY(kind,name))"
            )
            yield db
    finally:
        db.close()


def _sqlite_saved():
    with database() as db:
        return [
            dict(r) for r in db.execute("SELECT id,name,revision FROM designs ORDER BY name,id")
        ]


def _sqlite_used_by(part):
    with database() as db:
        rows = db.execute(
            "SELECT d.id,d.name,d.body,u.occurrence FROM uses u JOIN designs d ON u.design=d.id "
            "WHERE u.part=? ORDER BY d.name,d.id,u.occurrence",
            (part,),
        )
        result = []
        last_id = None
        for row in rows:
            if row["id"] != last_id:
                design = json.loads(row["body"])
                parts = {p["id"]: p["part"] for p in design["parts"]}
                joins = {p: [] for p in parts}
                for step in design["steps"]:
                    for first, second in [("a", "b"), ("b", "a")]:
                        joins[step[first]].append(
                            dict(
                                step=step["id"],
                                method=step["method"],
                                mate=parts[step[second]],
                                mate_occurrence=step[second],
                            )
                        )
                last_id = row["id"]
            result.append(
                dict(
                    id=last_id,
                    name=row["name"],
                    occurrence=row["occurrence"],
                    joins=joins[row["occurrence"]],
                )
            )
        return result


def _sqlite_live_fixture_ids():
    with database() as db:
        return [
            r[0] for r in db.execute("SELECT DISTINCT part FROM uses WHERE part GLOB 'printed-*~*'")
        ]


def _sqlite_load(key):
    with database() as db:
        row = db.execute("SELECT body,objects,revision FROM designs WHERE id=?", (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        return dict(
            design=json.loads(row["body"]),
            objects=json.loads(row["objects"]),
            revision=row["revision"],
        )


def _sqlite_restore_catalog(catalog):
    with database() as db:
        for kind, name, definition in db.execute(
            "SELECT kind,name,definition FROM generated_catalog"
        ):
            table = catalog.parts if kind == "MechPartVariant" else catalog.features
            table.setdefault(name, json.loads(definition))


def _sqlite_save(design, objects, revision, definitions=()):
    if type(revision) is not int or revision < 0:
        raise ValueError("Expected non-negative revision.")
    key = design["id"]
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT revision FROM designs WHERE id=?", (key,)).fetchone()
        if (row[0] if row else 0) != revision:
            raise RevisionConflict("A newer revision exists. Reopen it before saving.")
        new = revision + 1
        db.execute(
            "INSERT OR REPLACE INTO designs VALUES (?,?,?,?,?)",
            (key, design["name"], new, json.dumps(design), json.dumps(objects)),
        )
        db.execute("DELETE FROM uses WHERE design=?", (key,))
        db.executemany(
            "INSERT INTO uses VALUES (?,?,?)",
            [(p["part"], key, p["id"]) for p in design["parts"]],
        )
        db.executemany(
            "INSERT OR IGNORE INTO generated_catalog VALUES (?,?,?)",
            [(kind, row["name"], json.dumps(row)) for kind, row in definitions],
        )
        return new


def _sqlite_generated():
    """(kind, name, definition_json) of every generated catalog entry in the SQLite store (bench_rows.import_sqlite)."""
    with database() as db:
        return [tuple(r) for r in db.execute("SELECT kind,name,definition FROM generated_catalog ORDER BY kind,name")]
