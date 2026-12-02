/* Strikeforce port: on-screen keyboard (cellOskDialog) that actually finishes.
 *
 * The SDK stub returns CELL_OSK_ERROR_NOT_INITIALIZED from LoadAsync unless the
 * non-PS3 function cellOskDialogInit was called first, and it never sends the
 * sysutil LOADED/FINISHED/UNLOADED events. Strikeforce opens the OSK after
 * "Select Character" (to name the save/character) and then waits forever on
 * the sky background. This override answers the dialog at once with a name:
 *   SF_OSK_TEXT=<ascii>   or OSK_AUTO_TEXT (default: the dialog's initial text, else "Saud")
 * and delivers LOADED + FINISHED (then UNLOADED on UnloadAsync) through the
 * guest's own cellSysutilCheckCallback, as a real PS3 does. */
extern "C" void cellSysutilQueueEvent(int slot, u32 status, u32 param);
namespace sf_osk {
using sf_lfq::r16; using sf_lfq::w16; using sf_lfq::r32;
static inline void w32(uint32_t ea, uint32_t v) { w16(ea, (uint16_t)(v >> 16)); w16(ea + 2, (uint16_t)v); }
static uint16_t s_text[513]; static uint32_t s_len = 0; static int s_loaded = 0;
static void queue_all(u32 status) { for (int slot = 0; slot < 4; slot++) cellSysutilQueueEvent(slot, status, 0); }
static void hle_load(ppu_context* ctx)
{
    const uint32_t info = (uint32_t)ctx->gpr[5];
    if (s_loaded) { ctx->gpr[3] = 0x8002B305u; return; }
    uint32_t init = info ? r32(info + 4) : 0, limit = info ? r32(info + 8) : 0;
    if (limit == 0 || limit > 512) limit = 512;
    s_len = 0;
    const char* e = getenv("SF_OSK_TEXT"); if (!e || !*e) e = getenv("OSK_AUTO_TEXT");
    if (e && *e) { while (e[s_len] && s_len < limit) { s_text[s_len] = (uint8_t)e[s_len]; s_len++; } }
    else if (init) { while (s_len < limit) { uint16_t c = r16(init + 2 * s_len); if (!c) break; s_text[s_len++] = c; } }
    if (s_len == 0) { const char* d = "Saud"; while (d[s_len] && s_len < limit) { s_text[s_len] = (uint8_t)d[s_len]; s_len++; } }
    s_text[s_len] = 0; s_loaded = 1;
    char a[64]; uint32_t i; for (i = 0; i < s_len && i < 63; i++) a[i] = s_text[i] < 128 ? (char)s_text[i] : '?'; a[i] = 0;
    fprintf(stderr, "[sf-osk] LoadAsync info=0x%08X limit=%u -> answering \"%s\" (LOADED+FINISHED queued)\n", info, limit, a);
    queue_all(0x0502); queue_all(0x0503);
    ctx->gpr[3] = 0;
}
static void write_result(uint32_t res)
{
    if (!res) return;
    w32(res + 0, 0); w32(res + 4, s_len);
    const uint32_t str = r32(res + 8);
    if (str) for (uint32_t i = 0; i <= s_len; i++) w16(str + 2 * i, s_text[i]);
}
static void hle_unload(ppu_context* ctx)
{
    if (!s_loaded) { ctx->gpr[3] = 0x8002B304u; return; }
    write_result((uint32_t)ctx->gpr[3]); s_loaded = 0;
    fprintf(stderr, "[sf-osk] UnloadAsync -> result OK, %u chars (UNLOADED queued)\n", s_len);
    queue_all(0x0504); ctx->gpr[3] = 0;
}
static void hle_get_text(ppu_context* ctx) { write_result((uint32_t)ctx->gpr[3]); ctx->gpr[3] = 0; }
static void hle_abort(ppu_context* ctx)
{
    if (!s_loaded) { ctx->gpr[3] = 0x8002B304u; return; }
    fprintf(stderr, "[sf-osk] Abort\n"); queue_all(0x0503); ctx->gpr[3] = 0;
}
static void hle_ok(ppu_context* ctx) { ctx->gpr[3] = 0; }
} /* namespace sf_osk */
static void sf_register_osk_overrides(void)
{
    ps3_hle_register_ctx(0x7FCFC915u, "cellOskDialogLoadAsync[sf-osk]", sf_osk::hle_load);
    ps3_hle_register_ctx(0x3D1E1931u, "cellOskDialogUnloadAsync[sf-osk]", sf_osk::hle_unload);
    ps3_hle_register_ctx(0x1D99C3EEu, "cellOskDialogGetInputText[sf-osk]", sf_osk::hle_get_text);
    ps3_hle_register_ctx(0xB6D84526u, "cellOskDialogAbort[sf-osk]", sf_osk::hle_abort);
    ps3_hle_register_ctx(0x7F21C918u, "cellOskDialogAddSupportLanguage[sf-osk]", sf_osk::hle_ok);
    ps3_hle_register_ctx(0xB53C54FAu, "cellOskDialogSetKeyLayoutOption[sf-osk]", sf_osk::hle_ok);
    ps3_hle_register_ctx(0x41F20828u, "cellOskDialogDisableDimmer[sf-osk]", sf_osk::hle_ok);
    ps3_hle_register_ctx(0x75370397u, "cellOskDialogExtSetInitialScale[sf-osk]", sf_osk::hle_ok);
    ps3_hle_register_ctx(0xE800F586u, "cellOskDialogExtRegisterForceFinishCallback[sf-osk]", sf_osk::hle_ok);
}
