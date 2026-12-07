"""slicers_selftest — the two slicers as Polari commands them: the settings each gets from the rows, the preset flattening, the container command, the refusals. No container is started here (the `run` is a stand-in)."""
import io
import json
import sys
import tarfile
from types import SimpleNamespace as NS

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('\033[0;32mPASS\033[0m' if cond else '\033[0;31mFAIL\033[0m', label, extra if not cond else ''))


#: a vendor bundle in small: abstract parents in *stars*, a preset inheriting two parents (the later one wins)
BUNDLE = """[vendor]
name = Fixture
[printer:*common*]
gcode_flavor = marlin
retract_length = 1
start_gcode = G28
[printer:*big*]
bed_shape = 0x0,250x0,250x210,0x210
max_print_height = 210
retract_length = 2
[printer:Fixture One 0.4 nozzle]
inherits = *common*; *big*
nozzle_diameter = 0.4
printer_model = ONE
default_print_profile = 0.20mm NORMAL
[print:*base*]
layer_height = 0.3
fill_density = 15%
compatible_printers_condition = printer_model=="ONE"
[print:0.20mm NORMAL]
inherits = *base*
layer_height = 0.2
[filament:Plain PLA]
temperature = 210
first_layer_temperature = 215
bed_temperature = 60
filament_vendor_id = x
"""


