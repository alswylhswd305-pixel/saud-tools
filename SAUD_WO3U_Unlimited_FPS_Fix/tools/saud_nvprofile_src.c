/* sf_nvdrs.c -- [2026-12-01] NVIDIA driver profile (DRS) tool for the game's own exe, through nvapi64.dll (the driver's
 * public NVAPI; no SDK needed: functions are looked up by their published interface ids).
 *   sf_nvdrs.exe backup FILE.txt            export every driver profile (restore point; NVIDIA's own text format)
 *   sf_nvdrs.exe find WORD                  list the settings the driver knows whose name contains WORD
 *   sf_nvdrs.exe show EXE                   settings stored in the profile that holds EXE
 *   sf_nvdrs.exe set EXE ID VALUE [PROFILE] set a DWORD setting in EXE's profile (creates "PROFILE" for EXE if none)
 *   sf_nvdrs.exe del EXE ID                 remove the setting again (back to the driver default)
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
typedef unsigned int u32; typedef unsigned short u16; typedef int NvStatus; typedef void* NvH;
#define USTR 2048
typedef struct { u32 version; u16 name[USTR]; u32 id, type, location, isCurrentPredefined, isPredefinedValid;
                 union { u32 u; u16 s[USTR]; struct { u32 len; unsigned char d[4096]; } b; } pre, cur; } NvSetting;
typedef struct { u32 version, isPredefined; u16 appName[USTR], friendly[USTR], launcher[USTR]; } NvApp1;
typedef struct { u32 version; u16 name[USTR]; u32 gpuSupport, isPredefined, numApps, numSettings; } NvProfile;
#define VER(s, v) ((u32)sizeof(s) | ((u32)(v) << 16))
typedef void* (__cdecl *QI_t)(u32);
static QI_t QI;
#define F(T, id) ((T)QI(id))
typedef NvStatus (__cdecl *f0)(void);
typedef NvStatus (__cdecl *fSess)(NvH*);
typedef NvStatus (__cdecl *fS)(NvH);
typedef NvStatus (__cdecl *fSaveFile)(NvH, u16*);
typedef NvStatus (__cdecl *fEnumIds)(u32*, u32*);
typedef NvStatus (__cdecl *fNameFromId)(u32, u16*);
typedef NvStatus (__cdecl *fFindApp)(NvH, u16*, NvH*, NvApp1*);
typedef NvStatus (__cdecl *fCreateProf)(NvH, NvProfile*, NvH*);
typedef NvStatus (__cdecl *fCreateApp)(NvH, NvH, NvApp1*);
typedef NvStatus (__cdecl *fSet)(NvH, NvH, NvSetting*);
typedef NvStatus (__cdecl *fGet)(NvH, NvH, u32, NvSetting*);
typedef NvStatus (__cdecl *fDel)(NvH, NvH, u32);
typedef NvStatus (__cdecl *fEnumSet)(NvH, NvH, u32, u32*, NvSetting*);
typedef NvStatus (__cdecl *fGetProf)(NvH, NvH, NvProfile*);
static void w2u(const char* a, u16* o) { MultiByteToWideChar(CP_UTF8, 0, a, -1, (wchar_t*)o, USTR); }
static void u2a(const u16* w, char* o, int n) { WideCharToMultiByte(CP_UTF8, 0, (const wchar_t*)w, -1, o, n, NULL, NULL); }
static int ci_has(const char* h, const char* n) { for (; *h; h++) { int i = 0; while (n[i] && h[i] && tolower((unsigned char)h[i]) == tolower((unsigned char)n[i])) i++; if (!n[i]) return 1; } return 0; }
#define CHK(x, what) do { NvStatus _r = (x); if (_r) { printf("%s failed: %d\n", what, _r); return 2; } } while (0)

int main(int argc, char** argv)
{
    if (argc < 2) { puts("usage: see source"); return 1; }
    HMODULE m = LoadLibraryA("nvapi64.dll"); if (!m) { puts("nvapi64.dll not found"); return 1; }
    QI = (QI_t)GetProcAddress(m, "nvapi_QueryInterface"); if (!QI) { puts("no nvapi_QueryInterface"); return 1; }
    const u32 ids[] = { 0x0150E828, 0x0694D52E, 0x375DBD6B, 0xDAD9CFF8, 0x2BE25DF8, 0xF020614A, 0xD61CBE6E, 0xEEE566B2, 0xCC176068, 0x4347A9DE, 0x577DD202, 0x73BF8338, 0xE4A26362, 0xAE3039DA, 0x61CD6FD6, 0xFCBC7E14 };
    for (int i = 0; i < (int)(sizeof ids / sizeof ids[0]); i++) if (!QI(ids[i])) { printf("nvapi function 0x%08X not available\n", ids[i]); return 1; }
    CHK(F(f0, 0x0150E828)(), "NvAPI_Initialize");
    NvH s; CHK(F(fSess, 0x0694D52E)(&s), "DRS_CreateSession");
    CHK(F(fS, 0x375DBD6B)(s), "DRS_LoadSettings");
    const char* cmd = argv[1]; int rc = 0;
    if (!strcmp(cmd, "backup") && argc > 2) {
        u16 fn[USTR]; w2u(argv[2], fn); CHK(F(fSaveFile, 0x2BE25DF8)(s, fn), "DRS_SaveSettingsToFile"); printf("backup written %s\n", argv[2]);
    } else if (!strcmp(cmd, "find") && argc > 2) {
        static u32 sid[8192]; u32 n = 8192; CHK(F(fEnumIds, 0xF020614A)(sid, &n), "DRS_EnumAvailableSettingIds");
        printf("driver knows %u settings\n", n);
        for (u32 i = 0; i < n; i++) { u16 w[USTR] = {0}; char a[512]; if (F(fNameFromId, 0xD61CBE6E)(sid[i], w)) continue; u2a(w, a, sizeof a);
            if (ci_has(a, argv[2])) printf("0x%08X  %s\n", sid[i], a); }
    } else if ((!strcmp(cmd, "show") || !strcmp(cmd, "set") || !strcmp(cmd, "del")) && argc > 2) {
        u16 exe[USTR]; w2u(argv[2], exe); NvH prof = NULL; static NvApp1 app; memset(&app, 0, sizeof app); app.version = VER(NvApp1, 1);
        NvStatus fr = F(fFindApp, 0xEEE566B2)(s, exe, &prof, &app);
        if (fr && !strcmp(cmd, "set")) {
            static NvProfile p; memset(&p, 0, sizeof p); p.version = VER(NvProfile, 1); w2u(argc > 5 ? argv[5] : "SAUD Strikeforce", p.name);
            CHK(F(fCreateProf, 0xCC176068)(s, &p, &prof), "DRS_CreateProfile");
            memset(&app, 0, sizeof app); app.version = VER(NvApp1, 1); w2u(argv[2], app.appName);
            CHK(F(fCreateApp, 0x4347A9DE)(s, prof, &app), "DRS_CreateApplication");
            printf("created profile for %s\n", argv[2]);
        } else if (fr) { printf("no profile holds %s (driver defaults apply), status %d\n", argv[2], fr); goto done; }
        { static NvProfile p; memset(&p, 0, sizeof p); p.version = VER(NvProfile, 1); if (!F(fGetProf, 0x61CD6FD6)(s, prof, &p)) { char a[512]; u2a(p.name, a, sizeof a); printf("profile \"%s\" (predefined %u, apps %u, settings %u)\n", a, p.isPredefined, p.numApps, p.numSettings); } }
        if (!strcmp(cmd, "set") && argc > 4) {
            static NvSetting st; memset(&st, 0, sizeof st); st.version = VER(NvSetting, 1); st.id = (u32)strtoul(argv[3], NULL, 0); st.type = 0; st.cur.u = (u32)strtoul(argv[4], NULL, 0);
            CHK(F(fSet, 0x577DD202)(s, prof, &st), "DRS_SetSetting"); if (getenv("NVDRS_DRY")) { puts("dry run: set ok, not saved"); goto done; } CHK(F(fS, 0xFCBC7E14)(s), "DRS_SaveSettings"); printf("set 0x%08X = 0x%X and saved\n", st.id, st.cur.u);
        } else if (!strcmp(cmd, "del") && argc > 3) {
            CHK(F(fDel, 0xE4A26362)(s, prof, (u32)strtoul(argv[3], NULL, 0)), "DRS_DeleteProfileSetting"); CHK(F(fS, 0xFCBC7E14)(s), "DRS_SaveSettings"); puts("deleted and saved");
        }
        static NvSetting all[64]; u32 n = 64; for (int i = 0; i < 64; i++) all[i].version = VER(NvSetting, 1);
        if (!F(fEnumSet, 0xAE3039DA)(s, prof, 0, &n, all))
            for (u32 i = 0; i < n; i++) { u16 w[USTR] = {0}; char a[512] = "?"; if (!F(fNameFromId, 0xD61CBE6E)(all[i].id, w)) u2a(w, a, sizeof a);
                printf("  0x%08X = 0x%08X  %s%s\n", all[i].id, all[i].cur.u, a, all[i].isCurrentPredefined ? " (predefined)" : ""); }
    } else if (!strcmp(cmd, "addapp") && argc > 3) {   /* add EXE (argv[3]) to the existing profile argv[2] */
        u16 pn[USTR]; w2u(argv[2], pn); NvH prof;
        CHK(((NvStatus (__cdecl *)(NvH, u16*, NvH*))QI(0x7E4A9A0B))(s, pn, &prof), "DRS_FindProfileByName");
        static NvApp1 app; memset(&app, 0, sizeof app); app.version = VER(NvApp1, 1); w2u(argv[3], app.appName);
        CHK(F(fCreateApp, 0x4347A9DE)(s, prof, &app), "DRS_CreateApplication");
        CHK(F(fS, 0xFCBC7E14)(s), "DRS_SaveSettings"); printf("added %s to \"%s\" and saved\n", argv[3], argv[2]);
    } else if (!strcmp(cmd, "prof") && argc > 2) {   /* every setting of a named profile, with type and value */
        u16 pn[USTR]; w2u(argv[2], pn); NvH prof;
        CHK(((NvStatus (__cdecl *)(NvH, u16*, NvH*))QI(0x7E4A9A0B))(s, pn, &prof), "DRS_FindProfileByName");
        static NvSetting all[128]; u32 n = 128; for (int i = 0; i < 128; i++) all[i].version = VER(NvSetting, 1);
        CHK(F(fEnumSet, 0xAE3039DA)(s, prof, 0, &n, all), "DRS_EnumSettings");
        for (u32 i = 0; i < n; i++) { char a[256], v[512] = ""; u2a(all[i].name, a, sizeof a);
            if (all[i].type == 3) u2a(all[i].cur.s, v, sizeof v);
            else if (all[i].type == 1) { int o = 0; for (u32 k = 0; k < all[i].cur.b.len && k < 64; k++) o += snprintf(v + o, sizeof v - o, "%02X", all[i].cur.b.d[k]); }
            printf("  0x%08X type %u loc %u pre %u = 0x%08X %s  %s%c", all[i].id, all[i].type, all[i].location, all[i].isCurrentPredefined, all[i].cur.u, v, a, 10); }
    } else if (!strcmp(cmd, "base")) {   /* the global (Base) profile: settings whose id is given, or all */
        NvH prof; CHK(((NvStatus (__cdecl *)(NvH, NvH*))QI(0xDA8466A0))(s, &prof), "DRS_GetBaseProfile");
        static NvProfile p; memset(&p, 0, sizeof p); p.version = VER(NvProfile, 1); if (!F(fGetProf, 0x61CD6FD6)(s, prof, &p)) { char a[512]; u2a(p.name, a, sizeof a); printf("base profile \"%s\" settings %u%c", a, p.numSettings, 10); }
        if (argc == 2) { static NvSetting all[64]; u32 n = 64; for (int i = 0; i < 64; i++) all[i].version = VER(NvSetting, 1);
            NvStatus r = F(fEnumSet, 0xAE3039DA)(s, prof, 0, &n, all); printf("enum status %d count %u%c", r, n, 10);
            for (u32 i = 0; !r && i < n; i++) { char a[256]; u2a(all[i].name, a, sizeof a); printf("  0x%08X = 0x%08X type %u loc %u  %s%c", all[i].id, all[i].cur.u, all[i].type, all[i].location, a, 10); } }
        for (int k = 2; k < argc; k++) { static NvSetting st; memset(&st, 0, sizeof st); st.version = VER(NvSetting, 1);
            NvStatus r = F(fGet, 0x73BF8338)(s, prof, (u32)strtoul(argv[k], NULL, 0), &st);
            if (r) printf("  %s: not set (%d)%c", argv[k], r, 10); else printf("  %s = 0x%X (location %u, predefined %u)%c", argv[k], st.cur.u, st.location, st.isCurrentPredefined, 10); }
    } else { puts("bad command"); rc = 1; }
done:
    F(fS, 0xDAD9CFF8)(s);
    return rc;
}
