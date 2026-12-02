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
KINDS = ("cpu", "io")
CORE = "0"
TOOLS = ("taskset", "nice", "ps", "pstree", "uname")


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


def child_main(kind):
    print("ready", flush=True)
    sys.stdin.readline()
    cpu_work() if kind == "cpu" else io_work()


def check_platform():
    if not sys.platform.startswith("linux") or not all(shutil.which(tool) for tool in TOOLS):
        raise errors.MiniOSError(errors.E11, "probe needs Linux (/proc, taskset)")


def start_child(kind, nice, folder):
    command = ["taskset", "-c", CORE, "nice", "-n", str(nice), sys.executable, "-m", "minios.probe", "--child", kind]
    environment = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
    child = subprocess.Popen(
        command, cwd=folder, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    if child.stdout.readline().strip() != "ready":
        child.kill()
        child.wait()
        raise errors.MiniOSError(errors.E11, f"probe child ({kind}, nice {nice}) did not start")
    return child


def read_status(pid):
    lines = Path(f"/proc/{pid}/status").read_text().splitlines()
    return {key: value.strip() for key, value in (line.split(":", 1) for line in lines)}


def read_stat(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    ticks = os.sysconf("SC_CLK_TCK")
    return int(fields[11]) / ticks, int(fields[12]) / ticks, int(fields[16])


def measure(run, kind, pid, wall):
    status = read_status(pid)
    utime, stime, nice = read_stat(pid)
    switches = [status["voluntary_ctxt_switches"], status["nonvoluntary_ctxt_switches"]]
    return [run, pid, kind, nice, *switches, f"{utime:.2f}", f"{stime:.2f}", f"{wall:.3f}"]


def main(argv=None):
    arguments = sys.argv[1:] if argv is None else argv
    if arguments[:1] == ["--child"]:
        child_main(arguments[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
