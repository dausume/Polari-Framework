"""
@module resources.custom.tool_lookup

One lookup for "where is this program on the device this process runs on" (iwd-7b, ISLE_WIDE_DEPLOY_PLAN section 9).
Code that starts a program (Blender, FreeCAD ...) asks here and carries no path of its own.

  program_for(tool, manager=None, explicit=None, probes=None)   -> {path, found_by, version, row} or None
  beside(program, name)                                         -> a program in the same folder as another, or None
  not_here(tool)                                                -> the plain sentence for a device without the tool

Where it looks, first hit wins:
  stated  the path the caller was given (a stated path that is no program gives None: it is never replaced)
  row     the NodeInstalledTool row of this device (needs a manager, and the instance told which device it is on)
  knob    POLARI_<TOOL> in the environment
  path    the program names the manifests give for the tool (probe, then probe_also), on the PATH

A row counts only when its program is there in this process's own view. A backend in a container does not see the
device's programs, so there the row does not match and the lookup says "not here"; reaching the device's install
from a container is the host worker's job (iwd-7c), not this lookup's.
"""
import os
import shutil

from resources.custom.installed_tools import installed_tool, knob_name, tools_wanted

_PROBES = {}


def is_program(path):
    return bool(path) and os.path.isfile(path) and os.access(path, os.X_OK)


def probes_of(tool):
    """The program names the manifests give for a tool (read once per process); the tool's own name when no
    manifest names it."""
    if not _PROBES:
        try:
            for entry in tools_wanted(None).get('tools') or []:
                _PROBES[entry['tool']] = list(entry.get('probes') or [entry['probe']])
        except Exception:                                    # noqa: BLE001 - no manifests readable: fall back to the name
            pass
        _PROBES.setdefault('', [])
    return _PROBES.get(tool) or [tool]


def _hit(path, found_by, version='', row=''):
    return {'path': os.path.abspath(path), 'found_by': found_by, 'version': version, 'row': row}


def program_for(tool, manager=None, explicit=None, probes=None, node='', env=None, which=shutil.which):
    """The program of a tool on this device, or None (module doc for the order)."""
    env = os.environ if env is None else env
    if explicit:
        stated = os.path.expanduser(str(explicit))
        return _hit(stated, 'stated') if is_program(stated) else None
    if manager is not None:
        row = installed_tool(manager, tool, node=node)
        if row and is_program(row['program_path']):
            return _hit(row['program_path'], 'row', row.get('version') or '', row.get('name') or '')
    named = os.path.expanduser(str(env.get(knob_name(tool)) or '').strip())
    if is_program(named):
        return _hit(named, 'knob')
    for probe in (probes if probes is not None else probes_of(tool)):
        on_path = which(probe)
        if on_path:
            return _hit(on_path, 'path')
    return None


def beside(program, name):
    """A program called `name` in the same folder as `program` (links followed first), or None. FreeCAD's own
    Python interpreter sits beside its freecadcmd in an unpacked AppImage and in the CAD worker image."""
    if not program:
        return None
    other = os.path.join(os.path.dirname(os.path.realpath(program)), name)
    return other if is_program(other) else None


def not_here(tool, probes=None):
    """The sentence for a device without the tool: what was looked for and how a person states where it is."""
    names = ' or '.join(probes if probes is not None else probes_of(tool))
    return ('%s is not installed here (no NodeInstalledTool row for this device, %s is not set, and no program '
            'named %s is on the PATH). State where it is with `pol resources tools --record <node> --path %s=<program>` or the '
            'knob %s.' % (tool, knob_name(tool), names, tool, knob_name(tool)))
