"""@module motors.objects.motor_variant._shared — what the motor variant rows share (arc mrg, mrg-3v)."""

#: how an option can be had (source licence rule: open first; recycled; commercial only where no open option)
AVAILABILITY = ('open-make', 'recycled', 'commercial', 'open-buy', 'unknown')
#: a variant run's outcome. Nothing is dropped: every combination keeps its row and says why.
RUN_STATUS = ('ok', 'bound', 'unknown', 'refused', 'error')
#: bound = evaluated, but a loss term is unknown (e.g. hysteresis of an uncited grade): its curve is an UPPER bound
