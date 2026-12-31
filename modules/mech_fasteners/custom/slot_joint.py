"""
@module mech_fasteners.custom.slot_joint

A screw in a slotted post, at its slot or at its end (mfn-7; the T-slot and V-slot shelves). Every figure is the pull ONE screw may put on the joint, margin and
room taken off, in any material held for post, nut and screw.

  slot   a bar nut, put in from the post's end before the ends are covered, one bar for all the screws of a joint
           lips     bent down by the nut: cantilevers from the slot's side, and sheared through
           nut      a beam from lip to lip, weakest across the hole
           thread   shorn off, or the nut split
           screw    its core
  end    the thread in the post's bore: shorn off, or the core split; the post itself, pulled layer from layer past the screw; and the screw
  through  a stud right through the bore with a nut at either end: the post is only pressed, so the stud alone counts

A printed post stands: its layers lie across it, so lips and core are loaded in the layers, which is the better way. MODEL, NOT MEASURED. mm, N, MPa.
"""
import math

from mech_fasteners.custom import layer_angle as L, printed_screw as P
from mech_fasteners.custom.fasteners import _f, _g, _rows, row
from mech_fasteners.custom.joint_choice import ready
from mech_fasteners.custom.printed_screws import COARSE, rule as _rule
from mech_fasteners.custom.screw_suggest import used

SLIDE = 0.35                                                            # play of the nut in the slot, each side


def nut_section(p, tall):
    """(x, y) of the bar nut's section: y = 0 under the lips, the neck up in the opening, the lower corners at 45 degrees as the slot's floor"""
    op, lip, dep, und = (float(_g(p, k)) for k in ('opening_mm', 'lip_mm', 'depth_mm', 'undercut_mm'))
    w, n = und / 2.0 - SLIDE, op / 2.0 - SLIDE
    turn = lip - (dep + op / 2.0 - SLIDE * math.sqrt(2.0) - w)          # depth under the lips where the floor's slope meets the side
    low = min(w, w - (tall + turn))
    if turn > 0 or tall + lip > dep - 0.2 or low < n * 0.5:
        raise ValueError('a nut %.3g mm high does not go into this slot' % tall)
    neck = min(lip - 0.3, 3.0)
    half = [(n, neck), (n, 0.0), (w, 0.0)] + ([(w, turn), (low, -tall)] if turn > -tall else [(w, -tall)])   # a deep slot leaves the nut square
    return half + [(-x, y) for x, y in half[::-1]], w, neck


def nut_bar(p, d, core, screws, pitch, long, tall):
    pts, w, neck = nut_section(p, tall)
    spec = dict(kind='prism', points=[[round(x, 5), round(y, 5)] for x, y in pts], z0=round(-long / 2.0, 5), h=round(long, 5))
    tool = None
    for i in range(screws):
        z = (i - (screws - 1) / 2.0) * pitch
        c = dict(kind='cylinder', r=round(core / 2.0, 5), h=round(tall + neck + 2.0, 5), origin=[0, round(-tall - 1.0, 5), round(z, 5)], axis=[0, 1, 0])
        tool = c if tool is None else dict(kind='fuse', base=tool, tool=c)
    return dict(kind='cut', base=spec, tool=tool), w, neck


