/* Strikeforce port: cellKbRead / cellKbGetConfiguration were unresolved and
 * faked CELL_OK without writing their output struct, so the title read stack
 * garbage as keyboard data. Report "no keys" and a US-101 configuration. */
namespace sf_kb {
using sf_lfq::w16;
static inline void w32(uint32_t ea, uint32_t v) { w16(ea, (uint16_t)(v >> 16)); w16(ea + 2, (uint16_t)v); }
static void hle_read(ppu_context* ctx)       /* (port, CellKbData*{led,mkey,len,keycode[62]}) */
{
    const uint32_t d = (uint32_t)ctx->gpr[4];
    if (!d) { ctx->gpr[3] = 0x80121004u; return; }   /* CELL_KB_ERROR_INVALID_PARAMETER */
    w32(d + 0, 0); w32(d + 4, 0); w32(d + 8, 0);
    ctx->gpr[3] = 0;
}
static void hle_get_config(ppu_context* ctx) /* (port, CellKbConfig*{arrange,read_mode,code_type}) */
{
    const uint32_t c = (uint32_t)ctx->gpr[4];
    if (!c) { ctx->gpr[3] = 0x80121004u; return; }
    w32(c + 0, 1); w32(c + 4, 0); w32(c + 8, 0);
    ctx->gpr[3] = 0;
}
} /* namespace sf_kb */
static void sf_register_kb_overrides(void)
{
    ps3_hle_register_ctx(0xFF0A21B7u, "cellKbRead[sf-kb]", sf_kb::hle_read);
    ps3_hle_register_ctx(0x1F71ECBEu, "cellKbGetConfiguration[sf-kb]", sf_kb::hle_get_config);
}
