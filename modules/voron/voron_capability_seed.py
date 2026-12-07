"""
@module voron.voron_capability_seed

dma-6 / vtw-0 (VORON_DIGITAL_TWIN_PLAN §1-§3a, DATA_MODEL_ALIGNMENT_PLAN §1a "Where the rows live",
EMBEDDED_PLAN_SET_REVIEW_R1 R-17): the Voron machines as MANUFACTURING CAPABILITIES. Voron devices are the mainstay
catalog: the Voron 0.2 (the default starter machine), the Voron 2.4 in its three sizes, and the Sovol SV08 (a Voron
2.4 derivative, Dustin's own printer; its row sits here as a 2.4 variant, D-vtw-5). Who may use each machine is NOT
here (that is a ToolAccess row in a profile module such as shopprofiles).

The rows are mech's classes ManufacturingCapability / ManufacturingLimit, REFERENCED BY NAME: voron imports nothing
from mech. Each seed pair carries a `_ByName` constructor that resolves 'mech.mech_capability_basis:<Class>' only when
the seed pass calls it, and the seed pass calls it only when that class is registered (objectTypingDict), so with
mech absent the two pairs are skipped by name and voron loads exactly as before.

Sources (derive-or-cite). Every limit carries its source URL and the date it was read (2026-11-28), or is entered
uncited (basis `knob`, no source) and so grades provisional. Values were read from the maker's own pages:
  Voron 0.2  VoronDesign/Voron-0 README (branch Voron0.2r1): "120x120x120 build volume"; nozzle 0.400 from the
             maker's reference Klipper config (bigtreetech-skr-pico-v1.0.cfg, [extruder] nozzle_diameter: 0.400).
  Voron 2.4  vorondesign.com states no build volume per size (its 2.4 page and the Voron-2 README were read); the
             values are the axis travel of the maker's reference Klipper config (Voron2_Octopus_Config.cfg):
             X/Y position_max 250 / 300 / 350 and Z position_max 210 / 260 / 310 for the 250 / 300 / 350 builds.
             That is travel, the best maker-stated envelope; the printable volume may be smaller (the hotend and
             probe offsets are not subtracted). NOTE: voron's PrinterDefinition seed voron-2.4-350 said
             bed_z_mm 340 (uncited); Dustin ruled 310 on 2026-11-28 and the seed now agrees with this source.
  Sovol SV08 sovol3d.com product page: "Build Volume: 350*350*345mm³", "Nozzle Diameter 0.4mm (Include)",
             "Supported Filament PLA, PETG, TPU, PETG-CF, ABS, etc." (only names with a core material row are
             seeded: pla, petg, abs; TPU and PETG-CF have none).
No source read states a material list for the Vorons, nor any tolerance for any of these machines: those stay
ABSENT (a named gap in feasibility), never guessed.

@consumers voron.voron_basis (VORON_SEED_PAIRS), voron.voron_capability_selftest, shopprofiles (ToolAccess by name)
"""
import importlib

READ = '2026-11-28'
SRC_V0_README = 'https://raw.githubusercontent.com/VoronDesign/Voron-0/Voron0.2r1/README.md'
SRC_V0_CFG = 'https://raw.githubusercontent.com/VoronDesign/Voron-0/Voron0.2r1/Firmware/bigtreetech-skr-pico-v1.0.cfg'
SRC_V24_CFG = ('https://raw.githubusercontent.com/VoronDesign/Voron-2/Voron2.4/firmware/klipper_configurations/'
               'Octopus/Voron2_Octopus_Config.cfg')
SRC_SV08 = 'https://www.sovol3d.com/products/sovol-sv08-3d-printer'
PROV = 'dma-6'


class _ByName:
    """A seed-pair 'class' for a row class another module owns, named 'pkg.mod:Class' and resolved when called.
    The seed pass constructs rows as cls(**seed, manager=...) only for classes it has registered."""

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


def _cap(name, label, tool_ref, notes):
    return dict(name=name, label=label, operation_kind='shape', process='fdm-print', tool_ref=tool_ref,
                is_prior=True, provenance_id=PROV, notes=notes)


def _lim(cap, group, key, value=0.0, unit='mm', source='', text='', notes=''):
    """One limit. A non-empty source -> basis cited, is_prior False (as material_core does for cited values: the
    coverage grading counts a prior as uncited); an empty one -> basis knob, is_prior True (grades provisional)."""
    return dict(name='%s:%s:%s%s' % (cap, group, key, ('=' + text) if text else ''), capability_ref=cap, group=group,
                key=key, kind='text' if text else 'value', value=float(value), text_value=text, unit='' if text else unit,
                basis='cited' if source else 'knob', source=source, is_prior=not source, provenance_id=PROV, notes=notes)


def _envelope(cap, xyz, sources, nozzle_source, note=''):
    rows = [_lim(cap, 'dimension', 'build_%s' % a, v, source=s, notes=note) for a, v, s in zip('xyz', xyz, sources)]
    rows.append(_lim(cap, 'scale', 'nozzle_diameter', 0.4, source=nozzle_source))
    return rows


