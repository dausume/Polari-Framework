"""
@module gears.custom.pygears_bridge

pygears (GPL-3.0-or-later, from the FreeCAD Gears workbench; pinned copy under custom/upstream, see its SOURCE.json) as
an INDEPENDENT second implementation beside our own gear math:

  centre_distance           a profile-shifted external pair: operating centre distance and pressure angle
  internal_centre_distance  the same for a ring and the gear inside it
  tooth_thickness           arc thickness of an involute tooth against radius, from pygears' own tooth outline

Our gear math (mathshapes.custom.gear_geometry) draws and rates; pygears answers the same questions by other code, so
the two can be held against one another, and it supplies what ours does not yet compute (the centre distance of a
shifted pair). The package is imported by path, never installed. Where numpy, scipy or sympy is missing every function
returns (None, why): unknown, not a guess.

Shift sign here is OURS (gears.custom.tooth_profile): positive moves the profile outward from the gear's own centre,
for external and internal gears alike.

@consumers mech_gearbox.custom.gearbox, gears.gears_selftest
"""
import importlib.util
import math
import os
import sys

UPSTREAM = 'freecad-gears-4164073'
_PKG = '_polari_pygears'
_state = {}


def load():
    """(the pygears package, None) or (None, why)"""
    if 'pkg' not in _state:
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'upstream', UPSTREAM, 'pygears')
        try:
            spec = importlib.util.spec_from_file_location(_PKG, os.path.join(root, '__init__.py'),
                                                          submodule_search_locations=[root])
            pkg = importlib.util.module_from_spec(spec)
            sys.modules[_PKG] = pkg
            spec.loader.exec_module(pkg)
            for sub in ('computation', 'involute_tooth'):
                importlib.import_module(_PKG + '.' + sub)
            _state.update(pkg=pkg, why=None)
        except Exception as e:                           # noqa: BLE001 - a missing library is an answer, not a crash
            sys.modules.pop(_PKG, None)
            _state.update(pkg=None, why='pygears not usable here: %s: %s' % (type(e).__name__, e))
    return _state['pkg'], _state['why']


def version():
    pkg, why = load()
    return getattr(pkg, '__version__', None) if pkg else None


def centre_distance(module_mm, z1, z2, x1=0.0, x2=0.0, pressure_angle_deg=20.0):
    """((centre distance mm, operating pressure angle deg), None) or (None, why)"""
    pkg, why = load()
    if pkg is None:
        return None, why
    d, a = sys.modules[_PKG + '.computation'].compute_shifted_gears(module_mm, math.radians(pressure_angle_deg), z1, z2,
                                                                    x1, x2)
    return (float(d), math.degrees(float(a))), None


def internal_centre_distance(module_mm, z_ring, z_inner, x_ring=0.0, x_inner=0.0, pressure_angle_deg=20.0):
    """((centre distance mm, operating pressure angle deg), None) or (None, why)"""
    pkg, why = load()
    if pkg is None:
        return None, why
    d, a = sys.modules[_PKG + '.computation'].compute_shifted_internal_gears(
        module_mm, math.radians(pressure_angle_deg), z_ring, z_inner, x_ring, x_inner)
    return (float(d), math.degrees(float(a))), None


def tooth_thickness(teeth, module_mm, shift=0.0, pressure_angle_deg=20.0, n=40):
    """([[radius mm, arc thickness mm], ...] along the involute flank of an external gear, None) or (None, why)"""
    pkg, why = load()
    if pkg is None:
        return None, why
    t = sys.modules[_PKG + '.involute_tooth'].InvoluteTooth(m=module_mm, num_teeth=teeth, shift=shift,
                                                            pressure_angle=math.radians(pressure_angle_deg),
                                                            clearance=0.25, backlash=0.0)
    out = []
    for x, y in t.involute_points(num=n):
        r = math.hypot(x, y)
        out.append([r, 2.0 * r * abs(math.atan2(y, x))])
    return sorted(out), None
