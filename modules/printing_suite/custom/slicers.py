"""
@module printing_suite.custom.slicers

The slicers Polari can command, with no person and no screen: a model (STL) and two rows go in, a sliced file (G-code)
comes out, and `gcode_reader.read_gcode` turns that file back into data.

  slicer         image                              how it is commanded
  kirimoto       kirimoto_basis.KIRIMOTO_RUNNER_IMAGE   upstream's engine API, in the browser engine Kiri:Moto ships
                                                    (kirimoto/custom/runner/kiri_run.js); settings are Kiri:Moto's own names
  prusaslicer    kirimoto_basis.PRUSASLICER_IMAGE    its command line (`prusa-slicer --export-gcode --load <config>`);
                                                    the config is three presets of a vendor bundle the image ships,
                                                    flattened here, then the overrides

The two rows are a `PrintProfile` (how this material prints on this printer: layer, temperatures, infill, retraction)
and a `SlicerProfile` named `<printer>@<slicer>` (the printer as that slicer knows it: `device_json` holds Kiri:Moto
device settings, or the names of the PrusaSlicer presets; `process_json` holds overrides in the slicer's own names).
A PrintProfile number of 0 means "leave what the slicer's own profile says".

Each slice is one throwaway container with no network and a memory and CPU limit (knobs POLARI_SLICER_MEMORY,
POLARI_SLICER_CPUS, POLARI_SLICER_LIMIT_S). The model goes in and the file comes out through the container's standard
input and output, so no folder is shared with it: this works the same from the host and from a backend that only has
the docker socket. Where docker or the image is absent the slicer is "not ready" and a slice refuses with words.

Not mapped (said, not hidden): `PrintProfile.speed_mm_s` and `fan_pct` are not pushed into PrusaSlicer, whose presets
carry a speed per kind of line; set those through `process_json` in PrusaSlicer's own names.
"""
import io
import json
import os
import re
import subprocess
import tarfile

SLICERS = ('kirimoto', 'prusaslicer')
_BUNDLE_NAME = re.compile(r'^[A-Za-z0-9_]+$')
_SECTION = re.compile(r'^\[(.+)\]\s*$')
#: preset keys that select presets in the slicer's window and mean nothing in a flat config
_PRESET_ONLY = ('inherits', 'compatible_printers', 'compatible_printers_condition', 'compatible_prints', 'compatible_prints_condition',
                'renamed_from', 'default_print_profile', 'default_filament_profile', 'printer_model_id', 'filament_vendor_id')
_bundles = {}


class SlicerRefused(RuntimeError):
    """A slice that could not be made, with words a person can act on."""


def _knob(name, default):
    return os.environ.get(name, '') or default


def images():
    """{slicer: image name} — the images the two slicers run in."""
    from kirimoto.kirimoto_basis import KIRIMOTO_RUNNER_IMAGE, PRUSASLICER_IMAGE
    return {'kirimoto': KIRIMOTO_RUNNER_IMAGE, 'prusaslicer': PRUSASLICER_IMAGE}


def ready(run=subprocess.run):
    """{slicer: True/False} — whether its image is on this host (False everywhere when docker is absent)."""
    out = {}
    for slicer, image in images().items():
        try:
            out[slicer] = run(['docker', 'image', 'inspect', image], capture_output=True, timeout=10).returncode == 0
        except Exception:  # noqa: BLE001
            out[slicer] = False
    return out


def slicer_of(name):
    """The slicer a SlicerProfile is for, from its name `<printer>@<slicer>` ('' when the name does not say)."""
    tail = (name or '').rpartition('@')[2].lower()
    return tail if tail in SLICERS else ''


def pick_slicer_profile(rows, printer, slicer):
    """The SlicerProfile of a printer for a slicer: the row named `<printer>@<slicer>`, else the first row of the
    printer that is not another slicer's (rows from before the name carried the slicer)."""
    mine = [r for r in rows if getattr(r, 'printer', '') == printer]
    for r in mine:
        if slicer_of(getattr(r, 'name', '')) == slicer:
            return r
    return next((r for r in mine if slicer_of(getattr(r, 'name', '')) == ''), None)


