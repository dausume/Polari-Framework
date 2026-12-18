"""
@module islemesh.islemesh_catalog

Catalog seed + install-plan logic for the general isle app store
(handoff §20.1/§20.3). The catalog is BROWSABLE ROWS; installation
runs on the host (`isle store install`), so this module only
produces the PLAN — the ordered host commands an install would run
— never executes docker itself (the mover-on-host discipline).

Entries model the two PROVEN variants: mesh-apps (the
`isle app deploy` pipeline) and polari-apps (the shared-shell
launcher .deb). One kind → one install-plan builder.

@consumers
  - islemesh.islemesh_api (/api/islemesh/catalog*)
  - polari-cli / isle store (reads the plan, runs it on the host)
  - islemesh.islemesh_selftest
"""

#: Seed listings — the apps the arc has actually stood up, so the
#: store shows a real catalog from day one (never seeded is_mock).
SEED_CATALOG = [
    {
        'name': 'sample', 'title': 'Sample Mesh App',
        'description': 'Optional Mesh App for testing container hosting and Isle routing. Not required for normal Isle operation.',
        'kind': 'mesh-app', 'source_ref': 'isle-sample-app-sample:latest',
        'service': 'sample', 'port': 5000, 'category': 'demo', 'source': 'official',
    },
    {
        'name': 'polari', 'title': 'Polari (launcher)',
        'description': 'A DOOR, not a deployment: installs a '
                       'native desktop window onto the isle\'s '
                       'CORE polari instance (polari.isle). Runs '
                       'nothing new — what it opens, and which '
                       'modules that instance carries, is shown '
                       'under its running instances.',
        'kind': 'polari-app', 'source_ref': 'https://polari.isle',
        'provides_engine': '', 'category': 'platform',
        'source': 'official',
    },
    {
        'name': 'whoami', 'title': 'whoami (demo)',
        'description': 'A tiny HTTP echo — the arbitrary-compose '
                       'app that proves any container becomes an '
                       '.isle app.',
        'kind': 'mesh-app', 'source_ref': 'traefik/whoami:latest',
        'service': 'whoami', 'port': 80, 'category': 'demo',
        'source': 'official',
    },
    {
        'name': 'polari-instance', 'title': 'Polari (new instance)',
        'description': 'Deploy Polari frontend and backend instances together or independently. The Isle needs at least one of each; usually one frontend serves multiple backends. Modules run on backends.',
        'kind': 'polari-instance',
        'source_ref': 'prf-backend:staging + prf-frontend:staging',
        'category': 'platform', 'source': 'official',
    },
    {
        'name': 'odoo', 'title': 'Odoo (business ops)',
        'description': 'Odoo ERP deployed to the isle and wired as '
                       'a Polari business-ops ENGINE automatically.',
        'kind': 'mesh-app', 'source_ref': 'odoo:16',
        'service': 'odoo', 'port': 8069,
        'provides_engine': 'business-ops', 'category': 'engine',
        'source': 'official',
    },
    # sep-4 (decision 9): every compute engine gets its own tile —
    # deploying one binds consumers automatically via the
    # EngineProviderBinding row (the msci/cad _BINDERS).
    {
        'name': 'msci-engines',
        'title': 'Materials-science engines (DFT / FEM)',
        'description': 'The compiled-extension science worker '
                       '(pyscf, pymatgen, sfepy, scikit-fem) as an '
                       'isle app; every Polari instance\'s '
                       'materials seams resolve it automatically '
                       'once deployed. Data page: /engines/msci.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.msci-engines.yml',
        'service': 'prf-msci-engines', 'port': 9500,
        'provides_engine': 'msci', 'category': 'engine',
        'source': 'official',
    },
    {
        'name': 'cad-engines',
        'title': 'CAD engines (trimesh / FreeCAD)',
        'description': 'The mesh/CAD worker (trimesh + optional '
                       'FreeCAD/OpenCASCADE) as an isle app; '
                       'mathshapes seams resolve it automatically '
                       'once deployed. Data page: /engines/cad.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.cad-engines.yml',
        'service': 'prf-cad-engines', 'port': 9600,
        'provides_engine': 'cad', 'category': 'engine',
        'source': 'official',
    },
    {
        # storage migration (STORAGE-MIGRATION-CONTRACT.md, Isle-Mesh): the app that SERVES a migrated dataset read-only. Its versioned
        # release (isle-cli/releases/isle-content-host: release.json + docker-compose.yml + nginx.conf) is published by `isle store publish`
        # into isle-catalog-releases.json; this row is the catalog entry that release attaches to (without it the release is unreachable:
        # GET /api/islemesh/catalog/isle-content-host answered 404 after release 86, defect 2).
        'name': 'isle-content-host',
        'title': 'Isle content host (migrated dataset, read-only)',
        'description': 'Serves a storage dataset that was migrated off the core, read-only over HTTP (nginx), from the device that now holds it; '
                       'the storage cutover points the dataset\'s address here. Its health path is /.well-known/isle-storage/current.',
        'kind': 'mesh-app',
        'source_ref': 'isle-cli/releases/isle-content-host (versioned release: release.json, docker-compose.yml, nginx.conf)',
        'service': 'content', 'port': 80,
        'category': 'infrastructure',   # = release.json (isle-content-host 2026.11.1); the store groups by it
        'source': 'official',
    },
    # The two storage apps of the isle (STORAGE_ROLES_PLAN.md 9.13 + 9.15). Same reason as above: each has a versioned release in
    # isle-cli/releases/<name> that `isle store publish` attaches to this row; without it `isle store install <name>` finds no
    # catalog entry (seen on pol-core 2026-11-27 after the registry release was published).
    {
        'name': 'registry',
        'title': 'Image registry (the isle\'s container images)',
        'description': 'A plain Docker registry at registry.isle, no sign-in: every device of the isle pushes to it and pulls from it. Its images '
                       'live in the storage slot images (role registry) on the partition the device binds; it is never started without it.',
        'kind': 'mesh-app',
        'source_ref': 'isle-cli/releases/registry (versioned release: release.json, docker-compose.yml)',
        'service': 'registry', 'port': 5000,
        'category': 'infrastructure',   # = release.json (registry 2026.11.1)
        'source': 'official',
    },
    {
        'name': 'file-store',
        'title': 'File store (one store on one partition)',
        'description': 'The stock SeaweedFS file store as one process on one partition, with its S3 door; its files live in the storage slot '
                       'files (role blob) on the partition the device binds; it is never started without it.',
        'kind': 'mesh-app',
        'source_ref': 'isle-cli/releases/file-store (versioned release: release.json, docker-compose.yml)',
        'service': 'store', 'port': 8333,
        'category': 'infrastructure',   # = release.json (file-store 2026.11.1)
        'source': 'official',
    },
    # ti-3a: the hardware engine workers (slice of TEST_ISLE_PLAN) — deploying one binds its
    # consumer through the EngineProviderBinding row, key = provides_engine.
    {
        'name': 'board-engines',
        'title': 'Board engines (AVR twins)',
        'description': 'The board worker: avr-gcc/avr-libc, avrdude and the simavr twin harness (polari-avr-twin) behind one JSON API, plus per-session twin ports 9832-9863; the board module resolves it once deployed.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.board-engines.yml',
        'service': 'board-engines', 'port': 9830,
        'provides_engine': 'board', 'category': 'engine',
        'source': 'official',
    },
    {
        'name': 'formal-engines',
        'title': 'Formal engines (CBMC)',
        'description': 'The firmware formal and static worker: CBMC bounded model checking and cppcheck (plus Frama-C/Mthread per its compose header) behind one JSON API; firmware faults resolve it once deployed.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.formal-engines.yml',
        'service': 'formal-engines', 'port': 9840,
        'provides_engine': 'formal', 'category': 'engine',
        'source': 'official',
    },
    {
        'name': 'esp-engines',
        'title': 'ESP engines (ESP-IDF + QEMU ESP32-C3)',
        'description': 'The QEMU-based ESP32-C3 worker: ESP-IDF build, esptool and Espressif\'s QEMU fork (-machine esp32c3) behind the board engines\' JSON API; the board module resolves it once deployed.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.esp-engines.yml',
        'service': 'esp-engines', 'port': 9850,
        'provides_engine': 'esp', 'category': 'engine',
        'source': 'official',
    },
    {
        'name': 'pcb-engines',
        'title': 'PCB engines (KiCad)',
        'description': 'The PCB worker: KiCad 9 headless kicad-cli (ERC, DRC, netlist/BOM/Gerber/drill/STEP exports) behind one JSON API; the pcb module resolves it once deployed.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.pcb-engines.yml',
        'service': 'pcb-engines', 'port': 9860,
        'provides_engine': 'pcb', 'category': 'engine',
        'source': 'official',
    },
    {   # osc-5 (OSCILLOSCOPE_PLAN.md §3f): the oscilloscope emulator worker — an emulated DHO804 another node reaches by address + port like a real one
        'name': 'scope-engines',
        'title': 'Scope engines (oscilloscope emulator)',
        'description': 'The oscilloscope EMULATOR worker: the DHO804 emulator of the instruments module behind one JSON control API (:9880) and five raw SCPI '
                       'sockets (:5555-:5559, one per emulated instrument), so an isle node reaches an emulated scope exactly as it would a real one; the '
                       'instruments module resolves it once deployed (SCOPE_ENGINES_URL, else this binding, else in-process).',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.scope-engines.yml',
        'service': 'scope-engines', 'port': 9880,
        'provides_engine': 'scope', 'category': 'engine',
        'source': 'official',
    },
    {
        'name': 'baybe-engines',
        'title': 'BayBE engines (experiment optimization)',
        'description': 'The BayBE worker: Bayesian optimization of experiments on a pinned CPU PyTorch behind one JSON API (the next batch of experiments for a campaign); the experiment_optimization module resolves it once deployed.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.baybe-engines.yml',
        'service': 'baybe-engines', 'port': 9890,
        'provides_engine': 'baybe', 'category': 'engine',
        'source': 'official',
    },
    {
        'name': 'bridge-engines',
        'title': 'Bridge engines (hosted firmware bridge)',
        'description': 'The hosted firmware bridge worker (a detached JVM per hosted bridge); the grpcbridge module resolves it once deployed.',
        'kind': 'mesh-app',
        'source_ref': 'docker-compose.hw-engines.yml',
        'service': 'bridge-engines', 'port': 9870,
        'provides_engine': 'bridge', 'category': 'engine',
        'source': 'official',
    },
]


