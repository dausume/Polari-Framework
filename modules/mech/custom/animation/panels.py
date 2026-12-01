"""
@module mech.custom.animation.panels

Caption overlays and cards, rasterised ONCE on the planning host (Pillow + DejaVu Sans, Bitstream Vera / DejaVu
licence: free use including commercial) into PNGs that render jobs carry as content-addressed assets. Render hosts
therefore need no fonts, locale or timezone.

Layout (W x H, default 1280 x 720): the 3-D view fills the left VIEW_W(W) pixels; the panel is the right part, so
captions never overlap the model. Verdicts use words AND symbols (PASS / FAIL / GAP, PROVEN / PROVISIONAL / FAILED /
NOT REACHED), never colour alone.
"""
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_DIR = Path('/usr/share/fonts/truetype/dejavu')
FONT, FONT_BOLD = FONT_DIR / 'DejaVuSans.ttf', FONT_DIR / 'DejaVuSans-Bold.ttf'
BG, PANEL, INK, MUTED, RULE = (238, 241, 244), (24, 30, 38), (240, 243, 247), (170, 180, 192), (60, 70, 84)
STATE_COL = {'proven': (46, 160, 90), 'provisional': (214, 160, 30), 'failed': (210, 50, 50), 'not-reached': (120, 136, 160),
             'mismatch': (190, 20, 40), 'approximate': (196, 120, 20)}
TOOL_RGB = (153, 84, 217)
RISER_RGB = (51, 158, 168)
VERDICT_COL = {'pass': (120, 210, 150), 'fail': (255, 120, 120), 'gap': (240, 200, 110)}
OVERFLOW = []      # every card line drawn wider than its panel (selftest: must stay empty)
ROLL_WINDOW = 10   # the roll-call panel lists the last 16 groups called; earlier ones are counted
REPLAY = 'REPLAY of the recorded motion from the motion script: physics along the proven path.'


def font_sha():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16] for p in (FONT, FONT_BOLD)}


def view_w(w):
    return int(round(w * 0.70 / 16)) * 16          # panel = the right ~30% of the frame


class Pen:
    def __init__(self, img, x0, x1, y, scale):
        self.d, self.x0, self.x1, self.y, self.s = ImageDraw.Draw(img), x0, x1, y, scale
        self.fonts = {}
        self.limit = img.size[1] - int(64 * img.size[1] / 720)    # room for a two-line footer
        self.cut = 0

    def f(self, size, bold=False):
        k = (size, bold)
        if k not in self.fonts:
            self.fonts[k] = ImageFont.truetype(str(FONT_BOLD if bold else FONT), int(size * self.s))
        return self.fonts[k]

    def wrap(self, text, font, width):
        out, line = [], ''
        words = []
        for word in str(text).split():
            # a single word wider than the line (a long generated name) is broken by characters, never clipped
            while self.d.textlength(word, font=font) > width and len(word) > 1:
                k = len(word)
                while k > 1 and self.d.textlength(word[:k], font=font) > width:
                    k -= 1
                words.append(word[:k])
                word = word[k:]
            words.append(word)
        for word in words:
            t = (line + ' ' + word).strip()
            if self.d.textlength(t, font=font) <= width or not line:
                line = t
            else:
                out.append(line)
                line = word
        if line:
            out.append(line)
        return out or ['']

    def text(self, text, size=15, bold=False, col=INK, gap=3, indent=0):
        text = short_names(text)
        font = self.f(size, bold)
        lines = self.wrap(text, font, self.x1 - self.x0 - indent)
        h = int((size + gap) * self.s)
        for ln in lines:
            if self.y + h > self.limit:
                self.cut += 1
                return False
            over = self.x0 + indent + self.d.textlength(ln, font=font) - self.x1
            if over > 0.5:
                OVERFLOW.append((ln, round(over, 1)))
            self.d.text((self.x0 + indent, self.y), ln, font=font, fill=col)
            self.y += h
        return True

    def band(self, text, col, size=17):
        while size > 12 and self.d.textlength(text, font=self.f(size, True)) > self.x1 - self.x0:
            size -= 1
        font = self.f(size, True)
        h = int((size + 12) * self.s)
        self.d.rectangle([self.x0 - 6, self.y, self.x1 + 6, self.y + h], fill=col)
        self.d.text((self.x0, self.y + int(5 * self.s)), text, font=font, fill=(255, 255, 255))
        self.y += h + int(6 * self.s)

    def rule(self):
        self.y += int(4 * self.s)
        self.d.line([self.x0, self.y, self.x1, self.y], fill=RULE, width=1)
        self.y += int(6 * self.s)


