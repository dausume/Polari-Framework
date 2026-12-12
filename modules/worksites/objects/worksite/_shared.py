"""@module worksites.objects.worksite._shared - the words the worksites rows share (arc wks)."""
import json

PROV = 'wks-1'
PROV3 = 'wks-3'
KINDS = ('home-workshop', 'garage', 'makerspace', 'library', 'school-lab', 'commercial-shop', 'field', 'example')
#: conditions a worksite states (one editable number each); (quantity, unit, signed, meaning)
CONDITIONS = (
    ('ambient-min-C', 'C', True, 'coldest the work area gets while work or storage happens there'),
    ('ambient-max-C', 'C', True, 'hottest the work area gets'),
    ('humidity-max-pct', '%RH', False, 'highest relative humidity'),
    ('noise-limit-dBA', 'dB(A)', False, 'noise the site (or its neighbours) allows at the boundary'),
    ('mains-V', 'V', False, 'mains supply voltage'),
    ('mains-Hz', 'Hz', False, 'mains frequency'),
    ('circuit-limit-A', 'A', False, 'largest circuit available to one machine'),
)
#: machine classes certifications and policies name (the Nova Labs three are the makerspace's class requirements,
#: Dustin 2026-11-28; the rest are common shop classes, extended as sites state them)
MACHINE_CLASSES = ('normal-fdm', 'multi-filament-fdm', 'uv-resin', 'laser-cutter', 'cnc-router', 'cnc-mill', 'lathe',
                   'wood-shop', 'metal-shop', 'welding', 'hot-press', 'electronics-bench', 'hand-tools')
POLICY_KINDS = ('certification-required', 'membership-required', 'material-allowlist', 'material-blocklist', 'material-any',
                'supervision-required', 'ppe-required')
#: cited = a public site document; stated = the site's person said so (who, when); example = a template pattern
BASES = ('cited', 'stated', 'example')
#: a WorksiteCheck verdict, worst first
VERDICTS = ('blocked', 'unknown', 'allowed-with-conditions', 'allowed')


def loads(text, default):
    if isinstance(text, (list, dict)):
        return text
    try:
        return json.loads(text) if text else default
    except (TypeError, ValueError):
        return default


#: who owns a worksite or a machine (wks-3, Dustin 2026-12-12: "whether a workspace or tool is personal or privately
#: owned"): personal = one person's own; household = shared by a household; private-membership = a club / makerspace
#: run for members; private-commercial = a business renting time; community / public = open to the public (a library)
OWNERSHIP = ('personal', 'household', 'private-membership', 'private-commercial', 'community', 'public')
#: ownerships open to the public: no standing needed to be there
OPEN = ('community', 'public')
ROLES = ('owner', 'household', 'staff', 'member', 'guest')
PERIODS = ('day', 'week', 'month', 'year', 'one-time')
#: weeks per period (mean Gregorian month = 365.2425 / 12 days)
WEEKS_PER = {'day': 1 / 7.0, 'week': 1.0, 'month': 365.2425 / 12 / 7, 'year': 365.2425 / 7}
DAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
