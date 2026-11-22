"""Sampled source nut-strip studies; no continuous path or physical capture claim."""
import copy
from . import rail_mounting
from .source_slider import require, number
from .ideal_frame_constraints import ident, mul, inv
from .representation_bindings import _rigid

AXIAL_SAMPLES = list(range(-225, 226, 25))
NORMAL_SAMPLES = [-8, -4, -2, -1, 0, 1, 2, 4, 8]
NUT_SAMPLES = [-3, -1, -0.5, 0, 0.5, 1, 3]


def measurement(row):
    for key in ('common_mm3', 'distance_mm'):
        require(number(row[key]) >= 0, 'Nonnegative native measurement required')


def samples(rows, key, expected):
    require([number(r[key]) for r in rows] == expected, 'Incomplete or reordered native sample grid')
    for row in rows: measurement(row)


def build(mounting, native):
    rail_mounting.validate(mounting)
    n = copy.deepcopy(native)
    require(n['rail_ref'] == mounting['rail']['instance_ref'], 'Mixed rail identity')
    require(n['host_ref'] == mounting['host_interface']['host_instance_ref'], 'Mixed host identity')
    nuts = {m['members']['nut']['instance_ref'] for m in mounting['mounts']}
    adapter = mounting['mounts'][0]['members']['adapter']['instance_ref']
    require(n['adapter_ref'] == adapter, 'Mixed adapter identity')
    require(len(n['nut_refs']) == 10 and set(n['nut_refs']) == nuts, 'Wrong loaded-strip members')
    require(len(n['capture']) == 10 and {c['nut_ref'] for c in n['capture']} == nuts, 'Missing nut capture observations')
    for c in n['capture']:
        measurement(c['source']); measurement(c['host'])
        samples(c['normal_samples'], 'dy_mm', NUT_SAMPLES)
    measurement(n['adapter_host'])
    samples(n['axial_samples'], 'dz_mm', AXIAL_SAMPLES)
    samples(n['normal_samples'], 'dy_mm', NORMAL_SAMPLES)
    # Native records are source-bound but not independently authenticated here.
    rail_frame = mounting['observation']['rail_binding']['local_native']['to_source_world']
    _rigid(rail_frame)
    bindings = {m['binding']['instance_ref']:m['binding'] for m in mounting['observation']['members']}
    for ref in nuts | {adapter}: _rigid(bindings[ref]['local_native']['to_source_world'])
    return dict(schema='polari.source-rail-capture.v1', revision=rail_mounting.digest(dict(mounting_revision=mounting['revision'], native=n)),
        mounting_definition=copy.deepcopy(mounting), native_observation=n,
        moving_refs=sorted(nuts | {adapter}), stationary_host_ref=n['host_ref'],
        workflow_stage=mounting['workflow_bindings']['nut_reservation_stage'],
        maximum_sampled_axial_overlap_mm3=max(r['common_mm3'] for r in n['axial_samples']),
        maximum_sampled_normal_overlap_mm3=max(r['common_mm3'] for r in n['normal_samples']),
        source_adapter_host_overlap_mm3=n['adapter_host']['common_mm3'],
        source_nut_adapter_overlaps_mm3={c['nut_ref']:c['source']['common_mm3'] for c in n['capture']},
        qualification=dict(sampled_source_geometry_only=True, continuous_path=False, physical_capture=False,
                           insertion=False, removal=False, fixture_access=False, installation=False),
        scope='One isolated host and loaded adapter; screws, rail, adjacent frame bodies, tools and fixtures excluded. Overlap values retained without tolerance filtering.')


def validate(definition):
    require(definition == build(definition['mounting_definition'], definition['native_observation']), 'Changed capture study; rebuild required')


def sampled_pose(definition, dz_mm):
    """Prescribed axial study poses only; includes adapter and its existing nuts."""
    validate(definition)
    dz = number(dz_mm)
    require(dz in AXIAL_SAMPLES, 'Displacement has no native sample; continuous interpolation unqualified')
    m = definition['mounting_definition']; frame = m['observation']['rail_binding']['local_native']['to_source_world']
    t = ident(); t[2][3] = dz
    delta = mul(mul(frame, t), inv(frame))
    bindings = {v['binding']['instance_ref']:v['binding'] for v in m['observation']['members']}
    return {ref:mul(delta,bindings[ref]['local_native']['to_source_world']) for ref in definition['moving_refs']}
