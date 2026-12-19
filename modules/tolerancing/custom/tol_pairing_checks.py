"""
@module tolerancing.custom.tol_pairing_checks

arc gdt, gdt-9 (Dustin 2026-12-18: a part's math definition paired with its GD&T definition is what is stored; CAD
files are regenerated from the pair). Two read-only checks over mech's features:

  tol_dimension_limits(feature | variant | family)
      every LINEAR DIMENSION a feature's dims_json states (a slot's width, a grid cell's pitch, a counterbore's
      depth), with the limits the part's declared general tolerance gives it (a TolGeneralTolerance row: an ISO 2768
      class, or the capability of the process that makes it). gdt-feature-limits sizes threads, bores and shafts by
      their own standards; this covers the dimensions those leave out. Policy:
        - a dimension the size rules own (a thread's d and pitch, a bore's d) is named 'owned' and not re-toleranced;
        - a key that is not a length (a face normal, a reference to the mating screw) is skipped, said once;
        - a numeric key this module has not classified is 'unknown' - never treated as a length by guess;
        - no declared general tolerance: 'unknown'. A declaration is never inferred.
  tol_definition_pairing(variant | family)
      per part variant, whether its definition is paired: sized features (gdt-feature-limits), dimensions (above),
      datums and feature control frames (their own check). 'paired' only when nothing is unknown or failing;
      otherwise 'partial' or 'unpaired', with each gap named. Position and other geometric zones are never
      derived from a general tolerance (ISO 2768-2 gives no position value): a frame without a zone stays unknown.
"""
from polariNoCode.analysis_calls import read_only

from tolerancing.custom import gdt_rules as R
from tolerancing.custom.tol_tables import bound as _bound
from tolerancing.custom import iso2768
from tolerancing.custom import tol_feature_rules as FR
from tolerancing.custom.tol_checks import _g, _rows, capability_tolerance, tol_frame_check
from tolerancing.custom import iso4759
from tolerancing.custom import is2015
from tolerancing.custom import is6477
from tolerancing.custom import iso492
from tolerancing.custom.tol_feature_checks import _families, _features, resolve
from tolerancing.objects.tol._shared import loads

#: dims_json keys that are lengths in mm drawn on the part (mech's catalogue vocabulary as seeded 2026-12-18)
LENGTH_KEYS = frozenset((
    'd', 'd1', 'd2', 'h', 'depth', 'length', 'thickness', 'slot_w', 'width_bottom', 'opening', 'inner_width', 'wall',
    'slot_top', 'W', 'H', 'grid', 'base_top', 'profile_h', 'size_x', 'size_y', 'size_z', 'slot_travel_mm', 'pilot_d',
    'pitch',
    # screws, rods and plates: overall length, thread length, head height and diameter, washer-face diameter, flats
    'L', 'thread_length', 'k', 'dk', 'dw', 'height', 'width', 'od', 'D', 'flat_depth', 'flat_length', 'travel',
    's',   # width across flats of a hexagon head (its product standard prints the limits)
    # gdt-12, checked in mech: 'side' = the side of a square face (motor frames and plates); 'counterbore' = the
    # depth of a counterbore under a screw head (catalog_import, motor plates)
    'side', 'counterbore'))
#: length keys where 0 means the feature has none of it: no dimension is drawn, so none is reported
ZERO_MEANS_ABSENT = frozenset(('counterbore',))
#: numeric keys that are not a drawn length of this part: directions, a reference to the mate, a derived number
NOT_A_LENGTH = frozenset(('normal_x', 'normal_y', 'normal_z', 'nominal_screw_d', 'engagement_available_mm', 'tap',
                          'starts', 'teeth', 'count', 'keyed_to'))
