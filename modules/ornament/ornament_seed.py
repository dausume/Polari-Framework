"""
@module ornament.ornament_seed

Seed rows of the ornament catalogue (arc orn, Dustin 2026-12-30): the licences that are open to us, the themes, and, from ornament_sources_seed, the
proven sources and the patterns drawn after them. Engravings of our own parts need no rows: they are drawn on request.
"""
import json

from ornament.ornament_sources_seed import SEED_PATTERNS, SEED_SOURCES, THEME_FACES

PROV = 'orn-1'


def _lic(name, display, credit, alike, url, notes=''):
    return dict(name=name, display_name=display, needs_credit=credit, share_alike=alike, url=url, is_prior=False, provenance_id=PROV, notes=notes)


SEED_LICENCES = [
    _lic('cc0', 'CC0 1.0', 'no', 'no', 'https://creativecommons.org/publicdomain/zero/1.0/'),
    _lic('pdm', 'Public Domain Mark 1.0', 'no', 'no', 'https://creativecommons.org/publicdomain/mark/1.0/', 'Said by the holder of a work whose copyright has run out.'),
    _lic('public-domain', 'Public domain', 'no', 'no', 'https://en.wikipedia.org/wiki/Public_domain', 'By age, or as a work of the US government; the source says which.'),
    _lic('cc-by', 'Creative Commons Attribution', 'yes', 'no', 'https://creativecommons.org/licenses/by/4.0/', 'The source quotes its version.'),
    _lic('cc-by-sa', 'Creative Commons Attribution-ShareAlike', 'yes', 'yes', 'https://creativecommons.org/licenses/by-sa/4.0/', 'The source quotes its version.')]

_T = [('egypt', 'Ancient Egypt'), ('greece-rome', 'Greece and Rome'), ('mesopotamia-persia', 'Mesopotamia and Persia'), ('islamic', 'Islamic'), ('china-japan', 'China and Japan'),
      ('india', 'India'), ('bengal', 'Bengal'), ('celtic', 'Celtic'), ('norse', 'Norse'), ('americas', 'The Americas'), ('africa', 'Africa'), ('christian', 'Christian'),
      ('renaissance', 'Renaissance'), ('art-nouveau', 'Art Nouveau, Arts and Crafts'), ('antiques', 'Antiques'), ('nature', 'Nature'), ('steampunk', 'Steampunk'), ('fantasy', 'Fantasy'),
      ('space', 'Space and star charts'), ('games', 'Games and puzzles')]
SEED_THEMES = [dict(name=n, display_name=d, what='', order=i, faces_json=json.dumps(THEME_FACES.get(n, {})), is_prior=False, provenance_id=PROV, notes='') for i, (n, d) in enumerate(_T, 1)]
SEED_THEMES.append(dict(name='workshop', display_name='Workshop: the parts themselves', what='What is in the drawer, engraved on its front: any part one of our generators can draw, looked at from any side or '
                        'cut open (orn-part-grey, orn-part-svg). Drawn on request; no library of pictures.', order=21, faces_json='{}', is_prior=False, provenance_id=PROV, notes=''))

SEEDS = {'OrnamentLicence': SEED_LICENCES, 'OrnamentSource': SEED_SOURCES, 'OrnamentTheme': SEED_THEMES, 'OrnamentPattern': SEED_PATTERNS}

