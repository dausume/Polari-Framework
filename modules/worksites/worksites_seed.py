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

from worksites.objects.worksite._shared import CONDITIONS, PROV, PROV3

_NOTE = 'arc wks (Dustin 2026-12-12: worksite / workshop objects with machines and policies)'


def _j(x):
    return json.dumps(x, sort_keys=True)


def _site(key, display, kind, venue='', description='', source='', ownership='', owner='', open_hours=''):
    return dict(name='worksite:' + key, display_name=display, kind=kind, venue_ref=venue, description=description,
                source=source, ownership=ownership, owner_ref=owner, open_hours_json=open_hours, is_prior=True,
                provenance_id=PROV, notes=_NOTE,
                _converge=('ownership', 'owner_ref', 'open_hours_json', 'kind', 'description', 'source'))


def _conds(key):
    return [dict(name='worksite:%s|%s' % (key, q), worksite_ref='worksite:' + key, quantity=q, value=0.0, unit=u,
                 stated=False, signed=signed, stated_by='', is_prior=True, provenance_id=PROV, notes=meaning)
            for q, u, signed, meaning in CONDITIONS]


def _machine(key, ref, mclass, readiness='unconfirmed', source='', count=1, ownership='', owner=''):
    return dict(name='worksite:%s|%s' % (key, ref), worksite_ref='worksite:' + key, machine_ref=ref,
                machine_class=mclass, count=count, readiness=readiness, source=source, ownership=ownership,
                owner_ref=owner, shared_with_json='[]', is_prior=True, provenance_id=PROV, notes=_NOTE,
                _converge=('ownership', 'owner_ref'))


def _policy(key, slug, kind, applies=None, materials=(), cert='', requirement='', basis='cited', source='', roles=()):
    return dict(name='worksite:%s|%s' % (key, slug), worksite_ref='worksite:' + key, kind=kind,
                applies_to_json=_j(applies or {}), materials_json=_j(list(materials)), certification_ref=cert,
                requirement=requirement, basis=basis, source=source, roles_json=_j(list(roles)), is_prior=True,
                provenance_id=PROV, notes=_NOTE)


def _tier(key, slug, title, source, fee=None, period='month', access='', roles=('member',), cap=None, currency='USD'):
    """fee None = not stated (never 0); access '' = not stated"""
    return dict(name='worksite:%s|tier:%s' % (key, slug), worksite_ref='worksite:' + key, title=title,
                fee=float(fee or 0.0), fee_stated=fee is not None, currency=currency, period=period,
                access_hours_json=access, hours_cap=float(cap or 0.0), hours_cap_stated=cap is not None,
                roles_json=_j(list(roles)), source=source, is_prior=True, provenance_id=PROV3, notes=_NOTE)


def _member(profile, key, role='member', tier='', source=''):
    return dict(name='%s@worksite:%s' % (profile, key), profile_ref=profile, worksite_ref='worksite:' + key, role=role,
                tier_ref=('worksite:%s|tier:%s' % (key, tier)) if tier else '', since='', source=source, is_prior=True,
                provenance_id=PROV3, notes=_NOTE)