#: numeric keys seen in mech's seed whose meaning has not been checked: they stay 'unknown'. The self-test compares
#: this set with the seed, so a key mech adds (or one classified here) shows up as drift instead of going unseen.
UNCLASSIFIED_SEEN = frozenset(('slot_a', 'e', 'f', 'C', 'B', 'lead'))
#: dimensions the size rules of gdt-feature-limits own, per feature kind
OWNED = {'thread': frozenset(('d', 'pitch', 'pilot_d')), 'bore': frozenset(('d', 'd1')), 'shaft': frozenset(('d',))}
#: the screw dimensions a product grade tolerances here (tolerancing.custom.iso4759)
GRADE_KEYS = frozenset(('dk', 'k', 'L'))
#: radial bearing families whose ring width is toleranced by IS 5692 (= ISO 492)
BEARING_FAMILIES = frozenset(('bearing-ball',))
LIMIT = 500


def _general(manager, row, nominal):
    """(+/- mm or None, basis or reason) of one declared general tolerance at one size"""
    if _g(row, 'capability_ref'):
        t, where = capability_tolerance(manager, _g(row, 'capability_ref'))
        if t is None:
            return None, where
        return t, '%s holds +/- %g mm (%s)' % (_g(row, 'capability_ref'), t, where)
    p = iso2768.parse(_g(row, 'iso2768'))
    if p is None or not p[0]:
        return None, '%r has no ISO 2768-1 linear class' % _g(row, 'iso2768')
    r = iso2768.linear(nominal, p[0])
    if not r['ok']:
        return None, r['why']
    return r['plus_minus_mm'], 'ISO 2768-%s: %s' % (p[0], r['basis'])


def _same_diameter(f, key, v, siblings):
    """the shaft or thread of the same part whose diameter an end face's d repeats, or None"""
    if _g(f, 'kind') != 'face' or key != 'd':
        return None
    for s in siblings or ():
        if _g(s, 'kind') in ('shaft', 'thread') and _g(s, 'variant_ref') == _g(f, 'variant_ref'):
            sd = loads(_g(s, 'dims_json'), {})
            if isinstance(sd, dict) and sd.get('d') == v:
                return _g(s, 'name')
    return None


