/*
 * The loop's sensor as an absolute angle encoder (cs-18): ctl_sense_enc.h bound to ctl_app.c as its CTL_APP_SENSE_HEADER.
 * `code` in the loop's state is the last used angle in encoder counts.
 */
#ifndef CTL_SENSE_ENC_LOOP_H
#define CTL_SENSE_ENC_LOOP_H

#include "ctl_sense_enc.h"

static void ctl_app_sense_init(void)
{
    ctl_enc_init();
}

static void ctl_app_sense(uint8_t in_period)
{
    ctl_app.measurement = ctl_enc_sense(ctl_app.measurement, in_period, (uint16_t)ctl_app.ticks_per_period);
    ctl_app.code = ctl_enc.raw;
}

#define CTL_APP_SENSE_FAULT() (ctl_enc.fault)

#endif
