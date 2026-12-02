import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .errors import E01, E02, E04, E99, MiniOSError

try:
    import readline
except ImportError:
    pass

PROMPT = "minios> "


@dataclass(frozen=True)
class Command:
    usage: str
    summary: str
    handler: Callable


class Shell:
    def __init__(self, seed=0):
        self.seed = seed
        self.running = True
        self.commands = {}
        self.register("help", "help", "list all commands", self.cmd_help)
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

    def cmd_exit(self, args):
        if args:
            raise MiniOSError(E02, "usage: exit")
        self.running = False
        return ""


def main(script=None, seed=0):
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
