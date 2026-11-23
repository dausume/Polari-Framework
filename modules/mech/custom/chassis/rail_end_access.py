"""Assembled source-context obstruction controls, not an installation schedule."""
import copy
from . import rail_capture, rail_mounting
from .source_slider import require, number


def build(capture, scene_refs, observation):
    rail_capture.validate(capture)
    refs=list(scene_refs);n=copy.deepcopy(observation)
    require(len(refs)==323 and len(set(refs))==323, 'Complete 323-occurrence source context required')
    moving=set(capture['moving_refs']);host=capture['stationary_host_ref']
    require(moving|{host} <= set(refs), 'Scene omits loaded strip or host')
    require(n['capture_revision']==capture['revision'], 'Stale capture revision')
    require(n['rail_ref']==capture['mounting_definition']['rail']['instance_ref'] and n['host_ref']==host, 'Mixed rail or host')
    require(len(n['moving_refs'])==len(moving) and set(n['moving_refs'])==moving, 'Changed loaded-strip membership')
    obstacles=set(refs)-moving-{host}
    require(len(n['obstacle_refs'])==len(obstacles) and set(n['obstacle_refs'])==obstacles, 'Obstacle coverage incomplete')
    require([number(s['dz_mm']) for s in n['samples']]==rail_capture.AXIAL_SAMPLES, 'Incomplete axial sample coverage')
    for s in n['samples']:
        candidates=s['aabb_candidate_refs']
        require(len(candidates)==len(set(candidates)) and set(candidates)<=obstacles, 'Invalid broad-phase candidate coverage')
        collisions=s['positive_intersections'];seen=set()
        for hit in collisions:
            ref=hit['instance_ref']
            require(ref in candidates and ref not in seen, 'Foreign or duplicate intersection')
            seen.add(ref)
            require(number(hit['common_mm3'])>0, 'Positive finite native intersection required')
    screws={m['members']['screw']['instance_ref'] for m in capture['mounting_definition']['mounts']}
    require(screws | {n['rail_ref']} <= set(refs), 'Source context omits rail or its mounting screws')
    directions={}
    for name,sign in [('negative_end',-1),('positive_end',1)]:
        rows=[s for s in n['samples'] if sign*s['dz_mm']>=0]
        blockers=sorted({hit['instance_ref'] for s in rows for hit in s['positive_intersections']})
        directions[name]=dict(sampled_blocker_refs=blockers,has_sampled_obstruction=bool(blockers),
            mounting_screw_blocker_refs=sorted(set(blockers)&screws),
            other_blocker_refs=sorted(set(blockers)-screws),
            beam_blocker_refs=sorted({h['instance_ref'] for s in rows for h in s['positive_intersections'] if h['is_frame_beam']}),
            max_pair_overlap_mm3=max((h['common_mm3'] for s in rows for h in s['positive_intersections']),default=0))
    return dict(schema='polari.source-rail-end-access.v1',revision=rail_mounting.digest(dict(capture_revision=capture['revision'],scene_refs=sorted(refs),observation=n)),
        capture_definition=copy.deepcopy(capture),source_scene_refs=sorted(refs),native_observation=n,
        workflow_stage=capture['workflow_stage'],directions=directions,
        stage_interpretation='Load the isolated rail host before surrounding source parts obstruct its ends; actual stage membership must be established separately.',
        qualification=dict(assembled_source_context_only=True,continuous_path=False,installation_stage_approved=False,
                           removal_sequence_approved=False,tool_access=False,physical_insertion=False),
        scope='Source-context obstruction diagnostic. AABB is only broad-phase pruning; listed positive volumes are native BRep intersections. No blockers are automatically removed or hidden.')


def validate(definition):
    require(definition==build(definition['capture_definition'],definition['source_scene_refs'],definition['native_observation']), 'Changed end-access study; rebuild required')