def slot_joint(manager=None, profile='', at='', size_mm='', screws='', pitch_mm='', engaged_mm='', post='', nut='', screw='', load_n='', years='', rule='', **_):
    """analysis mech-slot-joint"""
    K, why = _rule(manager, rule)
    p = row(manager, 'MechSlotProfile', profile)
    if why or p is None:
        return dict(ok=False, refusal=why or 'no MechSlotProfile %r: %s' % (profile, ', '.join(_g(x, 'name') for x in _rows(manager, 'MechSlotProfile'))))
    at, d, Y = at or 'slot', _f(size_mm), _f(years) or 0.0
    if at not in ('slot', 'end', 'through') or d not in COARSE:
        return dict(ok=False, refusal='at is slot, end or through; size_mm one of %s' % ', '.join('%g' % x for x in COARSE))
    names = dict(post=post or 'mgr-pla-printed', nut=nut or 'mgr-pla-printed')
    names['screw'] = screw or (names['nut'] if at == 'slot' else 'mgr-pla-printed')
    G = {}
    for k, n in names.items():
        g = row(manager, 'MechMaterialGrain', n)
        if g is None:
            return dict(ok=False, refusal='no MechMaterialGrain %r' % n)
        G[k], why = ready(manager, g, K, Y)
        if why:
            return dict(ok=False, refusal='%s: %s' % (k, why))
    if _g(row(manager, 'MechMaterialGrain', names['post']), 'kind') == 'fibre':
        return dict(ok=False, refusal='a slotted post of wood splits along its lips: not offered')
    S, room = G['screw'], K['use_at_most']
    A, N = G['post'], G['nut']
    pt = COARSE[d]
    other = A if at == 'end' else N
    t = P.thread_dims(d, pt, K['gap_mm'] if S['printed'] or other['printed'] else 0.0)
    core = math.pi / 4.0 * t['root'] ** 2
    F = {'the screw breaks': room / (S['m'] * used(S['T'], S['W'], S['notch'], core, t['root'], 1.0, 0.0, 0.0, 0, 0, S['printed']))}
    out = dict(profile=_g(p, 'name'), at=at, size='M%gx%g' % (d, pt), materials=names, years=Y)
    if at in ('through', 'end') and _f(_g(p, 'bore_mm')) is None:
        if at == 'end':
            return dict(ok=False, refusal='this post has no bore: a stud stands beside or inside it (at=through)')
        out.update(fits_as_it_is=True, make='mech-stud standing free inside the post, a nut at each end, the post pressed between the parts')
    elif at == 'through':
        need = d + 0.6
        out.update(bore_needed_mm=need, core_needed_mm=need + 4.0, fits_as_it_is=_f(_g(p, 'bore_mm')) >= need, make='mech-stud with a nut at each end; the post\'s bore opened to %.3g mm with 2 mm of wall round it' % need)
    elif at == 'end':
        e, D = _f(engaged_mm) or 2.0 * d, _f(_g(p, 'core_d_mm'))
        if t['nut_minor'] < _f(_g(p, 'bore_mm')) - 0.35:
            return dict(ok=False, refusal='the bore of %.3g mm is wider than the core of an M%g thread: it takes the next size' % (_f(_g(p, 'bore_mm')), d))
        try:
            h = L.threaded_hole(t, e, D, A['T'], 'through')
        except ValueError as x:
            return dict(ok=False, refusal=str(x))
        F.update({k: v * room / A['m'] for k, v in h['forces'].items()})
        # past the screw's tip its pull must cross from layer to layer; only the solid round the bore is counted on, the ties to the walls are not
        F['the post pulls apart past the screw'] = A['T']['layers'] * math.pi / 4.0 * (D ** 2 - _f(_g(p, 'bore_mm')) ** 2) * room / A['m']
        out.update(engaged_mm=e, wall_mm=h['wall_mm'], make='the thread printed or tapped in the bore; ream the bore to %.3g mm first' % t['nut_minor'])
    else:
        n = int(_f(screws) or 2)
        op, lip, dep, und = (float(_g(p, k)) for k in ('opening_mm', 'lip_mm', 'depth_mm', 'undercut_mm'))
        tall = min(dep - lip - 0.4, 1.5 * d)
        pitch = _f(pitch_mm) or 6.0 * d
        long = (n - 1) * pitch + 3.5 * d
        try:
            spec, w, neck = nut_bar(p, d, t['nut_minor'], n, pitch, long, tall)
        except ValueError as x:
            return dict(ok=False, refusal=str(x))
        meets = (op / 2.0 + w) / 2.0                                    # where a lip presses, from the middle
        arm = und / 2.0 - meets
        each = min(long / n, d + 2.0 * meets)                           # how much of the bar one screw reaches
        TA, TN = A['T'], N['T']
        F['the lips bend'] = 2.0 * min(TA['along'], TA['across']) * (each + 2.0 * arm) * lip ** 2 / 6.0 / arm * room / A['m']
        F['the lips shear'] = 2.0 * TA['shear_in'] * (each + 2.0 * arm) * lip * room / A['m']
        F['the nut bends'] = min(TN['along'], TN['across']) * (each - t['nut_major']) * tall ** 2 / 6.0 * 2.0 / meets * room / N['m']
        h = L.threaded_hole(t, tall + neck, min(each, 2.0 * w), TN, 'through')
        F.update({k: v * room / N['m'] for k, v in h['forces'].items()})
        out.update(nut=dict(long_mm=long, high_mm=tall, neck_mm=neck, across_mm=2 * w, screws=n, pitch_mm=pitch, thread_mm=tall + neck), parts=dict(nut=dict(spec=spec, quantity=1)),
                   make='printed flat on its wide face; ' + ('one screw\'s nut (%.3g long) drops through the opening and is turned a quarter' % (op - 2 * SLIDE) if op - 2 * SLIDE >= 2.2 * d else 'slid in from the post\'s end before the '
                                                                     'ends are covered'))
    F = {k: float(v) for k, v in F.items()}
    least = min(F, key=F.get)
    load = _f(load_n)
    out.update(ok=True, holds_n=F[least], gives_way_first=least, ways=F, load_n=load, enough=None if load is None else load <= F[least],
               advice=[a for a in ('Let weight rest on solid material, never on the nut\'s grip: a printed slot loses its clamp.' if at == 'slot' else '',
                                   'The post is pulled layer from layer: a stud right through it (at=through) only presses it.' if at == 'end' and A['printed'] else '',
                                   'For years the lips carry only this little: use the slot to place things, not to hang them.' if at == 'slot' and A['printed'] and Y > 0 else '') if a],
               basis='MODEL: lips as cantilevers, the nut as a beam, thread shear and a thick ring; margin %g and room %g taken off' % (S['m'], room),
               not_modelled=['the nut turning in the slot', 'the screw as a lever', 'a chain of screws sharing unevenly'])
    return out


