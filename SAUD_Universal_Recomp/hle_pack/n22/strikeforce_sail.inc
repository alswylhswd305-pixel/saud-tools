/* Strikeforce port: cellSail player/adapters Finalize (were unresolved, so the
 * 4-entry player table never freed and the movie before the first stage hung). */
extern "C" s32 cellSailPlayerFinalize(u32 pSelf);
extern "C" s32 cellSailSoundAdapterFinalize(u32 pSelf);
extern "C" s32 cellSailGraphicsAdapterFinalize(u32 pSelf);
namespace sf_sail {
static void hle_player_fin(ppu_context* ctx) { ctx->gpr[3] = (uint32_t)cellSailPlayerFinalize((u32)ctx->gpr[3]); }
static void hle_snd_fin(ppu_context* ctx)    { ctx->gpr[3] = (uint32_t)cellSailSoundAdapterFinalize((u32)ctx->gpr[3]); }
static void hle_gfx_fin(ppu_context* ctx)    { ctx->gpr[3] = (uint32_t)cellSailGraphicsAdapterFinalize((u32)ctx->gpr[3]); }
}
static void sf_register_sail_overrides(void)
{
    ps3_hle_register_ctx(0x18B4629Du, "cellSailPlayerFinalize[sf]", sf_sail::hle_player_fin);
    ps3_hle_register_ctx(0xD1462438u, "cellSailSoundAdapterFinalize[sf]", sf_sail::hle_snd_fin);
    ps3_hle_register_ctx(0x76488BB1u, "cellSailGraphicsAdapterFinalize[sf]", sf_sail::hle_gfx_fin);
}
