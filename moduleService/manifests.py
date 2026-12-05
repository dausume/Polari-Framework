"""
@module moduleService.manifests

The Standardized Polari App manifest — `modules/<pkg>/polari-app.json`
(schema `polari-app/1`; AI-Notes/designs/STANDARD_POLARI_APP.md §2).

sap-1 (2026-09-08, his go: "make the polari-app.json entries so we can
have a standard format and ensure that concept wise we are consistent"):
ONE declaration per module, in the module, naming every concept file
(basis / api / endpoints / seed / page / engine / remote / catalog /
selftests / initialData) and everything the TEN hand-written core tables
currently hold for it (registry row, FEATURE_MODULES, FEATURE_REQUIRES,
FEATURE_IMPORT_BLOCKS, MODULE_ENDPOINT_CONSTRUCTORS, feature_derived,
seed pairs, page seeds, ENGINE_MAP).

Two directions, both here so they cannot drift:
  generate  — DERIVE a manifest from the tables + an AST scan of the
              package (the first, complete, consistent set; also the
              refresh path while the tables are still hand-written)
  conform   — REPORT what the manifest claims vs what the files contain
              vs what the tables say (never a gate; parity is sap-3)

    python3 -m moduleService.manifests generate [<module>...|--all]
    python3 -m moduleService.manifests conform  [<module>...|--all]
    python3 -m moduleService.manifests list
    python3 -m moduleService.manifests readme   [<module>...|--all]   first README.md from the manifest (never overwrites)

Nothing here imports a module's code: classification is by AST, so a
manifest can be generated for a module whose dependencies are absent.
"""
import ast
import json
import os
import re
import sys

SCHEMA = 'polari-app/1'
MANIFEST_NAME = 'polari-app.json'
CONCEPTS = ('objects', 'basis', 'api', 'endpoints', 'seed', 'page', 'catalog',
            'remote', 'selftests', 'custom', 'other')
#: app.kind (his rule 2026-09-08): a hardware KVM app is a KIND beside the
#: others — library (objects only), polari-app (pages/API inside a Polari
#: instance), isle-app (a container app deployed on the isle), hardware-app
#: (a QEMU/KVM guest owning hardware; POLARI_TREE_PLAN / STANDARD_POLARI_APP §3).
APP_KINDS = ('library', 'polari-app', 'isle-app', 'hardware-app', 'hardware-extension-app', 'suite-app', 'access-app')

#: D-ucd-2 (ruled 2026-10-07, UNO_CORE_DEMO_PLAN.md §5): a hardware-app's REQUIRED `app.realization` — ONE kind
#: beside the others, two REALIZATIONS: `kvm` (a QEMU/KVM guest owning hardware by passthrough — the original
#: reading) or `bridge` (a JavaFX app on the host binding to external hardware over USB/serial, owning no guest of
#: its own — the Polari Firmware Installer is the first). Person-facing names live in appstore.custom.app_forms.
#: kind_title (the one place a kind/realization pair is titled): "Hardware App (KVM)" / "Hardware Bridge App".
REALIZATIONS = ('kvm', 'bridge')

#: ea-0 (ELECTRONICS_APP_PLAN.md §1): `requires.engines[].kind` — `system` (a distro binary, probed on the host),
#: `python` (a pip distribution, probed), or `worker` (a mesh-app TILE in the isle catalog whose `provides_engine` is
#: the engine's name: the engine runs on the isle, reached at https://<tile>.isle through the EngineProviderBinding
#: row the islemesh binder writes on deploy). A worker MUST name its `tile`; `placement` is an optional hint the
#: targets door honours — with the USB boards, on any member, or on the core only.
ENGINE_KINDS = ('system', 'python', 'worker')
WORKER_PLACEMENTS = ('with-usb-boards', 'any-member', 'core-only')

#: ucd-2 (UNO_CORE_DEMO_PLAN.md §3): the OPTIONAL `parts` block a hardware-app's manifest may carry, naming the
#: no-code parts it composes (by class + name) so a readiness page — or any reader — can resolve them without
#: guessing. `polari_app` is the one entry with no single `class`: a Polari app component is a SolutionDefinition
#: PLUS a DisplayDefinition, named by `solution`/`display` instead.
PARTS_KEYS = ('firmware', 'bridge', 'polari_app', 'cross_domain', 'circuit', 'purpose', 'purpose_from_polari', 'purpose_from_button')   # ucd-light: the light test names two Purposes
PARTS_STR_FIELDS_MAX = 200

#: app.roles (his ask 2026-09-18): the ROLES this module's capability belongs to — plain Keycloak GROUP names
#: ('journalist', 'data-scientist', 'operators'). HAND-SET, like the security stanza: it survives regeneration
#: and nothing derives it. polariapps turns it into RoleAppBinding rows — every Polari-App carrying the module is
#: bound to the named roles, so a person holding one sees those apps first (custom/apps_roles.derive_bindings).
#: This is the FIRST HALF of the manifest `roles:` stanza designed in AI-Notes/designs/ROLE_GRANT_ROUTES_DESIGN.md
#: §6 — that stanza's second half (how somebody GETS INTO a role: approval, appointment, election, invitation,
#: a custom route handler) is designed, not built. A role name here is a group name, never a person.
ROLE_NAME_MAX = 64

#: app.flows (ct-7; CAUSAL_TRACE_OBJECT_FLOW_DESIGN.md §9): the object flows this module DECLARES — where its
#: rows GO, which classes ride, and in which direction. HAND-SET like `app.roles` and the security stanza:
#: nothing derives it, and a regeneration must never drop it. The `objects` security topology view (ct-5) draws
#: these as the `declared` half beside the `observed` edges of the causal map, and the difference between the two
#: IS the drift report. A module that declares nothing is never refused — an undeclared flow is a FINDING and dev
#: warns, never blocks (§17). `to` mirrors `polariApiServer.outbound.SYSTEM_KINDS` (the wrapper's own vocabulary,
#: which is what actually records a flow); the security selftest checks the two lists still agree, because a
#: manifest that may not name a kind the wrapper can record would make a real flow undeclarable.
FLOW_TARGETS = ('keycloak', 'odoo', 'livekit', 'reticulum', 'engine', 'provider', 'peer', 'self', 's3', 'mqtt',
                'profiler', 'other')
FLOW_DIRECTIONS = ('push', 'pull', 'both')
#: one declaration may name at most this many classes — the same ceiling `OutboundPolicy` keeps for the same
#: reason (a declaration is a statement about a capability, not a dump of the data model)
FLOW_CLASSES_MAX = 50