def dimensions(manager, f, fams, siblings=None):
    """every numeric dims_json entry of one feature -> rows {feature, key, nominal_mm, verdict, ...}. `siblings`:
    the features of the same part, so a dimension one of them already owns is not asked for twice."""
    name, kind = _g(f, 'name'), _g(f, 'kind')
    dims = loads(_g(f, 'dims_json'), {})
    if not isinstance(dims, dict):
        return []
    variant, family = fams.get(_g(f, 'variant_ref'), (None, None))
    row = FR.general_row(manager, variant, family)
    out = []
    for key in sorted(dims):
        v = dims[key]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or key in NOT_A_LENGTH:
            continue
        if key in ZERO_MEANS_ABSENT and v == 0:
            continue
        base = dict(feature=name, kind=kind, key=key, nominal_mm=float(v), units='mm')
        same = _same_diameter(f, key, v, siblings)
        if same:
            out.append(dict(base, verdict='owned', source='size rules', same_as=same,
                            why='the end face repeats the diameter of %s, which gdt-feature-limits sets' % same))
            continue
        if key in OWNED.get(kind, ()):
            out.append(dict(base, verdict='owned', source='size rules',
                            why='the %s\'s %s is set by gdt-feature-limits (its own standard or row)' % (kind, key)))
        elif iso4759.printed(_g(family, 'name')) and (
                key == 'thread_length' or key in iso4759.printed(_g(family, 'name'))['keys']):
            # a screw whose product standard prints the limit itself, per thread size
            vd = loads(_g(variant, 'dims_json'), {}) if variant is not None else {}
            vd = vd if isinstance(vd, dict) else {}
            if key == 'thread_length':
                lim = iso4759.printed_thread_length(_g(family, 'name'), _g(variant, 'size_key'), dims.get('L'),
                                                    vd, float(v)) if dims.get('L') else dict(
                    ok=False, why='the screw length L is not on this feature')
            else:
                lim = iso4759.printed_limits(_g(family, 'name'), key, float(v), vd)
            if not lim['ok']:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
            else:
                out.append(dict(base, verdict='passes' if lim['inside'] else 'outside', source='product standard',
                                tolerance_class=lim['tolerance_class'], min_mm=lim['min_mm'], max_mm=lim['max_mm'],
                                why=lim['basis'] + ('' if lim['inside'] else '; the drawn %g mm lies outside these '
                                                    'limits: the row disagrees with the standard' % v)))
        elif key == 'thread_length' and iso4759.subject_table(_g(family, 'name'), ':thread-length'):
            # a cap screw's threaded length: its product standard's own l_s / l_g (or 3 P) rule
            lim = iso4759.cap_thread_length(_g(family, 'name'), _g(variant, 'size_key') or _g(f, 'key'),
                                            dims.get('L'), float(v)) if dims.get('L') else dict(
                ok=False, why='the screw length L is not on this feature')
            if not lim['ok']:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
            else:
                out.append(dict(base, verdict='passes' if lim['inside'] else 'outside', source='product standard',
                                tolerance_class=lim['tolerance_class'], min_mm=lim['min_mm'], max_mm=lim['max_mm'],
                                why=lim['basis'] + ('' if lim['inside'] else '; the drawn %g mm lies outside these '
                                                    'limits: the row disagrees with the standard' % v)))
        elif _g(family, 'name') in BEARING_FAMILIES and key in ('depth', 'length') and kind in ('bore', 'shaft'):
            # a radial bearing's ring width: IS 5692 (= ISO 492) single-width deviation, chosen by the bore
            vd = loads(_g(variant, 'dims_json'), {}) if variant is not None else {}
            vd = vd if isinstance(vd, dict) else {}
            lim = iso492.ring_width(float(v), vd.get('id')) if vd.get('w') == v else dict(
                ok=False, why='%s is not the ring width of this bearing row' % key)
            if lim['ok']:
                out.append(dict(base, verdict='passes', source='product standard', min_mm=lim['min_mm'],
                                tolerance_class=lim['tolerance_class'], max_mm=lim['max_mm'], why=lim['basis']))
            else:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
        elif iso4759.graded(_g(family, 'name')) and (
                key in GRADE_KEYS or key in iso4759.graded(_g(family, 'name')).get('same_as', {})):
            # a screw whose product standard assigns a product grade: its own standard's tolerance, not a general one
            same = iso4759.graded(_g(family, 'name')).get('same_as', {}).get(key)
            if same and dims.get(same) != v:
                out.append(dict(base, verdict='unknown', source='', why='%s is expected to equal %s on this part and '
                                'does not (%s against %s)' % (key, same, v, dims.get(same))))
                continue
            lim = iso4759.limits(_g(family, 'name'), same or key, float(v), _g(variant, 'size_key') or _g(f, 'key'))
            if lim['ok']:
                why = lim['basis'] + ('; the thread runs the whole length of this part, so %s is the same '
                                      'dimension as %s' % (key, same) if same else '')
                out.append(dict(base, verdict='passes', source='product grade', tolerance_class=lim['tolerance_class'],
                                min_mm=lim['min_mm'], max_mm=lim['max_mm'], why=why))
            else:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
        elif key in is2015.family_keys(_g(family, 'name')):
            # a machine-tool T-nut: an estimate from an open national standard for the same kind of part
            lim = is2015.limit(_g(family, 'name'), key, float(v), dims.get('slot_a'))
            if lim['ok']:
                out.append(dict(base, verdict='estimate', source='estimate', min_mm=lim['min_mm'],
                                tolerance_class=lim['tolerance_class'], max_mm=lim['max_mm'],
                                why=lim['basis'], based_on=lim['based_on']))
            else:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
        elif _g(family, 'name') in is6477.FAMILIES and key in ('W', 'H', 'wall'):
            # an extruded aluminium hollow section: an estimate from an open national standard, never a pass
            vd = loads(_g(variant, 'dims_json'), {}) if variant is not None else {}
            vd = vd if isinstance(vd, dict) else {}
            if key == 'wall':
                lim = is6477.wall_thickness(float(v), vd.get('W'), vd.get('H'))
            else:
                lim = is6477.overall(float(v), vd.get(is6477.FAMILIES[_g(family, 'name')]), vd.get('W'), vd.get('H'))
            if lim['ok']:
                out.append(dict(base, verdict='estimate', source='estimate', min_mm=lim['min_mm'],
                                tolerance_class='+/- %g' % lim['plus_minus_mm'], max_mm=lim['max_mm'],
                                why=lim['basis'], based_on=lim['based_on']))
            else:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
        elif key == 'dw' and iso4759.subject_table(_g(family, 'name'), ':dw-min'):
            lim = iso4759.nut_bearing_face(_g(family, 'name'), _g(variant, 'size_key'), float(v))
            if lim['ok']:
                under = lim['held_over_min_mm'] is not None and lim['held_over_min_mm'] < 0
                out.append(dict(base, verdict='outside' if under else 'passes', source='product standard',
                                tolerance_class='min', min_mm=lim['min_mm'], max_mm=None,
                                held_over_min_mm=lim['held_over_min_mm'],
                                why=lim['basis'] + ('; the drawn %g mm is below this minimum: the row disagrees '
                                                    'with the standard' % v if under else '')))
            else:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
        elif key in ('d2', 'h') and iso4759.graded(_g(family, 'name'), 'washer'):
            vd = loads(_g(variant, 'dims_json'), {}) if variant is not None else {}
            lim = iso4759.washer_limits(_g(family, 'name'), key, float(v),
                                        vd.get('h') if isinstance(vd, dict) else None)
            if lim['ok']:
                out.append(dict(base, verdict='passes', source='product grade', tolerance_class=lim['tolerance_class'],
                                min_mm=lim['min_mm'], max_mm=lim['max_mm'], why=lim['basis']))
            else:
                out.append(dict(base, verdict='unknown', source='', why=lim['why']))
        elif key not in LENGTH_KEYS:
            out.append(dict(base, verdict='unknown', source='',
                            why='dims key %r is not classified as a length: not toleranced by guess' % key))
        elif v <= 0:
            out.append(dict(base, verdict='unknown', source='', why='no positive drawn size'))
        elif row is None:
            out.append(dict(base, verdict='unknown', source='',
                            why='no general tolerance is declared for this part (no TolGeneralTolerance row)'))
        else:
            t, basis = _general(manager, row, float(v))
            if t is None:
                out.append(dict(base, verdict='unknown', source='', general=_g(row, 'name'),
                                why='general tolerance %s: %s' % (_g(row, 'name'), basis)))
            else:
                out.append(dict(base, verdict='passes', source='general', general=_g(row, 'name'), plus_minus_mm=t,
                                min_mm=round(v - t, 6), max_mm=round(v + t, 6),
                                why='%s, declared by %s' % (basis, _g(row, 'name'))))
    return out


