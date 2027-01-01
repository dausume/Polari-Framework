"""@module product_safety.objects.safety._shared: words the row classes share."""

#: IARC: 1 carcinogenic, 2A probably, 2B possibly, 3 not classifiable (NOT the same as safe), '' not evaluated
GROUPS = ('1', '2A', '2B', '3', '')
#: how an agent can reach a person from a product in use
PATHS = ('wear', 'cut', 'burn', 'touch', 'breakage', 'vapor')
#: none = nothing harmful is left in the product | sealed = held inside, no surface that wears | locked = bonded into grains
#: of another material, so that wear frees whole grains | open = can get out. Soap, wax and oil do not lock: they melt, wash off
#: factory = not a product: an intermediate or tool that never leaves closed machines
HELD = ('none', 'sealed', 'locked', 'factory', 'open')
CONTROLS = ('automated and enclosed', 'open')
ROUTES = ('breathing', 'cancer', 'skin', 'eyes', 'swallowing', 'reproduction', 'fire', 'environment')
LEVELS = ('none', 'low', 'moderate', 'high', 'unknown')
#: how far a rating can be trusted (Dustin 2027-01-01). sourced = read in an official list, rule or paper | expected = carried over
#: from prior data on the same or a like material | judged = our judgment, nobody has confirmed it | confirmed = a judgment that
#: the person in confirmed_by has confirmed
STANDINGS = ('sourced', 'expected', 'judged', 'confirmed')
#: upper grain size in micrometers, ISO 7708 conventions (general knowledge, text not opened)
SIZE_CLASSES = ((4, 'reaches the deep lung'), (10, 'reaches the airways of the chest'), (100, 'can be breathed in'))


def size_class(finest_um):
    """what the finest grains can do in air; 'unknown' without a size"""
    if finest_um is None or finest_um == '':
        return 'unknown'
    return next((w for top, w in SIZE_CLASSES if float(finest_um) < top), 'too coarse to breathe in')
#: what a protection does, in the order it should be tried
LAYERS = ('avoid', 'enclose', 'catch', 'detect', 'stop', 'vent', 'neutralize', 'put out', 'wash', 'clean up')
PROTECTION_STATES = ('open', 'idea', 'documented', 'bought')
#: group of danger -> the layers that must all be there. The groups follow from a material's ratings and form
NEEDED = {
    'breathing, powder': ('avoid', 'enclose', 'catch', 'clean up'), 'breathing, liquid': ('enclose', 'catch'),
    'breathing, gas': ('detect', 'stop', 'vent'), 'dust': ('catch', 'clean up'), 'fire, gas': ('detect', 'stop', 'vent'),
    'fire, solid': ('put out',), 'skin and eyes': ('wash',)}