def polari_app_options(app_rows, shell_rows, taken_names):
    """sep-3 (§43, decision 7): PolariAppDefinition rows PROJECTED
    into the store as OPTIONS — derived at read time, never persisted
    catalog rows, so app counts can balloon without the catalog
    growing state. Markers: standard (seeded), defined_at (this core
    holds the isle-level definitions), converted (a scope=app
    AppShellDefinition exists) + its shell name. Launcher debs
    MATERIALIZE at install time — options, not shelved artifacts.
    Pure function; rows may be objects or dicts via getattr."""
    def field(row, name, default=''):
        return getattr(row, name, default)
    shells_by_app = {}
    for s in shell_rows:
        if field(s, 'scope') == 'app' and field(s, 'app_name'):
            shells_by_app.setdefault(field(s, 'app_name'),
                                     field(s, 'name'))
    options = []
    for a in app_rows:
        name = field(a, 'name')
        if not name or name in taken_names:
            continue
        try:
            import json as _json
            modules = _json.loads(field(a, 'modules_json', '[]')
                                  or '[]')
        except ValueError:
            modules = []
        shell = shells_by_app.get(name, '')
        options.append({
            'name': name,
            'title': field(a, 'title'),
            'description': field(a, 'use_case')
            or field(a, 'description'),
            'kind': 'polari-app-option',
            'category': 'polari-app',
            'derived': True,
            'standard': bool(field(a, 'is_prior', False)),
            'defined_at': 'isle-core',
            'converted': bool(shell),
            'shell': shell,
            'modules': modules,
            'source': 'derived',
        })
    options.sort(key=lambda o: o['name'])
    return options


