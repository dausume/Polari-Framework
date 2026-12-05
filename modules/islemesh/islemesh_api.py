"""
@module islemesh.islemesh_api

IsleMeshAPI: the /api/islemesh surface — the polari-side ACCEPTOR
for isle-mesh's data (mac-1/mac-5 receiving half).

Ingest endpoints take isle's artifacts raw (registry.json, agent
nginx fragments, device facts), parse them (islemesh_parse), and
REPLACE that device's rows — isle stays authoritative; these rows
are polari's accepted copy, and every accept writes an
IsleIngestReceipt.

THE MOCK FLAG (Dustin 2026-08-07): a sender may declare
`"mock_network": true` — a field REAL isle data never carries. Mock
rows are stamped is_mock and the summary answers with a large
MOCK_BANNER so the interface can signal it at the top. Real and
mock rows never mix silently: a real ingest for a device clears
that device's mock rows and vice versa (replace semantics).

Thin Falcon shell — parsing lives in islemesh_parse.

@consumers
  - polariServer (instantiated next to the topology endpoints)
  - polari-cli scripts/isle.sh (`pol isle sync` / `pol isle mock`)
  - islemesh.islemesh_selftest (function-level)
"""

import contextlib
import os
import hashlib
import ipaddress
import re
import threading
import json

from datetime import datetime, timezone

from objectTreeDecorators import treeObject, treeObjectInit

from islemesh.islemesh_basis import (
    IsleApp, IsleAppService, IsleDevice, IsleEngine,
    IsleIngestReceipt, IsleProtocolPermit, IsleStoragePlacementView, IsleStorageReceipt,
    IsleStorageWitness, IsleUplink, MeshAppRealization,
    IsleNetworkLink, IsleStorageDrive, IsleStoragePartition, IsleStorageVolume,
)
from islemesh.custom.islemesh_engines import (MUTATION_LOCK as _MUTATION_LOCK, bind_engine, record_engine,
                                               sync_from_registry, _TrackedSave, _default_save)
from islemesh.islemesh_catalog import (
    ai_tool_install_plan, ai_tool_options, install_plan,
    instances_of, option_install_plan, polari_app_options,
    resolve_app_placement)
from islemesh.custom.islemesh_coherence import assess_topology
from islemesh.custom.islemesh_roles import component_roles, is_agent_health, polari_inventory
from islemesh.custom.islemesh_capabilities import (
    ACTIONS, validate_evidence, evaluate_isle, MAX_AGE_SECONDS)
from islemesh.custom.islemesh_test_requirements import test_requirement
from islemesh.custom.islemesh_constants import (
    AGENT_MODES, CONNECTIVITY_MODES, MOCK_BANNER, UPLINK_KINDS,
)
from islemesh.custom.islemesh_parse import parse_fragments, parse_registry

#: Classes whose rows are per-device replaceable by ingest kind.
_REGISTRY_CLASSES = ('IsleApp', 'IsleAppService')
_FRAGMENT_CLASSES = ('IsleProtocolPermit',)
_DEVICE_CLASSES = ('IsleUplink',)
#: a device's storage profile rows (custom/islemesh_storage_profile.py): replaced only when the report carries the fact
_PROFILE_CLASSES = ('IsleStorageDrive', 'IsleStoragePartition', 'IsleStorageVolume', 'IsleNetworkLink')

#: The islemesh mutation lock lives in custom/islemesh_engines (every mutator imports it); every
#: mutating door here takes it for its WHOLE replace+insert+dedup+receipt sequence (_serialized).
#: Readers stay lock-free. engines_sync is not wrapped: sync_from_registry fetches the registry
#: OUTSIDE the lock and takes it for its apply phase itself (a slow core must not stall ingests).
_TRACKING = threading.local()


def _serialized(handler):
    """Run a mutating Falcon responder under the module mutation lock."""
    def wrapper(self, request, response, *args, **kwargs):
        with _MUTATION_LOCK:
            return handler(self, request, response, *args, **kwargs)
    wrapper.__name__ = handler.__name__
    wrapper.__doc__ = handler.__doc__
    wrapper.__wrapped__ = handler
    return wrapper


#: stm-2b (docs/STORAGE-MIGRATION-CONTRACT.md 2.6, 5, 6): what the storage doors accept.
_STORAGE_KINDS = ('isle.storage.migrate', 'isle.storage.sync', 'isle.storage.cutover', 'isle.storage.rollback',
                  'isle.storage.witness', 'isle.storage.accept', 'isle.storage.reconcile-address',
                  'isle.storage.authorize', 'isle.storage.mark-migrated', 'isle.storage.recover')
_PLACEMENT_STATES = ('authorized', 'migrated', 'cutover', 'hosting', 'recovery-needed')
_ACTION_ID = re.compile(r'isle\.storage\.[a-z][a-z-]{0,30}:([a-z0-9][a-z0-9-]{0,63})@([A-Za-z0-9_.-]{1,100}):([a-f0-9]{64})\Z')
_DEVICE_TOKEN = re.compile(r'[A-Za-z0-9_.-]{1,100}\Z')
_MAX_STORAGE_BODY = 262144
_MAX_VIEW_ENTRIES = 256


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def _is_int(value, minimum=0):
    return type(value) is int and value >= minimum


def _hex_or_none(value):
    from islemesh.custom.islemesh_storage_plan import HEX64
    return value is None or (isinstance(value, str) and bool(HEX64.match(value)))


def _agent_address(payload, facts):
    """The agent's own IPv4 address when the device self-report carries one (facts.agent_address, or
    top-level agent_address); None otherwise. A connection hint only, so a bad value is ignored, not refused."""
    for candidate in ((facts or {}).get('agent_address'), (payload or {}).get('agent_address')):
        if isinstance(candidate, str):
            try:
                return str(ipaddress.IPv4Address(candidate.strip()))
            except ValueError:
                continue
    return None


def _bearer(request):
    getter = getattr(request, 'get_header', None)
    value = (getter('Authorization') if callable(getter) else None) or ''
    scheme, _, token = value.partition(' ')
    return token.strip() if scheme.lower() == 'bearer' else ''


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