def nut_block(manager=None, size_mm='', nut_flats_mm='', nut_high_mm='', floor_mm='', wide_mm='', long_mm='', nut_grain='', load_n='', years='', rule='', **_):
    """analysis mech-nut-block: a block that holds a nut behind a thin wall (a slotted angle's leg), so that nobody has to hold it. The nut lies in from the back
    and presses on the block's floor, the floor on the wall. mm; the wall side is z = 0"""
    K, why = _rule(manager, rule)
    d, Y = _f(size_mm), _f(years) or 0.0
    if why or d not in COARSE:
        return dict(ok=False, refusal=why or 'size_mm one of %s' % ', '.join('%g' % x for x in COARSE))
    G, why = ready(manager, row(manager, 'MechMaterialGrain', nut_grain or 'mgr-pla-printed'), K, Y) if row(manager, 'MechMaterialGrain', nut_grain or 'mgr-pla-printed') is not None else (None, 'no MechMaterialGrain %r' % nut_grain)
    if why:
        return dict(ok=False, refusal=why)
    s, h = _f(nut_flats_mm) or K['nut_flats_of_size'] * d, _f(nut_high_mm) or K['nut_height_of_size'] * d
    fl, play = _f(floor_mm) or max(2.0, 0.42 * d), 0.3
    w, L_ = _f(wide_mm) or s + play + 5.4, _f(long_mm) or 3.0 * s
    corner = (s + play) / math.sqrt(3.0)
    if w - s - play < 2.4 or L_ - 2 * corner < 2.4:
        return dict(ok=False, refusal='less than 1.2 mm of wall round the nut: a block of %.3g x %.3g is too small for a nut %.3g across' % (w, L_, s))
    hexa = dict(kind='prism', points=[[round(corner * math.cos(math.radians(30 + 60 * i)), 5), round(corner * math.sin(math.radians(30 + 60 * i)), 5)] for i in range(6)], z0=round(fl, 5), h=round(h + 1.0, 5))
    spec = dict(kind='cut', base=dict(kind='box', origin=[-w / 2.0, -L_ / 2.0, 0.0], size=[w, L_, fl + h]), tool=dict(kind='fuse', base=hexa, tool=dict(kind='cylinder', r=(d + 0.6) / 2.0, h=fl + 2.0, origin=[0, 0, -1.0])))
    room, T = K['use_at_most'], G['T']
    F = {'the nut punches through the floor': T['shear_between'] * math.pi * s * fl * room / G['m'],
         'the floor is pressed flat': T['layers'] * (0.866 * s * s - math.pi / 4.0 * (d + 0.6) ** 2) * room / G['m']}
    F = {k: float(v) for k, v in F.items()}
    least, load = min(F, key=F.get), _f(load_n)
    return dict(ok=True, size='M%g' % d, box_mm=[w, L_, fl + h], floor_mm=fl, nut=dict(flats_mm=s, high_mm=h, play_mm=play), parts=dict(block=dict(spec=spec, quantity=1)), holds_n=F[least], gives_way_first=least, ways=F, load_n=load,
                enough=None if load is None else load <= F[least], years=Y, make='printed on its wall side, no supports', basis='MODEL: punching round the nut and pressing under it; the lowest pull strength stands for pressing')
