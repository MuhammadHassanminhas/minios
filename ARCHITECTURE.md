# MiniOS - System Architecture

## 1. Introduction

MiniOS is a small operating-system simulator developed using Python. It demonstrates fundamental operating system concepts through separate modules and interactive commands.

## 2. Architectural Components

The system consists of the following major components:

### 2.1 Shell Interface
Provides an interactive command-line environment where users can execute MiniOS commands.

### 2.2 Process Management
Maintains process information and provides a process table for managing workloads.

### 2.3 CPU Scheduling Module
Simulates CPU scheduling algorithms and calculates performance metrics such as:
- Completion Time
- Turnaround Time
- Waiting Time
- Response Time
- CPU Utilization
- Throughput

### 2.4 Synchronization Module
Demonstrates multithreading concepts, race conditions, locks, and the Dining Philosophers problem.

### 2.5 Deadlock Avoidance Module
Implements Banker's Algorithm to determine whether resource allocation is in a safe state.

### 2.6 Memory Management Module
Demonstrates contiguous memory allocation techniques and memory management concepts.

### 2.7 Paging Module
Simulates page tables and translates logical addresses into physical addresses.

### 2.8 Benchmarking and Policy Advisor
Analyzes scheduling performance and provides insights based on benchmark results.

## 3. System Workflow

1. User enters commands through the shell.
2. The shell processes the requested operation.
3. The relevant module performs the operation.
4. The system displays results and performance information.

## 4. Architecture Overview

MiniOS follows a modular design that separates different operating system concepts into independent functional components.

This structure makes the simulator easier to understand, maintain, and extend.

## 5. Conclusion

The architecture of MiniOS provides a practical way to explore operating system concepts through Python-based simulation and experiments.
