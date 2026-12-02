# Shadow capture report (test copy only, read-only analysis)

Captures: `sfauto\captures\shadow_1807trace_20261128-132744_frame9676.rdc` and `..._frame12230.rdc`
(D3D12, NVIDIA RTX 5080, RenderDoc v1.47). Method: `renderdoccmd convert -c xml` for each file, then a script that
replays the D3D12 calls in order (resource creation, SRV writes, SetGraphicsRootDescriptorTable, OMSetRenderTargets,
DrawInstanced) to get the bound state at every draw. `renderdoccmd` has no draw-listing command and this install has
no python module, so this is a reconstruction from the API stream, not the RenderDoc UI. Not checked in the UI.

## Passes found (both captures, same structure)

| Pass | Render target | Depth target | Draws 9676 / 12230 |
|---|---|---|---|
| Shadow-map pass | none | res#29283 1024x1024 R24G8_TYPELESS (depth) | 697 / 1524 |
| Colour copy of the depth map | res#29299 1024x1024 R8G8B8A8 | none | 1 / 3 |
| Main scene | res#29284 1280x720 R8G8B8A8 | res#29286 1280x720 R24G8_TYPELESS | 993 / 2160 |
| Post/blur and UI | small RTs, backbuffer | various | 16 / 32 |

12230 holds more than one game frame (its shadow-map draws interleave with main draws).
Order in 9676 is correct: shadow pass (chunks 12906-18474), then the copy (18492), then main draws (18524-41250).

## What is bound to texture unit 0 (descriptor table root param 1, descriptor 0)

VERIFIED in both captures, for every main-pass draw (993 and 2160) and every shadow-pass draw:
- Slot 0 is never the depth map. It is a regular BC3_UNORM (DXT5) colour texture, mostly 512x1024 (534 of 993
  in 9676), also 128x128, 512x512, 256x256 and others.
- The depth map (res#29283, viewed as R24_UNORM_X8_TYPELESS) is bound on slot 1 (382 / 844 draws), slot 3
  (611 / 1316) or slot 2 (21 / 42). Every one of the 20 main-pass PSOs samples it.
- The 1024x1024 R8G8B8A8 colour copy (res#29299) is bound on slots 1 and/or 3, next to the depth map.

## The game's own trace agrees

`SHADOW_TRACE` (cap of 20,000 lines, so only frames 9631-9635 have per-draw lines):
- Depth-compare samplers (`cmp=yes`, fmt 0xB0, 1024x1024, `bound=depth`) are on unit 1 or unit 3, never unit 0.
- The tracer's hard-coded "shadow FP" (`0xE9FFB81`, `0xE9FF981`, in `rsx_d3d12_backend.c:4849`) has unit 0 =
  fmt 0x88, 512x1024, `cmp=no`, `bound=tex`. That is an ordinary diffuse texture, which is correct for a diffuse unit.
- Those two FPs were drawn in only 3 of 12,900 frame summaries (frame 9631: 230 draws). Both captured frames
  report `shadow_fp_draws=0`, so the captures contain no draw of that FP.
- Frame summary for 9676: `bound_depth=1023` equals the 1023 depth SRVs found in the capture. Good cross-check.

## Conclusion

The premise "shadow FP texture unit 0 is bound to a regular texture instead of the depth map" is not supported:
unit 0 is meant to be a regular texture, and the depth map is on units 1/3 with the compare sampler. What the
data does show:
- `bound_stale` is large: 5067 stale binds on units 1 and 3 versus 1953 / 2056 good depth binds (frames
  9631-9635). Stale means the depth-as-colour copy (`src=dscolor`) was out of date or was the current depth target.
  LIKELY the real shadow defect; UNKNOWN until checked visually.
- Cheap test: capture a frame where 0xE9FFB81 draws (around game frame 9631) and check which unit holds the
  depth map there, and whether the copy at res#29299 is refreshed before those draws.

Working files (scratch): XML dumps and scripts are in the session scratchpad, not in the project.