class IsleMeshAPI(treeObject):
    """isle-mesh ingest + read endpoints."""

    @treeObjectInit
    def __init__(self, polServer):
        self.polServer = polServer
        self.apiName = '/api/islemesh'
        if polServer is not None:
            add = polServer.falconServer.add_route
            add('/api/islemesh', self, suffix='summary')
            add('/api/islemesh/ingest/registry', self,
                suffix='ingest_registry')
            add('/api/islemesh/ingest/fragments', self,
                suffix='ingest_fragments')
            add('/api/islemesh/ingest/device', self,
                suffix='ingest_device')
            add('/api/islemesh/matrix', self, suffix='matrix')
            add('/api/islemesh/graph', self, suffix='graph')
            add('/api/islemesh/ingest/engine', self,
                suffix='ingest_engine')
            add('/api/islemesh/engines', self, suffix='engines')
            add('/api/islemesh/engines/sync', self, suffix='engines_sync')
            add('/api/islemesh/catalog', self, suffix='catalog')
            add('/api/islemesh/catalog/{entry}', self,
                suffix='catalog_entry')
            add('/api/islemesh/devices', self, suffix='devices')
            add('/api/islemesh/gaps', self, suffix='gaps')
            add('/api/islemesh/catalog/{entry}/targets', self, suffix='catalog_targets')
            add('/api/islemesh/coherence', self, suffix='coherence')
            add('/api/islemesh/appplan/{app}', self,
                suffix='appplan')
            add('/api/islemesh/placement-plan', self, suffix='placement_plan')
            add('/api/islemesh/plan-library', self, suffix='plan_library')
            add('/api/islemesh/updates', self, suffix='updates')
            add('/api/islemesh/removal-check', self, suffix='removal_check')
            add('/api/islemesh/mock', self, suffix='mock')
            add('/api/islemesh/storage/placement', self, suffix='storage_placement')
            add('/api/islemesh/storage/receipt', self, suffix='storage_receipt')
            add('/api/islemesh/storage/witness', self, suffix='storage_witness')
            add('/api/islemesh/storage/receipts', self, suffix='storage_receipts')
            add('/api/islemesh/storage/witnesses', self, suffix='storage_witnesses')

    def on_get_placement_plan(self, request, response):
        from islemesh.custom.islemesh_planning import PlanStore
        from islemesh.custom.islemesh_storage_plan import attach_planned_actions
        try:
            response.media = {'ok':True, 'plan':PlanStore().read(request.get_param('id'), request.get_param_as_int('revision')), 'advisoryOnly':True}
            attach_planned_actions(response.media, self)
        except (OSError, ValueError, RuntimeError):
            response.status = '503 Service Unavailable'
            response.media = {'ok':False, 'error':'Shared plan storage is not available.'}

    def on_get_updates(self, request, response):
        from pathlib import Path
        import os
        try:
            path=Path(os.environ['DATABASE_PATH']).parent/'isle-release.json'
            release=json.loads(path.read_text()) if path.exists() else None
            device=next((d for d in self._capability_devices() if d['name']==request.get_param('device')),None)
            fact=((device or {}).get('capability_evidence') or {}).get('facts',{}).get('isle.package_versions',{})
            installed=json.loads(fact.get('value','{}')) if fact.get('status')=='observed' else {}
            selected=([v for k,v in release.get('bundles',{}).items() if installed.get(k)] or release['packages']) if release else []
            response.media={'ok':True,'release':release,'installed':installed,'selectedPackages':selected,'reportedAt':fact.get('observed_at'),
                            'remote':bool(device and (device.get('agent_mode')=='remote' or (not device.get('hosts_router') and ((device.get('capability_evidence') or {}).get('facts',{}).get('agent.running') or {}).get('value') is True))),
                            'versionsDiffer':bool(release and any(installed.get(p['name'])!=p['version'] for p in selected))}
        except (OSError,ValueError,KeyError,TypeError):
            response.status='503 Service Unavailable';response.media={'ok':False,'error':'Release status unavailable.'}

    def on_get_plan_library(self, request, response):
        from islemesh.custom.islemesh_planning import PlanStore
        try:response.media={'ok':True, **PlanStore().library()}
        except (OSError,ValueError,RuntimeError):
            response.status='503 Service Unavailable';response.media={'ok':False,'error':'Plan library unavailable.'}

    def on_get_removal_check(self, request, response):
        from islemesh.custom.islemesh_plan_safety import roles, REASONS
        app=request.get_param('app') or '';device=request.get_param('device') or ''
        self.on_get_graph(request,response)
        nodes=[n for n in response.media.get('nodes',[]) if not n.get('is_mock') and n.get('kind')=='app']
        target=next((n for n in nodes if n.get('device')==device and (n.get('label')==app or n.get('id')=='app:'+app)),None)
        target_roles=roles({'app':app})
        if target:
            target_roles=list(set(target_roles+roles({'app':target.get('label','')})+[r for r in target.get('component_roles',[]) if r in ('frontend','backend')]))
        issues=[]
        for role in target_roles:
            if role=='router' or not any(n is not target and role in (roles({'app':n.get('label','')})+n.get('component_roles',[])) for n in nodes):issues.append(REASONS[role])
        try:
            from islemesh.custom.islemesh_planning import PlanStore
            from islemesh.custom.islemesh_storage_plan import source_removal_allowed
            import os
            if not os.environ.get('DATABASE_PATH'):raise NotImplementedError  # no persistent plan store configured: no storage plan can exist
            previous=PlanStore().read()
            remaining=dict(previous,items=[i for i in previous.get('items',[]) if not ((i.get('app') or i.get('title','').lower())==app and i.get('device')==device)])
            issues+=source_removal_allowed(previous,remaining,self)
        except NotImplementedError:pass
        except (OSError,ValueError,RuntimeError) as error:
            issues.append('storage removal check unavailable: %s'%(str(error) or type(error).__name__))
        response.media={'ok':True,'allowed':not issues,'reasons':issues,'app':app,'device':device}

    def on_put_placement_plan(self, request, response):
        from islemesh.custom.islemesh_planning import PlanStore, Conflict, validate
        try:
            raw = request.bounded_stream.read(262145)
            if len(raw)>262144: raise ValueError('Plan exceeds256KiB')
            payload = json.loads(raw)
            from islemesh.custom.islemesh_plan_safety import violations
            store=PlanStore()
            if payload.get('operation')=='activate':
                candidate=store.read(payload.get('id'))
                issues=violations(candidate,store.read())
                if issues:raise ValueError(' '.join(issues))
                response.media={'ok':True,'plan':store.activate(payload.get('id'),payload.get('generation'),payload.get('revision')),'advisoryOnly':True};return
            validate(payload)
            issues=violations(payload,store.read())
            if issues:raise ValueError(' '.join(issues))
            self.on_get_graph(request,response)
            for item in payload.get('items',[]):
                identity=item.get('app') or item.get('title','')
                node=next((n for n in response.media.get('nodes',[]) if n.get('kind')=='app' and n.get('label')==identity and n.get('device') in (item.get('device'),item.get('originDevice'))),None)
                if node:item['protectedRoles']=[r for r in node.get('component_roles',[]) if r in ('frontend','backend')]
            # Recalculate app budgets from current definitions, not client-supplied costs.
            self.on_get_catalog(request, response)
            definitions = {e['name']:e for e in response.media['entries']}
            for item in payload.get('items', []):
                if item.get('requirementsBased'):
                    scale = item.get('multiplier', 1)
                    if type(scale) not in (int, float) or not 1 <= scale <= 2:
                        raise ValueError('Resource multiplier must be between1 and2')
                    entry = definitions.get(item.get('app'))
                    req = self._planning_requirements(entry) if entry else {'minimum':dict(ramMiB=None,diskMiB=None,cpus=None)}
                    for key, value in req['minimum'].items():
                        item[key] = round(value * scale, 3) if value is not None else None
            response.media = {'ok':True,'plan':store.save(payload,as_new=payload.get('operation')=='saveAs',rows=self),'advisoryOnly':True}
        except Conflict as exc:
            response.status='409 Conflict';response.media={'ok':False,'error':str(exc)}
        except (ValueError, TypeError) as exc:
            response.status='400 Bad Request';response.media={'ok':False,'error':str(exc)}
        except (OSError, RuntimeError):
            response.status='503 Service Unavailable';response.media={'ok':False,'error':'Plan was not saved: persistent storage unavailable.'}

    # ---- helpers ----------------------------------------------------

    def _payload(self, request):
        try:
            raw = request.bounded_stream.read()
            return (json.loads(raw) if raw else {}), None
        except Exception as e:
            return None, 'bad JSON payload: %s' % e

    def _table(self, class_name):
        return (getattr(self.manager, 'objectTables', None)
                or {}).get(class_name, {})

    # Persistence truth (handoff 2026-11-09, item B): a save that raises or returns False and a
    # delete that raises or reports the database unavailable are RECORDED on the tracker of the
    # mutating door running on this thread (_persistence()), so the door answers 500/persisted:false
    # instead of a green receipt for rows that will vanish (or return) on restart. Outside a tracked
    # door the words still go to the log, as before. Thread-local, so it needs no instance state
    # (treeObject attribute handling is not relied on) and nests: an inner door's failures (the mock
    # seeder re-posts through the ingest doors) are handed to the outer one on exit.
    @contextlib.contextmanager
    def _persistence(self):
        previous = getattr(_TRACKING, 'failures', None)
        failures = []
        _TRACKING.failures = failures
        try:
            yield failures
        finally:
            _TRACKING.failures = previous
            if previous is not None:
                previous.extend(failures)

    def _record_failure(self, words):
        print('[islemesh] ' + words, flush=True)
        failures = getattr(_TRACKING, 'failures', None)
        if failures is not None:
            failures.append(words)

    def _save(self, row):
        """Persist a row; True when the DB accepted it, False (recorded) otherwise."""
        db = getattr(self.manager, 'db', None)
        if db is None or not hasattr(db, 'saveInstanceInDB'):
            self._record_failure('%s %s not persisted: no database'
                                 % (type(row).__name__, getattr(row, 'name', '?')))
            return False
        try:
            result = db.saveInstanceInDB(row)
        except Exception as e:  # noqa: BLE001 - the words are the point
            self._record_failure('%s %s not persisted: %s: %s'
                                 % (type(row).__name__, getattr(row, 'name', '?'),
                                    type(e).__name__, e))
            return False
        if result is False:
            self._record_failure('%s %s not persisted: database refused the save'
                                 % (type(row).__name__, getattr(row, 'name', '?')))
            return False
        return True

    def _delete(self, row):
        """Tree removal is the caller's pop; this scrubs the DB row
        (the CRUDE-DELETE discipline: deleteRowsWhere by id, failure
        recorded not raised — the row would return on restart).
        True when scrubbed or nothing to scrub, False when recorded."""
        db = getattr(self.manager, 'db', None)
        row_id = getattr(row, 'id', None)
        if db is None or not hasattr(db, 'deleteRowsWhere') \
                or not row_id:
            return True
        try:
            result = db.deleteRowsWhere(type(row).__name__, 'id', row_id)
        except Exception as e:  # noqa: BLE001 - the words are the point
            self._record_failure('%s id=%s not scrubbed from DB (%s)'
                                 % (type(row).__name__, row_id, e))
            return False
        if result is False or (isinstance(result, int) and result < 0):
            self._record_failure('%s id=%s not scrubbed from DB (database unavailable)'
                                 % (type(row).__name__, row_id))
            return False
        return True

    def _pop_and_delete(self, table, key):
        """Remove key from the live table if it is STILL there and scrub its row. A key that
        vanished since the snapshot was taken is not an error: someone already removed it."""
        row = table.pop(key, None)
        if row is not None:
            self._delete(row)

    def _not_persisted(self, response, failures, **fields):
        response.status = '500 Internal Server Error'
        response.media = dict(fields, ok=False, persisted=False,
                              error='accepted in memory but not persisted: '
                                    + '; '.join(failures) + ' (retry the ingest)')

    def _refuse(self, response, error, status='400 Bad Request'):
        response.status = status
        response.media = {'ok': False, 'error': error}

    def _replace_device_rows(self, class_names, device_name):
        """Drop a device's existing rows of the given classes (the
        replace-per-device semantics — mock or real, the newest
        ingest for a device is THE truth for it)."""
        for class_name in class_names:
            table = self._table(class_name)
            doomed = [key for key, row in list(table.items())
                      if getattr(row, 'device_name', '')
                      == device_name]
            for key in doomed:
                self._pop_and_delete(table, key)

    #: Fields reset when a device flips mock<->real — a real ingest
    #: must never inherit mock-era facts it didn't supply (and vice
    #: versa).
    _DEVICE_RESET = {'isle_name': '', 'agent_mode': '',
                     'agent_present': False, 'hosts_router': False,
                     'router_running': False,
                     'connectivity_mode': '', 'notes': '', 'agent_address': '',
                     'capability_evidence_json': '{}', 'capability_received_at': ''}

    def _upsert_device(self, device_name, is_mock, **fields):
        table = self._table('IsleDevice')
        found = None
        for row in table.values():
            if getattr(row, 'name', '') == device_name:
                found = row
                break
        if found is None:
            found = IsleDevice(name=device_name,
                               manager=self.manager)
        elif bool(getattr(found, 'is_mock', False)) != bool(is_mock):
            for key, default in self._DEVICE_RESET.items():
                setattr(found, key, default)
        found.last_seen = _now_iso()
        found.is_mock = bool(is_mock)
        for key, value in fields.items():
            if value is not None:
                setattr(found, key, value)
        self._save(found)
        return found

    def _receipt(self, device_name, kind, payload_bytes, counts,
                 is_mock, notes=''):
        sha = hashlib.sha256(payload_bytes).hexdigest()
        row = IsleIngestReceipt(
            name='%s/%s/%s' % (device_name, kind, sha[:12]),
            device_name=device_name, kind=kind,
            payload_sha256=sha,
            row_counts_json=json.dumps(counts, sort_keys=True),
            mock_network=bool(is_mock), ingested_at=_now_iso(),
            notes=notes, manager=self.manager)
        self._save(row)
        return row

    def _ingest_header(self, payload, response):
        """Common ingest envelope: device (required) + the mock
        flag real data never carries."""
        device_name = (payload or {}).get('device', '').strip()
        if not device_name:
            self._refuse(response,
                         "ingest requires 'device' (the isle "
                         "hostname the data describes)")
            return None, False
        return device_name, bool((payload or {}).get(
            'mock_network', False))

    # ---- ingest -----------------------------------------------------

    @_serialized
    def on_post_ingest_registry(self, request, response):
        payload, err = self._payload(request)
        if err:
            return self._refuse(response, err)
        device_name, is_mock = self._ingest_header(payload, response)
        if device_name is None:
            return
        registry = payload.get('registry')
        if not isinstance(registry, dict):
            return self._refuse(
                response, "ingest requires 'registry' (the parsed "
                "registry.json object)")
        parsed = parse_registry(registry, device_name,
                                is_mock=is_mock)
        with self._persistence() as failures:
            self._ingest_registry_rows(parsed, registry, device_name, is_mock, response)
        if failures:
            self._not_persisted(response, failures, counts=response.media.get('counts'),
                                mock_network=is_mock)

    def _ingest_registry_rows(self, parsed, registry, device_name, is_mock, response):
        self._replace_device_rows(_REGISTRY_CLASSES, device_name)
        for app in parsed['apps']:
            row = IsleApp(manager=self.manager, **{
                key: value for key, value in app.items()
                if key != 'modes'})
            row.modes_json = json.dumps(app['modes'])
            self._save(row)
        for svc in parsed['services']:
            self._save(IsleAppService(manager=self.manager, **svc))
        # Same dedup discipline for APPS: a (name, device) pair may
        # appear ONCE — concurrent pushes or deferred-flush
        # resurrection can double-insert; keep the newest.
        app_table = self._table('IsleApp')
        seen_pairs = set()
        doomed_apps = []
        for key, row in sorted(list(app_table.items()),
                               reverse=True):
            pair = (getattr(row, 'name', ''),
                    getattr(row, 'device_name', ''))
            if pair in seen_pairs:
                doomed_apps.append(key)
            else:
                seen_pairs.add(pair)
        for key in doomed_apps:
            self._pop_and_delete(app_table, key)
        # Referential sweep: a service must belong to a live app AND
        # carry its device (deviceless rows are pre-schema orphans or
        # restart-flush resurrections — every legit row has one). A
        # name may appear ONCE: replace-then-insert guarantees it,
        # resurrected duplicates from deferred sqlite flushes break
        # it, so dedup keeps the newest.
        app_names = {getattr(row, 'name', '')
                     for row in self._table('IsleApp').values()}
        svc_table = self._table('IsleAppService')
        seen_names = set()
        orphans = []
        for key, row in sorted(list(svc_table.items()),
                               reverse=True):
            svc_name = getattr(row, 'name', '')
            if (getattr(row, 'app_name', '') not in app_names
                    or not getattr(row, 'device_name', '')
                    or svc_name in seen_names):
                orphans.append(key)
            else:
                seen_names.add(svc_name)
        for key in orphans:
            self._pop_and_delete(svc_table, key)
        # A readable registry proves the agent is CONFIGURED, not
        # that its container runs — agent_present stays the device
        # ingest's fact; this notes the registry only.
        self._upsert_device(device_name, is_mock)
        counts = {'IsleApp': len(parsed['apps']),
                  'IsleAppService': len(parsed['services'])}
        receipt = self._receipt(
            device_name, 'registry',
            json.dumps(registry, sort_keys=True).encode(), counts,
            is_mock)
        response.media = {'ok': True, 'counts': counts,
                          'receipt': receipt.name,
                          'mock_network': is_mock}

    @_serialized
    def on_post_ingest_fragments(self, request, response):
        payload, err = self._payload(request)
        if err:
            return self._refuse(response, err)
        device_name, is_mock = self._ingest_header(payload, response)
        if device_name is None:
            return
        fragments = payload.get('fragments')
        if not isinstance(fragments, dict):
            return self._refuse(
                response, "ingest requires 'fragments' "
                "({'<app>.conf': '<nginx text>', ...})")
        permits = parse_fragments(fragments, device_name,
                                  is_mock=is_mock)
        with self._persistence() as failures:
            self._replace_device_rows(_FRAGMENT_CLASSES, device_name)
            for permit in permits:
                self._save(IsleProtocolPermit(manager=self.manager,
                                              **permit))
            self._upsert_device(device_name, is_mock)
            counts = {'IsleProtocolPermit': len(permits)}
            receipt = self._receipt(
                device_name, 'fragments',
                json.dumps(fragments, sort_keys=True).encode(), counts,
                is_mock)
        response.media = {'ok': True, 'counts': counts,
                          'receipt': receipt.name,
                          'mock_network': is_mock}
        if failures:
            self._not_persisted(response, failures, counts=counts, mock_network=is_mock)

    @_serialized
    def on_post_ingest_device(self, request, response):
        payload, err = self._payload(request)
        if err:
            return self._refuse(response, err)
        device_name, is_mock = self._ingest_header(payload, response)
        if device_name is None:
            return
        if payload.get('retire'):
            # The device left the mesh (or was ingested under a
            # wrong name): drop its row + everything attributed to
            # it. Receipts stay — they are history.
            table = self._table('IsleDevice')
            with self._persistence() as failures:
                doomed = [key for key, row in list(table.items())
                          if getattr(row, 'name', '') == device_name]
                for key in doomed:
                    self._pop_and_delete(table, key)
                self._replace_device_rows(
                    _REGISTRY_CLASSES + _FRAGMENT_CLASSES
                    + _DEVICE_CLASSES + _PROFILE_CLASSES, device_name)
                self._receipt(device_name, 'device', b'retire',
                              {'retired': len(doomed)}, is_mock,
                              notes='device retired')
            response.media = {'ok': True,
                              'retired': bool(doomed)}
            if failures:
                self._not_persisted(response, failures, retired=bool(doomed))
            return
        evidence_json = None
        received_at = None
        if 'capability_evidence' in payload:
            try:
                report = validate_evidence(payload['capability_evidence'])
                evidence_json = json.dumps(report, allow_nan=False)
                received_at = _now_iso()
            except (ValueError, TypeError, OverflowError) as error:
                return self._refuse(response, 'invalid capability evidence: %s' % error)
        if 'uplinks' in payload and not isinstance(payload['uplinks'], list):
            return self._refuse(response, 'uplinks must be an array when supplied')
        facts = payload.get('facts') or {}
        if not isinstance(facts, dict):
            return self._refuse(response, 'facts must be an object')
        mode = facts.get('connectivity_mode')
        if mode and mode not in CONNECTIVITY_MODES:
            return self._refuse(
                response, 'unknown connectivity_mode %r (one of '
                '%s)' % (mode, ', '.join(CONNECTIVITY_MODES)))
        agent_mode = facts.get('agent_mode')
        if agent_mode and agent_mode not in AGENT_MODES:
            return self._refuse(
                response, 'unknown agent_mode %r' % agent_mode)
        # exposures: a device may report its outside doors + whether
        # it is a designated entrypoint (the URL-manager surface)
        exposures = payload.get('exposures')
        exposures_json = (json.dumps(exposures)
                          if isinstance(exposures, list) else None)
        # network resource ledger (pools + published ports)
        net = payload.get('net') or {}
        pools = net.get('pools')
        ports = net.get('ports')
        pools_json = (json.dumps(pools)
                      if isinstance(pools, list) else None)
        ports_json = (json.dumps(ports)
                      if isinstance(ports, list) else None)
        with self._persistence() as failures:
            self._ingest_device_rows(payload, device_name, is_mock, facts, mode, agent_mode,
                                     exposures_json, pools_json, ports_json, evidence_json,
                                     received_at, report if evidence_json else None, response)
        if failures:
            self._not_persisted(response, failures, counts=response.media.get('counts'),
                                mock_network=is_mock)

    def _ingest_device_rows(self, payload, device_name, is_mock, facts, mode, agent_mode,
                            exposures_json, pools_json, ports_json, evidence_json,
                            received_at, report, response):
        self._upsert_device(
            device_name, is_mock,
            isle_name=facts.get('isle_name'),
            machine_name=facts.get('machine_name'),
            agent_mode=agent_mode,
            agent_present=facts.get('agent_present'),
            hosts_router=facts.get('hosts_router'),
            router_running=facts.get('router_running'),
            agent_address=_agent_address(payload, facts),
            connectivity_mode=mode,
            is_entrypoint=facts.get('is_entrypoint'),
            exposures_json=exposures_json,
            pools_json=pools_json,
            ports_json=ports_json,
            notes=facts.get('notes'),
            capability_evidence_json=evidence_json,
            capability_received_at=received_at)
        if evidence_json and not is_mock:
            try:
                from islemesh.custom.islemesh_usage import UsageStore
                UsageStore().ingest(device_name,report.get('facts',{}).get('resources.detail_json',{}))
            except (OSError,ValueError,TypeError,KeyError):
                pass  # Resource history must not interrupt device membership reports.
        profile = {}
        told = report.get('facts', {}) if evidence_json and not is_mock and isinstance(report, dict) else {}
        if isinstance(told, dict) and ('isle.storage_drives' in told or 'isle.network_links' in told):
            # Drives, partitions, Docker volumes and network links, as rows (isle storage survey); a fact that
            # cannot be read leaves the device's rows as they were.
            try:
                from islemesh.custom import islemesh_storage_profile as profiles
                profile = profiles.ingest(self, device_name, told, {name: globals()[name] for name in profiles.CLASSES})
            except Exception as e:  # noqa: BLE001 - recorded, so the report answers not persisted
                self._record_failure('storage profile rows not kept: %s: %s' % (type(e).__name__, e))
        uplinks = payload.get('uplinks') or []
        # Capability-only and partial fact reports do not replace topology.
        # An explicit empty array still authoritatively clears the uplinks.
        if 'uplinks' in payload:
            self._replace_device_rows(_DEVICE_CLASSES, device_name)
        kept = 0
        for uplink in uplinks:
            if not isinstance(uplink, dict):
                continue
            kind = uplink.get('kind', 'ethernet')
            if kind not in UPLINK_KINDS:
                continue
            interface = uplink.get('interface', '')
            self._save(IsleUplink(
                name='%s@%s' % (device_name, interface),
                device_name=device_name, interface=interface,
                kind=kind, link_up=bool(uplink.get('link_up')),
                latency_ms=float(uplink.get('latency_ms') or 0.0),
                jitter_ms=float(uplink.get('jitter_ms') or 0.0),
                loss_pct=float(uplink.get('loss_pct') or 0.0),
                measured_at=uplink.get('measured_at', ''),
                is_mock=is_mock, manager=self.manager))
            kept += 1
        counts = dict({'IsleDevice': 1, 'IsleUplink': kept}, **profile)
        receipt = self._receipt(
            device_name, 'device',
            json.dumps(payload, sort_keys=True).encode(), counts,
            is_mock)
        response.media = {'ok': True, 'counts': counts,
                          'receipt': receipt.name,
                          'mock_network': is_mock}

    # ---- storage migration doors (stm-2b) ----------------------------------
    # The backend STORES evidence and a read-only hint; it decides nothing. Identity here is weak until real
    # auth exists: the body names a device, and the presented Bearer is only RECORDED (sha256 fingerprint, never
    # the token, never logged). The core CLI verifies the poster against the CA members list before it acts.

    def _poster(self, request, body_subject):
        token = _bearer(request)
        return (hashlib.sha256(token.encode()).hexdigest() if token else ''), (body_subject or '')

    def _view_dict(self, row):
        try:
            pending = json.loads(getattr(row, 'pending_json', 'null') or 'null')
        except ValueError:
            pending = None
        try:
            addresses = json.loads(getattr(row, 'addresses_json', 'null') or 'null')
        except ValueError:
            addresses = None
        plan = None
        if getattr(row, 'planId', ''):
            plan = {'id': row.planId, 'revision': row.planRevision, 'digest': row.planDigest}
        return {'dataset': row.dataset, 'domain': row.domain, 'device': row.device, 'state': row.state,
                'generation': row.generation, 'plan': plan, 'pending': pending,
                'sourceDevice': row.source_device, 'addresses': addresses,
                'updatedAt': row.updated_at, 'postedBy': row.posted_by}

    _VIEW_MAX_AGE = 600  # seconds; the core rewrites the file every 120 s

    def _storage_view_file(self):
        """The core writes the view into the data directory (docker exec, atomic rename, only after the lock
        commit), like isle-catalog-releases.json.  Shape {schemaVersion: 1, writtenAt, writtenBy, datasets:
        {dataset: entry}}.  Returns None when the file is ABSENT; a dataset -> view dict when valid; raises
        ValueError when present but torn, malformed or older than 600 s (fail closed, never merged with rows)."""
        from pathlib import Path
        from datetime import datetime, timezone
        db = os.environ.get('DATABASE_PATH')
        if not db:
            return None
        path = Path(db).parent / 'isle-storage-placement-view.json'
        try:
            text = path.read_text()
        except FileNotFoundError:
            return None
        except OSError as error:
            raise ValueError('placement view unreadable') from error
        try:
            document = json.loads(text)
            if not isinstance(document, dict) or document.get('schemaVersion') != 1 \
                    or isinstance(document.get('schemaVersion'), bool):
                raise ValueError('schema')
            written = document.get('writtenAt')
            if not isinstance(written, str):
                raise ValueError('writtenAt')
            stamp = datetime.fromisoformat(written.replace('Z', '+00:00'))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            if abs((datetime.now(timezone.utc) - stamp).total_seconds()) > self._VIEW_MAX_AGE:
                raise ValueError('stale')
            by, datasets = document.get('writtenBy'), document.get('datasets')
            if not isinstance(by, str) or not by or not isinstance(datasets, dict) \
                    or len(datasets) > _MAX_VIEW_ENTRIES:
                raise ValueError('shape')
            out = {}
            for key, raw in datasets.items():
                if not isinstance(raw, dict) or raw.get('dataset', key) != key:
                    raise ValueError('entry')
                entry = self._view_entry(dict(raw, dataset=key))
                plan = ({'id': entry['planId'], 'revision': entry['planRevision'], 'digest': entry['planDigest']}
                        if entry['planId'] else None)
                out[key] = {
                    'dataset': key, 'domain': entry['domain'], 'device': entry['device'],
                    'state': entry['state'], 'generation': entry['generation'], 'plan': plan,
                    'pending': json.loads(entry['pending_json']), 'sourceDevice': entry['source_device'],
                    'addresses': json.loads(entry['addresses_json']), 'updatedAt': written,
                    'postedBy': 'file:%s' % by[:100]}
            return out
        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError('placement view unavailable') from error

    def _storage_views_source(self):
        """(source, views): ('file', ...) when the core-written file is valid, ('door', rows) when it is
        absent, ('unavailable', {}) when present but torn, malformed or stale.  Never merged."""
        try:
            from_file = self._storage_view_file()
        except ValueError:
            return 'unavailable', {}
        if from_file is not None:
            return 'file', from_file
        return 'door', {r.dataset: self._view_dict(r) for r in list(self._table('IsleStoragePlacementView').values())}

    def _storage_views(self):
        """dataset -> placement view dict (lock-free read).  The GET door and the planned actions / status
        derivation read through the same source selection; an unavailable view is empty (fails closed)."""
        return self._storage_views_source()[1]

    def _storage_receipt_documents(self):
        out = []
        for row in list(self._table('IsleStorageReceipt').values()):
            try:
                document = json.loads(row.receipt_json)
            except ValueError:
                continue
            if isinstance(document, dict):
                out.append(document)
        return out

    def _core_names(self):
        return {getattr(r, 'name', '') for r in list(self._table('IsleDevice').values())
                if getattr(r, 'agent_mode', '') == 'core' and not getattr(r, 'is_mock', False)}

    def _view_entry(self, raw):
        """Validate one placement view entry; returns the normalized dict or raises ValueError."""
        from islemesh.custom.islemesh_storage_plan import DATASET, DOMAIN, HEX64, PLAN_ID
        if not isinstance(raw, dict):
            raise ValueError('each view entry must be an object')
        dataset, domain = raw.get('dataset'), raw.get('domain')
        if not isinstance(dataset, str) or not DATASET.match(dataset):
            raise ValueError('view entry dataset must match [a-z0-9][a-z0-9-]{0,63}')
        if not isinstance(domain, str) or len(domain) > 253 or not DOMAIN.match(domain):
            raise ValueError('view entry domain must be a .isle hostname')
        device = raw.get('device')
        if not isinstance(device, str) or not _DEVICE_TOKEN.match(device):
            raise ValueError('view entry device is not a device name')
        if raw.get('state') not in _PLACEMENT_STATES:
            raise ValueError('view entry state must be one of %s' % ', '.join(_PLACEMENT_STATES))
        if not _is_int(raw.get('generation')):
            raise ValueError('view entry generation must be an integer of at least 0')
        plan = raw.get('plan')
        if plan is not None:
            if not (isinstance(plan, dict) and isinstance(plan.get('id'), str) and PLAN_ID.match(plan['id'])
                    and _is_int(plan.get('revision')) and isinstance(plan.get('digest'), str)
                    and HEX64.match(plan['digest'])):
                raise ValueError('view entry plan must be {id 32 hex, revision int, digest 64 hex}')
        pending = raw.get('pending')
        if pending is not None and not isinstance(pending, dict):
            raise ValueError('view entry pending must be an object or null')
        source = raw.get('sourceDevice', '')
        if source is None:
            source = ''
        if not isinstance(source, str) or (source and not _DEVICE_TOKEN.match(source)):
            raise ValueError('view entry sourceDevice is not a device name')
        addresses = raw.get('addresses')
        if addresses is not None:
            if not (isinstance(addresses, dict) and set(addresses) <= {'source', 'target'}
                    and all(v is None or (isinstance(v, str) and len(v) <= 64) for v in addresses.values())):
                raise ValueError('view entry addresses must be {source, target} strings or null')
        pending_json = _canonical(pending)
        if len(pending_json) > 4096:
            raise ValueError('view entry pending is too large')
        return {'dataset': dataset, 'domain': domain, 'device': device, 'state': raw['state'],
                'generation': raw['generation'], 'planId': (plan or {}).get('id', ''),
                'planRevision': (plan or {}).get('revision', 0), 'planDigest': (plan or {}).get('digest', ''),
                'pending_json': pending_json, 'source_device': source,
                'addresses_json': _canonical(addresses)}

    @_serialized
    def on_post_storage_placement(self, request, response):
        """The core pushes a read-only placement view (a FULL view: it replaces every stored entry). Accepted only
        when body.device is the core device AND a Bearer is presented (recorded as a fingerprint, not verified)."""
        payload, err = self._payload(request)
        if err or not isinstance(payload, dict):
            return self._refuse(response, err or 'placement view must be a JSON object')
        device = payload.get('device')
        if not _bearer(request):
            return self._refuse(response, 'the placement view needs the core identity (Authorization: Bearer)',
                                '401 Unauthorized')
        if not isinstance(device, str) or device not in self._core_names():
            return self._refuse(response, 'the placement view is accepted from the core device only',
                                '403 Forbidden')
        entries = payload.get('entries')
        if not isinstance(entries, list) or len(entries) > _MAX_VIEW_ENTRIES:
            return self._refuse(response, "'entries' must be a list of at most %d placement view entries" % _MAX_VIEW_ENTRIES)
        try:
            clean = [self._view_entry(e) for e in entries]
        except ValueError as error:
            return self._refuse(response, str(error))
        if len({e['dataset'] for e in clean}) != len(clean):
            return self._refuse(response, 'placement view lists a dataset twice')
        fingerprint, _ = self._poster(request, device)
        stamp, by = _now_iso(), '%s:%s' % (device, fingerprint[:16])
        table = self._table('IsleStoragePlacementView')
        with self._persistence() as failures:
            wanted = set()
            for entry in clean:
                wanted.add(entry['dataset'])
                fields = dict(entry, planId=entry['planId'], updated_at=stamp, posted_by=by)
                row = next((r for r in list(table.values()) if getattr(r, 'name', '') == entry['dataset']), None)
                if row is None:
                    row = IsleStoragePlacementView(name=entry['dataset'], manager=self.manager)
                for key, value in fields.items():
                    setattr(row, key, value)
                self._save(row)
            for key, row in list(table.items()):
                if getattr(row, 'name', '') not in wanted:
                    self._pop_and_delete(table, key)
        response.media = {'ok': True, 'count': len(clean)}
        if failures:
            self._not_persisted(response, failures, count=len(clean))

    def on_get_storage_placement(self, request, response):
        """The read-only hint. ?dataset= and/or ?domain= select the single entry (404 when none)."""
        source, found_views = self._storage_views_source()
        if source == 'unavailable':
            response.status = '503 Service Unavailable'
            response.media = {'ok': False, 'error': 'placement view unavailable'}
            return
        views = sorted(found_views.values(), key=lambda v: v['dataset'])
        dataset, domain = request.get_param('dataset'), request.get_param('domain')
        if dataset is None and domain is None:
            response.media = {'ok': True, 'source': source, 'view': views}
            return
        found = next((v for v in views if (dataset is None or v['dataset'] == dataset)
                      and (domain is None or v['domain'] == domain)), None)
        if found is None:
            response.status = '404 Not Found'
            response.media = {'ok': False, 'error': 'no placement view for that dataset or domain'}
            return
        response.media = {'ok': True, 'source': source, 'view': found}

    def _validate_receipt(self, body):
        """Shape-check a section 2.6 receipt; returns (action_id_match, plan) or raises ValueError."""
        from islemesh.custom.islemesh_storage_plan import DATASET, ITEM_ID, PLAN_ID, HEX64
        if body.get('kind') not in _STORAGE_KINDS:
            raise ValueError('receipt kind must be one of %s' % ', '.join(_STORAGE_KINDS))
        action = _ACTION_ID.match(body.get('actionId') if isinstance(body.get('actionId'), str) else '')
        if not action:
            raise ValueError("receipt actionId must be 'isle.storage.<verb>:<dataset>@<device>:<64 hex>'")
        dataset = body.get('dataset')
        if not isinstance(dataset, str) or not DATASET.match(dataset) or dataset != action.group(1):
            raise ValueError('receipt dataset must be the dataset named by its actionId')
        plan = body.get('plan')
        if not (isinstance(plan, dict) and isinstance(plan.get('id'), str) and PLAN_ID.match(plan['id'])
                and _is_int(plan.get('revision')) and isinstance(plan.get('digest'), str)
                and HEX64.match(plan['digest']) and isinstance(plan.get('itemId'), str)
                and ITEM_ID.match(plan['itemId'])):
            raise ValueError('receipt plan must be {id 32 hex, revision int, itemId, digest 64 hex}')
        if plan['digest'] != action.group(3):
            raise ValueError('receipt plan.digest must equal the digest in its actionId')
        if not _is_int(body.get('epoch')):
            raise ValueError('receipt epoch must be an integer of at least 0')
        if not _hex_or_none(body.get('contentSha')) or not _hex_or_none(body.get('manifestSha')):
            raise ValueError('receipt contentSha and manifestSha must be 64 lowercase hex characters or null')
        if type(body.get('ok')) is not bool:
            raise ValueError('receipt ok must be true or false')
        attempt = body.get('attempt', 1)
        if not _is_int(attempt, 1):
            raise ValueError('receipt attempt must be an integer of at least 1')
        return action, plan

    def _plan_holds(self, plan):
        """None when the core's stored plan revision has an item whose storage digest equals plan.digest,
        otherwise the refusal words. Raises OSError/RuntimeError when plan storage is unavailable."""
        from islemesh.custom.islemesh_planning import PlanStore
        from islemesh.custom.islemesh_storage_plan import storage_digest
        words = 'receipt names a plan or digest the core does not hold'
        try:
            stored = PlanStore().read(plan['id'], plan['revision'])
        except ValueError:
            return words
        item = next((i for i in stored.get('items', []) if isinstance(i, dict) and i.get('id') == plan['itemId']
                     and i.get('kind') == 'storage'), None)
        try:
            ok = item is not None and storage_digest(stored.get('id', plan['id']), stored.get('revision', plan['revision']), item) == plan['digest']
        except ValueError:
            ok = False
        return None if ok else words

    @_serialized
    def on_post_storage_receipt(self, request, response):
        """Store a section 2.6 receipt as unverified evidence. Decides nothing."""
        body, err = self._payload(request)
        if err or not isinstance(body, dict):
            return self._refuse(response, err or 'receipt must be a JSON object')
        try:
            canonical = _canonical(body)
            if len(canonical) > _MAX_STORAGE_BODY:
                raise ValueError('receipt exceeds 256 KiB')
            action, plan = self._validate_receipt(body)
        except (ValueError, TypeError) as error:
            return self._refuse(response, str(error))
        try:
            words = self._plan_holds(plan)
        except (OSError, RuntimeError):
            return self._refuse(response, 'Shared plan storage is not available.', '503 Service Unavailable')
        if words:
            return self._refuse(response, words, '409 Conflict')
        attempt = body.get('attempt', 1)
        name = '%s/%s/%d' % (body['dataset'], hashlib.sha256(body['actionId'].encode()).hexdigest()[:16], attempt)
        table = self._table('IsleStorageReceipt')
        existing = next((r for r in list(table.values()) if getattr(r, 'name', '') == name), None)
        if existing is not None:
            if existing.receipt_json != canonical:
                return self._refuse(response, 'a different receipt is already stored for this actionId and attempt',
                                    '409 Conflict')
            with self._persistence() as failures:
                existing.seen = existing.seen + 1
                self._save(existing)
            response.media = {'ok': True, 'stored': True, 'idempotent': True, 'verified': False,
                              'seen': existing.seen, 'receipt': name}
            if failures:
                self._not_persisted(response, failures, receipt=name)
            return
        target = body.get('target') if isinstance(body.get('target'), dict) else {}
        subject = target.get('device') if isinstance(target.get('device'), str) else body.get('device')
        fingerprint, subject = self._poster(request, subject if isinstance(subject, str) else '')
        stage = body.get('stage')
        with self._persistence() as failures:
            row = IsleStorageReceipt(
                name=name, kind=body['kind'], action_id=body['actionId'], attempt=attempt,
                dataset=body['dataset'], device=action.group(2), plan_id=plan['id'],
                plan_revision=plan['revision'], plan_digest=plan['digest'], epoch=body['epoch'],
                content_sha=body.get('contentSha') or '', manifest_sha=body.get('manifestSha') or '',
                ok=body['ok'], stage=stage[:100] if isinstance(stage, str) else '', receipt_json=canonical,
                poster_fingerprint=fingerprint, poster_subject=subject[:100], verified=False, seen=1,
                received_at=_now_iso(), manager=self.manager)
            self._save(row)
        response.media = {'ok': True, 'stored': True, 'idempotent': False, 'verified': False, 'seen': 1,
                          'receipt': name}
        if failures:
            self._not_persisted(response, failures, receipt=name)

    def _validate_witness(self, body):
        from islemesh.custom.islemesh_storage_plan import DATASET
        dataset = body.get('dataset')
        if not isinstance(dataset, str) or not DATASET.match(dataset):
            raise ValueError('witness dataset must match [a-z0-9][a-z0-9-]{0,63}')
        if not isinstance(body.get('device'), str) or not _DEVICE_TOKEN.match(body['device']):
            raise ValueError('witness device is not a device name')
        if not _is_int(body.get('generation')):
            raise ValueError('witness generation must be an integer of at least 0')
        if 'epoch' in body and body['epoch'] != body['generation']:
            raise ValueError('witness epoch, when given, must equal generation')
        if not isinstance(body.get('contentSha'), str) or not _hex_or_none(body['contentSha']):
            raise ValueError('witness contentSha must be 64 lowercase hex characters')
        action = _ACTION_ID.match(body.get('actionId') if isinstance(body.get('actionId'), str) else '')
        if not action or action.group(1) != dataset:
            raise ValueError("witness actionId must be 'isle.storage.<verb>:<dataset>@<device>:<64 hex>' for the same dataset")
        address = body.get('resolvedAddress')
        if address is not None:
            try:
                ipaddress.IPv4Address(address)
            except (ValueError, TypeError):
                raise ValueError('witness resolvedAddress must be an IPv4 address or null')
        at = body.get('at')
        try:
            datetime.fromisoformat(at.replace('Z', '+00:00'))
        except (AttributeError, ValueError):
            raise ValueError('witness at must be an ISO 8601 time')
        if not isinstance(body.get('sampled'), list) or len(body['sampled']) > 16:
            raise ValueError('witness sampled must be a list of at most 16 samples')
        return address

    @_serialized
    def on_post_storage_witness(self, request, response):
        """Store a witness as unverified evidence. Identical re-post is idempotent; a different witness for the
        same (dataset, generation, device) is a conflict (a witness is evidence of a moment)."""
        body, err = self._payload(request)
        if err or not isinstance(body, dict):
            return self._refuse(response, err or 'witness must be a JSON object')
        try:
            canonical = _canonical(body)
            if len(canonical) > _MAX_STORAGE_BODY:
                raise ValueError('witness exceeds 256 KiB')
            address = self._validate_witness(body)
        except (ValueError, TypeError) as error:
            return self._refuse(response, str(error))
        name = '%s/%d/%s' % (body['dataset'], body['generation'], body['device'])
        table = self._table('IsleStorageWitness')
        existing = next((r for r in list(table.values()) if getattr(r, 'name', '') == name), None)
        if existing is not None:
            if existing.witness_json != canonical:
                return self._refuse(response, 'conflicting witness for this epoch and device', '409 Conflict')
            with self._persistence() as failures:
                existing.seen = existing.seen + 1
                self._save(existing)
            response.media = {'ok': True, 'stored': True, 'idempotent': True, 'verified': False,
                              'seen': existing.seen, 'witness': name}
            if failures:
                self._not_persisted(response, failures, witness=name)
            return
        fingerprint, subject = self._poster(request, body['device'])
        with self._persistence() as failures:
            row = IsleStorageWitness(
                name=name, dataset=body['dataset'], device=body['device'], generation=body['generation'],
                content_sha=body['contentSha'], action_id=body['actionId'], resolved_address=address or '',
                route_json=_canonical(body.get('route')), at=body['at'], witness_json=canonical,
                poster_fingerprint=fingerprint, poster_subject=subject, verified=False, seen=1,
                received_at=_now_iso(), manager=self.manager)
            self._save(row)
        response.media = {'ok': True, 'stored': True, 'idempotent': False, 'verified': False, 'seen': 1,
                          'witness': name}
        if failures:
            self._not_persisted(response, failures, witness=name)

    def _stored_documents(self, class_name, json_attr, key, request):
        dataset = request.get_param('dataset')
        out = []
        for row in sorted(list(self._table(class_name).values()), key=lambda r: getattr(r, 'received_at', '')):
            if dataset is not None and row.dataset != dataset:
                continue
            try:
                document = json.loads(getattr(row, json_attr))
            except ValueError:
                document = None
            out.append({'name': row.name, key: document, 'dataset': row.dataset, 'device': row.device,
                        'posterPresented': {'fingerprint': row.poster_fingerprint, 'subject': row.poster_subject},
                        'verified': bool(row.verified), 'seen': row.seen, 'receivedAt': row.received_at})
        return out

    def on_get_storage_receipts(self, request, response):
        response.media = {'ok': True, 'receipts': self._stored_documents('IsleStorageReceipt', 'receipt_json', 'receipt', request)}

    def on_get_storage_witnesses(self, request, response):
        response.media = {'ok': True, 'witnesses': self._stored_documents('IsleStorageWitness', 'witness_json', 'witness', request)}

    # ---- mock -------------------------------------------------------

    class _FakeRequest:
        """Internal re-post: wraps a payload as a Falcon-ish
        request for the ingest handlers."""

        def __init__(self, payload):
            body = json.dumps(payload).encode()

            class _Stream:
                def __init__(self, data):
                    self._data = data

                def read(self):
                    return self._data
            self.bounded_stream = _Stream(body)

    @_serialized
    def on_post_mock(self, request, response):
        """Seed the built-in MOCK isle network (Dustin 2026-08-07):
        every payload declares mock_network=true, so the summary
        banner lights up. Re-posting is idempotent (replace
        semantics). Real syncs for a device replace its mock rows —
        mock never shadows reality."""
        from islemesh.custom.islemesh_mock import (
            mock_ingests, mock_realizations,
        )

        class _Sink:
            status = '200 OK'
            media = None
        results = []
        for suffix, payload in mock_ingests():
            sink = _Sink()
            handler = getattr(self, 'on_post_ingest_%s' % suffix)
            handler(self._FakeRequest(payload), sink)
            results.append({'kind': suffix,
                            'device': payload.get('device'),
                            'ok': bool((sink.media or {}).get('ok'))})
        # Realizations are model-owned — seeded directly here.
        table = self._table('MeshAppRealization')
        for row in mock_realizations():
            existing = None
            for candidate in table.values():
                if getattr(candidate, 'name', '') == row['name']:
                    existing = candidate
                    break
            if existing is None:
                self._save(MeshAppRealization(manager=self.manager,
                                              **row))
            else:
                for key, value in row.items():
                    setattr(existing, key, value)
                self._save(existing)
        response.media = {'ok': True, 'mock_network': True,
                          'banner': MOCK_BANNER,
                          'ingests': results,
                          'realizations': len(mock_realizations())}

    # ---- engines (§20.4) --------------------------------------------

    @_serialized
    def on_post_ingest_engine(self, request, response):
        """An isle app declares it provides a polari engine. Record
        the IsleEngine row AND bind it into the consuming module's
        provider config (odoo → OdooInstanceConfig.base_url). Absent
        consumer = recorded available-but-unbound (honest)."""
        payload, err = self._payload(request)
        if err:
            return self._refuse(response, err)
        device_name, is_mock = self._ingest_header(payload, response)
        if device_name is None:
            return
        app_name = (payload or {}).get('app', '').strip()
        provides = (payload or {}).get('provides', '').strip()
        url = (payload or {}).get('url', '').strip()
        if not (app_name and provides and url):
            return self._refuse(
                response, "engine ingest requires 'app', "
                "'provides', and 'url'")
        # persistence failures are SEEN here (review 2026-11-06): the row is still placed in memory,
        # but the answer says it was not persisted, so the caller retries instead of trusting it
        save = _TrackedSave(_default_save(self.manager), 'save')
        bound, bound_to, note = bind_engine(
            self.manager, app_name, provides, url, save)
        key = '%s@%s' % (app_name, provides)
        record_engine(self.manager, save, app_name, provides, url,
                      device_name, bound, bound_to, note, is_mock=is_mock)
        if save.failures:
            response.status = '500 Internal Server Error'
            response.media = {'ok': False, 'engine': key, 'bound': bound, 'bound_to': bound_to,
                              'note': note, 'mock_network': is_mock, 'persisted': False,
                              'error': 'recorded in memory but not persisted: ' + '; '.join(save.failures)
                                       + ' (retry the ingest)'}
            return
        if bound:
            # fix 11 / tpl-1: the topology draws a binding the moment it exists (never fails the ingest)
            try:
                from topology.topology_self import on_binding_changed
                on_binding_changed(self.manager, source='engine bound (ingest)')
            except Exception:  # noqa: BLE001 - topology absent or unhappy: the bind still stands
                pass
        self._receipt(device_name, 'engine',
                      json.dumps(payload, sort_keys=True).encode(),
                      {'IsleEngine': 1, 'bound': int(bound)},
                      is_mock, notes=note)
        response.media = {'ok': True, 'engine': key, 'bound': bound,
                          'bound_to': bound_to, 'note': note,
                          'mock_network': is_mock}

    def on_post_engines_sync(self, request, response):
        """fix 11: pull the isle core's engine registry NOW (the same pull the boot does) and
        bind what it lists; retire what it no longer lists. 502 when the registry could not
        be read (nothing changed); words in every case."""
        result = sync_from_registry(self.manager, 'refresh', notify=True)
        if not result.get('ok'):
            # 502: the isle registry could not be read (nothing changed); 500: it was read but a bind /
            # record / retirement could not be persisted (listed in `failed`; retry). Both are words.
            response.status = '500 Internal Server Error' if result.get('failed') else '502 Bad Gateway'
        response.media = result

    def on_get_engines(self, request, response):
        rows = []
        for row in self._table('IsleEngine').values():
            rows.append({
                'name': getattr(row, 'name', ''),
                'app': getattr(row, 'app_name', ''),
                'device': getattr(row, 'device_name', ''),
                'provides': getattr(row, 'provides', ''),
                'url': getattr(row, 'url', ''),
                'bound': getattr(row, 'bound', False),
                'bound_to': getattr(row, 'bound_to', ''),
                'note': getattr(row, 'notes', ''),
                'is_mock': getattr(row, 'is_mock', False),
            })
        rows.sort(key=lambda r: r['name'])
        response.media = {'ok': True, 'engines': rows}

    # ---- catalog (§20.1/§20.3) --------------------------------------

    def _entry_dict(self, row):
        from .islemesh_catalog import management_metadata, KVM_CATALOG_APPS
        name = getattr(row, 'name', '')
        kind = getattr(row, 'kind', '')
        return {
            **management_metadata(name, kind),
            'name': getattr(row, 'name', ''),
            'title': getattr(row, 'title', ''),
            'description': getattr(row, 'description', ''),
            'kind': getattr(row, 'kind', ''),
            'source_ref': getattr(row, 'source_ref', ''),
            'service': getattr(row, 'service', ''),
            'port': getattr(row, 'port', 0),
            'domain': getattr(row, 'domain', ''),
            'provides_engine': getattr(row, 'provides_engine', ''),
            'realization': getattr(row, 'realization', '') or ('kvm' if kind == 'hardware-app' and name in KVM_CATALOG_APPS else ''),
            'requires_tier': getattr(row, 'requires_tier', ''),  # hw-app-1: hardware kinds need the hardware tier
            'extends': getattr(row, 'extends', ''),
            'category': getattr(row, 'category', ''),
            'source': getattr(row, 'source', ''),
            'published': getattr(row, 'published', True),
        }

    def _planning_requirements(self, entry):
        """Project app-authored requirements; absence is never a zero minimum."""
        import math
        minimum = dict(ramMiB=None, diskMiB=None, cpus=None)
        profile = next((r for r in self._table('ModuleResourceProfile').values()
                        if (getattr(r, 'subject_kind', '') == 'isle-app' and
                            getattr(r, 'subject_name', '') == 'isle-app:' + entry.get('name', ''))), None)
        if profile is None and entry.get('service'):
            profile = next((r for r in self._table('ModuleResourceProfile').values()
                            if getattr(r, 'subject_kind', '') == 'engine' and
                            getattr(r, 'subject_name', '') == entry['service']), None)
        source = ''
        def valid(v): return type(v) in (int, float) and math.isfinite(v) and v >= 0
        if profile is not None:
            source = 'ModuleResourceProfile:' + getattr(profile, 'name', entry['name'])
            ram, cpu = getattr(profile, 'min_ram_mb', None), getattr(profile, 'min_threads', None)
            disk = [getattr(profile, k, 0) for k in ('min_disk_mb', 'image_mb', 'deps_mb')]
            minimum = dict(ramMiB=ram if valid(ram) else None, cpus=cpu if valid(cpu) else None,
                           diskMiB=sum(disk) if all(valid(v) for v in disk) else None)
        descriptor = self._requirements_for(entry, 'host')
        keys = {'resources.memory_available_mib':'ramMiB', 'resources.root_disk_free_mib':'diskMiB', 'resources.logical_cpus':'cpus'}
        for need in (descriptor or {}).get('needs', []):
            key = keys.get(need.get('dep'))
            if key and need.get('check') == 'min' and valid(need.get('value')):
                minimum[key] = max(minimum[key] or 0, need['value'])
                source = source or 'App hosting requirements:' + entry['name']
        return dict(minimum=minimum, source=source, complete=all(v is not None for v in minimum.values()),
                    dependencies=(descriptor or {}).get('needs', []),
                    dependenciesComplete=bool((descriptor or {}).get('complete')))

    def _capability_devices(self):
        result = []
        for row in self._table('IsleDevice').values():
            try:
                report = json.loads(getattr(row, 'capability_evidence_json', '{}') or '{}')
                validate_evidence(report)
            except (ValueError, TypeError, OverflowError):
                report = None
            result.append({
                'name': getattr(row, 'name', ''),
                'is_mock': getattr(row, 'is_mock', False),
                'agent_mode': getattr(row, 'agent_mode', ''),
                'hosts_router': getattr(row, 'hosts_router', False),
                'agent_address': getattr(row, 'agent_address', '') or None,
                'last_seen': getattr(row, 'last_seen', ''),
                'capability_received_at': getattr(row, 'capability_received_at', ''),
                'capability_evidence': report,
            })
        return result

    def _requirements_for(self, entry, action):
        descriptor = self._base_requirements_for(entry, action)
        if not descriptor or action != 'host':
            return descriptor
        # Reuse Polari's resource-profile rows with a distinct subject namespace.
        profile = next((r for r in self._table('ModuleResourceProfile').values()
                        if getattr(r, 'subject_kind', '') == 'isle-app'
                        and getattr(r, 'subject_name', '') == 'isle-app:' + entry.get('name', '')), None)
        if profile is None:
            return descriptor
        import math
        def amount(key):
            value = getattr(profile, key, 0)
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError('Invalid app resource profile')
            return value
        try:
            costs = {
                'resources.memory_available_mib': amount('min_ram_mb'),
                'resources.root_disk_free_mib': amount('min_disk_mb') + amount('image_mb') + amount('deps_mb'),
                'resources.logical_cpus': amount('min_threads'),
            }
        except ValueError:
            return None
        result = dict(descriptor, needs=[dict(n) for n in descriptor.get('needs', [])])
        for dep, value in costs.items():
            if not value:
                continue
            existing = next((n for n in result['needs'] if n.get('dep') == dep), None)
            if existing:
                if existing.get('check') != 'min':
                    return None
                existing['value'] = max(existing['value'], value)
                existing['failure'] = 'resource-limited'
            else:
                result['needs'].append(dict(dep=dep, scope='device', check='min',
                                            value=value, failure='resource-limited'))
        return result

    def _base_requirements_for(self, entry, action):
        # Derived options require an explicit descriptor too. Do not guess app
        # requirements from a broad kind, installed agent, or current instance.
        for row in self._table('IsleCatalogEntry').values():
            if getattr(row, 'name', '') != entry.get('name'):
                continue
            if getattr(row, 'is_mock', False):
                return None
            try:
                descriptors = json.loads(getattr(row, 'requirements_json', '{}') or '{}')
                descriptor = descriptors.get(action)
                if descriptor is None:
                    return test_requirement(entry, action)
                if (not isinstance(descriptor, dict)
                        or descriptor.get('kind') != entry.get('kind')
                        or descriptor.get('action') != action
                        or (entry.get('kind') == 'hardware-app'
                            and descriptor.get('realization') != entry.get('realization'))):
                    return None
                return descriptor
            except (ValueError, TypeError, AttributeError):
                return None
        return None

    def on_get_devices(self, request, response):
        response.media = {'ok': True, 'schema_version': 1,
                          'devices': self._capability_devices(),
                          'max_age_seconds': MAX_AGE_SECONDS,
                          'mock_network': self._any_mock()}

    def on_get_catalog_targets(self, request, response, entry):
        action = request.get_param('action') or 'host'
        if action not in ACTIONS:
            return self._refuse(response, 'unknown action')
        self.on_get_catalog_entry(request, response, entry)
        data = response.media
        if not data.get('ok'):
            return
        info = data['entry']
        report = evaluate_isle(self._requirements_for(info, action), self._capability_devices())
        response.media = dict(report, ok=True, entry=entry, kind=info.get('kind'), action=action)

    def on_get_gaps(self, request, response):
        action = request.get_param('action') or 'host'
        if action not in ACTIONS:
            return self._refuse(response, 'unknown action')
        self.on_get_catalog(request, response)
        entries = response.media['entries']
        devices = self._capability_devices()
        now = datetime.now(timezone.utc)
        reports = []
        for entry in entries:
            report = evaluate_isle(self._requirements_for(entry, action), devices, now)
            reports.append(dict(report, entry=entry['name'], kind=entry.get('kind')))
        response.media = {'ok': True, 'schema_version': 1, 'action': action,
                          'evaluated_at': now.isoformat(), 'entries': reports,
                          'scope': 'published catalog requirements',
                          'mock_network': self._any_mock()}

    def _instances_of(self, entry_name):
        """Running INSTANCES of one catalog entry across the isle:
        IsleApp rows (per-device, from each device's registry
        ingest) matched by the pure catalog helper."""
        rows = []
        for r in self._table('IsleApp').values():
            try:
                modes = json.loads(getattr(r, 'modes_json', '[]'))
            except Exception:
                modes = []
            rows.append({'name': getattr(r, 'name', ''),
                         'device_name': getattr(r, 'device_name',
                                                 ''),
                         'domain': getattr(r, 'domain', ''),
                         'modes': modes,
                         'is_mock': getattr(r, 'is_mock', False)})
        if entry_name == 'polari':
            return [dict(p, app=p['deployment']) for p in polari_inventory(rows, list(self._table('IsleAppService').values()))['instances'] if p['component_role'] == 'backend']
        return instances_of(rows, entry_name)

    def on_get_catalog(self, request, response):
        """The browsable store: published entries, both variants —
        each annotated with its running instances (count + which
        devices), so a second install is a CHOSEN duplicate.
        sep-3 (§43): PLUS the isle-wide app picture — every
        PolariAppDefinition projected as a derived OPTION (standard /
        converted markers, placement completeness); launcher debs
        materialize at install time, so options never become rows."""
        entries = []
        for r in self._table('IsleCatalogEntry').values():
            if not getattr(r, 'published', True):
                continue
            info = self._entry_dict(r)
            info['instances'] = self._instances_of(info['name'])
            info['instance_count'] = len(info['instances'])
            entries.append(info)
        options = polari_app_options(
            self._table('PolariAppDefinition').values(),
            self._table('AppShellDefinition').values(),
            {e['name'] for e in entries})
        placements = self._polari_placements()
        for o in options:
            place = resolve_app_placement(
                o['name'], o.pop('modules', []), placements)
            o['installed_somewhere'] = bool(placements) and bool(place['satisfied']) and place['complete']
            o['placement'] = {'complete': place['complete'],
                              'missing': place['missing']}
            o['install_plan'] = option_install_plan(o)
        entries.extend(options)
        entries.extend(self._bridge_catalog_entries())
        # ai-2 (decision 1): the DEDICATED AI section — every
        # AiToolDefinition projected as a derived category-'ai'
        # entry (hosting + sovereignty on the tile; the readiness
        # join lives on /api/appstore/ai-tools).
        ai_entries = ai_tool_options(
            self._table('AiToolDefinition').values(),
            {e['name'] for e in entries})
        for a in ai_entries:
            a['install_plan'] = ai_tool_install_plan(a)
        entries.extend(ai_entries)
        try:
            from islemesh.custom.islemesh_usage import UsageStore
            history=list(UsageStore().read()['series'].values())
        except (OSError,ValueError,KeyError):history=[]
        for entry in entries:
            entry['observedUsage']=[r for r in history if r['app'] in (entry['name'],entry.get('service'))]
            entry['planningRequirements'] = self._planning_requirements(entry)
        entries.sort(key=lambda e: (e['category'], e['name']))
        response.media = {'ok': True, 'count': len(entries),
                          'entries': entries, 'usageHistory': history}

    def _bridge_catalog_entries(self, include_instances=True):
        # Manifest-owned Hardware Bridge Apps remain visible even when their
        # Polari module is not enabled. Do not confuse them with engine workers.
        from pathlib import Path
        entries = []
        for path in sorted(Path(__file__).resolve().parent.parent.glob('*/polari-app.json')):
            try:
                manifest = json.loads(path.read_text())
            except (OSError, ValueError):
                continue
            app = manifest.get('app', {})
            if app.get('kind') != 'hardware-app' or app.get('realization') != 'bridge':
                continue
            entries.append(dict(name=manifest['id'], title=manifest.get('title', manifest['id']),
                description=manifest.get('description', ''), kind='hardware-app', realization='bridge',
                source='module manifest', source_ref='polari-module:' + manifest['id'],
                category='hardware', management_system='isle', requires_tier=app.get('agentTier', 'member'),
                instances=self._instances_of(manifest['id']) if include_instances else [],
                install_plan={'ok': False, 'steps': [], 'note':
                    'Requires the Polari module ' + manifest['id'] +
                    ' and a Hardware Shell App with proven USB/serial bridging on this device. '
                    'Automatic bridge installation is not yet available; this is not a KVM install.'}))
        return entries

    def _polari_placements(self):
        """Deployed polari instances (incl. the core), each with its
        module list — the placement input for app options."""
        return [{'name': i['app'], 'device': i['device'],
                 'modules': i.get('modules', [])}
                for i in self._instances_of('polari')]

    def on_get_catalog_entry(self, request, response, entry):
        """One entry + its INSTALL PLAN (host commands the isle CLI
        runs — the backend never deploys, the mover-on-host rule)."""
        row = None
        for candidate in self._table('IsleCatalogEntry').values():
            if getattr(candidate, 'name', '') == entry:
                row = candidate
                break
        if row is None:
            bridge = next((e for e in self._bridge_catalog_entries() if e['name'] == entry), None)
            if bridge:
                response.media = {'ok': True, 'entry': bridge}
                return
            # sep-3: derived app options answer here too — same
            # detail shape, plan included.
            options = polari_app_options(
                self._table('PolariAppDefinition').values(),
                self._table('AppShellDefinition').values(), set())
            match = [o for o in options if o['name'] == entry]
            if match:
                option = match[0]
                place = resolve_app_placement(
                    entry, option.pop('modules', []),
                    self._polari_placements())
                option['placement'] = {'complete': place['complete'],
                                       'missing': place['missing'],
                                       'plan': place['plan']}
                option['install_plan'] = option_install_plan(option)
                option['instances'] = []
                option['instance_count'] = 0
                response.media = {'ok': True, 'entry': option}
                return
            # ai-2: derived AI-tool entries answer here too — same
            # detail shape, install plan per hosting kind.
            ai_match = [a for a in ai_tool_options(
                self._table('AiToolDefinition').values(), set())
                if a['name'] == entry]
            if ai_match:
                tool = ai_match[0]
                tool['install_plan'] = ai_tool_install_plan(tool)
                tool['instances'] = self._instances_of(entry)
                tool['instance_count'] = len(tool['instances'])
                response.media = {'ok': True, 'entry': tool}
                return
            return self._refuse(response,
                                'no catalog entry %r' % entry,
                                '404 Not Found')
        info = self._entry_dict(row)
        info['install_plan'] = install_plan(info)
        info['instances'] = self._instances_of(info['name'])
        info['instance_count'] = len(info['instances'])
        response.media = {'ok': True, 'entry': info}

    def on_get_appplan(self, request, response, app):
        """The APP-PLACEMENT PLAN: a polari-app is a module
        collection (PolariAppDefinition); this resolves whether its
        modules are live across the isle's instances and, if not,
        emits the ensure PLAN (isle verbs — the human applies)."""
        # the app's module list, from PolariAppDefinition (polariapps
        # module, live on the core alongside islemesh)
        appdef = None
        for r in self._table('PolariAppDefinition').values():
            if getattr(r, 'name', '') == app:
                appdef = r
                break
        if appdef is None:
            return self._refuse(response,
                                'no polari-app definition %r '
                                '(is the polariapps module loaded?)'
                                % app, '404 Not Found')
        try:
            modules = json.loads(getattr(appdef, 'modules_json',
                                         '[]') or '[]')
        except Exception:
            modules = []
        # current placement: deployed polari instances + the core,
        # each with its module list
        instances = []
        for i in self._instances_of('polari'):
            instances.append({'name': i['app'],
                              'device': i['device'],
                              'modules': i.get('modules', [])})
        result = resolve_app_placement(app, modules, instances)
        result['ok'] = True
        result['title'] = getattr(appdef, 'title', app)
        response.media = result

    def on_get_coherence(self, request, response):
        """The JOINED topology: isle (devices/agents — where packets
        go) x polari (instances — what runs where), with
        evidence-bearing assessments. Suggests, never acts."""
        devices = []
        for d in self._table('IsleDevice').values():
            try:
                doors = json.loads(getattr(d, 'exposures_json',
                                           '[]') or '[]')
            except Exception:
                doors = []
            def _j(attr):
                try:
                    return json.loads(getattr(d, attr, '[]')
                                      or '[]')
                except Exception:
                    return []
            devices.append({
                'name': getattr(d, 'name', ''),
                'agent_present': getattr(d, 'agent_present', False),
                'last_seen': getattr(d, 'last_seen', ''),
                'is_entrypoint': getattr(d, 'is_entrypoint', False),
                'exposures': doors,
                'pools': _j('pools_json'),
                'ports': _j('ports_json'),
                'is_mock': getattr(d, 'is_mock', False)})
        apps = [{'name': getattr(a, 'name', ''),
                 'device_name': getattr(a, 'device_name', ''),
                 'domain': getattr(a, 'domain', ''),
                 'modes_json': getattr(a, 'modes_json', '[]'),
                 'is_mock': getattr(a, 'is_mock', False)}
                for a in self._table('IsleApp').values()]
        services = [{'container': getattr(s, 'container', ''),
                     'app_name': getattr(s, 'app_name', ''),
                     'subdomain': getattr(s, 'subdomain', ''),
                     'device_name': getattr(s, 'device_name', ''),
                     'is_mock': getattr(s, 'is_mock', False)}
                    for s in self._table('IsleAppService').values()]
        result = assess_topology(devices, apps, services)
        result['ok'] = True
        result['mock_network'] = self._any_mock()
        response.media = result

    # ---- read -------------------------------------------------------

    def _any_mock(self):
        for class_name in ('IsleDevice', 'IsleApp',
                           'IsleProtocolPermit', 'IsleUplink'):
            for row in self._table(class_name).values():
                if getattr(row, 'is_mock', False):
                    return True
        return False

    def on_get_summary(self, request, response):
        """The console's first read: counts + freshness + THE mock
        banner (large, at the top — real data never triggers it)."""
        mock = self._any_mock()
        devices = list(self._table('IsleDevice').values())
        last_seen = sorted((getattr(d, 'last_seen', '')
                            for d in devices), reverse=True)
        response.media = {
            'ok': True,
            # The interface's top-of-page signal: '' means real.
            'mock_network': mock,
            'banner': (MOCK_BANNER if mock else ''),
            'counts': {
                class_name: (sum(not is_agent_health(a, list(self._table('IsleAppService').values())) for a in self._table(class_name).values()) if class_name == 'IsleApp' else len(self._table(class_name)))
                for class_name in (
                    'IsleDevice', 'IsleUplink', 'IsleApp',
                    'IsleAppService', 'MeshAppRealization',
                    'IsleProtocolPermit', 'IsleEngine',
                    'IsleCatalogEntry', 'IsleIngestReceipt')},
            'devices': [
                {'name': getattr(d, 'name', ''),
                 'isle_name': getattr(d, 'isle_name', ''),
                 'agent_present': getattr(d, 'agent_present',
                                          False),
                 'router_running': getattr(d, 'router_running',
                                           False),
                 'connectivity_mode': getattr(
                     d, 'connectivity_mode', ''),
                 'last_seen': getattr(d, 'last_seen', ''),
                 'is_mock': getattr(d, 'is_mock', False)}
                for d in devices],
            'freshest_ingest': (last_seen[0] if last_seen else ''),
        }

    def on_get_graph(self, request, response):
        """The D3 topology payload (Dustin 2026-08-07): nginx
        proxies and the apps they serve as NODES; each permit is an
        EDGE proxy→app whose label IS the access URL. Devices are
        group nodes; apps also link to their hosting device.
        Everything carries is_mock so the view can dash/tint mock
        elements and show the banner."""
        nodes, links, seen = [], [], set()

        def add_node(node_id, kind, label, device='', is_mock=False,
                     **meta):
            if node_id in seen:
                return
            seen.add(node_id)
            node = {'id': node_id, 'kind': kind, 'label': label,
                    'device': device, 'is_mock': bool(is_mock)}
            node.update(meta)
            nodes.append(node)

        for row in self._table('IsleDevice').values():
            name = getattr(row, 'name', '')
            add_node('device:%s' % name, 'device', name,
                     device=name,
                     is_mock=getattr(row, 'is_mock', False),
                     agent_present=getattr(row, 'agent_present',
                                           False),
                     router_running=getattr(row, 'router_running',
                                            False),
                     connectivity_mode=getattr(
                         row, 'connectivity_mode', ''),
                     reported_at=getattr(row, 'last_seen', ''),
                     uplinks=[{'interface': getattr(u, 'interface', ''),
                               'medium': getattr(u, 'kind', ''),
                               'link_up': getattr(u, 'link_up', False),
                               'reported_at': getattr(u, 'measured_at', '')}
                              for u in self._table('IsleUplink').values()
                              if getattr(u, 'device_name', '') == name])
            if getattr(row, 'agent_present', False):
                # the nginx proxy is the device's EDGE — every packet
                # in/out of this device's isle apps passes it. role
                # 'device-edge' tells the renderer to draw it at the
                # device's boundary (bottom), not as a free node.
                add_node('proxy:%s' % name, 'proxy',
                         'nginx (isle-agent)', device=name,
                         role='device-edge',
                         is_entrypoint=getattr(row, 'is_entrypoint',
                                               False),
                         is_mock=getattr(row, 'is_mock', False))
                links.append({'source': 'device:%s' % name,
                              'target': 'proxy:%s' % name,
                              'kind': 'edge-of', 'label': '',
                              'is_mock': getattr(row, 'is_mock',
                                                 False)})
            # outside doors (exposures) hang OFF the proxy, OUTSIDE
            # the device — the only crossings of the containment line
            try:
                doors = json.loads(getattr(row, 'exposures_json',
                                           '[]') or '[]')
            except Exception:
                doors = []
            for door in doors:
                port = door.get('port')
                door_id = 'door:%s:%s' % (name, port)
                acc = door.get('access', {})
                add_node(door_id, 'exposure',
                         ':%s → %s' % (port, door.get('internal',
                                                       '')),
                         device=name, placement='external',
                         access_level=acc.get('level'),
                         principal=acc.get('user')
                         or acc.get('group', ''),
                         is_mock=getattr(row, 'is_mock', False))
                links.append({'source': 'proxy:%s' % name,
                              'target': door_id, 'kind': 'exposes',
                              'label': ':%s' % port,
                              'is_mock': getattr(row, 'is_mock',
                                                 False)})
            if getattr(row, 'router_running', False):
                try:
                    hardware = json.loads(getattr(row, 'capability_evidence_json', '{}') or '{}').get('facts', {}).get('hardware.openwrt.running', {})
                except (ValueError, AttributeError):
                    hardware = {}
                router_label = ('OpenWrt — Hardware App (KVM)' if hardware.get('status') == 'observed' and hardware.get('value') is True else 'OpenWRT router (.isle DNS)')
                add_node('router:%s' % name, 'router',
                         router_label, device=name, app_kind='hardware-app', realization='kvm',
                         is_mock=getattr(row, 'is_mock', False))
                links.append({'source': 'device:%s' % name,
                              'target': 'router:%s' % name,
                              'kind': 'hosts', 'label': '',
                              'is_mock': getattr(row, 'is_mock',
                                                 False)})

        # The L2 segment (the switch): devices whose isle-candidate
        # uplink has carrier hang off it — edge label = interface.
        # Ethernet-up counts; wifi counts only when the device
        # DECLARED isle membership (sole-isle) — a home-LAN wifi
        # link must never be drawn as an isle link.
        segment_added = False
        linked_devices = set()
        for row in self._table('IsleUplink').values():
            device = getattr(row, 'device_name', '')
            if device in linked_devices \
                    or not getattr(row, 'link_up', False):
                continue
            kind = getattr(row, 'kind', '')
            declared = ''
            for dev_row in self._table('IsleDevice').values():
                if getattr(dev_row, 'name', '') == device:
                    declared = getattr(dev_row, 'connectivity_mode',
                                       '')
                    break
            if kind != 'ethernet' and declared != 'sole-isle':
                continue
            if not segment_added:
                # the shared L2 segment is OUTSIDE every device —
                # honest: an unmanaged switch is invisible at L3, so
                # this is INFERRED from ≥2 devices sharing carrier,
                # not detected hardware. A genuine detected switch
                # (LLDP/bridge) would arrive as detection:'detected'.
                add_node('segment:isle', 'segment',
                         'Shared Isle segment (inferred)',
                         placement='external',
                         detection='inferred',
                         evidence='Candidate uplinks reported by devices. No switch, access point or cable path has been discovered.')
                segment_added = True
            linked_devices.add(device)
            links.append({'source': 'device:%s' % device,
                          'target': 'segment:isle',
                          'kind': 'l2',
                          'label': '%s · %s' % (kind, getattr(row, 'interface', '')),
                          'medium': kind, 'detection': 'inferred',
                          'reported_at': getattr(row, 'measured_at', ''),
                          'evidence': 'Interface carrier reported; membership of this physical segment is inferred, not verified.',
                          'is_mock': getattr(row, 'is_mock',
                                             False)})

        # Expected DNS relationship, not a packet trace or resolver observation.
        # Never choose an arbitrary core when multiple routers are reported.
        routers = [n for n in nodes if n['kind'] == 'router']
        if len(routers) == 1:
            router = routers[0]
            for agent in [n for n in nodes if n['kind'] == 'proxy']:
                dev = next(n for n in nodes if n['id'] == 'device:' + agent['device'])
                links.append({
                    'source': router['id'], 'target': agent['id'],
                    'kind': 'dns', 'label': '.isle DNS (expected)',
                    'detection': 'inferred', 'reported_at': dev.get('reported_at', ''),
                    'evidence': 'Expected OpenWrt DNS relationship from reported router and agent roles. Resolver configuration and packet traversal are not verified.',
                    'is_mock': router['is_mock'] or agent['is_mock'],
                })

        reported_services = list(self._table('IsleAppService').values())
        diagnostics = set()
        bridge_metadata = {entry['name']: entry for entry in self._bridge_catalog_entries(include_instances=False)}
        for row in self._table('IsleApp').values():
            name = getattr(row, 'name', '')
            device = getattr(row, 'device_name', '')
            if is_agent_health(row, reported_services):
                diagnostics.add((device, name))
                proxy = next((n for n in nodes if n['id'] == 'proxy:' + device), None)
                if proxy is not None:
                    proxy.setdefault('diagnostics', []).append({'name': 'Agent health check', 'path': '/health', 'domain': getattr(row, 'domain', ''), 'purpose': 'Validates the nginx agent; not a separately installed app', 'status': 'Not probed by this topology report'})
                continue
            roles = component_roles(row, reported_services)
            definition = next((r for r in self._table('IsleCatalogEntry').values()
                               if getattr(r, 'name', '') == name), None)
            app_kind = getattr(definition, 'kind', '') or 'unclassified'
            classification = 'catalog' if definition else 'not reported'
            realization = getattr(definition, 'realization', '')
            if name == 'sample' and any(getattr(svc, 'app_name', '') == name and getattr(svc, 'device_name', '') == device and getattr(svc, 'container', '') == 'isle-sample-app' for svc in reported_services):
                app_kind = 'mesh-app'
                classification = 'built-in sample Mesh App service'
            if name in bridge_metadata:
                app_kind = bridge_metadata[name]['kind']
                realization = bridge_metadata[name]['realization']
                classification = 'Polari app manifest'
            try:
                modes = json.loads(getattr(row, 'modes_json', '[]') or '[]')
            except (ValueError, TypeError):
                modes = []
            if roles or (isinstance(modes, list) and any(isinstance(m, str) and m.startswith('modules:') for m in modes)):
                app_kind = 'polari-instance'
                classification = 'registry role or service container' if roles else 'legacy module declaration; component role not reported'
            add_node('app:%s' % name, 'app', name, device=device,
                     app_kind=app_kind, component_roles=roles,
                     realization=realization,
                     classification_source=classification,
                     is_mock=getattr(row, 'is_mock', False),
                     domain=getattr(row, 'domain', ''),
                     availability_mode=getattr(
                         row, 'availability_mode', ''),
                     status=getattr(row, 'status', ''))
            if device and ('device:%s' % device) in seen:
                links.append({'source': 'device:%s' % device,
                              'target': 'app:%s' % name,
                              'kind': 'runs-on', 'label': '',
                              'is_mock': getattr(row, 'is_mock',
                                                 False)})

        for row in self._table('IsleProtocolPermit').values():
            device = getattr(row, 'device_name', '')
            app = getattr(row, 'app_name', '')
            server = getattr(row, 'server_name', '')
            port = getattr(row, 'listen_port', 0)
            protocol = getattr(row, 'protocol', 'http')
            is_mock = getattr(row, 'is_mock', False)
            proxy_id = 'proxy:%s' % device
            if proxy_id not in seen:
                # permits prove a proxy even when the device ingest
                # missed it
                add_node(proxy_id, 'proxy', 'nginx (isle-agent)',
                         device=device, is_mock=is_mock)
            if (device, app) in diagnostics:
                continue
            app_id = 'app:%s' % (app or server)
            if app_id not in seen:
                add_node(app_id, 'app', app or server,
                         device=device, is_mock=is_mock,
                         implied=True)
            scheme = 'https' if protocol.startswith('https') \
                else 'http'
            default = (scheme == 'http' and port == 80) or \
                (scheme == 'https' and port == 443)
            url = '%s://%s%s' % (scheme, server,
                                 '' if default else ':%d' % port)
            links.append({'source': proxy_id, 'target': app_id,
                          'kind': 'serves', 'label': url,
                          'protocol': protocol,
                          'upstream': getattr(row, 'upstream', ''),
                          'fragment': getattr(row, 'fragment_ref',
                                              ''),
                          'is_mock': is_mock})

        from topology.device_resources import resource_ledger
        resources = resource_ledger(self.manager)
        reported_devices = {n['device'] for n in nodes if n['kind'] == 'device' and not n['is_mock']}
        resources['devices'] = [r for r in resources['devices'] if r['device'] in reported_devices]
        # Polari may contain planned machines not actually on this Isle.
        # Its global totals cannot be presented as this Isle's capacity.
        resources.pop('totals', None)
        resources['scope'] = 'reported Isle devices'
        for device in resources['devices']:
            device['appWorkloads'] = [w for w in device.get('appWorkloads', []) if (device['device'], w['name']) not in diagnostics]
            for workload in device.get('appWorkloads', []):
                app_node = next((n for n in nodes if n['id'] == 'app:' + workload['name']
                                 and n['device'] == device['device']), None)
                if app_node:
                    workload['kind'] = app_node.get('app_kind', workload['kind'])
                    workload['realization'] = app_node.get('realization', '')
                    workload['component_roles'] = app_node.get('component_roles', [])
        for node in nodes:
            if node['kind'] == 'device':
                node['resources'] = next((r for r in resources['devices'] if r['device'] == node['device']), None)
        mock = self._any_mock()
        response.media = {'ok': True, 'mock_network': mock,
                          'banner': (MOCK_BANNER if mock else ''),
                          'nodes': nodes, 'links': links, 'resources': resources,
                          'polari': polari_inventory(list(self._table('IsleApp').values()), reported_services, list(self._table('IsleDevice').values()))}

    def on_get_matrix(self, request, response):
        """The protocol matrix, pre-grouped for rendering: per
        device, per server_name → protocol/port/upstream. The
        proxies ARE the policy; this is it, readable."""
        mock = self._any_mock()
        # vpn-1: the `.vpn` column — an AppVpnExposure row (the vpn
        # module's mirror, read by table name so islemesh never
        # imports vpn) gives the app its <app>.vpn name and the
        # gateway's Blind / Sees-traffic label on the same line.
        vpn_by_app = {}
        for row in self._table('AppVpnExposure').values():
            if getattr(row, 'status', '') == 'revoked':
                continue
            key = (getattr(row, 'device_name', ''),
                   getattr(row, 'app_name', ''))
            vpn_by_app[key] = {
                'vpn': getattr(row, 'vpn_name', ''),
                'vpn_label': getattr(row, 'label', '') or 'endpoint',
                'vpn_network': getattr(row, 'network_name', ''),
                'is_mock': getattr(row, 'is_mock', False)}
        matrix = {}
        seen_vpn = set()
        for row in self._table('IsleProtocolPermit').values():
            device = getattr(row, 'device_name', '')
            app = getattr(row, 'app_name', '')
            vpn = vpn_by_app.get((device, app), {})
            seen_vpn.add((device, app))
            matrix.setdefault(device, []).append({
                'server_name': getattr(row, 'server_name', ''),
                'app': app,
                'port': getattr(row, 'listen_port', 0),
                'protocol': getattr(row, 'protocol', ''),
                'upstream': getattr(row, 'upstream', ''),
                'fragment': getattr(row, 'fragment_ref', ''),
                'vpn': vpn.get('vpn', ''),
                'vpn_label': vpn.get('vpn_label', ''),
                'is_mock': getattr(row, 'is_mock', False),
            })
        # a .vpn exposure whose app has no permit row yet still shows
        # (the rung is a fact of the isle's push, not of a fragment)
        for (device, app), vpn in vpn_by_app.items():
            if (device, app) in seen_vpn:
                continue
            matrix.setdefault(device, []).append({
                'server_name': vpn['vpn'], 'app': app, 'port': 0,
                'protocol': 'vpn', 'upstream': '',
                'fragment': '(no fragment yet — .vpn rung only)',
                'vpn': vpn['vpn'], 'vpn_label': vpn['vpn_label'],
                'is_mock': vpn['is_mock']})
        for device in matrix:
            matrix[device].sort(
                key=lambda p: (p['server_name'], p['port']))
        response.media = {'ok': True, 'mock_network': mock,
                          'banner': (MOCK_BANNER if mock else ''),
                          'matrix': matrix}
