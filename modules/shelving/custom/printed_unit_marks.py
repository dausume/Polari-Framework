"""
@module shelving.custom.printed_unit_marks

The designated surfaces of the printed drawer unit for text, pictures and patterns (mathshapes.custom.surface_relief): where they are on each part AS
IT LIES ON THE PRINTER (the STLs of custom/freecad/printed_unit_parts.py), how deep they allow, what must stay free.

  surfaces(u, w)   -> {'drawer front': surface, 'top': surface}       u, w: printed_unit's unit and screw

  front_of(holds, u, w, part_grey, look)   -> a surface_relief configuration: the front of a drawer that follows from what the drawer HOLDS (Dustin
                      2026-12-30: fronts that show what is in the drawer, engraved from a view of the real part). Change what it holds and the front changes.

The drawer's front stands upright on the printer, so relief there is read by its shadow; the top's upper face lies up, so raised parts there can also
be another colour (a change of filament at that height). mm; pure.
"""
from shelving.custom import printed_unit as P


def surfaces(u, w):
    s = P.sizes(u)
    rim = 0.5                                               # the face over the runners is only as wide as the box; stay this far from its edges
    depth, width = s['depth'], s['width']
    r = w['sink_d'] / 2.0 + 1.0
    screw_y = s['box_w'] / 2.0 + u['play_side'] + w['slot_af'] / 2.0
    heads = [[depth + x - r, width / 2.0 + sy * screw_y - r, depth + x + r, width / 2.0 + sy * screw_y + r] for x in w['top_screws'] for sy in (-1, 1)]
    return {'drawer front': dict(origin_mm=[s['drawer_l'], u['flange_out'] + rim, rim], u=[0, 1, 0], v=[0, 0, 1],
                                 size_mm=[s['box_w'] - 2 * rim, s['box_h'] - 2 * rim], raise_max_mm=0.6,
                                 sink_max_mm=u['drawer_front'] / 4.0, faces='side', keep_out_mm=[]),
            'top': dict(origin_mm=[0, 0, u['top_t']], u=[1, 0, 0], v=[0, 1, 0], size_mm=[depth, width], raise_max_mm=1.0, sink_max_mm=u['top_t'] / 4.0, faces='up', keep_out_mm=heads)}


HOLDS = ('name', 'code', 'analysis', 'inputs')          # and, only if a certain view is wanted, view and roll_deg


def front_of(holds, u, w, part_grey, look):
    """holds: dict(name: words to read, e.g. 'M6 x 18'; code: the label code the cameras read (ao_kit.label adds its check character); analysis, inputs: the
    generator that makes the part and what it is asked, e.g. mech-printed-screw; view, roll_deg: only if a certain view is wanted, else the part's shape
    decides). shelving.custom.drawer_contents.holds(row) gives it. part_grey: the catalogue's
    function (econ's ornament.custom.designs.part_grey), its manager given. look: dict(font, cell_mm, picture_mm [w, h], raise_mm, code_sink_mm,
    name_cap_mm (largest, smallest), code_cap_mm, line_mm, printing (surface_relief's)). The picture stands left, name over code on the right; the name is
    as large as goes in. -> the configuration, checked: refused in words if anything does not fit or cannot be printed."""
    from assembly_orchestrator.custom import ao_kit
    from mathshapes.custom import surface_relief as R
    if not set(HOLDS) <= set(holds) <= set(HOLDS) | {'view', 'roll_deg'} or not str(holds['name']).strip():
        raise ValueError('front_of: a drawer says what it holds by %s' % ', '.join(HOLDS))
    front = surfaces(u, w)['drawer front']
    (fw, fh), (pw, ph), edge = front['size_mm'], look['picture_mm'], 2.0
    grey = lambda analysis, width, height, cell, **asked: part_grey(analysis, holds['inputs'], **{k: holds[k] for k in ('view', 'roll_deg') if k in holds}, width_mm=width, height_mm=height, cell_mm=cell, **asked)
    picture = R.ornament(holds['analysis'], look['raise_mm'], [edge, (fh - ph) / 2.0], [pw, ph], look['cell_mm'], grey, line_mm=look['line_mm'])
    left = 2 * edge + pw
    mid, room = (left + fw - edge) / 2.0, fw - edge - left
    text = lambda words, cap, y, depth: dict(kind='text', text=words, font=look['font'], cap_mm=cap, depth_mm=depth, at_mm=[mid, y], align='centre')
    most, least = look['name_cap_mm']
    cap = most
    while cap >= least - 1e-9:                              # the largest letters that go in beside the picture
        try:
            R.heights(dict(size_mm=[room, fh], layers=[dict(text(holds['name'], cap, fh * 0.55, look['raise_mm']), at_mm=[room / 2.0, fh * 0.55])]), look['cell_mm'])
            break
        except ValueError as exc:
            if 'reaches outside' not in str(exc):
                raise
            cap -= 0.5
    else:
        raise ValueError("front_of: '%s' does not go beside the picture in letters of %g mm" % (holds['name'], least))
    layers = [picture, text(holds['name'], cap, fh * 0.55, look['raise_mm']), text(ao_kit.label(holds['code']), look['code_cap_mm'], fh * 0.2, -look['code_sink_mm'])]
    config = dict(surfaces={'drawer front': front}, designs={'front': dict(size_mm=[fw, fh], layers=layers)}, assign=[dict(surface='drawer front', design='front', at_mm=[0, 0])],
                  printing=look['printing'])
    c = R.check(config, look['cell_mm'])
    if not c['ok']:
        raise ValueError('front_of: %s' % '; '.join(c['problems']))
    return config