def engine_findings(engines):
    """ea-0: static rules for `requires.engines` — every entry names itself and a kind from ENGINE_KINDS; a worker
    names its catalog tile (+ an optional placement from WORKER_PLACEMENTS). Whether the tile EXISTS in the catalog
    is conform()'s question (it needs the islemesh module), not this one."""
    if engines is None:
        return []
    if not isinstance(engines, list):
        return ['requires.engines must be a list']
    out = []
    for i, e in enumerate(engines):
        if not isinstance(e, dict) or not isinstance(e.get('name'), str) or not e['name']:
            out.append('requires.engines[%d] needs a name' % i)
            continue
        kind = e.get('kind')
        if kind not in ENGINE_KINDS:
            out.append('requires.engines[%s].kind must be one of %s (got %r)' % (e['name'], ENGINE_KINDS, kind))
        elif kind == 'worker':
            if not isinstance(e.get('tile'), str) or not e['tile']:
                out.append('requires.engines[%s] is a worker: name the catalog tile that provides it (tile)' % e['name'])
            if 'placement' in e and e['placement'] not in WORKER_PLACEMENTS:
                out.append('requires.engines[%s].placement must be one of %s' % (e['name'], WORKER_PLACEMENTS))
        elif 'tile' in e or 'placement' in e:
            out.append('requires.engines[%s]: tile/placement belong to a worker engine, not kind %s' % (e['name'], kind))
    return out


def worker_engines(manifest):
    """ea-0: the manifest's worker engines, in declared order ([] when none)."""
    return [e for e in ((manifest or {}).get('requires') or {}).get('engines') or []
            if isinstance(e, dict) and e.get('kind') == 'worker']


def flow_findings(flows):
    """Findings for a manifest's OPTIONAL `app.flows` list ([] = fine, including absent) — design §9.

    One entry per declared flow: `{to, classes, direction}`, plus an optional `name` (the CONFIGURED system's
    name, when the module knows it) and an optional `why`. `to` is a system KIND, not a URL and not a host: a
    declaration says *this capability sends `MealEntry` to an Odoo*, and which Odoo is a deployment's business,
    not a manifest's. Absent is fine and is NOT a finding here — the finding is raised where a flow is actually
    observed with nothing declaring it (the `objects` view's drift report), because that is the first moment
    the silence is known to be wrong."""
    if flows is None:
        return []
    if not isinstance(flows, list):
        return ['app.flows must be a list of {to, classes, direction} objects (omit the key when there are none)']
    out = []
    seen = set()
    for flow in flows:
        if not isinstance(flow, dict):
            out.append('app.flows entries must be objects {to, classes, direction}, got %r' % (flow,))
            continue
        to = flow.get('to')
        if not isinstance(to, str) or to not in FLOW_TARGETS:
            out.append('app.flows `to` %r is not one of %s — the system KIND, never a URL or a host'
                       % (to, FLOW_TARGETS))
        direction = flow.get('direction', 'both')
        if direction not in FLOW_DIRECTIONS:
            out.append('app.flows `direction` %r is not one of %s' % (direction, FLOW_DIRECTIONS))
        name = flow.get('name', '')
        if not isinstance(name, str):
            out.append('app.flows `name` must be the configured system\'s name as a string, got %r' % (name,))
        elif '://' in name or '/' in name:
            out.append('app.flows `name` %r looks like a URL — a declaration names a CONFIGURED system, and a '
                       'URL can carry a credential' % (name,))
        classes = flow.get('classes', [])
        if not isinstance(classes, list):
            out.append('app.flows `classes` must be a list of class names (an empty list = a call that carries '
                       'no rows), got %r' % (classes,))
        else:
            if len(classes) > FLOW_CLASSES_MAX:
                out.append('app.flows declares %d classes for %r; %d is the most one flow may name'
                           % (len(classes), to, FLOW_CLASSES_MAX))
            for cls in classes:
                if not isinstance(cls, str) or not cls.strip():
                    out.append('app.flows `classes` entries must be non-empty class names, got %r' % (cls,))
                elif cls != cls.strip():
                    out.append('app.flows class %r has surrounding whitespace' % (cls,))
                elif not cls.replace('_', '').isalnum():
                    out.append('app.flows class %r is not a plain class name' % (cls,))
        key = (str(to), str(name), str(direction))
        if key in seen:
            out.append('app.flows declares %r twice (to=%r, name=%r, direction=%r) — merge the class lists'
                       % (key, to, name, direction))
        seen.add(key)
    return out


# sec-3: the security stanza vocabulary (mirrors os-security/render.py; conform refuses anything else)
SECURITY_PROFILES = ('web-app', 'worker', 'gateway', 'vpn-gateway', 'hardware-extension')
SECURITY_NETWORKS = ('isle', 'internet', 'none')
SECURITY_CAPS = ('NET_ADMIN', 'NET_BIND_SERVICE', 'CHOWN', 'SETUID', 'SETGID', 'DAC_READ_SEARCH')
SECURITY_DEFAULT = {'profile': 'web-app', 'writable': ['/data'], 'network': ['isle'], 'capabilities': [], 'devices': [], 'ports': [],
                    # ISLE_HARDENING_PLAN §17: the controls the app's DEV VARIANT relaxes to observe (warn, never deny) on a dev-posture instance
                    'devVariant': ['authz', 'content', 'trust-channel', 'certificate', 'peer-admission']}
DEV_VARIANT_CONTROLS = ('authz', 'content', 'browser', 'trust-channel', 'certificate', 'peer-admission', 'posture-relaxation', 'tier')


def role_findings(roles):
    """Findings for a manifest's OPTIONAL `app.roles` list ([] = fine, including absent).

    A role name is a Keycloak GROUP name: lower-case-ish, no slashes (a group PATH is not a role), no spaces,
    and never a person. Anything else is refused here rather than turning into a RoleAppBinding nobody can
    grant."""
    if roles is None:
        return []
    if not isinstance(roles, list):
        return ['app.roles must be a list of Keycloak group names (omit the key when there are none)']
    out = []
    seen = set()
    for role in roles:
        if not isinstance(role, str) or not role.strip():
            out.append('app.roles entries must be non-empty strings, got %r' % (role,))
            continue
        name = role.strip()
        if name != role:
            out.append('app.roles %r has surrounding whitespace' % (role,))
        if len(name) > ROLE_NAME_MAX:
            out.append('app.roles %r is longer than %d characters' % (name, ROLE_NAME_MAX))
        if '/' in name or ' ' in name:
            out.append('app.roles %r must be a plain group NAME (no slashes, no spaces) — a group path is not a role' % (name,))
        if '@' in name:
            out.append('app.roles %r looks like a person, not a role — roles are groups (his rule D18-1)' % (name,))
        if name.lower() in seen:
            out.append('app.roles names %r twice' % (name,))
        seen.add(name.lower())
    return out