def _json(text, what):
    try:
        value = json.loads(text or '{}')
    except ValueError as e:
        raise SlicerRefused('%s is not JSON: %s' % (what, e))
    if not isinstance(value, dict):
        raise SlicerRefused('%s must be a JSON object' % what)
    return value


# ---- Kiri:Moto ----------------------------------------------------------------------------------------------------
def kiri_settings(profile, slicer_profile):
    """(device, process) in Kiri:Moto's own setting names, from the two rows (as dicts)."""
    device = {}
    for key, name in (('bed_x_mm', 'bedWidth'), ('bed_y_mm', 'bedDepth'), ('bed_z_mm', 'maxHeight')):
        if slicer_profile.get(key):
            device[name] = slicer_profile[key]
    nozzle = profile.get('nozzle_mm') or slicer_profile.get('nozzle_mm')
    if nozzle:
        device['extruders'] = [{'extNozzle': nozzle, 'extFilament': 1.75, 'extOffsetX': 0, 'extOffsetY': 0}]
    device.update(_json(slicer_profile.get('device_json'), 'the SlicerProfile device_json'))
    if not device.get('gcodePre'):
        # Kiri:Moto's own default device has no start code at all: the file would neither home nor heat
        raise SlicerRefused('the SlicerProfile of printer %r has no start code for Kiri:Moto (device_json "gcodePre"): '
                            'a file that never homes or heats is not a print' % slicer_profile.get('printer', ''))
    process = {}
    if profile.get('layer_mm'):
        process['sliceHeight'] = process['firstSliceHeight'] = profile['layer_mm']
    for key, name in (('nozzle_temp_c', 'outputTemp'), ('bed_temp_c', 'outputBedTemp'), ('speed_mm_s', 'outputFeedrate'),
                      ('retraction_mm', 'outputRetractDist')):
        if profile.get(key):
            process[name] = profile[key]
    if profile.get('infill_pct'):
        process['sliceFillSparse'] = round(profile['infill_pct'] / 100.0, 4)
    if profile.get('fan_pct'):
        process['outputFanSpeed'] = int(round(min(100.0, profile['fan_pct']) * 255 / 100.0))
    process.update(_json(slicer_profile.get('process_json'), 'the SlicerProfile process_json'))
    return device, process


def kiri_command(image):
    script = ('mkdir -p /tmp/work && tar -xf - -C /tmp/work && cd /grid && '
              'xvfb-run -a node_modules/.bin/electron --no-sandbox /opt/polari/kiri_run.js /tmp/work/model.stl '
              '/tmp/work/device.json /tmp/work/process.json /tmp/work/out.gcode 1>&2 && cat /tmp/work/out.gcode')
    return _docker(image, script, ['--shm-size', '512m', '-e', 'KIRI_RUN_LIMIT_S=%s' % _knob('POLARI_SLICER_LIMIT_S', '900')])


def slice_with_kirimoto(stl_bytes, profile, slicer_profile, run=subprocess.run):
    device, process = kiri_settings(profile, slicer_profile)
    files = {'model.stl': stl_bytes, 'device.json': json.dumps(device).encode(), 'process.json': json.dumps(process).encode()}
    return _slice('kirimoto', kiri_command(images()['kirimoto']), files, run)


# ---- PrusaSlicer --------------------------------------------------------------------------------------------------
def read_bundle(text):
    """A vendor bundle as {section: {key: value}}; presets are sections `printer:NAME`, `print:NAME`, `filament:NAME`."""
    sections, name = {}, None
    for line in text.splitlines():
        m = _SECTION.match(line)
        if m:
            name = m.group(1)
            sections[name] = {}
            continue
        if name is None or not line.strip() or line.lstrip().startswith(('#', ';')) or '=' not in line:
            continue
        key, value = line.split('=', 1)
        sections[name][key.strip()] = value.strip()
    return sections


