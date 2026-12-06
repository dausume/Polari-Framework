"""
@module board.custom.board_engines

THE ENGINES SEAM of the board arc — the same ladder as computelod.custom.eda_engines (D-brd-1/2: engines chosen
dynamically per device kind), so a toolchain or flasher runs wherever the topology says and the module never assumes
a device. This file RESOLVES; custom/engine_run.py runs what it resolves (brd-1).

Resolution, per engine, honest at every rung:
  1. BOARD_ENGINES_URL set        → that worker, ALWAYS (unreachable or lacking the engine = REFUSAL; a declared
                                    worker never silently degrades to local)
  2. knob unset, binary local     → the binary on the PATH (or ~/.local/bin)
  3. the worker IMAGE local       → `docker run` of BOARD_ENGINES_IMAGE (default prf-board-engines:trixie,
                                    polari-rf-node/prf-board-engines/) on this device's docker (brd-1)
  4. nothing local                → the family's EngineProviderBinding row (an isle app deployed with
                                    `--engine board|esp`, ti-3a), else the topology's provider for module `board.engines` (LIVE candidates only)
  5. nothing                      → refusal naming the knob, the image, and the provider module
FLASHING adds a placement constraint (plan §2): it must run on the host holding the USB port — a remote worker is
refused for a flash, whatever the ladder says (a local binary or the local image with the port mapped are fine).

sc-3 (the ESP32-C3): engines come in FAMILIES, each with its own worker image, knob and provider — `avr` (the
paragraphs above: BOARD_ENGINES_URL, prf-board-engines:trixie, board.engines) and `esp` (ESP_ENGINES_URL,
ESP_ENGINES_IMAGE default prf-esp-engines:noble — polari-rf-node/prf-esp-engines/: ESP-IDF v5.5.5 + esptool + Espressif's
QEMU fork —, provider board.esp-engines). The ladder is the same per family; an engine resolves on its family's rungs.

`ENGINES` also carries each engine's KIND, which is RULE 2's vocabulary: microcontroller and hardware work is C,
Verilog or SystemVerilog only, so an engine is a c-compiler, an hdl-toolchain, a flasher, or a simulator — an Arduino
core, MicroPython or a VHDL flow has no kind here and fails the rule by construction.
"""
import json
import os
import shutil
import subprocess
import time

