"""@module maker_projects.objects.project._shared - words the maker_projects rows share (arc prj)."""
import json

PROV = 'prj-1'
TARGET_KINDS = ('part-variant', 'routing', 'assembly', 'free')
STATUSES = ('idea', 'assessing', 'viable', 'in-progress', 'done', 'dropped')
MEMBER_ROLES = ('lead', 'member', 'invited')
NEED_KINDS = ('tool', 'material', 'hours')
#: Dustin 2026-12-12, his order: (1) recruit someone with tool access, (2) buy a kit to put together an open source
#: tool, (3) buy a pre-assembled open source tool, (4) buy a commercial open source equivalent (can be flashed with open
#: source firmware - preferred), (5) a fully commercial non-flashable tool that has the open source as a subset.
#: Before those: a member already has it, or a member can earn the sign-off.
ROUTES = ('member-access', 'get-certified', 'recruit', 'kit-open', 'assembled-open', 'commercial-open-flashable',
          'commercial-closed-superset')
ACQUISITION_ROUTES = ROUTES[3:]
COMMERCIAL_ROUTES = ROUTES[5:]
#: an option row whose name the code no longer seeds (seeding is add-only): kept, never offered
RETIRED = 'retired'
MEETS = ('yes', 'unclear', 'no')  #: commercial checklist (D-prj-6)
#: a project's verdict, best first
VERDICTS = ('viable-now', 'viable-after-steps', 'unknown', 'not-viable')


def loads(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default
