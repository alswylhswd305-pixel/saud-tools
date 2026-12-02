/* Strikeforce port: cellSysCacheMount (NID 0x1E7BFF94) with real PS3/RPCS3
 * semantics. The SDK always returns CELL_SYSCACHE_RET_OK_CLEARED (0) even when
 * the hdd1 cache already holds the previous session's files, so on a second
 * boot the title thinks the cache is empty while its files are there, and the
 * title screen/menus draw only the sky background.
 *   - cache dir non-empty and the last session ended cleanly -> RELAYED (1)
 *   - last session did not end cleanly (marker file left behind, as RPCS3's
 *     corruption indicator) -> the old dir is MOVED aside to
 *     <id>_stale_<yyyymmdd-hhmmss> (nothing deleted), a fresh one is used,
 *     CLEARED (0).
 * The marker is created at mount and removed at normal process exit. */
#ifdef _WIN32
#include <direct.h>
#include <io.h>
#endif
extern "C" s32 cellSysCacheMount(char* param);
namespace sf_cache {
static char s_marker[600];
static void remove_marker(void) { if (s_marker[0]) remove(s_marker); }
static int dir_has_files(const char* dir)
{
#ifdef _WIN32
    char pat[600]; snprintf(pat, sizeof pat, "%s\\*", dir);
    struct _finddata_t fd; intptr_t h = _findfirst(pat, &fd); if (h == -1) return 0;
    int any = 0;
    do { if (strcmp(fd.name, ".") && strcmp(fd.name, "..") && strcmp(fd.name, "_sf_session_incomplete")) { any = 1; break; } } while (_findnext(h, &fd) == 0);
    _findclose(h); return any;
#else
    return 0;
#endif
}
static void hle_mount(ppu_context* ctx)
{
    const uint32_t ea = (uint32_t)ctx->gpr[3];
    char id[33] = {0};
    if (ea) for (int i = 0; i < 32; i++) id[i] = (char)vm_base[ea + i];
    const char* root = getenv("PS3_HDD1_ROOT");
    int relayed = 0;
    if (root && *root && id[0]) {
        char dir[512]; snprintf(dir, sizeof dir, "%s\\cache\\%s", root, id);
        snprintf(s_marker, sizeof s_marker, "%s\\_sf_session_incomplete", dir);
        FILE* m = fopen(s_marker, "rb");
        if (m) {
            fclose(m);
            time_t t = time(NULL); struct tm lt; localtime_s(&lt, &t);
            char stale[600]; snprintf(stale, sizeof stale, "%s_stale_%04d%02d%02d-%02d%02d%02d", dir,
                                      lt.tm_year + 1900, lt.tm_mon + 1, lt.tm_mday, lt.tm_hour, lt.tm_min, lt.tm_sec);
            int rc = rename(dir, stale);
            fprintf(stderr, "[sf-cache] previous session did not end cleanly: moved %s -> %s (rc=%d)\n", dir, stale, rc);
        } else if (dir_has_files(dir)) {
            relayed = 1;
        }
    }
    s32 rc = cellSysCacheMount((char*)(uintptr_t)ea);
    if (root && *root && id[0]) {
        FILE* m = fopen(s_marker, "wb"); if (m) fclose(m);
        static int once = 0; if (!once++) atexit(remove_marker);
    }
    if (rc == 0 && relayed) rc = 1;   /* CELL_SYSCACHE_RET_OK_RELAYED */
    fprintf(stderr, "[sf-cache] SysCacheMount('%s') -> %d (%s)\n", id, rc, rc == 1 ? "RELAYED: existing cache reused" : "CLEARED: fresh cache");
    ctx->gpr[3] = (uint32_t)rc;
}
} /* namespace sf_cache */
static void sf_register_syscache_overrides(void)
{
    ps3_hle_register_ctx(0x1E7BFF94u, "cellSysCacheMount[sf-cache]", sf_cache::hle_mount);
}