KNOB = 'BOARD_ENGINES_URL'
IMAGE_KNOB = 'BOARD_ENGINES_IMAGE'
DEFAULT_IMAGE = 'prf-board-engines:trixie'
LOCAL_IMAGE = 'local-image'
PROVIDER_MODULE = 'board.engines'
REMOTE = 'remote'
_ENGINE = 'board'
#: RULE 2: the only engine kinds the board arc admits
RULE2_KINDS = ('c-compiler', 'hdl-toolchain', 'flasher', 'simulator')
#: engine name → (binary, kind, licence note)
ENGINES = {
    'avr-gcc': ('avr-gcc', 'c-compiler', 'GPL-3.0+ with the runtime exception; avr-libc modified BSD'),
    'avr-objcopy': ('avr-objcopy', 'c-compiler', 'binutils, GPL-3.0+'),
    'avr-size': ('avr-size', 'c-compiler', 'binutils, GPL-3.0+'),
    'avrdude': ('avrdude', 'flasher', 'GPL-2.0 (github.com/avrdudes/avrdude)'),
    'simavr': ('simavr', 'simulator', 'GPL-3.0 (github.com/buserror/simavr)'),
    'avr-twin': ('polari-avr-twin', 'simulator', 'GPL-3.0 (links libsimavr; built in prf-board-engines — USART0↔TCP, ADC0 stimulus, PORTB5 trace)'),
    'riscv-gcc': ('riscv64-unknown-elf-gcc', 'c-compiler', 'Debian trixie gcc-riscv64-unknown-elf 14.2.0+19 (multilib rv32 / rv64, in prf-board-engines), '
                  'GPL-3.0+ with the runtime exception'),
    # 2026-12-06: the SPICE engine of the electrical checks. electrodevice.custom.spice_run asks for it here ONLY when the device has no ngspice of
    # its own (NGSPICE_BIN, the PATH, ~/tools), so a device that holds the engines image runs the net-current and circuit-state decks without one
    'ngspice': ('ngspice', 'simulator', 'Debian trixie ngspice 44.2+ds-1 (in prf-board-engines), BSD-3-Clause for ngspice itself; the package\'s '
                'copyright file lists the parts under other free licences'),
    'arm-gcc': ('arm-none-eabi-gcc', 'c-compiler', 'GPL-3.0+ with the runtime exception'),
    'esptool': ('esptool.py', 'flasher', 'GPL-2.0+'),
    # sc-3: the ESP32-C3 family (prf-esp-engines)
    'idf-build': ('polari-idf-build', 'c-compiler', 'ESP-IDF v5.5.5 Apache-2.0 (FreeRTOS inside: MIT) + riscv32-esp-elf-gcc 14.2.0 GPL-3.0+ with the runtime exception; '
                  'polari-idf-build = ours (project.tar → idf.py build → ELF, merged flash image, idf.py size)'),
    'c3-run': ('polari-c3-run', 'simulator', 'Espressif QEMU fork esp_develop_9.2.2_20260417, GPL-2.0-only (-machine esp32c3, -icount); polari-c3-run = ours'),
    'qemu-esp32c3': ('qemu-system-riscv32', 'simulator', 'GPL-2.0-only (github.com/espressif/qemu, -machine esp32c3)'),
    'riscv32-esp-elf-nm': ('riscv32-esp-elf-nm', 'c-compiler', 'binutils 2.43.1 (crosstool-NG esp-14.2.0), GPL-3.0+'),
    'dfu-util': ('dfu-util', 'flasher', 'GPL-2.0+'),
    'openocd': ('openocd', 'flasher', 'GPL-2.0+'),
    'wchisp': ('wchisp', 'flasher', 'open reimplementation; licence unverified (register §1 ch32v203)'),
    'wlink': ('wlink', 'flasher', 'MIT OR Apache-2.0 (register §1 ch32v003)'),
    'uf2-copy': ('cp', 'flasher', 'coreutils (a mass-storage copy)'),
    'dd': ('dd', 'flasher', 'coreutils (a mass-storage write)'),
    'openfpgaloader': ('openFPGALoader', 'flasher', 'Apache-2.0'),
    'change-gateware': ('ssh', 'flasher', 'runs change-gateware.sh ON the board over the USB network'),
    'yosys': ('yosys', 'hdl-toolchain', 'ISC'),
    'nextpnr-ice40': ('nextpnr-ice40', 'hdl-toolchain', 'ISC'),
    'libero': ('libero', 'hdl-toolchain', 'PROPRIETARY (Microchip Libero SoC, Silver licence) — an engine only, D-brd-2'),
}
#: the engines the board worker image carries (polari-rf-node/prf-board-engines/Dockerfile)
IMAGE_ENGINES = ('avr-gcc', 'avr-objcopy', 'avr-size', 'avrdude', 'simavr', 'avr-twin', 'riscv-gcc', 'ngspice')
#: sc-3: the families — each engine resolves on ITS family's knob, image and provider
ESP_IMAGE_ENGINES = ('idf-build', 'c3-run', 'qemu-esp32c3', 'esptool', 'riscv32-esp-elf-nm')
FAMILIES = {
    'avr': {'knob': KNOB, 'image_knob': IMAGE_KNOB, 'default_image': DEFAULT_IMAGE, 'provider': PROVIDER_MODULE, 'binding': 'board',
            'image_engines': IMAGE_ENGINES, 'compose': 'docker-compose.board-engines.yml'},
    'esp': {'knob': 'ESP_ENGINES_URL', 'image_knob': 'ESP_ENGINES_IMAGE', 'default_image': 'prf-esp-engines:noble',
            'provider': 'board.esp-engines', 'binding': 'esp', 'image_engines': ESP_IMAGE_ENGINES, 'compose': 'docker-compose.esp-engines.yml'},
}


def family(engine):
    return 'esp' if engine in ESP_IMAGE_ENGINES else 'avr'
_CAP_CACHE = {}
_CAP_TTL_S = 30.0
_IMG_CACHE = {}


def knob_url(fam='avr'):
    return os.environ.get(FAMILIES[fam]['knob'], '').rstrip('/')


