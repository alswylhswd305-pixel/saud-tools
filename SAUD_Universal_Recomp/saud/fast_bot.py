"""saud.fast_bot -- two-tier fast-play bot + checkpoint / opt-in turbo test helper (standalone, additive).

  python -m saud.fast_bot actions                                  print the discrete action space (9 stick states x 8 buttons)
  python -m saud.fast_bot env [--turbo] [--saves DIR]              print the env a sandbox test run should use
  python -m saud.fast_bot checkpoint SRC [--dest DIR] [--title T]  copy a checkpoint save into a sandbox saves/ dir (never overwrites, never deletes)
  python -m saud.fast_bot simulate [--steps N] [--seed S]          offline demo of the controller against a fake game (no game launched)
  python -m saud.fast_bot run [--title T] [--pad FILE] [--seconds N] [--turbo-guard]
                                                                   drive the PAD_FILE of ONE already-live session (see below)

Design
  Tier 1 (fast loop, pure Python): every step picks one discrete action = (stick direction, button) and writes one PAD_FILE
    line in exactly the format saud.play_session uses ("0xMASK n [LX LY]", stick-only uses the STICK bit 0x10000, 128/128 =
    centre). It maximises measured progress (KO / score counter), and on a stall (no progress for N steps) or a hit (HP drop)
    it rotates the direction / dodges immediately, with no screen reading in the loop.
  Tier 2 (smart layer): only on a stall or every `interval` seconds it asks a pluggable reader (screenshot / minimap / memory
    reader returning a list of Target) for targets and ranks them: DEFEND_OBJECTIVE 100 > NEAREST_BOSS 80 > NEAREST_ENEMY 50
    (ties: nearer first). The reader runs in a worker thread, so a slow reader never blocks the fast loop; the loop uses the
    last finished decision.
  Checkpoint helper: a saved-battle folder is COPIED (missing files only) into a sandbox saves/ dir so a test skips the ~200 s
    of menus. Nothing is overwritten or deleted. By default it goes to <work>/<title>/fast_bot_sandbox/saves, NOT into the
    live play_session sandbox, so it never touches a running session.
  Turbo (opt-in, tests only): env SAUD_MODE=turbo (build/lift workers = cores - 2, see saud.turbo), SAUD_TEST_TURBO=1,
    D3D12_VSYNC=0 (the shared D3D12 backend's real VSync knob) and PS3_VSYNC=0 (alias flag). Normal play never sets them.
    TurboGuard watches frame counter samples and asks for a 1x relaunch when the game desyncs (frames stop or run backwards).

Collision rules: `run` writes the same PAD_FILE as `play_session bot` -- never run both for one session. Nothing here deletes
anything, and no game process is started or stopped by this module.
"""
import argparse, json, math, os, random, re, shutil, sys, threading, time

WS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# --- PAD_FILE constants (identical to saud.play_session.BTN; a test asserts they stay equal) ---------------------------
BTN = {"SELECT": 0x0001, "L3": 0x0002, "R3": 0x0004, "START": 0x0008, "UP": 0x0010, "RIGHT": 0x0020, "DOWN": 0x0040,
       "LEFT": 0x0080, "L2": 0x0100, "R2": 0x0200, "L1": 0x0400, "R1": 0x0800, "TRIANGLE": 0x1000, "CIRCLE": 0x2000,
       "CROSS": 0x4000, "SQUARE": 0x8000, "STICK": 0x10000}
CENTRE = 128

# --- discrete action space -----------------------------------------------------------------------------------------------
# stick: dir_0 = up, then clockwise in 45 degree steps (full circle); NEUTRAL = centred stick
DIR_NAMES = ["dir_0", "dir_1", "dir_2", "dir_3", "dir_4", "dir_5", "dir_6", "dir_7"]
NEUTRAL = -1
_D = CENTRE + round(127 * math.sqrt(0.5))                 # 218 (diagonal, high side)
_U = CENTRE - round(127 * math.sqrt(0.5))                 # 38 (diagonal, low side)
_STICK = [(128, 0), (_D, _U), (255, 128), (_D, _D), (128, 255), (_U, _D), (0, 128), (_U, _U)]


def stick_of(direction):
    """direction 0..7 (clockwise from up) or NEUTRAL -> (lx, ly) in 0..255 (LY 0 = up, as PAD_FILE expects)"""
    if direction == NEUTRAL:
        return CENTRE, CENTRE
    return _STICK[direction % 8]


