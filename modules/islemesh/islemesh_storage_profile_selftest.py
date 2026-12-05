"""
@module islemesh.islemesh_storage_profile_selftest

A device report carrying isle.storage_drives and isle.network_links (as the isle CLI writes them:
custom/fixtures/storage-profile-report.json) becomes IsleStorageDrive, IsleStoragePartition, IsleStorageVolume and
IsleNetworkLink rows through the real device door; the next report replaces them; a report without the facts, or with
facts that cannot be read, leaves them; a retired device loses them.  Fake manager and DB, real row classes and
handlers.  Run from polari-framework/:

  PYTHONPATH=.:modules python3 -m islemesh.islemesh_storage_profile_selftest
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from islemesh.islemesh_api import IsleMeshAPI
from islemesh.custom import islemesh_storage_profile as isp

_results = []
FIX = json.loads((Path(__file__).parent / 'custom' / 'fixtures' / 'storage-profile-report.json').read_text())
AT = '2026-12-04T22:00:00+00:00'


def check(label, cond, extra=''):
    _results.append((label, bool(cond)))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' - {extra}' if extra and not cond else ''))


class Sink:
    def __init__(self):
        self.status, self.media = '200 OK', None


class Request:
    def __init__(self, body):
        data = json.dumps(body).encode()
        self.bounded_stream = SimpleNamespace(read=lambda: data)

    def get_header(self, name): return None
    def get_param(self, name): return None


class FakeDB:
    def __init__(self): self.saves, self.deletes = [], []
    def saveInstanceInDB(self, row): self.saves.append(type(row).__name__); return True
    def deleteRowsWhere(self, cls, column, value): self.deletes.append(cls); return 1


def fact(value, status='observed'):
    return dict(status=status, source='isle storage survey', observed_at=AT, value=value)


def report(device, **facts):
    return {'device': device, 'capability_evidence': {'schema_version': 1, 'facts': facts}}


def post(api, body):
    sink = Sink()
    api.on_post_ingest_device(Request(body), sink)
    return sink


def rows(manager, cls, device=None):
    return sorted((r for r in manager.objectTables.get(cls, {}).values() if device is None or r.device_name == device),
                  key=lambda r: r.name)


def main():
    manager = SimpleNamespace(objectTables={}, db=FakeDB(), idList=[], objectTyping=[])
    api = IsleMeshAPI.__new__(IsleMeshAPI)
    api.manager = manager
    drives, links = fact(FIX['isle.storage_drives']), fact(FIX['isle.network_links'])

    s = post(api, report('pol-core', **{'isle.storage_drives': drives, 'isle.network_links': links}))
    check('a report with both facts is accepted', s.media and s.media.get('ok') is True, str(s.media))
    check('the counts name every profile class', all(s.media['counts'].get(c) for c in isp.CLASSES), str(s.media and s.media.get('counts')))
    d = {r.drive_name: r for r in rows(manager, 'IsleStorageDrive')}
    check('one drive row per drive', sorted(d) == ['sda', 'sdb', 'sdc', 'sdd'], str(sorted(d)))
    check('drive rows are named by device and opaque id', all(r.name == 'pol-core@' + r.drive_id and r.drive_id.startswith('drive-') for r in d.values()))
    check('the link and its ceiling', (d['sdb'].bus, d['sdb'].link_ceiling_mbps) == ('sata', 300.0) and d['sdc'].link_ceiling_mbps == 450.0)
    check('the measured speeds', (d['sdb'].sequential_start_mbps, d['sdb'].sequential_end_mbps, d['sdb'].random_reads_per_second, d['sdb'].limited_by)
          == (171.2, 92.3, 74.5, 'drive'))
    check('an unmeasured drive reads 0.0 and no time, never a made-up number', (d['sda'].best_sequential_mbps, d['sda'].measured_at, d['sda'].limited_by) == (0.0, '', ''))
    check('both dock drives carry the shared link and what it carried together',
          d['sdc'].shared_link == d['sdd'].shared_link == 'usb4/4-1' and d['sdc'].shared_link_together_mbps == 388.4)
    p = {r.partition_name: r for r in rows(manager, 'IsleStoragePartition')}
    check('partitions reference their drive row', p['sdb1'].drive == d['sdb'].name and p['sdc1'].drive == d['sdc'].name)
    check('roles, free space and the volumes it holds', p['sdb1'].available_known and p['sdb1'].available_bytes == 418 * 10**9
          and p['sdb1'].volume_bytes == 30500000 and p['sdc1'].volume_bytes == 1200000000)
    v = {r.volume_name: r for r in rows(manager, 'IsleStorageVolume')}
    check('volumes name their app and partition row', (v['polari-isle_backend-data'].app, v['polari-isle_backend-data'].partition) == ('polari-isle', p['sdb1'].name)
          and v['forge_git'].partition == p['sdc1'].name)
    check('anonymous volumes are not rows', len(v) == 2)
    n = rows(manager, 'IsleNetworkLink')
    check('network links, the hidden-address name kept as reported', [(r.interface, r.kind, r.speed_mbps, r.carries_isle) for r in n]
          == [('eno1', 'wired', 1000, True), ('wlx-adapter-1', 'wifi', 72, False)], str([(r.interface, r.speed_mbps) for r in n]))
    check('no serial reached a row', not any('DOCK1' in json.dumps(vars(r), default=str) for c in isp.CLASSES for r in rows(manager, c)))

    other = fact(json.dumps(dict(json.loads(FIX['isle.storage_drives']), drives=json.loads(FIX['isle.storage_drives'])['drives'][:1], volumes=[])))
    post(api, report('econ-core', **{'isle.storage_drives': other}))
    check('another device adds its own rows', len(rows(manager, 'IsleStorageDrive', 'econ-core')) == 1 and len(rows(manager, 'IsleStorageDrive', 'pol-core')) == 4)
    check('it did not touch the first device', len(rows(manager, 'IsleNetworkLink', 'pol-core')) == 2 and not rows(manager, 'IsleNetworkLink', 'econ-core'))

    s = post(api, report('pol-core', docker=fact(True)))
    check('a report without the facts keeps the rows', s.media.get('ok') and len(rows(manager, 'IsleStorageDrive', 'pol-core')) == 4
          and 'IsleStorageDrive' not in s.media['counts'])
    for bad in ('not json', '{"schemaVersion":2,"drives":[]}', '{"schemaVersion":1,"drives":[{"id":"x"}]}'):
        post(api, report('pol-core', **{'isle.storage_drives': fact(bad)}))
    post(api, report('pol-core', **{'isle.storage_drives': fact('', status='error')}))
    check('facts that cannot be read keep the rows', len(rows(manager, 'IsleStorageDrive', 'pol-core')) == 4
          and len(rows(manager, 'IsleStorageVolume', 'pol-core')) == 2)

    fewer = json.loads(FIX['isle.storage_drives'])
    fewer['drives'], fewer['volumes'] = fewer['drives'][1:2], []
    s = post(api, report('pol-core', **{'isle.storage_drives': fact(json.dumps(fewer))}))
    check('the next readable report replaces the drive, partition and volume rows', len(rows(manager, 'IsleStorageDrive', 'pol-core')) == 1
          and len(rows(manager, 'IsleStoragePartition', 'pol-core')) == 1 and not rows(manager, 'IsleStorageVolume', 'pol-core'), str(s.media))
    check('and leaves the network links (their own fact)', len(rows(manager, 'IsleNetworkLink', 'pol-core')) == 2)

    hostile = json.loads(FIX['isle.storage_drives'])
    hostile['drives'][0]['sizeBytes'] = -5
    hostile['drives'][0]['model'] = 'x' * 5000
    hostile['drives'][0]['link']['ceilingMBps'] = 1e400                  # not finite
    post(api, report('econ-core', **{'isle.storage_drives': fact(json.dumps(hostile).replace('Infinity', '1e999'))}))
    r = next(r for r in rows(manager, 'IsleStorageDrive', 'econ-core') if r.drive_name == 'sda')
    check('values from another machine are bounded', r.size_bytes == 0 and len(r.model) == isp.TEXT and r.link_ceiling_mbps == 0.0)

    post(api, {'device': 'pol-core', 'retire': True})
    check('a retired device loses its profile rows', not any(rows(manager, c, 'pol-core') for c in isp.CLASSES))
    check('the other device keeps its rows', rows(manager, 'IsleStorageDrive', 'econ-core'))

    failed = [label for label, ok in _results if not ok]
    print('%d passed, %d failed' % (len(_results) - len(failed), len(failed)))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