def ai_tool_options(tool_rows, taken_names):
    """ai-2 (decision 1): AiToolDefinition rows PROJECTED into the
    store as the DEDICATED AI section — derived at read time (the
    sep-3 pattern: rows stay in appstore, the section derives; never
    persisted catalog rows). Every entry states its hosting kind and
    sovereignty facts (decision 6) plus a linkage summary; the full
    readiness join lives on /api/appstore/ai-tools. Pure function;
    rows may be objects or dicts."""
    import json as _json

    def field(row, name, default=''):
        if isinstance(row, dict):
            return row.get(name, default)
        return getattr(row, name, default)
    options = []
    for t in tool_rows:
        name = field(t, 'name')
        if (not name or name in taken_names
                or not field(t, 'published', True)):
            continue
        try:
            linkages = _json.loads(field(t, 'linkages_json', '[]')
                                   or '[]')
        except ValueError:
            linkages = []
        options.append({
            'name': name,
            'title': field(t, 'title'),
            'description': field(t, 'description'),
            'kind': 'ai-tool',
            'category': 'ai',
            'derived': True,
            'hosting': field(t, 'hosting'),
            'api_family': field(t, 'api_family'),
            'provider_name': field(t, 'provider_name'),
            'internet_required': bool(field(t, 'internet_required',
                                            False)),
            'data_leaves_isle': bool(field(t, 'data_leaves_isle',
                                           False)),
            'source_ref': field(t, 'source_ref'),
            'linkages': [{'kind': l.get('kind', ''),
                          'status': l.get('status', '')}
                         for l in linkages],
            'detail': '/api/appstore/ai-tools/%s' % name,
            'source': 'derived',
        })
    options.sort(key=lambda o: o['name'])
    return options


