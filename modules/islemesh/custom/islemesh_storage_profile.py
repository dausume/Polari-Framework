"""
@module islemesh.custom.islemesh_storage_profile

A device's report -> its storage profile rows: IsleStorageDrive, IsleStoragePartition, IsleStorageVolume (from the
fact isle.storage_drives) and IsleNetworkLink (from isle.network_links).  Both facts are written by the isle CLI
(storage_profile.py, `isle storage survey`); another machine wrote them, so every value is checked and bounded here and
a fact that cannot be read leaves the device's rows as they were.

Replace-per-device: when a fact is there and readable, the device's rows of its classes are replaced by the new ones.
A report without the fact (an older isle CLI, a capability-only report from elsewhere) changes nothing.
"""
import json
import math

DRIVES_FACT, LINKS_FACT = 'isle.storage_drives', 'isle.network_links'
DRIVE_CLASSES = ('IsleStorageDrive', 'IsleStoragePartition', 'IsleStorageVolume')
LINK_CLASSES = ('IsleNetworkLink',)
CLASSES = DRIVE_CLASSES + LINK_CLASSES
MAX_DRIVES, MAX_PARTITIONS, MAX_VOLUMES, MAX_LINKS = 32, 32, 128, 16
TEXT = 160


def _text(value):
    return value[:TEXT] if isinstance(value, str) else ''


def _int(value):
    return value if type(value) is int and value >= 0 else 0


def _num(value):
    return float(value) if type(value) in (int, float) and math.isfinite(value) and value >= 0 else 0.0


def _fact(facts, name):
    fact = facts.get(name) if isinstance(facts, dict) else None
    if not isinstance(fact, dict) or fact.get('status') != 'observed' or not isinstance(fact.get('value'), str):
        return None, ''
    try:
        doc = json.loads(fact['value'])
    except ValueError:
        return None, ''
    if not isinstance(doc, dict) or doc.get('schemaVersion') != 1:
        return None, ''
    return doc, _text(fact.get('observed_at'))


