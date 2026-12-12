# CPU Scheduling Simulator

An interactive Python desktop application built with **Tkinter** (Python standard library only) for simulating, animating, and comparing classic CPU scheduling algorithms.

## Features

* **Four Scheduling Algorithms**
  * **FCFS** (First Come First Serve — non-preemptive)
  * **SJF** (Shortest Job First — non-preemptive)
  * **SRTF** (Shortest Remaining Time First — preemptive, event-driven)
  * **Round Robin (RR)** (preemptive with a configurable integer time quantum and step-by-step slice log)
* **Animated Gantt Chart**
  * Real-time progress cursor, clock readout, **Play / Pause**, **Step** (to next time boundary), **Reset**, and selectable playback speed (**Slow**, **Normal**, **Fast**)
  * Hover inspection showing each block's interval (`[start -> end]`) and duration, plus `Idle` CPU intervals
  * Legend mapping each process ID to its color, arrival time (`AT`), and burst time (`BT`)
* **Metrics & Side-by-Side Comparison**
  * KPI cards and per-process tables for Completion Time (`CT`), Turnaround Time (`TAT`), Waiting Time (`WT`), Response Time (`RT`), CPU Utilization (`%`), Throughput, and Context Switches
  * **Comparison** tab highlighting lowest averages and summarizing algorithm trade-offs
* **Input & Workflow Controls**
  * Support for **1 to 20** processes with custom IDs, arrival times (`AT >= 0`), burst times (`BT >= 1`), and RR quantum (`>= 1`)
  * Sample workload loader, input reset, tab quick-jump buttons, and keyboard shortcuts (`F5` or `Ctrl+Return` to run and animate)[cite: 1]

## Requirements

* **Python 3** (no external packages required; uses `tkinter`, `ttk`, `messagebox`, and `collections.deque`)[cite: 1]

## How to Run

```bash
python pt2.py