def engine_kind(engine):
    return ENGINES.get(engine, ('', '', ''))[1]


def rule2_ok(engine):
    """RULE 2 for one engine name: known, and of a C / Verilog-SystemVerilog / flasher / simulator kind."""
    return engine_kind(engine) in RULE2_KINDS


def image_name(fam='avr'):
    f = FAMILIES[fam]
    return os.environ.get(f['image_knob'], '') or f['default_image']


def local_image(fam='avr'):
    """The worker image on THIS device's docker (id), or '' — cached like the capability probe."""
    img = image_name(fam)
    now = time.time()
    hit = _IMG_CACHE.get(img)
    if hit and now - hit[0] < _CAP_TTL_S:
        return hit[1]
    iid = ''
    if shutil.which('docker'):
        try:
            p = subprocess.run(['docker', 'image', 'inspect', img, '--format', '{{.Id}}'], capture_output=True, text=True, timeout=15)
            iid = p.stdout.strip() if p.returncode == 0 else ''
        except Exception:
            iid = ''
    _IMG_CACHE[img] = (now, iid)
    return iid


def binding_url_for(fam='avr'):
    """ti-3a: the EngineProviderBinding row for this family ('board' = avr, 'esp') — the row form of the knob, written by
    `isle app deploy --engine <key>`. Reuses topology.engine_metering.binding_url (what msci/cad use); '' when unbound."""
    try:
        from topology.engine_metering import binding_url
        return binding_url(FAMILIES[fam]['binding'])
    except Exception:
        return ''


def topology_url(fam='avr'):
    """The rung after the local ones: the family's isle-app binding row (ti-3a), else the topology provider. The knob stays
    the absolute first rule in resolve() — this is never reached when a knob is set."""
    bound = binding_url_for(fam)
    if bound:
        return bound
    try:
        from topology.provider_registry import resolve_provider
        resolved = resolve_provider(FAMILIES[fam]['provider'])
        if resolved.get('ok'):
            return resolved['url'].rstrip('/')
    except Exception:
        pass
    return ''


def remote_capability(url, timeout=5):
    now = time.time()
    cached = _CAP_CACHE.get(url)
    if cached and now - cached[0] < _CAP_TTL_S:
        return cached[1]
    cap = None
    try:
        from polariApiServer import outbound
        with outbound.http_request('engine', _ENGINE, 'GET', '%s/capability' % url, means='probe', timeout=timeout, lib='urllib') as response:
            cap = json.load(response)
    except Exception:
        cap = None
    _CAP_CACHE[url] = (now, cap)
    return cap


def _has(cap, engine):
    return bool(cap and (cap.get('engines') or {}).get(engine, {}).get('available'))


def local_binary(engine):
    b = ENGINES[engine][0]
    for cand in (shutil.which(b), os.path.expanduser('~/.local/bin/%s' % b)):
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def _refusal(engine, flash):
    tail = ' (flashing: a local binary or the image on the host holding the USB port)' if flash else ''
    fam = family(engine)
    f = FAMILIES[fam]
    return ('no %s: not on the PATH here, no %s image on this docker, no live %s provider — build the image '
            '(docker compose -f polari-rf-node/%s build), set %s, or `pol allocate %s <instance>`%s'
            % (engine, image_name(fam), f['provider'], f['compose'], f['knob'], f['provider'], tail))


