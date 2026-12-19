"""
@module tolerancing.custom.tol_standard_relations

arc gdt-14: DIN <-> ISO / EN counterparts, read from TolStandardRelation rows (a cited secondary list).

A counterpart is NOT an identity. DIN 912 is 'a modified version of ISO 4762' in the list's own words; for most
pairs the list says nothing about dimensions. So every answer here carries interchange 'unknown' unless a row was
upgraded by reading both texts, and no tolerancing check may carry a value from one side of a pair to the other.
"""
from tolerancing.custom.tol_tables import bound as _bound
import json
import re

RULE = ('a counterpart is not an identity: dimensions may differ between the two standards, so no value is carried '
        'across a pair; interchange stays unknown until both texts are read')
_PREFIX = re.compile(r'^(DIN\s+EN\s+ISO|DIN\s+ISO|DIN\s+EN|EN\s+ISO)\s+', re.I)


def _g(o, k, d=None):
    return o.get(k, d) if isinstance(o, dict) else getattr(o, k, d)


def _rows(manager, cls):
    tables = getattr(manager, 'objectTables', None) if manager is not None else None
    if tables is not None and cls in tables:
        return list((tables.get(cls) or {}).values())
    if cls == 'MechPartFamily':
        from mech.mech_catalog_seed import SEED_PART_FAMILIES
        return SEED_PART_FAMILIES
    from tolerancing import tolerancing_seed as s
    return s.TABLES.get(cls, [])


def normalise(text):
    """'iso 4762:2004' -> 'ISO 4762'; 'DIN EN ISO 4762' -> 'ISO 4762'; 'DIN 912' stays. The edition year is dropped:
    the list names standards without one."""
    t = re.sub(r'\s+', ' ', str(text or '').strip())
    t = re.sub(r':\d{4}.*$', '', t)
    m = _PREFIX.match(t)
    if m:
        t = ('ISO ' if 'ISO' in m.group(1).upper() else 'EN ') + t[m.end():]
    m = re.match(r'^(din|iso|en|iec|iso/iec)\s*(.*)$', t, re.I)
    return ('%s %s' % (m.group(1).upper(), m.group(2))).strip() if m else t


def counterparts(manager, standard):
    """rows that name `standard` on either side -> list of dicts (standard, counterparts, direction, relation, ...)"""
    q = normalise(standard)
    out = []
    for r in _rows(manager, 'TolStandardRelation'):
        try:
            cps = json.loads(_g(r, 'counterparts_json') or '[]')
        except ValueError:
            cps = []
        if normalise(_g(r, 'standard')) == q:
            direction, others = 'forward', cps
        elif q in [normalise(c) for c in cps]:
            direction, others = 'reverse', [_g(r, 'standard')]
        else:
            continue
        out.append(dict(row=_g(r, 'name'), standard=_g(r, 'standard'), title=_g(r, 'title'), status=_g(r, 'status'),
                        replaced_by=_g(r, 'replaced_by'), counterparts=cps, names=others, direction=direction,
                        relation=_g(r, 'relation'), interchange=_g(r, 'interchange') or 'unknown',
                        source=_g(r, 'source_note')))
    return out


@_bound
def tol_standard_counterparts(manager, standard='', family='', **_):
    """Analysis: the counterparts of one standard (either side), of one mech part family's standard, or - with neither -
    of every mech part family. Blank inputs arrive as ''."""
    standard, family = (standard or '').strip(), (family or '').strip()
    if standard:
        found = counterparts(manager, standard)
        return dict(ok=True, standard=normalise(standard), found=len(found), results=found, rule=RULE,
                    verdict='listed' if found else 'unknown',
                    why='' if found else 'the list names no counterpart for %s; that is not proof there is none'
                    % normalise(standard))
    fams = [f for f in _rows(manager, 'MechPartFamily') if not family or _g(f, 'name') == family]
    if family and not fams:
        return dict(ok=False, verdict='unknown', why='no MechPartFamily %r' % family, rule=RULE)
    res = []
    for f in fams:
        std = _g(f, 'standard') or ''
        found = counterparts(manager, std) if std else []
        res.append(dict(family=_g(f, 'name'), standard=std, verdict='listed' if found else 'unknown',
                        counterparts=sorted({n for x in found for n in x['names']}),
                        relation=sorted({x['relation'] for x in found}),
                        interchange=sorted({x['interchange'] for x in found}) or ['unknown'], rows=[x['row'] for x in found],
                        why='' if found else ('the family names no standard' if not std else
                                              'the list names no counterpart for %s' % normalise(std))))
    return dict(ok=True, families=len(res), listed=sum(1 for r in res if r['verdict'] == 'listed'), results=res,
                rule=RULE)
