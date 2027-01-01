"""@module waste_conversion.objects.waste._shared: words the three row classes share."""

FORMS = ('gas', 'vapor', 'particles', 'liquid')
#: what a leak does. climate and ozone act for long and far away; toxic, explosive, particles and oxygen act near by
HARMS = ('climate', 'ozone', 'air-quality', 'toxic', 'explosive', 'particles', 'water', 'suffocation')
#: idea = nobody showed it that we know | documented = a patent or paper shows it | calculated | shown = done by us
STATES = ('idea', 'documented', 'calculated', 'shown')
ROLES = ('preferred', 'fallback', 'last resort')
#: cleanest last. char = charcoal burnt near 1000 °C, no reactor; raw = tubes, soot and iron as they leave the reactor;
#: washed = iron and catalyst support out, soot left in; cleaned = tubes only
CARBON_GRADES = ('char', 'raw', 'washed', 'cleaned')
STAGES = ('product', 'intermediate')
CHARGE = ('none', 'dissipative', 'conductive')
#: volume resistivity in ohm m, TRGS 727 (Germany 2016) no. 2: conductive up to 1e4, dissipative above that up to 1e9
CHARGE_LIMITS = dict(conductive=(0.0, 1e4), dissipative=(1e4, 1e9))
