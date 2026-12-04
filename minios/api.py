import csv
import json
import mimetypes
import platform
import re
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from . import advisor, banker, bench, memory, probe, sync_lab
from .errors import E01, E02, E03, E04, E06, E09, E99, MiniOSError
from .pcb import State, parse_csv, parse_int, parse_name
from .scheduler import format_schedule, simulate
from .shell import (
    SYNC_DEFAULT_THREADS,
    SYNC_PROBLEMS,
    Shell,
    check_length,
    parse_sched,
    parse_sync_numbers,
)

HOST = "127.0.0.1"
LOCAL_NAMES = ("127.0.0.1", "localhost")
DEFAULT_PORT = 8765
VERSION = "1.6"
MAX_BODY_BYTES = 1_000_000
MAX_FRAME_CELLS = 100_000
QUANTA = [1, 2, 4, 8, 16]
DIST = Path(__file__).resolve().parent.parent / "gui" / "dist"
NOT_BUILT = "gui/dist not built (run: cd gui && npm ci && npm run build)"
JSON_TYPE = "application/json; charset=utf-8"
SYNC_PATH = "/api/sync/"
STREAM_PATH = "/api/sync/stream/"
LOG_LINE = re.compile(r"\[(\d+) ms\] (\S+) (\S+) (.*)")
KEPT_RUNS = 8


def field(body, name):
    if name not in body:
        raise MiniOSError(E02, f"missing field '{name}'")
    return body[name]


def int_field(body, name, minimum):
    return parse_int(name, str(field(body, name)), minimum)


def name_field(body, name):
    text = parse_name(str(field(body, name)))
    if text.split() != [text]:
        raise MiniOSError(E03, f"name must not contain spaces, got '{text}'")
    return text


def pcb_data(proc):
    return dict(asdict(proc), state=proc.state.value)


def table_data(shell):
    return {"processes": [pcb_data(proc) for proc in shell.table.procs]}


def get_health(shell, body):
    return {"ok": True, "python": platform.python_version()}


def get_processes(shell, body):
    return table_data(shell)


def post_load(shell, body):
    if "csv" in body:
        shell.table.replace(parse_csv(str(body["csv"])))
    else:
        shell.table.load_csv(str(field(body, "path")))
    return table_data(shell)


def post_spawn(shell, body):
    name = name_field(body, "name")
    arrival, burst = int_field(body, "arrival", 0), int_field(body, "burst", 1)
    proc = shell.table.spawn(name, arrival, burst, int_field(body, "priority", 0))
    return {"process": pcb_data(proc)}


def post_kill(shell, body):
    return {"process": pcb_data(shell.table.kill(int_field(body, "pid", 1)))}


def post_reset(shell, body):
    shell.execute("reset")
    shell.banker = None
    shell.memory = None
    return {"ok": True}


def active_processes(shell):
    procs = [proc for proc in shell.table.procs if proc.state is not State.TERMINATED]
    if not procs:
        raise MiniOSError(E06, "no processes loaded (use load or spawn)")
    check_length(procs)
    return procs


def schedule_data(result):
    return dict(asdict(result), text=format_schedule(result))


def post_sched(shell, body):
    words = [str(field(body, "algo"))]
    if body.get("quantum") is not None:
        words.append(str(body["quantum"]))
    for flag in ("preempt", "aging"):
        if body.get(flag, False) not in (True, False):
            raise MiniOSError(E03, f"{flag} must be true or false")
    words += [f"--{flag}" for flag in ("preempt", "aging") if body.get(flag) is True]
    algo, quantum, options, _ = parse_sched(words)
    result = simulate(active_processes(shell), algo, quantum, **options)
    shell.table.record_trace(result.trace)
    return schedule_data(result)


def get_log(shell, body):
    log = shell.table.log
    return {"transitions": [{"tick": e.tick, "pid": e.pid, "from": e.old, "to": e.new, "reason": e.cmd} for e in log]}