#: app.owned (op-4; OWNER_DEFINED_PERMISSIONS_DESIGN.md §7): the classes this module opts in to OWNER-DEFINED
#: permissions, with the bounds the class sets. HAND-SET like `app.roles` and `app.flows`: nothing derives which
#: of a module's classes belong to the person who created the row, so a regeneration must never drop it.
#: Converged into `OwnedClassPolicy` rows on every read of the owner doors, NEVER overwriting a policy an
#: administrator set (`security.custom.security_owned_manifest`). The vocabulary mirrors the row class exactly,
#: and the security selftest checks the two lists still agree.
OWNED_VERBS = ('read', 'update', 'delete', 'events')
OWNED_TRANSFER = ('nobody', 'admin', 'owner')
OWNED_GRANTEE_KINDS = ('group', 'person')
#: a projection is a NAMED SUBSET of a class's columns, not a second data model
OWNED_FIELDS_MAX = 100
OWNED_BOOLS = ('enabled', 'owner_visible', 'owner_may_grant', 'anonymised')
OWNED_LISTS = ('owner_verbs', 'others_verbs', 'others_fields', 'grantable_verbs', 'grantee_kinds')
OWNED_KEYS = ('class', 'enabled', 'owner_field', 'frozen_when', 'transfer', 'notes') + OWNED_BOOLS + OWNED_LISTS


def owned_findings(owned):
    """Findings for a manifest's OPTIONAL `app.owned` list ([] = fine, including absent) — design §7.

    One entry per opted-in class: `{class, owner_verbs, others_verbs, others_fields, owner_visible,
    owner_may_grant, grantable_verbs, grantee_kinds, frozen_when, transfer, anonymised}` — the same keys as
    the row, plus `owner_field` (op-0's one addition: the column that already holds the person's `sub`) and a
    free-text `notes`. Absent is the normal case and is never a finding: owner-defined permissions are OPT-IN
    per class and object-defined stays the default for everything else.

    The refusals worth naming out loud:
      * `create` in any verb list — an instance has no owner until it exists, so creation is the class door's
        business (the same rule `set_policy` enforces at the admin door);
      * `anonymised` beside `owner_visible: true`, or beside a `transfer` other than `nobody` — a contradiction
        the runtime silently resolves in favour of the anonymity, so the manifest is told rather than surprised;
      * `owner_may_grant` with no `grantable_verbs` (a grant that can carry nothing) and `grantable_verbs`
        without `owner_may_grant` (bounds on a sharing the class forbids) — both are the author meaning one
        thing and writing the other."""
    if owned is None:
        return []
    if not isinstance(owned, list):
        return ['app.owned must be a list of {class, …} objects (omit the key when there are none)']
    out = []
    seen = set()
    for entry in owned:
        if not isinstance(entry, dict):
            out.append('app.owned entries must be objects {class, …}, got %r' % (entry,))
            continue
        cls = entry.get('class')
        if not isinstance(cls, str) or not cls.strip():
            out.append('app.owned `class` must be the opted-in class name, got %r' % (cls,))
            cls = ''
        elif cls != cls.strip():
            out.append('app.owned class %r has surrounding whitespace' % (cls,))
        elif not cls.replace('_', '').isalnum():
            out.append('app.owned class %r is not a plain class name' % (cls,))
        for key in entry:
            if key not in OWNED_KEYS:
                out.append('app.owned[%s] has no key %r (known: %s)' % (cls or '?', key, ', '.join(sorted(OWNED_KEYS))))
        for key in OWNED_BOOLS:
            if key in entry and not isinstance(entry[key], bool):
                out.append('app.owned[%s].%s must be true or false, got %r' % (cls or '?', key, entry[key]))
        for key in OWNED_LISTS:
            value = entry.get(key)
            if value is None:
                continue
            if not isinstance(value, list):
                out.append('app.owned[%s].%s must be a list, got %r' % (cls or '?', key, value))
                continue
            for item in value:
                if not isinstance(item, str) or not item.strip():
                    out.append('app.owned[%s].%s entries must be non-empty strings, got %r' % (cls or '?', key, item))
            if key in ('owner_verbs', 'others_verbs', 'grantable_verbs'):
                bad = [v for v in value if isinstance(v, str) and v not in OWNED_VERBS]
                if bad:
                    out.append('app.owned[%s].%s may only name %s (got %s)%s'
                               % (cls or '?', key, ', '.join(OWNED_VERBS), ', '.join(bad),
                                  ' — `create` is the class door\'s business: an instance has no owner until it '
                                  'exists' if 'create' in bad else ''))
            if key == 'grantee_kinds':
                bad = [v for v in value if isinstance(v, str) and v not in OWNED_GRANTEE_KINDS]
                if bad:
                    out.append('app.owned[%s].grantee_kinds may only name %s (got %s)'
                               % (cls or '?', ', '.join(OWNED_GRANTEE_KINDS), ', '.join(bad)))
            if key == 'others_fields' and len(value) > OWNED_FIELDS_MAX:
                out.append('app.owned[%s].others_fields names %d columns; %d is the most a projection may carry'
                           % (cls or '?', len(value), OWNED_FIELDS_MAX))
        transfer = entry.get('transfer', 'nobody')
        if transfer not in OWNED_TRANSFER:
            out.append('app.owned[%s].transfer %r is not one of %s' % (cls or '?', transfer, OWNED_TRANSFER))
        owner_field = entry.get('owner_field', 'owner')
        if not isinstance(owner_field, str) or not owner_field.replace('_', '').isalnum():
            out.append('app.owned[%s].owner_field %r must be the plain name of the column that holds the '
                       'owner\'s Keycloak sub' % (cls or '?', owner_field))
        frozen = entry.get('frozen_when')
        if frozen is not None:
            if isinstance(frozen, dict):
                if not frozen.get('class') or not frozen.get('field'):
                    out.append('app.owned[%s].frozen_when needs `class` and `field` (e.g. {"class": "VoteRecord", '
                               '"field": "state", "in": ["tallied", "certified"]})' % (cls or '?',))
                if sum(1 for k in ('in', 'eq', 'ne') if k in frozen) != 1:
                    out.append('app.owned[%s].frozen_when needs exactly one of `in`, `eq`, `ne`' % (cls or '?',))
                if 'in' in frozen and not isinstance(frozen['in'], list):
                    out.append('app.owned[%s].frozen_when `in` must be a list of values' % (cls or '?',))
            elif not isinstance(frozen, str):
                out.append('app.owned[%s].frozen_when must be the sentence form ("VoteRecord.state in (tallied, '
                           'certified) via vote_record_id") or the object form {class, field, in|eq|ne, via}, '
                           'got %r' % (cls or '?', frozen))
        if entry.get('anonymised'):
            if entry.get('owner_visible'):
                out.append('app.owned[%s] is anonymised AND owner_visible — anonymised IS owner_visible false '
                           'plus the broadcast/journal/event suppressions (design §5); say one thing' % (cls or '?',))
            if transfer != 'nobody':
                out.append('app.owned[%s] is anonymised with transfer %r — an anonymised class never transfers '
                           'its owner (design §8): a transfer names the old owner and the new one in one act'
                           % (cls or '?', transfer))
        if entry.get('owner_may_grant') and not (entry.get('grantable_verbs') or []):
            out.append('app.owned[%s] sets owner_may_grant with no grantable_verbs — the owner could share '
                       'nothing; name the verbs, or drop owner_may_grant' % (cls or '?',))
        if (entry.get('grantable_verbs') or []) and not entry.get('owner_may_grant'):
            out.append('app.owned[%s] bounds grantable_verbs but does not set owner_may_grant — the bounds '
                       'apply to a sharing the class forbids' % (cls or '?',))
        if entry.get('owner_may_grant') and not (entry.get('grantee_kinds') or []):
            out.append('app.owned[%s] sets owner_may_grant with no grantee_kinds — name `group`, `person` or '
                       'both' % (cls or '?',))
        if cls and cls in seen:
            out.append('app.owned declares %r twice — one policy per class' % cls)
        if cls:
            seen.add(cls)
    return out


