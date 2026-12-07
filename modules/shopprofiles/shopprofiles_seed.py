"""
@module shopprofiles.shopprofiles_seed

dma-6 (DATA_MODEL_ALIGNMENT_PLAN §1a, VORON_DIGITAL_TWIN_PLAN §2, D-dma-3, EMBEDDED_PLAN_SET_REVIEW_R1 R-9 / R-10):
sample access profiles and the Nova Labs makerspace fleet. Every row is one of mech's classes, REFERENCED BY NAME
('mech.mech_capability_basis:ManufacturingCapability', ...): this module imports nothing from mech or voron, and the
Voron / SV08 capability rows its profiles use are seeded by voron (named here, never copied).

PROFILES
  dustin              owns a Sovol SV08 kit and a Voron 0.2 kit, both readiness `in-parts` ("in parts, no assembly
                      yet": Dustin 2026-11-28, "the sv08 is an unassembled kit"), so neither is usable `now`; no
                      other tools. Nova Labs member holding only FDM 101 (3D_S01).
  starter-voron-0.2   the default when a user has nothing else: one built (`operational`) Voron 0.2. A template.
  makerspace-member   a template: a new Nova Labs member who holds no sign-off yet; the fleet as shared-access.

NOVA LABS (venue `nova-labs`, 3850 Jermantown Road, Fairfax, VA per its 2026-06-08 class listing). Sign-offs (exact
names below are this module's ids for them; titles as Nova Labs lists them):
  FDM 101   '3D_S01: 3d Printer FDM Sign-off' (novalabs.wildapricot.org/event-6697722, 8 Jun 2026): "Tools Covered:
            Prusa Mini, Prusa MK3s, and Prusa Core One 3D printers. It does NOT cover the SLA machines nor does it
            cover the Prusa XL/Bambu Machines." The MK4S is NOT named in that listing; it is a normal
            single-filament FDM machine, so it falls under the normal-FDM class requirement (Dustin 2026-11-28:
            "Normal FDM, multi-filament FDM, and UV 3D printing are different class requirements to use").
  XL        '3D_S02: Advanced FDM 102 Prusa XL Printer Tool Safety Sign-off' (event-6228627, 28 Jul 2025):
            "All attendees MUST have successfully completed FDM 101"; sign-off at the instructor's discretion.
  SLA-LCD   '3D_S: SLA-LCD High Resolution 3d Printer Sign Off' (title of meetup.com/NOVA-Makers/events/278238290,
            as shown in search results 2026-11-28; the page itself was not opened; listing dated 2021).
Not seeded: the Bambu Lab machine (model unknown) and the Folgertech FT-6 (status unknown), per
VORON_DIGITAL_TWIN_PLAN §2. The Phrozen Sonic 4K is a capability with NO limits: no maker page for it was found.

SOURCES: every limit carries the URL and the date it was read (2026-11-28) and a quote, or is uncited (basis
`knob`, no source, is_prior True: it grades provisional). Material lists are seeded only where the maker's page
lists them, and only names that have a core material row (pla, petg, abs, asa); no tolerance is stated by any
source read, so none is seeded. Prusa's pages now show the current revisions (MINI+, CORE One+, XL+); Nova Labs'
machines may be the earlier ones -- the volumes are taken as the same and that is noted on each row.
"""
import importlib

READ = '2026-11-28'
PROV = 'dma-6'
VENUE = 'nova-labs'
VENUE_NOTE = 'Nova Labs makerspace, 3850 Jermantown Road, Fairfax, VA (class listing 2026-06-08)'

SO_FDM = 'nova-labs/3D_S01 FDM 101'
SO_XL = 'nova-labs/3D_S02 FDM 102 Prusa XL'
SO_SLA = 'nova-labs/3D_S SLA-LCD High Resolution'
SRC_SO_FDM = 'https://novalabs.wildapricot.org/event-6697722'
SRC_SO_XL = 'https://novalabs.wildapricot.org/event-6228627'
SRC_SO_SLA = 'https://www.meetup.com/NOVA-Makers/events/278238290'