def post_compare(shell, body):
    quanta = body.get("quanta", QUANTA)
    if not isinstance(quanta, list) or not 0 < len(quanta) <= len(QUANTA) * 2:
        raise MiniOSError(E03, f"quanta must be a list of 1 to {len(QUANTA) * 2} integers")
    runs = [(algo, None) for algo in ("fcfs", "sjf", "srtf", "priority")]
    runs += [("rr", parse_int("quantum", str(value), 1)) for value in quanta]
    procs = active_processes(shell)
    return {"results": [schedule_data(simulate(procs, algo, quantum)) for algo, quantum in runs]}


def advice_procs(body):
    if "csv" not in body:
        return advisor.load_workload(str(field(body, "path")))
    procs = parse_csv(str(body["csv"]))
    if not procs:
        raise MiniOSError(E06, "no processes loaded (use load or spawn)")
    return procs


def post_advise(shell, body):
    procs = advice_procs(body)
    check_length(procs)
    advice = advisor.advise(procs)
    return {
        "profile": asdict(advice.profile),
        "class": advice.kind,
        "metric": advice.metric,
        "rows": advice.rows,
        "recommend": advice.recommend,
        "runner_up": advice.runner_up,
        "trade_off": advice.trade_off,
        "starvation": advice.starvation,
        "text": advisor.format_advice(advice),
    }


def banker_state(shell):
    if shell.banker is None:
        raise MiniOSError(E06, "no bankers file loaded (use bankers <file>)")
    return shell.banker


def state_data(state):
    return dict(asdict(state), need=banker.need_matrix(state))


def matrix_text(body, last="max"):
    available, allocation, other = (field(body, key) for key in ("available", "allocation", last))
    tables = (available, allocation, other)
    if not all(isinstance(table, list) for table in tables) or not all(
        isinstance(row, list) for row in (*allocation, *other)
    ):
        raise MiniOSError(E03, f"available, allocation and {last} must be lists of numbers")
    rows = [["available", *available], ["allocation"], *allocation, [last], *other]
    return "\n".join(" ".join(str(value) for value in row) for row in rows)


def post_bankers(shell, body):
    if "path" in body:
        shell.banker = banker.load_bankers(str(body["path"]))
    else:
        shell.banker = banker.parse_bankers(matrix_text(body))
    result = banker.safety(shell.banker)
    return {
        "need": banker.need_matrix(shell.banker),
        "safe": result.safe,
        "sequence": result.sequence,
        "steps": [asdict(step) for step in result.steps],
        "state": state_data(shell.banker),
    }


def post_request(shell, body):
    pid = int_field(body, "pid", 0)
    vector = field(body, "request")
    if not isinstance(vector, list):
        raise MiniOSError(E03, "request must be a list of numbers")
    state = banker_state(shell)
    result = banker.request(state, pid, vector)
    return {"verdict": result.verdict, "state": state_data(state)}


def post_detect(shell, body):
    if "path" in body:
        state = banker.load_detect(str(body["path"]))
    else:
        state = banker.parse_detect(matrix_text(body, "request"))
    result = banker.detect(state)
    return {
        "deadlocked": result.deadlocked,
        "wait_for": {"edges": result.edges},
        "order": result.order,
        "processes": len(state.allocation),
        "text": banker.format_detect(result),
    }


def memory_data(shell):
    snapshot = memory.require_memory(shell.memory).snapshot()
    return dict(asdict(snapshot), text=memory.format_mem(snapshot))


def get_mem(shell, body):
    return memory_data(shell)


def post_mem_init(shell, body):
    shell.memory = memory.ContiguousMemory(parse_int("memory size", str(field(body, "kb")), 1))
    return memory_data(shell)


def post_malloc(shell, body):
    pid, size = int_field(body, "pid", 0), parse_int("size", str(field(body, "kb")), 1)
    memory.require_memory(shell.memory).malloc(pid, size, str(field(body, "fit")))
    return memory_data(shell)


