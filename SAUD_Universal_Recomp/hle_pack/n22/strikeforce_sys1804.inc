/* [sf-1804] Strikeforce port: system functions that were silent (returned 0, did nothing)
 * or unregistered. Own code, written from the PS3 API contracts. Each one has an off switch
 * (=1 -> the old handler stays in charge). Registered FIRST (context handlers are first-match). */
#include <cstdlib>
namespace sf_sys1804 {
static bool off(const char* n) { const char* e = getenv(n); return e && *e && *e != '0'; }
static inline void w32(uint32_t ea, uint32_t v) { v = _byteswap_ulong(v); memcpy(vm_base + ea, &v, 4); }
/* cellAudioOutSetCopyControl(audioOut, control): the SCMS copy-control state of an output.
 * audioOut PRIMARY 0 / SECONDARY 1, control COPY_FREE 0 / COPY_ONCE 1 / COPY_NEVER 2.
 * A PC output has no SCMS bit; the state is validated and kept. */
static uint32_t s_copyctl[2] = {0, 0};
static void h_audio_copyctl(ppu_context* ctx)
{
    const uint32_t out = (uint32_t)ctx->gpr[3], c = (uint32_t)ctx->gpr[4];
    if (out > 1) { ctx->gpr[3] = (uint64_t)(int64_t)(int32_t)0x8002B245u; return; }   /* UNSUPPORTED_AUDIO_OUT */
    if (c > 2)   { ctx->gpr[3] = (uint64_t)(int64_t)(int32_t)0x8002B242u; return; }   /* ILLEGAL_PARAMETER */
    s_copyctl[out] = c;
    fprintf(stderr, "[sf-1804] cellAudioOutSetCopyControl(out=%u, control=%u: %s)\n", out, c, c == 0 ? "copy free" : c == 1 ? "copy once" : "copy never");
    ctx->gpr[3] = 0;
}
/* sceNpBasicRegisterContextSensitiveHandler(commId, handler, arg): keep the handler; it is
 * called only for XMB friend-list context actions, which need a signed-in PSN session. */
static uint32_t s_ctx_comm = 0, s_ctx_handler = 0, s_ctx_arg = 0;
static void h_np_ctx(ppu_context* ctx)
{
    const uint32_t comm = (uint32_t)ctx->gpr[3], fn = (uint32_t)ctx->gpr[4];
    if (!comm || !fn) { ctx->gpr[3] = (uint64_t)(int64_t)(int32_t)0x8002AA03u; return; }   /* INVALID_ARGUMENT */
    s_ctx_comm = comm; s_ctx_handler = fn; s_ctx_arg = (uint32_t)ctx->gpr[5];
    fprintf(stderr, "[sf-1804] sceNpBasicRegisterContextSensitiveHandler comm=0x%08X handler=0x%08X arg=0x%08X (offline: never fires)\n", comm, fn, s_ctx_arg);
    ctx->gpr[3] = 0;
}
/* sceNpBasicGetCustomInvitationEntryCount(count*): invitations arrive as PSN messages; with
 * no PSN session the inbox is empty -> *count = 0. (Was unresolved: count never written.) */
static void h_np_inv_count(ppu_context* ctx)
{
    const uint32_t p = (uint32_t)ctx->gpr[3];
    if (!p) { ctx->gpr[3] = (uint64_t)(int64_t)(int32_t)0x8002AA03u; return; }
    w32(p, 0);
    ctx->gpr[3] = 0;
}
} /* namespace sf_sys1804 */
static void sf_register_sys1804_overrides(void)
{
    using namespace sf_sys1804;
    if (!off("SYS1804_COPYCTL_OFF")) ps3_hle_register_ctx(0xC96E89E9u, "cellAudioOutSetCopyControl[sf1804]", h_audio_copyctl);
    if (!off("SYS1804_NPCTX_OFF"))   ps3_hle_register_ctx(0x4026EAC5u, "sceNpBasicRegisterContextSensitiveHandler[sf1804]", h_np_ctx);
    if (!off("SYS1804_NPINV_OFF"))   ps3_hle_register_ctx(0xA8AFA7D4u, "sceNpBasicGetCustomInvitationEntryCount[sf1804]", h_np_inv_count);
    fprintf(stderr, "[sf-1804] system function overrides registered\n");
}