def _resolve(sections, kind, name, seen=()):
    key = '%s:%s' % (kind, name)
    if key not in sections:
        raise SlicerRefused('the vendor bundle has no %s preset %r' % (kind, name))
    if key in seen:
        raise SlicerRefused('the vendor bundle\'s presets inherit in a loop at %r' % key)
    out = {}
    for parent in [p.strip() for p in sections[key].get('inherits', '').split(';') if p.strip()]:
        out.update(_resolve(sections, kind, parent, seen + (key,)))
    out.update(sections[key])
    return out


def flatten_presets(sections, printer, print_preset, filament):
    """One flat config from three presets of a bundle, each with what it inherits (the printer's values win)."""
    flat = {}
    for kind, name in (('print', print_preset), ('filament', filament), ('printer', printer)):
        flat.update(_resolve(sections, kind, name))
    for key in _PRESET_ONLY:
        flat.pop(key, None)
    return flat


def prusa_overrides(profile, slicer_profile):
    """PrusaSlicer settings that the two rows set over the presets (a PrintProfile number of 0 sets nothing)."""
    over = {'binary_gcode': '0'}        # a plain text file, which every printer of the family and the reader take
    if profile.get('layer_mm'):
        over['layer_height'] = '%g' % profile['layer_mm']
    if profile.get('nozzle_temp_c'):
        over['temperature'] = over['first_layer_temperature'] = '%g' % profile['nozzle_temp_c']
    if profile.get('bed_temp_c'):
        over['bed_temperature'] = over['first_layer_bed_temperature'] = '%g' % profile['bed_temp_c']
    if profile.get('infill_pct'):
        over['fill_density'] = '%g%%' % profile['infill_pct']
    if profile.get('retraction_mm'):
        over['retract_length'] = '%g' % profile['retraction_mm']
    if slicer_profile.get('bed_z_mm'):
        over['max_print_height'] = '%g' % slicer_profile['bed_z_mm']
    for key, value in _json(slicer_profile.get('process_json'), 'the SlicerProfile process_json').items():
        over[str(key)] = value if isinstance(value, str) else json.dumps(value)
    return over


def prusa_config(bundle_text, profile, slicer_profile):
    """The flat config text PrusaSlicer loads: the three presets the SlicerProfile names, then the overrides."""
    names = _json(slicer_profile.get('device_json'), 'the SlicerProfile device_json')
    missing = [k for k in ('printer', 'print', 'filament') if not names.get(k)]
    if missing:
        raise SlicerRefused('the SlicerProfile device_json does not name the PrusaSlicer preset(s): %s' % ', '.join(missing))
    flat = flatten_presets(read_bundle(bundle_text), names['printer'], names['print'], names['filament'])
    flat.update(prusa_overrides(profile, slicer_profile))
    head = '# presets of the vendor bundle %s: printer %r, print %r, filament %r; then the overrides of the rows\n' % (
        names.get('bundle', ''), names['printer'], names['print'], names['filament'])
    return head + ''.join('%s = %s\n' % (k, flat[k]) for k in sorted(flat))


def bundle_text(bundle, run=subprocess.run):
    """A vendor bundle read out of the PrusaSlicer image (kept for the life of the process)."""
    if not _BUNDLE_NAME.match(bundle or ''):
        raise SlicerRefused('the SlicerProfile device_json names no vendor bundle (for instance "PrusaResearch" or "Voron")')
    image = images()['prusaslicer']
    if (image, bundle) not in _bundles:
        r = run(['docker', 'run', '--rm', '--network', 'none', '--memory', '256m', image, 'cat', '/usr/share/PrusaSlicer/profiles/%s.ini' % bundle],
                capture_output=True, timeout=120)
        if r.returncode != 0 or not r.stdout:
            raise SlicerRefused('the PrusaSlicer image has no vendor bundle %r' % bundle)
        _bundles[(image, bundle)] = r.stdout.decode('utf-8', 'replace')
    return _bundles[(image, bundle)]