def post_free(shell, body):
    memory.require_memory(shell.memory).free(int_field(body, "pid", 0))
    return memory_data(shell)


def list_field(body, name):
    value = field(body, name)
    if not isinstance(value, list):
        raise MiniOSError(E03, f"{name} must be a list")
    return value


def post_translate(shell, body):
    paging = memory.Paging()
    paging.set_table(0, list_field(body, "table"))
    result = memory.translate(field(body, "pagesize"), paging.tables[0], field(body, "logical"))
    return dict(asdict(result), text=memory.format_translation(result))


def post_pagerep(shell, body):
    # Lecture 13 (ch. 9.4): page replacement — fault counts and the frame contents after every reference
    algos = list_field(body, "algos")
    if not 0 < len(algos) <= len(memory.PAGEREP_ALGORITHMS):
        raise MiniOSError(E03, f"algos must name 1 to {len(memory.PAGEREP_ALGORITHMS)} algorithms")
    names = [name for algo in algos for name in memory.check_pagerep_algo(str(algo))]
    frames = int_field(body, "frames", 1)
    refs = list_field(body, "refs")
    if frames * len(refs) > MAX_FRAME_CELLS:
        raise MiniOSError(E03, f"frames x references must be at most {MAX_FRAME_CELLS}")
    counted = [memory.pagerep(name, frames, refs)[0] for name in names]
    results = [
        {"algo": one.algo, "faults": one.faults, "frames_over_time": memory.frames_over_time(one.algo, frames, refs)}
        for one in counted
    ]
    return {"results": results}


