"""What the machine and the agent were doing, so an error can be traced after it.

WHY SAMPLING AND DUMPING ARE DIFFERENT THINGS

A sample is cheap and constant: temperatures, memory, disk, load, whether the
four services are up, what the agent is in the middle of. One a minute, kept
for a day. Its job is to answer "what was happening in the ten minutes before
this went wrong", which is the question you cannot ask afterwards unless
something was already writing it down.

A dump is expensive and rare: everything a sample has, plus the recent
journal, the last cycles and actions, the state of every unit, and the tail of
the composer's own log. It fires on an error or an alarm, when the extra cost
is obviously worth paying.

Four freezes in two days were unexplainable because nothing was recording. The
distinction matters: if this had been running, the last sample before each
freeze would have said whether memory was climbing or whether the box died
mid-stride at normal usage — software or hardware, which is the whole question.

RETENTION IS 24 HOURS

Long enough to trace last night, short enough that nobody has to think about
it. About 1,440 samples a day, a megabyte or so.
"""
import datetime as dt
import glob
import json
import os
import shutil
import threading
import subprocess
import time
import urllib.request

SCHEMA = """
CREATE TABLE IF NOT EXISTS telemetry (
  id INTEGER PRIMARY KEY, ts TEXT, kind TEXT, label TEXT, payload TEXT);
CREATE INDEX IF NOT EXISTS ix_tel_ts ON telemetry(ts);
CREATE TABLE IF NOT EXISTS telemetry_kept (
  id INTEGER PRIMARY KEY, boot TEXT, ts TEXT, kind TEXT, label TEXT, payload TEXT);
CREATE INDEX IF NOT EXISTS ix_telkept_boot ON telemetry_kept(boot);
"""

UNITS = ("llama-composer", "llama-triage", "riffle-dash", "riffle-cycle.timer",
         "riffle-restart-composer.path")


def ensure(state):
    state.db.executescript(SCHEMA)
    state.db.commit()


# ------------------------------------------------------------------ readings
def temps():
    """Read hwmon directly. `sensors` may not be installed and this cannot
    depend on it — telemetry that fails when a package is missing is telemetry
    that is absent on exactly the machine you need it from."""
    out = {}
    for p in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            name = open(os.path.join(p, "name")).read().strip()
        except OSError:
            continue
        for f in sorted(glob.glob(os.path.join(p, "temp*_input"))):
            try:
                v = int(open(f).read().strip()) / 1000.0
            except (OSError, ValueError):
                continue
            lbl = f.replace("_input", "_label")
            try:
                key = open(lbl).read().strip()
            except OSError:
                key = os.path.basename(f).replace("_input", "")
            out[f"{name}.{key}"] = round(v, 1)
    for f in sorted(glob.glob("/sys/class/thermal/thermal_zone*/temp")):
        try:
            zone = open(f.replace("temp", "type")).read().strip()
            out.setdefault(zone, round(int(open(f).read()) / 1000.0, 1))
        except (OSError, ValueError):
            continue
    return out


# --------------------------------------------------------------- more detail
# Everything below is a delta between samples, so each function keeps its last
# reading in a module global. A single reading of a monotonic counter says
# nothing; the difference between two says what happened in that minute.

# PER-CALLER, not shared.
#
# The tick thread and the error-hook dumps both read and wrote this, so a
# dump landing between two ticks consumed the tick's previous reading and
# the next tick computed its delta against the dump's timestamp instead —
# a CPU percentage over the wrong interval, reported as a minute's average.
#
# Keyed by PURPOSE, not label. "tick", "stall", "error" each keep their own
# baseline, and the cycle's two samples share one.
#
# Keying by the raw label broke the cycle's pair: "cycle-start" and
# "cycle-end" each had their own store, so the end sample never saw the
# start reading and both rows said "first sample since restart". Pairing
# them was the whole reason the end sample was added.
_LAST = {}


def _last_for(label):
    key = "cycle" if (label or "").startswith("cycle-") else (label or "tick")
    return _LAST.setdefault(key, {})


