"""
@module controlspace.control_compile_seed

cs-3d: the registered graph compiler 'controlspace-loop' (the GraphCompilerDefinition seam, as hwdigital's logic
compiler uses it). Domain rows in, generated artifacts out:

  {'manager', 'design_name'}                    -> the design's fixed-point C (`<design>_ctl.h`), the board's edge
                                                   (`ctl_edge.h`) and a compile report (JSON: every coefficient
                                                   with its rounding error, the stated limits of each filter)
  ... + 'loop_name' (and 'device_id')           -> also the whole firmware project for the ATmega328P
                                                   (control_firmware.project): the standing codec header, the app,
                                                   its config

The design row must state `frac_bits` (and `report_every` for a firmware project); neither is guessed here.

@consumers polariNoCode.graph_compilers.compile_with (through the seeded GraphCompilerDefinition row)
"""
import json

from controlspace.custom import control_firmware as FW
from controlspace.custom import control_fixed as FX
from controlspace.custom import control_sim as CS

NAME = 'controlspace-loop'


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
    loop = domain_rows.get('loop_name')
    if loop:
        if design.get('report_every') is None:
            raise ValueError("design '%s' does not state report_every: how often the board reports is not guessed"
                             % design['name'])
        pr = FW.project(prog, loop, int(design['report_every']), design_rev=design['revision'],
                        device_id=int(domain_rows.get('device_id', 0) or 0))
        arts = [{'kind': 'c-source' if fn.endswith('.c') else 'c-header', 'name': fn,
                 'text': text if fn == 'controlloopstate_packets.h' else head + text}
                for fn, text in sorted(pr['files'].items())]
        report.update(loop_name=loop, report_every=int(design['report_every']), report_bytes=pr['report_bytes'],
                      report_ms=pr['report_ms'], cflags=pr['cflags'],
                      needs='ctl_hw_read and ctl_hw_write: the binding to a sensor and a drive (not generated)')
        out['firmware'] = True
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
                   'codec. Needs frac_bits (and report_every) stated on the design.',
    'enabled': True,
}