# numbered button actions; the button mapping is Warriors-style by default and replaceable (--map JSON name->button)
ACT_NONE, ACT_ATTACK, ACT_STRONG, ACT_MUSOU, ACT_JUMP, ACT_GUARD, ACT_DODGE, ACT_CONFIRM = range(8)
ACTION_NAMES = ["none", "attack", "strong", "musou", "jump", "guard", "dodge", "confirm"]
DEFAULT_MAP = {"attack": "SQUARE", "strong": "TRIANGLE", "musou": "CIRCLE", "jump": "CROSS", "guard": "R1",
               "dodge": "R2", "confirm": "CIRCLE", "none": ""}
N_ACTIONS = len(ACTION_NAMES) * 9                      # 9 stick states x 8 buttons = 72


def encode(direction, act):
    return (direction + 1) * len(ACTION_NAMES) + act   # 0..71 ; direction -1 (neutral) -> block 0


def decode(idx):
    return idx // len(ACTION_NAMES) - 1, idx % len(ACTION_NAMES)


def pad_command(direction, act, hold=5, mapping=None):
    """one PAD_FILE line, same format as saud.play_session.write_pad: '0xMASK n [LX LY]\\n'"""
    m = mapping or DEFAULT_MAP
    mask = 0
    name = ACTION_NAMES[act]
    for part in (m.get(name) or "").upper().split("+"):
        if part:
            mask |= BTN[part]
    lx, ly = stick_of(direction)
    if mask == 0:
        mask = BTN["STICK"]                            # stick-only (or idle) command, as play_session.cmd_stick
    return f"0x{mask:X} {int(hold)} {lx} {ly}\n"


class PadWriter:
    """writes PAD_FILE commands; waits until the previous one was taken (file emptied) like play_session.write_pad"""
    def __init__(self, path, mapping=None, wait=True, timeout=5.0):
        self.path, self.mapping, self.wait, self.timeout = path, mapping, wait, timeout
        self.sent = 0

    def send(self, direction, act, hold=5):
        t0 = time.time()
        while self.wait and os.path.isfile(self.path) and os.path.getsize(self.path) > 0 and time.time() - t0 < self.timeout:
            time.sleep(0.02)
        line = pad_command(direction, act, hold, self.mapping)
        with open(self.path, "w") as f:
            f.write(line)
        self.sent += 1
        return line


# --- smart priority layer ------------------------------------------------------------------------------------------------
DEFEND_OBJECTIVE, NEAREST_BOSS, NEAREST_ENEMY = 100, 80, 50
PRIORITY = {"objective": DEFEND_OBJECTIVE, "boss": NEAREST_BOSS, "enemy": NEAREST_ENEMY}


class Target:
    """a thing on the map: kind in objective|boss|enemy, (dx, dy) = offset from the player, +x right, +y UP on screen"""
    def __init__(self, kind, dx, dy, urgent=False):
        self.kind, self.dx, self.dy, self.urgent = kind, float(dx), float(dy), urgent

    @property
    def dist(self):
        return math.hypot(self.dx, self.dy)

    @property
    def priority(self):
        return PRIORITY.get(self.kind, 0)

    def __repr__(self):
        return f"Target({self.kind},{self.dx:g},{self.dy:g})"


def direction_to(dx, dy):
    """nearest of the 8 stick directions (0 = up, clockwise) for an offset with +y up; None if the offset is ~0"""
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return None
    ang = math.degrees(math.atan2(dx, dy)) % 360       # 0 = up, 90 = right
    return int(round(ang / 45.0)) % 8


def rank(targets):
    """DEFEND_OBJECTIVE(100) -> NEAREST_BOSS(80) -> NEAREST_ENEMY(50); within a class the nearer first"""
    return sorted(targets, key=lambda t: (-t.priority, t.dist))


class SmartLayer:
    """invoked only on stall or every `interval` s; reader() -> list[Target] (screenshot / minimap / memory reader).
    threaded=True runs the reader in a worker so the fast loop never waits for it."""
    def __init__(self, reader=None, interval=4.0, threaded=True, clock=time.time):
        self.reader, self.interval, self.threaded, self.clock = reader, interval, threaded, clock
        self.best, self.last_run, self.calls = None, -1e18, 0
        self._busy = threading.Event(); self._lock = threading.Lock()

    def _work(self):
        try:
            ts = self.reader() or []
            with self._lock:
                self.best = rank(ts)[0] if ts else None
        finally:
            self._busy.clear()

    def poll(self, stalled=False):
        """called by the fast loop each step; cheap. -> latest chosen Target or None"""
        now = self.clock()
        if self.reader and not self._busy.is_set() and (stalled or now - self.last_run >= self.interval):
            self.last_run = now; self.calls += 1; self._busy.set()
            if self.threaded:
                threading.Thread(target=self._work, daemon=True).start()
            else:
                self._work()
        with self._lock:
            return self.best

    def wait(self, timeout=2.0):
        t0 = time.time()
        while self._busy.is_set() and time.time() - t0 < timeout:
            time.sleep(0.005)


