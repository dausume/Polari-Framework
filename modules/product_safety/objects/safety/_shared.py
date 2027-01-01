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
