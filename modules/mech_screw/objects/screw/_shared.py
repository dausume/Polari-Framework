"""@module mech_screw.objects.screw._shared - vocabularies the mech_screw rows share (arc msr).

Basis rule (D-msj-1 / source-licence rule): only open source (commercial + derivatives), cited patents past their
full-term date, or cited public domain. Rating data (PV, C, accuracy) enter only as PART-SCOPED rows from that exact
bought part's own datasheet or certificate (D-msr-2); with none the check is 'unknown'.
"""
import json

THREAD_FORM_KINDS = ('iso-metric-60', 'unified-60', 'acme-29', 'trapezoidal-30', 'buttress', 'square',
                     'ball-gothic-arch', 'ball-circular-arc')
HANDS = ('right', 'left')
NUT_KINDS = ('plain-metal', 'polymer', 'printed', 'anti-backlash-split', 'ball-nut')
#: one nut mechanism row belongs to one of these
MECHANISM_CATEGORIES = ('ball-return', 'preload', 'anti-backlash')
BASIS_KINDS = ('prior-art', 'expired-patent', 'open-licence', 'public-domain', 'own', 'vendored-data')
BASIS_STATUSES = ('allowed', 'excluded')
SOURCE_LABELS = ('D', 'V', 'I')
#: D-msr-2: keys a part-scoped rating row may carry
RATING_KEYS = ('C_dynamic_N', 'C0_static_N', 'PV_limit_MPa_m_s', 'p_max_MPa', 'v_max_m_s', 'accuracy_class',
               'lead_deviation_um_per_300mm', 'backlash_mm', 'preload_N', 'friction_mu')
VERDICTS = ('fails', 'refused', 'unknown', 'needs-check', 'passes')
#: D-msr ruled default (vendor practice, survey Q4): run below 80 % of whirl / buckling critical. A KNOB.
CRITICAL_MARGIN_DEFAULT = 0.8
PROV = 'msr-1'


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
