"""
@module moduleService.door_reads

Backend-first door conversions (cea-3..5, 2026-12-10): a module door's handlers become analysis functions ("reads") run
as seeded solutions. Two things differ between a door request and a solution run, and this module covers both:

  absent_none(namespace)  a solution passes EVERY declared param, an omitted one as None, where a query string simply
                          lacks the key; a read must see None as absent, or `request.params.get('design', default)`
                          answers None instead of the door's default (found by the frontend regression: clock-view with
                          no design). Each *_read module wraps its public reads with it.
  undeclared(rows)        a solution passes only the params its row declares, so a query key a read takes but its row
                          does not declare is silently lost (found: clock-sim's ?alternating=, m1-sequence's ?steps=).
                          Scans each read's source; the modules' *_read_selftest run it.

@consumers motors.custom.motors_read, magnetics.custom.magnetics_read, aquaponics.custom.*_read (absent_none);
           motors / magnetics / aquaponics *_read_selftest (undeclared)
"""
import functools
import inspect


def absent_none(namespace):
    """Wrap every public function DEFINED in `namespace` (a module's globals()) so None-valued keyword params are
    dropped before the call - the read then sees an omitted solution input exactly as the door saw a missing query
    key. Wrapped functions keep their name, signature and source (functools.wraps), and carry `__absent_none__`."""
    mod = namespace.get('__name__')
    for name, fn in list(namespace.items()):
        if name.startswith('_') or not inspect.isfunction(fn) or fn.__module__ != mod or getattr(fn, '__absent_none__', False):
            continue

        def wrap(f):
            @functools.wraps(f)
            def read(*args, **params):
                return f(*args, **{k: v for k, v in params.items() if v is not None})
            read.__absent_none__ = True
            return read
        namespace[name] = wrap(fn)


def query_keys(fn, _seen=None):
    """The query keys a lifted read takes from request.params (direct .get / get_param / [..], through local helpers
    like `num(k, d)` that wrap request.params.get(k, ..), and through module helpers handed `request`). Returns
    (keys, unresolved) - unresolved names a key read the scan could not pin to a constant."""
    import ast, importlib, inspect, textwrap
    _seen = _seen if _seen is not None else set()
    if fn in _seen:
        return set(), set()
    _seen.add(fn)
    fn = inspect.unwrap(fn)
    tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
    mod = importlib.import_module(fn.__module__)
    keys, unresolved = set(), set()

    bases = {'request.params', 'req.params', 'params'}
    for n in ast.walk(tree):                           # aliases: q = request.params / params = request.params or {}
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            v = n.value.values[0] if isinstance(n.value, ast.BoolOp) else n.value
            if ast.unparse(v) in ('request.params', 'req.params'):
                bases.add(n.targets[0].id)

    def reads(node):
        """(attr call on request.params / params) -> first arg node, else None"""
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.args:
            base = ast.unparse(node.func.value)
            if (node.func.attr == 'get' and base in bases) or node.func.attr == 'get_param':
                return node.args[0]
        return None
    wrappers = {}                                      # local def name -> index of the arg that is the key
    for d in ast.walk(tree):
        if isinstance(d, ast.FunctionDef) and d is not tree.body[0]:
            names = [a.arg for a in d.args.args]
            for n in ast.walk(d):
                a = reads(n)
                if isinstance(a, ast.Name) and a.id in names:
                    wrappers[d.name] = names.index(a.id)
    for n in ast.walk(tree):
        a = reads(n)
        if a is not None:
            if isinstance(a, ast.Constant):
                keys.add(a.value)
            elif not (isinstance(a, ast.Name) and any(a.id in [x.arg for x in d.args.args]
                                                         for d in ast.walk(tree) if isinstance(d, ast.FunctionDef) and d.name in wrappers)):
                unresolved.add(ast.unparse(a))
        if isinstance(n, ast.Subscript) and ast.unparse(n.value) in bases and isinstance(n.slice, ast.Constant):
            keys.add(n.slice.value)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in wrappers and len(n.args) > wrappers[n.func.id]:
                k = n.args[wrappers[n.func.id]]
                (keys.add(k.value) if isinstance(k, ast.Constant) else unresolved.add(ast.unparse(n)))
            elif any(ast.unparse(x) in ('request', 'req') for x in n.args):
                h = getattr(mod, n.func.id, None)
                if inspect.isfunction(h) and h.__module__ == mod.__name__:
                    k2, u2 = query_keys(h, _seen)
                    keys |= k2; unresolved |= u2
    return keys, unresolved


