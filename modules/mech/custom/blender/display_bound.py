"""Pure acceptance rules and read-only file gate for slot display evidence.

These checks authenticate the reported evidence relationships, not the OCC
calculation itself. Native manufacturing or assembly fit is not certified.
"""
import math
from contracts import read, sha, verified

MAX_OVERLAP_MM3 = 1e-6
MIN_DISTANCE_MM = .09
MAX_DISPLAY_BUDGET_MM = .001


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def clearance_accepted(overlap, distance):
    return (finite_number(overlap) and 0 <= overlap < MAX_OVERLAP_MM3
            and finite_number(distance) and distance > MIN_DISTANCE_MM)


def expanded_display_bounds(report, contract):
    budget = report['display_precision_budget_mm']
    escape = report['max_envelope_escape_mm']
    if not (finite_number(budget) and finite_number(escape)
            and 0 <= escape <= budget < MAX_DISPLAY_BUDGET_MM):
        raise ValueError('Unsupported display precision allowance or observed escape')
    bounds = contract['qualification']['swept_bounds_source_local_mm']
    if (not isinstance(bounds, list) or len(bounds) != 6
            or not all(finite_number(v) for v in bounds)
            or any(bounds[i] >= bounds[i+3] for i in range(3))):
        raise ValueError('Invalid canonical swept bounds')
    return [v + (-budget if i < 3 else budget) for i, v in enumerate(bounds)]


def validate_display_bound(report, bound, contract, manifest, *, blend_sha256,
                           contract_sha256, reopen_report_sha256,
                           source_cached_document_sha256):
    """Validate plain data against hashes computed by the caller from actual files."""
    try:
        expected = expanded_display_bounds(report, contract)
        hashes = [blend_sha256, contract_sha256, reopen_report_sha256,
                  source_cached_document_sha256]
        if any(not isinstance(h, str) or len(h) != 64
               or any(c not in '0123456789abcdef' for c in h) for h in hashes):
            raise ValueError('Invalid actual file hash')
        if (report['blend_sha256'] != blend_sha256
                or report['contract_sha256'] != contract_sha256
                or type(report['frames_checked']) is not int
                or report['frames_checked'] != 144):
            raise ValueError('Unverified/stale animation')
        if (bound['schema'] != 'polari.blender-slot-display-bound/1'
                or bound['passed'] is not True
                or bound['reopen_report_sha256'] != reopen_report_sha256
                or bound['contract_sha256'] != contract_sha256
                or bound['source_cached_document_sha256'] != source_cached_document_sha256
                or manifest['files']['Slot_nut_study.FCStd']['sha256'] != source_cached_document_sha256):
            raise ValueError('Unbound display evidence or cached native source')
        allowance = bound['display_precision_allowance_mm']
        expanded = bound['expanded_bounds_source_local_mm']
        if (not finite_number(allowance)
                or allowance != report['display_precision_budget_mm']
                or not isinstance(expanded, list) or len(expanded) != 6
                or not all(finite_number(v) for v in expanded)
                or expanded != expected):
            raise ValueError('Display envelope differs from canonical bounds plus budget')
        if not clearance_accepted(bound['common_volume_mm3'], bound['minimum_distance_mm']):
            raise ValueError('Display overlap/distance does not meet native checker thresholds')
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError('Incomplete or malformed display evidence') from exc
    return True


def validate_display_files(root, out):
    """No writes or CAD/Blender imports; suitable for rendering and offline review."""
    report = read(out/'LOADING-REOPEN.json')
    bound = read(out/'DISPLAY-BOUND.json')
    contract_path = root/'assembly/SLOT-LOADING.json'
    directory = root/'slot-nut-study'
    manifest = read(directory/'MANIFEST.json')
    native = verified(directory, 'Slot_nut_study.FCStd',
                      manifest['files']['Slot_nut_study.FCStd']['sha256'])
    return validate_display_bound(
        report, bound, read(contract_path), manifest,
        blend_sha256=sha(out/'square-slot-loading.blend'),
        contract_sha256=sha(contract_path),
        reopen_report_sha256=sha(out/'LOADING-REOPEN.json'),
        source_cached_document_sha256=sha(native))
