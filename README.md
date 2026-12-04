# MiniOS

A small operating-system simulator and lab in Python: a shell with a process table, a CPU-scheduling simulator,
a real multithreaded synchronization lab, the Banker's algorithm, contiguous memory and paging, a Linux process
experiment, a scheduling benchmark with analysis, and a policy advisor.

## Requirements

- Python 3.10 or newer. The core (`minios/`) uses the standard library only.
- `analysis.py` needs pandas and matplotlib: `python3 -m pip install -r requirements-analysis.txt`.
- `probe` needs Linux (`/proc`, `taskset`); on other systems it prints `ERR E11`.

## How to run

```
python3 -m minios                       # interactive shell, prompt "minios> "
python3 -m minios --script demo.txt     # run commands from a file; each line is echoed after the prompt
python3 -m minios --seed 7              # accepted and stored (default 0); no command uses it yet, bench uses seeds 1-10
python3 -m unittest                     # all tests (also run by GitHub Actions on Python 3.10)
python3 -m minios.bench [--out PATH]    # write results/bench.csv
python3 -m minios.bench --extras        # write results/extras.csv (Jain's index, Little's law) and results/starvation.csv
python3 analysis.py [--bench PATH] [--out DIR]   # results/summary.csv, results/plots/*.png and results/extras_summary.csv
python3 -m minios.probe [--runs 5] [--out DIR] [--policy normal|batch|rr] [--cores 1|all]   # Linux experiment, writes results/probe.csv and system.txt
```

In `--script` mode errors do not stop the script and the exit code is 0. `exit` or end of input leaves the shell.

## Commands

Type `help` in the shell for the same list. Process ids in `bankers`/`request` start at P0 (row 0 of the file).

| Command | What it does |
|---|---|
| `help` | list all commands |
| `load <file>` | load processes from a CSV (`pid,name,arrival,burst,priority`); replaces the table |
| `ps` | show the process table |
| `ps --tree` | parent/child tree: `<pid> <name> <STATE>`, children indented 2 spaces under their parent |
| `spawn <name> <arrival> <burst> <priority>` | add one process (pid = highest pid + 1) |
| `kill <pid>` | mark a process TERMINATED |
| `fork <pid>` | copy a process as a new child `<name>.c` (pid = max + 1): `FORKED pid <p> as pid <c>`; a killed parent leaves its children |
| `log` | every state change so far: `<n>: pid <p> <OLD> -> <NEW> (<cmd>)` from load, spawn, kill, fork and sched; `reset` clears it |
| `reset` | clear processes, Banker's data, memory and page tables |
| `sched <fcfs\|sjf\|srtf\|priority\|rr\|mlfq> [quantum]` | simulate CPU scheduling; `rr` needs a quantum; `mlfq` = Q0 quantum 4, Q1 quantum 8, Q2 FCFS, new jobs enter Q0, a full quantum demotes, a higher queue pre-empts |
| `sched priority [--preempt] [--aging]` | `--preempt`: a ready job with a strictly lower priority number pre-empts; `--aging`: every 5 ticks spent ready lowers the priority number by 1 (min 0) |
| `sched <algo> [quantum] ... --animate` | bonus: replays the finished trace as a growing text Gantt chart (`#` running, `.` waiting) in the terminal, about 3 s at most; under `--script` or piped input there is no delay — the normal output plus the final chart; up to 100 ticks |
| `sync race` | two threads add 1,000,000 each, without and then with a lock |
| `sync bounded-buffer [threads] [seconds]` | producers/consumers, buffer of 5, mutex + two semaphores, live log |
| `sync philosophers [n] [seconds]` | dining philosophers that cannot deadlock, live log |
| `sync philosophers [n] [seconds] --deadlock` | every philosopher holds the left fork and waits for the right; after `seconds` a watchdog prints the wait-for cycle `DEADLOCK: P0 -> P1 -> ... -> P0` and stops all threads |
| `sync readers-writers [threads] [seconds]` | readers share, a writer is alone; writer priority (a waiting writer blocks new readers), live log, `RW: reads= writes= max_readers=` |
| `bankers <file>` | load available/allocation/max, print the Need matrix and `SAFE: <...>` or `UNSAFE` |
| `request <pid> <r1> <r2> ...` | resource-request algorithm: `GRANTED` or `DENIED (...)` |
| `detect <file>` | deadlock detection on available/allocation/request: `NO DEADLOCK: ...`, or `DEADLOCKED: ...` and one wait-for edge per line |
| `mem init <size>` | create contiguous memory of `<size>` KB |
| `malloc <pid> <size> <first\|best\|worst>` | allocate one block for a process |
| `free <pid>` | release the block; neighbouring holes merge |
| `mem` | memory map, total external fragmentation and largest hole |
| `pagesize <bytes>` | set the page size |
| `pagetable <pid> <f0> <f1> ...` | set a process's page table (frame per page) |
| `translate <pid> <logical>` | `PAGE= OFFSET= FRAME= PHYSICAL=` or `INVALID: page beyond page table` |
| `tlb <pid> <logical...>` | per address `HIT`/`MISS` + translation through a fresh 4-entry LRU TLB, then `TLB: hits= misses= ratio= EAT= ns` (EAT = h·110 + (1−h)·210) |
| `pagerep <fifo\|lru\|opt\|all> <frames> <ref...>` | `FIFO faults=<n>` per algorithm (`all` = FIFO, LRU, OPT); OPT tie evicts the lowest page |
| `advise <file>` | rank 9 scheduling configurations for a workload and recommend one |
| `probe [--policy normal\|batch\|rr] [--cores 1\|all]` | run the Linux process experiment (5 runs); `--policy` sets SCHED_BATCH or SCHED_RR in each child (`rr` needs root or an RT limit, else `ERR E11`), `--cores all` drops the `taskset -c 0` pinning; the `policy` and `cpus` columns are read back from `/proc` |
| `bench` | run the scheduler benchmark and write `results/bench.csv` |
| `gui [port]` | start the HTTP API on 127.0.0.1 (default port 8765, `0` = any free port) in the background, print `GUI <url>` and open the browser; under `--script` no browser opens |
| `exit` | leave the shell |

