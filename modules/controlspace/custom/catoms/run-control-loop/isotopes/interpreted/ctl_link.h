/*
 * C-atom run-control-loop, isotope `interpreted` (cs-12): THE LINK. Included by ctl_app.c, after the loop's own functions.
 *
 * It is the STANDING generated codec and nothing else: controlloopstate_packets.h and controlprogrampart_packets.h are
 * rendered by the framework from the two classes' wire specs (never written by hand), ctl_edge.h is the count <-> 4-byte
 * float edge on integers only. PLAIN C99, no floating-point arithmetic, no HAL name: bytes come from ctl_app_poll() and
 * leave through ctl_app_tx_try().
 *
 * DOWN (a frame whose device id is this board's):
 *   ControlLoopState    a command: a number (command_id) and a setpoint and / or enable. Checked, answered by number in the
 *                       next report, applied once: a repeat of the number last answered is not applied again.
 *   ControlProgramPart  one part of a new program: begin (the whole length), data (bytes at an offset), commit. Answered at
 *                       once, by number, with a ControlProgramPart going UP. A part heard twice is answered again and not
 *                       applied again, so a sender that missed the answer may repeat it.
 *                       cs-12c: `keep` in place of commit stores the program in a slot of the kept library (answered
 *                       `storing` at once, and again with the bytes in place each time the keep is repeated; answered
 *                       ok or store-failed when it ends); `select` runs what a slot holds; `slot` asks what it holds
 *                       (a question changes nothing, so it is answered afresh every time it is asked; it waits for
 *                       the line like any answer). While a store is under way every other part is answered store-busy.
 *                       cs-12d: `use-core` and `use-program` say which controller the loop runs (ctl_app.c); they are
 *                       taken while a store is under way too.
 * UP:
 *   ControlLoopState    a report every CTL_LINK_REPORT_EVERY control periods (with no program: every
 *                       CTL_LINK_IDLE_REPORT_TICKS ticks, and then without the values a loop with no program does not have).
 *                       `seq` counts the frames this board has sent. boot_session is NOT sent: this firmware keeps no
 *                       count of its restarts, and a value it does not know is left out, never sent as 0.
 *   ControlProgramPart  the answer to a part: result, reason (when the program itself was refused), the length being loaded
 *                       and how many of its bytes are held.
 *
 * cs-19, THE HOST GOES SILENT: with CTL_LINK_SILENCE_PERIODS defined, a loop that is ON and has heard no frame addressed to
 * this board for that many control periods is turned OFF (enable 0: the drive goes to zero at the next period). Any whole
 * frame with this board's id counts as heard, a repeat of the last command too (which is answered and not applied again:
 * that is how a host keeps a loop alive without changing anything). Nothing is latched: the next command that enables
 * starts the loop from rest. Reports show it as they show any loop that is off (enable false, status idle): the host knows
 * it did not ask for that. Not defined: the build states that this loop runs on with no host (a joint that holds).
 *
 * Sending never waits. One frame is in flight at a time: a report that falls due while one is leaving is not sent
 * (counted in ctl_link.skipped); an answer waits for the line and is never dropped.
 */
#ifndef CTL_LINK_H
#define CTL_LINK_H

#include <string.h>

#include "controlloopstate_packets.h"       /* GENERATED (grpcbridge c_twin): never edited by hand */
#include "controlprogrampart_packets.h"     /* GENERATED (grpcbridge c_twin): never edited by hand */
#include "ctl_edge.h"                       /* GENERATED (control_fixed): a binary32's bits <-> a count */