def fans():
    """hwmon fan*_input. A fan that stopped explains a freeze with no software
    cause, and nothing else in this file would show it."""
    out = {}
    for p in glob.glob("/sys/class/hwmon/hwmon*"):
        try:
            name = open(os.path.join(p, "name")).read().strip()
        except OSError:
            continue
        for f in sorted(glob.glob(os.path.join(p, "fan*_input"))):
            try:
                rpm = int(open(f).read().strip())
            except (OSError, ValueError):
                continue
            lbl = f.replace("_input", "_label")
            try:
                key = open(lbl).read().strip()
            except OSError:
                key = os.path.basename(f).replace("_input", "")
            out[f"{name}.{key}"] = rpm
    return out


def cores(label="tick"):
    """Per-core usage and clock.

    Usage comes from /proc/stat, which is cumulative since boot — so it is
    only meaningful as a difference against the previous sample. The first
    call after a restart returns clocks but no percentages, and says so rather
    than reporting zero.
    """
    now, out = {}, {"usage": {}, "mhz": {}, "throttle": {}}
    try:
        for line in open("/proc/stat"):
            if not line.startswith("cpu") or line.startswith("cpu "):
                continue
            f = line.split()
            idle = int(f[4]) + int(f[5])
            total = sum(int(x) for x in f[1:11])
            now[f[0]] = (idle, total)
    except (OSError, ValueError, IndexError):
        return out

    _store = _last_for(label)
    prev = _store.get("cpustat")
    _store["cpustat"] = now
    if prev:
        for k, (idle, total) in now.items():
            if k not in prev:
                continue
            di, dt_ = idle - prev[k][0], total - prev[k][1]
            if dt_ > 0:
                out["usage"][k] = round(100.0 * (dt_ - di) / dt_, 1)
    else:
        out["usage"] = "first sample since restart; no interval to compare"

    for d in sorted(glob.glob("/sys/devices/system/cpu/cpu[0-9]*")):
        n = os.path.basename(d)
        try:
            khz = int(open(os.path.join(d, "cpufreq/scaling_cur_freq")).read())
            out["mhz"][n] = round(khz / 1000)
        except (OSError, ValueError):
            pass
        # Monotonic since boot. A count that RISES between two samples is the
        # CPU saying it protected itself, which is evidence rather than a guess.
        for kind in ("core_throttle_count", "package_throttle_count"):
            try:
                v = int(open(os.path.join(d, "thermal_throttle", kind)).read())
                if v:
                    out["throttle"][f"{n}.{kind}"] = v
            except (OSError, ValueError):
                pass
    return out


def processes(names=("llama-server", "python3")):
    """RSS per process. Tells "the box ran out" from "one process grew"."""
    out = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            comm = open(os.path.join(d, "comm")).read().strip()
            if comm not in names:
                continue
            rss = 0
            for line in open(os.path.join(d, "status")):
                if line.startswith("VmRSS:"):
                    rss = int(line.split()[1]) // 1024
                    break
            cmd = open(os.path.join(d, "cmdline"), "rb").read()
            cmd = cmd.replace(b"\x00", b" ").decode("utf-8", "replace")[:70].strip()
            out[f"{comm}:{os.path.basename(d)}"] = {"rss_mb": rss, "cmd": cmd}
        except (OSError, ValueError, IndexError):
            continue
    return out


def diskio(label="tick"):
    """/proc/diskstats deltas. Swap is on (Q2, audit 2026-10-27), so some
    paging is normal; a sustained high write rate during generation is the
    finding: the box is squeezed for memory."""
    now, out = {}, {}
    try:
        for line in open("/proc/diskstats"):
            f = line.split()
            if len(f) < 14:
                continue
            dev = f[2]
            if not (dev.startswith("nvme") or dev.startswith("sd")):
                continue
            if dev[-1].isdigit() and "nvme" not in dev:
                continue
            now[dev] = (int(f[5]), int(f[9]), int(f[12]))   # sectors r, w, io ms
    except (OSError, ValueError, IndexError):
        return out
    _store = _last_for(label)
    prev = _store.get("diskstats")
    _store["diskstats"] = now
    if not prev:
        return {"note": "first sample since restart"}
    for dev, (r, w, ms) in now.items():
        if dev not in prev:
            continue
        out[dev] = {"read_mb": round((r - prev[dev][0]) * 512 / 1e6, 1),
                    "write_mb": round((w - prev[dev][1]) * 512 / 1e6, 1),
                    "io_ms": ms - prev[dev][2]}
    return out