#: The three class requirements at the makerspace (Dustin 2026-11-28): which class a machine needs follows from
#: what kind of machine it is, not from a per-machine list. Each class is one sign-off here.
SIGNOFF_CLASSES = {
    'normal-fdm': SO_FDM,            # single-filament FDM: Prusa MINI, MK3S, MK4S, CORE One
    'multi-filament-fdm': SO_XL,     # multi-filament / multi-toolhead FDM: Prusa XL (and the Bambu machine, unseeded)
    'uv-resin': SO_SLA,              # UV resin printing: Phrozen, Anycubic
}

SRC_MINI = 'https://www.prusa3d.com/product/original-prusa-mini-3/'
SRC_MK4S = 'https://www.prusa3d.com/product/original-prusa-mk4s-3d-printer-5/'
SRC_CORE = 'https://www.prusa3d.com/product/prusa-core-one/'
SRC_XL = 'https://www.prusa3d.com/product/original-prusa-xl-5-toolhead-3d-printer/'
SRC_MEGA = 'https://phrozen3d.com/pages/sonic-mega-8k-s'
SRC_M7 = 'https://store.anycubic.com/products/photon-mono-m7-max'


class _ByName:
    """A seed-pair 'class' for a row class another module owns, named 'pkg.mod:Class' and resolved when called."""

    def __init__(self, ref):
        self.ref = ref
        self.__name__ = ref.rpartition(':')[2]

    def resolve(self):
        mod, _, name = self.ref.partition(':')
        return getattr(importlib.import_module(mod), name)

    def __call__(self, *args, **kwargs):
        return self.resolve()(*args, **kwargs)

    def __repr__(self):
        return '<by name %s>' % self.ref


def _cite(url, quote):
    return '%s (read %s): %s' % (url, READ, quote)


def _cap(name, label, process, notes):
    return dict(name=name, label=label, operation_kind='shape', process=process, tool_ref='', is_prior=True,
                provenance_id=PROV, notes=notes)


def _lim(cap, group, key, value=0.0, unit='mm', source='', text='', notes=''):
    """A non-empty source -> basis cited, is_prior False; empty -> basis knob, is_prior True (provisional)."""
    return dict(name='%s:%s:%s%s' % (cap, group, key, ('=' + text) if text else ''), capability_ref=cap, group=group,
                key=key, kind='text' if text else 'value', value=float(value), text_value=text, unit='' if text else unit,
                basis='cited' if source else 'knob', source=source, is_prior=not source, provenance_id=PROV, notes=notes)


def _env(cap, xyz, source, note=''):
    return [_lim(cap, 'dimension', 'build_%s' % a, v, source=source, notes=note) for a, v in zip('xyz', xyz)]


def _mats(cap, names, source):
    return [_lim(cap, 'material', 'material', text=m, source=source) for m in names]


# ---- Nova Labs fleet: capabilities + limits ---------------------------------------------------------------------

MINI, MK3S, MK4S, CORE, XL = ('novalabs-prusa-mini-fdm', 'novalabs-prusa-mk3s-fdm', 'novalabs-prusa-mk4s-fdm',
                              'novalabs-prusa-core-one-fdm', 'novalabs-prusa-xl-fdm')
MEGA, M7, SONIC4K = 'novalabs-phrozen-mega-8k-s-resin', 'novalabs-anycubic-m7-max-resin', 'novalabs-phrozen-sonic-4k-resin'

SEED_SHOP_CAPABILITIES = [
    _cap(MINI, 'Prusa MINI at Nova Labs', 'fdm-print', 'Maker page is the MINI+; Nova Labs lists "Prusa Mini".'),
    _cap(MK3S, 'Prusa MK3S at Nova Labs', 'fdm-print', 'Prusa no longer has an MK3S product page (the old URL serves '
         'the MK4S); its volume is cited from the comparison table on the MINI+ page (MK3S+).'),
    _cap(MK4S, 'Prusa MK4S at Nova Labs', 'fdm-print', 'Not named in the 2026-06-08 FDM 101 listing (see module doc).'),
    _cap(CORE, 'Prusa CORE One at Nova Labs', 'fdm-print', 'Maker page now shows the CORE One+ (Gen 2).'),
    _cap(XL, 'Prusa XL (5-tool) at Nova Labs', 'fdm-print', 'Maker page now shows the XL+ Five-Head.'),
    _cap(MEGA, 'Phrozen Sonic Mega 8K S at Nova Labs', 'resin-lcd-print', 'Resin LCD. No core material rows for resins '
         'yet, so resin parts stay ungraded for structure (VORON_DIGITAL_TWIN_PLAN §2).'),
    _cap(M7, 'Anycubic Photon Mono M7 Max at Nova Labs', 'resin-lcd-print', 'Resin LCD.'),
    _cap(SONIC4K, 'Phrozen Sonic 4K at Nova Labs', 'resin-lcd-print', 'Resin LCD. NO limits seeded: no maker page for '
         'the Sonic 4K was found (search 2026-11-28 returned only the Mini 4K, Mighty 4K and XL 4K).'),
]