Defaults: `sync bounded-buffer` 4 threads (half producers, rounded up, 5 items each), `sync philosophers` 5
philosophers (3 meals each), `sync readers-writers` 6 threads (a third writers, at least 1; 3 operations each), timeout 3 s; threads 2–64, seconds 1–60.

## Examples

```
minios> load workloads/sample.csv
LOADED 4 processes from workloads/sample.csv
minios> sched rr 4
GANTT: [0-P1-4] [4-P2-7] [7-P3-11] [11-P4-15] [15-P1-16] [16-P3-20] [20-P4-22]
PID  CT   TAT  WT   RT
P1   16   16   11   0
P2   7    6    3    3
P3   20   18   10   5
P4   22   19   13   8
AVG_WT=9.25 AVG_TAT=14.75 AVG_RT=4.00 CPU_UTIL=100.00% THROUGHPUT=0.18 SWITCHES=6
minios> bankers workloads/bankers.txt
NEED
P0 7 4 3
P1 1 2 2
P2 6 0 0
P3 0 1 1
P4 4 3 1
SAFE: <P1,P3,P0,P2,P4>
minios> request 1 1 0 2
GRANTED
minios> mem init 1000
MEMORY 1000 KB
minios> malloc 1 100 first
ALLOCATED P1 [0-100]
minios> pagesize 4096
PAGESIZE 4096
minios> pagetable 1 5 2 7 1
PAGETABLE P1 5 2 7 1
minios> translate 1 9000
PAGE=2 OFFSET=808 FRAME=7 PHYSICAL=29480
minios> sync philosophers
[0 ms] phil-0 PICKUP fork=0
...
MEALS: P0=3 P1=3 P2=3 P3=3 P4=3
ALL_ATE: 5 of 5
```

`sync race` prints `NO_LOCK: total=<n> expected=2000000 lost=<k>` (the lost count changes every run) and
`WITH_LOCK: total=2000000 expected=2000000 lost=0`.

## Output formats and errors

- Scheduling ties: earlier arrival, then lower PID. RR: a process arriving exactly when a quantum ends joins the
  ready queue before the pre-empted process.
- `ps` columns: `PID NAME STATE ARR BURST REM PRIO FIRST FINISH`, `-` for times not set yet.
- `mem`: one line per region `[start-end] P<pid>` or `[start-end] HOLE`, then
  `EXTERNAL_FRAG=<n> KB LARGEST_HOLE=<n> KB`.
- Errors are one line, `ERR <code>: <message>`, and the shell continues:

