import json
import platform
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .errors import E01, E02, E03, E99, MiniOSError
from .pcb import parse_csv, parse_int, parse_name
from .shell import Shell

HOST = "127.0.0.1"
LOCAL_NAMES = ("127.0.0.1", "localhost")
DEFAULT_PORT = 8765
VERSION = "1.0"
MAX_BODY_BYTES = 1_000_000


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
        shell.table.procs = parse_csv(str(body["csv"]))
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


ROUTES = {
    ("GET", "/api/health"): get_health,
    ("GET", "/api/processes"): get_processes,
    ("POST", "/api/load"): post_load,
    ("POST", "/api/spawn"): post_spawn,
    ("POST", "/api/kill"): post_kill,
    ("POST", "/api/reset"): post_reset,
}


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


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_json(*respond(self, "GET"))

    def do_POST(self):
        self.send_json(*respond(self, "POST"))

    def send_json(self, status, data):
        payload = json.dumps({"version": VERSION, **data}).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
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
    return server