def ai_tool_install_plan(option):
    """ai-2: the install path per HOSTING KIND. built-in → nothing;
    remote-intermediary → the /ai/providers binding flow (the
    credential is entered by a HUMAN — never through an AI channel,
    never into git); local-hosted → the isle app deploy whose
    --engine declaration the ai-3 binder wires automatically."""
    hosting = option.get('hosting', '')
    name = option.get('name', '')
    provider = option.get('provider_name', '')
    if hosting == 'built-in':
        return {'ok': True, 'steps': [],
                'note': 'built in — always available, nothing to '
                        'install'}
    if hosting == 'remote-intermediary':
        return {'ok': True, 'steps': [
            'POST /ai/providers {"action": "select", '
            '"provider": "%s"}' % provider,
            'POST /ai/providers {"action": "set_auth", '
            '"provider": "%s", "secret": <entered by a human — '
            'never via the AI channel, never into git>}' % provider,
            'POST /ai/providers {"action": "validate", '
            '"provider": "%s"}' % provider,
        ], 'note': 'a thin binding to a remote server over the '
                   'internet — installing = selecting + '
                   'authenticating the provider; data leaves the '
                   'isle (privacy-filter recommended upstream)'}
    if hosting == 'local-hosted':
        image = option.get('source_ref', '')
        return {'ok': True, 'steps': [
            'isle app deploy %s --image %s --service %s '
            '--port 8080 --engine reasoning' % (name, image, name),
        ], 'note': 'deploys %s as an .isle app; the reasoning '
                   'binder auto-wires every polari instance\'s '
                   'assistant to it (ai-3), no redeploy' % name}
    return {'ok': False, 'steps': [],
            'note': 'unknown hosting kind %r' % hosting}


def option_install_plan(option):
    """The convert/install path for one derived app option — ONE
    command either way (`pol apps shell <name>` is idempotent: row
    reused when it exists, registration re-emitted, deb rebuilt)."""
    name = option.get('name', '')
    steps = ['pol apps shell %s' % name]
    if option.get('converted'):
        note = ('launcher row exists (%s) — re-emits the '
                'registration and rebuilds the deb at install time'
                % option.get('shell', ''))
    else:
        note = ('creates the scope=app AppShellDefinition row, '
                'emits the registration, and builds the launcher '
                'deb AT INSTALL TIME (options, never a shelf of '
                'pre-built artifacts)')
    return {'ok': True, 'steps': steps, 'note': note}


