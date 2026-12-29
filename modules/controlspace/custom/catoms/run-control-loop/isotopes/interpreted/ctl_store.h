/*
 * C-atom run-control-loop, isotope `interpreted` (cs-12c): THE KEPT LIBRARY. Included by ctl_app.c, after the loop's own
 * functions and before the link.
 *
 * Several control programs are kept in storage that survives a restart, in numbered slots, so a board can hold more
 * controllers than its RAM does and change between them without the program crossing the link again.
 * PLAIN C99. The storage is asked of the HAL by role (HAL_STORE_READY / _READ / _WRITE: one byte at a time, never
 * waiting), so this text is the same on every chip the HAL answers for.
 *
 * Kept storage wears with every write and may be slow, so:
 *   - a program is CHECKED before it is kept (the interpreter's check and this loop's), while it is still in RAM: a
 *     program this board cannot run costs no write;
 *   - a byte is written only where the slot holds another value: keeping again what a slot already holds writes nothing;
 *   - writing never waits: one byte per pass of the main loop, only when the storage is ready, so the control loop keeps
 *     its periods while a program is being kept;
 *   - every byte is READ BACK and compared before the slot counts as kept (store-failed if one does not hold);
 *   - the slot's mark is cleared before its first byte changes and set after its last was read back, so a slot whose
 *     writing was cut short (power lost) reads as empty, never as a program;
 *   - SELECTING writes nothing. It reads the slot, checks its header's checksum, the program's own checksum and
 *     everything the interpreter and the loop check at a commit, and only then replaces the program (which must not be
 *     the one running: the loop off, or on the core). A slot that no longer reads as it was kept is refused (damaged) and the running program stays.
 *
 * A slot, from its first address:
 *   mark (1)        CTL_STORE_MARK: a program is kept here; anything else (erased storage reads 0xFF): nothing
 *   length (2)      of the program, low byte first
 *   name length (1) and the design's name (that many bytes)
 *   crc32 (4)       of the three fields before it (the interpreter's own checksum routine)
 *   the program     (its last four bytes are its own crc32, checked by the interpreter)
 */
#ifndef CTL_STORE_H
#define CTL_STORE_H

#include <string.h>

#define CTL_STORE_MARK 0xA5u
#define CTL_STORE_ERASED 0xFFu
/* a part's results beyond the loader's (CTL_LOAD_*), in ControlProgramPart's order after `malformed`; ctl_link.h holds
 * the two lists equal at compile time */
#define CTL_STORE_STORING (CTL_LOAD_PROGRAM + 2u)
#define CTL_STORE_BUSY (CTL_LOAD_PROGRAM + 3u)
#define CTL_STORE_NO_SLOT (CTL_LOAD_PROGRAM + 4u)
#define CTL_STORE_EMPTY (CTL_LOAD_PROGRAM + 5u)
#define CTL_STORE_DAMAGED (CTL_LOAD_PROGRAM + 6u)
#define CTL_STORE_FAILED (CTL_LOAD_PROGRAM + 7u)
#define CTL_STORE_NAME_LONG (CTL_LOAD_PROGRAM + 8u)

#define CTL_STORE_P_IDLE 0u
#define CTL_STORE_P_COMPARE 1u      /* is it already there? (reads only) */
#define CTL_STORE_P_UNMARK 2u       /* the slot stops counting as kept */
#define CTL_STORE_P_WRITE 3u        /* each byte that differs */
#define CTL_STORE_P_VERIFY 4u       /* every byte read back */
#define CTL_STORE_P_MARK 5u         /* the slot counts as kept */
#define CTL_STORE_P_CONFIRM 6u      /* the mark read back */

typedef char ctl_store_layout_fits_the_storage[
    (CTL_STORE_SLOTS >= 1 && CTL_STORE_SLOTS <= 255 && CTL_STORE_NAME_MAX >= 1 && CTL_STORE_NAME_MAX <= CTL_APP_NAME_MAX
     && CTL_STORE_SLOT_BYTES >= 8u + CTL_VM_HEADER + 4u && CTL_STORE_BYTES <= 65536UL
     && (unsigned long)CTL_STORE_SLOTS * (unsigned long)CTL_STORE_SLOT_BYTES <= (unsigned long)CTL_STORE_BYTES) ? 1 : -1];

typedef struct {
    uint16_t base;              /* the slot's first address */
    uint16_t at, n, hn;         /* the byte in hand; how many follow the mark; how many of them are the header */
    uint16_t put;               /* bytes of n known to be in place (what a `storing` answer reports) */
    uint16_t id;                /* the keep's command number: its last answer carries it */
    uint16_t writes;            /* bytes written since restart: the wear this run has cost (stops at 65535) */
    uint8_t phase, slot;
    uint8_t ended, result;      /* a store has ended and the link has not yet answered: with this result */
    uint8_t hdr[3u + CTL_STORE_NAME_MAX + 4u];
} ctl_store_t;

