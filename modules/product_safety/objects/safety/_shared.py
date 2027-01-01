"""@module product_safety.objects.safety._shared: words the row classes share."""

#: IARC: 1 carcinogenic, 2A probably, 2B possibly, 3 not classifiable (NOT the same as safe), '' not evaluated
GROUPS = ('1', '2A', '2B', '3', '')
#: how an agent can reach a person from a product in use
PATHS = ('wear', 'cut', 'burn', 'touch', 'breakage', 'vapor')
#: none = nothing harmful is left in the product | sealed = held inside, no surface that wears | open = can get out
HELD = ('none', 'sealed', 'open')
CONTROLS = ('automated and enclosed', 'open')