def parts_findings(parts):
    """Findings for a manifest's OPTIONAL top-level `parts` block ({} or absent = fine — most modules compose
    nothing). ucd-2 (UNO_CORE_DEMO_PLAN.md §3): one entry per composed no-code part, naming its row CLASS and NAME
    (or, for `polari_app`, its `solution`/`display`) so a reader never guesses. HAND-SET like `app.roles`/`app.flows`
    /`app.owned`: nothing derives which parts a module composes, so the hand-set-preserving refresh step keeps this
    across a regeneration."""
    if parts is None:
        return []
    if not isinstance(parts, dict):
        return ['parts must be an object of {firmware|bridge|polari_app|cross_domain|circuit|purpose: {...}} (omit the key when there are none)']
    out = []
    for key, entry in parts.items():
        if key not in PARTS_KEYS:
            out.append('parts.%s is not one of %s' % (key, PARTS_KEYS))
            continue
        if not isinstance(entry, dict):
            out.append('parts.%s must be an object, got %r' % (key, entry))
            continue
        for v in entry.values():
            if not isinstance(v, str):
                out.append('parts.%s values must be strings, got %r' % (key, v))
            elif len(v) > PARTS_STR_FIELDS_MAX:
                out.append('parts.%s has a value longer than %d characters' % (key, PARTS_STR_FIELDS_MAX))
        if key == 'polari_app':
            if not entry.get('solution') and not entry.get('display'):
                out.append('parts.polari_app needs `solution` and/or `display` (a Polari app component has no single row class)')
        else:
            if not entry.get('class'):
                out.append('parts.%s needs `class` (the row class that defines this part)' % key)
            if not entry.get('name'):
                out.append('parts.%s needs `name` (the row\'s name)' % key)
    return out


def security_findings(sec):
    """Conform findings for a manifest's security stanza ([] = fine)."""
    out = []
    if not isinstance(sec, dict):
        return ['security stanza missing (pol modules manifests generate adds the deny-all default)']
    if sec.get('profile') not in SECURITY_PROFILES:
        out.append('security.profile %r not in %s' % (sec.get('profile'), SECURITY_PROFILES))
    for n in sec.get('network') or []:
        if n not in SECURITY_NETWORKS:
            out.append('security.network %r not in %s' % (n, SECURITY_NETWORKS))
    for c in sec.get('capabilities') or []:
        if c not in SECURITY_CAPS:
            out.append('security.capabilities %r not in the allow-list %s' % (c, SECURITY_CAPS))
    for w in sec.get('writable') or []:
        if not str(w).startswith('/') or w in ('/', '/etc', '/usr', '/bin', '/sbin', '/lib', '/boot', '/root', '/home', '/proc', '/sys', '/dev'):
            out.append('security.writable %r refused (absolute path inside the app tree only)' % w)
    if (sec.get('devices') or []) and sec.get('profile') != 'hardware-extension':
        out.append('security.devices only for profile hardware-extension')
    dv = sec.get('devVariant')
    if dv is not None:
        if not isinstance(dv, list):
            out.append('security.devVariant must be a list of controls the dev variant relaxes')
        else:
            for c in dv:
                if c not in DEV_VARIANT_CONTROLS:
                    out.append('security.devVariant %r not in %s' % (c, DEV_VARIANT_CONTROLS))
    return out

#: suite-app (Dustin 2026-09-08, "overarching purpose oriented apps … an amalgam of apps … foundationally
#: too big for one computer"): a purpose-oriented COMPOSITION of apps of any kind, placed across devices
#: by the coverage planner's budget + nodes, with the object contracts its parts pass through Polari.
#: hardware-app = a KVM guest the isle runs (the router is one, woven into the isle and left as is);
#: hardware-extension-app = adds functionality to a hardware app it EXTENDS (`app.extends` names it) —
#: reticulum is the first (his ruling 2026-09-08).
POSTFIXES = {'_basis': 'basis', '_api': 'api', '_endpoints': 'endpoints', '_seed': 'seed',
             '_page': 'page', '_catalog': 'catalog', '_remote': 'remote', '_selftest': 'selftests'}
AGENT_TIERS = ('reach', 'member', 'hardware', 'core')

_FW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MODULES = os.path.join(_FW, 'modules')


# ---------------------------------------------------------------- paths

_MODULES_EXTRA = ''   # a standalone project root (pol project) — searched first


def module_dir(pkg):
    for root in ((_MODULES_EXTRA,) if _MODULES_EXTRA else ()) + (_MODULES, _FW):
        d = os.path.join(root, pkg)
        if os.path.isfile(os.path.join(d, '__init__.py')):
            return d
    return None


def manifest_path(pkg):
    d = module_dir(pkg)
    return os.path.join(d, MANIFEST_NAME) if d else None


def all_packages():
    out = []
    for entry in sorted(os.listdir(_MODULES)):
        d = os.path.join(_MODULES, entry)
        if os.path.isfile(os.path.join(d, '__init__.py')):
            out.append(entry)
    return out


def load(pkg):
    p = manifest_path(pkg)
    if not p or not os.path.isfile(p):
        return None
    with open(p) as fh:
        return json.load(fh)


def all_manifests():
    return {pkg: m for pkg in all_packages() for m in [load(pkg)] if m}


# ------------------------------------------------------------- the tables

def _registry():
    with open(os.path.join(_MODULES, 'polari-modules.json')) as fh:
        reg = json.load(fh)['modules']
    by_path = {}
    for mid, entry in reg.items():
        by_path[os.path.basename(entry.get('path', 'modules/' + mid))] = (mid, entry)
    return reg, by_path


