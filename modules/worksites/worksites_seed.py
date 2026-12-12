"""
@module worksites.worksites_seed

Seed rows of worksites (arc wks): three worksites, their conditions (every one NOT stated: Dustin 2026-12-12, "we should
be able to just manually set those normal temps per worksite"), machines, certifications and policies; the analyses
with one-node solutions; the Worksites page.

  worksite:nova-labs                 the makerspace the shopprofiles module already describes (venue 'nova-labs'): its
                                     fleet, its three sign-offs (cited there) and one certification-required policy per
                                     machine class. No material policy is recorded: none was read from the site.
  worksite:home-workshop-dustin      Dustin's own shop: the SV08 and Voron 0.2 kits, in parts (Dustin 2026-11-28).
  worksite:example-library-makerspace  a TEMPLATE (basis example): FDM printing in PLA only - Dustin 2026-12-12, "how
                                     libraries and makerspaces often only allow people to 3d print using PLA".
"""
import json

from polariNoCode import graph_builder as gb

from worksites.objects.worksite._shared import CONDITIONS, PROV

_NOTE = 'arc wks (Dustin 2026-12-12: worksite / workshop objects with machines and policies)'


def _j(x):
    return json.dumps(x, sort_keys=True)


def _site(key, display, kind, venue='', description='', source=''):
    return dict(name='worksite:' + key, display_name=display, kind=kind, venue_ref=venue, description=description,
                source=source, is_prior=True, provenance_id=PROV, notes=_NOTE)


def _conds(key):
    return [dict(name='worksite:%s|%s' % (key, q), worksite_ref='worksite:' + key, quantity=q, value=0.0, unit=u,
                 stated=False, signed=signed, stated_by='', is_prior=True, provenance_id=PROV, notes=meaning)
            for q, u, signed, meaning in CONDITIONS]


def _machine(key, ref, mclass, readiness='unconfirmed', source='', count=1):
    return dict(name='worksite:%s|%s' % (key, ref), worksite_ref='worksite:' + key, machine_ref=ref,
                machine_class=mclass, count=count, readiness=readiness, source=source, is_prior=True,
                provenance_id=PROV, notes=_NOTE)


def _policy(key, slug, kind, applies=None, materials=(), cert='', requirement='', basis='cited', source=''):
    return dict(name='worksite:%s|%s' % (key, slug), worksite_ref='worksite:' + key, kind=kind,
                applies_to_json=_j(applies or {}), materials_json=_j(list(materials)), certification_ref=cert,
                requirement=requirement, basis=basis, source=source, is_prior=True, provenance_id=PROV, notes=_NOTE)


SEED_WORKSITES = [
    _site('home-workshop-dustin', "Dustin's workshop", 'home-workshop',
          description='Own machines; conditions to be set by hand.', source='Dustin 2026-11-28 (machines)'),
    _site('example-library-makerspace', 'Example: library makerspace (template)', 'example',
          description='A template of a common pattern, not a real site.',
          source='Dustin 2026-12-12: libraries and makerspaces often only allow PLA for 3D printing'),
]
SEED_CONDITIONS = _conds('home-workshop-dustin') + _conds('example-library-makerspace')
SEED_MACHINES = [
    _machine('home-workshop-dustin', 'sovol-sv08-fdm', 'normal-fdm', 'in-parts',
             'Dustin 2026-11-28: "the sv08 is an unassembled kit" (shopprofiles)'),
    _machine('home-workshop-dustin', 'voron-0.2-fdm', 'normal-fdm', 'in-parts', 'Dustin 2026-11-28 (shopprofiles)'),
    _machine('example-library-makerspace', 'example:fdm-printer', 'normal-fdm', 'operational', 'template'),
]
SEED_CERTIFICATIONS = []
SEED_POLICIES = [
    _policy('example-library-makerspace', 'fdm-pla-only', 'material-allowlist',
            {'machine_classes': ['normal-fdm', 'multi-filament-fdm']}, ['pla'], basis='example',
            source='Dustin 2026-12-12: "libraries and mkaerspaces often only allow people to 3d print using PLA"'),
]

# Nova Labs: built from the shopprofiles fleet when that module is present (its sign-offs and sources are cited there;
# named here, never re-typed)
try:
    from shopprofiles import shopprofiles_seed as _SP
except ImportError:                                        # shopprofiles not installed: no Nova Labs worksite
    _SP = None