def network(label="tick"):
    # Its own baseline per caller (T5, audit 2026-10-27), as diskio and cores
    # have: one shared baseline made a dump measure from the last tick.
    now, out = {}, {}
    try:
        for line in open("/proc/net/dev").read().splitlines()[2:]:
            name, _, rest = line.partition(":")
            f = rest.split()
            name = name.strip()
            if name == "lo" or len(f) < 10:
                continue
            now[name] = (int(f[0]), int(f[8]), int(f[2]), int(f[10]))
    except (OSError, ValueError, IndexError):
        return out
    _store = _last_for(label)
    prev = _store.get("netdev")
    _store["netdev"] = now
    if not prev:
        return {"note": "first sample since restart"}
    for k, (rx, tx, rerr, terr) in now.items():
        if k not in prev:
            continue
        out[k] = {"rx_mb": round((rx - prev[k][0]) / 1e6, 2),
                  "tx_mb": round((tx - prev[k][1]) / 1e6, 2),
                  "errors": (rerr - prev[k][2]) + (terr - prev[k][3])}
    return out


def memory():
    m = {}
    try:
        for line in open("/proc/meminfo"):
            k, _, v = line.partition(":")
            if k in ("MemTotal", "MemFree", "MemAvailable", "Buffers", "Cached",
                     "SwapTotal", "SwapFree", "Dirty"):
                m[k] = int(v.split()[0]) // 1024          # MiB
    except OSError:
        pass
    if "MemTotal" in m and "MemAvailable" in m:
        m["UsedMiB"] = m["MemTotal"] - m["MemAvailable"]
        m["PctUsed"] = round(100.0 * m["UsedMiB"] / m["MemTotal"], 1)
    # Swap written and read since boot, MiB (batch 55). Swap in use says how
    # much sits there, not how much traffic goes through it: on 2026-12-15
    # swap held 16.7 GB, steady, while 20 GiB went to it every ten minutes.
    try:
        for line in open("/proc/vmstat"):
            k, _, v = line.partition(" ")
            if k in ("pswpout", "pswpin"):
                m["SwapOutMiB" if k == "pswpout" else "SwapInMiB"] = int(v) * 4096 // 1048576
    except (OSError, ValueError):
        pass
    return m


def cpu():
    out = {}
    try:
        out["load1"], out["load5"], out["load15"] = [
            float(x) for x in open("/proc/loadavg").read().split()[:3]]
    except (OSError, ValueError):
        pass
    mhz = []
    try:
        for line in open("/proc/cpuinfo"):
            if line.startswith("cpu MHz"):
                mhz.append(float(line.split(":")[1]))
    except (OSError, ValueError, IndexError):
        pass
    if mhz:
        out["mhz_avg"] = round(sum(mhz) / len(mhz))
        out["mhz_max"] = round(max(mhz))
    try:
        gov = open("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").read()
        out["governor"] = gov.strip()
    except OSError:
        pass
    return out


def power(sysfs="/sys"):
    """The package's power limits in watts and the throttle counts since boot
    (batch 62). The limits are read from the powercap files, which any user
    may read; the package count is per package, so cpu0's stands for it, and
    the core count given is the highest on any one CPU."""
    out = {}
    rapl = os.path.join(sysfs, "class/powercap/intel-rapl:0")
    for i, key in ((0, "long_w"), (1, "short_w")):
        try:
            name = open(os.path.join(rapl, f"constraint_{i}_name")).read().strip()
            uw = int(open(os.path.join(rapl, f"constraint_{i}_power_limit_uw")).read())
        except (OSError, ValueError):
            continue
        if name == ("long_term" if i == 0 else "short_term"):
            out[key] = round(uw / 1e6, 1)
    cpus = os.path.join(sysfs, "devices/system/cpu")
    try:
        out["pkg_throttles"] = int(open(os.path.join(
            cpus, "cpu0/thermal_throttle/package_throttle_count")).read())
    except (OSError, ValueError):
        pass
    core = []
    try:
        names = os.listdir(cpus)
    except OSError:
        names = []
    for n in names:
        if n.startswith("cpu") and n[3:].isdigit():
            try:
                core.append(int(open(os.path.join(
                    cpus, n, "thermal_throttle/core_throttle_count")).read()))
            except (OSError, ValueError):
                pass
    if core:
        out["core_throttles_max"] = max(core)
    return out


