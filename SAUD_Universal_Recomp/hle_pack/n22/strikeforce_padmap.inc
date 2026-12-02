/* Strikeforce port: editable button remap on top of the SDK cellPad HLE.
 *
 * The SDK backend already reads an Xbox/XInput pad (and a keyboard fallback on
 * port 0) and converts it by PHYSICAL POSITION: A=Cross B=Circle X=Square
 * Y=Triangle LB/RB=L1/R1 LT/RT=L2/R2 Back=Select Start=Start LS/RS click=L3/R3,
 * D-pad=D-pad. This wrapper (cellPadGetData, NID 0x8B72CDA1) optionally
 * re-routes those positions to other PS3 buttons, from a text file:
 *
 *   SF_PADMAP=<path to pad_map.ini>      (unset or missing file = no remap)
 *   lines:  <XBOX_NAME> = <PS3_NAME>      e.g.  B = CROSS
 *   XBOX names: A B X Y LB RB LT RT BACK START LS RS UP DOWN LEFT RIGHT
 *   PS3 names : CROSS CIRCLE SQUARE TRIANGLE L1 R1 L2 R2 SELECT START L3 R3
 *               UP DOWN LEFT RIGHT NONE
 * Pressure bytes move with their button. Sticks are not touched. The file is
 * read once at the first poll; '#' or ';' starts a comment. */
extern "C" s32 cellPadGetData(u32 port_no, void* data_guest);
namespace sf_pad {
using sf_lfq::r16; using sf_lfq::w16;
struct B { const char* xb; const char* ps; uint16_t bit; int press; };
/* index = physical position; bit = CELL_PAD_CTRL_* the SDK reports for it */
static const B k_pos[16] = {
    {"A","CROSS",1u<<14,14}, {"B","CIRCLE",1u<<13,13}, {"X","SQUARE",1u<<15,15}, {"Y","TRIANGLE",1u<<12,12},
    {"LB","L1",1u<<10,16},   {"RB","R1",1u<<11,17},    {"LT","L2",1u<<8,18},     {"RT","R2",1u<<9,19},
    {"BACK","SELECT",1u<<0,-1}, {"START","START",1u<<3,-1}, {"LS","L3",1u<<1,-1}, {"RS","R3",1u<<2,-1},
    {"UP","UP",1u<<4,10}, {"DOWN","DOWN",1u<<6,11}, {"LEFT","LEFT",1u<<7,9}, {"RIGHT","RIGHT",1u<<5,8},
};
static int s_dst[16];      /* destination position index per source, -1 = NONE */
static int s_active = -1;  /* -1 not loaded, 0 identity, 1 remap */
static int find_xb(const char* s) { for (int i = 0; i < 16; i++) if (!_stricmp(s, k_pos[i].xb)) return i; return -2; }
static int find_ps(const char* s) { if (!_stricmp(s, "NONE")) return -1; for (int i = 0; i < 16; i++) if (!_stricmp(s, k_pos[i].ps)) return i; return -2; }
static void load(void)
{
    for (int i = 0; i < 16; i++) s_dst[i] = i;
    s_active = 0;
    const char* path = getenv("SF_PADMAP");
    if (!path || !*path) { fprintf(stderr, "[sf-pad] no SF_PADMAP: physical-position layout\n"); return; }
    FILE* f = fopen(path, "r");
    if (!f) { fprintf(stderr, "[sf-pad] cannot open %s: physical-position layout\n", path); return; }
    char ln[256]; int n = 0;
    while (fgets(ln, sizeof ln, f)) {
        char* c = strpbrk(ln, "#;\r\n"); if (c) *c = 0;
        char a[32] = {0}, b[32] = {0};
        if (sscanf(ln, " %31[A-Za-z0-9] = %31[A-Za-z0-9]", a, b) != 2) continue;
        int si = find_xb(a), di = find_ps(b);
        if (si < 0 || di < -1) { fprintf(stderr, "[sf-pad] ignored line: %s = %s\n", a, b); continue; }
        s_dst[si] = di; n++;
    }
    fclose(f);
    for (int i = 0; i < 16; i++) if (s_dst[i] != i) s_active = 1;
    fprintf(stderr, "[sf-pad] %s: %d entries, %s\n", path, n, s_active ? "REMAP active" : "identity (physical positions)");
    for (int i = 0; i < 16 && s_active; i++)
        if (s_dst[i] != i) fprintf(stderr, "[sf-pad]   %s -> %s\n", k_pos[i].xb, s_dst[i] < 0 ? "NONE" : k_pos[s_dst[i]].ps);
}
static void hle_get_data(ppu_context* ctx)
{
    const uint32_t port = (uint32_t)ctx->gpr[3], ea = (uint32_t)ctx->gpr[4];
    s32 rc = cellPadGetData(port, (void*)(uintptr_t)ea);
    ctx->gpr[3] = (uint32_t)rc;
    if (s_active < 0) load();
    if (rc != 0 || !ea || s_active != 1) return;
    if ((int32_t)sf_lfq::r32(ea) <= 0) return;                 /* len 0: no new data */
    const uint32_t btn = ea + 4;                               /* u16 button[64], big-endian */
    const uint16_t in = (uint16_t)((r16(btn + 2 * 2) & 0xFF) | ((r16(btn + 3 * 2) & 0xFF) << 8));
    uint16_t pin[24]; for (int k = 0; k < 24; k++) pin[k] = r16(btn + 2 * k);
    uint16_t out = 0; uint16_t pout[24]; memcpy(pout, pin, sizeof pout);
    for (int i = 0; i < 16; i++) if (k_pos[i].press >= 0) pout[k_pos[i].press] = 0;
    for (int i = 0; i < 16; i++) {
        const int d = s_dst[i];
        if (d < 0) continue;
        if (in & k_pos[i].bit) out |= k_pos[d].bit;
        if (k_pos[d].press >= 0) {
            const uint16_t v = k_pos[i].press >= 0 ? pin[k_pos[i].press] : (uint16_t)((in & k_pos[i].bit) ? 255 : 0);
            if (v > pout[k_pos[d].press]) pout[k_pos[d].press] = v;
        }
    }
    w16(btn + 2 * 2, (uint16_t)(out & 0xFF));
    w16(btn + 3 * 2, (uint16_t)(out >> 8));
    for (int k = 8; k < 20; k++) w16(btn + 2 * k, pout[k]);
}
} /* namespace sf_pad */
static void sf_register_pad_overrides(void)
{
    ps3_hle_register_ctx(0x8B72CDA1u, "cellPadGetData[sf-pad]", sf_pad::hle_get_data);
}