# ---- capabilities ----------------------------------------------------------------------------------------------

SEED_VORON_CAPABILITIES = [
    _cap('voron-0.2-fdm', 'Voron 0.2 (120 mm class) FDM printing', 'voron.PrinterDefinition:voron-0.2-120',
         'The default starter machine (DATA_MODEL_ALIGNMENT_PLAN §1a) when there is no makerspace access. Kit build '
         'of VoronDesign/Voron-0 V0.2r1.'),
    _cap('voron-2.4-250-fdm', 'Voron 2.4 250 FDM printing', '',
         'No PrinterDefinition row for the 250 build yet (voron seeds only voron-2.4-350).'),
    _cap('voron-2.4-300-fdm', 'Voron 2.4 300 FDM printing', '',
         'No PrinterDefinition row for the 300 build yet (voron seeds only voron-2.4-350).'),
    _cap('voron-2.4-350-fdm', 'Voron 2.4 350 FDM printing', 'voron.PrinterDefinition:voron-2.4-350',
         'Envelope from the maker reference config travel (350 x 350 x 310). The PrinterDefinition voron-2.4-350 '
         'agrees (bed_z_mm 310, Dustin 2026-11-28; it was 340, uncited).'),
    _cap('sovol-sv08-fdm', 'Sovol SV08 FDM printing (Voron 2.4 derivative)', '',
         'Sovol SV08 (not the SV08 Max). A variant of the Voron 2.4 model (VORON_DIGITAL_TWIN_PLAN §3a); no '
         'PrinterDefinition row yet (its model value equivalent-corexy or a new sovol-sv08 is still open).'),
]

_V24_NOTE = 'maker reference Klipper config axis travel (position_max), not a stated printable volume'


def _v24(size, z):
    cap = 'voron-2.4-%d-fdm' % size
    q = ('"## Uncomment for %dmm build ... position_max: %d" (X and Y), "## Uncomment below for %dmm build '
         '#position_max: %d" (Z)' % (size, size, size, z))
    return _envelope(cap, (size, size, z), [_cite(SRC_V24_CFG, q)] * 3,
                     _cite(SRC_V24_CFG, '[extruder] nozzle_diameter: 0.400'), note=_V24_NOTE)


SEED_VORON_LIMITS = (
    _envelope('voron-0.2-fdm', (120, 120, 120), [_cite(SRC_V0_README, '"120x120x120 build volume"')] * 3,
              _cite(SRC_V0_CFG, '[extruder] nozzle_diameter: 0.400'))
    + _v24(250, 210) + _v24(300, 260) + _v24(350, 310)
    + _envelope('sovol-sv08-fdm', (350, 350, 345), [_cite(SRC_SV08, '"Build Volume: 350*350*345mm³"')] * 3,
                _cite(SRC_SV08, '"Nozzle Diameter 0.4mm (Include), 0.2mm, 0.6mm, 0.8mm"'))
    + [_lim('sovol-sv08-fdm', 'material', 'material', text=m,
            source=_cite(SRC_SV08, '"Supported Filament PLA, PETG, TPU, PETG-CF, ABS, etc."'))
       for m in ('pla', 'petg', 'abs')]
)

#: The Voron 0.2 printer row (the review's "no voron-0 seed"). mode sim like voron-2.4-350: no machine is measured
#: (Dustin's kit is unassembled). Values from the maker reference config SRC_V0_CFG: 120 mm travel on X, Y, Z,
#: [printer] max_velocity 200, max_accel 2000; single Z on a T8x8 lead screw; no probe section.
SEED_VORON_0_PRINTER = {
    'name': 'voron-0.2-120', 'title': 'Voron 0.2 120 (sim)', 'model': 'voron-0', 'kinematics': 'corexy',
    'bed_x_mm': 120, 'bed_y_mm': 120, 'bed_z_mm': 120, 'mode': 'sim', 'hardware_app': 'voron-printer',
    'toolhead': 'mini-stealthburner', 'extruder': '', 'probe': 'none', 'max_velocity': 200, 'max_accel': 2000,
    'macros_profile': 'voron-standard',
    'notes': 'Voron 0.2r1 (VoronDesign/Voron-0). bed 120 x 120 x 120 and max_velocity 200 / max_accel 2000 from the '
             'maker reference config %s (read %s); toolhead class from VORON_DIGITAL_TWIN_PLAN §3.2 (Mini '
             'Stealthburner class); extruder left empty (not stated by a source read); probe none (the reference '
             'config has a Z endstop, no probe). Seeded in mode sim: the kit is unassembled.' % (SRC_V0_CFG, READ)}


def voron_capability_seed_pairs():
    """(class_name, constructor-by-name, rows) for mech's capability classes; skipped by the seed pass when mech is
    not loaded (the class is then absent from objectTypingDict)."""
    return [('ManufacturingCapability', _ByName('mech.mech_capability_basis:ManufacturingCapability'),
             SEED_VORON_CAPABILITIES),
            ('ManufacturingLimit', _ByName('mech.mech_capability_basis:ManufacturingLimit'), SEED_VORON_LIMITS)]