if _SP is not None:
    _CLASS_OF = {so: c for c, so in _SP.SIGNOFF_CLASSES.items()}
    _SRC = {_SP.SO_FDM: _SP.SRC_SO_FDM, _SP.SO_XL: _SP.SRC_SO_XL, _SP.SO_SLA: _SP.SRC_SO_SLA}
    _TITLE = {_SP.SO_FDM: '3D_S01: 3d Printer FDM Sign-off',
              _SP.SO_XL: '3D_S02: Advanced FDM 102 Prusa XL Printer Tool Safety Sign-off',
              _SP.SO_SLA: '3D_S: SLA-LCD High Resolution 3d Printer Sign Off'}
    _PRE = {_SP.SO_XL: [_SP.SO_FDM]}
    SEED_WORKSITES.append(_site('nova-labs', 'Nova Labs makerspace', 'makerspace', _SP.VENUE, _SP.VENUE_NOTE,
                                'shopprofiles (dma-6), sources read 2026-11-28'))
    SEED_CONDITIONS += _conds('nova-labs')
    SEED_MACHINES += [_machine('nova-labs', cap, _CLASS_OF.get(so, ''), source=src)
                      for cap, so, _pre, src in _SP.FLEET]
    SEED_CERTIFICATIONS += [dict(name=so, worksite_ref='worksite:nova-labs', title=_TITLE[so],
                                 covers_classes_json=_j([_CLASS_OF[so]]), prerequisites_json=_j(_PRE.get(so, [])),
                                 issuer='Nova Labs', source=_SRC[so], is_prior=True, provenance_id=PROV, notes=_NOTE)
                            for so in (_SP.SO_FDM, _SP.SO_XL, _SP.SO_SLA)]
    SEED_POLICIES += [_policy('nova-labs', 'signoff-' + c, 'certification-required', {'machine_classes': [c]},
                              cert=so, source=_SRC[so]) for c, so in sorted(_SP.SIGNOFF_CLASSES.items())]

_A = (
    ('worksite-check', 'check',
     {'worksite': 'Worksite name', 'profile': 'AccessProfile name', 'machine': 'machine (capability) name',
      'material': 'core material key', 'process': 'process (blank = the machine\'s)', 'work': 'kind of work'},
     'Can this person do this work, on this machine, with this material, at this worksite: every rule that applies '
     '(machine there and ready, certifications with prerequisites, material allow / block lists, tool access, the '
     'machine\'s own materials) and the verdict: blocked, unknown, allowed with conditions, allowed.'),
    ('worksite-summary', 'summary', {'worksite': 'Worksite name'},
     'A worksite\'s machines, conditions (stated or not), certifications and policies, and what is not stated.'),
    ('worksite-part-feasibility', 'part_feasibility',
     {'variant': 'MechPartVariant name', 'profile': 'AccessProfile name', 'material': 'core material key',
      'process': 'process filter', 'wall_nozzle_multiple': 'min wall in nozzle widths (blank = 2)',
      'orientation_mode': 'combined | envelope-only'},
     'mech-part-feasibility-for-profile with each venue\'s own policies applied: a site material rule excludes the '
     'machine, a site certification the profile lacks becomes a sign-off step, and a rule that cannot be judged '
     'leaves the route undetermined.'),
    ('worksite-set-condition', 'set_condition', {'condition': 'WorksiteCondition name', 'value': 'number, or blank to '
                                                 'clear', 'stated_by': 'who'},
     'Set one worksite condition by hand (ambient min / max, humidity, noise limit, mains).'),
)
SEED_WKS_ANALYSES = [dict(name=n, domain='worksites', callable_ref='worksites.custom.worksite_check:' + fn,
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc wks') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('worksite-', 'worksite-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': ''}


SEED_WKS_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from worksites.worksites_basis import (Worksite, WorksiteCertification, WorksiteCondition, WorksiteMachine,
                                           WorksitePolicy)
    from worksites.worksites_page import SEED_WORKSITES_PAGE_DISPLAYS
    return [('Worksite', Worksite, SEED_WORKSITES), ('WorksiteCondition', WorksiteCondition, SEED_CONDITIONS),
            ('WorksiteMachine', WorksiteMachine, SEED_MACHINES),
            ('WorksiteCertification', WorksiteCertification, SEED_CERTIFICATIONS),
            ('WorksitePolicy', WorksitePolicy, SEED_POLICIES),
            ('AnalysisDefinition', AnalysisDefinition, SEED_WKS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_WKS_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_WORKSITES_PAGE_DISPLAYS)]


WORKSITES_SEED_PAIRS = _pairs()