def _tables():
    """The core tables, read without booting anything."""
    t = {'feature_modules': set(), 'feature_requires': {}, 'core_required': set(),
         'import_blocks': {}, 'endpoint_ctors': set(), 'derived': set(), 'engine_map': {}}
    try:
        from moduleService import module_loading as ml
        t['feature_modules'] = set(ml.FEATURE_MODULES)
        t['feature_requires'] = {k: list(v) for k, v in ml.FEATURE_REQUIRES.items()}
        t['core_required'] = set(ml.CORE_REQUIRED_MODULES)
    except Exception as e:  # noqa: BLE001
        t['error_loading'] = str(e)
    try:
        from polariApiServer.feature_imports import FEATURE_IMPORT_BLOCKS
        for mod, blocks in FEATURE_IMPORT_BLOCKS:
            t['import_blocks'].setdefault(mod, []).extend(
                [path, list(symbols)] for path, symbols in blocks)
    except Exception as e:  # noqa: BLE001
        t['error_imports'] = str(e)
    src = os.path.join(_FW, 'polariApiServer', 'module_endpoints.py')
    if os.path.isfile(src):
        t['endpoint_ctors'] = set(re.findall(r"^\s+'([a-z_0-9]+)':\s*construct_", open(src).read(), re.M))
    src = os.path.join(_FW, 'polariApiServer', 'feature_derived.py')
    if os.path.isfile(src):
        t['derived'] = set(re.findall(r"'feature_derived:%s' % '([a-z_0-9]+)'", open(src).read()))
    try:
        sys.path.insert(0, _MODULES)
        from appstore.custom.module_requirements import ENGINE_MAP
        t['engine_map'] = {k: [dict(e) for e in v] for k, v in ENGINE_MAP.items()}
    except Exception as e:  # noqa: BLE001
        t['error_engines'] = str(e)
    return t


# -------------------------------------------- defClassList drift guard

#: classes that must NEVER be in defClassList, each with why (the guard skips them, by name): a standalone probe makes its own table in its own manager
DEFCLASS_EXEMPT = {
    'testing': {'Acct1ParityProbe': 'the dialect-parity probe (testing.parity_probe_basis): it creates its own table in a separate DB manager, saves and reads one '
                                    'row, then drops the table - registering it would leave a permanent probe table on every server'},
}

def defclasslist_gaps(tables=None):
    """rtfix A (the hwnocode.Runtime gotcha, 2026-10-04): every treeObject
    class declared under a module's objects/ must be registered in
    polariServer.py's literal ``self.defClassList = [...]`` — being
    importable via FEATURE_IMPORT_BLOCKS (feature_imports.py) is NOT
    enough, since defClassList is a second, hand-maintained list that
    does not derive from it (see the CellFETConfiguration/
    BlockFETConfiguration comment at that list's call site: "the
    classic seeds-silently-vanish gotcha, hit live"). This is exactly
    the check selftest_lazy_imports/selftest_manifests did NOT do:
    those two pin the IMPORT MECHANISM's shape (no re-inlined imports,
    blocks are single-module, the manifest's recorded 'imports' field
    matches a fresh FEATURE_IMPORT_BLOCKS-derived computation) but
    never cross-check either side against the literal names inside
    defClassList itself — so a class that is correctly exported by its
    module's _basis.py and correctly named in FEATURE_IMPORT_BLOCKS,
    yet simply never typed into the defClassList list, drifts silently
    (Runtime did exactly this: present in hwnocode_basis.HWNOCODE_CLASSES
    the whole time, absent from both FEATURE_IMPORT_BLOCKS' symbol tuple
    and defClassList's literal names).

    Handles the two registration idioms already in use: direct name
    (most modules; aliased as ``'Orig as Alias'`` for pcb/cmod-style
    collision-prone names) and wholesale ``*(X_CLASSES or [])`` spread
    (mealoptions/household/logistics/shoptrip/vpn) — a module using the
    spread idiom is trusted via its own _CLASSES list rather than
    checked name-by-name.

    Returns {module: [missing class names]} — modules with none are
    omitted. legacyDynamicModule packages (pre-sap-1 dynamic loading,
    never through defClassList) are skipped.
    """
    server_path = os.path.join(_FW, 'polariApiServer', 'polariServer.py')
    try:
        tree = ast.parse(open(server_path, encoding='utf-8').read(), server_path)
    except Exception as e:  # noqa: BLE001
        return {'<parse error>': [str(e)]}
    direct, spread = set(), set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Attribute) and t.attr == 'defClassList' for t in node.targets):
            continue
        if not isinstance(node.value, ast.List):
            continue
        for e in node.value.elts:
            if isinstance(e, ast.Name):
                direct.add(e.id)
            elif isinstance(e, ast.Starred):
                v = e.value
                names = v.values if isinstance(v, ast.BoolOp) else [v]
                spread.update(n.id for n in names if isinstance(n, ast.Name))
    tables = tables or _tables()
    classes_syms, alias_map = {}, {}
    for mod, blocks in tables.get('import_blocks', {}).items():
        for _path, syms in blocks:
            for s in syms:
                orig, alias = (s.split(' as ', 1) + [s])[:2] if ' as ' in s else (s, s)
                orig, alias = orig.strip(), alias.strip()
                if orig.endswith('_CLASSES'):
                    classes_syms.setdefault(mod, set()).add(alias)
                else:
                    alias_map.setdefault(mod, {})[orig] = alias
    gaps = {}
    for p in all_packages():
        m = load(p)
        if not m or m.get('legacyDynamicModule'):
            continue
        obj_classes = set()
        files, facts = classify(p, module_dir(p))
        for f in files.get('objects', []):
            obj_classes.update(facts[f]['classes'])
        if not obj_classes:
            continue
        if classes_syms.get(p, set()) & spread:
            continue   # wholesale *(X_CLASSES or []) spread — trusted
        amap = alias_map.get(p, {})
        exempt = DEFCLASS_EXEMPT.get(p, {})
        missing = sorted(c for c in obj_classes
                         if c not in direct and amap.get(c, c) not in direct and c not in exempt)
        if missing:
            gaps[p] = missing
    return gaps


# ------------------------------------------------------- the AST scan

def _scan_file(path):
    """Facts about one .py file: treeObject classes, SEED_ names,
    page-seed names, add_route, construct_* defs, imports of the
    package."""
    facts = {'classes': [], 'seeds': [], 'pages': [], 'routes': False,
             'constructs': [], 'imports_pkg': set(), 'module_doc': ''}
    try:
        tree = ast.parse(open(path, encoding='utf-8').read(), path)
    except Exception as e:  # noqa: BLE001
        facts['parse_error'] = str(e)
        return facts
    doc = ast.get_docstring(tree) or ''
    m = re.search(r'@module\s+(\S+)', doc)
    facts['module_doc'] = m.group(1) if m else ''
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            bases = [getattr(b, 'id', getattr(b, 'attr', '')) for b in node.bases]
            if 'treeObject' in bases:
                facts['classes'].append(node.name)
        elif isinstance(node, ast.Assign) and tree.body and node in tree.body:
            for tgt in node.targets:
                if isinstance(tgt, ast.Name):
                    if re.match(r'SEED_\w*(PAGE|PAGES)\w*$', tgt.id):
                        facts['pages'].append(tgt.id)
                    elif tgt.id.startswith('SEED_'):
                        facts['seeds'].append(tgt.id)
        elif isinstance(node, ast.FunctionDef) and node.name.startswith('construct_'):
            facts['constructs'].append(node.name)
        elif isinstance(node, ast.Attribute) and node.attr == 'add_route':
            facts['routes'] = True
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            mod = getattr(node, 'module', None) or ''
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [mod]
            for n in names:
                facts['imports_pkg'].add(n.split('.')[0])
    return facts


