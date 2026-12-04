# 1. Design summary

MiniOS is a teaching operating-system simulator in Python 3.10 (standard library only in `minios/`). One interactive
shell drives every module; the same commands run from a script file (`--script`) and through a local HTTP API, with identical text.

## Modules

| Module | Lecture | Responsibility | Main data structures |
|------|------|------------------|------------|
| `shell.py` | 4 (ch. 3) | REPL, command table, argument checks, error lines; `render.py` replays `sched --animate` | `Command` table (dict); one `Shell` holds all state |
| `pcb.py` | 4 (ch. 3) | process table, CSV loading, `spawn`/`kill` | `PCB` dataclass, `State` enum |
| `scheduler.py` | 7 (ch. 6) | FCFS, SJF, SRTF, Priority, RR, MLFQ on integer ticks | `TraceTick`, `Segment`, `Row`, `ScheduleResult` |
| `sync_lab.py` | 8–9 (ch. 5) | real threads: race with/without lock, bounded buffer, dining philosophers, readers-writers | `LogEvent` log, one result class per demo |
| `banker.py` | 10–11 (ch. 7) | Banker's safety check and resource requests | `BankerState` (available, allocation, max) |
| `memory.py` | 12–13 (ch. 8) | contiguous allocation (first/best/worst fit), paging and address translation | `Region` list, `MemoryMap`, `Translation` |
| `probe.py` | 3, 4, 7 | real Linux children, reads `/proc` | rows of `probe.csv` |
| `bench.py` + `analysis.py` | 7, CLO 3 | seeded workloads, all algorithms, CSV + plots | `BenchProcess`; `bench.csv`, `summary.csv` |
| `advisor.py` | 7 | recommends a policy for a workload | `Profile`, `Advice` |
| `api.py` | — | HTTP JSON front end on 127.0.0.1 (contract v1.6) | one shared `Shell` |
| `gui/` | — | React front end; draws only what the API returns | TypeScript types of the API replies |
| `errors.py` | — | errors | `MiniOSError(code, msg)` |

## Design rules

- **Core returns data, `format_*` makes text.** Core functions return dataclasses; only the `format_*`
  functions build output text. The API returns the same text plus the data as JSON.
- **Integer time.** The scheduler counts ticks; it never reads the clock, so every schedule is reproducible and
  can be checked by hand.
- **Fixed tie-break rule** for all algorithms: same key → earlier arrival → lower PID; a process arriving exactly
  when a quantum ends joins the ready queue before the pre-empted process.
- **Errors never crash the shell.** Bad input raises `MiniOSError` with a code (E01–E12, E99; catalogue in README); the shell prints one
  `ERR` line and continues.
- **Seeded randomness only** (`random.Random(seed)`), so every benchmark row can be regenerated.

## Data flow

```
 user / --script file / GUI (HTTP)
            │
            ▼
   shell.py  ──parse──►  Command table  ──►  handler
            │                                   │
            │                     ┌─────────────┼──────────────┬─────────────┐
            ▼                     ▼             ▼              ▼             ▼
   pcb.py (process table) ─► scheduler.py   banker.py      memory.py     sync_lab.py
                                  │
                     bench.py ────┘──► results/bench.csv ──► analysis.py ──► summary.csv, plots/*.png
                     advisor.py ──► simulate() for 9 configurations ──► recommendation
   probe.py ──► real Linux children ──► /proc ──► results/probe.csv, system.txt
```
