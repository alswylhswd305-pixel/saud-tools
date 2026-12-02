/* SAUD AutoConverter: SPURS job queue (cellSpursJq) that RUNS the jobs (2026-12-02).
 *
 * Why: the ps3recomp SDK cellSpursJq.c accepts jobs and marks them complete WITHOUT executing them, and seven of
 * the entry points Sengoku Musou 3 Z imports (_cellSpursCreateJobQueue + six attribute setters) were not registered
 * at all, so the runtime faked CELL_OK for them. SW3Z creates its job queue while loading a battle and starts a
 * "StageObjVFCull" thread that waits for the culling jobs' results: with a fake queue nothing ran and the battle load
 * waited forever. Acceptance rule (owner, 2026-12-02): never return fake success for unimplemented functions.
 *
 * What this does
 *   - every job pushed through a port is queued in push order (FIFO) and run by ONE worker thread per job queue
 *     (one SPU's worth of ordering: job N finishes before job N+1 starts);
 *   - a job runs as real SPU code: spu_workload_dispatch_job() finds the lifted job binary by its content fingerprint
 *     and enters it with the SPURS job ABI (cellSpursJobMain2(context, job), runtime/spu/spurs_job.c);
 *   - a job whose binary has no lifted code is NOT reported as done-OK: it is counted as failed, logged as
 *     "[saud-jq] UNSUPPORTED job ... no lifted code" (SPU_DUMP_MISS saves the binary so the engine can lift it), and
 *     the next Sync/Join on that port/queue returns CELL_SPURS_JOB_ERROR_ABORT instead of CELL_OK;
 *   - Sync waits until every job pushed through that port has finished; Join waits until the queue was shut down
 *     and its worker drained every job (completion signalling through a condition variable);
 *   - an entry point this file does not know is never registered here: the runtime reports it (PS3_HLE_UNRESOLVED).
 *
 * The CellSpursJobQueue / CellSpursJobQueuePort2 / attribute objects are opaque to the title (every operation goes
 * through these imports), so the guest structures only carry a small SAUD header; the state lives on the host.
 *
 * Log lines: "[saud-jq] ..." (first calls of each entry point with their arguments, every UNSUPPORTED job, a
 * counter line every 4096 jobs). Off switch: SAUD_JQ_OFF=1 (then the SDK stub / unresolved behaviour returns).
 */
#include <thread>
#include <condition_variable>
#include <deque>
#include <atomic>
#include <mutex>
#include <map>
#include <chrono>
#include <string>
extern "C" int spu_workload_dispatch_job(const uint8_t* image, uint32_t image_size, uint32_t job_ea, uint32_t job_desc_size);
extern "C" void spurs_job_set_spu_num(uint32_t n);

