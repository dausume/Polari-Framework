"""voron_capability_selftest — dma-6 / vtw-0: the Voron 0.2 printer row and the Voron machines as mech capability rows,
referenced by name. Counts by hand: 5 capabilities (Voron 0.2, Voron 2.4 x 3 sizes, SV08); limits 4 (V0.2: x, y, z,
nozzle) + 3 x 4 (2.4 sizes) + 4 + 3 (SV08: x, y, z, nozzle + pla, petg, abs) = 23, every one cited.

Run from polari-framework/:  PYTHONPATH=.:modules python3 -m voron.voron_capability_selftest
"""
import contextlib
import io
import sys
import types

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('\033[0;32mPASS\033[0m' if cond else '\033[0;31mFAIL\033[0m', label, extra if not cond else ''))


def main():
    from voron.voron_basis import PrinterDefinition, SEED_PRINTERS, SEED_PRINTER_BOARDS, VORON_SEED_PAIRS, PrinterBoard
    from voron.voron_capability_seed import SEED_VORON_CAPABILITIES, SEED_VORON_LIMITS, _ByName
    from voron.custom.printer_cfg import render_printer_cfg
    check('importing voron_basis does not import mech (rows reference it by name)',
          not any(k == 'mech' or k.startswith('mech.') for k in sys.modules))

    v0 = next((p for p in SEED_PRINTERS if p['model'] == 'voron-0'), None)
    check('a voron-0 printer seed exists: voron-0.2-120, 120 x 120 x 120, mode sim',
          v0 and v0['name'] == 'voron-0.2-120' and (v0['bed_x_mm'], v0['bed_y_mm'], v0['bed_z_mm']) == (120, 120, 120)
          and v0['mode'] == 'sim')
    check('the voron-2.4-350 seed is 350 x 350 x 310 (Z corrected from 340, Dustin 2026-11-28; first row)',
          SEED_PRINTERS[0]['name'] == 'voron-2.4-350' and SEED_PRINTERS[0]['bed_z_mm'] == 310)
    host = [PrinterBoard(**dict(b, printer='voron-0.2-120')) for b in SEED_PRINTER_BOARDS if b['role'] == 'host']
    cfg, ref = render_printer_cfg(PrinterDefinition(**v0), host)
    check('the voron-0 row renders a sim printer.cfg with the host MCU (no refusal)',
          not ref and 'kinematics: none' in cfg and '/tmp/klipper_host_mcu' in cfg, str(ref))

    caps, lims = SEED_VORON_CAPABILITIES, SEED_VORON_LIMITS
    check('5 capabilities: voron-0.2, voron-2.4 250 / 300 / 350, sovol-sv08',
          [c['name'] for c in caps] == ['voron-0.2-fdm', 'voron-2.4-250-fdm', 'voron-2.4-300-fdm', 'voron-2.4-350-fdm',
                                        'sovol-sv08-fdm'])
    check('4 + 3 x 4 + 4 + 3 = 23 limits', len(lims) == 23, str(len(lims)))
    env = {(l['capability_ref'], l['key']): l['value'] for l in lims if l['group'] == 'dimension'}
    check('envelopes: V0.2 120^3; 2.4 250x250x210, 300x300x260, 350x350x310; SV08 350x350x345',
          [env[(c, k)] for c in ('voron-0.2-fdm', 'voron-2.4-250-fdm', 'voron-2.4-300-fdm', 'voron-2.4-350-fdm',
                                 'sovol-sv08-fdm') for k in ('build_x', 'build_y', 'build_z')]
          == [120, 120, 120, 250, 250, 210, 300, 300, 260, 350, 350, 310, 350, 350, 345])
    cited = [l for l in lims if l['basis'] == 'cited' and l['source'].startswith('https://') and '(read 2026-11-28)' in l['source']]
    check('every voron limit is cited with a URL and the date read (23 / 23)', len(cited) == len(lims), str(len(cited)))
    check('only the SV08 states materials (pla, petg, abs); no tolerance rows anywhere',
          sorted(l['text_value'] for l in lims if l['group'] == 'material') == ['abs', 'petg', 'pla']
          and {l['capability_ref'] for l in lims if l['group'] == 'material'} == {'sovol-sv08-fdm'}
          and not any(l['group'] == 'tolerance' for l in lims))
    check('every limit names a capability that is seeded', {l['capability_ref'] for l in lims} == {c['name'] for c in caps})

    pairs = {n: (c, rows) for n, c, rows in VORON_SEED_PAIRS}
    check('the capability pairs ride VORON_SEED_PAIRS with by-name constructors',
          isinstance(pairs['ManufacturingCapability'][0], _ByName)
          and pairs['ManufacturingLimit'][0].ref == 'mech.mech_capability_basis:ManufacturingLimit')

    # the seed pass with mech ABSENT: the class is not registered, so the pair is skipped by name (never resolved)
    from moduleService.seed_upsert import upsert_seed_pairs
    bare = types.SimpleNamespace(objectTypingDict={'PrinterDefinition': object()}, objectTables={})
    with contextlib.redirect_stdout(io.StringIO()):
        rep = upsert_seed_pairs(bare, [p for p in VORON_SEED_PAIRS if p[0].startswith('Manufacturing')])
    check('mech not loaded: both capability pairs are skipped by the seed pass, nothing resolved',
          [r.get('skipped') for r in rep] == [True, True]
          and not any(k == 'mech' or k.startswith('mech.') for k in sys.modules), str(rep))

    # with mech present the by-name constructor builds mech's own rows
    try:
        cls = pairs['ManufacturingCapability'][0].resolve()
    except ImportError as e:
        print('   (mech not importable here: %s; by-name construction not exercised)' % e)
        cls = None
    if cls is not None:
        with contextlib.redirect_stdout(io.StringIO()):
            rows = [pairs['ManufacturingCapability'][0](**c) for c in caps] + \
                   [pairs['ManufacturingLimit'][0](**l) for l in lims]
        check('mech present: 5 + 23 = 28 rows construct as mech ManufacturingCapability / ManufacturingLimit',
              len(rows) == 28 and type(rows[0]).__name__ == 'ManufacturingCapability'
              and type(rows[-1]).__name__ == 'ManufacturingLimit')
        from mech.custom.capability_coverage import capability_coverage
        tables = {'ManufacturingCapability': {r.name: r for r in rows[:5]},
                  'ManufacturingLimit': {r.name: r for r in rows[5:]}}
        cov = capability_coverage(types.SimpleNamespace(objectTables=tables), capability='sovol-sv08-fdm')
        check('mech-capability-coverage over the SV08 rows: grade valid (every limit cited)',
              cov.get('ok') and cov.get('status') == 'valid', str(cov)[:300])
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
