"""
@module shelving.custom.printed_unit_marks

The designated surfaces of the printed drawer unit for text, pictures and patterns (mathshapes.custom.surface_relief): where they are on each part AS
IT LIES ON THE PRINTER (the STLs of custom/freecad/printed_unit_parts.py), how deep they allow, what must stay free.

  surfaces(u, w)   -> {'drawer front': surface, 'top': surface}       u, w: printed_unit's unit and screw

The drawer's front stands upright on the printer, so relief there is read by its shadow; the top's upper face lies up, so raised parts there can also
be another colour (a change of filament at that height). mm; pure.
"""
from shelving.custom import printed_unit as P


def surfaces(u, w):
    s = P.sizes(u)
    drawer_w = s['box_w'] + 2 * u['flange_out']
    depth, width = s['depth'], s['width']
    r = w['sink_d'] / 2.0 + 1.0
    screw_y = s['box_w'] / 2.0 + u['play_side'] + w['slot_af'] / 2.0
    heads = [[depth + x - r, width / 2.0 + sy * screw_y - r, depth + x + r, width / 2.0 + sy * screw_y + r] for x in w['top_screws'] for sy in (-1, 1)]
    return {'drawer front': dict(origin_mm=[s['drawer_l'], 0, 0], u=[0, 1, 0], v=[0, 0, 1], size_mm=[drawer_w, s['box_h']], raise_max_mm=0.6,
                                 sink_max_mm=u['drawer_front'] / 4.0, faces='side', keep_out_mm=[]),
            'top': dict(origin_mm=[0, 0, u['top_t']], u=[1, 0, 0], v=[0, 1, 0], size_mm=[depth, width], raise_max_mm=1.0, sink_max_mm=u['top_t'] / 4.0, faces='up', keep_out_mm=heads)}