namespace saud_jq {
static inline uint8_t* G(uint32_t ea) { return vm_base + ea; }
static inline uint16_t r16(uint32_t ea) { uint16_t v; memcpy(&v, G(ea), 2); return _byteswap_ushort(v); }
static inline uint32_t r32(uint32_t ea) { uint32_t v; memcpy(&v, G(ea), 4); return _byteswap_ulong(v); }
static inline uint64_t r64(uint32_t ea) { uint64_t v; memcpy(&v, G(ea), 8); return _byteswap_uint64(v); }
static inline void w32(uint32_t ea, uint32_t v) { v = _byteswap_ulong(v); memcpy(G(ea), &v, 4); }
static inline void ret(ppu_context* ctx, uint32_t v) { ctx->gpr[3] = (uint64_t)(int64_t)(int32_t)v; }
static inline uint32_t A(ppu_context* ctx, int i) { return (uint32_t)ctx->gpr[3 + i]; }

enum : uint32_t {
    JQ_OK = 0,
    JQE_INVAL = 0x80410A02u,          /* CELL_SPURS_JOB_ERROR_INVAL */
    JQE_SRCH = 0x80410A05u,           /* CELL_SPURS_JOB_ERROR_SRCH: no such job queue / port */
    JQE_ABORT = 0x80410A0Cu,          /* CELL_SPURS_JOB_ERROR_ABORT: a job could not run */
    JQE_STAT = 0x80410A0Fu,           /* CELL_SPURS_JOB_ERROR_STAT: queue already shut down */
    JQE_NULL = 0x80410A11u,           /* CELL_SPURS_JOB_ERROR_NULL_POINTER */
    ATTR_MAGIC = 0x53414A51u,       /* 'SAJQ' in the guest attribute */
    JQ_MAGIC = 0x53414A55u,         /* 'SAJU' in the guest job queue */
    PORT_MAGIC = 0x53414A50u,       /* 'SAJP' in the guest port */
};
/* attribute layout (our own; the title only passes the pointer back to us) */
enum { AT_MAGIC = 0x00, AT_MAX_GRAB = 0x04, AT_MAX_ON_SPU = 0x08, AT_MAX_DESC = 0x0C, AT_FLAGS = 0x10, AT_END = 0x14 };
enum { F_ENTRY_LOCK = 1, F_BUSY_WAIT = 2, F_HALT_ON_ERROR = 4, F_MEM_CHECK = 8 };

struct Job { uint32_t ea, size, port; uint64_t seq; };
struct Queue {
    uint32_t ea = 0, spurs = 0, max_desc = 256, flags = 0;
    std::mutex m;
    std::condition_variable cv;
    std::deque<Job> q;
    uint64_t pushed = 0, done = 0, failed = 0;
    std::map<uint32_t, uint64_t> port_pushed, port_done, port_failed;
    bool shutdown = false, exited = false;
    std::thread worker;
};
static std::mutex g_mu;
static std::map<uint32_t, Queue*> g_queues;          /* guest job queue EA -> host queue */
static std::map<uint32_t, uint32_t> g_ports;         /* guest port EA -> guest job queue EA */
static std::atomic<unsigned> g_log{0};
static std::atomic<uint64_t> g_jobs_total{0};

static bool log_first(const char* what, unsigned n = 6)
{
    static std::mutex lm; static std::map<std::string, unsigned> cnt;
    std::lock_guard<std::mutex> l(lm);
    return cnt[what]++ < n;
}
static uint64_t fnv(const uint8_t* p, uint32_t n)
{
    uint64_t h = 1469598103934665603ULL;
    for (uint32_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; }
    return h;
}

static Queue* queue_of(uint32_t jq) { std::lock_guard<std::mutex> l(g_mu); auto it = g_queues.find(jq); return it == g_queues.end() ? nullptr : it->second; }
static Queue* queue_of_port(uint32_t port, uint32_t* jq_out = nullptr)
{
    std::lock_guard<std::mutex> l(g_mu);
    auto p = g_ports.find(port);
    if (p == g_ports.end()) return nullptr;
    if (jq_out) *jq_out = p->second;
    auto it = g_queues.find(p->second);
    return it == g_queues.end() ? nullptr : it->second;
}

/* one job: decode the binary from the descriptor header and run it as lifted SPU code */
static bool run_job(Queue* q, const Job& j)
{
    const uint32_t ea_bin = (uint32_t)(r64(j.ea + 0x00) & ~1ull);
    const uint32_t size_bin = (uint32_t)r16(j.ea + 0x08) << 4;
    if (!ea_bin || !size_bin || size_bin > 256 * 1024) {
        fprintf(stderr, "[saud-jq] UNSUPPORTED job 0x%08X (queue 0x%08X): bad descriptor eaBinary=0x%08X sizeBinary=%u\n",
                j.ea, q->ea, ea_bin, size_bin);
        return false;
    }
    if (log_first("job", 16))
        fprintf(stderr, "[saud-jq] job #%llu 0x%08X (queue 0x%08X port 0x%08X): binary 0x%08X size %u fp=0x%016llX desc %u B\n",
                (unsigned long long)j.seq, j.ea, q->ea, j.port, ea_bin, size_bin,
                (unsigned long long)fnv(G(ea_bin), size_bin), j.size);
    const int ran = spu_workload_dispatch_job(G(ea_bin), size_bin, j.ea, j.size);
    if (!ran) {
        static std::atomic<unsigned> n{0};
        if (n++ < 64)
            fprintf(stderr, "[saud-jq] UNSUPPORTED job 0x%08X (queue 0x%08X): no lifted code for job binary 0x%08X size %u "
                    "fp=0x%016llX -- the job did NOT run (SPU_DUMP_MISS saves it for lifting)\n",
                    j.ea, q->ea, ea_bin, size_bin, (unsigned long long)fnv(G(ea_bin), size_bin));
        return false;
    }
    return true;
}

/* Several job queues can be live at once (SW3Z 2026-12-02: the 2-player split-screen demo creates two, one per view).
 * Each worker gets its OWN SPU number (titles key per-SPU resources such as output rings on cellSpursGetCurrentSpuId;
 * two workers that both claimed SPU 5 shared them), and job EXECUTION is serialised across queues: spurs_job.c keeps
 * process-wide state for the job that just ran (s_job_ls, its handle), so two jobs must not run at the same instant.
 * Order inside each queue is unchanged (one worker per queue, FIFO). */
static std::mutex g_exec_mu;
static std::atomic<unsigned> g_next_spu{0};
static void worker_main(Queue* q)
{
    const uint32_t spu = 5 - (g_next_spu++ % 5);     /* 5, 4, 3, 2, 1, 5, ...: distinct for up to five live queues */
    spurs_job_set_spu_num(spu);
    fprintf(stderr, "[saud-jq] queue 0x%08X worker started on SPU %u\n", q->ea, spu);
    for (;;) {
        Job j;
        {
            std::unique_lock<std::mutex> l(q->m);
            q->cv.wait(l, [&] { return !q->q.empty() || q->shutdown; });
            if (q->q.empty() && q->shutdown) break;
            j = q->q.front(); q->q.pop_front();
        }
        bool ok;
        { std::lock_guard<std::mutex> x(g_exec_mu); ok = run_job(q, j); }
        {
            std::lock_guard<std::mutex> l(q->m);
            q->done++; q->port_done[j.port]++;
            if (!ok) { q->failed++; q->port_failed[j.port]++; }
        }
        q->cv.notify_all();
        const uint64_t t = ++g_jobs_total;
        if ((t & 4095) == 0)
            fprintf(stderr, "[saud-jq] queue 0x%08X: %llu jobs pushed, %llu done, %llu failed\n", q->ea,
                    (unsigned long long)q->pushed, (unsigned long long)q->done, (unsigned long long)q->failed);
    }
    { std::lock_guard<std::mutex> l(q->m); q->exited = true; }
    q->cv.notify_all();
    fprintf(stderr, "[saud-jq] queue 0x%08X worker exited: %llu jobs pushed, %llu done, %llu failed\n", q->ea,
            (unsigned long long)q->pushed, (unsigned long long)q->done, (unsigned long long)q->failed);
}

static uint32_t push_jobs(uint32_t port, uint32_t first_ea, uint32_t count, uint32_t size, bool sync)
{
    uint32_t jq = 0;
    Queue* q = queue_of_port(port, &jq);
    if (!q) return JQE_SRCH;
    if (!first_ea || !count || size < 0x30 || size > 4096) return JQE_INVAL;
    {
        std::lock_guard<std::mutex> l(q->m);
        if (q->shutdown) return JQE_STAT;
        for (uint32_t i = 0; i < count; i++) {
            q->q.push_back(Job{first_ea + i * size, size, port, q->pushed++});
            q->port_pushed[port]++;
        }
    }
    q->cv.notify_all();
    if (sync) {
        std::unique_lock<std::mutex> l(q->m);
        const uint64_t target = q->port_pushed[port];
        q->cv.wait(l, [&] { return q->port_done[port] >= target; });
        if (q->port_failed[port]) return JQE_ABORT;
    }
    return JQ_OK;
}

/* ------------------------------------------------------------ attributes */
/* int cellSpursJobQueueAttributeInitialize(CellSpursJobQueueAttribute *attr) */
static void h_attr_init(ppu_context* ctx)
{
    const uint32_t a = A(ctx, 0);
    if (!a) { ret(ctx, JQE_NULL); return; }
    memset(G(a), 0, AT_END);
    w32(a + AT_MAGIC, ATTR_MAGIC); w32(a + AT_MAX_GRAB, 1); w32(a + AT_MAX_ON_SPU, 1); w32(a + AT_MAX_DESC, 256);
    if (log_first("attr_init")) fprintf(stderr, "[saud-jq] AttributeInitialize(attr=0x%08X)\n", a);
    ret(ctx, JQ_OK);
}
static void set_field(ppu_context* ctx, const char* name, uint32_t off, uint32_t v)
{
    const uint32_t a = A(ctx, 0);
    if (!a) { ret(ctx, JQE_NULL); return; }
    if (r32(a + AT_MAGIC) != ATTR_MAGIC) { ret(ctx, JQE_INVAL); return; }
    w32(a + off, v);
    if (log_first(name)) fprintf(stderr, "[saud-jq] %s(attr=0x%08X, %u)\n", name, a, v);
    ret(ctx, JQ_OK);
}
static void set_flag(ppu_context* ctx, const char* name, uint32_t bit)
{
    const uint32_t a = A(ctx, 0);
    if (!a) { ret(ctx, JQE_NULL); return; }
    if (r32(a + AT_MAGIC) != ATTR_MAGIC) { ret(ctx, JQE_INVAL); return; }
    uint32_t f = r32(a + AT_FLAGS);
    f = (A(ctx, 1) & 0xFF) ? (f | bit) : (f & ~bit);
    w32(a + AT_FLAGS, f);
    if (log_first(name)) fprintf(stderr, "[saud-jq] %s(attr=0x%08X, %u)\n", name, a, A(ctx, 1) & 0xFF);
    ret(ctx, JQ_OK);
}
static void h_attr_max_grab(ppu_context* ctx) { set_field(ctx, "AttributeSetMaxGrab", AT_MAX_GRAB, A(ctx, 1)); }
static void h_attr_max_desc(ppu_context* ctx) { set_field(ctx, "AttributeSetMaxSizeJobDescriptor", AT_MAX_DESC, A(ctx, 1)); }
static void h_attr_grab_params(ppu_context* ctx)
{
    /* (attr, maxNumJobsOnASpu, maxGrab) */
    const uint32_t a = A(ctx, 0);
    if (!a) { ret(ctx, JQE_NULL); return; }
    if (r32(a + AT_MAGIC) != ATTR_MAGIC) { ret(ctx, JQE_INVAL); return; }
    w32(a + AT_MAX_ON_SPU, A(ctx, 1)); w32(a + AT_MAX_GRAB, A(ctx, 2));
    if (log_first("grab")) fprintf(stderr, "[saud-jq] AttributeSetGrabParameters(attr=0x%08X, onSpu=%u, grab=%u)\n", a, A(ctx, 1), A(ctx, 2));
    ret(ctx, JQ_OK);
}
static void h_attr_entry_lock(ppu_context* ctx) { set_flag(ctx, "AttributeSetSubmitWithEntryLock", F_ENTRY_LOCK); }
static void h_attr_busy_wait(ppu_context* ctx) { set_flag(ctx, "AttributeSetDoBusyWaiting", F_BUSY_WAIT); }
static void h_attr_halt(ppu_context* ctx) { set_flag(ctx, "AttributeSetIsHaltOnError", F_HALT_ON_ERROR); }
static void h_attr_memcheck(ppu_context* ctx) { set_flag(ctx, "AttributeSetIsJobTypeMemoryCheck", F_MEM_CHECK); }

/* ------------------------------------------------------------ queue */
/* int _cellSpursCreateJobQueue(u32 revision, u32 sdkVersion, CellSpurs *spurs, CellSpursJobQueue *jq,
 *                              const CellSpursJobQueueAttribute *attr, ...) -- SW3Z: (2, 0x330000, spurs, jq, attr, ...) */
static void h_create(ppu_context* ctx)
{
    const uint32_t spurs = A(ctx, 2), jq = A(ctx, 3), attr = A(ctx, 4);
    fprintf(stderr, "[saud-jq] _cellSpursCreateJobQueue(rev=%u sdk=0x%X spurs=0x%08X jq=0x%08X attr=0x%08X r8=0x%08X r9=0x%08X r10=0x%08X)\n",
            A(ctx, 0), A(ctx, 1), spurs, jq, attr, A(ctx, 5), A(ctx, 6), A(ctx, 7));
    if (!spurs || !jq) { ret(ctx, JQE_NULL); return; }
    Queue* q = new Queue();
    q->ea = jq; q->spurs = spurs;
    if (attr && r32(attr + AT_MAGIC) == ATTR_MAGIC) { q->max_desc = r32(attr + AT_MAX_DESC); q->flags = r32(attr + AT_FLAGS); }
    {
        std::lock_guard<std::mutex> l(g_mu);
        if (g_queues.count(jq)) { delete q; ret(ctx, JQE_STAT); return; }
        g_queues[jq] = q;
    }
    w32(jq + 0x00, JQ_MAGIC);
    q->worker = std::thread(worker_main, q);
    ret(ctx, JQ_OK);
}
/* int cellSpursShutdownJobQueue(CellSpursJobQueue *jq) */
static void h_shutdown(ppu_context* ctx)
{
    const uint32_t jq = A(ctx, 0);
    Queue* q = queue_of(jq);
    fprintf(stderr, "[saud-jq] cellSpursShutdownJobQueue(jq=0x%08X)%s\n", jq, q ? "" : " -- unknown queue");
    if (!q) { ret(ctx, JQE_SRCH); return; }
    { std::lock_guard<std::mutex> l(q->m); q->shutdown = true; }
    q->cv.notify_all();
    ret(ctx, JQ_OK);
}
/* int cellSpursJoinJobQueue(CellSpursJobQueue *jq, int *exitCode) */
static void h_join(ppu_context* ctx)
{
    const uint32_t jq = A(ctx, 0), exit_ea = A(ctx, 1);
    Queue* q = queue_of(jq);
    if (!q) { ret(ctx, JQE_SRCH); return; }
    {
        std::unique_lock<std::mutex> l(q->m);
        q->cv.wait(l, [&] { return q->exited; });
    }
    if (q->worker.joinable()) q->worker.join();
    const bool bad = q->failed != 0;
    if (exit_ea) w32(exit_ea, bad ? JQE_ABORT : 0);
    fprintf(stderr, "[saud-jq] cellSpursJoinJobQueue(jq=0x%08X) -> %s (%llu jobs, %llu failed)\n", jq, bad ? "ABORT" : "OK",
            (unsigned long long)q->done, (unsigned long long)q->failed);
    { std::lock_guard<std::mutex> l(g_mu); g_queues.erase(jq); }
    /* the Queue object is kept (never freed): a port the title forgot to destroy may still point at it */
    ret(ctx, bad ? JQE_ABORT : JQ_OK);
}

/* ------------------------------------------------------------ port2 */
/* int cellSpursJobQueuePort2Create(CellSpursJobQueuePort2 *port, CellSpursJobQueue *jq) */
static void h_port2_create(ppu_context* ctx)
{
    const uint32_t port = A(ctx, 0), jq = A(ctx, 1);
    if (log_first("port2_create", 8))
        fprintf(stderr, "[saud-jq] Port2Create(port=0x%08X jq=0x%08X r5=0x%08X)\n", port, jq, A(ctx, 2));
    if (!port) { ret(ctx, JQE_NULL); return; }
    std::lock_guard<std::mutex> l(g_mu);
    uint32_t target = g_queues.count(jq) ? jq : 0;
    if (!target && g_queues.size() == 1) target = g_queues.begin()->first;   /* argument order not proven: one queue */
    if (!target) { fprintf(stderr, "[saud-jq] Port2Create: no job queue at 0x%08X\n", jq); ret(ctx, JQE_SRCH); return; }
    g_ports[port] = target;
    w32(port + 0x00, PORT_MAGIC);
    ret(ctx, JQ_OK);
}
/* int cellSpursJobQueuePort2Destroy(CellSpursJobQueuePort2 *port): waits for the port's jobs first */
static void h_port2_destroy(ppu_context* ctx)
{
    const uint32_t port = A(ctx, 0);
    Queue* q = queue_of_port(port);
    if (!q) { ret(ctx, JQE_SRCH); return; }
    {
        std::unique_lock<std::mutex> l(q->m);
        const uint64_t target = q->port_pushed[port];
        q->cv.wait(l, [&] { return q->port_done[port] >= target || q->exited; });
    }
    { std::lock_guard<std::mutex> l(g_mu); g_ports.erase(port); }
    if (log_first("port2_destroy", 8)) fprintf(stderr, "[saud-jq] Port2Destroy(port=0x%08X)\n", port);
    ret(ctx, JQ_OK);
}
/* int _cellSpursJobQueuePort2PushJobListBody(CellSpursJobQueuePort2 *port, CellSpursJobList *list, unsigned tag,
 *                                             unsigned flag)   CellSpursJobList = {u32 numJobs, u32 sizeOfJob, u64 eaJobList} */
static void h_port2_push_list(ppu_context* ctx)
{
    const uint32_t port = A(ctx, 0), list = A(ctx, 1);
    if (!port || !list) { ret(ctx, JQE_NULL); return; }
    const uint32_t n = r32(list + 0), size = r32(list + 4);
    const uint32_t first = (uint32_t)r64(list + 8);
    const bool sync = (A(ctx, 3) & 1) != 0;
    if (log_first("push_list", 12))
        fprintf(stderr, "[saud-jq] Port2PushJobList(port=0x%08X list=0x%08X: %u jobs x %u B at 0x%08X, tag=%u flag=0x%X)\n",
                port, list, n, size, first, A(ctx, 2), A(ctx, 3));
    ret(ctx, push_jobs(port, first, n, size, sync));
}
/* int cellSpursJobQueuePort2PushFlush(CellSpursJobQueuePort2 *port): jobs are handed to the worker at push time */
static void h_port2_flush(ppu_context* ctx)
{
    const uint32_t port = A(ctx, 0);
    if (!queue_of_port(port)) { ret(ctx, JQE_SRCH); return; }
    if (log_first("flush", 4)) fprintf(stderr, "[saud-jq] Port2PushFlush(port=0x%08X r4=0x%X)\n", port, A(ctx, 1));
    ret(ctx, JQ_OK);
}
/* int cellSpursJobQueuePort2Sync(CellSpursJobQueuePort2 *port, unsigned mask): waits for every job pushed through it */
static void h_port2_sync(ppu_context* ctx)
{
    const uint32_t port = A(ctx, 0);
    Queue* q = queue_of_port(port);
    if (!q) { ret(ctx, JQE_SRCH); return; }
    uint64_t failed;
    {
        std::unique_lock<std::mutex> l(q->m);
        const uint64_t target = q->port_pushed[port];
        q->cv.wait(l, [&] { return q->port_done[port] >= target || q->exited; });
        failed = q->port_failed[port]; q->port_failed[port] = 0;
    }
    if (log_first("sync", 6)) fprintf(stderr, "[saud-jq] Port2Sync(port=0x%08X mask=0x%X) -> %s\n", port, A(ctx, 1), failed ? "ABORT" : "OK");
    ret(ctx, failed ? JQE_ABORT : JQ_OK);
}
}  /* namespace saud_jq */