def classify(pkg, d):
    """{concept: [file, ...]} + the per-file facts. POSTFIX FIRST (the
    standard): a file's own `_basis/_api/_endpoints/_seed/_page/_catalog/
    _remote/_selftest` postfix decides; the legacy `selftest_` prefix is
    still recognised; `custom/<file>.py` is the custom concept; anything
    else at the top level is classified by AST and reported as 'other'
    (a name the standard would rename)."""
    files = {c: [] for c in CONCEPTS}
    facts = {}
    for name in sorted(os.listdir(d)):
        if not name.endswith('.py') or name == '__init__.py':
            continue
        stem = name[:-3]
        f = _scan_file(os.path.join(d, name))
        facts[stem] = f
        concept = None
        for pf, c in POSTFIXES.items():
            if stem.endswith(pf):
                concept = c
                break
        if concept is None and stem.startswith('selftest_'):
            concept = 'selftests'
        if concept is None:
            concept = 'other'
        files[concept].append(stem)
    for concept in ('objects', 'custom'):   # design §7: objects/ = one class per file (any depth); custom/ = the rest
        sub = os.path.join(d, concept)
        if os.path.isdir(sub):
            for dirpath, dirnames, filenames in os.walk(sub):
                dirnames[:] = sorted(x for x in dirnames if x != '__pycache__')
                for name in sorted(filenames):
                    if name.endswith('.py') and name != '__init__.py':
                        rel = os.path.relpath(os.path.join(dirpath, name[:-3]), d)
                        facts[rel] = _scan_file(os.path.join(dirpath, name))
                        files[concept].append(rel)
    return files, facts


def multi_class_files(files, facts):
    """objects/ files holding more than one class (a strongly connected
    group the splitter kept together) and basis files still holding
    classes — reported as information, never a gate."""
    out = []
    for f in files.get('objects', []):
        if len(facts[f]['classes']) > 1 and not f.endswith('_shared'):
            out.append('%s (%d classes together)' % (f, len(facts[f]['classes'])))
    for f in files.get('basis', []):
        if facts[f]['classes']:
            out.append('%s.py still defines %d class(es) (not split)' % (f, len(facts[f]['classes'])))
    return out


_WORKSPACE_DIRS = ('objects', 'custom', 'initialData', '__pycache__', 'dist', 'node_modules')


def stray_subdirs(d):
    """Top-level subdirectories that are not custom/ or initialData/ —
    the standard folds those under custom/ (his ruling 2026-09-08)."""
    # dot-dirs (.git/.vscode/.polari/.pytest_cache) and dist/ are the
    # standalone-project workspace (pol project), not module content.
    return sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x))
                  and not x.startswith('.') and x not in _WORKSPACE_DIRS)


# ---------------------------------------------------------- generate

def _title(pkg):
    return ' '.join(w.capitalize() for w in re.split(r'[_\-]', pkg))


def generate(pkg, tables=None, registry=None):
    d = module_dir(pkg)
    if not d:
        return None, 'no package dir for %r' % pkg
    tables = tables or _tables()
    reg, by_path = registry or _registry()
    mid, entry = by_path.get(os.path.basename(d), (pkg, reg.get(pkg, {})))
    files, facts = classify(pkg, d)
    classes = sorted({c for f in facts.values() for c in f['classes']})
    seed_pairs = None
    pages = []
    catalog_kinds = set()
    for stem, f in facts.items():
        src = open(os.path.join(d, stem + '.py'), encoding='utf-8').read()
        if re.search(r'^%s_SEED_PAIRS\s*=' % pkg.upper(), src, re.M):
            seed_pairs = '%s.%s:%s_SEED_PAIRS' % (pkg, stem, pkg.upper())
        for p in f['pages']:
            pages.append('%s.%s:%s' % (pkg, stem, p))
        if stem in files['catalog']:
            catalog_kinds.update(re.findall(r"'kind':\s*'([a-z][a-z0-9-]+)'", src))
    init_src = open(os.path.join(d, '__init__.py'), encoding='utf-8').read()
    if re.search(r'^%s_SEED_PAIRS\s*=' % pkg.upper(), init_src, re.M):
        seed_pairs = '%s:%s_SEED_PAIRS' % (pkg, pkg.upper())
    init_doc = ast.get_docstring(ast.parse(init_src)) or ''
    endpoints = None
    if mid in tables['endpoint_ctors']:
        endpoints = 'polariApiServer.module_endpoints:construct_%s_endpoints' % mid
    for stem in files['endpoints']:
        for c in facts[stem]['constructs']:
            endpoints = '%s.%s:%s' % (pkg, stem, c)
    has_api = bool(files['api']) or endpoints is not None
    app_kind = 'polari-app' if has_api else 'library'
    requires_mods = sorted(set(entry.get('requires', [])) | set(tables['feature_requires'].get(mid, [])))
    manifest = {
        'schema': SCHEMA,
        'id': mid,
        'package': pkg,
        'title': _title(mid),
        'description': entry.get('description', '') or init_doc.strip().split('\n')[0][:200],
        'version': '0.1.0',
        'kind': entry.get('kind', 'official'),
        'wave': entry.get('wave'),
        'repo': entry.get('repo', ''),
        'app': {
            'kind': app_kind,
            'family': '',
            'extends': '',
            'catalogKinds': sorted(catalog_kinds),
            'agentTier': 'member',
            # D-ucd-2: hand-set, like kind/family/extends/agentTier — generate() cannot derive a hardware-app's
            # realization (kvm vs bridge is a design choice, not a fact in the code); '' for every other kind.
            'realization': '',
        },
        'requires': {
            'modules': requires_mods,
            'libraries': [],
            'engines': tables['engine_map'].get(mid, []),
        },
        'files': {c: v for c, v in files.items() if v},
        'classes': classes,
        'imports': tables['import_blocks'].get(mid, []),
        'endpoints': endpoints,
        'seedPairs': seed_pairs,
        'pages': sorted(pages),
        'derivedSeeds': mid in tables['derived'],
        'initialData': os.path.isdir(os.path.join(d, 'initialData')),
        'selftests': files['selftests'],
        # sec-3: what the app may touch (os-security renders AppArmor/seccomp from it); deny-all default
        'security': dict(SECURITY_DEFAULT),
        'featureModule': mid in tables['feature_modules'],
        'coreRequired': mid in tables['core_required'] or bool(entry.get('required_by_core')),
        'legacyDynamicModule': os.path.isfile(os.path.join(d, '_module_metadata.json'))
                               or 'def initialize(' in init_src,
    }
    return _preserve_hand_set(pkg, manifest), None