# --- fast tier -----------------------------------------------------------------------------------------------------------
class Obs:
    """what the fast loop can read cheaply each step: progress counter (KO/score), hp (optional), frame counter"""
    def __init__(self, progress=0, hp=None, frame=None):
        self.progress, self.hp, self.frame = progress, hp, frame


class FastBot:
    """Tier 1. step(obs) -> (direction, act). Rules, in order:
       1. hit (hp dropped)           -> dodge, away from the current heading
       2. stalled (no progress gain) -> ask the smart layer; rotate heading by 3 (135 deg), jump to break contact
       3. smart target known         -> walk towards it, attack; strong attack every 4th hit, musou every `musou_every`
       4. otherwise                  -> keep heading, attack combo; heading turns by 1 every `wander_every` steps"""
    def __init__(self, smart=None, stall_steps=12, musou_every=30, wander_every=25, seed=None):
        self.smart, self.stall_steps, self.musou_every, self.wander_every = smart, stall_steps, musou_every, wander_every
        self.rng = random.Random(seed)
        self.heading = self.rng.randrange(8)
        self.n = 0; self.best = None; self.since_gain = 0; self.last_hp = None
        self.hits = self.stalls = self.gains = 0; self.last_reason = "init"; self.combo = 0

    def step(self, obs):
        self.n += 1
        gained = self.best is None or obs.progress > self.best
        if gained:
            if self.best is not None:
                self.gains += 1
            self.best, self.since_gain = obs.progress, 0
        else:
            self.since_gain += 1
        hit = self.last_hp is not None and obs.hp is not None and obs.hp < self.last_hp
        if obs.hp is not None:
            self.last_hp = obs.hp
        stalled = self.since_gain >= self.stall_steps
        target = self.smart.poll(stalled) if self.smart else None
        if hit:
            self.hits += 1; self.last_reason = "hit"
            self.heading = (self.heading + 4) % 8
            return self.heading, ACT_DODGE
        if stalled:
            self.stalls += 1; self.since_gain = 0; self.last_reason = "stall"
            self.heading = (self.heading + 3) % 8
            return self.heading, ACT_JUMP
        if target is not None:
            d = direction_to(target.dx, target.dy)
            if d is not None:
                self.heading = d
            self.last_reason = "target:" + target.kind
        else:
            if self.n % self.wander_every == 0:
                self.heading = (self.heading + 1) % 8
            self.last_reason = "wander"
        self.combo += 1
        if self.musou_every and self.n % self.musou_every == 0:
            return self.heading, ACT_MUSOU
        return self.heading, (ACT_STRONG if self.combo % 4 == 0 else ACT_ATTACK)


# --- progress observer (log based; optional) ---------------------------------------------------------------------------
FLIPS_RE = re.compile(r"\[(?:sf-frame|D3D12 drops)\] flips=(\d+)")


class LogObserver:
    """reads the live log tail: frame counter from the shared D3D12 stats line and an optional progress regex (e.g. KO count)"""
    def __init__(self, log_path, progress_re=r"KO[^0-9\n]{0,12}(\d+)", hp_re=None, tail=65536):
        self.path, self.tail = log_path, tail
        self.p_re = re.compile(progress_re) if progress_re else None
        self.h_re = re.compile(hp_re) if hp_re else None

    def read(self):
        try:
            with open(self.path, "rb") as f:
                f.seek(0, os.SEEK_END); size = f.tell(); f.seek(max(0, size - self.tail))
                txt = f.read().decode("utf-8", "replace")
        except OSError:
            return Obs()
        fl = FLIPS_RE.findall(txt)
        pr = self.p_re.findall(txt) if self.p_re else []
        hp = self.h_re.findall(txt) if self.h_re else []
        return Obs(int(pr[-1]) if pr else 0, float(hp[-1]) if hp else None, int(fl[-1]) if fl else None)


