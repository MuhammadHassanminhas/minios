# MiniOS

A small operating-system simulator and lab in Python: a shell with a process table, a CPU-scheduling simulator,
a real multithreaded synchronization lab, the Banker's algorithm, contiguous memory and paging a Linux process
experiment, a scheduling benchmark with analysis, and a policy advisor

## Requirements

- Python 3.10 or newer. The core (`minios/`) uses the standard library only.
- `analysis.py` needs pandas and matplotlib: `python3 -m pip install -r requirements-analysis.txt`.
- `probe` needs Linux (`/proc`, `taskset`); on other systems it prints `ERR E11`.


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



## Known limitations 

- The scheduler is  tick simulator context switches are counted but cost No time.
- The race demo call  empty function between reading and writing the counter. Plain `counter += 1` lost no
  update on CPython 3.10–3.14 in our measurements, because the interpreter switches threads only at certain points.
- `probe` works only on Linux; its numbers depend on the machine and load at the time of the run. `--policy rr`
  needs root (or `ulimit -r` > 0); without it the probe stop with `ERR E11` before any workload run and writes no files.
- Live `sync` logs and `--animate` replays started from the Terminal panel print in the shell that runs `gui`; the panel shows the command's returned output.


  ## System Architecture

MiniOS follows a modular architecture in which each component performs a specific operating system-related task.

The project is divided into the following major modules:

- **Shell Module:** Provides an interactive command-line interface.
- **Process Management:** Maintains and manages process information.
- **CPU Scheduling:** Simulates different CPU scheduling algorithms.
- **Synchronization:** Demonstrates multithreading and synchronization concepts.
- **Banker's Algorithm:** Checks system resource allocation and safe states.
- **Memory Management:** Simulates contiguous memory allocation and paging.
- **Benchmarking:** Evaluates scheduling performance through workload analysis.
- **Policy Advisor:** Provides insights based on scheduling and system performance.


  ## Features Description

MiniOS provides the following features:

1. Interactive shell for executing operating system commands.
2. Process table and process management simulation.
3. CPU scheduling algorithms with Gantt chart representation.
4. Multithreaded synchronization experiments.
5. Race condition demonstration with and without locks.
6. Banker's algorithm for deadlock avoidance.
7. Contiguous memory allocation simulation.
8. Paging and logical-to-physical address translation.
9. Scheduling benchmark and performance analysis.
10. Policy advisor for analyzing scheduling decisions.


    ## Technologies Used

The MiniOS project uses the following technologies:

- **Python 3.10+:** Main programming language.
- **Pandas:** Data processing and benchmark analysis.
- **Matplotlib:** Data visualization and performance graphs.

  ## Learning Outcomes

Through the development of MiniOS, the project demonstrates practical understanding of fundamental operating system concepts.

- Understanding process management and CPU scheduling.
- Learning how scheduling algorithms affect system performance.
- Understanding race conditions, locks, and thread synchronization.
- Applying Banker's algorithm for deadlock avoidance.
- Understanding memory allocation and paging mechanisms.
- Exploring logical and physical address translation.
- Learning how to benchmark and analyze system performance.
- Developing practical Python programming and modular software development skills.
- **Python Threading:** Multithreading and synchronization experiments.
- **Linux `/proc`:** Process information for the system probe.
- **Git and GitHub:** Version control and project collaboration.


## Installation Guide

### Prerequisites

- Python 3.10 or newer
- Git
- Linux (required for the system probe)

### Steps

**1. Clone the repository**

```bash
git clone YOUR_REPOSITORY_URL
```

**2. Navigate to the project directory**

```bash
cd MiniOS
```

**3. Install analysis dependencies**

```bash
python3 -m pip install -r requirements-analysis.txt
```

**4. Run the project**

Use the project's main Python entry point to launch the MiniOS shell.

**Note:** The core MiniOS modules use Python's standard library. The analysis dependencies are required only for benchmark analysis.
