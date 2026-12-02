# Graphics audit (generated 2026-11-30 06:51 by `saud gfxaudit`)

Scene: village after loading the same save (sandbox copy), same spawn camera. Captures = the game's internal render target ([sf-shot]); 'detail' = mean |Laplacian| of luma after scaling to the 3840x2160 screen like the present pass (higher = more visible edge/texture detail); ± = difference between the two captures of the same run (noise: animated NPCs, effects).

PSNR vs 8K = closeness of the image on the 4K screen to the 8K supersampled reference (higher = cleaner, fewer jaggies); only for runs whose camera matches the reference (thumbnail correlation >= 0.85). Detail counts stair-step aliasing as detail, so read it only between runs at the same resolution (texture filtering).

| config | setting | internal target | same camera | PSNR vs 8K dB | detail ground | detail far | VRAM MB | median frame ms |
|---|---|---|---|---|---|---|---|---|
| c8k | 8K supersampled, AF16 | 7680x4320 | 1.0 | 99.0 | 6.931 ±0.031 | 12.053 ±0.011 | 1908.0 | 16.59 |
| c4k_af0 | 4K, filtering original | 3840x2160 | 0.301 | None | 6.02 ±0.007 | 12.873 ±0.005 | 615.0 | 16.61 |
| c4k | 4K, AF16 (= Enhanced preset) | 3840x2160 | -0.063 | None | 4.208 ±0.012 | 32.572 ±0.002 | 622.0 | 16.62 |
| c4k_fxaa | 4K, AF16, FXAA | 3840x2160 | -0.063 | None | 4.189 ±0.017 | 32.56 ±0.003 | 622.0 | 16.59 |
| c720 | 720p, filtering original (= Classic preset) | 1280x720 | -0.066 | None | 6.629 ±0.001 | 20.381 ±0.007 | 232.0 | 16.61 |

Montages (same crop, screen pixels): `sfauto\gfx_audit\20261130-062918\montage_centre.png`, `sfauto\gfx_audit\20261130-062918\montage_ground.png`, `sfauto\gfx_audit\20261130-062918\montage_far.png`
