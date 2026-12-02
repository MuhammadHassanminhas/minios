import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .errors import E01, E02, E04, E99, MiniOSError
from .pcb import ProcessTable, format_table, parse_int, parse_name

try:
    import readline
except ImportError:
    pass

PROMPT = "minios> "


def expect_args(args, count, usage):
    if len(args) != count:
        raise MiniOSError(E02, f"usage: {usage}")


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
        self.table = ProcessTable()
        self.commands = {}
        self.register("help", "help", "list all commands", self.cmd_help)
        self.register("load", "load <file>", "load processes from a CSV file", self.cmd_load)
        self.register("ps", "ps", "show the process table", self.cmd_ps)
        self.register(
            "spawn",
            "spawn <name> <arrival> <burst> <priority>",
            "add one process",
            self.cmd_spawn,
        )
        self.register("kill", "kill <pid>", "terminate a process", self.cmd_kill)
        self.register("reset", "reset", "clear all state", self.cmd_reset)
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

    def run_lines(self, lines, out):
        for raw in lines:
            line = raw.rstrip("\r\n")
            out.write(f"{PROMPT}{line}\n")
            text = self.execute(line)
            if text:
                out.write(text + "\n")
            if not self.running:
                break

    def run_interactive(self):
        while self.running:
            try:
                line = input(PROMPT)
            except EOFError:
                print()
                break
            except KeyboardInterrupt:
                print()
                continue
            text = self.execute(line)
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
        expect_args(args, 0, "ps")
        return format_table(self.table.procs)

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

    def cmd_reset(self, args):
        expect_args(args, 0, "reset")
        self.table.reset()
        return "RESET"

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
