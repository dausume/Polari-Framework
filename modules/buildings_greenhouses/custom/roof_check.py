"""
@module buildings_greenhouses.custom.roof_check

bld-4b: a greenhouse's roof rafters against the rafter span tables held in buildings (BuildingCodeValue rows).

Pure: it reads rows handed to it and answers a dict. Every input stands beside where it comes from, and what is not
stated is listed as missing instead of being assumed. A spacing the table does not list is "not covered": neither a
pass nor a failure.

@consumers buildings_greenhouses_seed (analysis bld-greenhouse-roof-rafters and its solution), buildings_greenhouses_selftest
"""
import json
import re

from buildings.custom import codes as C
from polariNoCode.analysis_calls import read_only

IN, FT = 25.4, 304.8
#: the trade name on OSE's sheet -> the code table's species group. Our reading: "SYP" is Southern yellow pine.
SPECIES_READ = {'SYP': 'Southern pine'}


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def rafter_parts(module):
    """The lumber of a roof module that names a species and grade: [{item, size, length_mm, species_group, grade}]."""
    out = []
    for p in json.loads(_g(module, 'parts_json') or '[]'):
        m = re.match(r'(\d+)"x(\d+)"x(\d+)\' lumber, (\w+) (#\d|SS)$', p['item'])
        if m and m.group(4) in SPECIES_READ:
            out.append(dict(item=p['item'], per_module=p['per_module'], size='%sx%s' % (m.group(1), m.group(2)),
                            length_mm=round(int(m.group(3)) * FT, 1), species_printed=m.group(4),
                            species_group=SPECIES_READ[m.group(4)], grade=m.group(5)))
    return out


def roof_rafters(code_rows, model, roof_module):
    """One greenhouse's longest roof lumber against both rafter tables, at its stated frame spacing."""
    name = _g(model, 'building_ref')
    missing = ['the ground snow load of the site (it decides which rafter table applies; the code leaves it to the '
               'jurisdiction, and none is held)', 'the roof dead load (both 10 and 20 psf are shown)',
               'whether a ceiling or finish hangs from the rafters (both tables are shown)',
               'the design span (a bought length is the longest the piece can span, not its span)']
    if not _g(model, 'frame_spacing_stated'):
        return dict(building=name, verdict='unknown', checks=[], missing=['the frame spacing'] + missing)
    parts = rafter_parts(roof_module) if roof_module is not None else []
    if not parts:
        return dict(building=name, verdict='unknown', checks=[], spacing_mm=_g(model, 'frame_spacing_mm'),
                    missing=['the rafter size, species and grade (no roof sheet names them for this build)'] + missing)
    rafter = max(parts, key=lambda p: (p['length_mm'], p['size']))
    spacing = _g(model, 'frame_spacing_mm')
    checks = []
    for use in C.RAFTER_USES:
        for dl in (10, 20):
            j = C.judge_span(code_rows, rafter['size'], rafter['length_mm'], True, use=use, spacing_mm=spacing,
                             where=dict(species_group=rafter['species_group'], grade=rafter['grade'], dead_load_psf=dl))
            checks.append(dict(use=use, dead_load_psf=dl, verdict=j['verdict'], reason=j['reason'], clause=j.get('clause'),
                               allowed_mm=(j.get('longest_allowed') or {}).get('span_mm'),
                               allowed_printed=(j.get('longest_allowed') or {}).get('as_printed'),
                               widest_listed_mm=j.get('widest_listed_mm')))
    snow_checks = []                       # the same rafter under each ground snow load the code tabulates
    for snow in sorted(C.RAFTER_SNOW_USES):
        for use in C.RAFTER_SNOW_USES[snow]:
            for dl in (10, 20):
                j = C.judge_span(code_rows, rafter['size'], rafter['length_mm'], True, use=use, spacing_mm=spacing,
                                 where=dict(species_group=rafter['species_group'], grade=rafter['grade'], dead_load_psf=dl))
                snow_checks.append(dict(ground_snow_load_psf=snow, use=use, dead_load_psf=dl, verdict=j['verdict'],
                                        reason=j['reason'], clause=j.get('clause'),
                                        allowed_mm=(j.get('longest_allowed') or {}).get('span_mm'),
                                        allowed_printed=(j.get('longest_allowed') or {}).get('as_printed'),
                                        widest_listed_mm=j.get('widest_listed_mm')))
    verdicts = {c['verdict'] for c in checks + snow_checks}
    verdict = verdicts.pop() if len(verdicts) == 1 else 'unknown'
    return dict(building=name, verdict=verdict, spacing_mm=spacing, spacing_quote=_g(model, 'frame_spacing_quote'),
                rafter=rafter, rafter_basis='the longest lumber on the roof module sheet that names a species and grade; '
                                            'its bought length is an upper bound on the span',
                species_basis='the sheet prints "%s", read as %s' % (rafter['species_printed'], rafter['species_group']),
                checks=checks, snow_checks=snow_checks, missing=missing,
                note='"not-covered" means the prescriptive table does not list this spacing; the member then needs an '
                     'engineered design, which is neither a pass nor a failure here. A row says what this edition '
                     'prints, not which edition is in force at the site.')


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


@read_only
def greenhouse_roof(manager=None, building=''):
    """The roof-rafter check of one greenhouse (a Building name), or of every greenhouse held when none is named.
    Reads only what is held: the GreenhouseModel, its roof GreenhouseModule (if any) and the BuildingCodeValue rows."""
    models = _rows(manager, 'GreenhouseModel')
    if building:
        models = [m for m in models if _g(m, 'building_ref') == building]
        if not models:
            return dict(ok=False, building=building, verdict='unknown', error='no GreenhouseModel for building %r' % building)
    codes = _rows(manager, 'BuildingCodeValue')
    if not codes:
        return dict(ok=False, building=building, verdict='unknown', error='no BuildingCodeValue rows are held')
    roofs = {_g(x, 'building_ref'): x for x in _rows(manager, 'GreenhouseModule') if (_g(x, 'name') or '').endswith(':roof')}
    out = [roof_rafters(codes, m, roofs.get(_g(m, 'building_ref'))) for m in sorted(models, key=lambda m: _g(m, 'building_ref'))]
    return dict(out[0], ok=True) if building else dict(ok=True, greenhouses=out)
