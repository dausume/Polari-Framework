"""Sort David Malawey's GrabCAD snapshot zips (~/Downloads/<slug>.snapshot.N.zip) into categories, pin them and
convert every STEP/STL to FreeCAD via grabcad_fetch.fetch (offline metadata when GrabCAD refuses).

  python3 grabcad_organize.py [--downloads ~/Downloads] [--out ~/mech-app/incoming/grabcad] [--only slug ...]

Writes <out>/<category>/<slug>/{source,freecad,PROVENANCE.json} and <out>/INDEX.json + INDEX.md.
Downloads are only read, never moved.
"""
import argparse
import glob
import json
import os
import time
from pathlib import Path

from grabcad_fetch import fetch

# category -> {slug: why (from the model's own notes / part names)}
CATEGORIES = {
    'wheels-and-casters': {
        'caster-76mm-1': 'office-chair peg caster + printed bracket on a 3030 corner (M6 drop-in, M8 tapped end)',
        'caster-lever-1': 'sprung caster suspension: pivot, slider, bushings, spring, M8, on extrusion',
        'roller-bracket-64mm-1': 'printed bracket for a 64 mm roller (inline-skate size) wheel',
        'skatewheel-1': 'skate wheel models (80 mm + variant b)',
        'wheel-mod-152mm-1': '152 mm (6 in) wheel module with pulley + spacer; walker wheel',
        'discweight-1': 'disc + tab "disc_brake_assy" - braking/weight disc (purpose to confirm)',
    },
    'electronics-mounting': {
        'dinbracket-1': 'holds DIN rail on horizontal 3030, slides, clamps regardless of DIN hole alignment',
        'dinend-1': 'mates horizontal DIN rail to vertical 3030, covers DIN sharp ends',
        'dinflat-1': 'rigid DIN rail support on 3030 or a flat surface',
        'skibracket-1': 'DIN-rail bracket carrying a breakout board (M2.5 heat-set inserts)',
        'multi-grip-1': 'parametric multi-mount: breadboard, multimeter, servo, DIN, hinge',
        'scuttle-robot-v3-0-1': 'SCUTTLE v3 robot: battery pack, motor driver, encoder, I2C, camera, DIN, wheels',
    },
    'bearings-and-rotation': {
        'hub_0-1': '608 press-fit flanged hub (handy-box mount, M5)',
        'hub_m6-1': '606 bearing hub, M6 holes with nut pockets',
        'bearing_x-1': 'printed bearing variant',
        'openspin-1': 'openSpin printed ball bearing with flange/collar',
        'turntable-28': 'lazy-susan turntable, 10 mm steel balls, carries a standing adult',
        'spindle-75': 'mower-deck spindle (6204-class bearing data, pulley, 7/16-20)',
        'pulley_gt2-1': 'GT2 pulley + two-pulley belt-length simulator (HTML)',
        'spool_v1-1': 'drill-driven wire/tape spool: driver + 54/60/84 mm discs',
    },
    'extrusion-joints-and-frame': {
        'corner20-1': 'printed 2020 corner, 2 x M6 into tapped ends (weaker than cast)',
        'corner30-1': 'printed 3030 corner',
        'interlock-7': 'joins two extrusions, ~80 lb pull-out tested, ~6 mm thick',
        'tee-joint-5': 'tee joint for extrusion',
        'clamp-526': 'beam clamp / grip (compared against McMaster 3027T87)',
        'foot30-1': 'M8 leveling foot on horizontal 3030',
        'foot30b-1': 'M8 leveling foot on vertical 3030',
        'handle30-1': 'carry handle for 3030, 2 x M6x12',
        'web_v1-1': 'printed truss web/gusset (with a NASA truss study PDF)',
        'tubeclamp-1': 'tube clamp (two variants)',
    },
    'motors-and-drives': {
        'stepper-motor-plate-3030-extrusion-for-scuttle-1': 'NEMA 23 stepper plate on 3030 (M5 inserts, M6 T-slot)',
        'stepper-motor-bracket-for-3030-extrusion-scuttle-1': 'NEMA 23 stepper bracket on 3030 (M5x12, M6x16)',
    },
    'hinges-and-pivots': {
        'hinge30-1': 'side-mount 3030 hinge (M6) + end-mount hingeEnd30, 10 mm pin',
        'hingerod20-1': '2020 hinge for ~9.5 mm fiberglass rods, 6 mm pin',
        'hingerod30-1': '3030 rod hinge',
        'hingeround-1': 'round hinge with stops (stahp parts)',
        'pivotbeam-1': 'pivoting beam on extrusion',
        'ball_link-1': 'parametric ball link (ball joint)',
        'hingerod-1': 'rod hinge set: straight, 2020 and 90-degree versions',
    },
    'racks-and-storage': {
        'dowelmount-1': 'dowel/fiberglass-rod mount for racks and towel racks (rod + cedar data)',
        'cap-43': 'threaded cap with seal (OpenJar family)',
    },
    'jigs-and-tools': {
        'mandrel_v1-1': 'conduit bending mandrel (with conduit data)',
        'scuttle-wrench-v2-1': 'printed SCUTTLE assembly wrench',
    },
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--downloads', default=str(Path.home() / 'Downloads'))
    ap.add_argument('--out', default=str(Path.home() / 'mech-app/incoming/grabcad'))
    ap.add_argument('--only', nargs='*')
    a = ap.parse_args()
    out = Path(a.out)
    index, missing = [], []
    for cat, models in CATEGORIES.items():
        for slug, why in models.items():
            if a.only and slug not in a.only:
                continue
            zips = sorted(glob.glob(os.path.join(a.downloads, slug + '.snapshot.*.zip')))
            if not zips:
                missing.append(slug)
                continue
            time.sleep(3)                                    # be gentle: GrabCAD rate-limits the API
            r = fetch(slug, out, zpath=Path(zips[-1]), category=cat)
            conv = r['freecad']
            index.append(dict(category=cat, slug=slug, why=why, zip=os.path.basename(zips[-1]),
                              url='https://grabcad.com/library/' + slug, files=len(r['files']),
                              converted=sum(c['ok'] for c in conv), failed=[c['input'] for c in conv if not c['ok']],
                              solids={c['input']: c.get('solids') for c in conv if c['ok']},
                              bbox_mm={c['input']: c.get('bbox_mm') for c in conv if c['ok']}))
            print('%-28s %-24s %d/%d converted' % (cat, slug, index[-1]['converted'], len(conv)), flush=True)
    known = {s for m in CATEGORIES.values() for s in m}
    extra = sorted({Path(z).name.split('.snapshot')[0] for z in glob.glob(os.path.join(a.downloads, '*.snapshot.*.zip'))}
                   - known)
    (out / 'INDEX.json').write_text(json.dumps(dict(models=index, not_downloaded=missing, uncategorised=extra),
                                               indent=1) + '\n')
    lines = ['# David Malawey GrabCAD models, by category', '',
             'Source zips: ~/Downloads/<slug>.snapshot.N.zip (read only). Licence: unstated on GrabCAD; author calls '
             'them free and open; openSpin/openLab repos are MIT - confirm before redistribution.', '']
    for cat in CATEGORIES:
        rows = [m for m in index if m['category'] == cat]
        if not rows:
            continue
        lines += ['## ' + cat, '', '| model | what | FreeCAD files | size (first converted file, mm) |', '|---|---|---|---|']
        for m in rows:
            first = next(iter(m['bbox_mm'].values()), None)
            lines.append('| [%s](%s) | %s | %d ok%s | %s |' % (
                m['slug'], m['url'], m['why'], m['converted'],
                (', failed: ' + ', '.join(m['failed'])) if m['failed'] else '',
                ' x '.join('%g' % v for v in first) if first else '-'))
        lines.append('')
    if extra:
        lines += ['Uncategorised zips: ' + ', '.join(extra), '']
    (out / 'INDEX.md').write_text('\n'.join(lines))
    print('index ->', out / 'INDEX.md', '| missing:', missing, '| uncategorised:', extra)


if __name__ == '__main__':
    main()
