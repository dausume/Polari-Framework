"""
@module tolerancing.tolerancing_gdt10_seed

arc gdt, gdt-10: position zones worked out from the fit. Rows for the printed NEMA motor plates: each plate takes
datum A on its motor face and datum B on its pilot bore axis, and every motor hole gets a position frame whose zone
is the plate's share of the fixed-joint budget (smallest hole - largest screw, the motor's thread taking the rest).

The zones are computed here from the same derivation the gdt-position-from-fit analysis runs, so a row can never
disagree with it; the self-test checks that and simulates each joint. A plate whose hole has no limits (no drawn
diameter) gets datums and no frame. Nothing is generated when mech is not present.
The zone is stated regardless of feature size (no MMC modifier): the frame holds at every size in the limits.
"""
PROV10 = 'gdt-10'
FAMILY = 'motor-plate-nema'


def plate_position_rows():
    """(datum rows, frame rows) for every motor-plate-nema variant in mech's catalogue seed"""
    try:
        from mech.mech_catalog_seed import SEED_FEATURES
    except ImportError:
        return [], []
    from tolerancing.custom.tol_position_checks import HOLE_SHARE, derive
    by = {}
    for f in SEED_FEATURES:
        if f['variant_ref'].startswith(FAMILY + '-'):
            by.setdefault(f['variant_ref'], []).append(f)
    datums, frames = [], []
    p = dict(is_prior=True, provenance_id=PROV10)
    for v, feats in sorted(by.items()):
        names = {f['name'] for f in feats}
        if v + ':motor-face' not in names or v + ':pilot-bore' not in names:
            continue
        datums += [
            dict(name='%s:datum-A' % v, display_name='A - the face the motor seats on', letter='A', part_ref=v,
                 feature_ref='%s:motor-face' % v, datum_kind='plane', notes='gdt-10 motor plate datum pattern', **p),
            dict(name='%s:datum-B' % v, display_name='B - the axis of the pilot bore', letter='B', part_ref=v,
                 feature_ref='%s:pilot-bore' % v, datum_kind='axis', notes='gdt-10 motor plate datum pattern', **p)]
        for f in sorted(feats, key=lambda x: x['name']):
            if ':motor-hole:' not in f['name']:
                continue
            d = derive(None, f['name'], '', 'fixed')
            if not d.get('ok') or d['verdict'] != 'passes':
                continue
            z = d['zones_mm'][f['name']]
            frames.append(dict(
                name='%s:position' % f['name'],
                display_name='%s: position %g dia to A, B (from the fit)' % (f['name'].split(':', 1)[1], z),
                feature_ref=f['name'], characteristic='position', zone_mm='%g' % z, zone_shape='diameter',
                material_modifier='', datum_refs_json='["%s:datum-A", "%s:datum-B"]' % (v, v), size_ref='',
                source_ref='gdt-position-from-fit: fixed joint, budget %g mm, hole share %g' % (d['budget_mm'],
                                                                                              HOLE_SHARE),
                notes='derived, not chosen: smallest hole %g mm - largest %s screw %g mm, shared with the motor\'s '
                      'thread (the split is a knob: the motor maker\'s hole position tolerance is not held). %s'
                      % (d['hole']['min_mm'], d['hole']['key'], d['hole']['bolt_max_mm'], d['process']['why']), **p))
    return datums, frames
