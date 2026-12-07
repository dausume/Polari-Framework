"""Opt-in, read-only source-role overlay. Does not validate geometry or thread fit."""
import copy
import hashlib
import json
import re
from collections import Counter
from pathlib import Path, PurePosixPath


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique)


def _digest(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def _read(root, relative):
    _require(isinstance(relative, str) and relative and '\\' not in relative,
             'invalid review path')
    path = PurePosixPath(relative)
    _require(not path.is_absolute() and all(p not in ('..', '.') for p in path.parts),
             'review path must be confined')
    target = root.joinpath(*path.parts).resolve()
    _require(target.is_relative_to(root) and target.is_file(), 'review path must be confined file')
    return target.read_bytes()


def apply_roles(bundle, review_dir, expected_manifest_sha256):
    """Return separate role bindings for every canonical instance; never mutate bundle.

    Caller supplies the trusted review manifest hash. Paths in the manifest are
    confined to review_dir, including symlinks. Source scope is retained verbatim
    and explicitly provisional. This function does not load geometry assets.
    """
    try:
        return _apply(bundle, Path(review_dir).resolve(), expected_manifest_sha256)
    except (KeyError, TypeError, AttributeError, json.JSONDecodeError, OSError) as exc:
        raise ValueError('malformed role review or source bundle') from exc


def _apply(bundle, root, expected):
    _require(_digest(expected), 'invalid manifest hash')
    manifest_bytes = _read(root, 'MANIFEST.json')
    _require(_sha(manifest_bytes) == expected, 'review manifest identity mismatch')
    manifest = _json(manifest_bytes)
    files = manifest['files']
    _require(isinstance(files, dict) and files, 'malformed manifest files')
    loaded = {}
    for name, digest in files.items():
        _require(_digest(digest), 'invalid review file hash')
        content = _read(root, name)
        _require(_sha(content) == digest, 'review file hash mismatch')
        loaded[name] = content
    corrections = _json(loaded['ROLE-CORRECTIONS.json'])
    review = _json(loaded['HEATSET-USE-REVIEW.json'])
    _require(corrections['schema'] == 'voron.source-role-overlay/1', 'wrong overlay schema')
    _require(review['schema'] == 'voron.heatset-use-review/1', 'wrong review schema')
    upstream = bundle['source']['upstream_master_sha256']
    _require(_digest(upstream) and upstream == corrections['source_sha256'] == review['source_sha256'],
             'upstream source mismatch')
    inventories = [x for x in bundle['source_evidence']
                   if x['package'] == 'late' and x['path'] == 'evidence/late/INVENTORY.json']
    _require(len(inventories) == 1 and inventories[0]['sha256'] == corrections['source_inventory_sha256']
             == review['evidence_inputs']['late-support-assets/INVENTORY.json'], 'source inventory mismatch')
    manual = review['manual']['sha256']
    _require(manual == '69f989092ea63b60a15407ce1c4b4f9e260702330ae00416a059eb705d5170fe', 'manual source revision mismatch')
    pages = {}
    for image in review['manual']['page_images']:
        n = image['page']
        _require(type(n) is int and n > 0 and n not in pages, 'invalid manual page')
        _require(image['path'] in files and files[image['path']] == image['sha256'], 'manual image mismatch')
        pages[n] = image
    changes = corrections['changes']
    _require(isinstance(changes, list) and len(changes) == 20, 'expected twenty role corrections')
    bindings = bundle['geometry_bindings']
    by_key = {x['source_occurrence_key']: x for x in bindings}
    instances = [x['name'] for x in bundle['rows']['MechPartInstance']]
    _require(len(by_key) == len(bindings) and len(set(instances)) == len(instances)
             and {x['instance_ref'] for x in bindings} == set(instances)
             and len(bindings) == len(instances), 'duplicate or unmatched canonical instance')
    applied = {}
    for change in changes:
        key = change['source_occurrence_key']
        _require(key in by_key and key not in applied, 'duplicate or unknown occurrence')
        source = by_key[key]
        _require(type(change['source_pd']) is int and change['source_pd'] == source['source_pd'], 'source PD mismatch')
        _require(change['old_label'] == source['asset_role'], 'prior role mismatch')
        _require(type(change['quantity_change']) is int and change['quantity_change'] == 0, 'quantity change forbidden')
        _require(change['manual_sha256'] == manual, 'manual hash mismatch')
        _require(isinstance(change['manual_pages'], list) and change['manual_pages']
                 and all(type(p) is int and p in pages for p in change['manual_pages']), 'missing manual page evidence')
        _require(isinstance(change['evidence_qualification'], str) and change['evidence_qualification'].strip(), 'missing qualification')
        applied[key] = change
    _require(Counter(x['new_label'] for x in changes) == Counter({
        'drive-half-connector-screw': 4, 'motor-mounting-screw': 8,
        'drive-to-rear-upright-end-screw': 2, 'drive-to-frame-slot-nut-screw': 6}), 'unexpected role distribution')
    result = []
    for source in bindings:
        change = applied.get(source['source_occurrence_key'])
        result.append(dict(instance_ref=source['instance_ref'], source_occurrence_key=source['source_occurrence_key'],
                           source_pd=source['source_pd'], prior_asset_role=source['asset_role'],
                           effective_asset_role=change['new_label'] if change else source['asset_role'],
                           source_scope=copy.deepcopy(source['source_scope']), source_scope_updated=False,
                           source_scope_qualification='Original provisional scope retained; role review does not reclassify scope.',
                           evidence=copy.deepcopy(change), geometry_or_quantity_changed=False))
    return {'schema': 'polari.reviewed-source-role-bindings.v1', 'review_manifest_sha256': expected,
            'source_upstream_sha256': upstream, 'corrected_count': len(applied), 'bindings': result,
            'geometry_or_quantity_changed': False, 'source_scope_updated': False}