SEED_SHOP_LIMITS = (
    _env(MINI, (180, 180, 180), _cite(SRC_MINI, '"Build volume 180 x 180 x 180 mm | 7 x 7 x 7 in"'))
    + [_lim(MINI, 'scale', 'nozzle_diameter', 0.4, source=_cite(SRC_MINI, '"Nozzle 0.4 mm default"'))]
    + _mats(MINI, ('pla', 'petg', 'asa', 'abs'),
            _cite(SRC_MINI, '"Supported materials Wide range of thermoplastics, including PLA, PETG, ASA, ABS, ..."'))
    + _env(MK3S, (250, 210, 210), _cite(SRC_MINI, 'comparison table "Original Prusa i3 MK3S+ ... Build volume ... '
                                                   '250 x 210 x 210 mm"'), note='MK3S+ column of the MINI+ page')
    + [_lim(MK3S, 'scale', 'nozzle_diameter', 0.4, notes='UNCITED: no Prusa page read states the MK3S nozzle; 0.4 mm '
            'is entered as a knob (the default of the other Prusa machines read), to verify on the machine')]
    + _env(MK4S, (250, 210, 220), _cite(SRC_MK4S, '"Build Volume 250 x 210 x 220 mm | 9.84 x 8.3 x 8.6 in"'))
    + [_lim(MK4S, 'scale', 'nozzle_diameter', 0.4,
            source=_cite(SRC_MK4S, '"Nozzle High-flow Prusa Nozzle brass CHT - 0.4 mm"'))]
    + _mats(MK4S, ('pla', 'petg'), _cite(SRC_MK4S, '"Supported materials PLA, PETG, Flex, PVA, PC, PP, CPE, PVB and when '
                                                   'using the Original Prusa Enclosure with filtration add-on ABS, ASA, '
                                                   'HIPS, PA" (abs / asa need the enclosure: not seeded)'))
    + _env(CORE, (250, 220, 270), _cite(SRC_CORE, '"250 × 220 × 270 mm | 9.8 × 8.6 × 10.6 in"'))
    + [_lim(CORE, 'scale', 'nozzle_diameter', 0.4, source=_cite(SRC_CORE, '"High-flow Prusa Nozzle brass CHT - 0.4 mm"'))]
    + _mats(CORE, ('pla', 'petg', 'abs', 'asa'),
            _cite(SRC_CORE, '"Supported materials PLA, PETG, Flex, PVA, PC, PP, CPE, PVB (Advanced: ABS, ASA, HIPS, PA)"'))
    + _env(XL, (360, 360, 360), _cite(SRC_XL, '"Build volume 360 × 360 × 360 mm (46.7 l)"'))
    + [_lim(XL, 'scale', 'nozzle_diameter', 0.4, notes='UNCITED: the XL page states no default nozzle (it names 0.25, '
            '0.6 and 0.8 as swaps); 0.4 mm is entered as a knob, to verify on the Nova Labs machine')]
    + _mats(XL, ('pla', 'petg', 'asa', 'abs'),
            _cite(SRC_XL, '"Supported materials PLA, PETG, ASA, ABS, PC, PA (nylon), TPU, PVA, HIPS, PP, CPE, PVB, '
                          'carbon-fiber composites"'))
    + _env(MEGA, (330, 185, 300), _cite(SRC_MEGA, '"Printing Volume" "W 330 × D 185 × H 300 mm"'))
    + _env(M7, (298, 164, 300), _cite(SRC_M7, '"Printing Volume 298*164*300mm³ (14.7L)"'))
)