def _preserve_hand_set(pkg, manifest):
    """generate is a REFRESH: a hand-set app block (kind/family/extends/
    agentTier), title, description and version survive regeneration."""
    old = load(pkg)
    if old:
        # sec-3: a hand-tuned security stanza survives regeneration (the default is deny-all)
        if isinstance(old.get('security'), dict):
            manifest['security'] = old['security']
        for k in ('title', 'description', 'version', 'repo'):
            if old.get(k):
                manifest[k] = old[k]
        app = dict(manifest['app'])
        # `roles` joins the hand-set keys (his ask 2026-09-18): nothing derives which roles a capability serves,
        # so a regeneration must never drop it. `flows` joins them for the same reason (ct-7, design §9):
        # nothing can derive where an app's rows are MEANT to go — only where they were seen going. `owned`
        # joins them too (op-4, design §7): nothing can derive which of a module's classes belong to the person
        # who created the row, and dropping the stanza would quietly un-opt a class from owner-defined
        # permissions on the next regeneration. `realization` joins them too (D-ucd-2): a hardware-app's kvm-vs-
        # bridge choice is a design decision generate() cannot derive, so a regeneration must never blank it.
        # `submersion` joins them too (sub-3, ruling S5): submersible or constant is the owner's mark, never derived,
        # and a regeneration that dropped it would block turning submersible isles on.
        app.update({k: v for k, v in (old.get('app') or {}).items() if k in ('kind', 'family', 'extends', 'agentTier', 'category', 'subcategories', 'tags', 'roles', 'flows', 'owned', 'realization', 'submersion')})
        manifest['app'] = app
        # `parts` (ucd-2): nothing derives which no-code parts a module composes — survives a regeneration like
        # the security stanza does.
        if old.get('parts') is not None:
            manifest['parts'] = old['parts']
        # ea-0: worker engines are hand-set (ENGINE_MAP probes host binaries; a tile on the isle is a design choice)
        fresh = {e.get('name') for e in manifest['requires'].get('engines') or []}
        manifest['requires']['engines'] = list(manifest['requires'].get('engines') or []) + [
            e for e in worker_engines(old) if e.get('name') not in fresh]
    return manifest