static void saud_register_jq_overrides(void)
{
    const char* e = getenv("SAUD_JQ_OFF");
    if (e && *e && *e != '0') { fprintf(stderr, "[saud-jq] SAUD_JQ_OFF=1: job queue overrides not registered\n"); return; }
    ps3_hle_register_ctx(0x43DDAB4Fu, "cellSpursJobQueueAttributeInitialize[saud-jq]", saud_jq::h_attr_init);
    ps3_hle_register_ctx(0x5FB9B05Du, "cellSpursJobQueueAttributeSetMaxGrab[saud-jq]", saud_jq::h_attr_max_grab);
    ps3_hle_register_ctx(0x0F03F712u, "cellSpursJobQueueAttributeSetSubmitWithEntryLock[saud-jq]", saud_jq::h_attr_entry_lock);
    ps3_hle_register_ctx(0x0582338Au, "cellSpursJobQueueAttributeSetDoBusyWaiting[saud-jq]", saud_jq::h_attr_busy_wait);
    ps3_hle_register_ctx(0xFF03CC79u, "cellSpursJobQueueAttributeSetIsHaltOnError[saud-jq]", saud_jq::h_attr_halt);
    ps3_hle_register_ctx(0x742CEC0Du, "cellSpursJobQueueAttributeSetIsJobTypeMemoryCheck[saud-jq]", saud_jq::h_attr_memcheck);
    ps3_hle_register_ctx(0x1686957Eu, "cellSpursJobQueueAttributeSetMaxSizeJobDescriptor[saud-jq]", saud_jq::h_attr_max_desc);
    ps3_hle_register_ctx(0xE70F874Eu, "cellSpursJobQueueAttributeSetGrabParameters[saud-jq]", saud_jq::h_attr_grab_params);
    ps3_hle_register_ctx(0xF244E799u, "_cellSpursCreateJobQueue[saud-jq]", saud_jq::h_create);
    ps3_hle_register_ctx(0x8C97A96Cu, "cellSpursShutdownJobQueue[saud-jq]", saud_jq::h_shutdown);
    ps3_hle_register_ctx(0x8CE4CFFAu, "cellSpursJoinJobQueue[saud-jq]", saud_jq::h_join);
    ps3_hle_register_ctx(0xF11FE0F1u, "cellSpursJobQueuePort2Create[saud-jq]", saud_jq::h_port2_create);
    ps3_hle_register_ctx(0xC485D207u, "cellSpursJobQueuePort2Destroy[saud-jq]", saud_jq::h_port2_destroy);
    ps3_hle_register_ctx(0xB53436E7u, "_cellSpursJobQueuePort2PushJobListBody[saud-jq]", saud_jq::h_port2_push_list);
    ps3_hle_register_ctx(0xBFEA28ABu, "cellSpursJobQueuePort2PushFlush[saud-jq]", saud_jq::h_port2_flush);
    ps3_hle_register_ctx(0xFACB3CEDu, "cellSpursJobQueuePort2Sync[saud-jq]", saud_jq::h_port2_sync);
    fprintf(stderr, "[saud-jq] SPURS job queue overrides registered (16 entry points; jobs run as lifted SPU code)\n");
}