def modules_of(row):
    """The MODULES a polari instance runs, from its schema-tolerant
    modes strings ('modules:a,b,c'). [] when unreported."""
    for mode in (row.get('modes') or []):
        m = str(mode)
        if m.startswith('modules:'):
            return sorted(x for x in m[len('modules:'):].split(',')
                          if x)
    return []


def instances_of(app_rows, entry_name):
    """Running INSTANCES of one catalog entry across the isle, from
    per-device app rows (each: name / device_name / domain /
    is_mock). Matches the entry's name or a duplicate suffix
    ('whoami', 'whoami-2', ...). Duplicates are DELIBERATE —
    scaling is a genuine need (polari itself) — this is the
    tracking half: how many, on which devices. Pure function."""
    import re
    pattern = re.compile(r'^%s(-\d+)*$' % re.escape(entry_name))
    door_of = re.compile(r'^(%s(?:-\d+)*)--([a-z0-9][a-z0-9-]{0,30})$' % re.escape(entry_name))
    doors = {}   # (app, device) -> [{name, domain}]: a store release's doors, registered as <app>--<door> (isle app deploy --door)
    for row in app_rows:
        m = door_of.match(row.get('name', ''))
        if m and not row.get('is_mock'):
            doors.setdefault((m.group(1), row.get('device_name', '')), []).append(
                {'name': m.group(2), 'domain': row.get('domain', '')})
    found = []
    for row in app_rows:
        if row.get('is_mock'):
            continue
        app_name = row.get('name', '')
        if pattern.match(app_name):
            inst = {'app': app_name,
                    'device': row.get('device_name', ''),
                    'domain': row.get('domain', ''),
                    'modules': modules_of(row)}
            mine = doors.get((app_name, inst['device']))
            if mine:   # a door is part of its app's instance (the core publishes its name too), never another instance
                inst['doors'] = sorted(mine, key=lambda d: d['name'])
            found.append(inst)
    found.sort(key=lambda i: (i['app'], i['device']))
    return found


def resolve_app_placement(app_name, modules_needed, instances):
    """The APP-PLACEMENT RESOLVER (Dustin): a polari-app is a MODULE
    COLLECTION; installing it means ENSURING every module is live on
    SOME instance across the isle (one or several — the app works
    either way). Pure: given the app's modules and the current
    placement, return what's satisfied, what's missing, and a PLAN
    (isle verbs the human runs — propose-then-apply).

    instances: [{name, device, modules:[...]}, ...] (deployed polari
    instances; the core is name 'polari').
    """
    placed = {}  # module -> [instance names that carry it]
    for inst in instances:
        for m in (inst.get('modules') or []):
            placed.setdefault(m, []).append(inst.get('name', ''))

    satisfied, missing = [], []
    for m in modules_needed:
        if placed.get(m):
            satisfied.append({'module': m, 'instances': placed[m]})
        else:
            missing.append(m)

    # target for the missing ones: prefer a DEPLOYED instance that
    # already carries some of this app's modules (co-locate), else
    # the deployed instance with the fewest modules (spread load),
    # else suggest a new instance. The core is a valid host too.
    deployed = [i for i in instances]
    plan = []
    if missing:
        best = None
        if deployed:
            def score(i):
                mods = set(i.get('modules') or [])
                return (-len(mods & set(modules_needed)),
                        len(mods))
            best = sorted(deployed, key=score)[0].get('name', '')
        for m in (missing if best else ()):
            plan.append({
                'action': 'add-module', 'module': m,
                'target': best,
                'cmd': 'isle polari module add %s --to %s'
                       % (m, best)})
        if not best:
            # no instance to add to: ONE new instance that carries all of
            # them (the verb takes the list), never an instance per module
            plan.append({
                'action': 'deploy-instance', 'module': ', '.join(missing),
                'modules': list(missing), 'target': '(new)',
                'cmd': 'isle polari instance deploy --modules %s'
                       % ','.join(missing)})
    return {
        'app': app_name,
        'modules_needed': list(modules_needed),
        'satisfied': satisfied,
        'missing': missing,
        'complete': not missing,
        'plan': plan,
    }


