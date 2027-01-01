"""
@module maker_kits.custom.kit_build

ONE EXACT SUB-ASSEMBLY BUILT ON THE TOP OF A WORKBENCH FROM THE TRAY ON ITS MARKED PLACE (Dustin 2027-01-01: each bench holds particular parts and builds one particular sub-assembly; the tray's place is what the arms know).

  sub(name)                       the sub-assembly's data: pieces in build order with where each ends, from the maker's CAD (custom/sub_assemblies)
  nest(s)                         the holder it is built in: a foot, low lips round the first piece, two sprung pins that keep what is stacked in line until a screw pushes them down
  stand(s)                        the pieces in their part tray THE WAY THEY ARE BUILT IN, so that no piece is ever turned over in the hand
  grips(s)                        how each piece is taken: across its narrow way, the tips down to just over its foot, a screw by its head
  steps(s, place, tray, nest)     picks and places in the bench's frame: where the tips close, which way, how far over its place a piece is let go
  boxes(...)                      what stands there, as boxes, step by step

Frame of a bench top, as one stands before it: mm, x from its left end to the right, y from its front edge to the back, z from the floor up. Pure: data in, dicts out. Whether an arm can do the steps is asked of assembly_orchestrator.custom.ao_build_reach (isle; needs mujoco) by kit_build_reach.
"""
import json
import os

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sub_assemblies')
#: all CHOSEN unless said. tip: the finger tips of jgn-grip-tips, thick and wide (ao_build_reach.TIPS), and how far they reach beyond the working point
KNOBS = dict(nest_high_mm=70.0, nest_foot_mm=[60.0, 70.0], lip_high_mm=3.0, lip_thick_mm=3.0, lip_gap_mm=0.3, pin_mm=2.9, pin_over_stack_mm=2.0, pitch_mm=[42.0, 52.0], plate_mm=6.0, pad_high_mm=10.0, screw_post_mm=12.0, over_foot_mm=4.0, flat_over_foot_mm=0.3, tip_beyond_mm=7.5, tip_thick_mm=6.0, tip_wide_mm=14.0, air_mm=2.0,
             way_mm=60.0, let_go_mm=[0.0, 2.0, 5.0, 10.0, 16.0, 22.0])
NOT_CHECKED = ['whether a piece goes onto its pin or a screw into its holes: the arm\'s real exactness, play and chamfers (a screw in an F623 bearing has no play at all in the CAD)', 'whether the jaws hold a washer 0.5 mm thick by its edge', 'the holder\'s sprung pins and the standing tray: designed here as boxes only',
               'that a screw let go over its holes drops home; tightening is not part of it: these screws go into the frame later', 'how the finished piece is taken out and carried to the next bench']


def sub(name):
    for f in sorted(os.listdir(HERE)):
        d = json.load(open(os.path.join(HERE, f)))
        if name in (d['name'], f[:-5]):
            return d
    return None


def _is_screw(p):
    (x0, x1), (y0, y1), (z0, z1) = p['box_mm']
    return z1 - z0 > 3 * max(x1 - x0, y1 - y0)


def _flat(p):
    return p['box_mm'][2][1] - p['box_mm'][2][0] < 6.0


HEAD_MM = 1.65      # M3 button head, ISO 7380, as in the CAD (36.65 long over all, 35 under the head)


def grips(s, k=KNOBS):
    """{piece: dict(opens_mm, close_z: the working point over the piece's lowest point, at: the piece's middle (x, y))}: all close across x, in which everything here is narrow"""
    out = {}
    for p in s['pieces']:
        (x0, x1), (y0, y1), (z0, z1) = p['box_mm']
        if _is_screw(p):
            low = z1 - z0 - HEAD_MM + 0.2                                                            # the tips end just over the underside of its head
        else:
            low = k['flat_over_foot_mm'] if _flat(p) else k['over_foot_mm']
        out[p['piece']] = dict(opens_mm=round(x1 - x0, 2), tips_over_foot_mm=round(low, 2), close_over_foot_mm=round(low + k['tip_beyond_mm'], 2), at=[round((x0 + x1) / 2.0, 2), round((y0 + y1) / 2.0, 2)], holds_by_mm=round(min(z1 - z0 - low, 20.0), 2))
    return out


