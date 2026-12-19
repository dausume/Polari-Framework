"""
@module tolerancing.custom.estimate_basis

The statement every ESTIMATE must carry: what it was based on.

Dustin, 2026-12-18: "for estimates based on something we should have a statement of what it was based on". So an
answer whose verdict or evidence is 'estimate' carries `based_on`, a dict with the same six keys everywhere:

    document       what was read (designation and title), or 'no document' for a plain guess
    where          the table / clause / row inside it that gave the number
    source         the row that records it: a TolSource name, a TolProcessCapability name, or ''
    assumptions    what was assumed to use it (a list; [] only if truly none)
    why_estimate   why this is not a limit (a list, never empty)
    replace_with   what evidence would replace the estimate
    statement      the above as one sentence, for a report

`complete()` is the check the self-tests run on every estimate.
"""
KEYS = ('document', 'where', 'source', 'assumptions', 'why_estimate', 'replace_with', 'statement')


def based_on(document, where, source, assumptions, why_estimate, replace_with):
    assumptions, why_estimate = list(assumptions or []), list(why_estimate or [])
    statement = 'Based on %s, %s.' % (document, where)
    if assumptions:
        statement += ' Assumed: %s.' % '; '.join(assumptions)
    statement += ' An estimate because: %s. Replace with: %s.' % ('; '.join(why_estimate), replace_with)
    return dict(document=document, where=where, source=source or '', assumptions=assumptions,
                why_estimate=why_estimate, replace_with=replace_with, statement=statement)


def complete(b):
    """-> list of what is missing from a based_on statement ([] = complete)"""
    if not isinstance(b, dict):
        return ['no based_on statement']
    miss = [k for k in KEYS if k not in b]
    miss += [k + ' is empty' for k in ('document', 'where', 'why_estimate', 'replace_with', 'statement') if not b.get(k)]
    return miss
