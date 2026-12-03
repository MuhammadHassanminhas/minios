import sys
import time

from .errors import E03, MiniOSError

MAX_TICKS = 100
LABEL_STEP = 5
TOTAL_SECONDS = 3.0
MAX_DELAY = 0.1


def check_size(result):
    if len(result.trace) > MAX_TICKS:
        raise MiniOSError(E03, f"--animate supports at most {MAX_TICKS} ticks, got {len(result.trace)}")


def axis(width, ticks):
    cells = [" "] * (ticks + 4)
    free_from = 0
    for t in range(0, ticks + 1, LABEL_STEP):
        label = str(t)
        if t >= free_from:
            cells[t : t + len(label)] = label
            free_from = t + len(label) + 1
    return (" " * width + "".join(cells)).rstrip()


def cell(tick, pid):
    if tick.running == pid:
        return "#"
    return "." if pid in tick.ready else " "


def chart(result, upto):
    width = max(4, max(len(row.name) for row in result.rows) + 1)
    shown = result.trace[:upto]
    lines = [axis(width, len(result.trace))]
    lines += [(row.name.ljust(width) + "".join(cell(tick, row.pid) for tick in shown)).rstrip() for row in result.rows]
    return "\n".join(lines)


def final_chart(result):
    return chart(result, len(result.trace))


def frames(result):
    return [f"{chart(result, index + 1)}\nt={tick.t} {tick.reason}" for index, tick in enumerate(result.trace)]


def delay_for(result):
    return min(MAX_DELAY, TOTAL_SECONDS / len(result.trace))


def terminal_write(text):
    sys.stdout.write(text)
    sys.stdout.flush()


def play(result, write=terminal_write, sleep=time.sleep):
    pause, height = delay_for(result), 0
    for frame in frames(result):
        if height:
            write(f"\x1b[{height}F\x1b[J")
        write(frame + "\n")
        height = frame.count("\n") + 1
        sleep(pause)