def install_plan(entry):
    """Build the ordered host commands to install one entry (a dict
    of its fields). Returns {'ok', 'steps': [cmd,...], 'note'} — the
    isle CLI runs `steps` on the host. No side effects here."""
    kind = entry.get('kind', '')
    name = entry.get('name', '')
    ref = entry.get('source_ref', '')
    if kind == 'mesh-app':
        # A source checkout reference is provenance, not an installable release.
        # Publication writes only verified immutable manifest descriptors here.
        import json, os, re
        from pathlib import Path
        from urllib.parse import urlsplit
        try:
            db = os.environ.get('DATABASE_PATH')
            if not db:
                raise ValueError('No release publication directory')
            index = Path(db).parent / 'isle-catalog-releases.json'
            release = json.loads(index.read_text())[name]
            url = urlsplit(release['url'])
            if (url.scheme != 'https' or not (url.hostname or '').endswith('.isle')
                    or url.username or url.password or url.fragment
                    or not re.fullmatch('[a-f0-9]{64}', release['sha256'])
                    or type(release['size']) is not int or not 0 < release['size'] <= 2*1024*1024):
                raise ValueError('Invalid published descriptor')
        except (OSError, ValueError, KeyError, TypeError):
            return {'ok': False, 'steps': [], 'note':
                    'A verified versioned release has not been published for this app.'}
        return {'ok': True, 'protocol': 1, 'release': release,
                'steps': ['isle store require-protocol 1'],
                'note': 'The shared store operation resolves and verifies this release, then deploys it locally.'}
    if kind == 'polari-app':
        # ONE command: build + install a native launcher sharing the
        # one polari-shell-core runtime (feels native, §32). The
        # verb ensures the shared core first.
        title = entry.get('title', name)
        return {'ok': True, 'steps': [
            'isle shell launcher --name %s --title %r --url %s '
            '--install' % (name, title, ref),
        ], 'note': 'installs %s as a NATIVE-feeling app (shares '
                   'polari-shell-core)' % title}
    if kind == 'polari-instance':
        # a NEW polari instance deployed as a mesh-app on THIS
        # device (the topology-manipulation-as-install seam): the
        # verb auto-names it (polari-2, ...), pulls prf images from
        # the mesh registry if absent, registers <name>.isle +
        # api.<name>.isle behind the local agent.
        return {'ok': True, 'steps': [
            'isle polari instance deploy --modules islemesh',
        ], 'note': 'deploys a NEW polari instance (backend + '
                   'frontend) behind THIS device\'s agent — add '
                   '--name/--modules to customize'}
    if kind == 'isle-vpn':
        # vpn-1: the ten Isle Link / Isle Bridge listings — the vpn
        # module owns the plan; absent module = honest refusal.
        try:
            from vpn.vpn_catalog import vpn_install_plan
        except ImportError:
            return {'ok': False, 'steps': [],
                    'note': 'isle-vpn listings need the vpn module '
                            '(pol modules get vpn)'}
        return vpn_install_plan(entry)
    if kind == 'hardware-app':
        if entry.get('realization') == 'bridge':
            return {'ok': False, 'steps': [], 'note': 'Hardware Bridge Apps require a Hardware Shell App and proven device bridging; automatic setup is not yet available. No VM is required.'}
        # hw-app-1: a KVM guest. The isle renders nothing itself — it asks
        # Polari for the domain XML + UCI profile rendered from the rows
        # (/api/hardwareapps/render/<name>) and drives libvirt through
        # `isle vm` (the router's own machinery, generalised — isle-core's
        # half; NOTES-FROM-POL-CORE.md 2026-09-08). Refused without the
        # hardware tier (libvirt/KVM on this device).
        return {'ok': True, 'requires_tier': 'hardware', 'steps': [
            'isle vm define %s --from-polari' % name,
            'isle vm start %s' % name,
            'isle vm status %s' % name,
        ], 'note': 'hardware-app: a KVM guest rendered from Polari rows; needs agent.tier=hardware '
                   '(libvirt/KVM on this device) and the guest image %s' % (entry.get('vm_image_ref') or '(unset)')}
    if kind == 'hardware-extension-app':
        host = entry.get('extends', '')
        if not host:
            return {'ok': False, 'steps': [], 'note': 'hardware-extension-app %r names no hardware app to extend' % name}
        return {'ok': True, 'requires_tier': 'hardware', 'steps': [
            'isle vm status %s' % host,
            'isle vm extend %s --with %s' % (host, name),
        ], 'note': 'hardware-extension-app: functionality pushed INTO the running hardware app %r '
                   '(its guest must be up); refused when the host app is not installed' % host}
    if kind == 'polari-module':
        # a polari module installed into the local instance via the
        # module .deb (mac-8) or, until the deb repo lands, the
        # topology assign path.
        mod = ref or name
        return {'ok': True, 'steps': [
            'isle module install %s' % mod,
        ], 'note': 'installs the %s polari module' % mod}
    return {'ok': False, 'steps': [],
            'note': 'unknown catalog kind %r' % kind}