def main():
    from kirimoto.kirimoto_basis import (KIRIMOTO_RUNNER_IMAGE, PRUSASLICER_IMAGE, VORON_KIRI_DEVICE, SEED_SLICER_PROFILES,
                                         SEED_SLICER_INSTANCES)
    from printing_suite.printing_suite_basis import SEED_PRINT_PROFILES
    from printing_suite.custom import slicers
    from printing_suite.custom.slicers import SlicerRefused

    profiles = {p['name']: p for p in SEED_SLICER_PROFILES}
    check('each slicer has an instance row and an image', {i['name'] for i in SEED_SLICER_INSTANCES} == set(slicers.SLICERS)
          and slicers.images() == {'kirimoto': KIRIMOTO_RUNNER_IMAGE, 'prusaslicer': PRUSASLICER_IMAGE})
    check('every seeded SlicerProfile is named <printer>@<slicer>', all(slicers.slicer_of(p['name']) and p['name'] == '%s@%s' % (p['printer'], slicers.slicer_of(p['name'])) for p in SEED_SLICER_PROFILES))
    check('every seeded PrintProfile has the SlicerProfile of its printer and slicer', all('%s@%s' % (p['printer'], p['slicer']) in profiles for p in SEED_PRINT_PROFILES),
          [p['name'] for p in SEED_PRINT_PROFILES if '%s@%s' % (p['printer'], p['slicer']) not in profiles])
    prusa = [p for p in SEED_SLICER_PROFILES if p['name'].endswith('@prusaslicer')]
    check('every PrusaSlicer profile names its vendor bundle and three presets', len(prusa) >= 5 and all(
        all(json.loads(p['device_json']).get(k) for k in ('bundle', 'printer', 'print', 'filament')) for p in prusa))
    check('the Voron 2.4 is sliced as the direct-drive machine it is (the bundle\'s plain V2 preset is the bowden one)', 'afterburner' in json.loads(profiles['voron-2.4-350@prusaslicer']['device_json'])['printer'])
    rows = [NS(**p) for p in SEED_SLICER_PROFILES] + [NS(name='old-row', printer='old-printer')]
    check('the profile of a printer is picked by slicer; a row from before the name carried the slicer still serves',
          slicers.pick_slicer_profile(rows, 'voron-2.4-350', 'prusaslicer').name == 'voron-2.4-350@prusaslicer'
          and slicers.pick_slicer_profile(rows, 'voron-2.4-350', 'kirimoto').name == 'voron-2.4-350@kirimoto'
          and slicers.pick_slicer_profile(rows, 'old-printer', 'kirimoto').name == 'old-row'
          and slicers.pick_slicer_profile(rows, 'prusa-mk3s', 'kirimoto') is None)

    # ---- Kiri:Moto: settings in its own names
    voron_print = next(p for p in SEED_PRINT_PROFILES if p['name'] == 'pla-generic@voron-2.4-350')
    device, process = slicers.kiri_settings(voron_print, profiles['voron-2.4-350@kirimoto'])
    check('Kiri:Moto device from the Voron rows: bed 350 x 350 x 310, a 0.4 nozzle', (device['bedWidth'], device['bedDepth'], device['maxHeight']) == (350.0, 350.0, 310.0)
          and device['extruders'][0]['extNozzle'] == 0.4, device)
    check('the Voron row gives Kiri:Moto the printer\'s start and end macros and filament as steps (M83)', device['gcodePre'] == VORON_KIRI_DEVICE['gcodePre']
          and any('print_start' in line and '{temp}' in line and '{bed_temp}' in line for line in device['gcodePre']) and 'M83' in device['gcodePre']
          and device['gcodePost'] == ['print_end'], device.get('gcodePre'))
    check('Kiri:Moto process from the PrintProfile: 0.2 mm layers, 210 / 60 C, 20 % infill, fan 255', (process['sliceHeight'], process['outputTemp'], process['outputBedTemp'],
          process['sliceFillSparse'], process['outputFanSpeed'], process['outputRetractDist']) == (0.2, 210.0, 60.0, 0.2, 255, 0.5), process)
    own = dict(profiles['voron-2.4-350@kirimoto'], device_json=json.dumps({'gcodePre': ['MY_START', 'M83'], 'bedWidth': 300}), process_json='{"sliceShells": 4}')
    device, process = slicers.kiri_settings(dict(voron_print, layer_mm=0, nozzle_temp_c=0), own)
    check('the SlicerProfile\'s own device_json and process_json win; a PrintProfile number of 0 sets nothing', device['gcodePre'] == ['MY_START', 'M83'] and device['bedWidth'] == 300
          and process['sliceShells'] == 4 and 'sliceHeight' not in process and 'outputTemp' not in process, (device, process))
    try:
        slicers.kiri_settings(voron_print, {'printer': 'x', 'gcode_flavor': 'unheard-of', 'device_json': '{}'})
        refused = ''
    except SlicerRefused as e:
        refused = str(e)
    check('a printer with no start code is refused (a file that never heats is not a print)', 'start code' in refused, refused)

    # ---- PrusaSlicer: presets flattened, then the rows
    flat = slicers.flatten_presets(slicers.read_bundle(BUNDLE), 'Fixture One 0.4 nozzle', '0.20mm NORMAL', 'Plain PLA')
    check('presets are flattened with what they inherit: the later parent wins, the preset wins over its parents', flat['retract_length'] == '2' and flat['layer_height'] == '0.2'
          and flat['fill_density'] == '15%' and flat['start_gcode'] == 'G28' and flat['temperature'] == '210', flat)
    check('keys that only pick presets in the slicer\'s window are left out', not [k for k in flat if k in ('inherits', 'default_print_profile', 'compatible_printers_condition', 'filament_vendor_id')])
    sp = {'printer': 'fixture', 'bed_z_mm': 200.0, 'device_json': json.dumps({'bundle': 'Fixture', 'printer': 'Fixture One 0.4 nozzle', 'print': '0.20mm NORMAL', 'filament': 'Plain PLA'}),
          'process_json': '{"perimeters": 3, "seam_position": "rear"}'}
    config = dict(line.split(' = ', 1) for line in slicers.prusa_config(BUNDLE, {'layer_mm': 0.15, 'nozzle_temp_c': 0, 'bed_temp_c': 65.0, 'infill_pct': 30.0, 'retraction_mm': 0}, sp).splitlines()[1:])
    check('the PrintProfile sets layer, bed temperature and infill; 0 leaves the preset\'s value (210 C, retraction 2)', (config['layer_height'], config['bed_temperature'],
          config['first_layer_bed_temperature'], config['fill_density'], config['temperature'], config['retract_length']) == ('0.15', '65', '65', '30%', '210', '2'), config)
    check('the SlicerProfile sets the height limit and its own overrides; the file is asked for as plain text', (config['max_print_height'], config['perimeters'], config['seam_position'],
          config['binary_gcode']) == ('200', '3', 'rear', '0'), config)
    refusals = []
    for bad in ({'device_json': '{"bundle": "Fixture", "printer": "Fixture One 0.4 nozzle"}'}, {'device_json': json.dumps({'bundle': 'Fixture', 'printer': 'nope', 'print': '0.20mm NORMAL', 'filament': 'Plain PLA'})},
                {'device_json': 'not json'}):
        try:
            slicers.prusa_config(BUNDLE, {}, bad)
            refusals.append('')
        except SlicerRefused as e:
            refusals.append(str(e))
    check('missing preset names, an unknown preset and broken JSON are each refused with words', 'does not name' in refusals[0] and 'no printer preset' in refusals[1] and 'not JSON' in refusals[2], refusals)

    # ---- the container: nothing shared with it, no network, limits
    for name, command in (('Kiri:Moto', slicers.kiri_command('img')), ('PrusaSlicer', slicers.prusa_command('img'))):
        check('%s runs in a throwaway container with no network, limits, and no shared folder' % name, command[:4] == ['docker', 'run', '--rm', '-i'] and command[command.index('--network') + 1] == 'none'
              and '--memory' in command and '--cpus' in command and '-v' not in command and '--privileged' not in command, command)
    seen = {}

    def fake(command, **kw):
        if command[1] == 'image':
            return NS(returncode=0 if command[-1] == PRUSASLICER_IMAGE else 1, stdout=b'', stderr=b'')
        if command[-2] == 'cat':
            seen['bundle'] = command[-1]
            return NS(returncode=0, stdout=BUNDLE.encode(), stderr=b'')
        seen['image'] = command[command.index('sh') - 1]
        seen['files'] = {m.name: tarfile.open(fileobj=io.BytesIO(kw['input'])).extractfile(m).read() for m in tarfile.open(fileobj=io.BytesIO(kw['input'])).getmembers()}
        return NS(returncode=0, stdout=b'; generated by PrusaSlicer 2.9.2\n' + b'G1 X1 E1\n' * 40, stderr=b'')

    check('ready() says which slicer images are on the host', slicers.ready(fake) == {'kirimoto': False, 'prusaslicer': True})
    slicers._bundles.clear()
    gcode = slicers.slice_model(b'solid x\nendsolid x\n', {'slicer': 'prusaslicer', 'layer_mm': 0.2}, sp, fake)
    check('the PrintProfile\'s slicer is the one commanded: model and flat config go in, the file comes out', gcode.startswith(b'; generated by PrusaSlicer') and seen['image'] == PRUSASLICER_IMAGE
          and sorted(seen['files']) == ['config.ini', 'model.stl'] and b'layer_height = 0.2' in seen['files']['config.ini'] and seen['bundle'].endswith('/Fixture.ini'), seen.get('image'))
    seen.clear()
    slicers.slice_model(b'solid x\nendsolid x\n', dict(voron_print), profiles['voron-2.4-350@kirimoto'], fake)
    check('Kiri:Moto gets the model and two settings files', seen.get('image') == KIRIMOTO_RUNNER_IMAGE and sorted(seen['files']) == ['device.json', 'model.stl', 'process.json']
          and json.loads(seen['files']['device.json'])['bedWidth'] == 350.0, seen.get('image'))
    words = []
    for profile, run in (({'slicer': 'cura'}, fake), ({'slicer': 'prusaslicer'}, lambda c, **k: NS(returncode=1, stdout=b'', stderr=b'first line\nthe model is empty\n'))):
        try:
            slicers._bundles[(PRUSASLICER_IMAGE, 'Fixture')] = BUNDLE
            slicers.slice_model(b'solid', profile, sp, run)
            words.append('')
        except SlicerRefused as e:
            words.append(str(e))
    check('an unknown slicer and a slicer that fails are refused with the slicer\'s own last words', 'no slicer' in words[0] and 'the model is empty' in words[1] and 'exit 1' in words[1], words)
    try:
        slicers.bundle_text('../../etc/passwd', fake)
        bad = ''
    except SlicerRefused as e:
        bad = str(e)
    check('a bundle name is a plain name, never a path', 'vendor bundle' in bad)

    from printing_suite.custom.gcode_reader import read_gcode
    s = slicers.summary(read_gcode('; generated by PrusaSlicer 2.9.2\nM83\n;LAYER_CHANGE\n;Z:0.2\n;HEIGHT:0.2\n;TYPE:Perimeter\nG1 X10 E0.5 F600\n; filament used [mm] = 0.50\n'))
    check('the summary a step record carries: slicer, layers, filament, kinds', (s['slicer'], s['slicerVersion'], s['layers'], s['filamentMm'], s['reportedFilamentMm'], s['kinds']) == ('PrusaSlicer', '2.9.2', 1, 0.5, 0.5, ['Perimeter']), s)
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
