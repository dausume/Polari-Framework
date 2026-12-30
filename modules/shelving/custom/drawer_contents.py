"""
@module shelving.custom.drawer_contents

One ShelvingDrawerContents row, read two ways: as the front of its drawer and as a place of a kit. Pure but for reading rows.

  holds(row)            what printed_unit_marks.front_of asks         slots(rows)   {place: ao_kit.slot} for the drawers a plan takes from
"""
import json


def _g(row, key):
    return row.get(key) if isinstance(row, dict) else getattr(row, key, None)


def holds(row):
    out = dict(name=_g(row, 'part_name'), code=_g(row, 'label_code'), analysis=_g(row, 'part_analysis'))
    miss = [k for k, v in out.items() if not str(v or '').strip()]
    try:
        out['inputs'] = json.loads(_g(row, 'part_inputs_json') or '')
    except ValueError:
        out['inputs'] = None
    if miss or not isinstance(out['inputs'], dict):
        raise ValueError("drawer '%s': state %s" % (_g(row, 'name'), ', '.join(miss + ([] if isinstance(out['inputs'], dict) else ['part_inputs_json as a JSON object']))))
    for k in ('view', 'roll_deg'):                           # blank: the part's shape decides (econ's part_grey)
        if _g(row, k) not in ('', None):
            out[k] = float(_g(row, k)) if k == 'roll_deg' else _g(row, k)
    return out


def slots(rows):
    """Refused when two drawers bear one code or one place: a camera could not tell them apart."""
    from assembly_orchestrator.custom import ao_kit
    out, codes = {}, {}
    for r in rows:
        place, code = _g(r, 'place'), _g(r, 'label_code')
        if place in out or code in codes:
            raise ValueError("drawers: '%s' and '%s' share a place or a code" % (codes.get(code, place), _g(r, 'name')))
        codes[code] = _g(r, 'name')
        if _g(r, 'need'):
            out[place] = ao_kit.slot(code, _g(r, 'part_name'), _g(r, 'need'), 'bin')
    return out