/* the loader's results and the answer's words are one list in one order (control_vm.PART_RESULTS); held here at compile time */
typedef char ctl_link_results_in_the_loaders_order[
    (CONTROLPROGRAMPART_RESULT_OK == CTL_LOAD_OK + 1 && CONTROLPROGRAMPART_RESULT_PROGRAM == CTL_LOAD_PROGRAM + 1
     && CONTROLPROGRAMPART_RESULT_MALFORMED == CTL_LOAD_PROGRAM + 2
     && CONTROLPROGRAMPART_RESULT_STORING == CTL_STORE_STORING + 1 && CONTROLPROGRAMPART_RESULT_STORE_BUSY == CTL_STORE_BUSY + 1
     && CONTROLPROGRAMPART_RESULT_NO_SLOT == CTL_STORE_NO_SLOT + 1 && CONTROLPROGRAMPART_RESULT_EMPTY == CTL_STORE_EMPTY + 1
     && CONTROLPROGRAMPART_RESULT_DAMAGED == CTL_STORE_DAMAGED + 1 && CONTROLPROGRAMPART_RESULT_STORE_FAILED == CTL_STORE_FAILED + 1
     && CONTROLPROGRAMPART_RESULT_NAME_TOO_LONG == CTL_STORE_NAME_LONG + 1
     && CONTROLPROGRAMPART_RESULT_FAULTED == CTL_APP_FAULTED + 1 && CONTROLPROGRAMPART_RESULT_NO_PROGRAM == CTL_APP_NO_PROGRAM + 1
     && CONTROLPROGRAMPART_REASON_LOOP_SHAPE == CONTROLPROGRAMPART_REASON_CYCLE + (int)CTL_APP_R_SHAPE
     && CONTROLPROGRAMPART_REASON_LOOP_PERIOD == CONTROLPROGRAMPART_REASON_CYCLE + (int)CTL_APP_R_PERIOD) ? 1 : -1];
typedef char ctl_link_a_frame_fits_the_send_buffer[
    (CONTROLPROGRAMPART_PAYLOAD_MAX <= POLARI_RX_PAYLOAD_MAX && CONTROLLOOPSTATE_PAYLOAD_MAX <= POLARI_RX_PAYLOAD_MAX) ? 1 : -1];

typedef struct {
    polari_rx_t rx;
    union { ControlLoopState_t state; ControlProgramPart_t part; } u;   /* one object at a time, coming or going */
    uint8_t tx[POLARI_HEADER_LEN + CONTROLLOOPSTATE_PAYLOAD_MAX + 4u];
    uint16_t tx_len, tx_at;
    uint32_t frames;                    /* frames sent: each frame's sequence number, and a report's seq */
    uint32_t count;                     /* periods (or idle ticks) since the last report fell due */
    uint32_t skipped;                   /* reports not sent because a frame was still leaving */
    uint32_t quiet;                     /* cs-19: control periods the loop has been on since a frame for this board was heard */
    uint32_t silenced;                  /* cs-19: times the loop was turned off because the host was silent */
    uint32_t held, total;               /* an answer's: bytes held and the length being loaded, as they were when it was made */
    uint16_t last_command_id, answer_id, answer_rev;
    uint8_t answer_slot, answer_has_slot, answer_named;     /* cs-12c: the slot a part named; the answer carries the kept name */
    uint16_t ask_id;                                        /* a question waiting for the line: its number and its slot */
    uint8_t ask_due, ask_slot, ask_has_slot;
    uint8_t last_result;                /* ControlLoopState's last_command_result on the wire; 0 = none answered yet */
    uint8_t answer_due, answer_result, answer_reason, answer_step;
    char design[CTL_APP_NAME_MAX + 1u];     /* the design the running program was compiled from */
} ctl_link_t;

static ctl_link_t ctl_link;

static void ctl_link_init(void)
{
    memset(&ctl_link, 0, sizeof ctl_link);
    /* these two are the codec's own framers; this file frames in place (below) with the same helpers */
    (void)ControlLoopState_frame;
    (void)ControlProgramPart_frame;
}

/* the payload is already at tx + header: put the header before it and the checksum after it */
static void ctl_link_frame(uint8_t version, uint8_t msg_type, uint16_t len)
{
    uint8_t *out = ctl_link.tx;
    ctl_link.frames++;
    polari_put_u16(out, POLARI_MAGIC);
    out[2] = version;
    out[3] = msg_type;
    polari_put_u16(out + 4, (uint16_t)CTL_LINK_DEVICE_ID);
    polari_put_u32(out + 6, ctl_link.frames);
    polari_put_u16(out + 10, len);
    polari_put_u32(out + POLARI_HEADER_LEN + len, polari_crc32(out, POLARI_HEADER_LEN + (size_t)len));
    ctl_link.tx_len = (uint16_t)(POLARI_HEADER_LEN + len + 4u);
    ctl_link.tx_at = 0;
}

static polari_avr_double_t ctl_link_float(int32_t count)
{
    const uint32_t b = ctl_f32bits_from_count(count, (uint8_t)CTL_APP_FRAC_BITS);
    polari_avr_double_t v;
    memcpy(&v, &b, 4);
    return v;
}

static uint8_t ctl_link_busy(void) { return (uint8_t)(ctl_link.tx_at < ctl_link.tx_len); }

