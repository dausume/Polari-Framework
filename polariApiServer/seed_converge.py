"""
@module polariApiServer.seed_converge

Which fields of a stored row follow the code at boot.

  differs(stored, seed)            is the stored value another one than the seed's? '1' and 1 are: the text is what a number becomes in a TEXT column, and comparing str with str never saw it
  fields(class_name, seed, row)    the seed's `_converge`, or for a seed that states none what is code all the same:
      AnalysisDefinition           callable_ref and params_json: where the function lives and what it takes. A database that kept the old ones never got a new parameter and could point to a
                                   function that had moved. `enabled`, description and notes stay as the instance has them.
      SolutionDefinition           definition and contract_json, but ONLY while the stored solution is still the plain wrapper a seed generates (start, one analysis call that hands every input on
                                   under its own name, return). One that a person changed in the editor is left alone.

A seed that states `_converge` keeps its word, also an empty one.
"""
import json


def differs(stored, seed):
    if str(stored) != str(seed):
        return True
    return isinstance(stored, str) and isinstance(seed, (int, float)) and not isinstance(seed, bool)


def wrapped_analysis(definition):
    """the analysis a generated wrapper calls; None when the solution is anything else"""
    try:
        graph = json.loads(definition) if isinstance(definition, str) else definition
        states = graph['stateInstances']
        if [s['stateClass'] for s in states] != ['DirectInvocation', 'AnalysisCall', 'ReturnValue']:
            return None
        start, call, back = (s.get('boundObjectFieldValues') or {} for s in states)
        plain = all(v == {'sourceType': 'from_source_object', 'sourceObjectPath': p} for p, v in (call.get('params') or {}).items())
        if start or not plain or set(call) != {'analysis', 'params', 'resultVariable'} or back != {'returnValueSource': 'variable', 'variableName': call['resultVariable']}:
            return None
        return call['analysis']
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def fields(class_name, seed, row):
    if '_converge' in seed:
        return tuple(seed['_converge'] or ())
    if class_name == 'AnalysisDefinition':
        return ('callable_ref', 'params_json')
    if class_name == 'SolutionDefinition':
        ours = wrapped_analysis(seed.get('definition'))
        if ours is not None and wrapped_analysis(getattr(row, 'definition', None)) == ours:
            return ('definition', 'contract_json')
    return ()