SEED_WORKSITES = [
    _site('home-workshop-dustin', "Dustin's workshop", 'home-workshop',
          description='Own machines; conditions to be set by hand. Open hours are the owner\'s own availability.',
          source='Dustin 2026-11-28 (machines)', ownership='personal', owner='dustin'),
    _site('example-library-makerspace', 'Example: library makerspace (template)', 'example',
          description='A template of a common pattern, not a real site: public, free with a library card, open '
                      'Tue-Sat 10:00-18:00 (example hours), 2 h per day on the printers (example cap).',
          source='Dustin 2026-12-12: libraries and makerspaces often only allow PLA for 3D printing',
          ownership='public', open_hours=_j({d: [['10:00', '18:00']] for d in ('tue', 'wed', 'thu', 'fri', 'sat')})),
]
SEED_CONDITIONS = _conds('home-workshop-dustin') + _conds('example-library-makerspace')
SEED_MACHINES = [
    _machine('home-workshop-dustin', 'sovol-sv08-fdm', 'normal-fdm', 'in-parts',
             'Dustin 2026-11-28: "the sv08 is an unassembled kit" (shopprofiles)', ownership='personal', owner='dustin'),
    _machine('home-workshop-dustin', 'voron-0.2-fdm', 'normal-fdm', 'in-parts', 'Dustin 2026-11-28 (shopprofiles)',
             ownership='personal', owner='dustin'),
    _machine('example-library-makerspace', 'example:fdm-printer', 'normal-fdm', 'operational', 'template',
             ownership='public'),
]
SEED_CERTIFICATIONS = []
SEED_TIERS = [
    _tier('example-library-makerspace', 'library-card', 'Library card (template)', 'example: free with a card', fee=0.0,
          period='month', access=_j({d: [['10:00', '18:00']] for d in ('tue', 'wed', 'thu', 'fri', 'sat')}),
          roles=('member',), cap=None),
]
SEED_MEMBERSHIPS = [_member('dustin', 'home-workshop-dustin', role='owner', source='his own workshop')]
#: availability is set by hand on the page: nobody's is stated by a seed (Dustin 2026-12-12: "define individual people
#: and their availability")
SEED_AVAILABILITY = [dict(name='availability:' + p, profile_ref=p, windows_json='', hours_per_week_max=0.0,
                          stated=False, source='', is_prior=True, provenance_id=PROV3, notes=_NOTE)
                     for p in ('dustin', 'makerspace-member', 'starter-voron-0.2')]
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
    _NL_HOME = 'https://www.nova-labs.org/ (read 2026-12-12): "Get 24/7 access with Key Membership"'
    _NL_WA = ('https://novalabs.wildapricot.org/ (read 2026-12-12): "Move up to Key or Business IC Membership for 24/7 '
              'access"; "Non-members MAY take sign off classes, though only members can come back to use the tools."')
    SEED_WORKSITES.append(_site('nova-labs', 'Nova Labs makerspace', 'makerspace', _SP.VENUE, _SP.VENUE_NOTE,
                                'shopprofiles (dma-6), sources read 2026-11-28; membership 2026-12-12',
                                ownership='private-membership', owner='Nova Labs'))
    # fees are not stated: the pricing page (a Notion page linked from novalabs.wildapricot.org) renders only in a
    # browser and was not read. Non-Key levels' hours are not stated either.
    SEED_TIERS += [_tier('nova-labs', 'key', 'Key Membership', _NL_HOME, access='24/7'),
                   _tier('nova-labs', 'business-ic', 'Business IC Membership', _NL_WA, access='24/7')]
    SEED_MEMBERSHIPS.append(_member('dustin', 'nova-labs', role='member', source='shopprofiles: "Nova Labs member '
                                                                                  'holding only FDM 101" (tier not stated)'))
    SEED_MEMBERSHIPS.append(_member('makerspace-member', 'nova-labs', role='member',
                                    source='shopprofiles template: "a new Nova Labs member who holds no sign-off yet"'))
    SEED_CONDITIONS += _conds('nova-labs')
    SEED_MACHINES += [_machine('nova-labs', cap, _CLASS_OF.get(so, ''), source=src)
                      for cap, so, _pre, src in _SP.FLEET]
    SEED_CERTIFICATIONS += [dict(name=so, worksite_ref='worksite:nova-labs', title=_TITLE[so],
                                 covers_classes_json=_j([_CLASS_OF[so]]), prerequisites_json=_j(_PRE.get(so, [])),
                                 issuer='Nova Labs', source=_SRC[so], is_prior=True, provenance_id=PROV, notes=_NOTE)
                            for so in (_SP.SO_FDM, _SP.SO_XL, _SP.SO_SLA)]
    SEED_POLICIES.append(_policy('nova-labs', 'members-use-tools', 'membership-required', {}, roles=('member', 'staff'),
                                 requirement='only members can come back to use the tools', source=_NL_WA))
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
    ('worksite-access', 'access', {'profile': 'AccessProfile name', 'worksite': 'Worksite name'},
     'A person\'s standing at a worksite (owner, member on a tier, staff, guest, none), the hours a week they can work '
     'there (their availability x the tier\'s access hours x the site\'s open hours, capped) and what access costs.'),
    ('worksite-work-plan', 'work_plan',
     {'profile': 'AccessProfile name', 'worksite': 'Worksite name', 'hours_needed': 'working hours the job takes',
      'machine': 'machine (capability) name', 'material': 'core material key', 'process': 'process', 'work': 'kind of work'},
     'Can this person do this job at this worksite, how many weeks it takes at their usable hours, and what access '
     'costs over that time.'),
    ('worksite-routing-check', 'routing_check',
     {'profile': 'AccessProfile name', 'worksite': 'Worksite name', 'routing': 'RoutingDefinition name',
      'material': 'core material key'},
     'Each operation of a making or assembly routing: can this person do it with the tools at this worksite.'),
    ('worksite-set-availability', 'set_availability',
     {'profile': 'AccessProfile name', 'windows_json': '"24/7" or {"sat": [["09:00", "17:00"]]} (blank = keep)',
      'hours_per_week_max': 'most hours a week (blank = keep, 0 = no cap)', 'stated_by': 'who'},
     'Set a person\'s availability by hand: the weekly windows they can work and their weekly maximum.'),
    ('worksite-set-condition', 'set_condition', {'condition': 'WorksiteCondition name', 'value': 'number, or blank to '
                                                 'clear', 'stated_by': 'who'},
     'Set one worksite condition by hand (ambient min / max, humidity, noise limit, mains).'),
)
_TIME = ('access', 'work_plan', 'routing_check', 'set_availability')
SEED_WKS_ANALYSES = [dict(name=n, domain='worksites', callable_ref='worksites.custom.worksite_%s:%s' % (
                              'time' if fn in _TIME else 'check', fn),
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
    from worksites.worksites_basis import (PersonAvailability, Worksite, WorksiteCertification, WorksiteCondition,
                                           WorksiteMachine, WorksiteMembership, WorksiteMembershipTier,
                                           WorksitePolicy)
    from worksites.worksites_page import SEED_WORKSITES_PAGE_DISPLAYS
    return [('Worksite', Worksite, SEED_WORKSITES), ('WorksiteCondition', WorksiteCondition, SEED_CONDITIONS),
            ('WorksiteMachine', WorksiteMachine, SEED_MACHINES),
            ('WorksiteCertification', WorksiteCertification, SEED_CERTIFICATIONS),
            ('WorksitePolicy', WorksitePolicy, SEED_POLICIES),
            ('WorksiteMembershipTier', WorksiteMembershipTier, SEED_TIERS),
            ('WorksiteMembership', WorksiteMembership, SEED_MEMBERSHIPS),
            ('PersonAvailability', PersonAvailability, SEED_AVAILABILITY),
            ('AnalysisDefinition', AnalysisDefinition, SEED_WKS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_WKS_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_WORKSITES_PAGE_DISPLAYS)]


WORKSITES_SEED_PAIRS = _pairs()