def disks(paths=("/", "/opt", "/var/lib/riffle", "/opt/models")):
    out = {}
    for p in paths:
        try:
            s = os.statvfs(p)
        except OSError:
            continue
        out[p] = {"free_gb": round(s.f_bavail * s.f_frsize / 1e9, 1),
                  "total_gb": round(s.f_blocks * s.f_frsize / 1e9, 1),
                  "pct_used": round(100.0 * (1 - s.f_bavail / max(1, s.f_blocks)), 1)}
    return out


def services():
    out = {}
    sc = shutil.which("systemctl")
    if not sc:
        return out
    for u in UNITS:
        try:
            r = subprocess.run([sc, "is-active", u], capture_output=True,
                               text=True, timeout=5)
            out[u] = r.stdout.strip() or r.stderr.strip()[:40]
        except Exception as e:
            out[u] = f"?{type(e).__name__}"
    return out


def model_health(port=8080):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health",
                                    timeout=4) as r:
            return {"status": r.status}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"[:80]}


def agent_state(state, cfg):
    out = {}
    try:
        c = state.db.execute(
            "SELECT id, drive, outcome, started_at, ended_at FROM cycles"
            " ORDER BY id DESC LIMIT 1").fetchone()
        if c:
            out["last_cycle"] = dict(c)
        out["queued"] = len(state.queued())
        for name, q in (("db_bytes", None),):
            pass
        p = os.path.join(os.path.expanduser(cfg.get("data_dir", "/var/lib/riffle")),
                         "state.sqlite")
        if os.path.exists(p):
            out["db_mb"] = round(os.path.getsize(p) / 1e6, 1)
        r = state.db.execute(
            "SELECT COUNT(*) c FROM journal WHERE level IN ('error','alarm')"
            " AND ts > ?", (_ago(hours=1),)).fetchone()
        out["errors_last_hour"] = r["c"] if r else 0
        try:
            from agent import project
            pr = project.active(state)
            if pr:
                s = project.stats(state, pr["id"])
                out["project"] = {"title": pr["title"][:60], "notes": s["notes"],
                                  "sources": s["sources"]}
        except Exception:
            pass
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"[:120]
    return out


def _ago(hours=24):
    return (dt.datetime.now(dt.timezone.utc)
            - dt.timedelta(hours=hours)).isoformat(timespec="seconds").replace(
                "+00:00", "Z")


def boot_id():
    """This boot's id from the kernel; it changes on every boot. "" if unreadable."""
    try:
        with open("/proc/sys/kernel/random/boot_id") as f:
            return f.read().strip()
    except OSError:
        return ""


def keep_last_boot(state, log=None, hours=1):
    """On a new boot, keep the previous boot's last hour of telemetry.

    M6, audit 2026-10-27. Everything, dumps included, was pruned after 24
    hours, so the minutes before a reset were gone a day later: the query for
    the 23 October resets came back empty. Called when the dashboard starts.
    If the boot id differs from the one recorded last time, the rows tagged
    with the previous boot (every row carries its boot id) are found, and
    those in the last `hours` of that boot's own timestamps are copied to
    telemetry_kept. Selecting by boot id, not by clock, matters here: this
    box's BIOS logs RTC power loss, so the clock can be wrong after a reset.
    Returns how many rows were kept.
    """
    ensure(state)
    cur = boot_id()
    prev = state.note("telemetry_boot") or ""
    if not cur or cur == prev:
        return 0
    state.note("telemetry_boot", cur)
    if not prev:
        return 0                  # the first boot this has seen: nothing to compare
    # THE NEWEST ROWS ONLY (2026-11-19). Telemetry is no longer deleted
    # after a day, so a scan of the whole table for the previous boot's rows
    # would read months of samples on every restart of the dashboard. That
    # boot's last hour is among the newest rows whatever the clock says: a
    # day of samples, plus room for the dumps an error run makes.
    rows = state.db.execute(
        "SELECT ts, kind, label, payload FROM telemetry"
        " WHERE id > (SELECT COALESCE(MAX(id), 0) FROM telemetry) - 5000"
        " AND json_extract(payload, '$.boot') = ? ORDER BY ts", (prev,)).fetchall()
    if not rows:
        return 0
    last = dt.datetime.fromisoformat(rows[-1]["ts"].replace("Z", "+00:00"))
    lo = (last - dt.timedelta(hours=hours)).isoformat(
        timespec="seconds").replace("+00:00", "Z")
    kept = [r for r in rows if r["ts"] >= lo]
    state.db.executemany(
        "INSERT INTO telemetry_kept (boot, ts, kind, label, payload) VALUES (?,?,?,?,?)",
        [(prev, r["ts"], r["kind"], r["label"], r["payload"]) for r in kept])
    state.db.commit()
    if log:
        log(f"new boot: kept the previous boot's last {hours}h of telemetry, "
            f"{len(kept)} row(s) ending {rows[-1]['ts']}, in telemetry_kept "
            f"(boot {prev[:8]})")
    return len(kept)


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(
        timespec="seconds").replace("+00:00", "Z")


