"""Atomic design snapshots and a reverse occurrence index for the bench."""

import json
import os
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class RevisionConflict(ValueError):
    pass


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


def saved():
    with database() as db:
        return [
            dict(r) for r in db.execute("SELECT id,name,revision FROM designs ORDER BY name,id")
        ]


def used_by(part):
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


def live_fixture_ids():
    with database() as db:
        return [
            r[0] for r in db.execute("SELECT DISTINCT part FROM uses WHERE part GLOB 'printed-*~*'")
        ]


def load(key):
    with database() as db:
        row = db.execute("SELECT body,objects,revision FROM designs WHERE id=?", (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        return dict(
            design=json.loads(row["body"]),
            objects=json.loads(row["objects"]),
            revision=row["revision"],
        )


def restore_catalog(catalog):
    with database() as db:
        for kind, name, definition in db.execute(
            "SELECT kind,name,definition FROM generated_catalog"
        ):
            table = catalog.parts if kind == "MechPartVariant" else catalog.features
            table.setdefault(name, json.loads(definition))


def save(design, objects, revision, definitions=()):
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