def drive_rows(device, facts):
    """{class: [fields]} from isle.storage_drives, or None when the fact is absent or cannot be read."""
    doc, at = _fact(facts, DRIVES_FACT)
    if doc is None or not isinstance(doc.get('drives'), list) or not isinstance(doc.get('volumes', []), list):
        return None
    shared = {s.get('id'): s for s in doc.get('sharedLinks') or [] if isinstance(s, dict)}
    drives, parts, vols, where = [], [], [], {}
    for d in doc['drives'][:MAX_DRIVES]:
        if not isinstance(d, dict) or not isinstance(d.get('link'), dict): return None
        key = _text(d.get('id')) or _text(d.get('name'))
        if not key: continue
        link, m = d['link'], d.get('measured') if isinstance(d.get('measured'), dict) else {}
        seq = [_num(x) for x in m.get('sequentialMBps') or []][:3] if isinstance(m.get('sequentialMBps'), list) else []
        seq += [0.0] * (3 - len(seq))
        together = (shared.get(link.get('sharedLink')) or {}).get('measured') or {}
        name = '%s@%s' % (device, key)
        drives.append(dict(
            name=name, device_name=device, drive_id=_text(d.get('id')), drive_name=_text(d.get('name')), model=_text(d.get('model')),
            medium=_text(d.get('medium')), size_bytes=_int(d.get('sizeBytes')), free_bytes=_int(d.get('freeBytes')),
            system=d.get('system') is True, hotplug=d.get('hotplug') is True, device_class=_text(d.get('deviceClass')),
            bus=_text(link.get('bus')), link_rate=_text(link.get('rate')), link_ceiling_mbps=_num(link.get('ceilingMBps')),
            shared_link=_text(link.get('sharedLink')), shared_link_together_mbps=_num(together.get('togetherMBps')),
            bridge=_text(link.get('bridge')), sequential_start_mbps=seq[0], sequential_middle_mbps=seq[1], sequential_end_mbps=seq[2],
            best_sequential_mbps=_num(m.get('bestSequentialMBps')), random_reads_per_second=_num(m.get('randomReadsPerSecond')),
            random_median_ms=_num(m.get('randomMedianMs')), limited_by=_text(m.get('limitedBy')),
            measurement_disturbed=m.get('disturbed') is True, measured_at=_text(m.get('measuredAt')), reported_at=at))
        for p in (d.get('partitions') if isinstance(d.get('partitions'), list) else [])[:MAX_PARTITIONS]:
            if not isinstance(p, dict): continue
            pkey = _text(p.get('filesystemUuid')) or _text(p.get('name'))
            if not pkey: continue
            pname = '%s@%s' % (device, pkey)
            if p.get('filesystemUuid'): where[p['filesystemUuid']] = pname
            roles = [r for r in p.get('roles') or [] if isinstance(r, str)] if isinstance(p.get('roles'), list) else []
            datasets = [r for r in p.get('datasets') or [] if isinstance(r, str)] if isinstance(p.get('datasets'), list) else []
            parts.append(dict(
                name=pname, device_name=device, drive=name, partition_name=_text(p.get('name')), filesystem_uuid=_text(p.get('filesystemUuid')),
                filesystem=_text(p.get('filesystem')), size_bytes=_int(p.get('sizeBytes')), available_bytes=_int(p.get('availableBytes')),
                available_known=type(p.get('availableBytes')) is int, mounted=p.get('mounted') is True, system=p.get('system') is True,
                roles=_text(','.join(roles)), role_state=_text(p.get('roleState')), datasets=_text(','.join(datasets)),
                volume_bytes=0, reported_at=at))
    by_part = {p['name']: p for p in parts}
    for v in doc.get('volumes', [])[:MAX_VOLUMES]:
        if not isinstance(v, dict) or not _text(v.get('name')): continue
        on = where.get(v.get('filesystemUuid'), '')
        size = v.get('sizeBytes')
        if on and type(size) is int and size >= 0: by_part[on]['volume_bytes'] += size
        vols.append(dict(name='%s@%s' % (device, _text(v['name'])), device_name=device, volume_name=_text(v['name']),
                         app=_text(v.get('app')), size_bytes=_int(size), size_known=type(size) is int, in_use=v.get('inUse') is True,
                         partition=on, reported_at=at))
    return dict(IsleStorageDrive=drives, IsleStoragePartition=parts, IsleStorageVolume=vols)


def link_rows(device, facts):
    """{IsleNetworkLink: [fields]} from isle.network_links, or None."""
    doc, at = _fact(facts, LINKS_FACT)
    if doc is None or not isinstance(doc.get('links'), list):
        return None
    rows = []
    for l in doc['links'][:MAX_LINKS]:
        if not isinstance(l, dict) or not _text(l.get('name')): continue
        rows.append(dict(name='%s@%s' % (device, _text(l['name'])), device_name=device, interface=_text(l['name']),
                         kind=_text(l.get('kind')), speed_mbps=_int(l.get('speedMbps')), ceiling_mbps=_num(l.get('ceilingMBps')),
                         carries_isle=l.get('carriesIsle') is True, reported_at=at))
    return dict(IsleNetworkLink=rows)


def ingest(api, device, facts, classes, is_mock=False):
    """Replace the device's rows for each readable fact.  `classes` maps a class name to the row class.  Returns
    {class: rows kept}; a class whose fact was absent or unreadable is not in it (its rows are untouched)."""
    counts = {}
    for found, names in ((drive_rows(device, facts), DRIVE_CLASSES), (link_rows(device, facts), LINK_CLASSES)):
        if found is None: continue
        api._replace_device_rows(names, device)
        for name in names:
            counts[name] = sum(1 for fields in found[name]
                               if api._save(classes[name](is_mock=is_mock, manager=api.manager, **fields)))
    return counts
