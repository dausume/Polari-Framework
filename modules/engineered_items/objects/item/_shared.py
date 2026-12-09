"""@module engineered_items.objects.item._shared - what the item rows share (arc eit)."""
import json

#: levels an item can sit at (the physical tree: product > assembly > part > component; material > feedstock =
#: the material in one prepared form, orl-feed)
LEVELS = ('', 'material', 'feedstock', 'component', 'part', 'subassembly', 'assembly', 'product')
#: what a facet leaf says about its target
STATES = ('defined', 'partial', 'missing', 'not-applicable')
BASES = ('', 'cited', 'measured', 'derived', 'knob', 'undetermined')
PROV = 'eit-1'


def loads(text, default):
    """lenient JSON: '' / None / garbage -> default."""
    if isinstance(text, (dict, list)):
        return text
    try:
        return json.loads(text or '')
    except (TypeError, ValueError):
        return default