# --- checkpoint + turbo helpers -------------------------------------------------------------------------------------------
def copy_checkpoint(src, dest):
    """copy a checkpoint save folder into dest (a sandbox saves/ dir). Only creates; an existing file is NEVER overwritten
    and nothing is deleted. -> dict(copied=[...], skipped=[...])"""
    src, dest = os.path.abspath(src), os.path.abspath(dest)
    if not os.path.isdir(src):
        raise FileNotFoundError(f"checkpoint folder not found: {src}")
    if dest == src or dest.startswith(src + os.sep):
        raise ValueError("destination must not be the checkpoint folder or inside it")
    copied, skipped = [], []
    for d, _, fs in os.walk(src):
        rel = os.path.relpath(d, src)
        out = dest if rel == "." else os.path.join(dest, rel)
        os.makedirs(out, exist_ok=True)
        for f in fs:
            t = os.path.join(out, f)
            if os.path.exists(t):
                skipped.append(t)
            else:
                shutil.copy2(os.path.join(d, f), t); copied.append(t)
    return dict(copied=copied, skipped=skipped)


def sandbox_env(turbo=False, saves_dir=None, base=None):
    """env additions for a sandbox TEST run. turbo is strictly opt-in; without it only the save dir may be set.
    PS3_HLE_UNRESOLVED=fail is always forced (owner rule: no fake success)."""
    env = dict(base or {})
    if saves_dir:
        env["PS3_SAVEDATA_DIR"] = os.path.abspath(saves_dir)
    if turbo:
        env.update({"SAUD_MODE": "turbo", "SAUD_TEST_TURBO": "1", "D3D12_VSYNC": "0", "PS3_VSYNC": "0"})
    env["PS3_HLE_UNRESOLVED"] = "fail"
    return env


TURBO_KEYS = ("SAUD_MODE", "SAUD_TEST_TURBO", "D3D12_VSYNC", "PS3_VSYNC")


def env_1x(env):
    """the same env with every turbo knob removed (clean fallback to normal 60 fps)"""
    return {k: v for k, v in env.items() if k not in TURBO_KEYS}


class TurboGuard:
    """feed (frame_counter, wall_seconds) samples; trips when the game looks desynced: counter frozen for `freeze_s`
    wall seconds, counter going backwards, or fps below `min_fps` while turbo is on. -> should_fallback / reason"""
    def __init__(self, freeze_s=15.0, min_fps=20.0):
        self.freeze_s, self.min_fps = freeze_s, min_fps
        self.prev = None; self.frozen_since = None; self.tripped = False; self.reason = ""

    def update(self, frame, t):
        if frame is None or self.tripped:
            return self.tripped
        if self.prev is not None:
            pf, pt = self.prev
            if frame < pf:
                self._trip("frame counter went backwards")
            elif frame == pf:
                self.frozen_since = self.frozen_since if self.frozen_since is not None else pt
                if t - self.frozen_since >= self.freeze_s:
                    self._trip(f"frame counter frozen for {t - self.frozen_since:.0f}s")
            else:
                self.frozen_since = None
                if t > pt and (frame - pf) / (t - pt) < self.min_fps:
                    self._trip(f"fps {(frame - pf) / (t - pt):.1f} < {self.min_fps}")
        self.prev = (frame, t)
        return self.tripped

    def _trip(self, why):
        self.tripped, self.reason = True, why

    @property
    def should_fallback(self):
        return self.tripped


# --- CLI -----------------------------------------------------------------------------------------------------------------
def _default_paths(work, title):
    w = os.path.join(work, title)
    return dict(w=w, pad=os.path.join(w, "sandbox", "pad_live.txt"), live=os.path.join(w, "sandbox", "live.json"),
                sandbox=os.path.join(w, "fast_bot_sandbox"))


def _default_work():
    try:
        sys.path.insert(0, WS)
        from saud.autoconv import DEFAULT_WORK
        return DEFAULT_WORK
    except Exception:
        return os.path.join(WS, "work")


class FakeGame:
    """tiny offline model used by `simulate` and the tests: enemies in a plane, KO when the bot faces + hits one"""
    def __init__(self, seed=0):
        self.rng = random.Random(seed); self.ko = 0; self.hp = 100.0; self.frame = 0
        self.enemy_dir = self.rng.randrange(8); self.walls = 0

    def apply(self, direction, act):
        self.frame += 5
        if act in (ACT_ATTACK, ACT_STRONG, ACT_MUSOU) and direction == self.enemy_dir:
            self.ko += 1; self.enemy_dir = self.rng.randrange(8)
        if act == ACT_MUSOU:
            self.ko += 2
        if self.rng.random() < 0.05:
            self.hp -= 5

    def obs(self):
        return Obs(self.ko, self.hp, self.frame)