_SIZE = {'width_mm': 'of the place', 'height_mm': 'of the place'}
_PART = {'analysis': 'the generator that draws the part, e.g. mech-printed-screw, mech-printed-nut, mech-screw-render, mech-bit-render, jgn-fasten-station', 'inputs': 'JSON: its inputs, e.g. {"d_mm": 6, '
         '"length_mm": 18}', 'piece': 'for a generator that answers with several pieces: which, e.g. dock', 'view': 'blank = chosen by the part\'s shape | side | above | below | slant | slant-below | cut (half taken away: shows an inside thread); or several, side by side: side, above, cut',
         'spin_deg': 'turned about its own axis (20)', 'roll_deg': 'laid over in the picture: 90 = on its side (blank with no view = chosen)', **_SIZE, 'cell_mm': 'fineness (blank = an eighth of the line, at most 0.1)', 'line_mm': 'width of line (0.8)',
         'margin_mm': 'kept free round it (1.5)', 'also': 'JSON list of more parts beside it: [{"analysis", "inputs", "piece", "view"}]', 'same_scale': 'yes (default): all at one scale | no: each as large as it goes',
         'gap_mm': 'between pictures (three lines)'}
_A = [
    ('orn-catalogue', 'catalogue', {'theme': 'OrnamentTheme (blank = all)'}, 'The ornaments by theme, each with its proven origin, licence and what to mind; and those that may not be used, with why.'),
    ('orn-design-grey', 'grey', {'pattern': 'OrnamentPattern', **_SIZE, 'cell_mm': 'fineness (0.2)', 'line_mm': 'width of line (blank = the pattern\'s)', 'repeat_mm': 'size of one repeat (blank = the pattern\'s)'},
     'One ornament as rows of grey, 0 to 255, top row first, for a raised or sunk relief (surface_relief), with its origin and the credit it needs.'),
    ('orn-design-svg', 'svg', {'pattern': 'OrnamentPattern', **_SIZE, 'line_mm': 'width of line', 'repeat_mm': 'size of one repeat'}, 'The same as SVG, for laser and CNC engraving.'),
    ('orn-theme-shelf', 'theme_shelf', {'theme': 'OrnamentTheme', 'faces': 'JSON: {"top": [width_mm, height_mm], "side": ..., "back": ..., "drawer": ..., "plate": ...}', 'nozzle_mm': '0.4'},
     'A theme laid over the faces of a shelf: which ornament goes where, how wide its lines are, and the credits.'),
    ('orn-part-grey', 'part_grey', dict(_PART, style='lines (default) | relief: the part pressed flat'), 'An engraving of a real part, made on request from its generator\'s own solid: rows of grey for a relief.'),
    ('orn-part-svg', 'part_svg', _PART, 'The same engraving of a real part as SVG.')]


def _solution(name, params, desc):
    from polariNoCode import graph_builder as gb
    sol = name.replace('orn-', 'orn-run-', 1)
    graph = gb.solution(sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                        gb.node('Call', 'AnalysisCall', {'analysis': name, 'params': {p: gb.var_src(p) for p in params}, 'resultVariable': 'result'}, outs=[['Return']]), gb.ret('Return', 'result'))
    return dict(name=sol, function_name=sol.replace('-', '_'), target_runtime='python_backend', definition=json.dumps(graph), category='', _converge=('definition', 'contract_json'),
                contract_json=json.dumps({'description': desc, 'inputs': [{'name': p, 'required': False, 'description': d} for p, d in params.items()],
                                          'returns': [{'name': 'result', 'description': 'the analysis dict'}], 'executionRights': 'invoker'}))


SEED_ANALYSES = [dict(name=n, domain='ornament', callable_ref='ornament.custom.designs:' + f, description=d, params_json=json.dumps(p), enabled=True, is_prior=False, provenance_id=PROV, notes='arc orn',
                      _converge=('callable_ref', 'description', 'params_json')) for n, f, p, d in _A]
SEED_SOLUTIONS = [_solution(n, p, d) for n, f, p, d in _A]


def _pairs():
    import ornament.ornament_basis as b
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    own = [(k, getattr(b, k), [dict(r, _converge=tuple(x for x in r if x not in ('name', 'provenance_id', 'is_prior'))) for r in v]) for k, v in SEEDS.items()]
    return own + [('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES), ('SolutionDefinition', SolutionDefinition, SEED_SOLUTIONS)]


ORNAMENT_SEED_PAIRS = _pairs()