def nest(s, k=KNOBS):
    """boxes of the holder round 0, 0, its seat at z 0 -> [(label, lo, hi)], and the pins [(x, y, top when out)]. The pins stand in the holes the screws take later"""
    (x0, x1), (y0, y1), _ = s['pieces'][0]['box_mm']
    w, d = k['nest_foot_mm']
    g, t, h = k['lip_gap_mm'], k['lip_thick_mm'], k['lip_high_mm']
    out = [('the holder', (-w / 2, -d / 2, -k['nest_high_mm']), (w / 2, d / 2, 0.0)), ('its lip', (x0 - g - t, y0 - g, 0.0), (x0 - g, y1 + g, h)), ('its lip', (x1 + g, y0 - g, 0.0), (x1 + g + t, y1 + g, h)), ('its lip', (x0 - g, y0 - g - t, 0.0), (x1 + g, y0 - g, h)), ('its lip', (x0 - g, y1 + g, 0.0), (x1 + g, y1 + g + t, h))]
    under = max(p['box_mm'][2][1] for p in s['pieces'][:-3])                                          # all but the upper part and the screws
    at = []
    for h_ in s['holes']:
        if h_['screw_at_mm'] not in at:
            at.append(h_['screw_at_mm'])
    return out, [(x, y, under + k['pin_over_stack_mm']) for x, y in at]


def stand(s, k=KNOBS, columns=4):
    """the pieces as they stand in their part tray -> dict(size_mm (along, across), at {piece: (x, y, z of its lowest point)}, boxes [(label, lo, hi)] of the plate and what each stands on), from the tray's left front corner on its foot"""
    px, py = k['pitch_mm']
    rows = -(-len(s['pieces']) // columns)
    size, at, bx = (columns * px, rows * py), {}, []
    bx.append(('the part tray', (0.0, 0.0, 0.0), (size[0], size[1], k['plate_mm'])))
    for i, p in enumerate(s['pieces']):
        x, y = (i % columns + 0.5) * px, (rows - 1 - i // columns + 0.5) * py
        (x0, x1), (y0, y1), (z0, z1) = p['box_mm']
        if _is_screw(p):
            top, w, d = k['plate_mm'] + z1 - z0 - HEAD_MM + 2.0, k['screw_post_mm'] / 2, k['screw_post_mm'] / 2   # hangs by its head, its end 2 over the plate
            z = k['plate_mm'] + 2.0
        else:                                                                                        # on a pad narrower than itself: the tips go down beside it
            top = k['plate_mm'] + k['pad_high_mm']
            w, d, z = max((x1 - x0) / 2 - 1.0, 1.0), (y1 - y0) / 2, top
        at[p['piece']] = (x, y, z)
        bx.append(('what %s stands on' % p['piece'], (x - w, y - d, k['plate_mm']), (x + w, y + d, top)))
    return dict(size_mm=size, at=at, boxes=bx)


def steps(s, tray_at, nest_at, k=KNOBS):
    """tray_at: the part tray's left front corner and foot on the bench (x, y, z); nest_at: where the sub-assembly's 0, 0, 0 lies in the holder (x, y, z). Its own y points to the back of the bench.
    -> [dict(step, piece, part, kg, grip, pick, place (x, y, z of the working point), foot_at_pick, foot_in_place (x, y, z of the piece's lowest point, in its middle))]"""
    g, st, out = grips(s, k), stand(s, k), []
    for p in s['pieces']:
        q, at = g[p['piece']], st['at'][p['piece']]
        a = [t + v for t, v in zip(tray_at, at)]
        b = [nest_at[0] + q['at'][0], nest_at[1] + q['at'][1], nest_at[2] + p['box_mm'][2][0]]
        up = q['close_over_foot_mm']
        out.append(dict(step='%s into the holder' % p['piece'], piece=p['piece'], part=p['part'], kg=p['g'] / 1000.0, grip=q, pick=[a[0], a[1], a[2] + up], place=[b[0], b[1], b[2] + up], foot_at_pick=a, foot_in_place=b))
    return out


def solid_of(s, piece):
    """a placed piece as a few boxes in the sub-assembly's frame: the two printed ones are not solid blocks"""
    p = next(x for x in s['pieces'] if x['piece'] == piece)
    (x0, x1), (y0, y1), (z0, z1) = p['box_mm']
    if piece == 'lower':                                                                             # a foot with the stack on it, and a post behind, narrower
        foot = s['pieces'][1]['box_mm'][2][0]
        return [((x0, y0, z0), (x1, y1, foot)), ((-4.75, -3.45, foot), (4.75, y1, z1))]
    if piece == 'upper':                                                                             # a block, and the ring for the cam lock on its front half
        return [((x0, y0, z0), (x1, y1, 34.0)), ((x0, y0, 34.0), (x1, -1.7, z1))]
    return [((x0, y0, z0), (x1, y1, z1))]
