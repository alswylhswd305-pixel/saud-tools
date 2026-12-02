# NID auto-link report (nid_autolink.py v1.0)

Generated 2026-11-27 17:19 (local time of the machine that ran it). Read-only scan; nothing outside this folder was written.

Inputs: imports=`..\ps3recomp-v020-test\out\EBOOT.imports.json` | sources=391 files | logs=241 | ELF call-site scan=no

| status | count | meaning |
|---|---:|---|
| linked | 248 | registered, handler has real code |
| partial | 3 | registered, real code but labelled TODO/stub |
| stub | 48 | registered, body only logs/zero-fills/returns a constant |
| uncertain | 0 | registered, handler body not found (check by hand) |
| conditional | 7 | registered only under an env var / #if |
| dead-reg | 0 | registration exists but its register function is never called |
| missing | 40 | not registered: unresolved path fakes CELL_OK |
| **total** | **346** | named: 346, unnamed: 0 |

## Work list (highest priority first)

| P | score | status | module | NID | name | calls | sites/ret-checked | why |
|---|---:|---|---|---|---|---|---|---|
| P1 | 73 | missing | cellSail | `0x15FD6A2A` | cellSailDescriptorClose | >=1 | n/a | no registration found; unresolved path fakes CELL_OK |
| P1 | 73 | missing | cellSail | `0xC044FAB1` | cellSailDescriptorOpen | >=1 | n/a | no registration found; unresolved path fakes CELL_OK |
| P1 | 73 | missing | cellSail | `0x0D0C2F0C` | cellSailDescriptorSetEs | >=1 | n/a | no registration found; unresolved path fakes CELL_OK |
| P1 | 73 | missing | cellSail | `0xF25F197D` | cellSailSoundAdapterGetFormat | >=1 | n/a | no registration found; unresolved path fakes CELL_OK |
| P1 | 73 | missing | cellSail | `0x7EB8D6B5` | cellSailSoundAdapterGetFrame | >=1 | n/a | no registration found; unresolved path fakes CELL_OK |
| P1 | 73 | missing | cellSail | `0xEEC22809` | cellSailSoundAdapterUpdateAvSync | >=1 | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 68 | stub | cellSail | `0x2E3CCB5E` | cellSailGraphicsAdapterSetPreferredFormat | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P2 | 65 | partial | cellSail | `0x23654375` | cellSailPlayerInitialize2 | >=1 | n/a | real code but labelled TODO/stub/unimplemented |
| P2 | 65 | partial | cellSail | `0x34ECC1B9` | cellSailPlayerOpenStream | >=1 | n/a | real code but labelled TODO/stub/unimplemented |
| P2 | 58 | stub | cellSysutil | `0x7F21C918` | cellOskDialogAddSupportLanguage | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P2 | 58 | stub | cellSysutil | `0xC427890C` | cellOskDialogSetInitialKeyLayout | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P2 | 58 | stub | cellSysutil | `0xB53C54FA` | cellOskDialogSetKeyLayoutOption | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P2 | 58 | stub | cellSysutil | `0xF0EC3CCC` | cellOskDialogSetLayoutMode | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P2 | 58 | stub | sys_io | `0xFF0A21B7` | cellKbRead | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P2 | 55 | stub | cellAtrac | `0xBE07F05E` | cellAtracGetSecondBufferInfo | - | n/a | body only logs/zero-fills/returns a constant; 2 live registrations; winner ASSUMED by ctx>table, port>lib; cellAtrac: linked to the mixer voice leak; check beha |
| P2 | 55 | stub | cellAtrac | `0x99EFE171` | cellAtracIsSecondBufferNeeded | - | n/a | body only logs/zero-fills/returns a constant; 2 live registrations; winner ASSUMED by ctx>table, port>lib; cellAtrac: linked to the mixer voice leak; check beha |
| P2 | 50 | missing | cellGcmSys | `0x3A33C1FD` | _cellGcmFunc15 | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellPamf | `0x28B4E2C1` | cellPamfReaderSetStreamWithTypeAndIndex | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellSail | `0xDDEBD2A5` | cellSailAviMovieGetStreamByTypeAndIndex | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellSail | `0xFFD58AA4` | cellSailGraphicsAdapterGetFormat | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellSail | `0x0247C69E` | cellSailGraphicsAdapterGetFrame | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellSail | `0x1872331B` | cellSailGraphicsAdapterPtsToTimePosition | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellSail | `0x44A20E79` | cellSailGraphicsAdapterUpdateAvSync | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellSail | `0xD1D55A90` | cellSailPlayerSetPaused | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | cellSail | `0x4AE979DF` | cellSailSoundAdapterPtsToTimePosition | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | sysPrxForUser | `0x42B23552` | sys_prx_register_library | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 50 | missing | sys_fs | `0x3140F6E1` | cellFsSetIoBuffer | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P2 | 45 | stub | cellGcmSys | `0x21397818` | _cellGcmSetFlipCommand | - | n/a | labelled TODO/stub, 2 real statement(s) |
| P2 | 45 | stub | cellSail | `0x0ABB318B` | cellSailDescriptorCreateDatabase | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | cellSail | `0x28336E89` | cellSailDescriptorDestroyDatabase | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | cellSail | `0x76B1A425` | cellSailDescriptorSetAutoSelection | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | cellSail | `0x7C8DFF3B` | cellSailPlayerAddDescriptor | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | sysPrxForUser | `0x96328741` | _sys_process_at_Exitspawn | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | sysPrxForUser | `0x2C847572` | _sys_process_atexitspawn | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | sysPrxForUser | `0x1C9A942C` | sys_lwcond_destroy | - | n/a | body only logs/zero-fills/returns a constant; 2 live registrations; winner ASSUMED by ctx>table, port>lib |
| P2 | 45 | stub | sysPrxForUser | `0xEF87A695` | sys_lwcond_signal | - | n/a | body only logs/zero-fills/returns a constant; 2 live registrations; winner ASSUMED by ctx>table, port>lib |
| P2 | 45 | stub | sysPrxForUser | `0xE9A1BD84` | sys_lwcond_signal_all | - | n/a | body only logs/zero-fills/returns a constant; 2 live registrations; winner ASSUMED by ctx>table, port>lib |
| P2 | 45 | stub | sysPrxForUser | `0xC3476D0C` | sys_lwmutex_destroy | - | n/a | body only logs/zero-fills/returns a constant; 2 live registrations; winner ASSUMED by ctx>table, port>lib |
| P2 | 45 | stub | sysPrxForUser | `0xA2C7BA64` | sys_prx_exitspawn_with_level | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | sysPrxForUser | `0xE0DA8EFD` | sys_spu_image_close | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | sys_fs | `0x2796FDF3` | cellFsRmdir | - | n/a | body only logs/zero-fills/returns a constant |
| P2 | 45 | stub | sys_fs | `0xBEF554A4` | cellFsUtime | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 43 | missing | sceNp | `0xA8AFA7D4` | sceNpBasicGetCustomInvitationEntryCount | >=1 | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 42 | partial | sys_fs | `0xBA901FE6` | cellFsMkdir | - | n/a | real code but labelled TODO/stub/unimplemented; 2 live registrations; winner ASSUMED by ctx>table, port>lib |
| P3 | 40 | missing | cellGame | `0x2A8E6B92` | cellGameGetDiscContentInfoUpdatePath | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 40 | missing | cellResc | `0x0D3C22CE` | cellRescSetWaitFlip | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 40 | missing | cellSysutil | `0x3E22CB4B` | cellMsgDialogOpenErrorCode | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 38 | stub | cellOskExtUtility | `0xE800F586` | cellOskDialogExtRegisterForceFinishCallback | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P3 | 38 | stub | cellOskExtUtility | `0x75370397` | cellOskDialogExtSetInitialScale | >=1 | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellGame | `0xEF9D42D5` | cellGameGetSizeKB | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellGame | `0xCE4374F6` | cellGamePatchCheck | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellResc | `0x8107277C` | cellRescSetBufferAddress | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellSysutil | `0x4692AB35` | cellAudioOutConfigure | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellSysutil | `0xC96E89E9` | cellAudioOutSetCopyControl | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellSysutil | `0x41F20828` | cellOskDialogDisableDimmer | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellSysutil | `0xF3B4B43E` | cellOskDialogSetInitialInputDevice | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellSysutil | `0x53E39DF3` | cellOskDialogSetSeparateWindowOption | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 35 | stub | cellSysutil | `0xEDADD797` | cellSaveDataDelete2 | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 30 | missing | cellL10n | `0x0D90A48D` | UCS2stoSJISs | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | cellOskExtUtility | `0x7C95FEB8` | cellOskDialogExtInputDeviceLock | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | cellOskExtUtility | `0x09565B21` | cellOskDialogExtInputDeviceUnlock | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | cellOskExtUtility | `0x8692FCD2` | cellOskDialogExtRegisterConfirmWordFilterCallback | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | cellOskExtUtility | `0x1E1B4C97` | cellOskDialogExtRegisterKeyboardEventHookCallback | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | cellSysutilAvc2 | `0xD42657DD` | cellSysutilAvc2StartStreaming2 | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | cellSysutilAvc2 | `0x11F071CB` | cellSysutilAvc2StopStreaming2 | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNp | `0x27C69EBA` | sceNpBasicAddFriend | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNp | `0x64A704CC` | sceNpBasicRecvMessageAttachmentLoad | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNp | `0x806960AB` | sceNpBasicRecvMessageCustom | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNp | `0x01FBBC9B` | sceNpBasicSendMessageGui | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNp2 | `0xE4AC32CA` | sceNpMatching2GetRoomDataExternalList | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNp2 | `0x26AE9FF8` | sceNpMatching2SignalingGetConnectionInfo | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNpTus | `0x7CAF58EE` | sceNpTusCreateTitleCtx | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNpTus | `0x1904435E` | sceNpTusCreateTransactionCtx | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNpTus | `0x2E162A62` | sceNpTusDestroyTitleCtx | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNpTus | `0x44ECA8B4` | sceNpTusDestroyTransactionCtx | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNpTus | `0xBB2877F2` | sceNpTusGetMultiSlotVariableAsync | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 20 | missing | sceNpTus | `0x065B610D` | sceNpTusSetMultiSlotVariableAsync | - | n/a | no registration found; unresolved path fakes CELL_OK |
| P3 | 15 | stub | cellSysutilAvc2 | `0x89456724` | cellSysutilAvc2InitParam | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | cellSysutilAvc2 | `0xCCF0AEFF` | cellSysutilAvc2SetAttribute | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | cellSysutilAvc2 | `0x16FF9BA0` | cellSysutilAvc2StartVoiceDetection | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | cellSysutilAvc2 | `0x178982D9` | cellSysutilAvc2StopVoiceDetection | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sceNp | `0xE035F7D6` | sceNpBasicGetEvent | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sceNp | `0x04372385` | sceNpBasicGetFriendListEntry | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sceNp | `0x4026EAC5` | sceNpBasicRegisterContextSensitiveHandler | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sceNp | `0xEB7A3D84` | sceNpManagerGetChatRestrictionFlag | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sceNpTus | `0x19BCE18C` | sceNpTusPollAsync | - | n/a | labelled TODO/stub, 1 real statement(s) |
| P3 | 15 | stub | sys_net | `0xB0A59804` | bind | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sys_net | `0x88F03575` | setsockopt | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sys_net | `0x6DB6E8CD` | socketclose | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sys_net | `0xFDB8F926` | sys_net_free_thread_context | - | n/a | body only logs/zero-fills/returns a constant |
| P3 | 15 | stub | sys_net | `0x139A9E9B` | sys_net_initialize_network_ex | - | n/a | body only logs/zero-fills/returns a constant; 2 live registrations; winner ASSUMED by ctx>table, port>lib |
| P3 | 13 | conditional | sys_net | `0xC94F6939` | accept | - | n/a | only registered under: if (getenv("              ")) |
| P3 | 13 | conditional | sys_net | `0x64F66D35` | connect | - | n/a | only registered under: if (getenv("              ")) |
| P3 | 13 | conditional | sys_net | `0xF9EC2DB6` | getpeername | - | n/a | only registered under: if (getenv("              ")) |
| P3 | 13 | conditional | sys_net | `0x13EFE7F5` | getsockname | - | n/a | only registered under: if (getenv("              ")) |
| P3 | 13 | conditional | sys_net | `0x28E208BB` | listen | - | n/a | only registered under: if (getenv("              ")) |
| P3 | 13 | conditional | sys_net | `0xDC751B40` | send | - | n/a | only registered under: if (getenv("              ")) |
| P3 | 13 | conditional | sys_net | `0xA50777C6` | shutdown | - | n/a | only registered under: if (getenv("              ")) |

