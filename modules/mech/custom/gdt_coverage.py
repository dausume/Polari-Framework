"""
@module mech.custom.gdt_coverage

How much of an assembly's parts list rests on tolerances from an open source, for the builders that return
`instances_by_variant`. The count itself is tolerancing's (tolerancing.custom.tol_coverage, arc gdt-18); mech only asks.
tolerancing is an optional module: without it the answer is unknown, stated, never a number.

The score orders approaches (for example the same frame with another screw family). It does not pass or fail one:
strength, fastening and long-term checks decide that.
"""


def coverage_of(manager, instances_by_variant):
    """-> dict(verdict 'scored', share, estimate_share, weighted, lowest[], not_scored[]) or verdict 'unknown' + why"""
    try:
        from tolerancing.custom.tol_coverage import tol_parts_coverage
    except ImportError:
        return dict(verdict='unknown', why='the tolerancing module is not installed here: coverage is not computed')
    if not instances_by_variant:
        return dict(verdict='unknown', why='no parts to count')
    r = tol_parts_coverage(manager, dict(instances_by_variant))
    if not r.get('ok'):
        return dict(verdict='unknown', why=r.get('why', ''), not_scored=r.get('not_scored', []))
    low = sorted((p for p in r['parts'] if p.get('share') is not None and p['share'] < 1), key=lambda p: p['share'])
    return dict(verdict='scored', share=r['share'], estimate_share=r['estimate_share'], weighted=r['weighted'],
                lowest=[dict(variant=p['variant'], count=p['count'], share=p['share'], missing=p['missing'],
                             fully_covered_alternatives=[a['variant'] for a in p.get('fully_covered_alternatives', [])])
                        for p in low[:5]],
                not_scored=r['not_scored'], rule=r['rule'])
