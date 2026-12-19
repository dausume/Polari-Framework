"""
@module buildings.custom.codes

Building-code values as rows (arc bld, slice bld-5), and the questions asked of them. The first code held is the 2012
International Residential Code, read from the scan Public.Resource.Org published as law incorporated by reference.

  source_rows() / code_value_rows()        the seed rows, built from irc2012_floor.json
  live_loads(rows)                         the least live loads, per use
  deflection_limits(rows)                  the span/deflection limits, per kind of member
  span_table(rows, size)                   the longest spans a table allows for one lumber size
  judge_span(rows, size, span_mm, is_upper_bound)   one span against every cell of that table

Honesty rules:
- a value is what one edition prints. Nothing here says which edition is in force anywhere.
- pounds per square foot are turned to kPa with the code's own printed factor (0.0479), feet and inches to mm exactly
  (304.8 and 25.4, which the code also prints). The printed cell is kept beside the result.
- a span known only as an upper bound (a bought length) can be shown to meet a table, never to fail it: the real span
  may be shorter.
- a size, use or member the tables read do not cover is 'unknown', never a pass.
"""
import json
import os

PROV = 'bld-5'
HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, 'irc2012_floor.json'), encoding='utf-8') as _f:
    IRC = json.load(_f)
IRC_SOURCE = 'bsrc-icc-irc-2012'
PSF = IRC['si']['psf_to_kPa']


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def ft_in_to_mm(text):
    ft, inch = text.split('-')
    return round(int(ft) * 304.8 + int(inch) * 25.4, 1)


def source_rows():
    p = IRC['provenance']
    return [dict(
        name=IRC_SOURCE, display_name='International Residential Code, 2012 edition', source_kind='building-code',
        publisher=p['publisher'], edition=p['edition'], url=p['url'], file_sha1=p['pdf_sha1'],
        licence_note='Copyright International Code Council. Read from the copy Public.Resource.Org published as law '
                     'incorporated by reference: "%s" Only values and short quotes are held here.' % p['cover_notice'],
        what_read='Sections R301.4, R301.5 and R301.7; Table R301.5 (loads per area); Table R301.7; Table R502.3.1(2), '
                  'the 2 x 12 columns. ' + p['read_how'],
        not_read='Everything else, among it: Table R301.6 and snow, wind and seismic loads; the other floor tables '
                 '(R502.3.1 covers joists; cantilevers, girders and headers are separate tables); walls (chapter 6); '
                 'the ceiling joist tables; the ground snow load of any site; '
                 'foundations (chapter 4); the design values the span tables rest on.',
        is_prior=True, provenance_id=PROV, notes=p['edition_note'])]