def _pick(manager, feature, variant, family):
    rows, where = _features(manager)
    fams = _families(manager)
    def fam(f):
        return _g(fams.get(_g(f, 'variant_ref'), (None, None))[1], 'name') if fams.get(_g(f, 'variant_ref'),
                                                                                    (None, None))[1] is not None else ''
    pick = [f for f in rows if (not feature or _g(f, 'name') == feature)
            and (not variant or _g(f, 'variant_ref') == variant) and (not family or fam(f) == family)]
    return pick, fams, where


@read_only
@_bound
def tol_dimension_limits(manager=None, feature='', variant='', family='', limit=None):
    pick, fams, where = _pick(manager, feature, variant, family)
    if not pick:
        return dict(ok=False, verdict='unknown' if not (feature or variant or family) else 'refused',
                    why='no MechFeature matches (%s)' % where)
    by_variant = {}
    for f in _features(manager)[0]:
        by_variant.setdefault(_g(f, 'variant_ref'), []).append(f)
    out = [d for f in pick for d in dimensions(manager, f, fams, by_variant.get(_g(f, 'variant_ref')))]
    counts = {}
    for r in out:
        counts[r['verdict']] = counts.get(r['verdict'], 0) + 1
    n = int(R.num(limit) or LIMIT)
    est = {}
    for r in out:
        if r['verdict'] == 'estimate':
            b = r.get('based_on') or {}
            e = est.setdefault((b.get('document'), b.get('where')), dict(based_on=b, dimensions=0))
            e['dimensions'] += 1
    return dict(ok=True, rows_from=where, features=len(pick), dimensions=len(out), counts=counts,
                estimates_based_on=list(est.values()),
                shown=min(n, len(out)), results=out[:n],
                basis='declared general tolerances only: IS 2102-1:1993 (= ISO 2768-1) linear classes, or the '
                      'measured / cited capability of the process that makes the part')


