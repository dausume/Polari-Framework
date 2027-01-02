"""
@module maker_kits.custom.part_weight

WHAT A PART WEIGHS, FROM WHAT IT IS MADE OF. Dustin 2027-01-01: "so long as we assign exact materials to the parts, which we definitely need to, we should be able to derive the
weight. The only thing we cannot do that for is closed source black box parts like proprietary motors".

A part of a parts list carries:
  material       name of a core material (MaterialsScienceMaterial); its density is read there and nowhere else
  materials      instead, for a part of several: [{material, volume_mm3}]
  volume_mm3     of the solid
  volume_says    for a plate or block whose drawing is not to be had: how its volume was ESTIMATED; the material still stands
  print          for a printed part {walls, top_bottom, infill_pct, layer_mm, laid_mm3, by}: laid_mm3 is the plastic the slicer lays down at those settings, without supports;
                 a printed part without it is taken solid and says so
  material_from  maker (its papers name it) | ours (our own design or our choice) | typical (what such a part is usually made of, not stated by anyone)
  weight_from    material | maker (figure in the maker's papers) | like (figure of another maker's part of the same size) | rows (our own unit, summed by another module) | estimate
                 (nobody states it: to be weighed or looked up)
  weight_says    where a figure that is not worked out comes from

Only bought units nobody opens may carry a figure. SI inside: density in kg/m3, volume in mm3, so grams = kg/m3 x mm3 x 1e-6.
"""
import json

FROM_MATERIAL = 'material'
FIGURES = ('maker', 'like', 'rows', 'estimate')
SAYS = {'maker': 'figure of its maker', 'like': 'figure of a part of the same size by another maker', 'rows': 'summed in our own rows', 'estimate': 'ESTIMATE, to be weighed or looked up'}
WHO = {'maker': 'material stated by the maker', 'ours': 'material chosen by us', 'typical': 'material usual for such a part, not stated'}


def _value(row):
    """one density out of a value row: the value, or the middle of its range"""
    return (row['low'] + row['high']) / 2 if row.get('kind') == 'range' else row.get('value')


def densities(rows):
    """{material: kg/m3} from MaterialPropertyValue rows (dicts or objects); the first row of a material without a condition wins"""
    out = {}
    for r in rows:
        r = r if isinstance(r, dict) else {k: getattr(r, k, None) for k in ('material_name', 'property', 'kind', 'value', 'low', 'high')}
        if r.get('property') == 'density' and _value(r):
            out.setdefault(r['material_name'], float(_value(r)))
    return out


def seeded_densities():
    """the same out of the material seeds, for a list made before anything runs"""
    from mech.custom.material_core import core_seed_rows
    from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS
    return densities(core_seed_rows(SEED_MECH_MATERIAL_OPTIONS)['MaterialPropertyValue'])


def weigh(part, rho):
    """-> (grams of one, how it was found). A part whose material has no density is refused, never guessed."""
    how = part.get('weight_from')
    if how in FIGURES:
        return part['g'], '%s: %s' % (SAYS[how], part.get('weight_says') or 'NOT SAID')
    if how != FROM_MATERIAL:
        raise ValueError('%s: weight_from is %r' % (part.get('name'), how))
    made = part.get('print') or {}
    parts = part.get('materials') or [dict(material=part['material'], volume_mm3=made.get('laid_mm3') or part['volume_mm3'])]
    missing = [m['material'] for m in parts if not rho.get(m['material'])]
    if missing:
        raise ValueError('%s: no density for %s' % (part.get('name'), ', '.join(missing)))
    g = sum(m['volume_mm3'] * rho[m['material']] * 1e-6 for m in parts)
    what = ' + '.join('%s %g kg/m3' % (m['material'], rho[m['material']]) for m in parts)
    if made.get('laid_mm3'):
        what += ', printed %d walls, %d top and bottom, %g %% filled (%s), no supports' % (made['walls'], made['top_bottom'], made['infill_pct'], made['by'])
    elif part.get('printed'):
        what += ', printed solid' if (made.get('infill_pct') == 100) else ', printed, taken solid: settings not known, more than it weighs'
    vol = 'volume ESTIMATED (%s)' % part['volume_says'] if part.get('volume_says') else 'volume'
    return g, '%s x %s; %s' % (vol, what, WHO[part['material_from']])


def weighed(parts, rho):
    """the parts with `g` and `mass_basis` worked out anew"""
    out = []
    for p in parts:
        g, says = weigh(p, rho)
        out.append(dict(p, g=round(g, 2), mass_basis=says))
    return out


def tally(parts):
    """{weight_from: grams} over all pieces: how much of a product's weight is worked out and how much is a figure"""
    out = {}
    for p in parts:
        out[p['weight_from']] = round(out.get(p['weight_from'], 0) + p['g'] * p['count'], 2)
    return out
