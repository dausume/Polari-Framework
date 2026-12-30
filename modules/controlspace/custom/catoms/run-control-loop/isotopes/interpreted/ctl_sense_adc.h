/*
 * The loop's sensor as ONE CONVERTER CHANNEL (the first sensor of catom run-control-loop): an analogue signal, straight
 * between two stated ends (CTL_APP_SENSE_AT_ZERO at the lowest code, CTL_APP_SENSE_SPAN over CTL_APP_ADC_CODES).
 * Included by ctl_app.c as CTL_APP_SENSE_HEADER. It has no way to tell a dead signal from a real one: no fault.
 */
#ifndef CTL_SENSE_ADC_H
#define CTL_SENSE_ADC_H

static void ctl_app_sense_init(void)
{
    HAL_ADC_INIT(CTL_APP_ADC_PRESCALER);
    HAL_ADC_SELECT(CTL_APP_ADC_CHANNEL);
}

/* one conversion of the sensor, to a count */
static void ctl_app_sense(uint8_t in_period)
{
    (void)in_period;
    HAL_ADC_START();
    while (HAL_ADC_BUSY()) { }
    ctl_app.code = (uint16_t)HAL_ADC_RESULT();
    ctl_app.measurement = (int32_t)((int64_t)CTL_APP_SENSE_AT_ZERO
                                    + ctl_app_div((int64_t)CTL_APP_SENSE_SPAN * ctl_app.code, (int64_t)CTL_APP_ADC_CODES));
}

#define CTL_APP_SENSE_FAULT() 0

#endif
