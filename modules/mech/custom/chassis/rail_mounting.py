"""Source-bound rail mounting correspondence; no installation qualification.

Consumes native cylinder observations in rail-local coordinates. Axis proximity
is an identity matching threshold, never a fit or manufacturing tolerance.
"""
import copy
import hashlib
import json
import math
from .source_slider import require, number

VERSION = 'source-rail-mounting-1'
MATCH_MM = 1e-6


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def pin(binding):
    require(bool(binding['instance_ref']), 'Occurrence identity required')
    h = binding['local_native']['asset']['sha256']
    require(isinstance(h, str) and len(h) == 64 and all(c in '0123456789abcdef' for c in h), 'Source hash required')
    return dict(instance_ref=binding['instance_ref'], source_sha256=h)


def axial_distance(cylinder, datum):
    a = [number(x) for x in cylinder['axis']]
    c = [number(x) for x in cylinder['center_mm']]
    p = [number(x) for x in datum['origin_local_mm']]
    require(len(a) == len(c) == len(p) == 3, 'Three-dimensional axis required')
    require(abs(sum(x*x for x in a)-1) < 1e-7, 'Unit cylinder axis required')
    if abs(abs(a[1])-1) > 1e-7:
        return None
    # All measured mounting bores are parallel to rail-local Y.
    return math.hypot(c[0]-p[0], c[2]-p[2])


def build(observation):
    o = copy.deepcopy(observation)
    pair, rail, mount = o['pair'], o['rail_binding'], o['mount']
    rp = pin(rail)
    require(pair['rail_instance_ref'] == mount['source_instance_ref'] == rp['instance_ref'], 'Mixed rail identity')
    require(mount['source_sha256'] == rp['source_sha256'], 'Stale rail hash')
    require(pair['axis'] in ('Y', 'Z'), 'Unsupported rail stage')
    require(pair['selected_mounting_holes'] is None, 'Source plan must retain unresolved selection')
    datums = mount['datums']
    require(len(datums) == 10 and len({d['id'] for d in datums}) == 10, 'Ten distinct source bores required')
    for i, d in enumerate(datums):
        require(d['axis_local'] == [0, 1, 0], 'Unexpected mount axis')
        require(abs(number(d['origin_local_mm'][2])-(5+15*i)) < MATCH_MM, 'Source bore order changed')
        require(abs(number(d['through_radius_mm'])-1.2) < MATCH_MM, 'Source bore radius changed')
    groups = {r: [] for r in ('screw', 'nut', 'adapter')}
    seen = set()
    for m in o['members']:
        b = m['binding']; identity = pin(b); ref = identity['instance_ref']
        require(ref in pair['member_instance_refs'] and ref not in seen, 'Foreign or duplicate member')
        seen.add(ref)
        label = b['source_label_path'][-1]
        role = ('screw' if label.startswith('M2x6 SHCS') else 'nut' if label.startswith('M2 Hex Nut') else 'adapter' if label.startswith('M2 Hex Adapter') else None)
        require(role is not None and role == m['role'], 'Hardware role disagrees with source name')
        require(m['valid'] is True and m['solid_count'] == 1, 'Valid single native solid required')
        groups[role].append(m)
    require([len(groups[r]) for r in ('screw', 'nut', 'adapter')] == [10, 10, 1], 'Expected ten screws, ten nuts and one adapter')
    mappings = []
    for d in datums:
        record = dict(mount_id=d['id'], origin_local_mm=d['origin_local_mm'], members={})
        for role in groups:
            candidates = []
            for m in groups[role]:
                radius = 1.2 if role == 'adapter' else 1.0
                matches = [(c, axial_distance(c, d)) for c in m['cylinders'] if abs(number(c['radius_mm'])-radius) < MATCH_MM]
                matches = [(c, delta) for c, delta in matches if delta is not None and delta < MATCH_MM]
                if matches:
                    c, delta = min(matches, key=lambda x:x[1])
                    candidates.append(dict(**pin(m['binding']), source_face_index=c['face_index'], axis_distance_mm=delta))
            require(len(candidates) == 1, 'Missing or ambiguous '+role+' at '+d['id'])
            record['members'][role] = candidates[0]
        mappings.append(record)
    for role in ('screw', 'nut'):
        require(len({r['members'][role]['instance_ref'] for r in mappings}) == 10, 'Hardware reused across bores')
    stage = pair['axis'].lower()
    counts = dict(screw=10, nut=10, adapter=1)
    return dict(schema='polari.source-rail-mounting.v1', version=VERSION, revision=digest(o), observation=o,
        rail=rp, host_interface=pair['host_interface'], mounts=mappings, source_counts=counts,
        upstream_count_discrepancy=dict(reported_nuts=pair['source_nut_count'], observed_named_nuts=10,
            reason='M2 Hex Adapter is a separate part, not an M2 Hex Nut'),
        pattern_candidates=dict(source_all=[d['id'] for d in datums], alternate_odd=[d['id'] for d in datums[::2]], alternate_even=[d['id'] for d in datums[1::2]]),
        selected_pattern=None, workflow_bindings=dict(retention_stage='retain-carriages', selection_stage='resolve-mounting-pattern',
            nut_reservation_stage=stage+'-nut-strip', loose_engagement_stage=stage+'-center-loose', tightening_stage=stage+'-tighten'),
        qualification=dict(source_correspondence_only=True, physical_installation=False, tool_access=False,
            thread_engagement=False, torque=False, retention=False),
        identity_match_threshold_mm=MATCH_MM, threshold_scope='Source axis correspondence only; not physical fit tolerance')


def validate(definition):
    require(definition == build(definition['observation']), 'Mounting definition changed; rebuild required')


def study_pattern(definition, pattern):
    """Reserve existing identities for a candidate study without executing a stage."""
    validate(definition)
    require(pattern in definition['pattern_candidates'], 'Unknown candidate pattern')
    ids = definition['pattern_candidates'][pattern]
    rows = [m for m in definition['mounts'] if m['mount_id'] in ids]
    return dict(definition_revision=definition['revision'], candidate=pattern, mount_ids=ids,
        reserved_screw_refs=[m['members']['screw']['instance_ref'] for m in rows],
        reserved_nut_refs=[m['members']['nut']['instance_ref'] for m in rows],
        shared_adapter_ref=rows[0]['members']['adapter']['instance_ref'],
        host_instance_ref=definition['host_interface']['host_instance_ref'],
        workflow_bindings=definition['workflow_bindings'], selection_approved=False, execution_ready=False,
        missing_evidence=['Chosen manual hole parity and source/CAD reconciliation', 'Insertion and nut capture path',
                          'Driver swept-volume access', 'Thread engagement and tightening specification', 'Temporary retainer geometry'])
