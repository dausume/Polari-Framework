"""Match generated hardware to existing catalogue rows, without installing parts.

Matching a nominal table identity is not proof of geometry fit or equivalence.
Uncatalogued candidates stay explicit; cutter/coupon assets are not physical BOM
parts. No canonical rows, assembly membership or procurement counts are changed.
"""
import hashlib
import json
import math
from pathlib import Path

PIN = 'fddd07af422b7d3a69098b32333711c5eeae184c'
PHYSICAL = {'ISO7380-1', 'ISO4762', 'ISO4032', 'ISO4035', 'DIN562'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def match(report, variants):
    if report.get('source_commit') != PIN or report.get('units') != 'mm':
        raise ValueError('Pinned source and millimetres required')
    if report.get('thread_generation_mode') != 'standard, unscaled; user 3D-print compensation refused':
        raise ValueError('Explicit nominal unscaled thread generation required')
    by_name = {r['name']: r for r in variants}
    if len(by_name) != len(variants):
        raise ValueError('Duplicate catalogue identities')
    result = []
    for identity, item in report['items'].items():
        kind = item.get('workbench_type')
        if kind not in PHYSICAL:
            if kind != 'ScrewTap' and not identity.startswith('coupon-'):
                raise ValueError('Unrecognized generated item role')
            result.append(dict(candidate_id=identity, role='cutter-or-demonstration', variant_ref=None,
                               status='not a physical hardware candidate', quantity=None))
            continue
        diameter = item['diameter']; length = item['nominal_length_mm']
        expected = kind.lower() + '-' + diameter
        if kind in {'ISO7380-1', 'ISO4762'}:
            if type(length) not in (int, float) or not math.isfinite(length) or length <= 0:
                raise ValueError('Explicit positive screw length required')
            expected += 'x' + format(length, 'g')
        elif length is not None:
            raise ValueError('Nut does not have screw length')
        if identity != expected:
            raise ValueError('Identity does not match generated standard/size/length')
        if item.get('thread') is not True or item.get('right_handed') is not True:
            raise ValueError('Current catalogue binding supports modeled right-handed threads only')
        if item.get('valid') is not True or type(item.get('solids')) is not int or item['solids'] != 1:
            raise ValueError('Generated hardware must have a valid single-solid report')
        tables = report['dimension_tables']
        # The original M3-only package predates the nested M2/M3 report.
        if diameter == 'M3' and kind + 'def' in tables:
            table = tables[kind + 'def']
        else:
            table = tables[diameter][kind + 'def']
        variant = by_name.get(identity)
        if variant is None:
            result.append(dict(candidate_id=identity, role='physical-hardware-candidate', variant_ref=None,
                               status='not present in supplied catalogue; no row invented', quantity=None))
            continue
        if variant['family_ref'] != kind.lower() or variant['size_key'] != diameter:
            raise ValueError('Catalogue family or size mismatch')
        dims = json.loads(variant['dims_json'])
        # The importer omits the preferred-size metadata, not geometric dimensions.
        keys = set(table) - {'preferred'}
        if keys != set(dims) - {'d', 'L'} or any(type(table[k]) not in (int, float) or
                not math.isfinite(table[k]) or type(dims[k]) not in (int, float) or dims[k] != table[k] for k in keys):
            raise ValueError('Generated dimension table differs from catalogue')
        if dims['d'] != float(diameter[1:]) or variant['length_mm'] != (-1 if length is None else length):
            raise ValueError('Catalogue diameter or length differs')
        if length is not None and dims.get('L') != length:
            raise ValueError('Catalogue resolved length differs')
        result.append(dict(candidate_id=identity, role='physical-hardware-candidate', variant_ref=identity,
                           status='nominal identity and dimension table matched', compared_dimension_keys=sorted(keys),
                           feature_refs=json.loads(variant['interfaces_json']), quantity=None))
    return result


def bind_package(package_dir, variants):
    root = Path(package_dir).resolve()
    manifest = json.loads((root / 'MANIFEST.json').read_text())
    if manifest.get('workbench_commit') != PIN:
        raise ValueError('Unpinned workbench manifest')
    for name, meta in manifest['files'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or sha(path) != meta['sha256']:
            raise ValueError('Missing, changed or escaping asset')
    if 'REPORT.json' not in manifest['files']:
        raise ValueError('Report not bound in manifest')
    rows = match(json.loads((root / 'REPORT.json').read_text()), variants)
    for row in rows:
        row['assets'] = [{'path': name, **meta} for name, meta in manifest['files'].items()
                         if name in [row['candidate_id'] + suffix for suffix in ('.FCStd', '.step', '.stl')]]
        if len(row['assets']) != 3:
            raise ValueError('Expected native, STEP and mesh for each generated item')
    return dict(schema='polari.generated-hardware-catalog-match.v1', matches=rows,
                manifest_sha256=sha(root / 'MANIFEST.json'), report_sha256=sha(root / 'REPORT.json'),
                canonical_rows_mutated=False, geometry_fit_verified=False,
                quantity_policy='No installed or procurement quantities inferred from asset availability',
                limits=['Nominal source/table match only; not manufacturing, mate or contact validation.',
                        'Catalogue thread feature extent is nominal; usable engagement requires a separate geometric study.'])