def write(pkg, manifest):
    p = os.path.join(module_dir(pkg), MANIFEST_NAME)
    with open(p, 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
    return p


# ---------------------------------------------------------- validate

def validate(manifest):
    """Static rules; returns a list of problems (empty = valid)."""
    problems = []
    if not isinstance(manifest, dict):
        return ['manifest is not an object']
    if manifest.get('schema') != SCHEMA:
        problems.append('schema must be %r' % SCHEMA)
    for key in ('id', 'package', 'title', 'app', 'requires', 'files', 'classes'):
        if key not in manifest:
            problems.append('missing %r' % key)
    app = manifest.get('app') or {}
    if app.get('kind') not in APP_KINDS:
        problems.append('app.kind must be one of %s' % (APP_KINDS,))
    if app.get('agentTier') not in AGENT_TIERS:
        problems.append('app.agentTier must be one of %s' % (AGENT_TIERS,))
    from moduleService.app_taxonomy import problems as _tax_problems
    problems.extend(_tax_problems(app))
    if app.get('kind') == 'hardware-extension-app' and not app.get('extends'):
        problems.append('a hardware-extension-app must name the hardware app it extends (app.extends)')
    if app.get('kind') == 'hardware-extension-app' and app.get('agentTier') != 'hardware':
        problems.append('hardware-extension-app needs app.agentTier = hardware (it extends a guest already running there)')
    if app.get('kind') == 'hardware-app':
        # D-ucd-2 (ruled 2026-10-07): REQUIRED — `pol modules conform` refuses a hardware-app without one
        if app.get('realization') not in REALIZATIONS:
            problems.append('a hardware-app must declare app.realization: one of %s (D-ucd-2)' % (REALIZATIONS,))
        elif app['realization'] == 'kvm' and app.get('agentTier') != 'hardware':
            problems.append('a hardware-app realization=kvm needs app.agentTier = hardware (it owns a guest by passthrough)')
        elif app['realization'] == 'bridge' and app.get('agentTier') not in ('member', 'hardware'):
            problems.append("a hardware-app realization=bridge needs app.agentTier = member (tier_reach's \"host\" tier) "
                            'or hardware — it never needs libvirt (D-ucd-2)')
    problems.extend(role_findings(app.get('roles')))
    problems.extend(flow_findings(app.get('flows')))
    problems.extend(owned_findings(app.get('owned')))
    from polariSubmersion.marks import mark_findings
    problems.extend(mark_findings(app))
    problems.extend(parts_findings(manifest.get('parts')))
    problems.extend(engine_findings((manifest.get('requires') or {}).get('engines')))
    pkg = manifest.get('package', '')
    for path, _symbols in manifest.get('imports', []):
        if path.split('.')[0] != pkg:
            problems.append('import path %r is not inside package %r' % (path, pkg))
    for ref in [manifest.get('endpoints'), manifest.get('seedPairs')] + list(manifest.get('pages', [])):
        if ref and not ref.startswith(('polariApiServer.', pkg + '.', pkg + ':')):
            problems.append('reference %r is not inside package %r' % (ref, pkg))
    for concept in manifest.get('files', {}):
        if concept not in CONCEPTS:
            problems.append('unknown concept %r' % concept)
    return problems


# ----------------------------------------------------------- conform

def conform(pkg, tables=None, registry=None):
    """The report: manifest vs files vs tables. Returns a dict with
    'ok' (manifest present + valid + no drift) and 'findings'."""
    findings = []
    m = load(pkg)
    if m is None:
        return {'package': pkg, 'ok': False, 'findings': ['no polari-app.json (legacy: generate it)']}
    findings += ['invalid: ' + p for p in validate(m)]
    d = module_dir(pkg)
    files, facts = classify(pkg, d)
    declared = {f for v in m.get('files', {}).values() for f in v}
    present = {f for v in files.values() for f in v}
    for f in sorted(present - declared):
        findings.append('file not in manifest: %s.py' % f)
    for f in files.get('other', []):
        findings.append('%s.py has no concept postfix (standard: _basis/_api/_seed/_page/... or custom/)' % f)
    for f in sorted(declared - present):
        findings.append('manifest names a missing file: %s.py' % f)
    for concept, names in m.get('files', {}).items():
        for f in names:
            actual = next((c for c, v in files.items() if f in v), None)
            if actual and actual != concept:
                findings.append('%s.py: manifest says %s, scan says %s' % (f, concept, actual))
    scanned_classes = sorted({c for f in facts.values() for c in f['classes']})
    if scanned_classes != sorted(m.get('classes', [])):
        findings.append('classes drift: manifest %d, files %d' % (len(m.get('classes', [])), len(scanned_classes)))
    fresh, _ = generate(pkg, tables, registry)
    for key in ('imports', 'endpoints', 'seedPairs', 'pages', 'derivedSeeds', 'featureModule', 'coreRequired'):
        if fresh and fresh.get(key) != m.get(key):
            findings.append('%s drift vs the core tables' % key)
    if fresh and sorted(fresh['requires']['modules']) != sorted(m.get('requires', {}).get('modules', [])):
        findings.append('requires.modules drift vs registry/FEATURE_REQUIRES')
    findings.extend(security_findings(m.get('security')))
    if worker_engines(m):
        # ea-0: every worker engine must resolve to a catalog tile that provides it (islemesh owns the catalog;
        # absent islemesh = the check cannot run, said so rather than passed)
        try:
            from islemesh.islemesh_catalog import resolve_worker_engines
            for r in resolve_worker_engines(worker_engines(m)):
                if not r['ok']:
                    findings.append('worker engine %s: %s' % (r['name'], r['refusal']))
        except ImportError as exc:
            findings.append('worker engines unchecked: islemesh catalog not importable (%s)' % exc)
    if not m.get('selftests'):
        findings.append('no <topic>_selftest.py (the standard requires one)')
    for sub in stray_subdirs(d):
        findings.append('subdirectory %s/ is not objects/, custom/ or initialData/' % sub)
    info = multi_class_files(files, facts)
    if info:
        findings.append('info: ' + '; '.join(info)[:200])
    if not os.path.isfile(os.path.join(d, 'README.md')):
        findings.append('no README.md (the standard asks for one)')
    return {'package': pkg, 'id': m.get('id'), 'kind': m['app']['kind'],
            'ok': not findings, 'findings': findings}


# ------------------------------------------------------------ readme

def render_readme(m):
    """A first README.md from the manifest — what it is, its kind, the
    objects, the concept files, how to run its selftest. Written only
    when the module has none (never overwrites a hand-written one)."""
    files = m.get('files', {})
    lines = ['# %s (`%s`)' % (m.get('title', m['id']), m['id']), '',
             (m.get('description') or '').strip() or '_No description in the registry yet._', '',
             '**Kind:** %s · **agent tier:** %s · **requires:** %s' % (
                 m['app']['kind'], m['app'].get('agentTier', 'member'),
                 ', '.join(m['requires'].get('modules', [])) or 'nothing'), '']
    if m['app'].get('catalogKinds'):
        lines += ['**Catalog kinds this module adds:** ' + ', '.join(m['app']['catalogKinds']), '']
    if m.get('classes'):
        lines += ['## Objects', '', ', '.join('`%s`' % c for c in m['classes']), '']
    lines += ['## Layout (the Standardized Polari App — see modules/README.md for what each entry means)', '']
    for concept in ('objects', 'basis', 'api', 'endpoints', 'seed', 'page', 'catalog', 'remote', 'custom', 'selftests', 'other'):
        if files.get(concept):
            shown = files[concept] if len(files[concept]) <= 12 else files[concept][:12] + ['… (%d more)' % (len(files[concept]) - 12)]
            lines.append('- **%s** — %s' % (concept, ', '.join('`%s.py`' % f if not f.startswith('…') else f for f in shown)))
    if m.get('initialData'):
        lines.append('- **initialData/** — module-initial-data/1 rows (non-regenerable data only)')
    lines += ['', '`polari-app.json` is the manifest the core reads; `objects/` holds one class per file; `custom/` holds code that fits no concept file.', '']
    if m.get('pages'):
        lines += ['## Pages', ''] + ['- `%s`' % p for p in m['pages']] + ['']
    lines += ['## Selftest', '', '```', 'pol modules selftest %s        # in the running backend' % m['id'],
              'PYTHONPATH=.:modules python3 -m %s.%s   # on the host, from polari-framework/' % (
                  m.get('package', m['id']), (m.get('selftests') or ['<none yet>'])[0]),
              '```', '', 'Conformance: `pol modules conform %s`' % m['id'], '',
              '<!-- generated from polari-app.json by `pol modules manifests readme`; edit freely — the generator never overwrites a README without this marker -->', '']
    return '\n'.join(lines)


# --------------------------------------------------------------- cli

def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    verb, args = argv[0], argv[1:]
    flags = [a for a in args if a.startswith('--') and a != '--all']
    names = [a for a in args if not a.startswith('--')]
    pkgs = all_packages() if (not names) else names
    args = names + flags
    if verb == 'list':
        for p in pkgs:
            m = load(p)
            print('%-32s %s' % (p, ('%s kind=%s classes=%d' % (m['id'], m['app']['kind'], len(m['classes']))) if m else '(no manifest)'))
        return 0
    tables, registry = _tables(), _registry()
    if verb == 'generate':
        n = 0
        for p in pkgs:
            m, err = generate(p, tables, registry)
            if err:
                print('%s: %s' % (p, err))
                continue
            problems = validate(m)
            if problems:
                print('%s: generated manifest INVALID: %s' % (p, problems))
                continue
            print('%s -> %s (%s, %d classes, %d files)' % (p, os.path.relpath(write(p, m), _FW),
                  m['app']['kind'], len(m['classes']), sum(len(v) for v in m['files'].values())))
            n += 1
        print('%d manifest(s) written' % n)
        return 0
    if verb == 'readme':
        n = 0
        refresh = '--refresh' in args
        for p in [x for x in pkgs if x != '--refresh']:
            m = load(p)
            d = module_dir(p)
            if not m:
                continue
            path = os.path.join(d, 'README.md')
            if os.path.isfile(path):
                generated = 'generated from polari-app.json' in open(path, encoding='utf-8').read()
                if not (refresh and generated):
                    continue   # hand-written (no marker) or not refreshing: untouched
            open(path, 'w', encoding='utf-8').write(render_readme(m))
            n += 1
        print('%d README.md written (hand-written ones untouched; --refresh rewrites generated ones)' % n)
        return 0
    if verb == 'conform':
        bad = 0
        for p in pkgs:
            r = conform(p, tables, registry)
            flag = 'OK  ' if r['ok'] else 'DRIFT'
            print('%s %-28s %s' % (flag, p, '' if r['ok'] else '; '.join(r['findings'])[:220]))
            bad += 0 if r['ok'] else 1
        print('%d/%d conform' % (len(pkgs) - bad, len(pkgs)))
        return 1 if bad else 0
    print('unknown verb %r' % verb)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