def resolve(engine, flash=False):
    """{'how': 'remote'|'local-binary'|'local-image'|'refused', 'where', 'why', 'kind'} for ONE engine, on its family's
    rungs. flash=True adds the placement rule: only the host holding the USB port may flash."""
    if engine not in ENGINES:
        return {'how': 'refused', 'where': '', 'kind': '', 'why': 'unknown engine %r — one of %s' % (engine, sorted(ENGINES))}
    kind = engine_kind(engine)
    fam = family(engine)
    f = FAMILIES[fam]
    url = knob_url(fam)
    if url:
        if flash:
            return {'how': 'refused', 'where': url, 'kind': kind, 'why': '%s=%s names a worker, but flashing runs only on the host holding the USB port (plan §2) — unset it on that host or install %s there' % (f['knob'], url, engine)}
        cap = remote_capability(url)
        if cap is None:
            return {'how': 'refused', 'where': url, 'kind': kind, 'why': '%s=%s is set but the worker is unreachable — refusing (a declared worker never silently falls back to local)' % (f['knob'], url)}
        if not _has(cap, engine):
            return {'how': 'refused', 'where': url, 'kind': kind, 'why': '%s=%s reached but that worker lacks %s' % (f['knob'], url, engine)}
        return {'how': REMOTE, 'where': url, 'kind': kind, 'why': 'knob'}
    b = local_binary(engine)
    if b:
        return {'how': 'local-binary', 'where': b, 'kind': kind, 'why': 'on this device'}
    if engine in f['image_engines'] and local_image(fam):
        return {'how': LOCAL_IMAGE, 'where': image_name(fam), 'kind': kind, 'why': 'the %s image on this device (%s)' % ('board engines' if fam == 'avr' else 'esp engines', local_image(fam)[:19])}
    if not flash:
        url = topology_url(fam)
        if url and _has(remote_capability(url), engine):
            return {'how': REMOTE, 'where': url, 'kind': kind, 'why': 'topology provider %s' % f['provider']}
    return {'how': 'refused', 'where': '', 'kind': kind, 'why': _refusal(engine, flash)}


def _sessions_cap(cap):
    return bool(cap and (cap.get('sessions') or {}).get('available'))


#: c3g-3: the words of a sessions refusal, per family: the worker's name and the slice its image must hold
SESSION_WORKERS = {'avr': ('board-engines', 'sim-0'), 'esp': ('esp-engines', 'c3g-2')}


def resolve_sessions(fam='avr'):
    """sim-0/1: where twin SESSIONS can run -> {'how': 'remote'|'refused', 'where': worker url, 'why'}. A session is a WORKER-level door
    (a detached twin with a live control port, /sessions on the family's engines worker), so a local binary or a local image never serves it. Ladder:
    the family's knob (that worker, ALWAYS - one that cannot list sessions is a refusal, never a silent fallback) -> the family's binding row or
    topology provider when its worker lists sessions -> refusal in words. `fam`: avr (the UNO twin, BOARD_ENGINES_URL) or esp (the C3 twin, ESP_ENGINES_URL)."""
    knob, provider = FAMILIES[fam]['knob'], FAMILIES[fam]['provider']
    worker, since = SESSION_WORKERS[fam]
    url = knob_url(fam)
    if url:
        cap = remote_capability(url)
        if cap is None:
            return {'how': 'refused', 'where': url, 'why': '%s=%s is set but the worker is unreachable - refusing (a declared worker never silently falls back)' % (knob, url)}
        if not _sessions_cap(cap):
            return {'how': 'refused', 'where': url, 'why': '%s=%s reached, but that worker does not list sessions (an engines image older than %s - roll the '
                                                           '%s service onto the new image)' % (knob, url, since, worker)}
        return {'how': REMOTE, 'where': url, 'why': 'knob'}
    url = topology_url(fam)
    if url and _sessions_cap(remote_capability(url)):
        return {'how': REMOTE, 'where': url, 'why': 'topology provider %s' % provider}
    return {'how': 'refused', 'where': '', 'why': 'no worker lists twin sessions: set %s to a %s worker running the %s image, or `pol allocate %s <instance>`; '
                                                  'a session is a worker-level door, so a local binary or image cannot serve it' % (knob, worker, since, provider)}


def placement(engines=None):
    """Where each engine WOULD run, before any dispatch (GET /api/board/engines)."""
    names = list(engines or ENGINES)
    return {'knob': KNOB, 'knob_value': knob_url(), 'provider_module': PROVIDER_MODULE,
            'engines': {e: resolve(e) for e in names},
            'image': image_name(), 'image_present': bool(local_image()),
            'families': {k: {'knob': v['knob'], 'knob_value': knob_url(k), 'image': image_name(k), 'image_present': bool(local_image(k)),
                             'provider_module': v['provider']} for k, v in FAMILIES.items()},
            'ladder': ['%s (always, or refusal; never for a flash)' % KNOB, 'local binary', 'the local image %s (%s)' % (image_name(), IMAGE_KNOB),
                       'topology provider %s (live only; never for a flash)' % PROVIDER_MODULE, 'refusal'],
            'rule2_kinds': list(RULE2_KINDS)}