static void ctl_link_report(void)
{
    ControlLoopState_t *s = &ctl_link.u.state;
    ControlLoopState_mask_t m = (ControlLoopState_mask_t)(CONTROLLOOPSTATE_F_NAME | CONTROLLOOPSTATE_F_SEQ | CONTROLLOOPSTATE_F_ENABLE
        | CONTROLLOOPSTATE_F_LAST_COMMAND_ID | CONTROLLOOPSTATE_F_LAST_COMMAND_RESULT | CONTROLLOOPSTATE_F_STATUS);
    if (ctl_link_busy()) { ctl_link.skipped++; return; }
    memset(s, 0, sizeof *s);
    strcpy(s->name, CTL_LINK_LOOP_NAME);
    s->seq = (int64_t)(ctl_link.frames + 1u);
    s->enable = ctl_app.enable;
    s->last_command_id = (int64_t)ctl_link.last_command_id;
    s->last_command_result = ctl_link.last_result;
    s->status = ctl_app.fault ? CONTROLLOOPSTATE_STATUS_FAULT : !ctl_app.enable ? CONTROLLOOPSTATE_STATUS_IDLE
        : ctl_app.saturated ? CONTROLLOOPSTATE_STATUS_SATURATED : CONTROLLOOPSTATE_STATUS_ACTIVE;
    if (ctl_app.source != CTL_APP_SRC_NONE) {       /* what a loop has only once it runs a controller */
        m |= (ControlLoopState_mask_t)(CONTROLLOOPSTATE_F_DESIGN | CONTROLLOOPSTATE_F_DESIGN_REV | CONTROLLOOPSTATE_F_SETPOINT
            | CONTROLLOOPSTATE_F_MEASUREMENT | CONTROLLOOPSTATE_F_OUTPUT | CONTROLLOOPSTATE_F_ERROR | CONTROLLOOPSTATE_F_SATURATED);
        if (ctl_app.source == CTL_APP_SRC_CORE) {    /* the core's own name and revision, from the build */
            strcpy(s->design, CTL_CORE_NAME);
            s->design_rev = (int64_t)CTL_CORE_REV;
        } else {
            strcpy(s->design, ctl_link.design);
            s->design_rev = (int64_t)ctl_vm_u16(ctl_app.load.active + 16);
        }
        s->setpoint = ctl_link_float(ctl_app.setpoint);
        s->measurement = ctl_link_float(ctl_app.measurement);
        s->output = ctl_link_float(ctl_app.output);
        s->error = ctl_link_float(ctl_app.error);
        s->saturated = ctl_app.saturated;
    }
    ctl_link_frame((uint8_t)CONTROLLOOPSTATE_WIRE_VERSION, (uint8_t)CONTROLLOOPSTATE_MSG_TYPE,
                   ControlLoopState_encode(s, ctl_link.tx + POLARI_HEADER_LEN, m));
}

static void ctl_link_answer(void)
{
    ControlProgramPart_t *p = &ctl_link.u.part;
    ControlProgramPart_mask_t m = (ControlProgramPart_mask_t)(
        CONTROLPROGRAMPART_F_NAME | CONTROLPROGRAMPART_F_COMMAND_ID | CONTROLPROGRAMPART_F_STEP | CONTROLPROGRAMPART_F_RESULT
        | CONTROLPROGRAMPART_F_REASON | CONTROLPROGRAMPART_F_TOTAL | CONTROLPROGRAMPART_F_OFFSET);
    memset(p, 0, sizeof *p);
    strcpy(p->name, CTL_LINK_LOOP_NAME);
    if (ctl_link.answer_has_slot) { m |= CONTROLPROGRAMPART_F_SLOT; p->slot = (int64_t)ctl_link.answer_slot; }
    if (ctl_link.answer_named) {            /* what a slot holds: the name is still in the store's header buffer */
        m |= (ControlProgramPart_mask_t)(CONTROLPROGRAMPART_F_DESIGN | CONTROLPROGRAMPART_F_DESIGN_REV);
        memcpy(p->design, ctl_store.hdr + 3, ctl_store.hdr[2]);
        p->design_rev = (int64_t)ctl_link.answer_rev;
    }
    p->command_id = (int64_t)ctl_link.answer_id;
    p->step = ctl_link.answer_step;
    p->result = ctl_link.answer_result;
    p->reason = ctl_link.answer_reason;
    p->total = (int64_t)ctl_link.total;
    p->offset = (int64_t)ctl_link.held;
    ctl_link_frame((uint8_t)CONTROLPROGRAMPART_WIRE_VERSION, (uint8_t)CONTROLPROGRAMPART_MSG_TYPE,
                   ControlProgramPart_encode(p, ctl_link.tx + POLARI_HEADER_LEN, m));
    ctl_link.answer_due = 0;
    ctl_link.answer_named = 0;
}

