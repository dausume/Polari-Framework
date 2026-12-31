"""
@module ornament.ornament_sources_seed

The proven sources and the patterns drawn after them, from ornament_catalogue.json. Every source was read on its holder's own page on 2026-12-30; the museums' and Wikimedia
Commons' records were then asked again by their data services and agreed.
"""
import json
import os

from ornament.custom.motifs import sort_of

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ornament_catalogue.json'), encoding='utf-8') as _f:
    _C = json.load(_f)
SEED_SOURCES = _C['sources']
SEED_PATTERNS = [dict(p, sort=sort_of(p['motif']) if p['motif'] else 'single') for p in _C['patterns']]


def _faces(theme):
    """a plain first choice for each face: bands on drawers and front plates, an all-over pattern on the sides, a single one or the all-over on top"""
    P = [p for p in SEED_PATTERNS if p['theme_ref'] == theme]
    pick = lambda *sorts: next((p['name'] for s in sorts for p in P if p['sort'] == s), None)  # noqa: E731
    out = dict(top=pick('single', 'all-over', 'band'), side=pick('all-over', 'band', 'single'), drawer=pick('band', 'all-over', 'single'), plate=pick('band', 'all-over', 'single'))
    return {k: v for k, v in out.items() if v}


THEME_FACES = {t: _faces(t) for t in dict.fromkeys(p['theme_ref'] for p in SEED_PATTERNS)}
