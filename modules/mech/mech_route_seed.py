"""
@module mech.mech_route_seed

Slices dma-4 and dma-5 of EMBEDDED_PLAN_SET_REVIEW_R1 (§2 R-1, R-2, R-3, R-17; §4) as seeded rows: the route
extension class with NO rows (routes are written by the analysis), and two analyses, each with its one-call solution:

  mech-part-route        -> mech-run-part-route        a MechPartVariant's route: RoutingDefinition (per_unit part),
                                                       RoutingOperation rows naming capabilities, one
                                                       MechAssemblyOperation each; capability resolution; the
                                                       printed condition from the build orientation
  mech-part-feasibility  -> mech-run-part-feasibility  envelope (axes + exact diagonal), material, minimum wall,
                                                       piece count, from ManufacturingLimit rows only; graded

Pairs ride MECH_SEED_PAIRS (mech_motion_seed.mech_seed_pairs) through route_seed_pairs().

@consumers mech.mech_motion_seed (seed pairs), mech.mech_route_selftest, mech.mech_feasibility_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-part-route', 'mech.custom.part_route:part_route',
     {'variant': 'MechPartVariant name',
      'steps': "JSON list in order of {process, capability, summary?, orientation?}; process print | fdm-print | cut | "
               "saw-cut | drill | tap | anneal | coating | order | procure | assemble; capability a "
               "ManufacturingCapability name, a legacy rung label, or '' (the route is then inadmissible)",
      'orientation': "build orientation of print steps: x-up | y-up | z-up, or flat / standing for a part whose "
                     "length is its z axis ('' = not derived, named)",
      'stress_axis': "part axis the structural check stresses ('' = z when the part has a length)",
      'route': "route name ('' = part-route:<variant>@<hash of the steps>)"},
     'A part route as composition routing rows: a RoutingDefinition (per_unit part) whose operations name the '
     'ManufacturingCapability each assumes, plus one MechAssemblyOperation per operation holding the build '
     'orientation. Returns routing_report (admissibility), the capability each operation resolves to (resolved / '
     'legacy rung / unresolved, named), and the material condition the structural check must use (printed-XY when '
     'the stressed axis lies in the bed plane, printed-Z when it is vertical), with the reason in words.'),
    ('mech-part-feasibility', 'mech.custom.part_feasibility:part_feasibility',
     {'variant': 'MechPartVariant name',
      'material': 'core material name the part is made of',
      'capability': "ManufacturingCapability name ('' when a route is given)",
      'route': "RoutingDefinition name; its first shape / procure step naming a capability row is checked ('' = use "
               "capability)",
      'wall_nozzle_multiple': 'minimum wall as a multiple of scale:nozzle_diameter (default 2)',
      'orientation_mode': "combined (default: each orientation judged for envelope AND print rules) | envelope-only (the v1 envelope check, print rules NOT applied, labelled in the result)"},
     'Can this capability make this part in this material, and in how many pieces? Envelope (each axis vertical, '
     'axis-aligned and on the bed diagonal with the width counted), material in the capability list, thinnest wall '
     'against the nozzle for the lattice beam, piece count ceil(length / max piece length) when it does not fit. '
     'Reads ManufacturingLimit rows only. Graded valid / provisional (an uncited limit) / invalid (a missing limit, '
     'named); refuses naming the knob when no capability rows are loaded. For a part with a print rule set (the '
     'lattice beam: mech-lattice-print-rules) every orientation, standing and lying on each face, is judged for '
     'envelope AND print rules, each with its material condition along the length (printed-XY lying, printed-Z '
     'standing) and its maximum piece length; the best that passes both is chosen, and missing print limits are '
     'named (undetermined when no orientation can be judged).'),
)
SEED_ROUTE_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='dma-4' if n == 'mech-part-route' else 'dma-5',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 %s: composition routing rows, mech capability rows.'
          % ('dma-4' if n == 'mech-part-route' else 'dma-5')) for n, ref, p, d in _OPS]
SEED_ROUTE_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]

#: No MechAssemblyOperation seeds: mech-part-route (and later the assembly instructions) write them.
SEED_MECH_ASSEMBLY_OPERATIONS = []


def route_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_route_basis import MechAssemblyOperation
    return [('MechAssemblyOperation', MechAssemblyOperation, SEED_MECH_ASSEMBLY_OPERATIONS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ROUTE_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_ROUTE_SOLUTIONS)]