static uint8_t ctl_link_result(uint8_t res)     /* a part's result as ControlLoopState's last_command_result */
{
    return (res == CTL_LOAD_OK || res == CTL_LOAD_REPEAT || res == CTL_STORE_STORING) ? CONTROLLOOPSTATE_LAST_COMMAND_RESULT_APPLIED
        : (res == CTL_LOAD_BUSY || res == CTL_STORE_BUSY || res == CTL_APP_FAULTED) ? CONTROLLOOPSTATE_LAST_COMMAND_RESULT_REJECTED_BUSY
        : CONTROLLOOPSTATE_LAST_COMMAND_RESULT_REJECTED_INVALID;
}

/* a store has ended: its answer, by the keep's number, once no other answer is waiting */
static void ctl_link_stored(void)
{
    if (!ctl_store.ended || ctl_link.answer_due) return;
    ctl_store.ended = 0;
    ctl_link.answer_id = ctl_store.id;
    ctl_link.answer_step = CONTROLPROGRAMPART_STEP_KEEP;
    ctl_link.answer_result = (uint8_t)(ctl_store.result + 1u);
    ctl_link.answer_reason = CONTROLPROGRAMPART_REASON_NONE;
    ctl_link.answer_slot = ctl_store.slot; ctl_link.answer_has_slot = 1; ctl_link.answer_named = 0;
    ctl_link.held = ctl_store.put;
    ctl_link.total = ctl_store.n;
    ctl_link.answer_due = 1;
}

/* a command's number: 1..65535, or 0 when the frame carries none that can be answered */
static uint16_t ctl_link_number(uint8_t has, int64_t id)
{
    return (has && id >= 1 && id <= 65535) ? (uint16_t)id : (uint16_t)0;
}

static void ctl_link_command(const polari_rx_t *r)
{
    ControlLoopState_t *c = &ctl_link.u.state;
    ControlLoopState_mask_t m = 0;
    int32_t count = 0, load = 0;
    uint32_t bits;
    uint16_t id;
    uint8_t res;
    memset(c, 0, sizeof *c);
    if (ControlLoopState_decode_rx(r, c, &m) != 0
        || (id = ctl_link_number((uint8_t)((m & CONTROLLOOPSTATE_F_COMMAND_ID) != 0), c->command_id)) == 0u) {
        ctl_link.last_result = CONTROLLOOPSTATE_LAST_COMMAND_RESULT_REJECTED_INVALID;      /* no number to answer by */
        return;
    }
    if (id == ctl_link.last_command_id) return;                 /* a repeat: already answered, not applied twice */
    ctl_link.last_command_id = id;
    ctl_link.last_result = CONTROLLOOPSTATE_LAST_COMMAND_RESULT_REJECTED_INVALID;
    if ((m & (ControlLoopState_mask_t)~(CONTROLLOOPSTATE_F_COMMAND_ID | CONTROLLOOPSTATE_F_SETPOINT | CONTROLLOOPSTATE_F_ENABLE
                                        | CONTROLLOOPSTATE_F_NAME | CONTROLLOOPSTATE_F_OUTPUT)) != 0
        || !(m & (CONTROLLOOPSTATE_F_SETPOINT | CONTROLLOOPSTATE_F_ENABLE))) return;
    if (m & CONTROLLOOPSTATE_F_SETPOINT) {
        memcpy(&bits, &c->setpoint, 4);
        if (!ctl_count_from_f32bits(bits, (uint8_t)CTL_APP_FRAC_BITS, &count)) return;
    }
    if (m & CONTROLLOOPSTATE_F_OUTPUT) {                        /* cs-22: `output` in a command is the load to start carrying */
        memcpy(&bits, &c->output, 4);
        if (!ctl_count_from_f32bits(bits, (uint8_t)CTL_APP_FRAC_BITS, &load)) return;
    }
    res = ctl_app_command((uint8_t)((m & CONTROLLOOPSTATE_F_SETPOINT) != 0), count,
                          (uint8_t)((m & CONTROLLOOPSTATE_F_ENABLE) != 0), (uint8_t)(c->enable ? 1u : 0u),
                          (uint8_t)((m & CONTROLLOOPSTATE_F_OUTPUT) != 0), load);
    ctl_link.last_result = (res == CTL_APP_APPLIED) ? CONTROLLOOPSTATE_LAST_COMMAND_RESULT_APPLIED
        : (res == CTL_APP_BUSY) ? CONTROLLOOPSTATE_LAST_COMMAND_RESULT_REJECTED_BUSY
        : CONTROLLOOPSTATE_LAST_COMMAND_RESULT_REJECTED_INVALID;
}