def _access(profile, cap, kind, state='', signoff='', prereq=(), venue='', notes=''):
    import json
    return dict(name='%s:%s' % (profile, cap), profile_ref=profile, capability_ref=cap, access_kind=kind, state=state,
                venue_ref=venue, signoff_required=signoff, prerequisite_signoffs_json=json.dumps(list(prereq)),
                is_prior=True, provenance_id=PROV, notes=notes)


#: (capability, sign-off, prerequisites, source of the sign-off) for the Nova Labs fleet.
FLEET = [(MINI, SO_FDM, (), SRC_SO_FDM), (MK3S, SO_FDM, (), SRC_SO_FDM),
         (MK4S, SO_FDM, (), 'Dustin 2026-11-28: normal FDM is one class requirement; the MK4S is not named in ' + SRC_SO_FDM),
         (CORE, SO_FDM, (), SRC_SO_FDM), (XL, SO_XL, (SO_FDM,), SRC_SO_XL),
         (MEGA, SO_SLA, (), SRC_SO_SLA), (M7, SO_SLA, (), SRC_SO_SLA), (SONIC4K, SO_SLA, (), SRC_SO_SLA)]


def _fleet(profile):
    return [_access(profile, cap, 'shared-access', signoff=so, prereq=pre, venue=VENUE,
                    notes='%s; sign-off source: %s' % (VENUE_NOTE, src)) for cap, so, pre, src in FLEET]


SEED_SHOP_PROFILES = [
    dict(name='dustin', label='Dustin', owner_sub='', held_signoffs_json='["%s"]' % SO_FDM,
         route_policy='makerspace-first', is_prior=True, provenance_id=PROV,
         description='Owns a Sovol SV08 kit and a Voron 0.2 kit, both in parts with no assembly yet, no other tools; Nova '
                     'Labs member with the FDM 101 sign-off only (D-dma-3, 2026-11-28).',
         notes='owner_sub empty: a sample profile (R-9); set it to his Keycloak sub to tie it to his login'),
    dict(name='starter-voron-0.2', label='Starter: one Voron 0.2', owner_sub='', held_signoffs_json='[]',
         route_policy='makerspace-first', is_prior=True, provenance_id=PROV,
         description='The default when a user has nothing else (DATA_MODEL_ALIGNMENT_PLAN §1a): one built Voron 0.2 '
                     '(120 mm class), so most furniture parts become aggregates. A template.', notes=''),
    dict(name='makerspace-member', label='Makerspace member (template)', owner_sub='', held_signoffs_json='[]',
         route_policy='makerspace-first', is_prior=True, provenance_id=PROV,
         description='A new Nova Labs member with no sign-off yet and no owned tools: every fleet machine is reachable '
                     'after its sign-off. A template.', notes=''),
]

SEED_SHOP_TOOL_ACCESS = (
    [_access('dustin', 'sovol-sv08-fdm', 'owned', state='in-parts',
             notes='Capability row seeded by voron. An unassembled kit, in parts (Dustin 2026-11-28).'),
     _access('dustin', 'voron-0.2-fdm', 'owned', state='in-parts',
             notes='Capability row seeded by voron. The kit is in parts, not assembled yet (Dustin 2026-11-28).')]
    + _fleet('dustin')
    + [_access('starter-voron-0.2', 'voron-0.2-fdm', 'owned', state='operational',
               notes='Template: a built Voron 0.2. Capability row seeded by voron.')]
    + _fleet('makerspace-member')
)


def shopprofiles_seed_pairs():
    def by(cls):
        mod = 'mech.mech_access_basis' if cls in ('AccessProfile', 'ToolAccess') else 'mech.mech_capability_basis'
        return _ByName('%s:%s' % (mod, cls))
    return [('ManufacturingCapability', by('ManufacturingCapability'), SEED_SHOP_CAPABILITIES),
            ('ManufacturingLimit', by('ManufacturingLimit'), SEED_SHOP_LIMITS),
            ('AccessProfile', by('AccessProfile'), SEED_SHOP_PROFILES),
            ('ToolAccess', by('ToolAccess'), SEED_SHOP_TOOL_ACCESS)]


SHOPPROFILES_SEED_PAIRS = shopprofiles_seed_pairs()
