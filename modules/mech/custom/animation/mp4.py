"""
@module mech.custom.animation.mp4

Pure-Python MP4 reading, checking and stream-copy concatenation for single-track H.264 files written by Blender's
bundled ffmpeg (no B-frames, so no composition offsets). No re-encoding: the compressed samples are copied
byte-for-byte; a new moov (with co64 offsets) is written BEFORE mdat ("faststart": plays while streaming).

concat() refuses segments whose sample description (stsd: codec, SPS/PPS, size), timescale or frame duration
differ (ConcatError 'mixed-encoding'), and segments that carry composition offsets or do not start on a sync frame.
"""
import hashlib
import struct
from pathlib import Path

CONTAINERS = {b'moov', b'trak', b'mdia', b'minf', b'stbl', b'dinf', b'edts'}


class ConcatError(ValueError):
    def __init__(self, code, detail=''):
        self.code = code
        super().__init__('%s: %s' % (code, detail) if detail else code)


def boxes(data, start=0, end=None):
    end = len(data) if end is None else end
    i = start
    while i + 8 <= end:
        size, typ = struct.unpack('>I4s', data[i:i + 8])
        hdr = 8
        if size == 1:
            size = struct.unpack('>Q', data[i + 8:i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr:
            raise ConcatError('bad-mp4', 'box size')
        yield typ, i + hdr, i + size
        i += size


def _find(data, path, start=0, end=None):
    for typ, a, b in boxes(data, start, end):
        if typ == path[0]:
            if len(path) == 1:
                return a, b
            r = _find(data, path[1:], a, b)
            if r:
                return r
    return None


def read(path):
    """Parse the video track. Returns dict(width, height, timescale, deltas, sizes, offsets, sync, stsd, ctts, ...)."""
    data = Path(path).read_bytes()
    moov = _find(data, [b'moov'])
    if not moov:
        raise ConcatError('bad-mp4', 'no moov in %s' % path)
    trak = None
    for typ, a, b in boxes(data, *moov):
        if typ == b'trak':
            h = _find(data, [b'mdia', b'hdlr'], a, b)
            if h and data[h[0] + 8:h[0] + 12] == b'vide':
                trak = (a, b)
    if not trak:
        raise ConcatError('bad-mp4', 'no video track')
    a, b = trak
    tk = _find(data, [b'tkhd'], a, b)
    width = struct.unpack('>I', data[tk[1] - 8:tk[1] - 4])[0] >> 16
    height = struct.unpack('>I', data[tk[1] - 4:tk[1]])[0] >> 16
    md = _find(data, [b'mdia', b'mdhd'], a, b)
    v = data[md[0]]
    timescale = struct.unpack('>I', data[md[0] + (20 if v == 1 else 12):md[0] + (24 if v == 1 else 16)])[0]
    stbl = _find(data, [b'mdia', b'minf', b'stbl'], a, b)
    sub = {typ: (x, y) for typ, x, y in boxes(data, *stbl)}
    stsd = data[sub[b'stsd'][0]:sub[b'stsd'][1]]
    x = sub[b'stts'][0]
    n = struct.unpack('>I', data[x + 4:x + 8])[0]
    deltas = []
    for k in range(n):
        c, d = struct.unpack('>II', data[x + 8 + 8 * k:x + 16 + 8 * k])
        deltas += [d] * c
    x = sub[b'stsz'][0]
    fixed, n = struct.unpack('>II', data[x + 4:x + 12])
    sizes = [fixed] * n if fixed else list(struct.unpack('>%dI' % n, data[x + 12:x + 12 + 4 * n]))
    if b'co64' in sub:
        x = sub[b'co64'][0]
        n = struct.unpack('>I', data[x + 4:x + 8])[0]
        chunks = list(struct.unpack('>%dQ' % n, data[x + 8:x + 8 + 8 * n]))
    else:
        x = sub[b'stco'][0]
        n = struct.unpack('>I', data[x + 4:x + 8])[0]
        chunks = list(struct.unpack('>%dI' % n, data[x + 8:x + 8 + 4 * n]))
    x = sub[b'stsc'][0]
    n = struct.unpack('>I', data[x + 4:x + 8])[0]
    stsc = [struct.unpack('>III', data[x + 8 + 12 * k:x + 20 + 12 * k]) for k in range(n)]
    offsets, si = [], 0
    for ci, off in enumerate(chunks, 1):
        per = next((e[1] for e in reversed(stsc) if e[0] <= ci), 1)
        for _ in range(per):
            if si >= len(sizes):
                break
            offsets.append(off)
            off += sizes[si]
            si += 1
    sync = None
    if b'stss' in sub:
        x = sub[b'stss'][0]
        n = struct.unpack('>I', data[x + 4:x + 8])[0]
        sync = list(struct.unpack('>%dI' % n, data[x + 8:x + 8 + 4 * n]))
    has_elst = _find(data, [b'edts'], a, b) is not None
    return dict(path=str(path), width=width, height=height, timescale=timescale, deltas=deltas, sizes=sizes,
                offsets=offsets, sync=sync, stsd=stsd, ctts=b'ctts' in sub, elst=has_elst, n_frames=len(sizes),
                duration_s=sum(deltas) / timescale if timescale else 0.0, data=data,
                avc=b'avc1' in stsd[:64], faststart=_moov_first(data))


def _moov_first(data):
    for typ, a, b in boxes(data):
        if typ in (b'moov', b'mdat'):
            return typ == b'moov'
    return False


def stsd_core(stsd):
    """The sample description without its 'btrt' box (per-file bitrate statistics, which legitimately differ between
    segments). Returns bytes of a valid stsd payload."""
    import struct as st
    head, entry = stsd[:8], stsd[8:]
    size, typ = st.unpack('>I4s', entry[:8])
    body = entry[8:size]
    # sample entry: 78 bytes of visual sample entry fields, then child boxes
    fixed, kids, out = body[:78], body[78:], b''
    i = 0
    while i + 8 <= len(kids):
        ks, kt = st.unpack('>I4s', kids[i:i + 8])
        if ks < 8:
            break
        if kt != b'btrt':
            out += kids[i:i + ks]
        i += ks
    new = fixed + out
    return head + st.pack('>I4s', 8 + len(new), typ) + new + entry[size:]


def info(path):
    r = read(path)
    fps = r['timescale'] / r['deltas'][0] if r['deltas'] else 0
    return dict(width=r['width'], height=r['height'], n_frames=r['n_frames'], duration_s=round(r['duration_s'], 4),
                fps=round(fps, 4), codec='h264' if r['avc'] else 'other', faststart=r['faststart'],
                bytes=len(r['data']), keyframes=len(r['sync']) if r['sync'] is not None else r['n_frames'],
                bitrate_kbps=round(len(r['data']) * 8 / 1000 / r['duration_s'], 1) if r['duration_s'] else 0)


def _box(typ, payload):
    return struct.pack('>I4s', 8 + len(payload), typ) + payload


def _full(typ, ver, flags, payload):
    return _box(typ, struct.pack('>I', (ver << 24) | flags) + payload)


MATRIX = struct.pack('>9I', 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)


def concat(paths, out):
    """Stream-copy concatenation; returns info(out)."""
    if not paths:
        raise ConcatError('empty-selection')
    segs = [read(p) for p in paths]
    ref = segs[0]
    for s in segs:
        if stsd_core(s['stsd']) != stsd_core(ref['stsd']) or s['timescale'] != ref['timescale']:
            raise ConcatError('mixed-encoding', '%s differs from %s in codec setup or timescale' % (s['path'], ref['path']))
        if s['ctts']:
            raise ConcatError('mixed-encoding', '%s has composition offsets (B-frames)' % s['path'])
        if s['sync'] is not None and (not s['sync'] or s['sync'][0] != 1):
            raise ConcatError('mixed-encoding', '%s does not start on a keyframe' % s['path'])
        if set(s['deltas']) != set(ref['deltas'][:1]):
            raise ConcatError('mixed-encoding', '%s frame duration differs' % s['path'])
    sizes, deltas, sync, chunks = [], [], [], []
    for s in segs:
        base = len(sizes)
        sizes += s['sizes']
        deltas += s['deltas']
        sync += [base + k for k in (s['sync'] if s['sync'] is not None else range(1, len(s['sizes']) + 1))]
    ts = ref['timescale']
    dur = sum(deltas)
    n = len(sizes)

    def moov(mdat_start):
        offs, o = [], mdat_start
        for sz in sizes:
            offs.append(o)
            o += sz
        stts = []
        for d in deltas:
            if stts and stts[-1][1] == d:
                stts[-1][0] += 1
            else:
                stts.append([1, d])
        stbl = (_box(b'stsd', stsd_core(ref['stsd']))
                + _full(b'stts', 0, 0, struct.pack('>I', len(stts)) + b''.join(struct.pack('>II', c, d) for c, d in stts))
                + _full(b'stss', 0, 0, struct.pack('>I', len(sync)) + struct.pack('>%dI' % len(sync), *sync))
                + _full(b'stsc', 0, 0, struct.pack('>I', 1) + struct.pack('>III', 1, 1, 1))
                + _full(b'stsz', 0, 0, struct.pack('>II', 0, n) + struct.pack('>%dI' % n, *sizes))
                + _full(b'co64', 0, 0, struct.pack('>I', n) + struct.pack('>%dQ' % n, *offs)))
        minf = (_full(b'vmhd', 0, 1, b'\0' * 8) + _box(b'dinf', _full(b'dref', 0, 0, struct.pack('>I', 1) + _full(b'url ', 0, 1, b'')))
                + _box(b'stbl', stbl))
        mdia = (_full(b'mdhd', 0, 0, struct.pack('>IIIIHH', 0, 0, ts, dur, 0x55c4, 0))
                + _full(b'hdlr', 0, 0, struct.pack('>I4s12s', 0, b'vide', b'\0' * 12) + b'VideoHandler\0')
                + _box(b'minf', minf))
        tkhd = _full(b'tkhd', 0, 3, struct.pack('>IIIII', 0, 0, 1, 0, dur) + b'\0' * 8 + struct.pack('>hhhH', 0, 0, 0, 0)
                     + MATRIX + struct.pack('>II', ref['width'] << 16, ref['height'] << 16))
        mvhd = _full(b'mvhd', 0, 0, struct.pack('>IIII', 0, 0, ts, dur) + struct.pack('>IH', 0x10000, 0x100) + b'\0' * 10
                     + MATRIX + b'\0' * 24 + struct.pack('>I', 2))
        return _box(b'moov', mvhd + _box(b'trak', tkhd + _box(b'mdia', mdia)))

    ftyp = _box(b'ftyp', b'isom' + struct.pack('>I', 0x200) + b'isomiso2avc1mp41')
    payload = sum(sizes)
    mlen = len(moov(0))
    mdat_hdr = struct.pack('>I4sQ', 1, b'mdat', 16 + payload)
    start = len(ftyp) + mlen + len(mdat_hdr)
    m = moov(start)
    assert len(m) == mlen
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.part')
    with tmp.open('wb') as f:
        f.write(ftyp + m + mdat_hdr)
        for s in segs:
            d = s['data']
            for off, sz in zip(s['offsets'], s['sizes']):
                f.write(d[off:off + sz])
    tmp.replace(out)
    return info(out)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
