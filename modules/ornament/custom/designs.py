"""
@module ornament.custom.designs

The analyses of the ornament catalogue: a design as a map of grey for mathshapes.custom.surface_relief (isle), as SVG for laser and CNC, the
catalogue with its origins, a theme for a whole shelf, and an engraving of any part one of our generators can draw. A pattern is refused unless
every source it names is open and proven. Nothing drawn is kept.
"""
import inspect
import json
import math

import numpy as np

from ornament.custom import drawn, motifs
from polariNoCode.analysis_calls import read_only

MOST_CELLS = 2500000                                                    # of one answer


def _g(r, k, d=None):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


def _j(v, d):
    if isinstance(v, str):
        return json.loads(v) if v.strip() else d
    return v if v is not None else d


def _rows(manager, cls):
    t = ((getattr(manager, 'objectTables', None) or {}).get(cls) or {}) if manager is not None else {}
    if t:
        return list(t.values())
    from ornament import ornament_seed as S
    return S.SEEDS[cls]


def _row(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def origin(manager, pattern):
    """([one dict per source], credit line, why not)"""
    names = _j(_g(pattern, 'source_refs_json'), [])
    out = []
    if not names:
        return [], '', '%s names no source: nothing without a clear origin is drawn' % _g(pattern, 'name')
    for n in names:
        s = _row(manager, 'OrnamentSource', n)
        lic = _row(manager, 'OrnamentLicence', _g(s, 'licence_ref', '')) if s is not None else None
        lack = 'is not held' if s is None else 'has no open licence' if lic is None else 'was never confirmed' if _g(s, 'proof') != 'confirmed' else \
            'has no page' if not _g(s, 'url') else 'quotes no words of its licence' if not _g(s, 'licence_quote') else ''
        if lack:
            return [], '', 'source %s %s' % (n, lack)
        by = ', '.join(x for x in (_g(s, 'author', ''), _g(s, 'culture', ''), _g(s, 'made', '')) if x) or 'maker not recorded'
        out.append(dict(source=n, by=by, proof='%s, read %s: "%s"' % (_g(s, 'url'), _g(s, 'checked_on', ''), _g(s, 'licence_quote')), licence=_g(lic, 'display_name'), licence_text=_g(lic, 'url'), needs_credit=_g(lic, 'needs_credit') == 'yes', share_alike=_g(lic, 'share_alike') == 'yes',
                        **{k: _g(s, k, '') for k in ('title', 'culture', 'made', 'author', 'author_died', 'holder', 'ref', 'url', 'licence_quote', 'licence_url', 'kind', 'checked_on')}))
    for o in out:                                                       # one line per source, for the notice that goes with a part's files
        o['credit'] = '%s: ' + ('line picture made from the image of' if _g(pattern, 'picture') else 'own drawing after') + ' %s (%s), %s %s, %s, %s'
        o['credit'] = o['credit'] % (_g(pattern, 'display_name'), o['title'], o['by'], o['holder'], o['ref'], o['licence'], o['url'])
    credit = '; '.join(o['credit'] for o in out)
    return out, credit, None


def drawing(manager, pattern, width_mm, height_mm, line_mm, repeat_mm):
    """-> (Drawing, row, w, h, line, repeat, origins, credit) or why not"""
    r = _row(manager, 'OrnamentPattern', pattern)
    if r is None:
        return None, 'no OrnamentPattern %r: ask orn-catalogue' % pattern
    src, credit, why = origin(manager, r)
    if why:
        return None, why
    w, h = _num(width_mm), _num(height_mm)
    if not w or not h or w <= 0 or h <= 0:
        return None, 'state width_mm and height_mm of the face'
    line = _num(line_mm) or float(_g(r, 'line_mm'))
    if _g(r, 'picture'):
        return (None, r, w, h, line, 0.0, src, credit), None
    f = motifs.MOTIFS.get(_g(r, 'motif'))
    if f is None:
        return None, 'no motif %r' % _g(r, 'motif')
    rep = _num(repeat_mm) or float(_g(r, 'repeat_mm'))
    if line <= 0 or rep < 4 * line:
        return None, 'a repeat of %.3g mm is too small for lines of %.3g mm: at least four times' % (rep, line)
    if motifs.sort_of(_g(r, 'motif')) == 'band':
        rep = min(rep, h * 0.8)                                         # a band is as high as its repeat: it must fit the face
        if rep < 4 * line:
            return None, 'a face %.3g mm high is too low for this band with lines of %.3g mm' % (h, line)
    more = _j(_g(r, 'params_json'), {})
    odd = set(more) - set(inspect.signature(f).parameters)
    if odd:
        return None, 'the motif %s knows no %s' % (_g(r, 'motif'), ', '.join(sorted(odd)))
    return (f(w, h, rep, **more), r, w, h, line, rep, src, credit), None


def _holds(r, drawn_mm, finest_mm):
    """can a tool whose finest stroke is finest_mm make this picture at this width: (yes, least width, what to do)"""
    least = finest_mm / float(_g(r, 'picture_finest'))
    ok = drawn_mm >= least * 0.98
    return ok, least, '' if ok else 'the picture is drawn %.0f mm wide; its lines need %.0f mm with a tool that makes strokes of %.2g mm, or a finer tool: %.2g mm at this size' % (
        drawn_mm, least, finest_mm, drawn_mm * float(_g(r, 'picture_finest')))


def _pictured(r, w, h, cell):
    import os
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pictures', os.path.basename(_g(r, 'picture')))
    return drawn.picture(here, _g(r, 'picture_sha256'), w, h, cell)


@read_only
def grey(manager=None, pattern='', width_mm='', height_mm='', cell_mm='', line_mm='', repeat_mm='', finest_mm='', **_):
    """analysis orn-design-grey"""
    d, why = drawing(manager, pattern, width_mm, height_mm, line_mm, repeat_mm)
    if why:
        return dict(ok=False, refusal=why)
    D, r, w, h, line, rep, src, credit = d
    finest = _num(finest_mm) or 0.4
    cell = _num(cell_mm) or max(0.2 if D is not None else 0.1, math.ceil(100 * math.sqrt(w * h / MOST_CELLS)) / 100.0)
    if cell <= 0 or (D is not None and cell > line / 2.0 + 1e-9):
        return dict(ok=False, refusal='cells of %.3g mm are too coarse for lines of %.3g: at most half' % (cell, line))
    if w * h / cell ** 2 > MOST_CELLS:
        return dict(ok=False, refusal='%.2g cells in one answer, at most %.2g: a coarser cell or a smaller face' % (w * h / cell ** 2, MOST_CELLS))
    try:
        Z, across = (drawn.height_map(D, w, h, line, cell), None) if D is not None else _pictured(r, w, h, cell)
    except (OSError, ValueError) as e:
        return dict(ok=False, refusal=str(e))
    clear, least, advice = _holds(r, across, finest) if across else (line >= finest, None, '' if line >= finest else 'lines of %.2g mm are finer than the tool makes' % line)
    return dict(ok=True, clear=clear, advice=advice, least_width_mm=least, finest_mm=finest, pattern=pattern, width_mm=w, height_mm=h, cell_mm=cell, line_mm=line, repeat_mm=rep, rows=np.rint(Z[::-1] * 255).astype(int).tolist(), covered=float(Z.mean()),
                suits='solid', credit=credit, origin=src, care=_g(r, 'care', ''), follows=_g(r, 'follows', ''))


@read_only
def svg(manager=None, pattern='', width_mm='', height_mm='', line_mm='', repeat_mm='', finest_mm='', **_):
    """analysis orn-design-svg"""
    d, why = drawing(manager, pattern, width_mm, height_mm, line_mm, repeat_mm)
    if why:
        return dict(ok=False, refusal=why)
    D, r, w, h, line, rep, src, credit = d
    if D is None:
        from xml.sax.saxutils import escape
        from ornament.custom.part_view import outlines
        try:
            Z, across = _pictured(r, w, h, 0.08)
        except (OSError, ValueError) as e:
            return dict(ok=False, refusal=str(e))
        d = ' '.join('M' + ' L'.join('%.2f %.2f' % (x, h - y) for x, y in c) + ' Z' for c in outlines(Z, 0.08))
        clear, least, advice = _holds(r, across, _num(finest_mm) or 0.1)
        return dict(ok=True, clear=clear, advice=advice, least_width_mm=least, pattern=pattern, width_mm=w, height_mm=h, line_mm=line, repeat_mm=0.0, credit=credit, origin=src, note='a picture as filled curves', svg='<svg xmlns="http://www.w3.org/2000/svg" '
                    'width="%gmm" height="%gmm" viewBox="0 0 %g %g"><title>%s</title><desc>%s</desc><path fill="#000" fill-rule="evenodd" d="%s"/></svg>\n' % (w, h, w, h, escape(_g(r, 'display_name')), escape(credit), d))
    return dict(ok=True, pattern=pattern, width_mm=w, height_mm=h, line_mm=line, repeat_mm=rep, svg=drawn.svg(D, w, h, line, _g(r, 'display_name'), credit), credit=credit, origin=src,
                note='engrave it as it is; it is not a set of cut lines: woven and layered parts hide what is under them with white')


@read_only
def catalogue(manager=None, theme='', **_):
    """analysis orn-catalogue"""
    T = sorted(_rows(manager, 'OrnamentTheme'), key=lambda t: float(_g(t, 'order', 0) or 0))
    if theme and theme not in [_g(t, 'name') for t in T]:
        return dict(ok=False, refusal='no OrnamentTheme %r: %s' % (theme, ', '.join(_g(t, 'name') for t in T)))
    out, bad = [], []
    for t in T:
        if theme and _g(t, 'name') != theme:
            continue
        P = []
        for p in _rows(manager, 'OrnamentPattern'):
            if _g(p, 'theme_ref') != _g(t, 'name'):
                continue
            src, credit, why = origin(manager, p)
            if why:
                bad.append(dict(pattern=_g(p, 'name'), why=why))
            P.append(dict(pattern=_g(p, 'name'), display_name=_g(p, 'display_name'), sort=_g(p, 'sort'), usable=not why, why=why, credit=credit, care=_g(p, 'care', ''), follows=_g(p, 'follows', ''),
                          origin=src))
        out.append(dict(theme=_g(t, 'name'), display_name=_g(t, 'display_name'), what=_g(t, 'what'), faces=_j(_g(t, 'faces_json'), {}), patterns=P))
    return dict(ok=True, themes=out, patterns=sum(len(t['patterns']) for t in out), not_usable=bad)


@read_only
def theme_shelf(manager=None, theme='', faces='', nozzle_mm='', **_):
    """analysis orn-theme-shelf"""
    t = _row(manager, 'OrnamentTheme', theme)
    if t is None:
        return dict(ok=False, refusal='no OrnamentTheme %r: %s' % (theme, ', '.join(_g(x, 'name') for x in _rows(manager, 'OrnamentTheme'))))
    F, nozzle = _j(faces, None), _num(nozzle_mm) or 0.4
    if not F:
        return dict(ok=False, refusal='state faces: {"top": [width_mm, height_mm], ...}')
    pick, out, credits = _j(_g(t, 'faces_json'), {}), [], []
    for face, size in F.items():
        if face not in pick:
            out.append(dict(face=face, pattern=None, why='this theme leaves it plain'))
            continue
        others = [_g(p, 'name') for p in _rows(manager, 'OrnamentPattern') if _g(p, 'theme_ref') == theme and _g(p, 'name') != pick[face]]
        first, line_out = None, None
        for n in [pick[face]] + others:                                 # a picture too fine for this face and tool gives way to the next of the theme
            d, why = drawing(manager, n, size[0], size[1], '', '')
            if why:
                line_out = line_out or dict(face=face, pattern=n, why=why)
                continue
            r, line, rep, credit = d[1], d[4], d[5], d[7]
            clear, advice = (line >= 2 * nozzle, 'lines of %.3g mm are under two widths of a %.3g nozzle' % (line, nozzle))
            if d[0] is None:
                try:
                    clear, _least, advice = _holds(r, _pictured(r, size[0], size[1], 0.5)[1], nozzle)
                except (OSError, ValueError) as e:
                    clear, advice = False, str(e)
            if clear:
                line_out = dict(face=face, pattern=n, display_name=_g(r, 'display_name'), line_mm=line, repeat_mm=rep, prints=True, why='' if first is None else 'instead of %s: %s' % first, care=_g(r, 'care', ''))
                if credit not in credits:
                    credits.append(credit)
                break
            first = first or (_g(r, 'display_name'), advice)
        out.append(line_out if line_out else dict(face=face, pattern=pick[face], prints=False, why='%s: %s' % first))
    return dict(ok=True, theme=theme, display_name=_g(t, 'display_name'), faces=out, credits=credits,
                put_on_by='mathshapes.custom.surface_relief (isle): depth, places to keep free and printing direction are checked there')


def _part(manager, analysis, inputs, piece):
    """-> ((points, triangles), the generator's answer, why not)"""
    from ornament.custom import part_view as V
    from polariNoCode.analysis_calls import call_analysis
    if not analysis:
        return None, None, 'analysis not stated: which generator draws the part? e.g. mech-printed-screw, mech-printed-nut, mech-screw-render, mech-bit-render'
    if analysis.startswith('orn-') or analysis.startswith('ornament.'):
        return None, None, 'an engraving is made of a part, not of an ornament'
    given = _j(inputs, {})
    try:
        r = call_analysis(manager, analysis, given if piece else dict(given, file='yes'))
    except (LookupError, KeyError, ValueError, TypeError, AttributeError, ImportError) as e:
        return None, None, '%s did not draw: %s' % (analysis, e)
    if not isinstance(r, dict) or not r.get('ok'):
        return None, None, '%s did not draw: %s' % (analysis, (r or {}).get('refusal') or (r or {}).get('error') or 'no answer')
    if piece:
        spec = ((r.get('parts') or {}).get(piece) or {}).get('spec')
        if spec is None:
            return None, None, '%s has no piece %r: %s' % (analysis, piece, ', '.join(sorted(r.get('parts') or {})) or 'none')
        from mech.custom.assembly_geometry import Worker, freecad_available
        ok, why = freecad_available()
        if not ok:
            return None, None, 'this part is a CAD solid and needs FreeCAD: %s' % why
        import base64
        import tempfile
        w = Worker()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                b = w('build', specs={'part': spec}, cache_dir=tmp)['part']
                if b.get('error'):
                    return None, None, 'the solid did not build: %s' % b['error']
                with open(b['stl'], 'rb') as f:
                    file = dict(format='stl', contentBase64=base64.b64encode(f.read()).decode())
        finally:
            w.close()
    else:
        file = r.get('file')
        if not file:
            return None, None, '%s answers with no file: state which piece of it (%s)' % (analysis, ', '.join(sorted(r.get('parts') or {})) or 'it names none')
    return V.mesh(file), r, None


MOST_VIEWS = 8
MOST_MEMBERS = 24


def _views(view):
    """one view, or a list: "side, above, cut" or ["side", "above"]"""
    if isinstance(view, (list, tuple)):
        return [str(v).strip() for v in view]
    v = str(view or '').strip()
    return [str(x).strip() for x in json.loads(v)] if v.startswith('[') else [x.strip() for x in v.split(',')] if ',' in v else [v]


def _members(inputs):
    """([the inputs of each part meant], 'one' | 'range' | 'set'). An input given as [from, to] in numbers is a range: its smallest and its largest. A longer list,
    or one of names, is a set: every one of them"""
    given = _j(inputs, {})
    number = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)  # noqa: E731
    lists = {k: list(v) for k, v in given.items() if isinstance(v, (list, tuple)) and len(v) > 0}
    if not lists:
        return [given], 'one'
    sets = {k: v for k, v in lists.items() if len(v) != 2 or not all(number(x) for x in v)}
    if not sets:
        return [dict(given, **{k: min(v) for k, v in lists.items()}), dict(given, **{k: max(v) for k, v in lists.items()})], 'range'
    if len(sets) > 1 or len(lists) > len(sets):
        raise ValueError('a set is one list of names or sizes; the other inputs one value each')
    k, v = next(iter(sets.items()))
    return [dict(given, **{k: x}) for x in v], 'set' if len(v) > 1 else 'one'


