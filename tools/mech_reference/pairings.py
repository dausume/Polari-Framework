"""Group the downloaded models by WHAT they combine, HOW, and at WHICH sizes.

  python3 pairings.py [--root ~/mech-app/incoming] [--scan ~/mech-app/incoming/feature_scan.json]

Evidence, strongest first:
  assembly   the author's own assembly STEP contains the counterpart (screw_m6x12, extrusion_CP_150mm, bearing608zz,
             Nema_23 ...): the model is SHOWN combined with it, at that size
  fit        a bore on the printed part matches a peg on that hardware (measured by feature_scan.py) - the joint
  measured   a printed part has a bore of a distinctive standard size, no counterpart modelled
  notes      only the author's notes / file names say so
Writes <root>/INDEX.md, <root>/PAIRINGS.md, <root>/PAIRINGS.json.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

# solid label (lower-case) -> counterpart family; size is parsed from the label where present
HARDWARE = [
    (r'extrusion.?3030|tslot 30|extrusion.?cp|extrusioncp', '3030 extrusion'),
    (r'din.?rail|dinrail', 'DIN rail TS35'),
    (r'nema.?23', 'NEMA 23 stepper'),
    (r'bearing ?608|608zz', '608 bearing'),
    (r'^bearing$', 'bearing'),
    (r'insert', 'heat-set insert'),
    (r'^screw|ph.?simple', 'screw'),
    (r'^nut', 'nut'),
    (r'washer', 'washer'),
    (r'ball', 'steel ball'),
    (r'castorfork|casterfork', 'office-chair caster fork'),
    (r'deskwheel', 'office-chair caster wheel'),
    (r'wheel_152|wheel 152', '152 mm wheel'),
    (r'pvc|steel1in', '1 in pipe / tube'),
    (r'multimeter$', 'multimeter'),
    (r'breakout', 'breakout PCB'),
    (r'spring', 'spring'),
    (r'bushing', 'bushing'),
    (r'ply', 'plywood panel'),
]
SIZE = re.compile(r'(m\d+(?:\.\d+)?(?:x\d+(?:\.\d+)?)?|\d+(?:\.\d+)?mm|\d+_\d+(?:th)?|3_8th|0\.375in|\d+in)')

# distinctive bores on a printed part (no counterpart modelled) - kept narrow so a hit means something
DISTINCT = {
    '608 bearing seat (22 mm)': (21.8, 22.3), '606 bearing seat (17 mm)': (16.8, 17.2),
    '6204 bearing seat (47 mm)': (46.8, 47.3), 'caster stem socket (11 mm)': (11.0, 11.6),
    'NEMA 23 pilot (38.1 mm)': (38.0, 38.6), '9.5 mm rod / 3/8 in pin': (9.4, 10.0),
    'M5 clearance': (5.2, 5.8), 'M6 clearance': (6.3, 6.9), 'M8 clearance': (8.3, 9.0),
}
NOTED = {
    '3030 extrusion': r'\b3030\b|tslot 30|t-slot 30',
    '2020 extrusion': r'2020 extrusion|extrusions? of 20|20 ?mm extrusion|for 2020|corner20|rod20',
    '2040 extrusion': r'\b2040\b',
    'tapped extrusion end': r'\btapp|end[- ]thread|hingeend|end face',
    'DIN rail TS35': r'\bdin\b',
    'office-chair caster': r'caster|castor',
    'inline-skate / skate wheel': r'skate|rollerblade|\broller\b',
    '608 bearing': r'\b608\b', '606 bearing': r'\b606\b', '6204 bearing': r'\b6204\b',
    'NEMA 23 stepper': r'nema.?23', 'GT2 belt': r'\bgt2\b',
    'fiberglass rod / dowel / rebar': r'fiberglass|dowel|rebar',
    'conduit (EMT)': r'conduit', 'tube / pipe': r'tube ?clamp|\bpvc\b|\bpipe\b',
    'M8 leveling foot': r'leveling|levelling',
    'breadboard / multimeter / servo': r'breadboard|multimeter|servo',
    'steel electrical handy box': r'handy ?box|raco',
}
METHODS = {
    'screw into tapped extrusion end': r'\btapp|end[- ]thread|tapped',
    'T-slot nut + screw': r'drop-?in|slide-?in|t-?nut|tslot|t-slot',
    'press-fit': r'press',
    'clamp': r'clamp|compress',
    'heat-set insert': r'insert',
    'hinge / pivot pin': r'\bhinge|\bpivot',
    'loose balls between printed races': r'\bballs?\b',
    'nut trap': r'nut pocket|recessed nut|captive',
}


def _hw(label):
    l = label.lower().strip()
    for rx, fam in HARDWARE:
        if re.search(rx, l):
            size = SIZE.findall(l.replace(' ', ''))
            return fam, (size[0] if size else '')
    return None, ''


def _text(rec):
    parts = [rec.get('name', ''), rec.get('slug', ''), rec.get('description', '') or '', rec.get('summary', '') or '']
    parts += list((rec.get('notes') or {}).values()) + [f['path'] for f in rec.get('files', [])]
    return ' '.join(parts).lower().replace('_', ' ')


def load(root, scan_path):
    scan = json.load(open(scan_path)) if Path(scan_path).exists() else {}
    models = []
    for prov in sorted(root.rglob('PROVENANCE.json')):
        rec = json.loads(prov.read_text())
        base = prov.parent
        hardware, fits, distinct, printed_parts, largest = {}, set(), defaultdict(set), set(), None
        for path, entry in scan.items():
            if Path(path).parent.parent != base:
                continue
            hw_pegs, own = [], []
            for s in entry['solids']:
                fam, size = _hw(s['object'])
                bb = s['bbox_mm']
                if fam:
                    hardware.setdefault(fam, set()).add(size)
                    hw_pegs += [(fam, size, c['d_mm']) for c in s['cylinders'] if c['kind'] == 'peg']
                else:
                    own.append(s)
                    printed_parts.add(re.sub(r'\d+$', '', s['object']))
                    if largest is None or bb[0] * bb[1] * bb[2] > largest[0] * largest[1] * largest[2]:
                        largest = bb
            for s in own:
                bores = [c['d_mm'] for c in s['cylinders'] if c['kind'] == 'bore']
                for d in bores:
                    for name, (lo, hi) in DISTINCT.items():
                        if lo <= d <= hi:
                            distinct[name].add(d)
                    for fam, size, p in hw_pegs:
                        gap = round(d - p, 2)
                        if -0.3 <= gap <= 1.0 and p >= 2:
                            fits.add((fam, size, p, d, 'press / interference' if gap < 0.05 else 'clearance %.2f' % gap))
        text = _text(rec)
        models.append(dict(
            slug=rec.get('slug') or base.name, category=rec.get('category') or base.parent.name,
            url=rec.get('url', ''), licence=rec.get('licence', ''), author=rec.get('author', ''),
            hardware={k: sorted(v - {''}) for k, v in hardware.items()},
            fits=sorted(fits), printed_parts=sorted(printed_parts),
            distinct={k: sorted(v) for k, v in distinct.items()},
            noted=sorted(k for k, rx in NOTED.items() if re.search(rx, text)),
            methods=sorted(k for k, rx in METHODS.items() if re.search(rx, text)),
            stl_only=not any(f['path'].lower().endswith(('.step', '.stp')) for f in rec.get('files', [])),
            largest=largest))
    return models


def _signature(m):
    """What a model combines with: modelled counterparts first, notes for the base it mounts to."""
    base = [k for k in ('3030 extrusion', '2020 extrusion', '2040 extrusion', 'DIN rail TS35') if
            k in m['hardware'] or k in m['noted']]
    # a "...20" design whose notes only mention 3030 as its sibling variant is a 2020 part
    if re.search(r'20(-\d+)?$', m['slug']) and '3030 extrusion' not in m['hardware'] and '2020 extrusion' in base:
        base = [b for b in base if b != '3030 extrusion']
    frame = {'3030 extrusion', '2020 extrusion', '2040 extrusion'}
    carried = sorted(set(m['hardware']) - set(base) - frame - {'screw', 'nut', 'washer', 'heat-set insert'})
    carried += [k for k in m['noted'] if k not in base and k not in carried and k not in frame and k not in (
        'tapped extrusion end', 'M8 leveling foot')]
    return (' + '.join(base) or 'stand-alone / other base'), ', '.join(carried) or '-'


def _sizes(m):
    out = []
    for fam in ('screw', 'nut', 'heat-set insert', 'washer', '3030 extrusion', 'DIN rail TS35', 'steel ball'):
        if m['hardware'].get(fam):
            out.append('%s %s' % (fam, '/'.join(m['hardware'][fam])))
        elif fam in m['hardware']:
            out.append(fam)
    # a distinctive bore counts only when the notes or the modelled hardware say that interface is there;
    # screw clearances stand on their own
    confirm = {'608 bearing seat (22 mm)': '608 bearing', '606 bearing seat (17 mm)': '606 bearing',
               '6204 bearing seat (47 mm)': '6204 bearing', 'caster stem socket (11 mm)': 'office-chair caster',
               'NEMA 23 pilot (38.1 mm)': 'NEMA 23 stepper', '9.5 mm rod / 3/8 in pin': 'fiberglass rod / dowel / rebar'}
    known = set(m['noted']) | set(m['hardware'])
    out += ['%s %s' % (k, '/'.join('%g' % d for d in v)) for k, v in m['distinct'].items()
            if (k not in confirm or confirm[k] in known)]
    return '; '.join(out) or '-'


def write(models, root):
    idx = ['# Downloaded models by category', '',
           'GrabCAD (David Malawey): licence unstated on GrabCAD, author calls them free and open; his openSpin / openLab '
           'repos are MIT - confirm before redistribution. Printables 32532: CC-BY, credit Guillaume Gendron. '
           'Printables 1426252 (CC-BY-NC) is deliberately NOT included.', '']
    by_cat = defaultdict(list)
    for m in models:
        by_cat[m['category']].append(m)
    for cat in sorted(by_cat):
        idx += ['## ' + cat, '', '| model | largest printed part (mm) | combines with | sizes |', '|---|---|---|---|']
        for m in sorted(by_cat[cat], key=lambda m: m['slug']):
            base, carried = _signature(m)
            idx.append('| [%s](%s) | %s | %s; %s | %s |' % (
                m['slug'], m['url'], ' x '.join('%g' % v for v in m['largest']) if m['largest'] else
                ('STL only' if m['stl_only'] else '-'), base, carried, _sizes(m)))
        idx.append('')
    (root / 'INDEX.md').write_text('\n'.join(idx))

    out = ['# What the models combine, how, and at which sizes', '',
           'tools/pairings.py over the authors\' assembly STEPs (counterparts they modelled), feature_scan.py bores/pegs, '
           'and notes. Evidence: **assembly** (counterpart is in the author\'s assembly) > **fit** (printed bore measured '
           'against that counterpart\'s peg) > **measured** (distinctive bore, no counterpart) > **notes**.', '']
    out += ['## 1. Grouped by what they mount on and what they carry', '']
    groups = defaultdict(list)
    for m in models:
        groups[_signature(m)].append(m)
    for (base, carried) in sorted(groups, key=lambda k: (k[0], k[1])):
        ms = sorted(groups[(base, carried)], key=lambda m: m['slug'])
        out.append('- **%s** carrying **%s**: %s' % (base, carried, ', '.join(m['slug'] for m in ms)))
    out += ['', '## 2. How they join (method) and the measured fits', '',
            '| model | method (notes) | fit measured in the author\'s assembly |', '|---|---|---|']
    for m in sorted(models, key=lambda m: m['slug']):
        fits = '; '.join('%s %s: peg %g in bore %g (%s)' % (f, s, p, d, k) for f, s, p, d, k in m['fits'][:4])
        if m['methods'] or fits:
            out.append('| %s | %s | %s |' % (m['slug'], ', '.join(m['methods']) or '-', fits or '-'))
    out += ['', '## 3. Size pairings (which hardware size goes with which design)', '',
            '| model | base | hardware sizes / measured bores |', '|---|---|---|']
    for m in sorted(models, key=lambda m: (_signature(m)[0], m['slug'])):
        out.append('| %s | %s | %s |' % (m['slug'], _signature(m)[0], _sizes(m)))
    out += ['', '## 4. Same design at several sizes', '']
    fams = {
        'corner bracket 2020 / 3030': ['corner20-1', 'corner30-1'],
        'rod hinge 20 / 30 / straight / 90 deg': ['hingerod-1', 'hingerod20-1', 'hingerod30-1'],
        'side hinge 3030 (hinge30 + hingeEnd30)': ['hinge30-1'],
        'bearing hub 608 / 606': ['hub_0-1', 'hub_m6-1'],
        'leveling foot horizontal / vertical 3030': ['foot30-1', 'foot30b-1'],
        'wheel size ladder 64 / 76 / 80 / 152 mm': ['roller-bracket-64mm-1', 'caster-76mm-1', 'skatewheel-1',
                                                    'wheel-mod-152mm-1'],
        'NEMA 23 on 3030: plate / bracket': ['stepper-motor-plate-3030-extrusion-for-scuttle-1',
                                             'stepper-motor-bracket-for-3030-extrusion-scuttle-1'],
        'DIN rail to 3030: bracket / end / flat (+ ski PCB bracket)': ['dinbracket-1', 'dinend-1', 'dinflat-1',
                                                                       'skibracket-1'],
        'printed ball bearings: openSpin / bearing_x / turntable / ball link': ['openspin-1', 'bearing_x-1',
                                                                                'turntable-28', 'ball_link-1'],
        'spool discs 54 / 60 / 84 mm': ['spool_v1-1'],
        'extrusion drilling jigs 2020 / 2040 / 2040-70 / 2040-66-86': ['drilling-jigs-2020-2040-32532'],
    }
    have = {m['slug'] for m in models}
    for k, v in fams.items():
        out.append('- **%s**: %s' % (k, ', '.join(s for s in v if s in have)))
    (root / 'PAIRINGS.md').write_text('\n'.join(out) + '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(Path.home() / 'mech-app/incoming'))
    ap.add_argument('--scan', default=str(Path.home() / 'mech-app/incoming/feature_scan.json'))
    a = ap.parse_args()
    root = Path(a.root)
    models = load(root, a.scan)
    write(models, root)
    (root / 'PAIRINGS.json').write_text(json.dumps(models, indent=1, default=list) + '\n')
    print(len(models), 'models ->', root / 'INDEX.md', root / 'PAIRINGS.md')


if __name__ == '__main__':
    main()
