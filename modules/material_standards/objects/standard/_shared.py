"""@module material_standards.objects.standard._shared - vocabularies the material-use standard rows share (arc msd)."""
import json

#: what kind of document a standard is
STANDARD_KINDS = ('regulation', 'consensus-standard', 'material-specification', 'guideline', 'code', 'internal-policy')
#: the context every context implies: requirements that hold wherever a material is used (internal policy)
ANY_USE = 'any-use'
#: an edition's standing when it was last checked
EDITION_STATUSES = ('current', 'superseded', 'withdrawn', 'draft', 'unverified')
#: how much of an edition's text was actually read (requirement wording comes only from a read edition)
READ_STATUSES = ('full-text', 'excerpt', 'summary-only', 'not-read')
#: what a requirement checks
CHECK_KINDS = ('composition-min', 'composition-max', 'property-min', 'property-max', 'use-max', 'use-min',
               'declaration', 'listed', 'prohibited', 'process', 'qualitative')
#: how the requirement's wording was taken from the source
WORDING = ('quoted', 'paraphrased')
BASES = ('cited', 'derived', 'ruling', 'undetermined')
#: verdicts, worst first (an overall verdict is the worst of its requirement verdicts)
VERDICTS = ('fails', 'not-guaranteed', 'unknown', 'needs-evidence', 'needs-review', 'meets', 'not-applicable')
PROV = 'msd-0'


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
