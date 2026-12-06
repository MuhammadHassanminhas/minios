# MiniOS - Usage Guide

## 1. Introduction

This guide explains how to interact with MiniOS using its command-line shell.

## 2. Loading Workloads

To load a sample workload, use:

```bash
load workloads/sample.csv
```

Expected output:

```text
LOADED 4 processes from workloads/sample.csv
```

## 3. CPU Scheduling

To execute Round Robin scheduling with a time quantum of 4:

```bash
sched rr 4
```

The simulator displays:
- Gantt Chart
- Completion Time
- Turnaround Time
- Waiting Time
- Response Time
- CPU Utilization
- Throughput
- Context Switches

## 4. Banker's Algorithm

To execute Banker's Algorithm:

```bash
bankers workloads/bankers.txt
```

The simulator calculates the NEED matrix and displays whether the system is in a safe state.

## 5. Resource Request

To request additional resources:

```bash
request 1 1 0 2
```

The simulator checks the request and displays whether it is granted.

## 6. Memory Management

Initialize memory:

```bash
mem init 1000
```

Allocate memory using First Fit:

```bash
malloc 1 100 first
```

## 7. Paging

Set the page size:

```bash
pagesize 4096
```

Create a page table:

```bash
pagetable 1 5 2 7 1
```

Translate a logical address:

```bash
translate 1 9000
```

## 8. Synchronization Experiments

Run the Dining Philosophers experiment:

```bash
sync philosophers
```

Run the race condition experiment:

```bash
sync race
```

The race experiment compares shared-counter results with and without locking.

## 9. System Probe

The probe experiment requires Linux because it uses `/proc` and `taskset`.

On unsupported systems, it returns:

```text
ERR E11
```

## 10. Important Notes

- Python 3.10 or newer is required.
- Core MiniOS modules use the Python standard library.
- Analysis features require additional dependencies.
- Linux is required for the system probe.

## 11. Conclusion

MiniOS provides an interactive environment for experimenting with process scheduling, memory management, synchronization, and deadlock avoidance.
