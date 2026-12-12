"""
@module mech_rails.custom.rail_rows

The mech_rails reference rows (arc mrl-1) built from the cited tables in rail_tables.py: one row per size, profile, rule
or generator; the full cited row goes into data_json unchanged. Duplicate idents (a second source for the same size)
get a -b / -c suffix and keep both values side by side (never merged or averaged).
"""
import json

from mech_rails.custom.rail_tables import TABLES
from mech_rails.objects.rail._shared import PROV, slug

NOTE = 'suite AI-Notes/plans/research_notes/linear_motion_rails_guides.md (read 2026-12-12)'
_ID_KEYS = ('size', 'carriage', 'kind', 'code', 'model', 'name', 'repo', 'accuracy')


def ident_of(r):
    parts = []
    for k in _ID_KEYS:
        v = r.get(k)
        if v not in (None, '', []):
            parts.append('-'.join(map(str, v)) if isinstance(v, list) else str(v))
            if k not in ('size',):
                break
    return ' '.join(parts) or 'row'


def reference_rows():
    out, seen = [], {}
    for table, rows in TABLES:
        for r in rows:
            fam = r.get('family') or r.get('kind') or ('generator' if (r.get('repo') or r.get('licence')) else 'rule')
            ident = ident_of(r).replace('https://github.com/', '')
            if 'std_lengths_mm' in r:
                ident = 'lengths ' + ident
            base = 'mrl-%s-%s' % (slug(fam), slug(ident))
            n = seen.get(base, 0)
            name = base
            while name in seen:
                n += 1
                name = '%s-%s' % (base, 'bcdefghijklmn'[n - 1])
            seen[base] = n
            seen[name] = 0
            ev = r.get('evidence', '')
            out.append(dict(
                name=name, family=fam, ident=ident, table=table or fam, standard=str(r.get('standard') or ''),
                data_json=json.dumps(r, sort_keys=True), evidence_json=json.dumps(ev, sort_keys=True),
                source=str(r.get('source') or r.get('url') or r.get('repo') or ''),
                note=str(r.get('note') or r.get('conflict') or '') + (' (second source for the same ident)' if n else ''),
                is_prior=True, provenance_id=PROV, notes=NOTE,
                _converge=('family', 'ident', 'table', 'standard', 'data_json', 'evidence_json', 'source', 'note',
                           'notes')))
    return out
