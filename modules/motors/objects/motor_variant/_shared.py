"""@module motors.objects.motor_variant._shared — what the motor variant rows share (arc mrg, mrg-3v)."""

#: how an option can be had (source licence rule: open first; recycled; commercial only where no open option)
AVAILABILITY = ('open-make', 'recycled', 'commercial', 'open-buy', 'unknown')
#: a variant run's outcome. Nothing is dropped: every combination keeps its row and says why.
RUN_STATUS = ('ok', 'bound', 'unknown', 'refused', 'error')
#: bound = evaluated, but a loss term is unknown (e.g. hysteresis of an uncited grade): its curve is an UPPER bound

#: motor gangs (MotorGangDefinition): how the torques of identical units are joined
GANG_COUPLINGS = ('common-shaft', 'coupled-shafts', 'belt-summed', 'gear-summed')
#: the STANDARD gang counts (Dustin 2026-12-17: keep 2 / 4 / 6 / 8, as engines do with cylinders). Other whole
#: counts stay expressible as rows; the standards are what gets seeded, compared and built to.
GANG_STANDARD_COUNTS = (2, 4, 6, 8)
GANG_CLOCKINGS = ('aligned', 'staggered')
GANG_DRIVES = ('driver-per-unit', 'phases-parallel', 'phases-series')
#: specified = written down, no numbers | simulated = unit count + cooling + driver current modelled
GANG_STATUS = ('specified', 'simulated')