static ctl_store_t ctl_store;

static void ctl_store_init(void)
{
    ctl_store.phase = CTL_STORE_P_IDLE; ctl_store.ended = 0; ctl_store.writes = 0; ctl_store.put = 0; ctl_store.n = 0;
}

static uint8_t ctl_store_want(uint16_t j)
{
    return (j < ctl_store.hn) ? ctl_store.hdr[j] : ctl_app.load.staging[j - ctl_store.hn];
}

static void ctl_store_write(uint16_t addr, uint8_t value)
{
    HAL_STORE_WRITE(addr, value);
    if (ctl_store.writes != 0xFFFFu) ctl_store.writes++;
}

static void ctl_store_end(uint8_t result)
{
    ctl_store.phase = CTL_STORE_P_IDLE;
    ctl_store.result = result;
    ctl_store.ended = 1;
    if (result == CTL_LOAD_OK) { ctl_store.put = ctl_store.n; ctl_app.load.total = 0; ctl_app.load.got = 0; }
}

/* the program that arrived (complete, in RAM) is to be kept in `slot` under `name`.
 * -> CTL_LOAD_OK: the store has begun | why not (nothing was written) */
static uint8_t ctl_store_keep(uint8_t has_slot, int64_t slot, const char *name, uint16_t id)
{
    ctl_store_t *S = &ctl_store;
    uint8_t sp = 0, r;
    uint32_t ticks = 0, crc;
    size_t nl;
    if (S->phase) return CTL_STORE_BUSY;
    if (!has_slot || slot < 0 || slot >= (int64_t)CTL_STORE_SLOTS) return CTL_STORE_NO_SLOT;
    r = ctl_app_check(&sp, &ticks);
    if (r != CTL_LOAD_OK) return r;
    nl = strlen(name);
    if (nl > (size_t)CTL_STORE_NAME_MAX) return CTL_STORE_NAME_LONG;
    if (8u + nl + (size_t)ctl_app.load.total > (size_t)CTL_STORE_SLOT_BYTES) return CTL_LOAD_TOO_LARGE;
    S->hdr[0] = (uint8_t)(ctl_app.load.total & 0xFFu);
    S->hdr[1] = (uint8_t)(ctl_app.load.total >> 8);
    S->hdr[2] = (uint8_t)nl;
    memcpy(S->hdr + 3, name, nl);
    crc = ctl_vm_crc(S->hdr, (uint16_t)(3u + nl));
    S->hdr[3u + nl] = (uint8_t)crc; S->hdr[4u + nl] = (uint8_t)(crc >> 8);
    S->hdr[5u + nl] = (uint8_t)(crc >> 16); S->hdr[6u + nl] = (uint8_t)(crc >> 24);
    S->hn = (uint16_t)(7u + nl);
    S->n = (uint16_t)(S->hn + ctl_app.load.total);
    S->base = (uint16_t)((uint16_t)slot * (uint16_t)CTL_STORE_SLOT_BYTES);
    S->slot = (uint8_t)slot; S->id = id; S->at = 0; S->put = 0; S->ended = 0;
    S->phase = CTL_STORE_P_COMPARE;
    return CTL_LOAD_OK;
}

/* one step of a store, if one is under way and the storage is ready: at most one byte read and one written */
static void ctl_store_poll(void)
{
    ctl_store_t *S = &ctl_store;
    uint16_t a;
    uint8_t v;
    if (!S->phase || !HAL_STORE_READY()) return;
    a = (uint16_t)(S->base + 1u + S->at);
    switch (S->phase) {
    case CTL_STORE_P_COMPARE:
        if (S->at < S->n) {
            if (HAL_STORE_READ(a) != ctl_store_want(S->at)) S->phase = CTL_STORE_P_UNMARK;
            else { S->at++; S->put = S->at; }
        } else if (HAL_STORE_READ(S->base) == CTL_STORE_MARK) ctl_store_end(CTL_LOAD_OK);       /* already kept: nothing written */
        else S->phase = CTL_STORE_P_MARK;
        break;
    case CTL_STORE_P_UNMARK:
        if (HAL_STORE_READ(S->base) != CTL_STORE_ERASED) ctl_store_write(S->base, CTL_STORE_ERASED);
        S->phase = CTL_STORE_P_WRITE;               /* from the first byte that differs */
        break;
    case CTL_STORE_P_WRITE:
        if (S->at < S->n) {
            v = ctl_store_want(S->at);
            if (HAL_STORE_READ(a) != v) ctl_store_write(a, v);
            S->at++; S->put = S->at;
        } else { S->at = 0; S->phase = CTL_STORE_P_VERIFY; }
        break;
    case CTL_STORE_P_VERIFY:
        if (S->at < S->n) {
            if (HAL_STORE_READ(a) != ctl_store_want(S->at)) ctl_store_end(CTL_STORE_FAILED);
            else S->at++;
        } else S->phase = CTL_STORE_P_MARK;
        break;
    case CTL_STORE_P_MARK:
        ctl_store_write(S->base, CTL_STORE_MARK);
        S->phase = CTL_STORE_P_CONFIRM;
        break;
    default:
        ctl_store_end((HAL_STORE_READ(S->base) == CTL_STORE_MARK) ? CTL_LOAD_OK : CTL_STORE_FAILED);
        break;
    }
}

