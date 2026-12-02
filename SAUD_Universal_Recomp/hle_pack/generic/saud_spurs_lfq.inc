/* ---------------------------------------------------------------------------------------------------------------
 * saud_spurs_lfq.inc -- SAUD generic HLE: SPURS LFQueue PPU side (any title). Always compiled into the project
 * (saud.autoconv project stage, hle_pack/generic/), registered BEFORE the optional SAUD HLE pack, so a title that also
 * uses the pack keeps the pack's (Strikeforce-proven) handlers for the same NIDs.
 *
 * Clean-room from the public CellSyncLFQueue / CellSpursLFQueue guest layout (one 128-byte, 128-aligned big-endian
 * line). No RPCS3/GPL code. NIDs checked against the name hash (SHA-1 of name + suffix, first 4 bytes little-endian):
 *
 * Name                                 | NID        | Here
 * _cellSpursLFQueueInitialize          | 0x011EE38B | SDK line layout (paired with PushBody: the runtime's own
 *                                      |            | initializer writes depth at +0x0C = push1.m_h7/m_h8, so a fresh
 *                                      |            | queue looks FULL to an SDK-protocol producer)
 * _cellSpursLFQueuePushBody            | 0x8A85674D | s32 (CellSpursLFQueue* q, const void* buffer, u32 isBlocking)
 *                                      |            | copy one element, advance push1 reserve+complete, wake the head
 *                                      |            | waiter of push2 (token = (wid << 8) | task)
 * cellSpursLFQueueDetachLv2EventQueue  | 0x73E06F91 | s32 (CellSpursLFQueue* q): clears the attached event queue id
 *                                      |            | (m_eq_id, +0x7C); Attach is a no-op in the runtime, so this
 *                                      |            | mostly validates and returns CELL_OK
 *
 * Line layout: 0x00 pop1 (h1..h4), 0x08 push1 (h5..h8), 0x10 size, 0x14 depth, 0x18 buffer (u64, bit 0 = ANY2ANY),
 * 0x20 bs[4], 0x24 direction, 0x28 v1, 0x2C init, 0x30 push2 (pack + hs1[15]), 0x50 pop2, 0x70 eaSignal (u64),
 * 0x78 v2, 0x7C eq_id. Direction: 0 SPU2SPU, 1 SPU2PPU, 2 PPU2SPU, 3 ANY2ANY.
 * Error codes are the CELL_SPURS_TASK_ERROR_* set (0x804109xx).
 *
 * Limits (honest): one serialized PPU producer per process (reserve and complete advance together); a blocking push
 * waits by sleeping, not on an lv2 event queue. PopBody (0x35DAE22B) is not implemented here.
 * Off switch: SAUD_LFQ_GENERIC_OFF=1 (registers nothing; the runtime's own behaviour comes back).
 * -------------------------------------------------------------------------------------------------------------*/
#include <atomic>
#include <mutex>
#include <thread>
#include <chrono>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include "ppu_context.h"
extern "C" uint8_t* vm_base;
extern "C" void spu_lockline_lock(void);
extern "C" void spu_lockline_unlock(void);
extern "C" void spu_coh_notify_write(uint32_t ea);
extern "C" void spu_taskset_signal_task(uint32_t taskset_ea, uint32_t taskId);
extern "C" void ps3_hle_register_ctx(uint32_t nid, const char* name, void (*fn)(ppu_context*));

namespace saud_lfq {
static const uint32_t E_AGAIN = 0x80410901u, E_INVAL = 0x80410902u, E_PERM = 0x80410909u,
                      E_STAT = 0x8041090Fu, E_ALIGN = 0x80410910u, E_NULL = 0x80410911u;
static inline uint8_t* P(uint32_t ea) { return vm_base + ea; }
static inline uint16_t r16(uint32_t ea) { const uint8_t* p = P(ea); return (uint16_t)((p[0] << 8) | p[1]); }
static inline uint32_t r32(uint32_t ea) { const uint8_t* p = P(ea); return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) | ((uint32_t)p[2] << 8) | p[3]; }
static inline void w16(uint32_t ea, uint16_t v) { uint8_t* p = P(ea); p[0] = (uint8_t)(v >> 8); p[1] = (uint8_t)v; }
static inline void w32(uint32_t ea, uint32_t v) { uint8_t* p = P(ea); p[0] = (uint8_t)(v >> 24); p[1] = (uint8_t)(v >> 16); p[2] = (uint8_t)(v >> 8); p[3] = (uint8_t)v; }
static inline void w64(uint32_t ea, uint64_t v) { w32(ea, (uint32_t)(v >> 32)); w32(ea + 4, (uint32_t)v); }
static std::mutex g_push_mu;
static std::atomic<unsigned> g_log_init{0}, g_log_push{0}, g_log_full{0}, g_log_detach{0};