# -------------------------------------------------------------------- writing
def sample(state, cfg, label="tick"):
    ensure(state)
    payload = {"boot": boot_id(), "mem": memory(), "cpu": cpu(), "temps": temps(),
               "fans": fans(), "cores": cores(label),
               "procs": processes(), "diskio": diskio(label),
               "net": network(label),
               "disk": disks(), "services": services(),
               "composer": model_health(), "agent": agent_state(state, cfg)}
    state.db.execute(
        "INSERT INTO telemetry (ts,kind,label,payload) VALUES (?,?,?,?)",
        (_now(), "sample", label, json.dumps(payload)))
    state.db.commit()
    return payload


def dump(state, cfg, label, note=""):
    """Everything, because something went wrong and the cost no longer matters."""
    ensure(state)
    payload = {"boot": boot_id(), "note": note[:2000],
               "mem": memory(), "cpu": cpu(), "temps": temps(),
               "fans": fans(), "cores": cores(label),
               "procs": processes(), "diskio": diskio(label),
               "net": network(label),
               "disk": disks(), "services": services(),
               "composer": model_health(), "agent": agent_state(state, cfg)}
    try:
        payload["journal"] = [
            {"ts": r["ts"], "level": r["level"], "drive": r["drive"],
             "text": r["text"][:400]}
            for r in state.recent_journal(40)]
        payload["cycles"] = [dict(r) for r in state.recent_cycles(10)]
        payload["actions"] = [
            {k: r[k] for k in ("id", "kind", "drive", "status", "created_at")}
            for r in state.recent_actions(12)]
    except Exception as e:
        payload["state_error"] = f"{type(e).__name__}: {e}"[:160]
    payload["composer_log"] = _journal_tail("llama-composer", 25)
    payload["cycle_log"] = _journal_tail("riffle-cycle", 15)
    payload["dash_log"] = _journal_tail("riffle-dash", 15)
    state.db.execute(
        "INSERT INTO telemetry (ts,kind,label,payload) VALUES (?,?,?,?)",
        (_now(), "dump", label[:80], json.dumps(payload)))
    state.db.commit()
    return payload


def _journal_tail(unit, n):
    jc = shutil.which("journalctl")
    if not jc:
        return ["(journalctl unavailable)"]
    try:
        r = subprocess.run([jc, "-u", unit, "-n", str(n), "--no-pager",
                            "-o", "short-iso"],
                           capture_output=True, text=True, timeout=10)
        if r.returncode != 0:
            return [f"(journalctl exit {r.returncode}: {r.stderr.strip()[:80]})"]
        lines = [l[:300] for l in r.stdout.splitlines()[-n:]]
        # EMPTY IS AMBIGUOUS, AND SAYING SO MATTERS.
        #
        # journalctl exits 0 with no output when the caller cannot read a
        # system unit's journal — riffle is not in systemd-journal — and
        # also when the unit genuinely logged nothing. The dump recorded an
        # empty list either way, so a telemetry dump taken to explain a
        # failure showed "no logs" for the service that had just failed,
        # and read as "the composer said nothing" rather than "I cannot
        # see the composer's journal".
        #
        # The fix on the machine is `usermod -aG systemd-journal riffle`.
        # Until then this says which it is instead of implying the wrong one.
        if not lines:
            return [f"(no lines for {unit}. If this is unexpected, riffle may "
                    f"not be able to read system journals: add it to the "
                    f"systemd-journal group.)"]
        return lines
    except Exception as e:
        return [f"({type(e).__name__}: {e})"[:120]]