def undeclared(analysis_rows):
    """{analysis name: [query keys its callable reads but its params_json does not declare, or unresolved reads,
    or 'not absent_none-wrapped']}"""
    import importlib
    import json
    out = {}
    for a in analysis_rows:
        mod, fn = a['callable_ref'].split(':')
        f = getattr(importlib.import_module(mod), fn)
        keys, unresolved = query_keys(f)
        miss = sorted(keys - set(json.loads(a['params_json']))) + sorted('? ' + u for u in unresolved)
        if not getattr(f, '__absent_none__', False):
            miss.append('not absent_none-wrapped (an omitted input would arrive as None)')
        if miss:
            out[a['name']] = miss
    return out


# ---- read-only declarations (Dustin 2026-12-10: pure reads run without the single-writer lease) ----

#: text that marks a persistence call; a call passing manager= to a class / unresolved name counts as constructing a row
WRITE_MARKS = ('saveInstanceInDB', 'deleteInstanceInDB', 'addNewInstance', 'seed_upsert', 'upsert_seed', '_persist(',
               'save_copy', 'executeSolution', '.save(', 'insert_row', 'commit()')
def _reach(fn, seen, depth=0):
    import ast, importlib, inspect, sys, textwrap, types
    key = (getattr(fn, '__module__', ''), getattr(fn, '__qualname__', repr(fn)))
    if key in seen: return seen[key]
    seen[key] = []
    try:
        src = textwrap.dedent(inspect.getsource(inspect.unwrap(fn)))
    except (OSError, TypeError):
        return []
    hits = [m for m in WRITE_MARKS if m in src]
    out = [(key, h) for h in hits]
    if depth < 6:
        mod = sys.modules.get(fn.__module__)
        g = dict(vars(mod)) if mod else {}
        tree = ast.parse(src)
        # local imports inside the function
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module:
                try:
                    m = importlib.import_module(n.module)
                    for a in n.names: g[a.asname or a.name] = getattr(m, a.name, None)
                except Exception: pass
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                f = n.func
                tgt = None
                if isinstance(f, ast.Name): tgt = g.get(f.id)
                elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                    base = g.get(f.value.id)
                    if isinstance(base, types.ModuleType): tgt = getattr(base, f.attr, None)
                if any(k.arg == 'manager' for k in n.keywords) and not inspect.isfunction(tgt) \
                        and not inspect.ismethod(tgt) and not isinstance(f, ast.Attribute):
                    out.append((key, 'constructs a row: ' + ast.unparse(f)))
                if inspect.isfunction(tgt) and (tgt.__module__ or '').split('.')[0] in ('motors', 'magnetics', 'aquaponics', 'materialsScience', 'mech', 'polariNoCode', 'moduleService', 'scoring'):
                    out += _reach(tgt, seen, depth + 1)
    seen[key] = out
    return out


def reachable_writes(fn):
    """Static, transitive (framework code, depth 6): the persistence calls `fn` can reach, as 'module.fn: mark'.
    A check on a read-only DECLARATION, not the source of one - it cannot see every dynamic path, so a module
    names its writers explicitly (mark_read_only's `writes`) and this must agree."""
    return sorted({'%s.%s: %s' % (k[0], k[1], h) for k, h in _reach(fn, {})})


def mark_read_only(namespace, writes=()):
    """Declare every public read in `namespace` (a *_read module's globals()) read_only, except the named `writes`
    (which keep the single-writer lease). Run after absent_none."""
    from polariNoCode.analysis_calls import read_only
    mod = namespace.get('__name__')
    unknown = set(writes) - set(namespace)
    if unknown:
        raise ValueError('mark_read_only: no such read(s) %s in %s' % (sorted(unknown), mod))
    for name, fn in list(namespace.items()):
        if name.startswith('_') or name in writes or not inspect.isfunction(fn) or fn.__module__ != mod:
            continue
        read_only(fn)


def read_only_problems(analysis_rows):
    """{analysis name: problem} - a read declared read_only that can reach a write, or a write not declared
    (neither read_only nor reaching a write is fine: it simply keeps the lease)."""
    import importlib
    from polariNoCode.analysis_calls import is_read_only
    out = {}
    for a in analysis_rows:
        mod, fn = a['callable_ref'].split(':')
        f = getattr(importlib.import_module(mod), fn)
        if is_read_only(f):
            w = reachable_writes(f)
            if w:
                out[a['name']] = 'declared read_only but reaches a write: %s' % w[:3]
    return out