def code_value_rows():
    out = []
    ll, df = IRC['live_loads'], IRC['deflection']
    for r in ll['rows']:
        out.append(dict(
            name='irc2012:live-load:' + r['key'], display_name='Least live load: ' + r['use'], source_ref=IRC_SOURCE,
            clause=ll['table'], subject='live-load', applies_to=r['use'], value=round(r['psf'] * PSF, 4), unit='kPa',
            as_printed=r['printed'], printed_unit='pounds per square foot', conversion_quote=IRC['si']['quote_r301_5'],
            conditions_json=json.dumps(dict(use=r['key'])), footnotes=r['footnotes'], page=str(ll['page']),
            quote='%s: %s | %s' % (ll['title'], r['use'], r['printed']), is_prior=True, provenance_id=PROV,
            notes=IRC['sections']['R301.5']))
    for r in df['rows']:
        out.append(dict(
            name='irc2012:deflection-limit:' + r['key'], display_name='Deflection limit: ' + r['member'],
            source_ref=IRC_SOURCE, clause=df['table'], subject='deflection-limit', applies_to=r['member'],
            value=float(r['ratio']), unit='span/deflection', as_printed=r['printed'], printed_unit='',
            conversion_quote='', conditions_json=json.dumps(dict(member=r['key'], length=r['printed'][0])),
            footnotes=r.get('footnotes', ''), page=str(df['page']),
            quote='%s: %s | %s. %s' % (df['title'], r['member'], r['printed'], df['note']), is_prior=True,
            provenance_id=PROV, notes=IRC['sections']['R301.7']))
    for sp in IRC['floor_joist_spans']:
        # Table R502.3.1(2) (living areas) keeps the names it had when it was the only table held; the sleeping-area
        # table says so in its names.
        prefix = 'irc2012:max-span:' + ('sleeping:' if sp['use'] == 'room-sleeping' else '')
        for r in sp['rows']:
            cond = dict(size=r['size'], spacing_in=r['spacing_in'], spacing_mm=round(float(r['spacing_in']) * 25.4, 2),
                        species_group=r['species_group'], grade=r['grade'], dead_load_psf=int(r['dead_load_psf']),
                        dead_load_kPa=round(int(r['dead_load_psf']) * PSF, 4), live_load_psf=sp['live_load_psf'],
                        live_load_kPa=round(sp['live_load_psf'] * PSF, 4), deflection_ratio=sp['deflection_ratio'],
                        use=sp['use'])
            key = '%s:%s:%s:%s:dl%s' % (r['size'], r['spacing_in'], r['species_group'].lower().replace(' ', '-'),
                                        r['grade'].replace('#', 'no'), r['dead_load_psf'])
            size = r['size'].replace('x', ' x ')
            out.append(dict(
                name=prefix + key,
                display_name='Longest floor joist span%s: %s %s %s at %s in, dead load %s psf' % (
                    ' (sleeping areas)' if sp['use'] == 'room-sleeping' else '', r['size'], r['species_group'],
                    r['grade'], r['spacing_in'], r['dead_load_psf']),
                source_ref=IRC_SOURCE, clause=sp['table'], subject='max-span', applies_to=sp['applies_to'],
                value=ft_in_to_mm(r['span_ft_in']), unit='mm', as_printed=r['span_ft_in'], printed_unit='ft - in.',
                conversion_quote=IRC['si']['quote_r502'], conditions_json=json.dumps(cond),
                footnotes=sp['footnotes'][r['footnote']] if r.get('footnote') else '', page=sp['page'],
                quote='%s: %s | %s %s | %s, dead load = %s psf | %s' % (
                    sp['title'], r['spacing_in'], r['species_group'], r['grade'], size, r['dead_load_psf'],
                    r['span_ft_in']),
                is_prior=True, provenance_id=PROV, notes=r.get('scan_note', '')))
    for sp in IRC.get('rafter_spans', []):
        kind = 'attached' if sp['use'].endswith('ceiling-attached') else 'not-attached'
        snow = sp.get('ground_snow_load_psf')                 # tables (3) to (8); (1) and (2) are roof live load
        load = (dict(ground_snow_load_psf=snow, ground_snow_load_kPa=round(snow * PSF, 4)) if snow else
                dict(live_load_psf=sp['roof_live_load_psf'], live_load_kPa=round(sp['roof_live_load_psf'] * PSF, 4)))
        for r in sp['rows']:
            note_b = r['span_ft_in'] == 'Note b'             # "Span exceeds 26 feet in length": a floor, not a span
            over = note_b or bool(r.get('at_least_ft_in'))   # or a cell the scan prints without its inches
            cond = dict(size=r['size'], spacing_in=r['spacing_in'], spacing_mm=round(float(r['spacing_in']) * 25.4, 2),
                        species_group=r['species_group'], grade=r['grade'], dead_load_psf=int(r['dead_load_psf']),
                        dead_load_kPa=round(int(r['dead_load_psf']) * PSF, 4), deflection_ratio=sp['deflection_ratio'],
                        use=sp['use'], at_least=over, **load)
            key = '%s:%s:%s:%s:dl%s' % (r['size'], r['spacing_in'], r['species_group'].lower().replace(' ', '-'),
                                        r['grade'].replace('#', 'no'), r['dead_load_psf'])
            out.append(dict(
                name='irc2012:max-span:rafter:%sceiling-%s:%s' % ('snow%d:' % snow if snow else '', kind, key),
                display_name='Longest rafter span (%sceiling %s): %s %s %s at %s in, dead load %s psf' % (
                    'ground snow %d psf, ' % snow if snow else '', kind.replace('-', ' '), r['size'], r['species_group'], r['grade'], r['spacing_in'], r['dead_load_psf']),
                source_ref=IRC_SOURCE, clause=sp['table'], subject='max-span', applies_to=sp['applies_to'],
                value=(RAFTER_OVER_MM if note_b else ft_in_to_mm(r['at_least_ft_in']) if over
                       else ft_in_to_mm(r['span_ft_in'].replace(' ', '-'))), unit='mm', as_printed=r['span_ft_in'],
                printed_unit='feet - inches', conversion_quote=IRC['si']['quote_r502'], conditions_json=json.dumps(cond),
                footnotes=sp['footnotes'][r['footnote']] if r.get('footnote') else '', page=sp['page'],
                quote='%s: %s | %s %s | %s, dead load = %s psf | %s' % (
                    sp['title'], r['spacing_in'], r['species_group'], r['grade'], r['size'].replace('x', ' x '),
                    r['dead_load_psf'], r['span_ft_in']),
                is_prior=True, provenance_id=PROV,
                notes=' '.join(x for x in (
                    'The cell prints "Note b" in place of a span: the span is more than 26 ft (7924.8 mm), which is '
                    'stored as a least value, not as the span.' if note_b else '', r.get('scan_note', '')) if x)))
    return out