static void ctl_link_part(const polari_rx_t *r)
{
    ControlProgramPart_t *p = &ctl_link.u.part;
    ControlProgramPart_mask_t m = 0;
    uint16_t id;
    uint8_t res = (uint8_t)(CTL_LOAD_PROGRAM + 1u);             /* malformed, until the step says otherwise */
    uint8_t has_slot, kept = 0;
    memset(p, 0, sizeof *p);
    if (ControlProgramPart_decode_rx(r, p, &m) != 0
        || (id = ctl_link_number((uint8_t)((m & CONTROLPROGRAMPART_F_COMMAND_ID) != 0), p->command_id)) == 0u) {
        ctl_link.last_result = CONTROLLOOPSTATE_LAST_COMMAND_RESULT_REJECTED_INVALID;
        return;
    }
    has_slot = (uint8_t)((m & CONTROLPROGRAMPART_F_SLOT) != 0);
    if (p->step == CONTROLPROGRAMPART_STEP_SLOT) {              /* a question: answered afresh each time, when the line is free */
        ctl_link.ask_id = id;
        ctl_link.ask_has_slot = (uint8_t)(has_slot && p->slot >= 0 && p->slot <= 255);
        ctl_link.ask_slot = (uint8_t)p->slot;
        ctl_link.ask_due = 1;
        return;
    }
    if (id == ctl_link.last_command_id) {                       /* heard twice: the answer again, nothing applied again */
        if (id == ctl_link.answer_id) {
            if (ctl_store.phase && ctl_link.answer_result == CONTROLPROGRAMPART_RESULT_STORING) ctl_link.held = ctl_store.put;
            ctl_link.answer_due = 1;
        }
        return;
    }
    ctl_link.last_command_id = id;
    ctl_app.refusal = CTL_APP_R_NONE;
    ctl_app.load.error = 0;
    if (p->step == CONTROLPROGRAMPART_STEP_USE_CORE) {          /* never held up by a store: it is what the board falls back on */
        res = ctl_app_use_core();
        if (res == CTL_LOAD_OK) ctl_link.count = 0;
    } else if (p->step == CONTROLPROGRAMPART_STEP_USE_PROGRAM) {
        res = ctl_app_use_program();
        if (res == CTL_LOAD_OK) ctl_link.count = 0;
    } else if (ctl_store.phase) {
        res = CTL_STORE_BUSY;                                   /* the arriving program's bytes are the store's source */
    } else if (p->step == CONTROLPROGRAMPART_STEP_KEEP) {
        res = ctl_store_keep(has_slot, p->slot, p->design, id);
        if (res == CTL_LOAD_OK) { res = CTL_STORE_STORING; kept = 1; }
    } else if (p->step == CONTROLPROGRAMPART_STEP_SELECT) {
        res = ctl_store_select(has_slot, p->slot);
        if (res == CTL_LOAD_OK) {                               /* reports now name the kept design and count its periods */
            memset(ctl_link.design, 0, sizeof ctl_link.design);
            memcpy(ctl_link.design, ctl_store.hdr + 3, ctl_store.hdr[2]);
            ctl_link.count = 0;
        }
    } else if (p->step == CONTROLPROGRAMPART_STEP_BEGIN && (m & CONTROLPROGRAMPART_F_TOTAL) && p->total >= 0 && p->total <= 0xFFFFFFFFLL) {
        res = ctl_app_begin((uint32_t)p->total);
    } else if (p->step == CONTROLPROGRAMPART_STEP_DATA && (m & CONTROLPROGRAMPART_F_OFFSET) && (m & CONTROLPROGRAMPART_F_DATA)
               && p->offset >= 0 && p->offset <= 0xFFFFFFFFLL) {
        res = ctl_app_data((uint32_t)p->offset, p->data, p->data_len);
    } else if (p->step == CONTROLPROGRAMPART_STEP_COMMIT) {
        res = ctl_app_commit();
        if (res == CTL_LOAD_OK) {                               /* reports now count this program's periods, from here */
            memcpy(ctl_link.design, p->design, sizeof ctl_link.design);
            ctl_link.count = 0;
        }
    }
    ctl_link.answer_id = id;
    ctl_link.answer_step = p->step;
    ctl_link.answer_result = (uint8_t)(res + 1u);
    /* why a program was refused, or what no longer checks in a damaged slot */
    ctl_link.answer_reason = (res != CTL_LOAD_PROGRAM && res != CTL_STORE_DAMAGED) ? CONTROLPROGRAMPART_REASON_NONE
        : ctl_app.load.error ? (uint8_t)(ctl_app.load.error + 1u)
        : ctl_app.refusal ? (uint8_t)(CONTROLPROGRAMPART_REASON_CYCLE + ctl_app.refusal)
        : CONTROLPROGRAMPART_REASON_NONE;
    ctl_link.answer_has_slot = (uint8_t)((p->step == CONTROLPROGRAMPART_STEP_KEEP || p->step == CONTROLPROGRAMPART_STEP_SELECT)
                                         && has_slot && p->slot >= 0 && p->slot <= 255);
    ctl_link.answer_slot = (uint8_t)p->slot;
    ctl_link.answer_named = 0;
    ctl_link.held = kept ? 0u : ctl_app.load.got;
    ctl_link.total = kept ? ctl_store.n : ctl_app.load.total;
    ctl_link.answer_due = 1;
    ctl_link.last_result = ctl_link_result(res);
}