def resolve_worker_engines(engines, catalog=None, bindings=None):
    """ea-0 (ELECTRONICS_APP_PLAN.md §1): a manifest's `kind: worker` engines → the catalog tiles that provide them.
    Per engine: the tile row must exist, be a mesh-app, and `provides_engine` the engine's name (the binder's key, so
    deploying the tile writes the EngineProviderBinding row that wires the consumer). `bindings` = {engine: url} from
    live EngineProviderBinding rows when the caller has them (None = not asked; the result says `bound: None`).
    Returns one dict per engine in declared order: {name, tile, placement, ok, refusal, url, port, deploy, deploy_note,
    binding, bound, bound_url}. `deploy` is the first step of the tile's install plan: empty until a verified release
    of the tile is published (install_plan, 2026-11-04), and `deploy_note` then says so. No side effects."""
    by_name = {e['name']: e for e in (catalog if catalog is not None else SEED_CATALOG)}
    out = []
    for e in engines or []:
        name, tile = e.get('name', ''), e.get('tile', '')
        row = by_name.get(tile)
        refusal = ''
        if row is None:
            refusal = 'tile %r is not in the isle catalog' % tile
        elif row.get('kind') != 'mesh-app':
            refusal = 'tile %r is a %s, not a mesh-app worker' % (tile, row.get('kind'))
        elif row.get('provides_engine') != name:
            refusal = 'tile %r provides engine %r, not %r' % (tile, row.get('provides_engine') or '(none)', name)
        ok = not refusal
        bound_url = (bindings or {}).get(name, '') if bindings is not None else None
        plan = install_plan(row) if ok else {}
        out.append({
            'name': name, 'tile': tile, 'placement': e.get('placement', 'any-member'),
            'ok': ok, 'refusal': refusal,
            'url': 'https://%s.isle' % tile if ok else '',
            'port': row.get('port') if ok else None,
            'deploy': (plan.get('steps') or [''])[0],
            'deploy_note': plan.get('note', ''),
            'binding': {'class': 'EngineProviderBinding', 'name': name} if ok else None,
            'bound': (bool(bound_url) if bindings is not None else None),
            'bound_url': bound_url or '',
        })
    return out

# These deployed workers implement Polari runtime services. Their transport
# remains mesh-app for the existing deploy engine; their management owner is Polari.
POLARI_RUNTIME_COMPONENTS = frozenset({
    'board-engines','bridge-engines','cad-engines','esp-engines','formal-engines',
    'msci-engines','pcb-engines','scope-engines','cnt-engines','dask',
})
KVM_CATALOG_APPS = frozenset({'isle-guestnet','isle-relay','voron-printer'})

def management_metadata(name, kind):
    return {'management_system': 'polari' if kind == 'mesh-app' and name in POLARI_RUNTIME_COMPONENTS else 'isle'}
