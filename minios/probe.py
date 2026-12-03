import argparse
import csv
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from minios import errors

CPU_ITERATIONS = 15_000_000
IO_WRITES = 200
IO_BLOCK = b"x" * 4096
IO_PAUSE_S = 0.002
NICES = (0, 5, 10)
KINDS = ("cpu", "io")
CORE = "0"
TOOLS = ("taskset", "nice", "ps", "pstree", "uname")
HEADER = "run,pid,kind,nice,voluntary_ctxt,nonvoluntary_ctxt,utime_s,stime_s,wall_s,policy,cpus".split(",")
POLICIES = {"normal": "SCHED_OTHER", "batch": "SCHED_BATCH", "rr": "SCHED_RR"}
POLICY_IN_STAT = {0: "normal", 1: "fifo", 2: "rr", 3: "batch", 5: "idle"}
CORES = ("1", "all")
DEFAULT_OUT = Path("results")


def cpu_work():
    total = 0
    for number in range(CPU_ITERATIONS):
        total += number
    return total


def io_work():
    with tempfile.TemporaryFile(dir=".") as handle:
        for _ in range(IO_WRITES):
            handle.write(IO_BLOCK)
            handle.flush()
            os.fsync(handle.fileno())
            time.sleep(IO_PAUSE_S)


def set_policy(policy):
    if policy == "normal":
        return
    number = getattr(os, POLICIES[policy])
    os.sched_setscheduler(0, number, os.sched_param(os.sched_get_priority_min(number)))


def child_main(kind, policy="normal"):
    try:
        set_policy(policy)
    except PermissionError as problem:
        print(f"denied {problem.strerror}", flush=True)
        return
    print("ready", flush=True)
    sys.stdin.readline()
    cpu_work() if kind == "cpu" else io_work()


def check_platform():
    if not sys.platform.startswith("linux") or not all(shutil.which(tool) for tool in TOOLS):
        raise errors.MiniOSError(errors.E11, "probe needs Linux (/proc, taskset)")


def child_command(kind, nice, policy, cores):
    pin = ["taskset", "-c", CORE] if cores == "1" else []
    python = [sys.executable, "-m", "minios.probe", "--child", kind, "--policy", policy]
    return pin + ["nice", "-n", str(nice)] + python