static void ctl_link_rx(uint8_t byte)
{
    if (!polari_rx_feed(&ctl_link.rx, byte)) return;
    if (ctl_link.rx.device_id != (uint16_t)CTL_LINK_DEVICE_ID) return;      /* another board's */
    ctl_link.quiet = 0;                                                     /* the host is there */
    if (ctl_link.rx.msg_type == CONTROLLOOPSTATE_MSG_TYPE) ctl_link_command(&ctl_link.rx);
    else if (ctl_link.rx.msg_type == CONTROLPROGRAMPART_MSG_TYPE) ctl_link_part(&ctl_link.rx);
}

static void ctl_link_period(void)
{
#ifdef CTL_LINK_SILENCE_PERIODS
    if (!ctl_app.enable) ctl_link.quiet = 0;
    else if (++ctl_link.quiet >= (uint32_t)CTL_LINK_SILENCE_PERIODS) {      /* nobody is there: the loop does not run on */
        ctl_link.quiet = 0;
        ctl_app.enable = 0;
        if (ctl_link.silenced != 0xFFFFFFFFUL) ctl_link.silenced++;
    }
#endif
    if (++ctl_link.count >= (uint32_t)CTL_LINK_REPORT_EVERY) { ctl_link.count = 0; ctl_link_report(); }
}

static void ctl_link_idle_tick(void)
{
    if (++ctl_link.count >= (uint32_t)CTL_LINK_IDLE_REPORT_TICKS) { ctl_link.count = 0; ctl_link_report(); }
}

/* the question that was waiting: what its slot holds NOW, framed at once (the kept name is read into the store's header
 * buffer, which nothing else may use before the frame is built) */
static void ctl_link_ask(void)
{
    uint16_t len = 0, rev = 0;
    const uint8_t res = ctl_store_ask(ctl_link.ask_has_slot, (int64_t)ctl_link.ask_slot, &len, &rev);
    ctl_link.ask_due = 0;
    ctl_link.last_command_id = ctl_link.ask_id;
    ctl_link.answer_id = ctl_link.ask_id;
    ctl_link.answer_step = CONTROLPROGRAMPART_STEP_SLOT;
    ctl_link.answer_result = (uint8_t)(res + 1u);
    ctl_link.answer_reason = CONTROLPROGRAMPART_REASON_NONE;
    ctl_link.answer_has_slot = ctl_link.ask_has_slot;
    ctl_link.answer_slot = ctl_link.ask_slot;
    ctl_link.answer_named = (uint8_t)(res == CTL_LOAD_OK);
    ctl_link.answer_rev = rev;
    ctl_link.held = 0;
    ctl_link.total = len;
    ctl_link.last_result = ctl_link_result(res);
    ctl_link_answer();
}

static void ctl_link_send(void)
{
    if (!ctl_link_busy() && ctl_link.answer_due) ctl_link_answer();
    else if (!ctl_link_busy() && ctl_link.ask_due) ctl_link_ask();
    while (ctl_link_busy() && ctl_app_tx_try(ctl_link.tx[ctl_link.tx_at])) ctl_link.tx_at++;
}

#endif /* CTL_LINK_H */
