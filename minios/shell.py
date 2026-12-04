import errno
import re
import sys
import threading
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import advisor, banker, bench, memory, probe, render, sync_lab
from .errors import E01, E02, E03, E04, E06, E09, E99, MiniOSError
from .pcb import ProcessTable, State, format_log, format_table, format_tree, parse_int, parse_name
from .scheduler import AGING_TICKS, format_schedule, simulate

try:
    import readline
except ImportError:
    pass

PROMPT = "minios> "
ALGORITHMS = ("fcfs", "sjf", "srtf", "rr", "priority", "mlfq")
MAX_SCHED_TICKS = 200000
PROBE_RUNS = 5
PROBE_USAGE = "probe [--policy normal|batch|rr] [--cores 1|all]"
SCHED_USAGE = "sched <algo> [quantum] [--preempt] [--aging] [--animate]"
SCHED_FLAGS = ("--preempt", "--aging", "--animate")
PRIORITY_FLAGS = ("--preempt", "--aging")
REQUEST_USAGE = "request <pid> <r1> <r2> ..."
MEM_USAGE = "mem [init <size>]"
PAGETABLE_USAGE = "pagetable <pid> <f0> <f1> ..."
PAGEREP_USAGE = "pagerep <fifo|lru|opt|all> <frames> <ref...>"
TLB_USAGE = "tlb <pid> <logical...>"
SYNC_USAGE = "sync <problem> [threads] [seconds]"
SYNC_PROBLEMS = ("race", "bounded-buffer", "philosophers", "readers-writers")
SYNC_DEFAULT_THREADS = {"bounded-buffer": 4, "philosophers": 5, "readers-writers": 6}
MAX_SYNC_THREADS = 64
MAX_SYNC_SECONDS = 60
GUI_USAGE = "gui [port]"
MAX_PORT = 65535
GUI_THREAD = "minios-gui"


def parse_port(text):
    if not re.fullmatch(r"[0-9]+", text) or int(text) > MAX_PORT:
        raise MiniOSError(E03, f"port must be an integer from 0 to {MAX_PORT}, got '{text}'")
    return int(text)


def start_gui(shell, api, port):
    try:
        server = api.make_server(shell, port)
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            raise MiniOSError(E03, f"port {port} is in use") from None
        raise MiniOSError(E03, f"cannot use port {port} ({error.strerror})") from None
    threading.Thread(target=server.serve_forever, name=GUI_THREAD, daemon=True).start()
    return server


def gui_url(server):
    host, port = server.server_address[:2]
    return f"http://{host}:{port}/"


def expect_args(args, count, usage):
    if len(args) != count:
        raise MiniOSError(E02, f"usage: {usage}")


def split_sched_flags(args):
    flags = [word for word in args if word.startswith("--")]
    for flag in flags:
        if flag not in SCHED_FLAGS:
            raise MiniOSError(E03, f"unknown flag '{flag}' ({' '.join(SCHED_FLAGS)})")
        if flags.count(flag) > 1:
            raise MiniOSError(E03, f"flag '{flag}' given twice")
    return [word for word in args if not word.startswith("--")], flags


# Lecture 7 (ch. 6): sched options — algorithm, RR quantum, priority pre-emption and aging
def parse_sched(args):
    words, flags = split_sched_flags(args)
    if not 1 <= len(words) <= 2:
        raise MiniOSError(E02, f"usage: {SCHED_USAGE}")
    algo, extra = words[0], words[1:]
    if algo not in ALGORITHMS:
        raise MiniOSError(E09, f"unknown algorithm '{algo}' ({' '.join(ALGORITHMS)})")
    priority_flags = [flag for flag in flags if flag in PRIORITY_FLAGS]
    if priority_flags and algo != "priority":
        raise MiniOSError(E03, f"flag '{priority_flags[0]}' only works with priority")
    options = {"preempt": "--preempt" in flags, "aging": "--aging" in flags}
    animate = "--animate" in flags
    if algo != "rr":
        if extra:
            raise MiniOSError(E03, f"algorithm '{algo}' takes no quantum, got '{extra[0]}'")
        return algo, None, options, animate
    if not extra:
        raise MiniOSError(E02, f"usage: {SCHED_USAGE}")
    return algo, parse_int("quantum", extra[0], 1), options, animate