def prusa_command(image):
    script = ('mkdir -p /tmp/work && tar -xf - -C /tmp/work && prusa-slicer --export-gcode --load /tmp/work/config.ini '
              '-o /tmp/work/out.gcode /tmp/work/model.stl 1>&2 && cat /tmp/work/out.gcode')
    return _docker(image, script, ['--user', '65534:65534', '-e', 'HOME=/tmp'])


def slice_with_prusaslicer(stl_bytes, profile, slicer_profile, run=subprocess.run):
    names = _json(slicer_profile.get('device_json'), 'the SlicerProfile device_json')
    config = prusa_config(bundle_text(names.get('bundle', ''), run), profile, slicer_profile)
    return _slice('prusaslicer', prusa_command(images()['prusaslicer']), {'model.stl': stl_bytes, 'config.ini': config.encode()}, run)


# ---- the one door ---------------------------------------------------------------------------------------------------
def _docker(image, script, extra):
    return (['docker', 'run', '--rm', '-i', '--network', 'none', '--memory', _knob('POLARI_SLICER_MEMORY', '3g'),
             '--cpus', _knob('POLARI_SLICER_CPUS', '2')] + list(extra) + [image, 'sh', '-c', script])


def _tar(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w') as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _slice(slicer, command, files, run):
    try:
        r = run(command, input=_tar(files), capture_output=True, timeout=int(_knob('POLARI_SLICER_LIMIT_S', '900')) + 120)
    except FileNotFoundError:
        raise SlicerRefused('docker is not on this host, so the %s container cannot run' % slicer)
    except subprocess.TimeoutExpired:
        raise SlicerRefused('%s gave no file within the time limit' % slicer)
    if r.returncode != 0 or len(r.stdout or b'') < 200:
        words = (r.stderr or b'').decode('utf-8', 'replace').strip().splitlines()[-6:]
        raise SlicerRefused('%s made no file (exit %s): %s' % (slicer, r.returncode, ' / '.join(w.strip()[:200] for w in words) or 'no words'))
    return r.stdout


RUNNERS = {'kirimoto': slice_with_kirimoto, 'prusaslicer': slice_with_prusaslicer}


def slice_model(stl_bytes, profile, slicer_profile, run=subprocess.run):
    """Slice with the slicer the PrintProfile names (`profile['slicer']`, kirimoto when it names none) → G-code bytes."""
    slicer = (profile.get('slicer') or 'kirimoto').lower()
    if slicer not in RUNNERS:
        raise SlicerRefused('no slicer %r (known: %s)' % (slicer, ', '.join(SLICERS)))
    if not stl_bytes:
        raise SlicerRefused('there is no model to slice')
    return RUNNERS[slicer](stl_bytes, profile, slicer_profile or {}, run)


def summary(read):
    """The few numbers of `read_gcode`'s result that a step record and a `GcodeArtifact` carry."""
    computed, reported = read.get('computed', {}), read.get('reported', {})
    return {'slicer': read.get('slicer', {}).get('name', ''), 'slicerVersion': read.get('slicer', {}).get('version', ''),
            'layers': computed.get('layers', 0), 'filamentMm': round(computed.get('filament_mm', 0.0), 2),
            'reportedFilamentMm': reported.get('filament_mm', 0.0), 'reportedSeconds': reported.get('seconds', 0),
            'secondsAtFeed': round(computed.get('seconds_at_feed', 0.0)), 'retractions': computed.get('retractions', 0),
            'boundsMm': computed.get('bounds_mm', {}), 'kinds': sorted(read.get('kinds', {})),
            'nozzleC': read.get('temperatures', {}).get('nozzle_c', []), 'bedC': read.get('temperatures', {}).get('bed_c', [])}