def start_child(kind, nice, folder, policy="normal", cores="1"):
    command = child_command(kind, nice, policy, cores)
    environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
    child = subprocess.Popen(
        command, cwd=folder, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    answer = child.stdout.readline().strip()
    if answer != "ready":
        child.kill()
        child.wait()
        if answer.startswith("denied"):
            reason = answer.partition(" ")[2]
            raise errors.MiniOSError(errors.E11, f"probe --policy {policy} needs permission (sched_setscheduler: {reason})")
        raise errors.MiniOSError(errors.E11, f"probe child ({kind}, nice {nice}) did not start")
    return child


def read_status(pid):
    lines = Path(f"/proc/{pid}/status").read_text().splitlines()
    return {key: value.strip() for key, value in (line.split(":", 1) for line in lines)}


def read_stat(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    ticks = os.sysconf("SC_CLK_TCK")
    return int(fields[11]) / ticks, int(fields[12]) / ticks, int(fields[16])


def read_policy(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return POLICY_IN_STAT.get(int(fields[38]), fields[38])


def measure(run, kind, pid, wall):
    status = read_status(pid)
    utime, stime, nice = read_stat(pid)
    switches = [status["voluntary_ctxt_switches"], status["nonvoluntary_ctxt_switches"]]
    times = [f"{utime:.2f}", f"{stime:.2f}", f"{wall:.3f}"]
    return [run, pid, kind, nice, *switches, *times, read_policy(pid), status["Cpus_allowed_list"]]


def _output(command):
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.rstrip()


def snapshot(pids):
    wanted = {str(os.getpid()), *map(str, pids)}
    table = _output(["ps", "-eo", "pid,ni,pri,stat,comm"]).splitlines()
    kept = [table[0]] + [line for line in table[1:] if line.split()[0] in wanted]
    lines = ["$ uname -r", _output(["uname", "-r"])]
    lines += ["", "$ ps -eo pid,ni,pri,stat,comm   (rows of this experiment only)", *kept]
    lines += ["", f"$ pstree -p {os.getpid()}", _output(["pstree", "-p", str(os.getpid())])]
    lines += ["", "$ grep Cpus_allowed_list /proc/<child pid>/status"]
    lines += [f"{pid}: Cpus_allowed_list: {read_status(pid)['Cpus_allowed_list']}" for pid in pids]
    return "\n".join(lines) + "\n"


def reap_all(run, children):
    rows = []
    while len(rows) < len(children):
        pid = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOWAIT).si_pid
        end = time.perf_counter()
        child, kind, start = children[pid]
        rows.append(measure(run, kind, pid, end - start))
        child.wait()
    return rows


def stop_children(children):
    for child, _, _ in children.values():
        if child.poll() is None:
            child.kill()
            child.wait()
        child.stdin.close()
        child.stdout.close()


def run_once(run, folder, take_snapshot, policy="normal", cores="1"):
    # Lecture 7 (ch. 6): CPU-bound and I/O-bound processes competing for one core at different nice values
    children, text = {}, None
    try:
        for kind in KINDS:
            for nice in NICES:
                child = start_child(kind, nice, folder, policy, cores)
                children[child.pid] = (child, kind, 0.0)
        if take_snapshot:
            text = snapshot(list(children))
        for pid, (child, kind, _) in children.items():
            children[pid] = (child, kind, time.perf_counter())
            child.stdin.write("go\n")
            child.stdin.flush()
        return reap_all(run, children), text
    finally:
        stop_children(children)


def check_options(policy, cores):
    if policy not in POLICIES:
        raise errors.MiniOSError(errors.E09, f"unknown policy '{policy}' ({' '.join(POLICIES)})")
    if cores not in CORES:
        raise errors.MiniOSError(errors.E03, f"cores must be 1 or all, got '{cores}'")


def run_probe(runs, out, policy="normal", cores="1"):
    # Lecture 7 (ch. 6): repeat the experiment, keep every child's row and one system snapshot
    check_options(policy, cores)
    check_platform()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows, system = [], ""
    for run in range(1, runs + 1):
        with tempfile.TemporaryDirectory(dir=out) as folder:
            new_rows, text = run_once(run, folder, run == 1, policy, cores)
        rows += sorted(new_rows, key=lambda row: (row[2], row[3]))
        system = text or system
    with (out / "probe.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerows([HEADER, *rows])
    (out / "system.txt").write_text(system, encoding="utf-8")
    return rows


def format_summary(rows):
    lines = ["KIND NICE VOL_CTXT NONVOL_CTXT CPU_S  WALL_S  (mean over runs)"]
    for kind in KINDS:
        for nice in sorted({row[3] for row in rows}):
            group = [row for row in rows if row[2] == kind and row[3] == nice]
            if not group:
                continue
            vol, nonvol = (sum(int(row[i]) for row in group) / len(group) for i in (4, 5))
            cpu = sum(float(row[6]) + float(row[7]) for row in group) / len(group)
            wall = sum(float(row[8]) for row in group) / len(group)
            lines.append(f"{kind:<4} {nice:<4} {vol:<8.1f} {nonvol:<11.1f} {cpu:<6.2f} {wall:.3f}")
    return "\n".join(lines)


def main(argv=None):
    # Lecture 4 (ch. 3): run the process experiment on the real Linux kernel and report it
    parser = argparse.ArgumentParser(prog="python3 -m minios.probe")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--policy", default="normal")
    parser.add_argument("--cores", default="1")
    parser.add_argument("--child", choices=KINDS, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.child:
        child_main(args.child, args.policy)
        return 0
    try:
        if args.runs < 1:
            raise errors.MiniOSError(errors.E03, f"runs must be an integer >= 1, got {args.runs}")
        rows = run_probe(args.runs, args.out, args.policy, args.cores)
    except errors.MiniOSError as problem:
        print(f"ERR {problem.code}: {problem.message}")
        return 1
    print(format_summary(rows))
    print(f"wrote {len(rows)} rows to {args.out / 'probe.csv'} and {args.out / 'system.txt'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
