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
import math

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


#: least capitals that still print with a 0.4 mm nozzle in DejaVu Sans Bold: at 3 mm 2 % of the strokes are finer than the nozzle, at 2.5 mm 4 % (measured
#: with surface_relief on 'M6 to M8 L 10-30 mm 0.5', 2026-12-30)
LEAST_CAP_MM = 3.0
HOLDS = ('name', 'code', 'analysis', 'inputs')          # and, if wanted, some of ASKED; words is one of WORDS
ASKED = ('view', 'roll_deg', 'also', 'same_scale', 'gap_mm', 'piece', 'dims', 'show', 'letter_mm')
USES = ('parts', 'casual')                              # Dustin 2026-12-30: pictures of the contents are ONLY for drawers of parts; casual shelves take themes only
WORDS = ('name and code', 'code', 'none')               # beside the picture | the code alone in a strip under it | the picture has the whole front


def front_of(holds, u, w, part_grey, look, use, words='name and code'):
    """use: one of USES, refused for 'casual'. holds: dict(name: words to read, e.g. 'M6 x 18'; code: the label code the cameras read (ao_kit.label adds its check character); analysis, inputs: the
    generator that makes the part and what it is asked, e.g. mech-printed-screw; view, roll_deg: only if a certain view is wanted, else the part's shape
    decides; view may be several ("side, cut" or a list), also: further parts beside it, same_scale, gap_mm: econ's collage). shelving.custom.drawer_contents.holds(row) gives it. part_grey: the catalogue's
    function (econ's ornament.custom.designs.part_grey), its manager given. look: dict(font, cell_mm, picture_mm [w, h], raise_mm, code_sink_mm,
    name_cap_mm (largest, smallest), code_cap_mm, legend_cap_mm (largest, smallest), line_mm, printing (surface_relief's)). The picture stands left, name over code on the right; the name is
    as large as goes in. Between them stand the lines of `legend`, if the picture's answer has any ("d  M6 to M8": what the letters on the drawing mean when
    the drawer holds a set). A blank name is taken from the answer. -> the configuration, checked: refused in words if anything does not fit or cannot be printed."""
    from assembly_orchestrator.custom import ao_kit
    from mathshapes.custom import surface_relief as R
    if use not in USES:
        raise ValueError('front_of: say what the shelf is for: %s' % ' or '.join(USES))
    if use != 'parts':
        raise ValueError('front_of: a casual shelf shows no contents, only a theme (surface_relief with an ornament)')
    if not set(HOLDS) <= set(holds) <= set(HOLDS) | set(ASKED):
        raise ValueError('front_of: a drawer says what it holds by %s' % ', '.join(HOLDS))
    front = surfaces(u, w)['drawer front']
    (fw, fh), (pw, ph), edge = front['size_mm'], look['picture_mm'], 2.0
    if words not in WORDS:
        raise ValueError('front_of: words is one of %s' % ', '.join(WORDS))
    strip = look['code_cap_mm'] + 2 * edge if words == 'code' else 0.0
    if words != 'name and code':
        pw, ph = fw - 2 * edge, fh - 2 * edge - strip
    got = {}

    def grey(analysis, width, height, cell, **asked):
        got.update(part_grey(analysis, holds['inputs'], **{k: holds[k] for k in ASKED if k in holds}, width_mm=width, height_mm=height, cell_mm=cell, **asked))
        return got
    picture = R.ornament(holds['analysis'], look['raise_mm'], [edge, strip + (fh - strip - ph) / 2.0], [pw, ph], look['cell_mm'], grey, line_mm=look['line_mm'])
    legend, name = [str(s) for s in got.get('legend') or []], str(holds['name'] or got.get('name') or '').strip()
    if legend and words != 'name and code':
        raise ValueError('front_of: the letters on the drawing need their %d lines of legend beside it: words must be name and code' % len(legend))
    if words == 'name and code' and not name:
        raise ValueError('front_of: the drawer has no name, and the picture\'s answer brings none')
    label = lambda x, y: dict(kind='text', text=ao_kit.label(holds['code']), font=look['font'], cap_mm=look['code_cap_mm'], depth_mm=-look['code_sink_mm'], at_mm=[x, y], align='centre')
    if words != 'name and code':
        return _checked(front, [picture] + ([label(fw / 2.0, edge)] if words == 'code' else []), look)
    left = 2 * edge + pw
    mid, room = (left + fw - edge) / 2.0, fw - edge - left
    text = lambda said, cap, y, depth: dict(kind='text', text=said, font=look['font'], cap_mm=cap, depth_mm=depth, at_mm=[mid, y], align='centre')
    def largest(said, caps, y):
        most, least = caps
        cap = most
        while cap >= least - 1e-9:                          # the largest letters that go in beside the picture
            try:
                R.heights(dict(size_mm=[room, fh], layers=[dict(text(said, cap, y, look['raise_mm']), at_mm=[room / 2.0, y])]), look['cell_mm'])
                return cap
            except ValueError as exc:
                if 'reaches outside' not in str(exc):
                    raise
                cap -= 0.5
        raise ValueError("front_of: '%s' does not go beside the picture in letters of %g mm" % (said, least))
    if not legend:
        layers = [picture, text(name, largest(name, look['name_cap_mm'], fh * 0.55), fh * 0.55, look['raise_mm']), label(mid, fh * 0.2)]
    else:                                                   # name at the top, legend under it, code at the foot
        top = largest(name, look['name_cap_mm'], fh * 0.5)
        layers, y, foot = [picture, text(name, top, fh - edge - top, look['raise_mm']), label(mid, edge)], fh - edge - top, edge + look['code_cap_mm']
        caps = min(largest(s, look['legend_cap_mm'], fh * 0.5) for s in legend)
        step = (y - foot) / (len(legend) + 1.0)
        if step < 1.4 * caps:
            caps = math.floor(step / 1.4 * 2) / 2.0
            if caps < look['legend_cap_mm'][1]:
                raise ValueError('front_of: %d lines of legend do not go between name and code' % len(legend))
        layers += [text(s, caps, y - step * (n + 1) - caps / 2.0 + 0.0, look['raise_mm']) for n, s in enumerate(legend)]
    return _checked(front, layers, look)


def _checked(front, layers, look):
    from mathshapes.custom import surface_relief as R
    config = dict(surfaces={'drawer front': front}, designs={'front': dict(size_mm=list(front['size_mm']), layers=layers)}, assign=[dict(surface='drawer front', design='front', at_mm=[0, 0])],
                  printing=look['printing'])
    c = R.check(config, look['cell_mm'])
    if not c['ok']:
        raise ValueError('front_of: %s' % '; '.join(c['problems']))
    return config
