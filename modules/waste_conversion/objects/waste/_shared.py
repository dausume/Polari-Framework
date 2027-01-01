"""@module waste_conversion.objects.waste._shared: words the three row classes share."""

FORMS = ('gas', 'vapor', 'particles', 'liquid')
#: what a leak does. climate and ozone act for long and far away; toxic, explosive, particles and oxygen act near by
HARMS = ('climate', 'ozone', 'air-quality', 'toxic', 'explosive', 'particles', 'water', 'suffocation')
#: idea = nobody showed it that we know | documented = a patent or paper shows it | calculated | shown = done by us
STATES = ('idea', 'documented', 'calculated', 'shown')
ROLES = ('preferred', 'fallback', 'last resort')