def _together(all_, kind):
    """how a figure of several parts is said: from ... to ..., or every one of up to five"""
    vals = []
    for d in all_:
        if d['text'] not in [t for _v, t in vals]:
            vals.append((d['value'], d['text']))
    if len(vals) == 1:
        return vals[0][1]
    if all(isinstance(v, str) for v, _t in vals):                       # names: "Phillips 1, 2; Hexagon 4 mm"
        groups = {}
        for v, t in vals:
            head = t[:t.index(v)] if v in t else ''
            groups.setdefault((head, t[len(head) + len(v):]), []).append(v)
        order = lambda v: (0, float(v)) if _num(v) is not None else (1, v)  # noqa: E731
        return '; '.join('%s%s%s' % (a, ', '.join(sorted(v, key=order)), b) for (a, b), v in groups.items())
    vals.sort(key=lambda t: t[0])
    return ', '.join(t for _v, t in vals) if kind == 'set' and len(vals) <= 5 else '%s to %s' % (vals[0][1], vals[-1][1])


def _facing(P, rule, view):
    """turned so that the picture shows the full width: a flat (a nut's, a bed flat) square to the eye, not cut off at one side"""
    if any(d.get('flats') for d in rule) or view not in ('side', 'cut'):
        return 0.0
    return 0.0 if np.ptp(P[:, 0]) >= np.ptp(P[:, 1]) - 1e-6 else 90.0