def _footer(img, pen, footer, progress):
    footer = short_names(short_title(footer))
    w, h = img.size
    s = pen.s
    d = pen.d
    x0, x1 = pen.x0, pen.x1
    y = h - int(40 * s)
    if pen.cut:
        d.text((x0, y - int(18 * s)), '(+ more lines: see the motion script / node.json)', font=pen.f(12), fill=MUTED)
    f13 = pen.f(14)
    lines = pen.wrap(footer, f13, x1 - x0)[:2] if footer else []      # wrapped (two lines at most), never clipped
    for k, ln in enumerate(lines):
        yy = y - int(17 * s) * (len(lines) - 1 - k)
        if d.textlength(ln, font=f13) > x1 - x0 + 0.5:
            OVERFLOW.append((ln, 'footer'))
        d.text((x0, yy), ln, font=f13, fill=MUTED)
    if progress is not None:
        y2 = h - int(16 * s)
        d.rectangle([x0, y2, x1, y2 + int(6 * s)], fill=RULE)
        d.rectangle([x0, y2, x0 + int((x1 - x0) * max(0, min(1, progress))), y2 + int(6 * s)], fill=(90, 160, 230))


def _cut_names(cutaway):
    return [('the bench (view from below it)' if c == '__bench__' else c) for c in cutaway or ()]


def compact_panel(cap, size, footer, progress, cutaway=(), shot_note=''):
    """Default card: large type, only what can be read at playback speed. Everything else is in node.json."""
    cutaway = _cut_names(cutaway)
    w, h = size
    s = h / 720
    vw = view_w(w)
    img = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([vw, 0, w, h], fill=PANEL + (255,))
    pen = Pen(img, vw + int(16 * s), w - int(14 * s), int(12 * s), s)
    pen.text(REPLAY, 13, col=MUTED)
    pen.y += int(4 * s)
    pen.text(short_title(cap['chapter']), 15, col=MUTED)
    pen.text(cap['head'], 18, bold=True, col=MUTED)
    pen.text(cap['title'], 24, bold=True)
    pen.y += int(4 * s)
    pen.band(cap['grade'], STATE_COL[cap['state']], 20)
    if cap.get('phase'):
        pen.text(cap['phase'], 18, bold=True)
    if cap.get('orientation'):
        pen.text(cap['orientation'], 17, bold=cap['orientation'].startswith('TURN'), col=(150, 210, 255))
    if cap.get('hands_line'):
        pen.text(cap['hands_line'], 17, bold='NOT' in cap['hands_line'], col=(150, 210, 255))
    if cap.get('held_line'):
        pen.text(cap['held_line'], 17, bold=True, col=(210, 180, 255))
    if cap.get('support_line'):
        pen.text(cap['support_line'], 17, bold=True, col=RISER_RGB if cap['support_line'].startswith('On risers') else (150, 210, 255))
    for k in ('carry_line', 'bench_line', 'dip_line'):
        if cap.get(k):
            pen.text(cap[k], 16, bold=cap[k].startswith(('BELOW', 'PATH')), col=VERDICT_COL['gap'])
    if cap.get('optional'):
        pen.band('OPTIONAL (jig)', TOOL_RGB, 17)
    for ln in [x for x in cap.get('jig_lines') or [] if not (cap.get('held_line') and x == 'Held by hand')]:
        pen.text(ln, 16, bold=ln.startswith('Clamp: HELD') or 'FAILED' in ln, col=(210, 180, 255))
    if cap.get('reason'):
        col = (255, 150, 150) if cap['state'] in ('failed', 'not-reached', 'mismatch') else VERDICT_COL['gap']
        pen.text(cap['reason'], 17, bold=cap['state'] == 'failed', col=col)
    if cap['parts']:
        # short part names (generated hashes and material suffixes dropped; full names are in node.json), wrapped
        # onto up to two lines instead of cut off
        names = [short_part(p) for p in cap['parts']]
        shown = names[:3]
        line = ', '.join(shown) + (', +%d more' % (len(names) - 3) if len(names) > 3 else '')
        lines = pen.wrap(line, pen.f(15), pen.x1 - pen.x0)
        for ln in lines[:2]:
            pen.text(ln, 15, col=MUTED)
    if cap.get('key_physics'):
        pen.rule()
        for ln in cap['key_physics']:
            pen.text(ln, 18)
    if cap.get('gap_count'):
        pen.text('%d physics gap%s (see node.json)' % (cap['gap_count'], '' if cap['gap_count'] == 1 else 's'), 15, col=VERDICT_COL['gap'])
    notes = [n for n in [cap.get('speed'), ('Hidden for the view: ' + ', '.join(cutaway[:3]) + (' ...' if len(cutaway) > 3 else '')) if cutaway else '',
                         shot_note] if n]
    if notes:
        pen.rule()
        for n in notes:
            pen.text(n, 14, col=MUTED)
    _footer(img, pen, footer, progress)
    return img


