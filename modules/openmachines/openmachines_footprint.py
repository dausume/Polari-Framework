"""
@module openmachines.openmachines_footprint

mpm-5 (arc mpm): the compression and sharing report, as MachineFootprint rows computed from the seeded rows.

Bytes = compact sorted JSON of a row as seeded (`row_bytes`). The same proxy for every row, so the ratios are
fair; it is not a database page count. Nothing here is measured from outside the seed: CAD sizes are the
OpenDesignFile rows' own measured `bytes`.
"""
import json
from collections import Counter, defaultdict

PROV = 'mpm-5'
#: a source reference after interning: 'src:' + 10 hex characters, quoted, as one JSON value
REF_BYTES = len(json.dumps('src:0123456789'))


def row_bytes(r):
    return len(json.dumps({k: v for k, v in r.items() if k != '_converge'}, sort_keys=True,
                          separators=(',', ':')).encode())


def field_bytes(rows):
    c = Counter()
    for r in rows:
        for k, v in r.items():
            if k != '_converge':
                c[k] += len(json.dumps(k)) + 1 + len(json.dumps(v, separators=(',', ':')).encode()) + 1
    return c


def _row(scope, subject, **kw):
    base = dict(name='mfp:%s:%s' % (scope, subject), scope=scope, subject_ref=subject, is_prior=True,
                provenance_id=PROV, notes='')
    base.update(kw)
    return base


def machine_rows(stocks, parts, uses, files):
    st = {s['name']: s for s in stocks}
    pt = {p['name']: p for p in parts}
    part_users, stock_users = defaultdict(set), defaultdict(set)
    for u in uses:
        part_users[u['part_ref']].add(u['project_ref'])
        if pt[u['part_ref']]['stock_ref']:
            stock_users[pt[u['part_ref']]['stock_ref']].add(u['project_ref'])
    out = []
    for m in sorted({u['project_ref'] for u in uses}):
        us = [u for u in uses if u['project_ref'] == m]
        ps = sorted({u['part_ref'] for u in us})
        ss = sorted({pt[p]['stock_ref'] for p in ps if pt[p]['stock_ref']})
        ref = (sum(row_bytes(u) for u in us) + sum(row_bytes(pt[p]) / len(part_users[p]) for p in ps)
               + sum(row_bytes(st[s]) / len(stock_users[s]) for s in ss))
        flat = sum(row_bytes(dict(u, part=pt[u['part_ref']], stock=st.get(pt[u['part_ref']]['stock_ref'], {})))
                   for u in us)
        fs = [f for f in files if f['project_ref'] == m and f['bytes'] > 0]
        out.append(_row('machine', m, rows=len(us) + len(ps) + len(ss), bytes=round(ref), bom_lines=len(us),
                        unique_parts=len(ps), parts_shared=sum(1 for p in ps if len(part_users[p]) > 1),
                        stocks=len(ss), stocks_shared=sum(1 for s in ss if len(stock_users[s]) > 1),
                        parts_with_recipe=sum(1 for p in ps if pt[p].get('mech_recipe_revision')),
                        flat_bytes=flat, cad_files=len(fs), cad_bytes=sum(f['bytes'] for f in fs),
                        cad_basis=('measured sizes of its %d store files (%s)' % (len(fs), ', '.join(
                            '%d %s' % (n, k) for k, n in sorted(Counter(f['fmt'] for f in fs).items())))
                                   if fs else 'no CAD for this machine in the store'),
                        notes='a part or stock shared by n machines counts 1/n here; references hold each part\'s '
                              'blank, not its holes (those stay on the drawing)'))
    return out


def module_group_rows(machine_footprints, module_uses, counted, family_of):
    """A module group stored once vs copied into each user. Only groups with a decomposed member (a machine row
    whose project is in the group's family) get a row; its size is that member's reference bytes."""
    out = []
    by_machine = {r['subject_ref']: r for r in machine_footprints}
    for g in sorted({u['group_ref'] for u in module_uses}):
        members = [m for m in by_machine if family_of.get(m) == g]
        if not members:
            continue
        size = max(by_machine[m]['bytes'] for m in members)
        us = [u for u in module_uses if u['group_ref'] == g and u['status'] in counted]
        users = sorted({u['project_ref'] for u in us})
        once = size + sum(row_bytes(u) for u in us)
        out.append(_row('module-group', g, rows=len(us), bytes=once, users=len(users),
                        copied_bytes=size * len(users),
                        notes='decomposed member(s): %s (%d B as references); stored once + %d use rows vs a copy of '
                              'that decomposition in each of %d users (statuses %s). A user\'s own variant would '
                              'add its knob values (MachineModuleParameter), not a copy.'
                              % (', '.join(members), size, len(us), len(users), '/'.join(counted))))
    return out


def class_rows(tables):
    """tables: [(class name, rows)] -> where each class's bytes go, and what interning source URLs leaves."""
    out = []
    for cls, rows in tables:
        fb = field_bytes(rows)
        srcs = {r['source'] for r in rows if r.get('source')}
        src_b = fb.get('source', 0)
        interned = (sum(fb.values()) - src_b + len(rows) * (len(json.dumps('source_ref')) + 1 + REF_BYTES + 1)
                    + sum(row_bytes(dict(name='src:0123456789', url=s, is_prior=True, provenance_id=PROV))
                          for s in srcs)) if srcs else 0
        out.append(_row('class', cls, rows=len(rows), bytes=sum(fb.values()),
                        field_bytes_json=json.dumps(dict(fb.most_common()), sort_keys=False),
                        distinct_sources=len(srcs), source_bytes=src_b, interned_bytes=interned,
                        notes=('%d rows cite %d distinct sources; interning them as source rows would store each URL '
                               'once and leave a %d-byte reference per row' % (len(rows), len(srcs), REF_BYTES))
                        if srcs else 'no source field'))
    return out