def read_result(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise MiniOSError(E04, f"cannot open '{path.as_posix()}'") from None


def get_probe(shell, body):
    folder = Path(probe.DEFAULT_OUT)
    return {"rows": read_rows(folder / "probe.csv"), "system": read_result(folder / "system.txt")}


def read_rows(path):
    return list(csv.DictReader(read_result(path).splitlines()))


def get_bench(shell, body):
    path = Path(bench.DEFAULT_OUT)
    return {"rows": read_rows(path), "summary": read_rows(path.parent / "summary.csv")}


def post_shell(shell, body):
    line = str(field(body, "line"))
    was_running = shell.running
    output = shell.execute(line)
    shell.running = was_running
    if line.split() == ["reset"]:
        shell.banker = None
        shell.memory = None
    return {"output": output}


ROUTES = {
    ("GET", "/api/health"): get_health,
    ("GET", "/api/processes"): get_processes,
    ("POST", "/api/load"): post_load,
    ("POST", "/api/spawn"): post_spawn,
    ("POST", "/api/kill"): post_kill,
    ("POST", "/api/reset"): post_reset,
    ("POST", "/api/sched"): post_sched,
    ("GET", "/api/log"): get_log,
    ("POST", "/api/sched/compare"): post_compare,
    ("POST", "/api/advise"): post_advise,
    ("POST", "/api/bankers"): post_bankers,
    ("POST", "/api/request"): post_request,
    ("POST", "/api/detect"): post_detect,
    ("GET", "/api/mem"): get_mem,
    ("POST", "/api/mem/init"): post_mem_init,
    ("POST", "/api/malloc"): post_malloc,
    ("POST", "/api/free"): post_free,
    ("POST", "/api/translate"): post_translate,
    ("POST", "/api/pagerep"): post_pagerep,
    ("GET", "/api/probe"): get_probe,
    ("GET", "/api/bench"): get_bench,
    ("POST", "/api/shell"): post_shell,
}


# Lecture 8 (ch. 5): sync lab — the same arguments and error messages as the shell's sync command
def sync_args(problem, body):
    if problem not in SYNC_PROBLEMS:
        raise MiniOSError(E09, f"unknown problem '{problem}' ({' '.join(SYNC_PROBLEMS)})")
    deadlock = body.get("deadlock", False)
    if deadlock not in (True, False):
        raise MiniOSError(E03, "deadlock must be true or false")
    if deadlock and problem != "philosophers":
        raise MiniOSError(E03, "unknown flag '--deadlock'")
    threads, seconds = body.get("threads"), body.get("seconds")
    if problem == "race":
        if threads is not None or seconds is not None:
            raise MiniOSError(E02, "usage: sync race")
        return None, None, False
    default = SYNC_DEFAULT_THREADS[problem]
    extra = [str(default if threads is None else threads)]
    extra += [] if seconds is None else [str(seconds)]
    return (*parse_sync_numbers(extra, default), bool(deadlock))


def sync_summary(problem, threads, seconds, deadlock, emit):
    if problem == "race":
        return sync_lab.format_race(sync_lab.race())
    if problem == "bounded-buffer":
        return sync_lab.format_buffer(sync_lab.bounded_buffer(threads, seconds, emit))
    if problem == "readers-writers":
        return sync_lab.format_rw(sync_lab.readers_writers(threads, seconds, emit))
    if deadlock:
        return sync_lab.format_deadlock(sync_lab.philosophers_deadlock(threads, seconds, emit))
    return sync_lab.format_philosophers(sync_lab.philosophers(threads, seconds, emit))


class SyncRun:
    def __init__(self, run_id, problem):
        self.run_id = run_id
        self.problem = problem
        self.lines = []
        self.text = None
        self.changed = threading.Condition()

    def emit(self, line):
        with self.changed:
            self.lines.append(line)
            self.changed.notify_all()

    def work(self, args):
        text = f"ERR {E99}: internal error: sync run stopped"
        try:
            text = sync_summary(self.problem, *args, self.emit)
        except MiniOSError as problem:
            text = f"ERR {problem.code}: {problem.message}"
        finally:
            with self.changed:
                self.text = text
                self.changed.notify_all()

    def events(self):
        sent, text = 0, None
        while text is None:
            with self.changed:
                self.changed.wait_for(lambda: len(self.lines) > sent or self.text is not None)
                fresh, text = self.lines[sent:], self.text
            sent += len(fresh)
            for line in fresh:
                t_ms, thread, kind, detail = LOG_LINE.fullmatch(line).groups()
                yield "log", {"t_ms": int(t_ms), "thread": thread, "kind": kind, "detail": detail, "line": line}
        yield "done", {"problem": self.problem, "text": text}


class SyncRuns:
    def __init__(self):
        self.runs = {}
        self.count = 0
        self.latest = None

    def start(self, problem, body):
        args = sync_args(problem, body)
        if self.latest is not None and self.latest.text is None:
            raise MiniOSError(E03, f"sync run {self.latest.run_id} still running")
        self.count += 1
        self.latest = SyncRun(str(self.count), problem)
        self.runs[self.latest.run_id] = self.latest
        self.runs.pop(str(self.count - KEPT_RUNS), None)
        threading.Thread(target=self.latest.work, args=(args,), daemon=True).start()
        return {"run_id": self.latest.run_id}


def error_data(code, message):
    return {"error": {"code": code, "message": message}}


def parse_body(raw):
    try:
        body = json.loads(raw or b"{}")
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise MiniOSError(E03, "request body must be a JSON object")
    return body


def check_headers(method, headers):
    if headers.get("Host", "").rsplit(":", 1)[0] not in LOCAL_NAMES:
        raise MiniOSError(E03, f"host must be local, got '{headers.get('Host', '')}'")
    if method == "POST" and headers.get_content_type() != "application/json":
        raise MiniOSError(E03, "content type must be application/json")


def read_body(handler):
    length = parse_int("content length", handler.headers.get("Content-Length", "0"), 0)
    if length > MAX_BODY_BYTES:
        raise MiniOSError(E03, f"request body must be at most {MAX_BODY_BYTES} bytes")
    return parse_body(handler.rfile.read(length))


def respond(handler, method):
    # Lecture 4 (ch. 3): client-server communication — one request is dispatched to the shared shell session
    path = handler.path.split("?", 1)[0]
    route = ROUTES.get((method, path))
    if method == "POST" and path.startswith(SYNC_PATH) and "/" not in path[len(SYNC_PATH):]:
        runs, problem = handler.server.runs, unquote(path[len(SYNC_PATH):])
        route = lambda shell, body: runs.start(problem, body)
    try:
        check_headers(method, handler.headers)
        if route is None:
            return 404, error_data(E01, f"unknown path '{path}'")
        body = read_body(handler) if method == "POST" else {}
        with handler.server.lock:
            return 200, route(handler.server.shell, body)
    except MiniOSError as problem:
        return 400, error_data(problem.code, problem.message)
    except Exception as problem:
        return 500, error_data(E99, f"internal error: {type(problem).__name__}: {problem}")


def is_api(path):
    return path == "/api" or path.startswith("/api/")


def static_file(dist, path):
    name = unquote(path[1:]) or "index.html"
    try:
        root = dist.resolve()
        target = (root / name).resolve()
        if target.is_relative_to(root) and target.is_file():
            return target
    except (OSError, ValueError):
        return None
    return None


def content_type(target):
    if target.suffix == ".js":
        kind = "text/javascript"
    else:
        kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    return f"{kind}; charset=utf-8" if kind.startswith("text/") else kind


def respond_static(handler):
    # Lecture 4 (ch. 3): client-server communication — a read-only file request that never leaves gui/dist
    path = handler.path.split("?", 1)[0]
    try:
        check_headers("GET", handler.headers)
        target = static_file(handler.server.dist, path)
        if target is not None:
            return 200, target.read_bytes(), content_type(target)
    except MiniOSError as problem:
        return 400, error_data(problem.code, problem.message), None
    except OSError:
        target = None
    missing = path == "/" and not handler.server.dist.is_dir()
    return 404, error_data(E01, NOT_BUILT if missing else f"unknown path '{path}'"), None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?", 1)[0].startswith(STREAM_PATH):
            self.send_stream(self.path.split("?", 1)[0])
            return
        if is_api(self.path.split("?", 1)[0]):
            self.send_json(*respond(self, "GET"))
            return
        status, body, kind = respond_static(self)
        if kind is None:
            self.send_json(status, body)
        else:
            self.send_payload(status, body, kind)

    def do_POST(self):
        self.send_json(*respond(self, "POST"))

    def send_json(self, status, data):
        payload = json.dumps({"version": VERSION, **data}).encode("utf-8")
        self.send_payload(status, payload, JSON_TYPE)

    # Lecture 4 (ch. 3): client-server communication — server-sent events carry one run's log as it happens
    def send_stream(self, path):
        try:
            check_headers("GET", self.headers)
        except MiniOSError as problem:
            self.send_json(400, error_data(problem.code, problem.message))
            return
        run = self.server.runs.runs.get(path[len(STREAM_PATH):])
        if run is None:
            self.send_json(404, error_data(E01, f"unknown path '{path}'"))
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            for event, data in run.events():
                self.wfile.write(f"event: {event}\ndata: {json.dumps(data)}\n\n".encode("utf-8"))
        except ConnectionError:
            self.close_connection = True

    def send_payload(self, status, payload, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format, *args):
        pass


def make_server(shell=None, port=DEFAULT_PORT):
    server = ThreadingHTTPServer((HOST, port), Handler)
    server.shell = shell if shell is not None else Shell()
    server.shell.banker = getattr(server.shell, "banker", None)
    server.shell.memory = getattr(server.shell, "memory", None)
    server.lock = threading.Lock()
    server.runs = SyncRuns()
    server.dist = DIST
    return server
