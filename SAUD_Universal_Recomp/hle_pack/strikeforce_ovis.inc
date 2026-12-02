/* Strikeforce port: cellOvis (SPU overlay support) with the real semantics.
 *
 * KSG2PS3SPUCloth.elf (SPU image fp=0x357AF568F39B68C1, the "image 375200614"
 * that could not be lifted) carries two code overlays, sec_cloth and
 * sec_ponytail, both linked at LS 0x3080 with p_paddr 0x40000 / 0x47600.
 * Its libovis overlay loader DMAs an overlay from
 *     EA = ea_ovly_table + (p_paddr - 0x40000)
 * (constant -0x40000 at LS 0x17620, base = task argument = ea_ovly_table).
 * So the PPU side must fill ea_ovly_table with every PT_LOAD whose
 * p_paddr >= 0x40000, at offset p_paddr - 0x40000, and the table size is the
 * end of the highest such segment minus 0x40000.
 *
 * cellOvisInitializeOverlayTable (0xA876C911) was UNRESOLVED (faked CELL_OK,
 * table left empty -> cloth/ponytail code DMA'd as zeros), and the SDK's
 * cellOvisGetOverlayTableSize (0x82F294B2) has the wrong prototype and returns
 * 0. The game builds the cloth task on stage load, right before Now Loading
 * stalls. */
namespace sf_ovis {
static uint32_t be32(uint32_t ea) { return ((uint32_t)vm_base[ea] << 24) | ((uint32_t)vm_base[ea + 1] << 16) | ((uint32_t)vm_base[ea + 2] << 8) | vm_base[ea + 3]; }
static uint16_t be16(uint32_t ea) { return (uint16_t)((vm_base[ea] << 8) | vm_base[ea + 1]); }
static int is_spu_elf(uint32_t elf)
{
    return elf && vm_base[elf] == 0x7F && vm_base[elf + 1] == 'E' && vm_base[elf + 2] == 'L' &&
           vm_base[elf + 3] == 'F' && vm_base[elf + 4] == 1 && vm_base[elf + 5] == 2 && be16(elf + 0x12) == 0x17;
}
/* Walk overlay PT_LOADs; copy them to table if table != 0. Returns size. */
static uint32_t walk(uint32_t elf, uint32_t table, int* nseg)
{
    const uint32_t phoff = be32(elf + 0x1C);
    const uint16_t phent = be16(elf + 0x2A), phnum = be16(elf + 0x2C);
    uint32_t end = 0; int n = 0;
    for (unsigned i = 0; i < phnum; i++) {
        const uint32_t ph = elf + phoff + i * phent;
        const uint32_t type = be32(ph), off = be32(ph + 4), vaddr = be32(ph + 8), paddr = be32(ph + 0xC);
        const uint32_t filesz = be32(ph + 0x10), memsz = be32(ph + 0x14);
        if (type != 1 || paddr < 0x40000u) continue;
        const uint32_t rel = paddr - 0x40000u;
        if (rel + memsz > end) end = rel + memsz;
        if (table) {
            memcpy(vm_base + table + rel, vm_base + elf + off, filesz);
            if (memsz > filesz) memset(vm_base + table + rel + filesz, 0, memsz - filesz);
            fprintf(stderr, "[sf-ovis]   overlay seg %u: lsa=0x%05X size=0x%X paddr=0x%X <- elf+0x%X -> table+0x%X\n",
                    i, vaddr, filesz, paddr, off, rel);
        }
        n++;
    }
    if (nseg) *nseg = n;
    return end;
}
static void hle_get_size(ppu_context* ctx)
{
    const uint32_t elf = (uint32_t)ctx->gpr[3];
    if (!is_spu_elf(elf)) { ctx->gpr[3] = 0x80410402u; return; }   /* CELL_OVIS_ERROR_INVAL */
    int n = 0; const uint32_t sz = walk(elf, 0, &n);
    fprintf(stderr, "[sf-ovis] GetOverlayTableSize(elf=0x%08X) -> 0x%X (%d overlay segs)\n", elf, sz, n);
    ctx->gpr[3] = sz;
}
static void hle_init_table(ppu_context* ctx)
{
    const uint32_t table = (uint32_t)ctx->gpr[3], elf = (uint32_t)ctx->gpr[4];
    if (!table || !is_spu_elf(elf)) { ctx->gpr[3] = 0x80410402u; return; }
    if (table & 0xF) { ctx->gpr[3] = 0x80410410u; return; }          /* CELL_OVIS_ERROR_ALIGN */
    fprintf(stderr, "[sf-ovis] InitializeOverlayTable(table=0x%08X, elf=0x%08X)\n", table, elf);
    int n = 0; const uint32_t sz = walk(elf, table, &n);
    fprintf(stderr, "[sf-ovis]   filled 0x%X bytes, %d overlay segs\n", sz, n);
    ctx->gpr[3] = 0;
}
} /* namespace sf_ovis */
static void sf_register_ovis_overrides(void)
{
    ps3_hle_register_ctx(0x82F294B2u, "cellOvisGetOverlayTableSize[sf-ovis]", sf_ovis::hle_get_size);
    ps3_hle_register_ctx(0xA876C911u, "cellOvisInitializeOverlayTable[sf-ovis]", sf_ovis::hle_init_table);
}
