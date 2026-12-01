"""
@module mech.mech_animation_seed

Assembly step-by-step animation (Dustin 2026-11-29: "real physics simulation resulting in an assembly step by step
animation that proofs the concept") as runnable solutions. Input: a motion script (schema assembly-motion/1) written
by the step / proof engine. Output (outside the repo): one video per node of the assembly tree (sub-assemblies first,
each holding only itself), segments that join without re-encoding, stills, and existing Render rows.

  mech-assembly-motion-validate -> mech-run-assembly-motion-validate   load + validate; named refusal; pose-chain errors
  mech-assembly-animation-plan  -> mech-run-assembly-animation-plan    timelines, auto-directed shots, framing guarantee
  mech-assembly-animation       -> mech-run-assembly-animation         render (Blender, external engine) + node videos
  mech-assembly-video-aggregate -> mech-run-assembly-video-aggregate   one video from any selection of the tree

Its own seed file; the pairs are appended in mech_motion_seed.mech_seed_pairs() to the existing class entries.
No rows are seeded: the analyses write RenderSourceModel / RenderSession / RenderRecordingJob / RenderPartAsset.

@consumers mech.mech_motion_seed (seed pairs), mech.mech_animation_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-assembly-motion-validate', 'mech.custom.animation.analyses:validate_motion',
     {'script': 'path of the motion script (motion.json, schema assembly-motion/1)'},
     'Load and validate a motion script. A malformed script is refused with a named reason (bad-schema, unknown-body, '
     'bad-rotation, ...). Reports pose-chain errors (a motion that does not start where the previous one ended, or a '
     'body whose last motion does not end at its final pose) and the assembly tree (root plus one node per '
     'sub-assembly).'),
    ('mech-assembly-animation-plan', 'mech.custom.animation.analyses:plan_animation',
     {'script': 'path of the motion script', 'out': 'output folder (outside the repo)',
      'preset': 'draft | standard | final'},
     'Plan the videos without rendering: per node a timeline (the recorded motion replayed exactly: linear, rotation '
     'about the axis, screw = turns x 360 deg with turns x pitch advance), an automatic camera per step (focal shot '
     'chosen by visibility, framing checked on every frame) and a roll-call of the parts, written as self-contained '
     'render jobs.'),
    ('mech-assembly-animation', 'mech.custom.animation.analyses:assembly_animation',
     {'script': 'path of the motion script', 'out': 'output folder (outside the repo)',
      'preset': 'draft | standard | final', 'workers': 'parallel Blender processes on this machine',
      'max_node_s': 'longest video per node (s); longer ones are played faster, and say so'},
     'Render the assembly step by step as H.264 videos: one per node of the assembly tree (each sub-assembly built in '
     'its own video, then carried into its parent as one piece), each with a title card, a roll-call of its parts, '
     'one segment per step with the proof level, grade, checks and physics numbers of the motion script burned in, '
     'and a summary card. A failed step is shown failing, never as if it worked. The video states that it replays '
     'the recorded motion. Unchanged segments are not rendered again.'),
    ('mech-assembly-video-aggregate', 'mech.custom.animation.analyses:video_aggregate',
     {'index': 'index.json of a rendered assembly', 'out': 'output .mp4 path',
      'node': 'one node id (empty = the whole assembly)', 'descendants': 'include the node\'s sub-assemblies (default true)',
      'steps': 'comma list of step ids', 'step_range': 'two sequence numbers, from,to',
      'states': 'comma list of proven, provisional, failed, not-reached',
      'fastening_only': 'only steps that use a tool or a screw motion'},
     'Join any selection of an assembly\'s rendered steps into one video, sub-assemblies before the steps that use '
     'them, with a title card, a chapter card per node and a summary card. Segments are copied, not re-encoded. '
     'Refuses an unknown step or node, an empty selection, or segments with different encoding.'),
)
SEED_ANIMATION_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='assembly-animation-r1',
    notes='Display replay of the motion script; proofs stay on the B-rep solids and the proof records. Blender is '
          'the rendering engine only (no Blender physics).')
    for n, ref, p, d in _OPS]
SEED_ANIMATION_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def animation_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_ANIMATION_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_ANIMATION_SOLUTIONS)]