def short_title(t):
    """Assembly / node titles: generated name suffixes dropped (e.g. 'pa-shelf-unit@f8d1e55c0ac2~fv1' -> 'pa-shelf-unit')."""
    import re
    return re.sub(r'@[0-9a-f]{6,}[^ ]*', '', str(t))


def short_names(text):
    """Every generated name inside free text (step titles, reasons, roll-call / summary / title lines) is shortened
    by the same rule as the parts line: tokens carrying an @hash or ~material suffix, or a gen- prefix."""
    import re

    def one(m):
        tok, tail = m.group(1), m.group(2)
        return short_part('1 x ' + tok)[4:] + tail
    return re.sub(r'(\S*(?:@[0-9a-f]{6,}|~[a-z]|(?<![\w-])gen-)[^\s,;:)]*)([,;:)]?)', one, str(text))


def short_part(label):
    """'2 x gen-beam-pa-beam-30-2-flat-L140~pla@ef1db883c01e' -> '2 x beam 30-2 flat L140'; 'jig:hook-6919585e82cb' -> 'jig'."""
    import re
    m = re.match(r'(\d+ x )(\S+)(.*)', label)
    if not m:
        return re.sub(r'@[0-9a-f]{6,}\S*|~\S+', '', label)
    pre, name, rest = m.group(1), m.group(2), m.group(3)
    generated = name.startswith('gen-')
    name = re.sub(r'[@~][^ ,]*', '', name)                 # @hash and ~material suffixes
    name = re.sub(r'^gen-', '', name)
    name = re.sub(r'pa-beam-', '', name)
    name = re.sub(r'^jig:.*', 'jig', name)
    name = re.sub(r'-[0-9a-f]{8,}$', '', name)               # trailing generated hash
    name = name.replace('-', ' ') if not re.match(r'(iso\d|sub-assembly)', name) else name
    return pre + name.strip() + (' (generated)' if generated and re.match(r'(screw|nut|tslot)', name) else '') + \
        re.sub(r'@[0-9a-f]{6,}\S*', '', rest)


def step_panel(cap, size, footer, progress, cutaway=(), shot_note='', detail='compact'):
    if detail != 'full':
        return compact_panel(cap, size, footer, progress, cutaway, shot_note)
    return full_panel(cap, size, footer, progress, cutaway, shot_note)


def full_panel(cap, size, footer, progress, cutaway=(), shot_note=''):
    """Full-frame RGBA overlay: transparent over the 3-D view, opaque panel on the right. Text shrinks (down to 70%)
    until everything fits; only then are lines cut, with a note saying so."""
    for k in (1.0, 0.9, 0.8, 0.7):
        img, cut = _step_panel(cap, size, footer, progress, cutaway, shot_note, k)
        if not cut:
            break
    return img


def _step_panel(cap, size, footer, progress, cutaway, shot_note, k):
    cutaway = _cut_names(cutaway)
    w, h = size
    s = h / 720 * k
    vw = view_w(w)
    img = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([vw, 0, w, h], fill=PANEL + (255,))
    pen = Pen(img, vw + int(18 * s), w - int(16 * s), int(12 * s), s)
    pen.text(REPLAY, 11, col=MUTED)
    pen.text(cap['chapter'], 13, col=MUTED)
    pen.text(cap['head'], 14, bold=True, col=MUTED)
    pen.text(cap['title'], 20, bold=True)
    pen.band(cap['grade'], STATE_COL[cap['state']])
    pen.text(cap['level'], 13)
    if cap.get('weakest'):
        pen.text(cap['weakest'], 13, col=VERDICT_COL['gap'])
    if cap.get('blocked'):
        pen.text(cap['blocked'], 14, bold=True, col=(255, 140, 140))
    pen.text(cap['text'], 14)
    pen.text(cap['tool'] + ('   Parts: ' + ', '.join(cap['parts']) if cap['parts'] else ''), 13, col=MUTED)
    if cap['checks']:
        pen.rule()
        pen.text('Checks', 13, bold=True, col=MUTED)
        for c in cap['checks']:
            pen.text(c['text'], 13, col=VERDICT_COL[c['verdict']], indent=0)
    if cap['physics']:
        pen.rule()
        pen.text('Physics (from the proof record)', 13, bold=True, col=MUTED)
        for ln in cap['physics']:
            pen.text(ln, 13)
    if cap['gaps']:
        pen.rule()
        for g in cap['gaps']:
            pen.text(g, 13, col=VERDICT_COL['gap'])
    notes = list(cap['notes'])
    if cutaway:
        notes.append('Hidden for the view (cut away): ' + ', '.join(cutaway))
    if shot_note:
        notes.append(shot_note)
    if notes:
        pen.rule()
        for n in notes:
            pen.text(n, 12, col=MUTED)
    _footer(img, pen, footer, progress)
    return img, pen.cut


