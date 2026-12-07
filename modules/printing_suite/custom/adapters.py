"""
@module printing_suite.custom.adapters

The REAL adapters the API hands the pipeline (each refuses by returning
None / '' when its dependency is absent): the casting planner, mathshapes
shape export, an artifact cache (MinIO through mathshapes' cad_minio when
configured, else a local directory under the instance's data dir), the
slicers (Kiri:Moto and PrusaSlicer, each in its own throwaway container —
printing_suite.custom.slicers; needs docker on the host, so on a bare
container instance this adapter is absent and the slice step refuses),
and Moonraker's upload API on the printer guest.
"""
import hashlib
import json
import os
import urllib.request
import uuid

CACHE_DIR = os.environ.get('POLARI_PRINT_CACHE', '/data/printing-cache')


def build(manager):
    ctx = {}
    tables = getattr(manager, 'objectTables', None) or {}
    ctx['rows'] = lambda cls: list((tables.get(cls, {}) or {}).values())
    ctx['find_row'] = lambda cls, name: next((r for r in ctx['rows'](cls) if getattr(r, 'name', '') == name), None)
    def save(row):
        try:
            manager.db.saveInstanceInDB(row)
        except Exception:  # noqa: BLE001
            pass
    ctx['save'] = save
    import time
    ctx['now'] = lambda: time.strftime('%Y-%m-%dT%H:%M:%S')
    try:
        from casting.nesting_wizard_basis import plan_nesting
        ctx['plan_nesting'] = lambda part, target, feedstock: plan_nesting(manager, part, target, feedstock_name=feedstock)
    except Exception:  # noqa: BLE001
        pass
    try:
        from mathshapes.custom.cad_import import export_shape
        def _export(shape, fmt='stl'):
            r = export_shape(manager, shape, fmt)
            if isinstance(r, (bytes, bytearray)):
                return bytes(r)
            if isinstance(r, dict):
                if r.get('bytes'):
                    return r['bytes']
                if r.get('ok') and (r.get('minio_key') or r.get('key')):
                    from mathshapes.custom import cad_minio
                    return cad_minio.get_bytes(manager, r.get('minio_key') or r.get('key'), r.get('bucket', cad_minio.EXPORT_BUCKET))
            return b''
        ctx['export_shape'] = _export
    except Exception:  # noqa: BLE001
        pass
    # cache: MinIO when the store answers, else the data dir
    def cache_put(key, data):
        try:
            from mathshapes.custom.cad_minio import put_bytes, store_status
            if store_status(manager).get('ok'):
                put_bytes(manager, 'printing', key, data)
                return 'minio:printing/' + key
        except Exception:  # noqa: BLE001
            pass
        path = os.path.join(CACHE_DIR, key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'wb').write(data)
        return 'file:' + path
    def cache_get(store_key):
        if store_key.startswith('file:'):
            return open(store_key[5:], 'rb').read()
        if store_key.startswith('minio:'):
            from mathshapes.custom.cad_minio import get_bytes
            bucket, key = store_key[6:].split('/', 1)
            return get_bytes(manager, key, bucket)
        return b''
    ctx['cache_put'] = cache_put
    ctx['cache_get'] = cache_get
    if _slicers_present():
        ctx['slice_stl'] = slice_model
    ctx['printer_url'] = lambda printer: printer_url(ctx, printer)
    ctx['moonraker_upload'] = moonraker_upload
    return ctx


def _slicers_present():
    """True when at least one slicer image is on this host (docker absent → False)."""
    try:
        from printing_suite.custom import slicers
        return any(slicers.ready().values())
    except Exception:  # noqa: BLE001
        return False


def slice_model(stl_bytes, profile, slicer_profile):
    """Slice with the slicer the PrintProfile names, in that slicer's throwaway container → gcode bytes."""
    from printing_suite.custom import slicers
    return slicers.slice_model(stl_bytes, profile, slicer_profile)


def printer_url(ctx, printer):
    """http://<guest ip>:7125 from the voron guest's HardwareAppState (pushed by the isle)."""
    p = ctx['find_row']('PrinterDefinition', printer)
    guest = getattr(p, 'hardware_app', '') if p else ''
    for s in ctx['rows']('HardwareAppState'):
        if getattr(s, 'app', '') == guest and getattr(s, 'ip', ''):
            return 'http://%s:7125' % s.ip
    return ''


def moonraker_upload(url, filename, gcode, start=True):
    boundary = uuid.uuid4().hex
    body = b''.join([b'--' + boundary.encode() + b'\r\n',
                     b'Content-Disposition: form-data; name="root"\r\n\r\ngcodes\r\n',
                     b'--' + boundary.encode() + b'\r\n',
                     b'Content-Disposition: form-data; name="print"\r\n\r\n' + (b'true' if start else b'false') + b'\r\n',
                     b'--' + boundary.encode() + b'\r\n',
                     ('Content-Disposition: form-data; name="file"; filename="%s"\r\nContent-Type: application/octet-stream\r\n\r\n' % filename).encode(),
                     gcode, b'\r\n--' + boundary.encode() + b'--\r\n'])
    req = urllib.request.Request(url.rstrip('/') + '/server/files/upload', data=body, method='POST',
                                 headers={'Content-Type': 'multipart/form-data; boundary=' + boundary})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            d = json.loads(resp.read() or b'{}')
            return {'ok': True, 'jobId': (d.get('result') or {}).get('item', {}).get('path', filename), 'sha256': hashlib.sha256(gcode).hexdigest()}
    except Exception as e:  # noqa: BLE001
        return {'ok': False, 'error': str(e)[:200]}
