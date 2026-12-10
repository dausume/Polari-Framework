"""
@module polariNoCode.analysis_calls

cal-4 — AnalysisDefinition rows + the AnalysisCall node: the bridge
that lets a no-code solution USE a registered backend analysis (a
shopping list, a prep schedule, a price compare) as one step, so
event logic stays authorable as data while the arithmetic stays
where it already lives. Same convention as GraphCompilerDefinition
(compiler_ref) and the accountability matrix's runners: the callable
is named on a row ('module:function'), the row is the knob (enabled
= False refuses plainly), and every call stamps provenance into the
result.

An analysis callable is `fn(manager, **params) -> dict`.

@consumers SolutionExecutionEngine (AnalysisCall handler), nutrition
  calendar seeds (purchase / bulk / coordination analyses)
"""

import importlib

from objectTreeDecorators import treeObject, treeObjectInit


class AnalysisDefinition(treeObject):
    @treeObjectInit
    def __init__(self, name: str = '', domain: str = '', callable_ref: str = '',
                 description: str = '', params_json: str = '{}',
                 enabled: bool = True, is_prior: bool = True,
                 provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.domain = domain
        # 'module:function' — fn(manager, **params) -> dict
        self.callable_ref = callable_ref
        self.description = description
        # documented parameter names + defaults (for the editor).
        self.params_json = params_json
        self.enabled = enabled
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


def resolve_callable(ref):
    """'module:function' → the function, or a plain ValueError."""
    if not ref or ':' not in str(ref):
        raise ValueError(f"analysis callable '{ref}' is not 'module:function'")
    module_name, func_name = str(ref).split(':', 1)
    module = importlib.import_module(module_name)
    fn = getattr(module, func_name, None)
    if fn is None:
        raise ValueError(f"analysis callable '{ref}': {module_name} has no {func_name}")
    return fn


def read_only(fn):
    """Declare an analysis callable READ-ONLY (Dustin 2026-12-10): it reads the object tree and writes nothing - no
    row created, changed or saved. The declaration lives in CODE, on the function, so no row edit can unlock it.
    A top-level solution that only calls read-only analyses runs WITHOUT the single-writer lease
    (`read_only_solution`) - the same as the GET doors these reads replace, which never took it; everything else
    keeps directive 4's one-mutator policy."""
    fn.polari_read_only = True
    return fn


def is_read_only(fn):
    return bool(getattr(fn, 'polari_read_only', False))


#: the only node kinds a lease-free read may contain - no state writes (StateChangeCommit), no events, no nesting
READ_ONLY_NODE_KINDS = ('DirectInvocation', 'AnalysisCall', 'ReturnValue')


def read_only_solution(manager, solution_data):
    """True when this solution graph is a pure read: only READ_ONLY_NODE_KINDS nodes, and every AnalysisCall resolves
    (exactly as call_analysis will resolve it) to a callable declared `read_only`. Anything unresolvable, disabled
    or unknown answers False - the run then takes the lease as before."""
    if manager is None or not isinstance(solution_data, dict):
        return False
    states = solution_data.get('stateInstances') or []
    if not states:
        return False
    try:
        for st in states:
            kind = st.get('stateClass')
            if kind not in READ_ONLY_NODE_KINDS:
                return False
            if kind == 'AnalysisCall':
                analysis = (st.get('boundObjectFieldValues') or {}).get('analysis')
                if not is_read_only(analysis_callable(manager, analysis)[0]):
                    return False
    except Exception:                                   # noqa: BLE001 - doubt means the lease
        return False
    return True


def analysis_callable(manager, analysis):
    """(fn, ref, row) for an AnalysisDefinition NAME (a row) or a bare 'module:function' ref."""
    ref = str(analysis or '')
    row = None
    for inst in ((getattr(manager, 'objectTables', {}) or {})
                 .get('AnalysisDefinition', {}) or {}).values():
        if str(getattr(inst, 'name', '')) == ref:
            row = inst
            break
    if row is not None:
        if not getattr(row, 'enabled', True):
            raise ValueError(f"analysis '{ref}' is disabled on its row")
        ref = getattr(row, 'callable_ref', '')
    elif ':' not in ref:
        raise ValueError(f"analysis '{analysis}' is neither an AnalysisDefinition "
                         f"row nor a 'module:function' ref")
    return resolve_callable(ref), ref, row


def call_analysis(manager, analysis, params=None):
    """Run an analysis by AnalysisDefinition NAME (a row) or by a bare
    'module:function' ref. Returns the analysis dict with provenance
    stamped under `_analysis`."""
    fn, ref, row = analysis_callable(manager, analysis)
    result = fn(manager, **(params or {}))
    if isinstance(result, dict):
        result = dict(result)
        result['_analysis'] = {'name': getattr(row, 'name', '') if row else '',
                               'callable': ref, 'params': dict(params or {})}
    return result