def cmd_simulate(a):
    g = FakeGame(a.seed)
    smart = SmartLayer(lambda: [Target("enemy", *{0: (0, 1), 1: (1, 1), 2: (1, 0), 3: (1, -1), 4: (0, -1), 5: (-1, -1),
                                                    6: (-1, 0), 7: (-1, 1)}[g.enemy_dir])], interval=0, threaded=False)
    for label, bot in (("fast only", FastBot(None, seed=a.seed)), ("fast + smart", FastBot(smart, seed=a.seed))):
        g = FakeGame(a.seed)
        smart.reader = (lambda: [Target("enemy", *{0: (0, 1), 1: (1, 1), 2: (1, 0), 3: (1, -1), 4: (0, -1), 5: (-1, -1),
                                                     6: (-1, 0), 7: (-1, 1)}[g.enemy_dir])])
        for _ in range(a.steps):
            d, act = bot.step(g.obs()); g.apply(d, act)
        print(f"{label}: steps {a.steps}  KO {g.ko}  hits {bot.hits}  stalls {bot.stalls}  last '{bot.last_reason}'")


def cmd_run(a):
    work = a.work or _default_work()
    P = _default_paths(work, a.title)
    pad = a.pad or P["pad"]
    if not a.pad:
        if not os.path.isfile(P["live"]):
            raise SystemExit("no live play_session found (and no --pad given); start a session first")
        log = json.load(open(P["live"])).get("log")
    else:
        log = a.log
    if not os.path.isfile(pad):
        raise SystemExit(f"PAD_FILE not found: {pad}")
    mapping = dict(DEFAULT_MAP, **json.load(open(a.map))) if a.map else None
    bot = FastBot(SmartLayer(None), seed=a.seed)
    out = PadWriter(pad, mapping)
    obs_src = LogObserver(log, a.progress_regex) if log else None
    guard = TurboGuard() if a.turbo_guard else None
    t_end = time.time() + a.seconds
    print(f"fast_bot run: pad {pad}; log {log}; {a.seconds}s (do NOT run play_session bot at the same time)")
    while time.time() < t_end:
        o = obs_src.read() if obs_src else Obs()
        if guard and guard.update(o.frame, time.time()):
            print("turbo guard tripped: " + guard.reason + " -> relaunch at 1x (env_1x)"); break
        d, act = bot.step(o); out.send(d, act, a.hold)
    print(f"done: {out.sent} commands, hits {bot.hits}, stalls {bot.stalls}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="saud.fast_bot")
    ap.add_argument("--work", default=None); ap.add_argument("--title", default="BLJM60313")
    ap.add_argument("--turbo", action="store_true", help="opt-in test turbo env (SAUD_MODE=turbo, SAUD_TEST_TURBO=1, D3D12_VSYNC=0)")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("actions")
    p = sp.add_parser("env"); p.add_argument("--saves")
    p = sp.add_parser("checkpoint"); p.add_argument("src"); p.add_argument("--dest")
    p = sp.add_parser("simulate"); p.add_argument("--steps", type=int, default=400); p.add_argument("--seed", type=int, default=1)
    p = sp.add_parser("run"); p.add_argument("--pad"); p.add_argument("--log"); p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--hold", type=int, default=5); p.add_argument("--seed", type=int); p.add_argument("--map")
    p.add_argument("--progress-regex", default=r"KO[^0-9\n]{0,12}(\d+)"); p.add_argument("--turbo-guard", action="store_true")
    a = ap.parse_args(argv)
    work = a.work or _default_work()
    if a.cmd == "actions":
        print("stick: neutral=128,128; " + ", ".join(f"{DIR_NAMES[i]}={stick_of(i)}" for i in range(8)))
        print("buttons: " + ", ".join(f"{i}={ACTION_NAMES[i]}({DEFAULT_MAP[ACTION_NAMES[i]] or '-'})" for i in range(8)))
        print(f"{N_ACTIONS} discrete actions = (direction+1)*8 + button")
    elif a.cmd == "env":
        for k, v in sandbox_env(a.turbo, a.saves).items():
            print(f"{k}={v}")
    elif a.cmd == "checkpoint":
        dest = a.dest or os.path.join(_default_paths(work, a.title)["sandbox"], "saves")
        r = copy_checkpoint(a.src, dest)
        print(f"checkpoint -> {dest}: copied {len(r['copied'])}, skipped existing {len(r['skipped'])}")
        print("launch the test with: " + " ".join(f"{k}={v}" for k, v in sandbox_env(a.turbo, dest).items()))
    elif a.cmd == "simulate":
        cmd_simulate(a)
    elif a.cmd == "run":
        a.work = a.work
        cmd_run(a)


if __name__ == "__main__":
    main()