def rollcall_panel(title, groups, shown, size, footer):
    """Roll-call overlay listing groups[:shown] (the current one highlighted). Text is sized to stay legible when the
    1280x720 frame is shown ~9 cm wide (items 22 px); the list window shrinks until everything fits, never clipped."""
    import re as _re
    shorts = [short_part(g['label']) for g in groups]
    shorts = [_re.sub(r'(?:main/)?(?:[\w.-]+/)+([\w.-]+)', r'\1', x) for x in shorts]     # sub-assembly path -> its own name
    shorts = [_re.sub(r'\b(\w+) (\1-)', r'\2', x) for x in shorts]                      # 'preload preload-joist' -> 'preload-joist'
    dup = {x for x in shorts if shorts.count(x) > 1}
    for k, g in enumerate(groups):
        if shorts[k] in dup:
            m = _re.search(r'@([0-9a-f]{4})', g['label'])
            shorts[k] += (' #' + m.group(1)) if m else ''
    for window in range(ROLL_WINDOW, 0, -1):
        img, cut = _rollcall(title, groups, shorts, shown, size, footer, window)
        if not cut:
            break
    return img


def _rollcall(title, groups, shorts, shown, size, footer, window):
    w, h = size
    s = h / 720
    vw = view_w(w)
    img = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([vw, 0, w, h], fill=PANEL + (255,))
    pen = Pen(img, vw + int(18 * s), w - int(16 * s), int(12 * s), s)
    pen.text(REPLAY, 15, col=MUTED)
    pen.text('Parts of ' + short_title(title), 26, bold=True)
    pen.text('%d groups, %d parts' % (len(groups), sum(g['count'] for g in groups)), 20, col=MUTED)
    if any(g.get('role') == 'tool' and g.get('key') != 'risers' for g in groups):
        pen.text('\u25a0 purple = jig / tool, not in the product', 20, col=TOOL_RGB)
    if any(g.get('key') == 'risers' for g in groups):
        pen.text('\u25a0 teal = riser block (temporary support), not in the product', 20, col=RISER_RGB)
    pen.rule()
    first = max(0, shown - window)
    if first:
        pen.text('(%d groups listed earlier)' % first, 18, col=MUTED)
    for i, g in enumerate(groups[:shown]):
        if i < first:
            continue
        cur = i == shown - 1
        pen.text(('\u25b6 ' if cur else '') + shorts[i], 22, bold=cur, col=INK if cur else MUTED)
        if cur and g.get('detail'):
            pen.text(g['detail'], 18, col=MUTED, indent=int(18 * s))
    cut = pen.cut
    _footer(img, pen, footer, None)
    return img, cut


def cards(lines, size):
    """Opaque full-frame cards; continues on further pages instead of cutting text off."""
    pages, rest = [], list(lines)
    while rest:
        img, used = _card(rest, size, len(pages))
        pages.append(img)
        rest = rest[max(used, 1):]
    return pages


def card(lines, size):
    return cards(lines, size)[0]


def _card(lines, size, page):
    w, h = size
    s = h / 720
    img = Image.new('RGBA', size, PANEL + (255,))
    pen = Pen(img, int(80 * s), w - int(80 * s), int(56 * s), s)
    pen.limit = h - int(40 * s)
    if page:
        pen.text('(continued, page %d)' % (page + 1), 14, col=MUTED)
    used = 0
    for text, sz, bold, col in lines:
        sz = max(sz, 20) if sz else sz       # legible when the 1280x720 frame is shown ~9 cm wide
        text = short_title(text) if isinstance(text, str) else text
        y0, cut0 = pen.y, pen.cut
        if pen.y + int((sz + 12) * s) > pen.limit and used:
            break
        if col in STATE_COL:
            pen.band(text, STATE_COL[col], sz)
        elif col in VERDICT_COL:
            pen.text(text, sz, bold, VERDICT_COL[col])
        elif text == '---':
            pen.rule()
        else:
            pen.text(text, sz, bold, col or INK)
        if pen.cut > cut0 and used:      # this line did not fit: it starts the next page
            ImageDraw.Draw(img).rectangle([0, y0, w, h - int(40 * s)], fill=PANEL + (255,))
            break
        used += 1
    return img, used


def save(img, store):
    """Write a PNG into the content-addressed asset store; returns its sha256."""
    import io
    buf = io.BytesIO()
    img.save(buf, 'PNG', optimize=False, compress_level=6)
    data = buf.getvalue()
    h = hashlib.sha256(data).hexdigest()
    p = Path(store) / 'assets' / (h + '.png')
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return h