## cellAtrac (always flagged)

- `0xBE07F05E` cellAtracGetSecondBufferInfo: **stub** (body only logs/zero-fills/returns a constant) ..\ps3recomp-v020-test\port\strikeforce_atrac.inc:32 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:513
- `0x99EFE171` cellAtracIsSecondBufferNeeded: **stub** (body only logs/zero-fills/returns a constant) ..\ps3recomp-v020-test\port\strikeforce_atrac.inc:30 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:506
- `0x46CFC013` cellAtracAddStreamData: **linked** (6 real statement(s)) ..\ps3recomp-v020-test\port\strikeforce_atrac.inc:28 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:474
- `0xFA293E88` cellAtracCreateDecoder: **linked** (4 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1281 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:285
- `0x2642D4CC` cellAtracCreateDecoderExt: **linked** (1 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1282 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:297
- `0x8EB0E65F` cellAtracDecode: **linked** (22 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1284 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:314
- `0x761CB9BE` cellAtracDeleteDecoder: **linked** (2 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1283 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:304
- `0x006016DA` cellAtracGetBitrate: **linked** (2 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1291 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:408
- `0x99FB73D1` cellAtracGetBufferInfoForResetting: **linked** (9 real statement(s)) ..\ps3recomp-v020-test\port\strikeforce_atrac.inc:31 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:531
- `0x0F9667B6` cellAtracGetChannel: **linked** (2 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1286 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:362
- `0xAB6B6DBF` cellAtracGetLoopInfo: **linked** (3 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1292 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:417
- `0x5F62D546` cellAtracGetMaxSample: **linked** (1 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1287 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:370
- `0xDFAB73AA` cellAtracGetRemainFrame: **linked** (2 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1285 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:354
- `0xCF01D5D4` cellAtracGetSoundInfo: **linked** (5 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1289 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:387
- `0x2BFFF084` cellAtracGetStreamDataInfo: **linked** (6 real statement(s)) ..\ps3recomp-v020-test\port\strikeforce_atrac.inc:27 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:458
- `0xC9A95FCB` cellAtracGetVacantSize: **linked** (3 real statement(s)) ..\ps3recomp-v020-test\port\strikeforce_atrac.inc:33 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:493
- `0x7772EB2B` cellAtracResetPlayPosition: **linked** (11 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1294 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:435
- `0x66AFC68E` cellAtracSetDataAndGetMemSize: **linked** (28 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1280 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:229
- `0x78BA5C41` cellAtracSetLoopNum: **linked** (2 real statement(s)) ..\ps3recomp-v020-test\port\bld\ppu_hle_nids.cpp:1293 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:426
- `0x06DDB53E` cellAtracSetSecondBuffer: **linked** (3 real statement(s)) ..\ps3recomp-v020-test\port\strikeforce_atrac.inc:29 -> body ..\ps3recomp-v020-test\ps3recomp\libs\codec\cellAtrac.c:521

ASSUMED link: the mixer voice leak may come from cellAtrac behaviour (e.g. 6-channel AT3P rejected with 0x80610315), not only from linkage. A `linked` status here proves registration, not correct behaviour.

## Per module

| module | total | linked | partial | stub | cond | dead | missing |
|---|---:|---:|---:|---:|---:|---:|---:|
| cellAtrac | 20 | 18 | 0 | 2 | 0 | 0 | 0 |
| cellAudio | 11 | 11 | 0 | 0 | 0 | 0 | 0 |
| cellGame | 10 | 7 | 0 | 2 | 0 | 0 | 1 |
| cellGcmSys | 23 | 21 | 0 | 1 | 0 | 0 | 1 |
| cellL10n | 2 | 1 | 0 | 0 | 0 | 0 | 1 |
| cellNetCtl | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| cellOskExtUtility | 6 | 0 | 0 | 2 | 0 | 0 | 4 |
| cellOvis | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| cellPamf | 1 | 0 | 0 | 0 | 0 | 0 | 1 |
| cellResc | 12 | 10 | 0 | 1 | 0 | 0 | 1 |
| cellRtc | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| cellSail | 34 | 14 | 2 | 5 | 0 | 0 | 13 |
| cellSpurs | 17 | 17 | 0 | 0 | 0 | 0 | 0 |
| cellSync | 4 | 4 | 0 | 0 | 0 | 0 | 0 |
| cellSysmodule | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
| cellSysutil | 36 | 25 | 0 | 10 | 0 | 0 | 1 |
| cellSysutilAvc2 | 10 | 4 | 0 | 4 | 0 | 0 | 2 |
| cellSysutilAvconfExt | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| sceNp | 29 | 20 | 0 | 4 | 0 | 0 | 5 |
| sceNp2 | 26 | 24 | 0 | 0 | 0 | 0 | 2 |
| sceNpTrophy | 9 | 9 | 0 | 0 | 0 | 0 | 0 |
| sceNpTus | 10 | 3 | 0 | 1 | 0 | 0 | 6 |
| sysPrxForUser | 26 | 17 | 0 | 8 | 0 | 0 | 1 |
| sys_fs | 17 | 13 | 1 | 2 | 0 | 0 | 1 |
| sys_io | 12 | 11 | 0 | 1 | 0 | 0 | 0 |
| sys_net | 18 | 6 | 0 | 5 | 7 | 0 | 0 |

## Honest limits

- Stub/linked is a text heuristic on the winning handler body (KNOWN rule, ASSUMED result). Check every P1 by eye.
- Winner order when several registrations exist is ASSUMED (ctx before table, port before library).
- 'dead-reg' / 'conditional' look one call level up only.
- Call counts are exact only from SUMMARY/CALL/[sf-autolink] lines; a first-hit log gives >=1.
- `sf_autolink_stubs.inc` contains LOGGED STUBS (opt-in with SF_AUTOLINK=1). They are diagnostics, not fixes.

Runtime: 10.6s