/* s32 _cellSpursLFQueueInitialize(void* tasksetOrSpurs, CellSpursLFQueue* q, const void* buffer, u32 size,
 *                                 u32 depth, u32 direction) */
static void hle_init(ppu_context* ctx)
{
    const uint32_t owner = (uint32_t)ctx->gpr[3], q = (uint32_t)ctx->gpr[4], buf = (uint32_t)ctx->gpr[5];
    const uint32_t size = (uint32_t)ctx->gpr[6], depth = (uint32_t)ctx->gpr[7], dir = (uint32_t)ctx->gpr[8];
    uint32_t rc = 0;
    if (!q || (size && !buf)) rc = E_NULL;
    else if ((size && (size > 0x4000 || (size & 15))) || !depth || depth > 0x7FFF || dir > 3) rc = E_INVAL;
    else if ((q & 127) || (buf & 15)) rc = E_ALIGN;
    else {
        spu_lockline_lock();
        const uint32_t init = r32(q + 0x2C);
        if (init == 2) {                                   /* already constructed: same parameters only */
            if (r32(q + 0x10) != size || r32(q + 0x14) != depth || (r32(q + 0x1C) & ~1u) != buf) rc = E_INVAL;
        } else if (init != 0) {
            rc = E_STAT;
        } else {
            memset(P(q), 0, 128);
            w32(q + 0x10, size);
            w32(q + 0x14, depth);
            w64(q + 0x18, (uint64_t)buf | (dir == 3 ? 1u : 0u));
            w32(q + 0x20, 0xFFFFFFFFu);                    /* bs[4] = -1 */
            w32(q + 0x24, dir);
            w32(q + 0x28, dir == 3 ? 0xFFFFFFFFu : 0u);    /* v1 */
            if (dir == 3) { w16(q + 0x30, 0xFFFF); w16(q + 0x50, 0xFFFF); }
            w64(q + 0x70, (uint64_t)owner);                /* eaSignal = taskset (or spurs | 1) */
        }
        spu_coh_notify_write(q);
        spu_lockline_unlock();
    }
    if (g_log_init++ < 16)
        fprintf(stderr, "[saud-lfq] init owner=0x%08X q=0x%08X buf=0x%08X size=%u depth=%u dir=%u -> 0x%08X\n",
                owner, q, buf, size, depth, dir, rc);
    ctx->gpr[3] = rc;
}

