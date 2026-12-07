"""kirimoto_selftest — the isle-app rows, the store row, the pin gate."""
import sys

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('\033[0;32mPASS\033[0m' if cond else '\033[0;31mFAIL\033[0m', label, extra if not cond else ''))


def main():
    from kirimoto.kirimoto_basis import KIRIMOTO_CLASSES, KIRIMOTO_UPSTREAM, SEED_KIRIMOTO_CATALOG, SEED_SLICER_PROFILES, SlicerProfile
    from kirimoto.custom.build_image import build_command
    from islemesh.islemesh_catalog import install_plan
    check('two row classes', len(KIRIMOTO_CLASSES) == 2)
    cmd, ref = build_command()
    pinned = KIRIMOTO_UPSTREAM['commit'] != '<PIN ME>'
    check('pinned upstream → docker build command with the sha', pinned and cmd and not ref and KIRIMOTO_UPSTREAM['commit'] in ' '.join(cmd))
    check('store row is a mesh-app (container), unpublished while unpinned', SEED_KIRIMOTO_CATALOG[0]['kind'] == 'mesh-app' and SEED_KIRIMOTO_CATALOG[0]['published'] == pinned)
    row = SEED_KIRIMOTO_CATALOG[0]
    check('store row names the image, the port and the domain the release is published from', row['source_ref'].startswith('polari/kirimoto:') and row['port'] == 8080 and row['domain'] == 'kirimoto.isle')
    import json, os, tempfile
    from pathlib import Path
    from unittest.mock import patch
    with tempfile.TemporaryDirectory() as directory:
        with patch.dict(os.environ, {'DATABASE_PATH': str(Path(directory) / 'db.sqlite')}):
            before = install_plan(row)
            Path(directory, 'isle-catalog-releases.json').write_text(json.dumps({'kirimoto': {'url': 'https://apt.isle/catalog/fixture/v1/manifest.json', 'sha256': 'a' * 64, 'size': 1024}}))
            after = install_plan(row)
    check('no install plan before a release of the slicer is published in the store', not before['ok'] and not before['steps'])
    check('with a published release the plan is the store\'s verified install', after['ok'] and after['steps'] == ['isle store require-protocol 1'])
    p = SlicerProfile(**SEED_SLICER_PROFILES[0])
    check('device profile derived from the seeded Voron bed, klipper flavour', p.bed_x_mm == 350.0 and p.gcode_flavor == 'klipper')
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