/* a slot's header into ctl_store.hdr -> CTL_LOAD_OK (*len: the program's length) | empty | damaged */
static uint8_t ctl_store_header(uint16_t base, uint16_t *len)
{
    ctl_store_t *S = &ctl_store;
    uint16_t i, nl;
    if (HAL_STORE_READ(base) != CTL_STORE_MARK) return CTL_STORE_EMPTY;
    for (i = 0; i < 3u; i++) S->hdr[i] = HAL_STORE_READ((uint16_t)(base + 1u + i));
    *len = (uint16_t)((uint16_t)S->hdr[0] | ((uint16_t)S->hdr[1] << 8));
    nl = S->hdr[2];
    if (nl > (uint16_t)CTL_STORE_NAME_MAX || *len < (uint16_t)(CTL_VM_HEADER + 4u) || *len > (uint16_t)CTL_VM_MAX_IMAGE
        || 8UL + nl + *len > (unsigned long)CTL_STORE_SLOT_BYTES) return CTL_STORE_DAMAGED;
    for (i = 0; i < nl + 4u; i++) S->hdr[3u + i] = HAL_STORE_READ((uint16_t)(base + 4u + i));
    if (ctl_vm_u32(S->hdr + 3u + nl) != ctl_vm_crc(S->hdr, (uint16_t)(3u + nl))) return CTL_STORE_DAMAGED;
    S->hn = (uint16_t)(7u + nl);
    return CTL_LOAD_OK;
}

/* run what `slot` holds. Writes nothing. The running program is replaced only if everything read checks.
 * -> CTL_LOAD_OK (the kept name is in ctl_store.hdr + 3, hdr[2] bytes) | why not */
static uint8_t ctl_store_select(uint8_t has_slot, int64_t slot)
{
    ctl_load_t *L = &ctl_app.load;
    uint16_t base, len = 0, i;
    uint8_t r;
    if (ctl_store.phase) return CTL_STORE_BUSY;
    if (!has_slot || slot < 0 || slot >= (int64_t)CTL_STORE_SLOTS) return CTL_STORE_NO_SLOT;
    if (ctl_app.enable && ctl_app.source == CTL_APP_SRC_PROGRAM) return CTL_LOAD_BUSY;      /* it is the one running */
    base = (uint16_t)((uint16_t)slot * (uint16_t)CTL_STORE_SLOT_BYTES);
    r = ctl_store_header(base, &len);
    if (r != CTL_LOAD_OK) return r;
    (void)ctl_load_begin(L, len);
    for (i = 0; i < len; i++) L->staging[i] = HAL_STORE_READ((uint16_t)(base + 1u + ctl_store.hn + i));
    L->got = len;
    r = ctl_app_commit();
    if (r != CTL_LOAD_OK) {
        L->total = 0; L->got = 0;
        if (r == CTL_LOAD_PROGRAM) r = CTL_STORE_DAMAGED;       /* it was checked before it was kept: it has changed since */
    }
    return r;
}

/* what does `slot` hold? -> CTL_LOAD_OK (*len, *rev; the name in ctl_store.hdr + 3) | empty | damaged | ... */
static uint8_t ctl_store_ask(uint8_t has_slot, int64_t slot, uint16_t *len, uint16_t *rev)
{
    uint16_t base;
    uint8_t r;
    if (ctl_store.phase) return CTL_STORE_BUSY;
    if (!has_slot || slot < 0 || slot >= (int64_t)CTL_STORE_SLOTS) return CTL_STORE_NO_SLOT;
    base = (uint16_t)((uint16_t)slot * (uint16_t)CTL_STORE_SLOT_BYTES);
    r = ctl_store_header(base, len);
    if (r != CTL_LOAD_OK) return r;
    base = (uint16_t)(base + 1u + ctl_store.hn + 16u);          /* the program's header holds its design's revision */
    *rev = (uint16_t)((uint16_t)HAL_STORE_READ(base) | ((uint16_t)HAL_STORE_READ((uint16_t)(base + 1u)) << 8));
    return CTL_LOAD_OK;
}

#endif /* CTL_STORE_H */