/* s32 _cellSpursLFQueuePushBody(CellSpursLFQueue* q, const void* buffer, u32 isBlocking) */
static void hle_push(ppu_context* ctx)
{
    const uint32_t q = (uint32_t)ctx->gpr[3], src = (uint32_t)ctx->gpr[4], blocking = (uint32_t)ctx->gpr[5];
    if (!q || !src) { ctx->gpr[3] = E_NULL; return; }
    if (q & 127) { ctx->gpr[3] = E_ALIGN; return; }
    uint32_t rc = 0, slot = 0, dest = 0;
    for (unsigned spins = 0;; spins++) {
        uint32_t sig_ts = 0, sig_task = 0xFFFFFFFFu;
        {
            std::lock_guard<std::mutex> g(g_push_mu);
            spu_lockline_lock();
            const uint32_t dir = r32(q + 0x24), size = r32(q + 0x10), depth = r32(q + 0x14);
            const uint32_t buf = r32(q + 0x1C) & ~1u, ring = 2 * depth;
            if (dir != 2 && dir != 3) rc = E_PERM;         /* only PPU2SPU / ANY2ANY queues take a PPU push */
            else if (!depth || !size || !buf) rc = E_STAT;
            else {
                const uint32_t h1 = r16(q + 0x00), h8 = r16(q + 0x0E);
                const uint32_t used = (h8 + ring - h1) % ring;
                if (used >= depth) rc = E_AGAIN;
                else {
                    slot = h8;
                    dest = buf + size * (slot >= depth ? slot - depth : slot);
                    memcpy(P(dest), P(src), size);
                    std::atomic_thread_fence(std::memory_order_seq_cst);
                    const uint16_t next = (uint16_t)(slot + 1 >= ring ? 0 : slot + 1);
                    w16(q + 0x0E, next);                   /* push1.m_h8: reserved  */
                    w16(q + 0x08, next);                   /* push1.m_h5: completed (published before the wake) */
                    rc = 0;
                    /* wake the HEAD waiter only: push2.pack (q+0x30) = 5-bit waiter ring (head bits 10..14, tail
                     * bits 0..4), hs1[15] (q+0x32) = waiter tokens (wid << 8) | task. eaSignal (q+0x70) is the taskset,
                     * or the CellSpurs instance with bit 0 set: then the taskset is wklInfo1[wid].arg (+0xB00 + wid*0x20,
                     * low word at +0xC). Token 0 is a valid WID0/task0 token. */
                    const uint16_t pack = r16(q + 0x30);
                    const uint32_t head = (pack >> 10) & 0x1F, tail = pack & 0x1F;
                    if (pack != 0xFFFF && head != tail) {
                        const uint32_t idx = head >= 15 ? head - 15 : head;
                        const uint16_t hs = r16(q + 0x32 + 2 * idx);
                        sig_task = hs & 0xFFu;
                        sig_ts = r32(q + 0x74);
                        if ((sig_ts & 1u) && (hs >> 8) < 16) sig_ts = r32((sig_ts & ~1u) + 0xB00u + (uint32_t)(hs >> 8) * 0x20u + 0xCu);
                        else if (sig_ts & 1u) sig_ts = 0;      /* wid out of range: no guessed target */
                        const uint16_t nh = (uint16_t)(head == 0x1D ? 0 : (head + 1) << 10);
                        w16(q + 0x30, (uint16_t)((pack & 0x83FF) | nh));
                    }
                }
            }
            if (rc == 0) { spu_coh_notify_write(dest); spu_coh_notify_write(q); }   /* notify under the lock */
            spu_lockline_unlock();
        }
        if (rc == 0 && sig_ts && sig_task < 128) spu_taskset_signal_task(sig_ts, sig_task);
        if (rc == E_AGAIN && blocking) {
            if (g_log_full++ < 4) fprintf(stderr, "[saud-lfq] push q=0x%08X full, blocking wait\n", q);
            std::this_thread::sleep_for(std::chrono::microseconds(spins < 64 ? 0 : 200));
            continue;
        }
        break;
    }
    if (g_log_push++ < 24)
        fprintf(stderr, "[saud-lfq] push q=0x%08X src=0x%08X blk=%u slot=%u dest=0x%08X -> 0x%08X\n",
                q, src, blocking, slot, dest, rc);
    ctx->gpr[3] = rc;
}

/* s32 cellSpursLFQueueDetachLv2EventQueue(CellSpursLFQueue* q) */
static void hle_detach(ppu_context* ctx)
{
    const uint32_t q = (uint32_t)ctx->gpr[3];
    uint32_t rc = 0;
    if (!q) rc = E_NULL;
    else if (q & 127) rc = E_ALIGN;
    else {
        spu_lockline_lock();
        w32(q + 0x7C, 0);                                  /* m_eq_id: no event queue attached any more */
        spu_coh_notify_write(q);
        spu_lockline_unlock();
    }
    if (g_log_detach++ < 8) fprintf(stderr, "[saud-lfq] detach q=0x%08X -> 0x%08X\n", q, rc);
    ctx->gpr[3] = rc;
}
} /* namespace saud_lfq */

static void saud_register_generic_lfq(void)
{
    { const char* e = getenv("SAUD_LFQ_GENERIC_OFF"); if (e && e[0] == '1') return; }
    ps3_hle_register_ctx(0x011EE38Bu, "_cellSpursLFQueueInitialize[saud-generic]", saud_lfq::hle_init);
    ps3_hle_register_ctx(0x8A85674Du, "_cellSpursLFQueuePushBody[saud-generic]", saud_lfq::hle_push);
    ps3_hle_register_ctx(0x73E06F91u, "cellSpursLFQueueDetachLv2EventQueue[saud-generic]", saud_lfq::hle_detach);
}