def _engraved(manager, analysis, inputs, piece, view, spin_deg, roll_deg, width_mm, height_mm, cell_mm, line_mm, margin_mm, also, same_scale, gap_mm, dims, letter_mm, legend, show):
    from ornament.custom import dimensions as DM, part_view as V
    w, h, line = _num(width_mm), _num(height_mm), _num(line_mm) or 0.8
    cell, margin = _num(cell_mm) or min(0.1, line / 8.0), 1.5 if _num(margin_mm) is None else _num(margin_mm)
    gap, cap, dims = 3.0 * line if _num(gap_mm) is None else _num(gap_mm), _num(letter_mm) or max(3.2, 4.0 * line), str(dims or 'yes').strip().lower()
    show = str(show or '').strip().lower()
    if show not in ('', 'one', 'first', 'ends', 'all'):
        return None, 'of a set, show one, ends or all, not %r' % show                    # first: the smallest
    if dims not in ('yes', 'all', 'no'):
        return None, 'dims is yes, all or no, not %r' % dims
    try:
        parts = [dict(analysis=analysis, inputs=inputs, piece=piece, view=view, spin_deg=spin_deg, roll_deg=roll_deg)] + list(_j(also, []))
        wanted = [(p, _views(p.get('view')), _members(p.get('inputs'))) for p in parts]
    except (ValueError, AttributeError, TypeError) as e:
        if 'a set is' in str(e):
            return None, str(e)
        return None, 'view is a name or a list of them; also is a JSON list of {analysis, inputs, piece, view, spin_deg, roll_deg}'
    odd = [v for _p, vs, _e in wanted for v in vs if v and v not in V.VIEWS]
    # which of several parts are drawn: a range its two ends, a set one typical part, unless asked otherwise
    drawn_ = [dict(one=[len(e[0]) // 2], first=[0], ends=[0, len(e[0]) - 1], all=list(range(len(e[0]))))[show or dict(one='one', range='ends', set='one')[e[1]]] if len(e[0]) > 1 else [0] for _p, _v, e in wanted]
    count = sum(len(vs) + len(q) - 1 for (_p, vs, _e), q in zip(wanted, drawn_))
    if any(len(e[0]) > MOST_MEMBERS for _p, _v, e in wanted):
        return None, 'a set of at most %d' % MOST_MEMBERS
    if odd or count > MOST_VIEWS:
        return None, 'a part is seen from %s, not %r' % (', '.join(V.VIEWS), odd[0]) if odd else '%d pictures side by side, at most %d' % (count, MOST_VIEWS)
    if not w or not h or min(w, h) <= 2 * margin + 4 * line:
        return None, 'state width_mm and height_mm of the place, larger than its margin and four lines'
    if cell > line / 4.0 + 1e-9 or w * h / cell ** 2 > MOST_CELLS:
        return None, 'cells of %.3g mm: at most a quarter of the line, and at most %.2g of them' % (cell, MOST_CELLS)
    items, own, made, each, words, names = [], [], [], [], [], []
    for (p, views, (members, kind)), shown_ in zip(wanted, drawn_):
        span = kind != 'one'
        a = p.get('analysis')
        got = []
        for given in members:
            m, r, why = _part(manager, a, given, p.get('piece') or '')
            if why:
                return None, why
            got.append((m, r, given))
            made.append(r.get('_analysis'))
        m, r, given = got[shown_[-1]]
        row = None if p.get('piece') else next((x for x in _rows(manager, 'OrnamentPartDimensions') if _g(x, 'analysis') == a), None)
        D, name = [], ''
        if row is not None:
            rule = _j(_g(row, 'dims_json'), [])
            try:
                D = DM.measured(m[0], rule, given, r)
                every = [DM.measured(x[0][0], rule, x[2], x[1]) for x in got]
            except ValueError as e:
                return None, 'not engraved, for the figure and the part do not agree: %s' % e
            call = {}
            for d in D:
                all_ = [x for q in every for x in q if x['sym'] == d['sym']]
                call[d['sym']] = _together(all_, kind)
                d['say'] = '%s\n%s' % (d['what'], call[d['sym']] + (' mm' if d['bare'] else '')) if span else d.get('draw') or d['text']
                words.append(dict(part=_g(row, 'display_name'), sym=d['sym'], what=d['what'], says=call[d['sym']] + (' mm' if d['bare'] else ''), least=min(x['value'] for x in all_), most=max(x['value'] for x in all_), main=d['main']))
            try:
                name = call.get('') or '' if _g(row, 'call_it') == '{}' else _g(row, 'call_it', '').format(**call)
            except (KeyError, IndexError):
                name = ''
        on = []
        for q in words[len(words) - len(D):]:
            q['on'] = on
        what = name or r.get('name') or ' '.join(x for x in (p.get('piece') or a.replace('mech-', '').replace('-', ' '), str(r.get('size') or '')) if x)
        names.append(what)
        shown = [d for d in D if dims != 'no' and d['kind'] in ('along', 'across') and (d['main'] or dims == 'all')]
        pictures = [(got[n], views[0], []) for n in shown_[:-1]]        # the others stand beside the one that carries the figures or letters
        for v in views:
            pictures.append((got[shown_[-1]], v, shown))
        left = list(shown)
        for (m_, r_, _x), v, D_ in pictures:
            auto, lay = V.best_view(m_[0], w - 2 * margin, h - 2 * margin)
            roll = _num(p.get('roll_deg')) if p.get('roll_deg') not in (None, '') else lay if not v and count == 1 else 0.0
            v = v or auto
            put = []
            if D_ and v in ('side', 'cut', 'above', 'below'):           # each figure once, on the first view that shows it straight on
                put = [d for d in left if d['kind'] == 'across' or v in ('side', 'cut')]
                left = [d for d in left if d not in put]
                on += [d['sym'] for d in put]
            spin = _num(p.get('spin_deg')) if _num(p.get('spin_deg')) is not None else _facing(m_[0], rule if row is not None else [], v) if put or v in ('side', 'cut') and D else 20.0
            items.append(dict(P=m_[0], T=m_[1], view=v, spin=spin, roll=roll or 0.0, dims=put))
            each.append(dict(part=what, view=v, roll_deg=roll or 0.0, dimensions=[d['say'] for d in put]))
            own.append(dict(source='own-part', title='%s, seen %s' % (what, {'side': 'from the side', 'cut': 'cut open'}.get(v, v)), by='Polari, our own part generator %s' % a, licence='own work',
                            proof='drawn on request from the generator\'s own solid; no picture by anyone else is in it', needs_credit=False, share_alike=False, credit=''))
    listed = []
    for q in words:
        q['shown'] = q['sym'] in q.pop('on')
    for q in words:                                                     # only what the drawing itself does not say already
        if q['shown'] or not (q['main'] or not q['sym'] or dims == 'all'):
            continue
        t = '%s: %s' % (q['what'], q['says']) if q['sym'] else q['says']
        if t not in listed:
            listed.append(t)
    try:
        g = V.collage(items, w, h, cell, line, margin, gap, str(same_scale).strip().lower() not in ('no', 'false', '0'), max(0.6, line / 2.0), cap, listed if str(legend).strip().lower() in ('yes', 'true', '1') else ())
    except ValueError as e:
        return None, str(e)
    if not g['ok'] and show in ('', 'one') and any(e[1] == 'range' for _p, _v, e in wanted):    # too small to be clear: one part, first the largest, then the smallest; the letters fit any
        return _engraved(manager, analysis, inputs, piece, view, spin_deg, roll_deg, width_mm, height_mm, cell_mm, line_mm, margin_mm, also, same_scale, gap_mm, dims, letter_mm, legend, 'first' if show else 'one')
    for e, q in zip(each, g['each']):
        e.update(scale=q['scale'], clear=q['ok'])
        e['dimensions'] = [t.replace('\n', ' ') for t in e['dimensions']]
    return dict(g, w=w, h=h, cell=cell, line=line, view=', '.join(e['view'] for e in each), roll=each[0]['roll_deg'], what=', '.join(dict.fromkeys(names)), origin=own, pictures=each, legend=listed,
                dimensions=words, generator=made[0] if len(made) == 1 else made), None


def _say(g):
    return dict(ok=True, part=g['what'], view=g['view'], roll_deg=g['roll'], width_mm=g['w'], height_mm=g['h'], cell_mm=g['cell'], line_mm=g['line'], drawn_at_scale=g['scale'], groove_lines_drawn=g['valleys'],
                crowded=g['crowded'], clear=g['ok'], pictures=g['pictures'], name=g['what'], legend=g['legend'], dimensions=g['dimensions'], origin=g['origin'], credit='', generator=g['generator'],
                advice='' if g['ok'] else 'the lines run together at this size: a larger place, thinner lines, or style=relief', kept=False)


@read_only
def part_grey(manager=None, analysis='', inputs='', piece='', view='', spin_deg='', roll_deg='', style='', width_mm='', height_mm='', cell_mm='', line_mm='', margin_mm='', also='', same_scale='', gap_mm='', dims='', letter_mm='', legend='', show='', **_):
    """analysis orn-part-grey"""
    if style not in ('', None, 'lines', 'relief'):
        return dict(ok=False, refusal='a part is drawn in lines or as relief, not %r' % style)
    g, why = _engraved(manager, analysis, inputs, piece, view, spin_deg, roll_deg, width_mm, height_mm, cell_mm, line_mm, margin_mm, also, same_scale, gap_mm, dims, letter_mm, legend, show)
    if why:
        return dict(ok=False, refusal=why)
    Z = g['R'] if style == 'relief' else g['Z']
    return dict(_say(g), rows=np.rint(Z[::-1] * 255).astype(int).tolist(), suits='relief' if style == 'relief' else 'solid', style=style or 'lines')


@read_only
def part_svg(manager=None, analysis='', inputs='', piece='', view='', spin_deg='', roll_deg='', width_mm='', height_mm='', cell_mm='', line_mm='', margin_mm='', also='', same_scale='', gap_mm='', dims='', letter_mm='', legend='', show='', **_):
    """analysis orn-part-svg"""
    from ornament.custom import part_view as V
    g, why = _engraved(manager, analysis, inputs, piece, view, spin_deg, roll_deg, width_mm, height_mm, cell_mm, line_mm, margin_mm, also, same_scale, gap_mm, dims, letter_mm, legend, show)
    if why:
        return dict(ok=False, refusal=why)
    from xml.sax.saxutils import escape
    d = ' '.join('M' + ' L'.join('%.2f %.2f' % (x, g['h'] - y) for x, y in c) + ' Z' for c in V.outlines(g['Z'], g['cell']))
    return dict(_say(g), svg='<svg xmlns="http://www.w3.org/2000/svg" width="%gmm" height="%gmm" viewBox="0 0 %g %g"><title>%s</title><path fill="#000" fill-rule="evenodd" d="%s"/></svg>\n' % (
        g['w'], g['h'], g['w'], g['h'], escape(g['origin'][0]['title']), d))
