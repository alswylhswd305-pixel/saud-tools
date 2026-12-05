# Runtime telemetry the logs don't have yet (proposal, not implemented)

Everything below is OFF by default, behind `SAUD_LOAD_TRACE=1`, side build only. One buffered line per event, flushed off the render thread. Measure its own cost with A/B/A before trusting results.

```
[ltd] t=<QPC microseconds since launch> kind=<fs_open|fs_read|fs_close|spu_job_begin|spu_job_end|alloc|free|frame> ...
```
- `fs_*`: `path=`, `fd=`, `bytes=`, `us=` (time inside the call).
- `spu_job_begin/end`: `img=`, `fp=`, `mode=lifted|interp`, `us=` (job time). This gives the real interpreter vs lifted time.
- `alloc/free`: `api=sys_memory|mmapper|container`, `bytes=`, `addr=`.
- `frame`: `flip=`, `draws=`, `allocs=`, `alloc_bytes=`, `gpu_us=`, once per flip (per-frame draw and alloc counts).
Unavailable fields stay empty; never write 0 for "unknown".

When these lines exist, the doctor can use `t=` directly instead of interpolating (planned for v0.2).
