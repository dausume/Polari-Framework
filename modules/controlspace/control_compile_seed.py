"""
@module controlspace.control_compile_seed

cs-3d: the registered graph compiler 'controlspace-loop' (the GraphCompilerDefinition seam, as hwdigital's logic
compiler uses it). Domain rows in, generated artifacts out:

  {'manager', 'design_name'}                    -> the design's fixed-point C (`<design>_ctl.h`), the board's edge
                                                   (`ctl_edge.h`) and a compile report (JSON: every coefficient
                                                   with its rounding error, the stated limits of each filter)
  ... + 'loop_name' (and 'device_id')           -> also the whole firmware project for the ATmega328P
                                                   (control_firmware.project): the standing codec header, the app,
                                                   its config. It does not link: no sensor, no drive
  ... + 'binding_name' (a ControlBinding row)   -> the same project WITH its sensor and drive (hw_binding.c): a
                                                   project that builds; `pol board gen uno --compiler
                                                   controlspace-loop` writes it where `pol board build uno` finds it

The design row must state `frac_bits` (and `report_every` for a firmware project); neither is guessed here.

@consumers polariNoCode.graph_compilers.compile_with (through the seeded GraphCompilerDefinition row)
"""
import json

from controlspace.custom import control_binding as CB
from controlspace.custom import control_device as DV
from controlspace.custom import control_firmware as FW
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST

NAME = 'controlspace-loop'


BOARD = 'arduino-uno-r3'


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


def proto_gen_hash():
    from grpcbridge.custom import proto_gen
    return proto_gen.contract_hash(ST.field_snapshot())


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
    loop, device_id, binding = domain_rows.get('loop_name'), int(domain_rows.get('device_id', 0) or 0), None
    bname = domain_rows.get('binding_name')
    if bname:
        # cs-4b: a ControlBinding row names the design's loop on a board and its sensor and drive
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
        loop, device_id = _g(brow, 'loop_name'), int(_g(brow, 'device_id', 0) or 0)
        if not loop:
            raise ValueError("binding '%s' does not state its loop_name" % bname)
    if loop:
        if design.get('report_every') is None:
            raise ValueError("design '%s' does not state report_every: how often the board reports is not guessed"
                             % design['name'])
        pr = FW.project(prog, loop, int(design['report_every']), design_rev=design['revision'], device_id=device_id,
                        binding=binding)
        arts = [{'kind': 'c-source' if fn.endswith('.c') else 'c-header', 'name': fn,
                 'text': text if fn == 'controlloopstate_packets.h' else head + text}
                for fn, text in sorted(pr['files'].items())]
        report.update(loop_name=loop, report_every=int(design['report_every']), report_bytes=pr['report_bytes'],
                      report_ms=pr['report_ms'], cflags=pr['cflags'])
        if binding is None:
            report['needs'] = 'ctl_hw_read and ctl_hw_write: the binding to a sensor and a drive (a ControlBinding row)'
        else:
            report['binding'] = dict(name=bname, **binding)
        out['firmware'] = True
        # what a board build record says of the classes this firmware speaks (board.custom.gen.gen_compiled)
        spec = pr['spec']
        out['firmware_board'] = BOARD
        out['firmware_classes'] = [{'class': DV.CLASS, 'header': 'controlloopstate_packets.h', 'msg_type': DV.MSG_TYPE,
                                    'contract_version': 1, 'contract_hash': proto_gen_hash(), 'hash_v2': spec['hash_v2'],
                                    'index_width': spec['index_width'], 'instance_count': spec['instance_count'],
                                    'tag_order': [f['name'] for f in spec['fields']] if 'fields' in spec else [],
                                    'source': 'controlspace.custom.control_state (code-held field list)', 'target': 'avr',
                                    'wire': 2, 'bridge': ''}]
        out['linkable'] = binding is not None
    arts.append({'kind': 'compile-report', 'name': '%s_ctl_report.json' % ident,
                 'text': json.dumps(report, indent=1, sort_keys=True)})
    out['artifacts'] = arts
    return out


SEED_CONTROLSPACE_COMPILER = {
    'name': NAME,
    'domain': 'controlspace',
    'compiler_ref': 'controlspace.control_compile_seed:compile_control_design',
    'description': 'ControlDesign + ControlNode rows -> the loop\'s fixed-point C step function (integers only) and, '
                   'given a loop name, the whole ATmega328P firmware project around the standing ControlLoopState '
                   'codec; given a ControlBinding name, that project with its sensor and drive (it builds). Needs '
                   'frac_bits (and report_every) stated on the design.',
    'enabled': True,
}