| Code | Meaning |
|---|---|
| E01 | unknown command |
| E02 | wrong number of arguments (shows the usage) |
| E03 | bad argument value |
| E04 | file not found or unreadable |
| E05 | malformed file content (names the line) |
| E06 | nothing to work on (no processes, no Banker's file, memory or page size/table not set) |
| E07 | unknown pid |
| E08 | duplicate pid |
| E09 | unknown algorithm, problem or fit |
| E10 | memory allocation failure |
| E11 | probe needs Linux |
| E12 | a sync demo did not finish within its timeout |
| E99 | unexpected internal error (caught; the shell keeps running) |

`DENIED (...)`, `UNSAFE` and `INVALID: ...` are normal results, not errors.

## Repository layout

```
minios/      __main__.py shell.py pcb.py scheduler.py sync_lab.py banker.py memory.py probe.py bench.py
             advisor.py api.py errors.py
analysis.py  summary table and plots from results/bench.csv
tests/       unittest suite (runs under pytest too)
workloads/   sample.csv, starve.csv, bankers.txt, bad_*.csv (malformed inputs for tests)
results/     bench.csv, summary.csv, extras.csv, extras_summary.csv, starvation.csv, probe.csv, system.txt, plots/*.png
```

## Task split

| Member | Work |
|---|---|
| Aliasghar | shell skeleton and REPL, error codes, PCB and process table with CSV loading, shell commands `load` `ps` `spawn` `kill` `reset`, Banker's algorithm core, contiguous-memory core |
| Muhammad Hassan | CPU scheduler (FCFS, SJF, SRTF, Priority, RR) and `sched`, sync lab and `sync`, shell commands `bankers` `request` `mem` `malloc` `free`, paging and `pagesize` `pagetable` `translate`, Linux probe and `probe`, benchmark and `bench`, analysis and plots, policy advisor and `advise`, HTTP API for the GUI, CI workflow, fuzz tests |

Git history shows the author of every commit.

## GUI

Needs Node.js 20.9 or newer (tested with node 22.23.1, npm 10.9.8). Python alone is enough for everything else.
The page is a Next.js static export (React, Tailwind CSS, shadcn/ui parts, ECharts, TanStack Table); `npm run build`
writes it to `gui/dist`, and nothing outside `gui/dist` is needed at run time.

```
cd gui && npm ci && npm run build && cd ..
python3 -m minios
minios> load workloads/sample.csv
minios> gui
```

`gui [port]` (default 8765) serves the built page and the JSON API on 127.0.0.1 only. The page and the REPL share one
session. The sidebar groups the nine panels (Run, Kernel, Data) and folds to icons; Ctrl+K (Cmd+K on a Mac) opens a
panel search; `/#memory` style links open a panel directly; the theme button switches light (default) and dark.

Dev mode (live reload while editing the page): start `gui` in the REPL (port 8765), then `cd gui && npm run dev` and
open http://localhost:3000. The dev server forwards `/api/*` to http://127.0.0.1:8765; set `MINIOS_API` to use another
port, e.g. `MINIOS_API=http://127.0.0.1:9000 npm run dev`. The Scheduler panel runs one algorithm on the loaded processes and draws the Gantt chart and the metrics
table. The Advisor panel shows the `advise` ranking for a workload file or the loaded processes.
The Overview panel shows the process table and the transition log, and can load, spawn, kill and reset.
The Sync Lab panel starts one `sync` problem and shows its log as it happens (one run at a time; leaving the
panel stops watching, not the run).
The Deadlock panel runs the Banker safety check and requests, and deadlock detection with its wait-for graph.
The Memory panel does contiguous allocation, address translation and page replacement; the API adds `POST /api/translate` and `POST /api/pagerep` (frame contents after every reference).
The Probe and Benchmark panels only read the files in `results/`; they never run an experiment.
It has a light theme (default) and a dark theme.

## Known limitations

- The scheduler is a tick simulator: context switches are counted but cost no time.
- The race demo calls an empty function between reading and writing the counter. Plain `counter += 1` lost no
  updates on CPython 3.10–3.14 in our measurements, because the interpreter switches threads only at certain points.
- `probe` works only on Linux; its numbers depend on the machine and load at the time of the run. `--policy rr`
  needs root (or `ulimit -r` > 0); without it the probe stops with `ERR E11` before any workload runs and writes no files.
- Live `sync` logs and `--animate` replays started from the Terminal panel print in the shell that runs `gui`; the panel shows the command's returned output.

## Report

REPORT.pdf (sources in `report/`). Rebuild from the repository root with pandoc and xelatex:

```
pandoc report/*.md -V geometry:margin=1.5cm -V fontsize=10pt --pdf-engine=xelatex -V mainfont="Liberation Sans" -V monofont="Liberation Mono" -o REPORT.pdf
```
