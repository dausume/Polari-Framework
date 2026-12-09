"""
height_grid: a picture's grey levels -> the grid of heights a rim
relief reads (the rim_relief_heights knob of a ring gear's row).

The picture itself is NOT kept (the owner's ruling: no asset files
in the repositories). What a row keeps is this small grid, plus the
credit for the picture in its notes; the row is then the single
source of the texture.

Pure Python and no file reading: the caller decodes the picture and
hands over rows of numbers, TOP row first (as pictures are stored).
The grid comes back BOTTOM row first, 0..1, as the relief reads it:
1 = the untouched rim, 0 = the full depth of the cut.

Knobs (all optional):
  crop    (left, top, width, height) in pixels; the whole picture
          otherwise
  turn    True = a quarter turn first: what ran down the picture
          then runs around the ring
  blend   0..0.5: this share of the grid's width is cross-faded
          with what follows it in the picture, so the grid wraps
          around the ring without a step (with a crop: what follows
          the crop; without: the last part of the picture is used up
          by the fade). 0 for a picture that already tiles and is
          used at its full width.
  clip    0..0.4: this share of the darkest and of the brightest
          values is flattened first, so a few stray pixels do not
          use up the depth
  invert  True = dark is high
"""

__all__ = ['height_grid']


def _refusals(pixels, cols, rows, blend, clip):
    why = []
    if not pixels or not pixels[0]:
        return ['pixels: an empty picture']
    if any(len(r) != len(pixels[0]) for r in pixels):
        why.append('pixels: every row must be equally long')
    if int(cols) != cols or int(rows) != rows or cols < 2 or rows < 2:
        why.append('cols and rows must be whole numbers of 2 or more')
    if not 0.0 <= blend <= 0.5:
        why.append('blend must be 0..0.5 (got %g)' % blend)
    if not 0.0 <= clip <= 0.4:
        why.append('clip must be 0..0.4 (got %g)' % clip)
    return why


def _sums(px):
    """Summed-area table: s[y][x] = the sum of px above and left."""
    s = [[0.0] * (len(px[0]) + 1)]
    for row in px:
        run, line, above = 0.0, [0.0], s[-1]
        for x, value in enumerate(row):
            run += value
            line.append(above[x + 1] + run)
        s.append(line)
    return s


def _resample(px, cols, rows):
    """Area means: cols x rows cells over the whole of px."""
    s, w, h = _sums(px), len(px[0]), len(px)
    out = []
    for j in range(rows):
        y0 = min(h - 1, int(j * h / rows))
        y1 = max(y0 + 1, min(h, int(round((j + 1) * h / rows))))
        line = []
        for i in range(cols):
            x0 = min(w - 1, int(i * w / cols))
            x1 = max(x0 + 1, min(w, int(round((i + 1) * w / cols))))
            total = s[y1][x1] - s[y0][x1] - s[y1][x0] + s[y0][x0]
            line.append(total / ((x1 - x0) * (y1 - y0)))
        out.append(line)
    return out


def height_grid(pixels, cols, rows, crop=None, turn=False, blend=0.0,
                clip=0.0, invert=False):
    """-> (grid or None, [refusals]). See the module text."""
    why = _refusals(pixels, cols, rows, blend, clip)
    if why:
        return None, why
    px = [list(r) for r in pixels]
    if turn:
        px = [list(r) for r in zip(*px[::-1])]
    extra = int(round(blend * cols))
    if crop:
        left, top, width, height = (int(c) for c in crop)
        reach = width + int(round(width * extra / float(cols)))
        if (left < 0 or top < 0 or width < 2 or height < 2
                or top + height > len(px) or left + reach > len(px[0])):
            return None, ['crop: the crop (with the width its blend '
                          'reads after it) must lie inside the picture']
        px = [r[left:left + reach] for r in px[top:top + height]]
    grid = _resample(px, cols + extra, rows)
    for line in grid:
        for i in range(extra):
            t = (i + 0.5) / extra
            line[i] = t * line[i] + (1.0 - t) * line[cols + i]
        del line[cols:]
    flat = sorted(v for line in grid for v in line)
    cut = int(clip * len(flat))
    low, top_ = flat[cut], flat[len(flat) - 1 - cut]
    if top_ - low <= 0.0:
        return None, ['pixels: the picture is one flat grey, there '
                      'is no relief in it']
    out = []
    for line in reversed(grid):
        heights = [min(1.0, max(0.0, (v - low) / (top_ - low)))
                   for v in line]
        out.append([round(1.0 - h if invert else h, 3)
                    for h in heights])
    return out, []