def parse_bounded(label, text, low, high):
    if not re.fullmatch(r"[0-9]+", text) or not low <= int(text) <= high:
        raise MiniOSError(E03, f"{label} must be an integer from {low} to {high}, got '{text}'")
    return int(text)


def split_sync_flags(args):
    words = list(args)
    deadlock = words[:1] == ["philosophers"] and "--deadlock" in words
    if deadlock:
        words.remove("--deadlock")
    return words, deadlock


def parse_sync_numbers(extra, default_threads):
    threads = parse_bounded("threads", extra[0], 2, MAX_SYNC_THREADS) if extra else default_threads
    seconds = parse_bounded("seconds", extra[1], 1, MAX_SYNC_SECONDS) if len(extra) > 1 else 3
    return threads, seconds


def parse_probe(args):
    options = {"--policy": "normal", "--cores": "1"}
    pairs = list(zip(args[::2], args[1::2]))
    if len(args) % 2 or len(pairs) > len(options) or len({flag for flag, _ in pairs}) != len(pairs):
        raise MiniOSError(E02, f"usage: {PROBE_USAGE}")
    for flag, value in pairs:
        if flag not in options:
            raise MiniOSError(E03, f"unknown flag '{flag}' ({' '.join(options)})")
        options[flag] = value
    probe.check_options(options["--policy"], options["--cores"])
    return options


def check_length(procs):
    ticks = max(proc.arrival for proc in procs) + sum(proc.burst for proc in procs)
    if ticks > MAX_SCHED_TICKS:
        raise MiniOSError(E03, f"workload too long: {ticks} ticks (limit {MAX_SCHED_TICKS})")


@dataclass(frozen=True)
class Command:
    usage: str
    summary: str
    handler: Callable