def _pair_one(manager, vname, feats, fams):
    names = {_g(f, 'name') for f in feats}
    sized = [resolve(manager, f, fams) for f in feats if _g(f, 'kind') in ('thread', 'bore', 'shaft')]
    dims = [d for f in feats for d in dimensions(manager, f, fams, feats)]
    datums = [r for r in _rows(manager, 'TolDatum') if _g(r, 'part_ref') == vname or _g(r, 'feature_ref') in names]
    frames = [tol_frame_check(manager, _g(r, 'name')) for r in _rows(manager, 'TolFeatureControl')
              if _g(r, 'feature_ref') in names]
    gaps = []
    s_open = [x for x in sized if x['verdict'] not in ('passes',)]
    d_open = [x for x in dims if x['verdict'] not in ('passes', 'owned')]   # an estimate does not pair a part
    f_open = [x for x in frames if x.get('verdict') != 'passes']
    for x in s_open:
        gaps.append('%s: %s (%s)' % (x['feature'], x['verdict'], x['why'][:120]))
    for why in sorted({x['why'] for x in d_open}):
        gaps.append('%d dimension(s): %s' % (sum(1 for x in d_open if x['why'] == why), why))
    for x in f_open:
        gaps.append('frame %s: %s (%s)' % (x.get('frame'), x.get('verdict'), '; '.join(x.get('problems', []))[:120]))
    if not frames:
        gaps.append('no feature control frame: location and orientation of its features are not controlled')
    done = sum(1 for x in sized if x['verdict'] == 'passes') + sum(1 for x in dims if x['verdict'] == 'passes')
    status = 'paired' if not gaps else ('unpaired' if done == 0 and not frames and not datums else 'partial')
    return dict(variant=vname, status=status, features=len(feats),
                sized=dict(total=len(sized), limits=len(sized) - len(s_open)),
                dimensions=dict(total=sum(1 for x in dims if x['verdict'] != 'owned'),
                                limits=sum(1 for x in dims if x['verdict'] == 'passes')),
                datums=[_g(r, 'letter') for r in datums], frames=dict(total=len(frames),
                                                                      passing=len(frames) - len(f_open)),
                gaps=gaps)


@read_only
@_bound
def tol_definition_pairing(manager=None, variant='', family=''):
    pick, fams, where = _pick(manager, '', variant, family)
    if not pick:
        return dict(ok=False, verdict='refused' if (variant or family) else 'unknown',
                    why='no MechFeature matches (%s)' % where)
    by = {}
    for f in pick:
        by.setdefault(_g(f, 'variant_ref'), []).append(f)
    parts = [_pair_one(manager, v, fs, fams) for v, fs in sorted(by.items())]
    counts = {}
    for p in parts:
        counts[p['status']] = counts.get(p['status'], 0) + 1
    return dict(ok=True, rows_from=where, variants=len(parts), counts=counts, parts=parts,
                note='paired = every sized feature and drawn dimension has limits and every frame checks; a part '
                     'with no frame is at most partial. This says the definition is complete, not that a made part '
                     'meets it.')
