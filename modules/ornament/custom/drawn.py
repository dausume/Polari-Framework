"""
@module ornament.custom.drawn

A drawing as a map of grey (0 to 1) at a stated step, or as SVG. Lines get the width asked. Putting it on a part, raised or sunk, is
mathshapes.custom.surface_relief's work (isle), not this module's.
"""
import numpy as np

OVER = 3                                                                # drawn this many times finer, then averaged


def height_map(D, w, h, line_mm, step):
    """one value per cell, rows from the bottom up, columns from the left, 0 = ground, 1 = drawing"""
    from PIL import Image, ImageDraw
    nx, ny = max(1, int(round(w / step))), max(1, int(round(h / step)))
    s = OVER / step
    im = Image.new('L', (nx * OVER, ny * OVER), 0)
    dr = ImageDraw.Draw(im)
    off = 0.0
    q = lambda p: [(float(a) * s + off, float(b) * s + off) for a, b in p]  # noqa: E731

    def band(pts, closed, wide, v):
        p = q(pts)
        if closed:
            p = p + p[:1]
        W = max(1, int(round(wide * s)))
        dr.line(p, fill=v, width=W, joint='curve')
        r = W / 2.0
        if r > 1:
            for a, b in (p[0], p[-1]):
                dr.ellipse((a - r, b - r, a + r, b + r), fill=v)
    for it in D.items:
        if it[0] == 'line':
            band(it[1], it[2], line_mm * it[3], 255)
        elif it[0] == 'area':
            dr.polygon(q(it[1]), fill=255)
            band(it[1], True, 0.3 * line_mm, 255)
        elif it[0] == 'cover':
            band(it[1], False, line_mm * it[2], 0)
        elif it[0] == 'blank':
            dr.polygon(q(it[1]), fill=0)
    a = np.asarray(im, float) / 255.0
    return a.reshape(ny, OVER, nx, OVER).mean((1, 3))


def picture(path, sha256, w, h, step):
    """a kept line picture laid into the middle of w x h just as it is: never smoothed, thickened or thinned (Dustin, 2026-12-30: the originals look
    amazing, a smoothed one looks wrong). -> (as height_map, width it is drawn at in mm)"""
    import hashlib
    import io
    from PIL import Image
    with open(path, 'rb') as f:
        raw = f.read()
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError('the picture %s is not the one its source was proven for' % path.rsplit('/', 1)[-1])
    im = Image.open(io.BytesIO(raw)).convert('L')
    nx, ny = max(1, int(round(w / step))), max(1, int(round(h / step)))
    k = min(nx / im.size[0], ny / im.size[1])
    size = (max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k)))
    a = np.clip(1.0 - np.asarray(im.resize(size, Image.LANCZOS if k < 1 else Image.BICUBIC), float) / 255.0, 0, 1)[::-1]
    Z = np.zeros((ny, nx))
    y0, x0 = (ny - size[1]) // 2, (nx - size[0]) // 2
    Z[y0:y0 + size[1], x0:x0 + size[0]] = a
    return Z, size[0] * step


def svg(D, w, h, line_mm, title, credit):
    from xml.sax.saxutils import escape
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%gmm" height="%gmm" viewBox="0 0 %g %g"><title>%s</title><desc>%s</desc>' % (w, h, w, h, escape(title), escape(credit)),
           '<rect width="%g" height="%g" fill="#fff"/><g transform="matrix(1 0 0 -1 0 %g)" stroke-linejoin="round" stroke-linecap="round" fill="none">' % (w, h, h)]
    pts = lambda p: ' '.join('%.2f,%.2f' % (a, b) for a, b in p)  # noqa: E731
    for it in D.items:
        if it[0] == 'line':
            out.append('<%s points="%s" stroke="#000" stroke-width="%.3g"/>' % ('polygon' if it[2] else 'polyline', pts(it[1]), line_mm * it[3]))
        elif it[0] == 'area':
            out.append('<polygon points="%s" fill="#000"/>' % pts(it[1]))
        elif it[0] == 'cover':
            out.append('<polyline points="%s" stroke="#fff" stroke-linecap="butt" stroke-width="%.3g"/>' % (pts(it[1]), line_mm * it[2]))
        else:
            out.append('<polygon points="%s" fill="#fff"/>' % pts(it[1]))
    return '\n'.join(out + ['</g></svg>\n'])