class Shell:
    # Lecture 4 (ch. 3): the shell's command table — one entry per process-management command
    def __init__(self, seed=0):
        self.seed = seed
        self.running = True
        self.interactive = False
        self.gui = None
        self.emit = None
        self.table = ProcessTable()
        self.banker = None
        self.memory = None
        self.paging = memory.Paging()
        self.commands = {}
        self.register("help", "help", "list all commands", self.cmd_help)
        self.register("load", "load <file>", "load processes from a CSV file", self.cmd_load)
        self.register("ps", "ps [--tree]", "show the process table (or the parent/child tree)", self.cmd_ps)
        self.register(
            "spawn",
            "spawn <name> <arrival> <burst> <priority>",
            "add one process",
            self.cmd_spawn,
        )
        self.register("kill", "kill <pid>", "terminate a process", self.cmd_kill)
        self.register("fork", "fork <pid>", "copy a process as its child", self.cmd_fork)
        self.register("log", "log", "show every process state change", self.cmd_log)
        self.register("reset", "reset", "clear all state", self.cmd_reset)
        sched_summary = f"simulate CPU scheduling (aging: priority -1 per {AGING_TICKS} ticks ready)"
        self.register("sched", SCHED_USAGE, sched_summary, self.cmd_sched)
        self.register("sync", SYNC_USAGE, "run a real multithreaded demo", self.cmd_sync)
        self.register(
            "bankers", "bankers <file>", "load a Banker's file and check safety", self.cmd_bankers
        )
        self.register("request", REQUEST_USAGE, "request resources for a process", self.cmd_request)
        self.register("detect", "detect <file>", "find deadlocked processes in a file", self.cmd_detect)
        self.register("mem", MEM_USAGE, "show the memory map or create memory", self.cmd_mem)
        self.register(
            "malloc", "malloc <pid> <size> <fit>", "allocate a block (first best worst)", self.cmd_malloc
        )
        self.register("free", "free <pid>", "release a process's block", self.cmd_free)
        self.register("pagesize", "pagesize <bytes>", "set the page size", self.cmd_pagesize)
        self.register("pagetable", PAGETABLE_USAGE, "set a process's page table", self.cmd_pagetable)
        self.register(
            "translate", "translate <pid> <logical>", "turn a logical address into a physical one", self.cmd_translate
        )
        self.register("tlb", TLB_USAGE, "translate addresses through a 4-entry LRU TLB", self.cmd_tlb)
        self.register("pagerep", PAGEREP_USAGE, "count page faults for a reference string", self.cmd_pagerep)
        self.register("advise", "advise <file>", "recommend a scheduling policy for a CSV", self.cmd_advise)
        self.register("probe", PROBE_USAGE, "run the Linux process experiment", self.cmd_probe)
        self.register("bench", "bench", "run the scheduler benchmark", self.cmd_bench)
        self.register("gui", GUI_USAGE, "start the HTTP API for the GUI", self.cmd_gui)
        self.register("exit", "exit", "leave the shell", self.cmd_exit)

    def register(self, name, usage, summary, handler):
        self.commands[name] = Command(usage, summary, handler)

    def execute(self, line):
        words = line.split()
        if not words:
            return ""
        try:
            command = self.commands.get(words[0])
            if command is None:
                raise MiniOSError(E01, f"unknown command '{words[0]}' (type help)")
            return command.handler(words[1:])
        except MiniOSError as error:
            return f"ERR {error.code}: {error.message}"
        except Exception as error:
            return f"ERR {E99}: internal error: {type(error).__name__}: {error}"

    def execute_locked(self, line):
        if self.gui is None:
            return self.execute(line)
        with self.gui.lock:
            return self.execute(line)

    def run_lines(self, lines, out):
        self.emit = lambda text: out.write(text + "\n")
        for raw in lines:
            line = raw.rstrip("\r\n")
            out.write(f"{PROMPT}{line}\n")
            text = self.execute_locked(line)
            if text:
                out.write(text + "\n")
            if not self.running:
                break

    def run_interactive(self):
        self.emit = lambda text: print(text, flush=True)
        self.interactive = True
        while self.running:
            try:
                line = input(PROMPT)
            except EOFError:
                print()
                break
            except KeyboardInterrupt:
                print()
                continue
            text = self.execute_locked(line)
            if text:
                print(text)

    def cmd_help(self, args):
        if args:
            raise MiniOSError(E02, "usage: help")
        return "\n".join(
            f"{command.usage}  - {command.summary}" for command in self.commands.values()
        )

    def cmd_load(self, args):
        expect_args(args, 1, "load <file>")
        procs = self.table.load_csv(args[0])
        return f"LOADED {len(procs)} processes from {args[0]}"

    def cmd_ps(self, args):
        if args not in ([], ["--tree"]):
            raise MiniOSError(E02, "usage: ps [--tree]")
        return format_tree(self.table.procs) if args else format_table(self.table.procs)

    def cmd_spawn(self, args):
        expect_args(args, 4, "spawn <name> <arrival> <burst> <priority>")
        name = parse_name(args[0])
        arrival = parse_int("arrival", args[1], 0)
        burst = parse_int("burst", args[2], 1)
        priority = parse_int("priority", args[3], 0)
        proc = self.table.spawn(name, arrival, burst, priority)
        return f"SPAWNED {proc.name} as pid {proc.pid}"

    def cmd_kill(self, args):
        expect_args(args, 1, "kill <pid>")
        proc = self.table.kill(parse_int("pid", args[0], 1))
        return f"KILLED pid {proc.pid}"

    def cmd_fork(self, args):
        expect_args(args, 1, "fork <pid>")
        child = self.table.fork(parse_int("pid", args[0], 1))
        return f"FORKED pid {child.parent} as pid {child.pid}"

    def cmd_log(self, args):
        expect_args(args, 0, "log")
        return format_log(self.table.log)

    def cmd_reset(self, args):
        expect_args(args, 0, "reset")
        self.table.reset()
        self.banker = None
        self.memory = None
        self.paging = memory.Paging()
        return "RESET"

    def cmd_sched(self, args):
        algo, quantum, options, animate = parse_sched(args)
        procs = [proc for proc in self.table.procs if proc.state is not State.TERMINATED]
        if not procs:
            raise MiniOSError(E06, "no processes loaded (use load or spawn)")
        check_length(procs)
        result = simulate(procs, algo, quantum, **options)
        if animate:
            render.check_size(result)
        self.table.record_trace(result.trace)
        if not animate:
            return format_schedule(result)
        if self.interactive:
            render.play(result)
        return f"{format_schedule(result)}\n{render.final_chart(result)}"

    # Lecture 8 (ch. 5): sync lab — run a real threaded demo, live log printed by the main thread
    def cmd_sync(self, args):
        words, deadlock = split_sync_flags(args)
        if not 1 <= len(words) <= 3:
            raise MiniOSError(E02, f"usage: {SYNC_USAGE}")
        problem, extra = words[0], words[1:]
        if problem not in SYNC_PROBLEMS:
            raise MiniOSError(E09, f"unknown problem '{problem}' ({' '.join(SYNC_PROBLEMS)})")
        flag = next((word for word in extra if word.startswith("--")), None)
        if flag is not None:
            raise MiniOSError(E03, f"unknown flag '{flag}'")
        if problem == "race":
            if extra:
                raise MiniOSError(E02, "usage: sync race")
            return sync_lab.format_race(sync_lab.race())
        threads, seconds = parse_sync_numbers(extra, SYNC_DEFAULT_THREADS[problem])
        lines = []
        emit = self.emit if self.emit is not None else lines.append
        if problem == "bounded-buffer":
            lines.append(sync_lab.format_buffer(sync_lab.bounded_buffer(threads, seconds, emit)))
        elif problem == "readers-writers":
            lines.append(sync_lab.format_rw(sync_lab.readers_writers(threads, seconds, emit)))
        elif deadlock:
            lines.append(sync_lab.format_deadlock(sync_lab.philosophers_deadlock(threads, seconds, emit)))
        else:
            lines.append(sync_lab.format_philosophers(sync_lab.philosophers(threads, seconds, emit)))
        return "\n".join(lines)

    def cmd_bankers(self, args):
        expect_args(args, 1, "bankers <file>")
        self.banker = banker.load_bankers(args[0])
        return banker.format_need(self.banker) + "\n" + banker.format_safe(banker.safety(self.banker))

    def cmd_detect(self, args):
        expect_args(args, 1, "detect <file>")
        return banker.format_detect(banker.detect(banker.load_detect(args[0])))

    def cmd_request(self, args):
        if len(args) < 2:
            raise MiniOSError(E02, f"usage: {REQUEST_USAGE}")
        if self.banker is None:
            raise MiniOSError(E06, "no bankers file loaded (use bankers <file>)")
        pid = parse_int("pid", args[0], 0)
        vector = [parse_int("request value", word, 0) for word in args[1:]]
        return banker.request(self.banker, pid, vector).verdict

    def cmd_mem(self, args):
        if not args:
            return memory.format_mem(memory.require_memory(self.memory).snapshot())
        if len(args) != 2 or args[0] != "init":
            raise MiniOSError(E02, f"usage: {MEM_USAGE}")
        self.memory = memory.ContiguousMemory(parse_int("memory size", args[1], 1))
        return f"MEMORY {self.memory.size_kb} KB"

    def cmd_malloc(self, args):
        expect_args(args, 3, "malloc <pid> <size> <fit>")
        space = memory.require_memory(self.memory)
        pid, size = parse_int("pid", args[0], 0), parse_int("size", args[1], 1)
        block = space.malloc(pid, size, args[2])
        return f"ALLOCATED P{pid} [{block.start}-{block.end}]"

    def cmd_free(self, args):
        expect_args(args, 1, "free <pid>")
        block = memory.require_memory(self.memory).free(parse_int("pid", args[0], 0))
        return f"FREED P{block.pid} [{block.start}-{block.end}]"

    def cmd_pagesize(self, args):
        expect_args(args, 1, "pagesize <bytes>")
        self.paging.set_page_size(parse_int("page size", args[0], 1))
        return f"PAGESIZE {self.paging.page_size}"

    def cmd_pagetable(self, args):
        if len(args) < 2:
            raise MiniOSError(E02, f"usage: {PAGETABLE_USAGE}")
        pid = parse_int("pid", args[0], 0)
        frames = [parse_int("frame", word, 0) for word in args[1:]]
        self.paging.set_table(pid, frames)
        return f"PAGETABLE P{pid} " + " ".join(str(frame) for frame in frames)

    def cmd_translate(self, args):
        expect_args(args, 2, "translate <pid> <logical>")
        pid, logical = parse_int("pid", args[0], 0), parse_int("logical address", args[1], 0)
        return memory.format_translation(self.paging.translate(pid, logical))

    def cmd_tlb(self, args):
        if len(args) < 2:
            raise MiniOSError(E02, f"usage: {TLB_USAGE}")
        pid = parse_int("pid", args[0], 0)
        addresses = [parse_int("logical address", word, 0) for word in args[1:]]
        return memory.format_tlb(self.paging.tlb(pid, addresses))

    def cmd_pagerep(self, args):
        if len(args) < 3:
            raise MiniOSError(E02, f"usage: {PAGEREP_USAGE}")
        algo = args[0]
        memory.check_pagerep_algo(algo)
        frames = parse_int("frames", args[1], 1)
        refs = [parse_int("page", word, 0) for word in args[2:]]
        return memory.format_pagerep(memory.pagerep(algo, frames, refs))

    def cmd_advise(self, args):
        expect_args(args, 1, "advise <file>")
        procs = advisor.load_workload(args[0])
        check_length(procs)
        return advisor.format_advice(advisor.advise(procs))

    def cmd_probe(self, args):
        options = parse_probe(args)
        out = probe.DEFAULT_OUT
        rows = probe.run_probe(PROBE_RUNS, out, options["--policy"], options["--cores"])
        files = f"{(out / 'probe.csv').as_posix()} and {(out / 'system.txt').as_posix()}"
        return f"{probe.format_summary(rows)}\nwrote {len(rows)} rows to {files}"

    def cmd_bench(self, args):
        expect_args(args, 0, "bench")
        rows = bench.run_bench()
        try:
            path = bench.write_csv(rows, bench.DEFAULT_OUT)
        except OSError:
            raise MiniOSError(E04, f"cannot open '{bench.DEFAULT_OUT.as_posix()}'") from None
        return f"wrote {len(rows)} rows to {path.as_posix()}"

    def cmd_gui(self, args):
        from . import api

        if len(args) > 1:
            raise MiniOSError(E02, f"usage: {GUI_USAGE}")
        port = parse_port(args[0]) if args else api.DEFAULT_PORT
        if self.gui is None:
            self.gui = start_gui(self, api, port)
            if self.interactive:
                webbrowser.open(gui_url(self.gui))
        return f"GUI {gui_url(self.gui)}"

    def cmd_exit(self, args):
        if args:
            raise MiniOSError(E02, "usage: exit")
        self.running = False
        return ""


def tolerate_bad_text():
    for stream, mode in ((sys.stdin, "replace"), (sys.stdout, "backslashreplace")):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors=mode)


def main(script=None, seed=0):
    tolerate_bad_text()
    shell = Shell(seed)
    if script is not None:
        try:
            lines = Path(script).read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            print(f"ERR {E04}: cannot open '{script}'")
            return 1
        shell.run_lines(lines, sys.stdout)
    elif sys.stdin.isatty():
        shell.run_interactive()
    else:
        shell.run_lines(sys.stdin, sys.stdout)
    return 0
