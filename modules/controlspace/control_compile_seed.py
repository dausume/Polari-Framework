"""
@module controlspace.control_compile_seed

cs-3d / cs-4c: the registered graph compiler 'controlspace-loop' (the GraphCompilerDefinition seam, as hwdigital's
logic compiler uses it). Domain rows in, generated artifacts out:

  {'manager', 'design_name'}                    -> the design's fixed-point C (`<design>_ctl.h`), the board's edge
                                                   (`ctl_edge.h`) and a compile report (JSON: every coefficient
                                                   with its rounding error, the stated limits of each filter)
  ... + 'binding_name' (a ControlBinding row)   -> also the DESIGN-DEPENDENT PART of the firmware (control_firmware
                                                   .parts): the loop's config and hw_binding.c for the bound sensor
                                                   and drive; and `board_part`: the board knobs the binding fixes
                                                   (name, device id, pins), the HAL units its C requires, and the
                                                   wire hash its model expects

The board module asks for the second form itself: `pol board gen uno --variant uno-control-loop --knob
control_design=D --knob control_binding=B` (board.custom.gen.compiled_parts) and puts the files beside its template
app. Nothing here writes a project.

The design row must state `frac_bits` (and `report_every` for a firmware part); neither is guessed here.

@consumers polariNoCode.graph_compilers.compile_with (through the seeded GraphCompilerDefinition row)
"""
import json

from controlspace.custom import control_binding as CB
from controlspace.custom import control_device as DV
from controlspace.custom import control_firmware as FW
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS

NAME = 'controlspace-loop'


BOARD = 'arduino-uno-r3'


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def compile_control_design(domain_rows):
    """Compiler-contract entry -> {'definition': None, 'artifacts': [{kind, name, text}], ...}."""
    design = CS.design_specs(domain_rows['manager'], domain_rows['design_name'])
    if design.get('frac_bits') is None:
        raise ValueError("design '%s' does not state frac_bits: the firmware's fixed-point format is not guessed"
                         % design['name'])
    prog = FX.compile_design(design, int(design['frac_bits']))
    ident = FX._ident(prog['name'])
    report = dict(design=prog['name'], revision=design['revision'], period_s=prog['period_s'],
                  frac_bits=prog['frac_bits'], lsb=prog['lsb'], range=prog['range'],
                  coefficients=prog['coefficients'], notes=prog['notes'])
    head = ('/* compiledBy: %s (GraphCompiler seam)\n * sourceRows: ControlDesign %s rev %d + its ControlNode rows */\n'
            % (NAME, prog['name'], design['revision']))
    arts = [{'kind': 'c-header', 'name': '%s_ctl.h' % ident, 'text': head + FX.render_c(prog)},
            {'kind': 'c-header', 'name': 'ctl_edge.h', 'text': head + FX.render_edge_c()}]
    out = {'definition': None, 'frac_bits': prog['frac_bits']}
    bname = domain_rows.get('binding_name')
    if bname:
        if design.get('report_every') is None:
            raise ValueError("design '%s' does not state report_every: how often the board reports is not guessed"
                             % design['name'])
        brow = next((r for r in _rows(domain_rows['manager'], 'ControlBinding') if _g(r, 'name') == bname), None)
        if brow is None:
            raise ValueError("no ControlBinding named '%s'" % bname)
        if _g(brow, 'design_name') != prog['name']:
            raise ValueError("binding '%s' is for design '%s', not '%s'" % (bname, _g(brow, 'design_name'), prog['name']))
        if _g(brow, 'board') != BOARD:
            raise ValueError("binding '%s': board %r; the firmware is generated for %s only" % (bname, _g(brow, 'board'), BOARD))
        try:
            sensor, drive = json.loads(_g(brow, 'sensor_json') or '{}'), json.loads(_g(brow, 'drive_json') or '{}')
        except ValueError:
            raise ValueError("binding '%s': sensor_json / drive_json is not JSON" % bname)
        binding = CB.compile_binding(prog, sensor, drive)
        hal, macros = CB.hal_part(binding)
        knobs = CB.knobs(binding)
        loop, device_id = _g(brow, 'loop_name'), int(_g(brow, 'device_id', 0) or 0)
        if not loop:
            raise ValueError("binding '%s' does not state its loop_name" % bname)
        pr = FW.parts(prog, loop, int(design['report_every']), binding, design_rev=design['revision'], hal_macros=macros)
        arts = [{'kind': 'c-source' if fn.endswith('.c') else 'c-header', 'name': fn, 'text': head + text}
                for fn, text in sorted(pr['files'].items())]
        report.update(loop_name=loop, device_id=device_id, report_every=int(design['report_every']),
                      report_bytes=pr['report_bytes'], report_ms=pr['report_ms'])
        report['binding'] = dict(name=bname, **binding)
        out['board_part'] = {'board': BOARD, 'knobs': dict(knobs, rig_name=loop, device_id=device_id), 'hal_header': hal,
                             'wire_hash_v2': {DV.CLASS: pr['spec']['hash_v2']}}
    arts.append({'kind': 'compile-report', 'name': '%s_ctl_report.json' % ident,
                 'text': json.dumps(report, indent=1, sort_keys=True)})
    out['artifacts'] = arts
    return out


SEED_CONTROLSPACE_COMPILER = {
    'name': NAME,
    'domain': 'controlspace',
    'compiler_ref': 'controlspace.control_compile_seed:compile_control_design',
    'description': 'ControlDesign + ControlNode rows -> the loop\'s fixed-point C step function (integers only) and, '
                   'given a ControlBinding name, the design-dependent part of its ATmega328P firmware (config, sensor '
                   'and drive binding against the HAL) for the board module\'s uno-control-loop variant. Needs '
                   'frac_bits (and report_every) stated on the design.',
    'enabled': True,
}