def _of(rows, subject):
    return [r for r in rows if _g(r, 'subject') == subject]


def _cond(r):
    try:
        return json.loads(_g(r, 'conditions_json') or '{}')
    except ValueError:
        return {}


def live_loads(rows):
    return {_cond(r).get('use'): dict(kPa=_g(r, 'value'), as_printed=_g(r, 'as_printed'), use=_g(r, 'applies_to'),
                                      clause=_g(r, 'clause'), source=_g(r, 'source_ref')) for r in _of(rows, 'live-load')}


def deflection_limits(rows):
    return {_cond(r).get('member'): dict(ratio=_g(r, 'value'), as_printed=_g(r, 'as_printed'),
                                         member=_g(r, 'applies_to'), clause=_g(r, 'clause'), source=_g(r, 'source_ref'))
            for r in _of(rows, 'deflection-limit')}


FLOOR_USES = ('room-not-sleeping', 'room-sleeping')
RAFTER_USES = ('rafter-ceiling-not-attached', 'rafter-ceiling-attached')          # roof live load 20 psf
#: ground snow load in psf -> the two tables for it (ceiling not attached, ceiling attached)
RAFTER_SNOW_USES = {n: ('rafter-snow%d-ceiling-not-attached' % n, 'rafter-snow%d-ceiling-attached' % n)
                    for n in (30, 50, 70)}
ALL_RAFTER_USES = RAFTER_USES + tuple(u for n in sorted(RAFTER_SNOW_USES) for u in RAFTER_SNOW_USES[n])
RAFTER_OVER_MM = 7924.8                     # 26 ft: a rafter cell that prints "Note b" allows more than this


def span_table(rows, size, use='room-not-sleeping'):
    """Every cell held for one lumber size ('2x12' or '2 x 12') and one use of the floor, as dicts with the span in
    mm. The use is a live-load key: 'room-not-sleeping' (40 psf table) or 'room-sleeping' (30 psf table). Rows seeded
    before the sleeping-area table was held carry no use and are living-area rows."""
    want = size.replace(' ', '').lower()
    out = []
    for r in _of(rows, 'max-span'):
        c = _cond(r)
        if (c.get('size') or '').replace(' ', '').lower() == want and c.get('use', 'room-not-sleeping') == use:
            out.append(dict(c, span_mm=_g(r, 'value'), as_printed=_g(r, 'as_printed'), clause=_g(r, 'clause'),
                            source=_g(r, 'source_ref'), name=_g(r, 'name')))
    return out


def spacings_mm(rows, size):
    return sorted({c['spacing_mm'] for u in FLOOR_USES for c in span_table(rows, size, u)})


