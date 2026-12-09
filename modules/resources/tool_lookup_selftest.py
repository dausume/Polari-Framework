"""
Selftest for resources.custom.tool_lookup (iwd-7b).

Run from polari-framework/:
  PYTHONPATH=.:modules python3 -m resources.tool_lookup_selftest

Stdlib only: made-up programs in a temporary folder, a SimpleNamespace manager with plain-dict rows. The real
manifests are read once (which names FreeCAD goes by); no real program is looked for or started.
"""
import os
import tempfile
import types
from unittest.mock import patch

from resources.custom import installed_tools as it
from resources.custom import tool_lookup as tl

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{"PASS" if cond else "FAIL"}: {label}' + (f' — {extra}' if extra and not cond else ''))


def _program(folder, name):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    with open(path, 'w') as fh:
        fh.write('#!/bin/sh\n')
    os.chmod(path, 0o755)
    return path


def _mgr(node, **tools):
    rows = {'%s@%s' % (t, node): dict(name='%s@%s' % (t, node), tool=t, node_name=node, state='found',
                                      program_path=p, version='v-' + t, found_by='stated', last_seen_at='t')
            for t, p in tools.items()}
    return types.SimpleNamespace(objectTables={'NodeInstalledTool': rows})


def main():
    with tempfile.TemporaryDirectory() as tmp:
        on_path = _program(os.path.join(tmp, 'bin'), 'made-up-tool')
        by_knob = _program(os.path.join(tmp, 'knob'), 'tool-3')
        by_row = _program(os.path.join(tmp, 'row'), 'tool-4')
        stated = _program(os.path.join(tmp, 'stated'), 'tool-5')
        plain = os.path.join(tmp, 'notes.txt')
        open(plain, 'w').close()
        which = lambda n: on_path if n == 'made-up-tool' else None                       # noqa: E731
        env_none, env_knob = {}, {'POLARI_MADE_UP': by_knob}
        mgr = _mgr('this-device', **{'made-up': by_row})
        ask = lambda **kw: tl.program_for('made-up', probes=['nope', 'made-up-tool'], which=which, **kw)  # noqa: E731

        with patch.object(it, 'this_node', lambda: 'this-device'):
            hit = ask(manager=mgr, env=env_knob)
            check('the row of this device wins over the knob and the PATH', hit and hit['path'] == by_row and hit['found_by'] == 'row', hit)
            check('a row hit carries the recorded version and the row name', hit and hit['version'] == 'v-made-up' and hit['row'] == 'made-up@this-device', hit)
            hit = ask(manager=mgr, env=env_knob, explicit=stated)
            check('a stated path wins over everything', hit and hit['path'] == stated and hit['found_by'] == 'stated', hit)
            check('a stated path that is no program gives None, it is never replaced', ask(manager=mgr, env=env_knob, explicit=plain) is None)
            check('a stated path that does not exist gives None', ask(manager=mgr, env=env_knob, explicit=os.path.join(tmp, 'gone')) is None)
            gone = _mgr('this-device', **{'made-up': os.path.join(tmp, 'row', 'removed')})
            hit = ask(manager=gone, env=env_knob)
            check('a row whose program is not there in this process is passed over (a backend in a container)', hit and hit['found_by'] == 'knob', hit)
            other = _mgr('another-device', **{'made-up': by_row})
            hit = ask(manager=other, env=env_none)
            check("another device's row is never used here", hit and hit['found_by'] == 'path', hit)
            hit = ask(manager=other, env=env_none, node='another-device')
            check('a named node reads that node\'s row', hit and hit['found_by'] == 'row', hit)
        with patch.object(it, 'this_node', lambda: ''):
            hit = ask(manager=mgr, env=env_none)
            check('an instance not told its device uses no row (never a guess)', hit and hit['found_by'] == 'path', hit)

        hit = ask(env=env_knob)
        check('no manager: the knob POLARI_<TOOL> comes next', hit and hit['path'] == by_knob and hit['found_by'] == 'knob', hit)
        hit = ask(env={'POLARI_MADE_UP': plain})
        check('a knob that names no program is passed over', hit and hit['found_by'] == 'path', hit)
        hit = ask(env=env_none)
        check('then the PATH, under each name in order', hit and hit['path'] == on_path and hit['found_by'] == 'path', hit)
        check('nothing anywhere gives None', tl.program_for('made-up', probes=['nope'], env=env_none, which=which) is None)
        check('the result is an absolute path', os.path.isabs(ask(env=env_none)['path']))

        real = _program(os.path.join(tmp, 'app', 'usr', 'bin'), 'freecadcmd')
        py = _program(os.path.join(tmp, 'app', 'usr', 'bin'), 'python')
        link = os.path.join(tmp, 'bin', 'freecadcmd')
        os.symlink(real, link)
        check('beside: a program in the same folder', tl.beside(real, 'python') == py)
        check('beside: links are followed first', tl.beside(link, 'python') == py)
        check('beside: nothing there gives None', tl.beside(on_path, 'python') is None)
        check('beside: no program gives None', tl.beside(None, 'python') is None)

    names = tl.probes_of('freecad')
    check('the manifests name FreeCAD freecadcmd first, then the snap\'s freecad.cmd', names == ['freecadcmd', 'freecad.cmd'], names)
    check('a tool no manifest names is looked for under its own name', tl.probes_of('no-such-tool-anywhere') == ['no-such-tool-anywhere'])
    wanted = {t['tool']: t for t in it.tools_wanted(None)['tools']}
    check('tools_wanted carries every name of a tool for the CLI', wanted['freecad']['probes'] == ['freecadcmd', 'freecad.cmd']
          and wanted['freecad']['probe'] == 'freecadcmd' and wanted['blender']['probes'] == ['blender'], wanted.get('freecad'))
    two = it.tools_wanted(None, manifests={
        'a': {'requires': {'engines': [{'name': 'x', 'kind': 'system', 'probe': 'x1', 'probe_also': ['x2', 7, '']}]}},
        'b': {'requires': {'engines': [{'name': 'x', 'kind': 'system', 'probe': 'x1', 'probe_also': ['x3', 'x2']}]}}})
    check('probe_also lists of two modules are joined, bad entries dropped', two['tools'][0]['probes'] == ['x1', 'x2', 'x3']
          and not two['conflicts'], two)
    words = tl.not_here('freecad')
    check('not_here says it plainly and how to state it', 'freecad is not installed here' in words and 'POLARI_FREECAD' in words
          and 'no program named freecadcmd or freecad.cmd is on the PATH' in words and 'pol resources tools --record' in words, words)

    failures = _results.count(False)
    print(f'\n{len(_results) - failures}/{len(_results)} checks passed')
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__':
    main()
