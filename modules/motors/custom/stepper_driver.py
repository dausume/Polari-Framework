"""Ideal sampled PWM H-bridge and explicit digital-interface timing.

This implements two declared voltage schedules, not a vendor peak-current
chopper: signed-zero uses sign(V)*Vs then a winding short; bipolar uses +Vs
then -Vs. No dead time, transistor/diode loss, blanking or adaptive decay.
Circuit-path background: https://www.ti.com/lit/wp/slyy099a/slyy099a.pdf
The sampling law is our stated controller approximation, not a TI model.
"""
import math

TIMING_FIELDS = ('step_high_min_s', 'step_low_min_s', 'direction_setup_s',
                 'direction_hold_s', 'enable_setup_s')


def validate_timing(events, duration, drive):
    timing = drive.get('signal_timing')
    if not isinstance(timing, dict) or set(timing) != set(TIMING_FIELDS):
        raise ValueError('PWM drive requires all five explicit signal_timing limits')
    for key, value in timing.items():
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError('Invalid signal timing: ' + key)
    if not isinstance(drive.get('timing_basis'), str) or not drive['timing_basis'].strip():
        raise ValueError('Explicit timing_basis required; no device timings are inferred')
    levels = dict(step=False, direction=events[0]['direction'], enable=events[0]['enable'])
    last_rise, last_fall, last_direction, last_enable = None, 0., 0., 0.
    def enough(elapsed, required):
        # Only roundoff allowance; never a fixed physical timing allowance.
        return elapsed >= required or math.isclose(elapsed, required, rel_tol=1e-12, abs_tol=0.)
    for event in events:
        time = event['time_s']
        new = dict(levels, **{k:v for k,v in event.items() if k != 'time_s'})
        if new['direction'] != levels['direction']:
            if last_rise is not None and not enough(time-last_rise, timing['direction_hold_s']):
                raise ValueError('DIR hold time violated')
            last_direction = time
        if new['enable'] and not levels['enable']:
            last_enable = time
        if new['step'] and not levels['step']:
            if not enough(time-last_fall, timing['step_low_min_s']):
                raise ValueError('STEP low time violated')
            if not enough(time-last_direction, timing['direction_setup_s']):
                raise ValueError('DIR setup time violated')
            if new['enable'] and not enough(time-last_enable, timing['enable_setup_s']):
                raise ValueError('ENABLE setup time violated')
            last_rise = time
        if not new['step'] and levels['step']:
            if not enough(time-last_rise, timing['step_high_min_s']):
                raise ValueError('STEP high time violated')
            last_fall = time
        levels = new
    if levels['step'] and not enough(duration-last_rise, timing['step_high_min_s']):
        raise ValueError('Simulation ends before minimum STEP high time is covered')
    if last_rise is not None and not enough(duration-last_rise, timing['direction_hold_s']):
        raise ValueError('Simulation ends before DIR hold time is covered')


class PwmBridge:
    """Transient integrator state, never a new persistent row contract."""
    def __init__(self, drive):
        self.period = drive['pwm_period_s']
        self.supply = drive['supply_voltage_v']
        self.mode = drive['pwm_mode']
        self.index = -1
        self.next_frame = 0.
        self.edges = [0., 0.]
        self.on = [0., 0.]
        self.off = [0., 0.]
        self.average = [0., 0.]
        self.saturated = False

    def latch(self, time, voltages, saturated, enabled):
        self.index += 1
        self.next_frame = (self.index+1)*self.period
        if self.next_frame <= time:
            raise ValueError('PWM clock cannot advance at this time precision')
        self.average = list(voltages) if enabled else [0., 0.]
        self.saturated = saturated if enabled else False
        for phase, voltage in enumerate(self.average):
            if not enabled:
                on, off, duty = 0., 0., 0.
            elif self.mode == 'signed-zero':
                on, off, duty = math.copysign(self.supply, voltage), 0., abs(voltage)/self.supply
            else:
                on, off, duty = self.supply, -self.supply, (voltage/self.supply+1)/2
            self.on[phase], self.off[phase] = on, off
            self.edges[phase] = time + min(1.,max(0.,duty))*self.period

    def disable(self):
        # Cancel the old schedule: re-enable waits until the next carrier latch.
        self.on = self.off = [0., 0.]
        self.average = [0., 0.]
        self.saturated = False

    def voltages(self, time):
        return [on if time < edge else off for on,off,edge in zip(self.on,self.off,self.edges)]

    def boundary(self, time):
        return min([self.next_frame] + [edge for edge in self.edges if edge > time])