def judge_span(rows, size, span_mm, is_upper_bound=True, use='room-not-sleeping', where=None, spacing_mm=None):
    """One span against every cell of the span table for that size and use of the floor. 'meets' = no longer than the
    shortest allowed span; 'fails' = longer than the longest, and only when the span is the design's own; otherwise
    'unknown', with the cells that allow it.

    where narrows the cells to what is stated (species_group, grade, dead_load_psf). spacing_mm is the member's own
    spacing: the cells at the nearest listed spacing that is not narrower are used, and a spacing wider than any the
    table lists is not covered by the table at all. A cell that prints "Note b" (rafters) allows more than 26 ft
    without saying how much, so a span beyond it is unknown, never a failure."""
    cells = span_table(rows, size, use)
    if not cells:
        return dict(verdict='unknown', reason='no span table is held for size %r and use %r' % (size, use), cells=0)
    for k, v in (where or {}).items():
        cells = [c for c in cells if c.get(k) == v]
    if not cells:
        return dict(verdict='unknown', reason='the table has no cell for %r' % (where,), cells=0, use=use)
    if spacing_mm is not None:
        listed = sorted({c['spacing_mm'] for c in cells})
        covering = [s for s in listed if s >= spacing_mm - 1e-9]
        if not covering:
            return dict(verdict='not-covered', cells=0, use=use, spacing_mm=spacing_mm, widest_listed_mm=listed[-1],
                        clause=cells[0]['clause'], source=cells[0]['source'],
                        reason='the spacing, %g mm, is wider than the widest the table lists, %g mm: the table does '
                               'not cover this member, which is neither a pass nor a failure' % (spacing_mm, listed[-1]))
        cells = [c for c in cells if c['spacing_mm'] == covering[0]]
    lo, hi = min(cells, key=lambda c: c['span_mm']), max(cells, key=lambda c: c['span_mm'])
    allow = [c for c in cells if c['span_mm'] >= span_mm]
    if len(allow) == len(cells):
        verdict, reason = 'meets', 'no longer than the shortest span the table allows for this size'
    elif not allow and hi.get('at_least'):
        verdict, reason = 'unknown', ('longer than %s, where the table gives no span (it prints "%s"), so the longest '
                                      'span allowed is not known' % (
                                          '26 ft' if hi['as_printed'] == 'Note b' else '%g mm' % hi['span_mm'],
                                          hi['as_printed']))
    elif not allow and not is_upper_bound:
        verdict, reason = 'fails', 'longer than the longest span the table allows for this size'
    elif not allow:
        verdict, reason = 'unknown', ('longer than every span the table allows, but this length is an upper bound on '
                                      'the span, not the span')
    else:
        verdict, reason = 'unknown', ('allowed in %d of %d cells; which cell applies needs the species group, grade, '
                                      'spacing and dead load' % (len(allow), len(cells)))

    def brief(c):
        return dict(span_mm=c['span_mm'], as_printed=c['as_printed'], spacing_mm=c['spacing_mm'],
                    species_group=c['species_group'], grade=c['grade'], dead_load_kPa=c['dead_load_kPa'])
    return dict(verdict=verdict, reason=reason, span_mm=span_mm, span_is_upper_bound=bool(is_upper_bound),
                clause=cells[0]['clause'], source=cells[0]['source'], cells=len(cells), cells_allowing=len(allow),
                shortest_allowed=brief(lo), longest_allowed=brief(hi),
                margin_to_shortest=(lo['span_mm'] - span_mm) / lo['span_mm'],
                margin_to_longest=(hi['span_mm'] - span_mm) / hi['span_mm'],
                allowing=[brief(c) for c in sorted(allow, key=lambda c: -c['span_mm'])],
                use=use,
                applies_to=('rafters, %s, ceiling %s to rafters, span/deflection %s' % (
                    'ground snow load %s kPa' % cells[0]['ground_snow_load_kPa'] if 'ground_snow_load_kPa' in cells[0]
                    else 'roof live load %s kPa' % cells[0]['live_load_kPa'],
                    'attached' if use.endswith('ceiling-attached') else 'not attached',
                    cells[0]['deflection_ratio'])) if use in ALL_RAFTER_USES else (
                    'floor joists of residential %s areas, live load %s kPa, span/deflection %s' % (
                        'sleeping' if use == 'room-sleeping' else 'living', cells[0]['live_load_kPa'],
                        cells[0]['deflection_ratio'])))