# prune() IS GONE (2026-11-19). It deleted samples after 24 hours, dumps
# after 21 days or past 500, and each boot's kept copies after 90 days. The
# operator's rule is to keep everything until the disk is 85% used, and then
# to delete only as much of the oldest as is newly saved: agent/storage.py,
# run by the dashboard every hour and after every cycle.


def recent(state, limit=400, kind=None):
    ensure(state)
    q = "SELECT id, ts, kind, label, payload FROM telemetry"
    a = []
    if kind:
        q += " WHERE kind=?"
        a.append(kind)
    q += " ORDER BY id DESC LIMIT ?"
    a.append(limit)
    return state.db.execute(q, a).fetchall()


def as_jsonl(state, hours=24):
    """The whole window, oldest first, one JSON object per line."""
    ensure(state)
    rows = state.db.execute(
        "SELECT ts, kind, label, payload FROM telemetry WHERE ts >= ?"
        " ORDER BY id", (_ago(hours),)).fetchall()
    out = []
    for r in rows:
        try:
            body = json.loads(r["payload"])
        except Exception:
            body = {"unparsed": r["payload"][:400]}
        out.append(json.dumps({"ts": r["ts"], "kind": r["kind"],
                               "label": r["label"], **body}, default=str))
    return "\n".join(out) + "\n"


# --------------------------------------------------------------- the hook
# Dump threads started by a process that asked to wait for them at exit.
_PENDING = []
_JOIN_REGISTERED = False


def _join_pending(limit=30):
    """Give in-flight dumps up to `limit` seconds, in total, to finish."""
    end = time.monotonic() + limit
    for t in list(_PENDING):
        left = end - time.monotonic()
        if left <= 0:
            break
        t.join(left)


_DUMP_EVERY = 60
_LAST_DUMP = -_DUMP_EVERY
_DUMP_LOCK = threading.Lock()


def install(state, cfg, wait_at_exit=False):
    """Make an error or alarm in the journal trigger a dump.

    Registered rather than called: state.py must not import this module, and
    a hook keeps the dependency pointing one way.

    wait_at_exit is for the CYCLE. Dumps run in daemon threads, which suits
    the long-lived dash. But the cycle usually logs the error that ends it
    just before it returns, and Python kills daemon threads at exit, so the
    dump for the error that mattered most was probably never written. With
    this set, an atexit hook waits up to 30 s for dumps in flight. The dash
    leaves it off: a restart should not wait on a dump.
    """
    global _JOIN_REGISTERED
    from agent import state as state_mod
    if wait_at_exit and not _JOIN_REGISTERED:
        import atexit
        atexit.register(_join_pending)
        _JOIN_REGISTERED = True

    def on_error(st, level, text):
        # AT MOST ONE A MINUTE (audit F26, 2026-11-10). Every error line
        # started a thread running eight subprocesses, with no limit, so a
        # run of errors became a burst of forks on a box that has frozen
        # before. One dump a minute, alarm or error, carries the state; the
        # lines themselves are all in the journal either way.
        global _LAST_DUMP
        now = time.monotonic()
        with _DUMP_LOCK:
            if now - _LAST_DUMP < _DUMP_EVERY:
                return
            _LAST_DUMP = now
        # IN A THREAD. dump() runs five systemctl calls and three
        # journalctl reads — up to about a minute — and this hook fires
        # from inside state.log(). So writing an error line blocked the
        # caller for that minute: a cycle logging a refusal paid a
        # telemetry dump before it could continue, and the stall detector
        # would then see the delay and log another error.
        #
        # daemon=True so a dump in flight never holds up a restart.
        def _bg():
            try:
                dump(st, cfg, label=level, note=text)
            except Exception:
                pass                  # telemetry must never break the watched
        try:
            t = threading.Thread(target=_bg, daemon=True)
            t.start()
            if wait_at_exit:
                _PENDING[:] = [x for x in _PENDING if x.is_alive()] + [t]
        except Exception:
            pass

    state_mod.ERROR_HOOK = on_error
