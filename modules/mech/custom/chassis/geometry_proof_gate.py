"""Gate a phased visualization's geometry proof without qualifying installation."""

def assess(audit, expected_source_hash, expected_occurrences, source_coverage_complete):
    if audit['source_model_sha256'] != expected_source_hash:
        raise ValueError('audit belongs to another source revision')
    blockers=[]
    if expected_occurrences <= 0 or audit.get("solids", expected_occurrences) <= 0: blockers.append("empty geometry cannot establish assembly proof")
    if not source_coverage_complete: blockers.append('source coverage incomplete')
    if audit['occurrences'] != expected_occurrences: blockers.append('occurrence coverage mismatch')
    if audit.get('input_failures'): blockers.append('input geometry/binding checks unresolved')
    if audit.get('kernel_errors'): blockers.append('CAD intersection checks inconclusive')
    if audit.get('unresolved_interferences'): blockers.append('unresolved final-pose shape intersections')
    if audit.get('geometry_gate') != 'passed-within-scope': blockers.append('native geometry audit has not passed')
    return {'schema':'polari.phased-geometry-gate.v1',
            'visualization_phase':'phased-composition',
            'source_coverage_complete':bool(source_coverage_complete),
            'final_pose_geometry_status':'blocked' if blockers else 'passed-within-declared-scope',
            'blockers':blockers,'may_advance_to_method_definition':not blockers,
            'real_world_assembly_validated':False,'simulation_of_installation':False,
            'physical_step_completion_effects':{},
            'scope':'Nominal final geometry only. No path, tolerance, contact-force or installation validation.'}
