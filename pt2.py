"""
CPU Scheduling Simulator
------------------------
Algorithms : FCFS, non-preemptive SJF, preemptive SRTF, Round Robin (RR)
GUI        : Python 3 + tkinter (standard library only)

Run:  python pt2.py

Metrics (per process)
    CT  = completion time
    TAT = CT - AT          (turnaround time)
    WT  = TAT - BT         (waiting time)
    RT  = first CPU time - AT   (response time)

Conventions used
    * All times are non-negative integers (burst times are >= 1).
    * Ties are broken by earlier arrival, then by input order.
    * SRTF: on a tie in remaining time, the running process keeps the CPU.
    * RR: processes that arrive at the same moment a quantum ends are placed in
      the ready queue BEFORE the preempted process is re-queued.
    * If the CPU has nothing to run, an "Idle" block is shown in the Gantt chart.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from collections import deque

IDLE = "Idle"
MAX_PROCESSES = 20

PALETTE = [
    "#2563eb",  # Royal Blue
    "#f59e0b",  # Warm Amber
    "#10b981",  # Emerald Green
    "#f43f5e",  # Coral Rose
    "#8b5cf6",  # Electric Violet
    "#06b6d4",  # Cyan
    "#f97316",  # Tangerine
    "#84cc16",  # Lime
    "#ec4899",  # Hot Pink
    "#6366f1",  # Indigo
    "#14b8a6",  # Teal
    "#eab308",  # Goldenrod
]

ALGO_ACCENTS = {
    "cmp":  {"color": "#4f46e5", "soft": "#eef2ff", "badge": "#e0e7ff"},
    "fcfs": {"color": "#0284c7", "soft": "#f0f9ff", "badge": "#e0f2fe"},
    "sjf":  {"color": "#059669", "soft": "#ecfdf5", "badge": "#d1fae5"},
    "srtf": {"color": "#7c3aed", "soft": "#f5f3ff", "badge": "#ede9fe"},
    "rr":   {"color": "#d97706", "soft": "#fffbeb", "badge": "#fef3c7"},
}

THEME = {
    "bg": "#eef2ff",
    "card": "#ffffff",
    "card_alt": "#f8fafc",
    "border": "#cbd5e1",
    "text": "#0f172a",
    "muted": "#475569",
    "accent": "#4f46e5",
    "accent_hover": "#4338ca",
    "accent_soft": "#eef2ff",
    "success_soft": "#dcfce7",
    "success_text": "#15803d",
    "avg_bg": "#e0e7ff",
    "stripe": "#f8fafc",
    "idle_bg": "#e2e8f0",
    "idle_fg": "#475569",
    "cursor": "#e11d48",
}

SPEED_DELAYS = {
    "Slow": 140,
    "Normal": 65,
    "Fast": 25,
}


# =====================================================================
#                          SIMULATION CORE
# =====================================================================

def add_segment(segs, pid, start, end, merge=True):
    """Append (pid, start, end) to the timeline; merge with the previous block if contiguous."""
    if end <= start:
        return
    if merge and segs and segs[-1][0] == pid and segs[-1][2] == start:
        segs[-1] = (pid, segs[-1][1], end)
    else:
        segs.append((pid, start, end))


def build_result(name, title, procs, segs, first, comp, log=None):
    """Turn raw simulation output into per-process metrics, averages and statistics."""
    rows = []
    for p in procs:  # keep the user's input order
        pid = p["pid"]
        ct = comp[pid]
        tat = ct - p["at"]
        wt = tat - p["bt"]
        rt = first[pid] - p["at"]
        rows.append({
            "pid": pid, "at": p["at"], "bt": p["bt"],
            "ct": ct, "tat": tat, "wt": wt, "rt": rt
        })
    n = len(rows)
    avg = {k: sum(r[k] for r in rows) / n for k in ("ct", "tat", "wt", "rt")}
    end_time = segs[-1][2]
    busy = sum(e - s for pid, s, e in segs if pid != IDLE)
    run_segs = [s for s in segs if s[0] != IDLE]
    switches = sum(1 for a, b in zip(run_segs, run_segs[1:]) if a[0] != b[0])
    return {
        "name": name, "title": title, "segments": segs, "rows": rows, "avg": avg,
        "throughput": n / end_time, "util": 100.0 * busy / end_time,
        "switches": switches, "log": log or [],
    }


def fcfs(procs):
    order = sorted(procs, key=lambda p: (p["at"], p["idx"]))
    segs, first, comp, t = [], {}, {}, 0
    for p in order:
        if t < p["at"]:
            add_segment(segs, IDLE, t, p["at"])
            t = p["at"]
        first[p["pid"]] = t
        t += p["bt"]
        add_segment(segs, p["pid"], first[p["pid"]], t)
        comp[p["pid"]] = t
    return build_result("FCFS", "First Come First Serve", procs, segs, first, comp)


def sjf(procs):
    """Non-preemptive Shortest Job First."""
    waiting = list(procs)
    segs, first, comp, t = [], {}, {}, 0
    while waiting:
        ready = [p for p in waiting if p["at"] <= t]
        if not ready:
            nxt = min(p["at"] for p in waiting)
            add_segment(segs, IDLE, t, nxt)
            t = nxt
            continue
        p = min(ready, key=lambda x: (x["bt"], x["at"], x["idx"]))
        first[p["pid"]] = t
        t += p["bt"]
        add_segment(segs, p["pid"], first[p["pid"]], t)
        comp[p["pid"]] = t
        waiting.remove(p)
    return build_result("SJF", "Shortest Job First (non-preemptive)", procs, segs, first, comp)


def srtf(procs):
    """Preemptive Shortest Remaining Time First (event-driven)."""
    rem = {p["pid"]: p["bt"] for p in procs}
    segs, first, comp = [], {}, {}
    t, running = 0, None
    while len(comp) < len(procs):
        ready = [p for p in procs if p["at"] <= t and rem[p["pid"]] > 0]
        if not ready:
            nxt = min(p["at"] for p in procs if rem[p["pid"]] > 0)
            add_segment(segs, IDLE, t, nxt)
            t, running = nxt, None
            continue
        cur = min(ready, key=lambda x: (
            rem[x["pid"]],
            0 if x["pid"] == running else 1,
            x["at"], x["idx"]
        ))
        pid = cur["pid"]
        first.setdefault(pid, t)
        run_until = t + rem[pid]
        future = [p["at"] for p in procs if p["at"] > t]
        if future:  # a new arrival may preempt
            run_until = min(run_until, min(future))
        add_segment(segs, pid, t, run_until)
        rem[pid] -= run_until - t
        t, running = run_until, pid
        if rem[pid] == 0:
            comp[pid] = t
    return build_result("SRTF", "Shortest Remaining Time First (preemptive)", procs, segs, first, comp)


def round_robin(procs, quantum):
    order = sorted(procs, key=lambda p: (p["at"], p["idx"]))
    rem = {p["pid"]: p["bt"] for p in procs}
    segs, first, comp, log = [], {}, {}, []
    queue, ptr, t, step = deque(), 0, 0, 0

    def admit(upto):
        nonlocal ptr
        while ptr < len(order) and order[ptr]["at"] <= upto:
            queue.append(order[ptr])
            ptr += 1

    admit(t)
    while len(comp) < len(procs):
        if not queue:  # CPU idle until next arrival
            nxt = order[ptr]["at"]
            add_segment(segs, IDLE, t, nxt)
            t = nxt
            admit(t)
            continue
        p = queue.popleft()
        pid = p["pid"]
        first.setdefault(pid, t)
        before = rem[pid]
        ran = min(quantum, before)
        start = t
        t += ran
        rem[pid] -= ran
        add_segment(segs, pid, start, t, merge=False)  # keep every quantum visible
        admit(t)  # arrivals first ...
        if rem[pid] > 0:
            queue.append(p)  # ... then the preempted process
            status = "Preempted"
        else:
            comp[pid] = t
            status = "Finished"
        step += 1
        log.append({
            "step": step, "pid": pid, "start": start, "end": t,
            "before": before, "ran": ran, "remaining": rem[pid],
            "status": status,
            "queue": ", ".join(q["pid"] for q in queue) or "-"
        })
    return build_result("RR", f"Round Robin (quantum = {quantum})", procs, segs, first, comp, log)


# =====================================================================
#                              HELPERS
# =====================================================================

def timeline_text(segs):
    parts = [str(segs[0][1])]
    for pid, _s, e in segs:
        parts += [pid, str(e)]
    return "  |  ".join(parts)


def comparison_notes(quantum):
    return [
        ("FCFS", "Simplest and starvation-free, but short jobs can wait behind long ones (convoy effect).", "#0284c7"),
        ("SJF", "Lowers average waiting time vs. FCFS for non-preemptive jobs, though long jobs may starve.", "#059669"),
        ("SRTF", "Minimizes average waiting time for known bursts via preemption, with higher switch overhead.", "#7c3aed"),
        (f"RR (q={quantum})", "Provides fair CPU time slices and bounded response; smaller q lowers RT but increases switches.", "#d97706"),
    ]


# =====================================================================
#                                GUI
# =====================================================================

class SchedulerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CPU Scheduling Simulator — FCFS · SJF · SRTF · Round Robin")
        self.geometry("1400x880")
        self.minsize(1140, 750)
        self.configure(bg=THEME["bg"])

        self.entries = []       # [(pid_var, at_var, bt_var), ...]
        self.tabs = {}
        self.gantt_meta = {}    # canvas -> animation & block metadata
        self._pulse_job = None
        self._pulse_step = 0

        self.status_var = tk.StringVar(value="Ready. Configure processes and run simulation.")
        self.hover_var = tk.StringVar(value="Hover over any Gantt block to inspect its interval and duration.")

        self._setup_style()
        self._build_header()
        self._build_main_layout()
        self._bind_shortcuts()

        self.rebuild_rows(4)
        self.load_sample()
        self.run(animate_active=True)

    # ------------------------------------------------------------ style
    def _setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", background=THEME["bg"], foreground=THEME["text"], font=("Segoe UI", 10))
        style.configure("TFrame", background=THEME["bg"])
        style.configure("Card.TFrame", background=THEME["card"], relief="solid", borderwidth=1)
        style.configure("Subtle.TFrame", background=THEME["card_alt"])

        style.configure("TLabel", background=THEME["bg"], foreground=THEME["text"], font=("Segoe UI", 10))
        style.configure("CardLabel.TLabel", background=THEME["card"], foreground=THEME["text"], font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=THEME["card"], foreground=THEME["muted"], font=("Segoe UI", 9))
        style.configure("Section.TLabel", background=THEME["card"], foreground=THEME["text"], font=("Segoe UI", 11, "bold"))
        style.configure("Title.TLabel", background=THEME["bg"], foreground=THEME["text"], font=("Segoe UI", 16, "bold"))
        style.configure("Subtitle.TLabel", background=THEME["bg"], foreground=THEME["muted"], font=("Segoe UI", 9))

        style.configure("TLabelframe", background=THEME["card"], foreground=THEME["text"],
                        bordercolor=THEME["border"], relief="solid", borderwidth=1)
        style.configure("TLabelframe.Label", background=THEME["card"], foreground=THEME["accent"],
                        font=("Segoe UI", 10, "bold"))

        style.configure("TButton", font=("Segoe UI", 9, "bold"), padding=(9, 5))
        style.map("TButton", background=[("active", "#e0e7ff")])

        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 8),
                        foreground="#ffffff", background=THEME["accent"])
        style.map("Primary.TButton",
                  background=[("active", THEME["accent_hover"]), ("pressed", THEME["accent_hover"])],
                  foreground=[("disabled", "#cbd5e1")])

        style.configure("TNotebook", background=THEME["bg"], borderwidth=0, tabmargins=[2, 4, 2, 0])
        style.configure("TNotebook.Tab", font=("Segoe UI", 10, "bold"), padding=(14, 8),
                        background="#dbeafe", foreground=THEME["muted"])
        style.map("TNotebook.Tab",
                  background=[("selected", THEME["card"]), ("active", "#eef2ff")],
                  foreground=[("selected", THEME["accent"]), ("active", THEME["text"])])

        style.configure("Treeview", background=THEME["card"], fieldbackground=THEME["card"],
                        foreground=THEME["text"], rowheight=26, borderwidth=0, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background="#e0e7ff", foreground=THEME["text"],
                        font=("Segoe UI", 9, "bold"), relief="flat", padding=(4, 6))
        style.map("Treeview", background=[("selected", "#c7d2fe")], foreground=[("selected", THEME["text"])])

    def _bind_shortcuts(self):
        self.bind("<F5>", lambda _e: self.run(animate_active=True))
        self.bind("<Control-Return>", lambda _e: self.run(animate_active=True))

    # ----------------------------------------------------------- header
    def _build_header(self):
        hdr = tk.Frame(self, bg="#ffffff", padx=18, pady=12, highlightbackground="#c7d2fe", highlightthickness=1)
        hdr.pack(fill="x", padx=16, pady=(12, 6))

        accent_bar = tk.Frame(hdr, bg="#4f46e5", width=5)
        accent_bar.pack(side="left", fill="y", padx=(0, 12))

        left = tk.Frame(hdr, bg="#ffffff")
        left.pack(side="left", fill="x", expand=True)

        title_row = tk.Frame(left, bg="#ffffff")
        title_row.pack(anchor="w")
        tk.Label(
            title_row, text="CPU Scheduling Simulator", bg="#ffffff", fg="#0f172a",
            font=("Segoe UI", 15, "bold")
        ).pack(side="left")

        for pill_text, pill_bg, pill_fg in (
            ("FCFS", "#e0f2fe", "#0369a1"),
            ("SJF", "#d1fae5", "#047857"),
            ("SRTF", "#ede9fe", "#6d28d9"),
            ("ROUND ROBIN", "#fef3c7", "#b45309"),
        ):
            tk.Label(
                title_row, text=pill_text, bg=pill_bg, fg=pill_fg,
                font=("Segoe UI", 8, "bold"), padx=7, pady=2
            ).pack(side="left", padx=(8, 0))

        tk.Label(
            left,
            text="Animated Gantt timelines, color-coded metrics, Round Robin slice logs, and side-by-side comparison.",
            bg="#ffffff", fg=THEME["muted"], font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(3, 0))

        right = tk.Frame(hdr, bg="#ffffff")
        right.pack(side="right")
        ttk.Button(
            right, text="▶ Run & Animate (F5)", style="Primary.TButton",
            command=lambda: self.run(animate_active=True)
        ).pack(side="left")

    # ------------------------------------------------------ main layout
    def _build_main_layout(self):
        body = ttk.Frame(self, padding=(16, 4, 16, 8))
        body.pack(fill="both", expand=True)

        self._build_input_panel(body)
        self._build_results_panel(body)
        self._build_statusbar()

    def _build_input_panel(self, parent):
        left = ttk.Frame(parent, width=330)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)

        box = ttk.LabelFrame(left, text=" Process & Quantum Input ", padding=12)
        box.pack(fill="both", expand=True)

        cfg = ttk.Frame(box, style="CardLabel.TFrame")
        cfg.pack(fill="x")

        ttk.Label(cfg, text="Processes (1–20):", style="CardLabel.TLabel").grid(row=0, column=0, sticky="w")
        self.n_var = tk.StringVar(value="4")
        spin = ttk.Spinbox(
            cfg, from_=1, to=MAX_PROCESSES, width=5, justify="center",
            textvariable=self.n_var, command=self.apply_count
        )
        spin.grid(row=0, column=1, padx=(8, 6))
        spin.bind("<Return>", lambda e: (self.apply_count(), "break")[1])
        ttk.Button(cfg, text="Apply", width=7, command=self.apply_count).grid(row=0, column=2)

        ttk.Label(cfg, text="RR Quantum:", style="CardLabel.TLabel").grid(row=1, column=0, sticky="w", pady=(10, 0))
        self.q_var = tk.StringVar(value="3")
        q_entry = ttk.Entry(cfg, width=7, justify="center", textvariable=self.q_var)
        q_entry.grid(row=1, column=1, padx=(8, 6), pady=(10, 0))
        q_entry.bind("<Return>", lambda e: (self.run(animate_active=True), "break")[1])

        ttk.Separator(box, orient="horizontal").pack(fill="x", pady=12)

        table_hdr = tk.Frame(box, bg="#eef2ff", padx=6, pady=5)
        table_hdr.pack(fill="x", pady=(0, 4))
        for text, w in (("Process ID", 9), ("Arrival (AT)", 11), ("Burst (BT)", 10)):
            tk.Label(
                table_hdr, text=text, bg="#eef2ff", fg="#3730a3",
                font=("Segoe UI", 8, "bold"), width=w, anchor="center"
            ).pack(side="left", expand=True)

        holder = ttk.Frame(box, style="CardLabel.TFrame")
        holder.pack(fill="both", expand=True)

        self.rows_canvas = tk.Canvas(
            holder, width=285, height=290, bg=THEME["card"],
            highlightthickness=1, highlightbackground=THEME["border"]
        )
        vs = ttk.Scrollbar(holder, orient="vertical", command=self.rows_canvas.yview)
        self.rows_frame = ttk.Frame(self.rows_canvas, style="CardLabel.TFrame")
        self.rows_frame.bind(
            "<Configure>",
            lambda _e: self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all"))
        )
        self.rows_canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")
        self.rows_canvas.configure(yscrollcommand=vs.set)
        self.rows_canvas.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self._bind_wheel(self.rows_canvas)

        btns = ttk.Frame(box, style="CardLabel.TFrame")
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(
            btns, text="Simulate All Algorithms", style="Primary.TButton",
            command=lambda: self.run(animate_active=True)
        ).pack(fill="x")

        row2 = ttk.Frame(btns, style="CardLabel.TFrame")
        row2.pack(fill="x", pady=(8, 0))
        ttk.Button(row2, text="Load Sample", command=self.load_sample).pack(side="left", expand=True, fill="x")
        ttk.Button(row2, text="Clear Inputs", command=self.clear_all).pack(
            side="left", expand=True, fill="x", padx=(8, 0)
        )

        formula_card = tk.Frame(box, bg="#f0f9ff", highlightbackground="#bae6fd", highlightthickness=1, padx=8, pady=8)
        formula_card.pack(fill="x", pady=(12, 0))
        tk.Label(
            formula_card,
            text="TAT = CT − AT   |   WT = TAT − BT   |   RT = Start − AT\nInteger times only (AT ≥ 0, BT ≥ 1, Quantum ≥ 1)",
            bg="#f0f9ff", fg="#0369a1", font=("Segoe UI", 8, "bold"), justify="left"
        ).pack(anchor="w")

    def _bind_wheel(self, canvas):
        def on_wheel(e):
            if e.num == 4:
                step = -2
            elif e.num == 5:
                step = 2
            else:
                step = -2 if e.delta > 0 else 2
            canvas.yview_scroll(step, "units")

        def enter(_):
            canvas.bind_all("<MouseWheel>", on_wheel)
            canvas.bind_all("<Button-4>", on_wheel)
            canvas.bind_all("<Button-5>", on_wheel)

        def leave(_):
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")

        canvas.bind("<Enter>", enter)
        canvas.bind("<Leave>", leave)

    # ------------------------------------------------------- input logic
    def rebuild_rows(self, n):
        old = [(p.get(), a.get(), b.get()) for p, a, b in self.entries]
        for child in self.rows_frame.winfo_children():
            child.destroy()
        self.entries = []

        for i in range(n):
            pv, av, bv = tk.StringVar(), tk.StringVar(), tk.StringVar()
            if i < len(old):
                pv.set(old[i][0])
                av.set(old[i][1])
                bv.set(old[i][2])
            else:
                pv.set(f"P{i + 1}")

            row_bg = THEME["card"] if i % 2 == 0 else THEME["stripe"]
            rframe = tk.Frame(self.rows_frame, bg=row_bg, pady=3, padx=4)
            rframe.pack(fill="x")

            dot = tk.Canvas(rframe, width=10, height=10, bg=row_bg, highlightthickness=0)
            dot.pack(side="left", padx=(0, 3))
            dot.create_oval(1, 1, 9, 9, fill=PALETTE[i % len(PALETTE)], outline="")

            tk.Label(
                rframe, text=f"{i + 1}.", width=2, anchor="e",
                bg=row_bg, fg=THEME["muted"], font=("Segoe UI", 9)
            ).pack(side="left", padx=(0, 3))

            for var, w in ((pv, 8), (av, 8), (bv, 8)):
                ent = ttk.Entry(rframe, width=w, justify="center", textvariable=var)
                ent.pack(side="left", padx=3, expand=True, fill="x")
                ent.bind("<Return>", lambda e: (self.run(animate_active=True), "break")[1])

            self.entries.append((pv, av, bv))

        self.n_var.set(str(n))
        self.rows_frame.update_idletasks()
        self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all"))

    def apply_count(self):
        try:
            n = int(self.n_var.get())
            if not 1 <= n <= MAX_PROCESSES:
                raise ValueError
        except ValueError:
            messagebox.showwarning(
                "Invalid Process Count",
                f"Please enter a whole number of processes between 1 and {MAX_PROCESSES}."
            )
            self.n_var.set(str(len(self.entries)))
            return
        if n != len(self.entries):
            self.rebuild_rows(n)

    def load_sample(self):
        sample = [("P1", 0, 8), ("P2", 1, 4), ("P3", 2, 9), ("P4", 3, 5)]
        self.entries = []
        self.rebuild_rows(len(sample))
        for (pv, av, bv), (pid, at, bt) in zip(self.entries, sample):
            pv.set(pid)
            av.set(str(at))
            bv.set(str(bt))
        self.q_var.set("3")
        self.status_var.set("Loaded sample workload (4 processes, quantum = 3).")

    def clear_all(self):
        for i, (pv, av, bv) in enumerate(self.entries):
            pv.set(f"P{i + 1}")
            av.set("")
            bv.set("")
        self.q_var.set("")

        for key, w in self.tabs.items():
            if key == "cmp":
                w["tree"].delete(*w["tree"].get_children())
                w["best_lbl"].configure(text="Run simulation to compare algorithms.")
                continue
            self._stop_animation(w["canvas"])
            w["canvas"].delete("all")
            self.gantt_meta[w["canvas"]] = {
                "items": [], "hover_id": None, "total": 0, "left": 20, "unit": 32,
                "top": 18, "height": 50, "progress_t": 0.0, "playing": False,
                "after_id": None, "cursor_id": None, "clock_lbl": w["clock_lbl"],
                "play_btn": w["play_btn"],
            }
            w["clock_lbl"].configure(text="t = 0.0")
            w["play_btn"].configure(text="▶ Play")
            for child in w["legend"].winfo_children():
                child.destroy()
            w["timeline"].configure(text="")
            for card_val in w["cards"].values():
                card_val.configure(text="—")
            w["tree"].delete(*w["tree"].get_children())
            if w["rr"]:
                w["quantum"].configure(text="")
                w["log"].delete(*w["log"].get_children())

        self.status_var.set("Cleared inputs and results. Enter values and click Simulate All Algorithms.")

    def read_inputs(self):
        procs, seen = [], set()
        for i, (pv, av, bv) in enumerate(self.entries):
            pid = pv.get().strip()
            if not pid:
                raise ValueError(f"Row {i + 1}: Process ID cannot be empty.")
            if pid in seen:
                raise ValueError(f"Process ID '{pid}' is duplicated.")
            seen.add(pid)

            try:
                at = int(av.get().strip())
                if at < 0:
                    raise ValueError
            except ValueError:
                raise ValueError(f"{pid}: Arrival Time (AT) must be an integer ≥ 0.")

            try:
                bt = int(bv.get().strip())
                if bt < 1:
                    raise ValueError
            except ValueError:
                raise ValueError(f"{pid}: Burst Time (BT) must be an integer ≥ 1.")

            procs.append({"pid": pid, "at": at, "bt": bt, "idx": i})

        if not procs:
            raise ValueError("Add at least one process.")

        try:
            q = int(self.q_var.get().strip())
            if q < 1:
                raise ValueError
        except ValueError:
            raise ValueError("Round Robin Time Quantum must be an integer ≥ 1.")

        return procs, q

    # ------------------------------------------------------ results panel
    def _build_results_panel(self, parent):
        right = ttk.Frame(parent)
        right.pack(side="left", fill="both", expand=True)

        self.nb = ttk.Notebook(right)
        self.nb.pack(fill="both", expand=True)
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self.tabs["cmp"] = self._build_compare_tab()
        self.tabs["fcfs"] = self._build_algo_tab("FCFS", "First Come First Serve (Non-Preemptive)", "fcfs")
        self.tabs["sjf"] = self._build_algo_tab("SJF", "Shortest Job First (Non-Preemptive)", "sjf")
        self.tabs["srtf"] = self._build_algo_tab("SRTF", "Shortest Remaining Time First (Preemptive)", "srtf")
        self.tabs["rr"] = self._build_algo_tab("Round Robin", "Round Robin (Preemptive, Fixed Quantum)", "rr", is_rr=True)

    def _on_tab_changed(self, _event):
        tab_keys = ["cmp", "fcfs", "sjf", "srtf", "rr"]
        idx = self.nb.index(self.nb.select())
        key = tab_keys[idx] if idx < len(tab_keys) else None
        if key and key != "cmp":
            canvas = self.tabs[key]["canvas"]
            meta = self.gantt_meta.get(canvas)
            if meta and meta["total"] > 0 and not meta["playing"]:
                self._start_animation(canvas, from_start=True)

    def _build_statusbar(self):
        bar = tk.Frame(self, bg="#1e293b", padx=14, pady=7)
        bar.pack(fill="x", side="bottom")
        self._status_dot = tk.Canvas(bar, width=10, height=10, bg="#1e293b", highlightthickness=0)
        self._status_dot.pack(side="left", padx=(0, 8))
        self._status_dot.create_oval(1, 1, 9, 9, fill="#34d399", outline="")

        tk.Label(
            bar, textvariable=self.status_var, bg="#1e293b", fg="#f8fafc",
            font=("Segoe UI", 9), anchor="w"
        ).pack(side="left", fill="x", expand=True)
        tk.Label(
            bar, textvariable=self.hover_var, bg="#1e293b", fg="#93c5fd",
            font=("Segoe UI", 9, "bold"), anchor="e"
        ).pack(side="right")

    def _pulse_status(self):
        if self._pulse_job:
            self.after_cancel(self._pulse_job)
            self._pulse_job = None
        self._pulse_step = 0
        colors = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#34d399"]

        def step():
            if self._pulse_step < len(colors):
                self._status_dot.delete("all")
                self._status_dot.create_oval(1, 1, 9, 9, fill=colors[self._pulse_step], outline="")
                self._pulse_step += 1
                self._pulse_job = self.after(140, step)
            else:
                self._pulse_job = None

        step()

    def _make_tree(self, parent, columns, widths, height, expand=False):
        holder = ttk.Frame(parent, style="CardLabel.TFrame")
        holder.pack(fill="both" if expand else "x", expand=expand, pady=(4, 4))

        tree = ttk.Treeview(holder, columns=[c[0] for c in columns], show="headings", height=height)
        for (cid, head), wd in zip(columns, widths):
            tree.heading(cid, text=head)
            tree.column(cid, width=wd, minwidth=max(48, wd // 2), anchor="center", stretch=True)

        vs = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
        hs = ttk.Scrollbar(holder, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)

        tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        holder.grid_rowconfigure(0, weight=1)
        holder.grid_columnconfigure(0, weight=1)

        tree.tag_configure("even", background=THEME["card"])
        tree.tag_configure("odd", background=THEME["stripe"])
        tree.tag_configure("avg", background=THEME["avg_bg"], foreground="#1e1b4b", font=("Segoe UI", 9, "bold"))
        tree.tag_configure("best", background=THEME["success_soft"], foreground=THEME["success_text"],
                           font=("Segoe UI", 9, "bold"))
        return tree

    def _make_kpi_row(self, parent, accent_color, soft_bg):
        row = ttk.Frame(parent, style="CardLabel.TFrame")
        row.pack(fill="x", pady=(6, 8))
        specs = [
            ("wt", "Avg Waiting Time", "#e11d48", "#fff1f2"),
            ("tat", "Avg Turnaround", accent_color, soft_bg),
            ("rt", "Avg Response Time", "#0284c7", "#f0f9ff"),
            ("util", "CPU Utilization", "#059669", "#ecfdf5"),
            ("thr", "Throughput", "#7c3aed", "#f5f3ff"),
            ("cs", "Context Switches", "#d97706", "#fffbeb"),
        ]
        cards = {}
        for idx, (key, label, fg_col, bg_col) in enumerate(specs):
            card = tk.Frame(
                row, bg=bg_col, highlightbackground=fg_col,
                highlightthickness=1, padx=10, pady=7
            )
            card.pack(side="left", expand=True, fill="both", padx=(0 if idx == 0 else 6, 0))
            tk.Label(card, text=label, bg=bg_col, fg=THEME["muted"],
                     font=("Segoe UI", 8, "bold")).pack(anchor="w")
            val_lbl = tk.Label(card, text="—", bg=bg_col, fg=fg_col,
                             font=("Segoe UI", 12, "bold"))
            val_lbl.pack(anchor="w", pady=(2, 0))
            cards[key] = val_lbl
        return cards

    def _build_algo_tab(self, tab_title, heading, algo_key, is_rr=False):
        acc = ALGO_ACCENTS[algo_key]
        outer = ttk.Frame(self.nb, padding=8)
        self.nb.add(outer, text=f"  {tab_title}  ")

        canvas = tk.Canvas(outer, bg=THEME["bg"], highlightthickness=0)
        vs = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        frame = ttk.Frame(canvas, padding=6)
        frame.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=frame, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win_id, width=e.width))
        canvas.configure(yscrollcommand=vs.set)

        canvas.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self._bind_wheel(canvas)

        w = {"rr": is_rr, "key": algo_key}

        # Gantt card
        gantt_card = tk.Frame(
            frame, bg=THEME["card"], highlightbackground=acc["color"],
            highlightthickness=1, padx=12, pady=12
        )
        gantt_card.pack(fill="x", pady=(0, 8))

        hdr_row = tk.Frame(gantt_card, bg=THEME["card"])
        hdr_row.pack(fill="x")

        tk.Label(
            hdr_row, text=heading, bg=THEME["card"], fg=acc["color"],
            font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        # Animation controls
        anim_bar = tk.Frame(hdr_row, bg=acc["soft"], padx=6, pady=3)
        anim_bar.pack(side="right")

        clock_lbl = tk.Label(
            anim_bar, text="t = 0.0", bg=acc["badge"], fg=acc["color"],
            font=("Consolas", 9, "bold"), padx=7, pady=2
        )
        clock_lbl.pack(side="left", padx=(0, 6))

        g_canvas = tk.Canvas(
            gantt_card, height=102, bg=THEME["card_alt"],
            highlightthickness=1, highlightbackground=THEME["border"]
        )

        play_btn = ttk.Button(
            anim_bar, text="⏸ Pause", width=8,
            command=lambda c=g_canvas: self._toggle_play(c)
        )
        play_btn.pack(side="left", padx=2)

        ttk.Button(
            anim_bar, text="⏭ Step", width=7,
            command=lambda c=g_canvas: self._step_animation(c)
        ).pack(side="left", padx=2)

        ttk.Button(
            anim_bar, text="↺ Reset", width=7,
            command=lambda c=g_canvas: self._reset_animation(c)
        ).pack(side="left", padx=2)

        tk.Label(
            anim_bar, text="Speed:", bg=acc["soft"], fg=THEME["muted"],
            font=("Segoe UI", 8, "bold")
        ).pack(side="left", padx=(8, 3))

        speed_var = tk.StringVar(value="Normal")
        speed_cb = ttk.Combobox(
            anim_bar, textvariable=speed_var, values=list(SPEED_DELAYS.keys()),
            width=7, state="readonly"
        )
        speed_cb.pack(side="left")

        w["clock_lbl"] = clock_lbl
        w["play_btn"] = play_btn

        legend = tk.Frame(gantt_card, bg=THEME["card"])
        legend.pack(fill="x", pady=(8, 6))
        w["legend"] = legend

        gf = tk.Frame(gantt_card, bg=THEME["card"])
        gf.pack(fill="x")
        ghs = ttk.Scrollbar(gf, orient="horizontal", command=g_canvas.xview)
        g_canvas.configure(xscrollcommand=ghs.set)
        g_canvas.pack(fill="x")
        ghs.pack(fill="x")

        self.gantt_meta[g_canvas] = {
            "items": [], "hover_id": None, "total": 0, "left": 20, "unit": 32,
            "top": 18, "height": 50, "progress_t": 0.0, "playing": False,
            "after_id": None, "cursor_id": None, "clock_lbl": clock_lbl,
            "play_btn": play_btn, "speed_var": speed_var,
        }
        g_canvas.bind("<Motion>", self._on_gantt_motion)
        g_canvas.bind("<Leave>", self._on_gantt_leave)
        w["canvas"] = g_canvas

        tl_box = tk.Frame(gantt_card, bg=acc["soft"], padx=8, pady=5)
        tl_box.pack(fill="x", pady=(8, 0))
        tk.Label(tl_box, text="Timeline:", bg=acc["soft"], fg=acc["color"],
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        w["timeline"] = tk.Label(
            tl_box, text="", bg=acc["soft"], fg=THEME["text"],
            font=("Consolas", 9), anchor="w", justify="left", wraplength=820
        )
        w["timeline"].pack(side="left", fill="x", expand=True)
        frame.bind("<Configure>", lambda e, lb=w["timeline"]: lb.configure(wraplength=max(320, e.width - 140)))

        # Metrics card
        metrics_card = tk.Frame(
            frame, bg=THEME["card"], highlightbackground=THEME["border"],
            highlightthickness=1, padx=12, pady=12
        )
        metrics_card.pack(fill="x", pady=(0, 8))
        tk.Label(
            metrics_card, text="Performance Summary & Per-Process Metrics",
            bg=THEME["card"], fg=THEME["text"], font=("Segoe UI", 11, "bold")
        ).pack(anchor="w")
        w["cards"] = self._make_kpi_row(metrics_card, acc["color"], acc["soft"])

        cols = [
            ("pid", "Process"), ("at", "Arrival (AT)"), ("bt", "Burst (BT)"),
            ("ct", "Completion (CT)"), ("tat", "Turnaround (TAT)"),
            ("wt", "Waiting (WT)"), ("rt", "Response (RT)")
        ]
        w["tree"] = self._make_tree(metrics_card, cols, [95, 95, 95, 120, 125, 110, 115], height=6)

        if is_rr:
            rr_card = tk.Frame(
                frame, bg=THEME["card"], highlightbackground=acc["color"],
                highlightthickness=1, padx=12, pady=12
            )
            rr_card.pack(fill="both", expand=True)
            w["quantum"] = tk.Label(
                rr_card, text="", bg=THEME["card"], fg=acc["color"],
                font=("Segoe UI", 11, "bold")
            )
            w["quantum"].pack(anchor="w")
            rcols = [
                ("step", "Step"), ("pid", "Process"), ("start", "Start"), ("end", "End"),
                ("before", "Before"), ("ran", "Ran"), ("rem", "Remaining"),
                ("status", "Status"), ("queue", "Ready Queue After")
            ]
            w["log"] = self._make_tree(
                rr_card, rcols, [55, 75, 65, 65, 80, 60, 85, 100, 220], height=7, expand=True
            )

        return w

    def _build_compare_tab(self):
        acc = ALGO_ACCENTS["cmp"]
        frame = ttk.Frame(self.nb, padding=12)
        self.nb.add(frame, text="  Comparison  ")

        top_card = tk.Frame(
            frame, bg=THEME["card"], highlightbackground=acc["color"],
            highlightthickness=1, padx=12, pady=12
        )
        top_card.pack(fill="x", pady=(0, 10))

        top_hdr = tk.Frame(top_card, bg=THEME["card"])
        top_hdr.pack(fill="x")
        tk.Label(
            top_hdr, text="Algorithm Comparison Overview", bg=THEME["card"],
            fg=acc["color"], font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        jump_bar = tk.Frame(top_hdr, bg=THEME["card"])
        jump_bar.pack(side="right")
        tk.Label(jump_bar, text="Inspect tab:", bg=THEME["card"], fg=THEME["muted"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
        for tab_idx, label in ((1, "FCFS"), (2, "SJF"), (3, "SRTF"), (4, "RR")):
            ttk.Button(
                jump_bar, text=label, width=6,
                command=lambda idx=tab_idx: self.nb.select(idx)
            ).pack(side="left", padx=2)

        best_lbl = tk.Label(
            top_card, text="", bg=acc["soft"], fg=acc["color"],
            font=("Segoe UI", 9, "bold"), anchor="w", padx=10, pady=6
        )
        best_lbl.pack(fill="x", pady=(8, 4))

        cols = [
            ("algo", "Algorithm"), ("ct", "Avg CT"), ("tat", "Avg TAT"),
            ("wt", "Avg WT"), ("rt", "Avg RT"), ("thr", "Throughput"),
            ("util", "CPU Util %"), ("cs", "Switches")
        ]
        tree = self._make_tree(top_card, cols, [250, 85, 90, 90, 90, 110, 95, 85], height=4)

        notes_card = tk.Frame(
            frame, bg=THEME["card"], highlightbackground=THEME["border"],
            highlightthickness=1, padx=12, pady=12
        )
        notes_card.pack(fill="both", expand=True)
        tk.Label(
            notes_card, text="Algorithm Trade-Offs & Conventions", bg=THEME["card"],
            fg=THEME["text"], font=("Segoe UI", 11, "bold")
        ).pack(anchor="w", pady=(0, 8))

        notes_grid = tk.Frame(notes_card, bg=THEME["card"])
        notes_grid.pack(fill="both", expand=True)
        notes_grid.columnconfigure(0, weight=1)
        notes_grid.columnconfigure(1, weight=1)

        note_labels = []
        for idx, (algo_name, desc, col) in enumerate(comparison_notes(3)):
            r, c = divmod(idx, 2)
            box = tk.Frame(
                notes_grid, bg=THEME["card_alt"], highlightbackground=col,
                highlightthickness=1, padx=12, pady=10
            )
            box.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 6, 0 if c == 1 else 6),
                     pady=(0 if r == 0 else 6, 0))
            title_l = tk.Label(box, text=algo_name, bg=THEME["card_alt"], fg=col,
                               font=("Segoe UI", 10, "bold"), anchor="w")
            title_l.pack(anchor="w")
            body_l = tk.Label(box, text=desc, bg=THEME["card_alt"], fg=THEME["muted"],
                              font=("Segoe UI", 9), anchor="w", justify="left", wraplength=420)
            body_l.pack(anchor="w", pady=(3, 0))
            note_labels.append((title_l, body_l))

        return {"tree": tree, "best_lbl": best_lbl, "note_labels": note_labels}

    # --------------------------------------------------- Gantt & animation
    def _populate_legend(self, legend_frame, procs, colors):
        for child in legend_frame.winfo_children():
            child.destroy()

        for p in procs:
            pid = p["pid"]
            item = tk.Frame(legend_frame, bg=THEME["card"], padx=4)
            item.pack(side="left", padx=(0, 10))
            swatch = tk.Canvas(item, width=13, height=13, bg=THEME["card"], highlightthickness=0)
            swatch.pack(side="left", padx=(0, 4))
            swatch.create_rectangle(0, 0, 13, 13, fill=colors[pid], outline="#1e293b", width=1)
            tk.Label(
                item, text=f"{pid} (AT={p['at']}, BT={p['bt']})",
                bg=THEME["card"], fg=THEME["text"], font=("Segoe UI", 8, "bold")
            ).pack(side="left")

        idle_item = tk.Frame(legend_frame, bg=THEME["card"], padx=4)
        idle_item.pack(side="left")
        iswatch = tk.Canvas(idle_item, width=13, height=13, bg=THEME["card"], highlightthickness=0)
        iswatch.pack(side="left", padx=(0, 4))
        iswatch.create_rectangle(0, 0, 13, 13, fill=THEME["idle_bg"], outline="#64748b", width=1)
        tk.Label(
            idle_item, text="Idle CPU", bg=THEME["card"], fg=THEME["muted"], font=("Segoe UI", 8)
        ).pack(side="left")

    def _draw_gantt(self, canvas, segs, colors):
        self._stop_animation(canvas)
        canvas.delete("all")
        meta = self.gantt_meta[canvas]
        meta["items"] = []
        meta["hover_id"] = None
        meta["cursor_id"] = None
        meta["progress_t"] = 0.0

        total = segs[-1][2]
        unit = max(28, min(58, 920 / max(total, 1)))
        left, top, height = 20, 18, 50
        axis_y = top + height + 15

        meta["total"] = total
        meta["left"] = left
        meta["unit"] = unit
        meta["top"] = top
        meta["height"] = height

        canvas.create_line(left, axis_y, left + total * unit, axis_y, fill="#94a3b8", width=1)

        for pid, s, e in segs:
            x0, x1 = left + s * unit, left + e * unit
            is_idle = pid == IDLE
            fill = THEME["idle_bg"] if is_idle else colors[pid]
            outline = "#64748b" if is_idle else "#1e293b"
            fg = THEME["idle_fg"] if is_idle else "#ffffff"

            # Base block (shown at full width in subtle ghost/completed state)
            rect_id = canvas.create_rectangle(
                x0, top, x1, top + height,
                fill=fill, outline=outline, width=1.5,
                stipple="gray25" if is_idle else ""
            )

            # Animated fill overlay that expands as progress_t passes through [s, e]
            anim_id = canvas.create_rectangle(
                x0, top, x0, top + height,
                fill=fill, outline=outline, width=1.5,
                stipple="gray25" if is_idle else ""
            )

            width_px = x1 - x0
            if is_idle:
                label = "Idle" if width_px >= 34 else ""
            else:
                label = pid if width_px >= 24 else ""

            text_id = None
            if label:
                text_id = canvas.create_text(
                    (x0 + x1) / 2, top + height / 2, text=label,
                    fill=fg, font=("Segoe UI", 9, "bold")
                )

            canvas.create_line(x0, axis_y - 3, x0, axis_y + 3, fill="#64748b")
            canvas.create_text(
                x0, axis_y + 12, text=str(s),
                fill=THEME["muted"], font=("Consolas", 8)
            )

            meta["items"].append({
                "rect_id": rect_id,
                "anim_id": anim_id,
                "text_id": text_id,
                "pid": pid,
                "start": s,
                "end": e,
                "x0": x0,
                "x1": x1,
                "top": top,
                "bottom": top + height,
                "outline": outline,
            })

        end_x = left + total * unit
        canvas.create_line(end_x, axis_y - 3, end_x, axis_y + 3, fill="#64748b")
        canvas.create_text(
            end_x, axis_y + 12, text=str(total),
            fill=THEME["text"], font=("Consolas", 8, "bold")
        )

        # Moving time cursor
        meta["cursor_id"] = canvas.create_line(
            left, top - 8, left, top + height + 8,
            fill=THEME["cursor"], width=2.5
        )

        canvas.configure(scrollregion=(0, 0, left * 2 + total * unit, axis_y + 26))
        canvas.xview_moveto(0)
        self._render_progress(canvas, 0.0)

    def _render_progress(self, canvas, t_val):
        meta = self.gantt_meta.get(canvas)
        if not meta:
            return
        total = meta["total"]
        t_clamped = max(0.0, min(float(total), t_val))
        meta["progress_t"] = t_clamped

        for item in meta["items"]:
            s, e = item["start"], item["end"]
            if t_clamped <= s:
                fill_x = item["x0"]
                active = False
            elif t_clamped >= e:
                fill_x = item["x1"]
                active = False
            else:
                frac = (t_clamped - s) / max(e - s, 1e-9)
                fill_x = item["x0"] + frac * (item["x1"] - item["x0"])
                active = True

            canvas.coords(item["anim_id"], item["x0"], item["top"], fill_x, item["bottom"])
            if item["text_id"]:
                canvas.itemconfigure(
                    item["text_id"],
                    font=("Segoe UI", 10, "bold") if active else ("Segoe UI", 9, "bold")
                )

        cursor_x = meta["left"] + t_clamped * meta["unit"]
        if meta["cursor_id"]:
            canvas.coords(
                meta["cursor_id"],
                cursor_x, meta["top"] - 8, cursor_x, meta["top"] + meta["height"] + 8
            )

        meta["clock_lbl"].configure(text=f"t = {t_clamped:.1f} / {total}")

    def _start_animation(self, canvas, from_start=False):
        meta = self.gantt_meta.get(canvas)
        if not meta or meta["total"] <= 0:
            return
        self._stop_animation(canvas)
        if from_start or meta["progress_t"] >= meta["total"]:
            meta["progress_t"] = 0.0
        meta["playing"] = True
        meta["play_btn"].configure(text="⏸ Pause")
        self._tick_animation(canvas)

    def _stop_animation(self, canvas):
        meta = self.gantt_meta.get(canvas)
        if not meta:
            return
        if meta.get("after_id"):
            self.after_cancel(meta["after_id"])
            meta["after_id"] = None
        meta["playing"] = False
        if meta.get("play_btn"):
            meta["play_btn"].configure(text="▶ Play")

    def _tick_animation(self, canvas):
        meta = self.gantt_meta.get(canvas)
        if not meta or not meta["playing"]:
            return
        step_t = 0.25
        nxt_t = meta["progress_t"] + step_t
        if nxt_t >= meta["total"]:
            self._render_progress(canvas, float(meta["total"]))
            self._stop_animation(canvas)
            return

        self._render_progress(canvas, nxt_t)
        speed_name = meta["speed_var"].get() if "speed_var" in meta else "Normal"
        delay = SPEED_DELAYS.get(speed_name, 65)
        meta["after_id"] = self.after(delay, lambda: self._tick_animation(canvas))

    def _toggle_play(self, canvas):
        meta = self.gantt_meta.get(canvas)
        if not meta or meta["total"] <= 0:
            return
        if meta["playing"]:
            self._stop_animation(canvas)
        else:
            self._start_animation(canvas, from_start=(meta["progress_t"] >= meta["total"]))

    def _step_animation(self, canvas):
        meta = self.gantt_meta.get(canvas)
        if not meta or meta["total"] <= 0:
            return
        self._stop_animation(canvas)
        cur = meta["progress_t"]
        # Jump to next boundary or 1.0 unit
        boundaries = sorted({it["start"] for it in meta["items"]} | {it["end"] for it in meta["items"]})
        next_b = next((b for b in boundaries if b > cur + 1e-6), min(float(meta["total"]), cur + 1.0))
        self._render_progress(canvas, next_b)

    def _reset_animation(self, canvas):
        meta = self.gantt_meta.get(canvas)
        if not meta:
            return
        self._stop_animation(canvas)
        self._render_progress(canvas, 0.0)

    def _on_gantt_motion(self, event):
        canvas = event.widget
        meta = self.gantt_meta.get(canvas)
        if not meta:
            return
        cx = canvas.canvasx(event.x)
        cy = canvas.canvasy(event.y)

        matched = None
        for item in meta["items"]:
            if item["x0"] <= cx <= item["x1"] and item["top"] <= cy <= item["bottom"]:
                matched = item
                break

        prev_id = meta["hover_id"]
        new_id = matched["rect_id"] if matched else None

        if prev_id and prev_id != new_id:
            prev_item = next((i for i in meta["items"] if i["rect_id"] == prev_id), None)
            if prev_item:
                canvas.itemconfigure(prev_item["anim_id"], width=1.5, outline=prev_item["outline"])

        if matched:
            canvas.itemconfigure(matched["anim_id"], width=2.5, outline="#0f172a")
            meta["hover_id"] = new_id
            dur = matched["end"] - matched["start"]
            if matched["pid"] == IDLE:
                self.hover_var.set(f"CPU Idle  |  Interval: [{matched['start']} → {matched['end']}]  |  Duration: {dur}")
            else:
                self.hover_var.set(
                    f"Process {matched['pid']}  |  Interval: [{matched['start']} → {matched['end']}]  |  Duration: {dur}"
                )
        else:
            meta["hover_id"] = None
            self.hover_var.set("Hover over any Gantt block to inspect its interval and duration.")

    def _on_gantt_leave(self, event):
        canvas = event.widget
        meta = self.gantt_meta.get(canvas)
        if meta and meta["hover_id"]:
            prev_item = next((i for i in meta["items"] if i["rect_id"] == meta["hover_id"]), None)
            if prev_item:
                canvas.itemconfigure(prev_item["anim_id"], width=1.5, outline=prev_item["outline"])
            meta["hover_id"] = None
        self.hover_var.set("Hover over any Gantt block to inspect its interval and duration.")

    # ---------------------------------------------------------- run
    def run(self, animate_active=False):
        try:
            procs, q = self.read_inputs()
        except ValueError as exc:
            messagebox.showerror("Invalid Input", str(exc))
            return

        colors = {p["pid"]: PALETTE[i % len(PALETTE)] for i, p in enumerate(procs)}
        results = {
            "fcfs": fcfs(procs),
            "sjf": sjf(procs),
            "srtf": srtf(procs),
            "rr": round_robin(procs, q),
        }

        for key, res in results.items():
            self._fill_algo_tab(self.tabs[key], res, procs, colors, q)

        self._fill_compare_tab(list(results.values()), q)
        self._pulse_status()
        self.status_var.set(
            f"Simulated {len(procs)} process(es) across FCFS, SJF, SRTF, and Round Robin (quantum = {q})."
        )

        if animate_active:
            tab_keys = ["cmp", "fcfs", "sjf", "srtf", "rr"]
            idx = self.nb.index(self.nb.select())
            cur_key = tab_keys[idx] if idx < len(tab_keys) else None
            if cur_key and cur_key != "cmp":
                self._start_animation(self.tabs[cur_key]["canvas"], from_start=True)

    def _fill_algo_tab(self, w, res, procs, colors, q):
        self._populate_legend(w["legend"], procs, colors)
        self._draw_gantt(w["canvas"], res["segments"], colors)
        w["timeline"].configure(text=timeline_text(res["segments"]))

        a = res["avg"]
        cards = w["cards"]
        cards["wt"].configure(text=f"{a['wt']:.2f}")
        cards["tat"].configure(text=f"{a['tat']:.2f}")
        cards["rt"].configure(text=f"{a['rt']:.2f}")
        cards["util"].configure(text=f"{res['util']:.1f}%")
        cards["thr"].configure(text=f"{res['throughput']:.3f}")
        cards["cs"].configure(text=str(res["switches"]))

        tree = w["tree"]
        tree.delete(*tree.get_children())
        tree.configure(height=min(len(res["rows"]) + 1, 10))
        for idx, r in enumerate(res["rows"]):
            tag = "even" if idx % 2 == 0 else "odd"
            tree.insert("", "end", tags=(tag,), values=(
                r["pid"], r["at"], r["bt"], r["ct"], r["tat"], r["wt"], r["rt"]
            ))

        tree.insert("", "end", tags=("avg",), values=(
            "Average", "—", "—", f"{a['ct']:.2f}", f"{a['tat']:.2f}", f"{a['wt']:.2f}", f"{a['rt']:.2f}"
        ))

        if w["rr"]:
            w["quantum"].configure(
                text=f"Round Robin Execution Log (Time Quantum = {q})"
            )
            log = w["log"]
            log.delete(*log.get_children())
            for idx, e in enumerate(res["log"]):
                tag = "even" if idx % 2 == 0 else "odd"
                log.insert("", "end", tags=(tag,), values=(
                    e["step"], e["pid"], e["start"], e["end"], e["before"],
                    e["ran"], e["remaining"], e["status"], e["queue"]
                ))

    def _fill_compare_tab(self, results, q):
        tree = self.tabs["cmp"]["tree"]
        tree.delete(*tree.get_children())

        min_wt = min(r["avg"]["wt"] for r in results)
        min_tat = min(r["avg"]["tat"] for r in results)
        min_rt = min(r["avg"]["rt"] for r in results)

        for idx, r in enumerate(results):
            a = r["avg"]
            is_best_wt = abs(a["wt"] - min_wt) < 1e-9
            tag = "best" if is_best_wt else ("even" if idx % 2 == 0 else "odd")
            label = r["title"] if r["name"] != "RR" else f"Round Robin (quantum = {q})"
            tree.insert("", "end", tags=(tag,), values=(
                label, f"{a['ct']:.2f}", f"{a['tat']:.2f}", f"{a['wt']:.2f}",
                f"{a['rt']:.2f}", f"{r['throughput']:.3f}", f"{r['util']:.1f}%", r["switches"]
            ))
        tree.configure(height=len(results))

        best_wt_algos = ", ".join(r["name"] for r in results if abs(r["avg"]["wt"] - min_wt) < 1e-9)
        best_tat_algos = ", ".join(r["name"] for r in results if abs(r["avg"]["tat"] - min_tat) < 1e-9)
        best_rt_algos = ", ".join(r["name"] for r in results if abs(r["avg"]["rt"] - min_rt) < 1e-9)
        self.tabs["cmp"]["best_lbl"].configure(
            text=(
                f"Lowest Avg WT: {best_wt_algos} ({min_wt:.2f})   •   "
                f"Lowest Avg TAT: {best_tat_algos} ({min_tat:.2f})   •   "
                f"Lowest Avg RT: {best_rt_algos} ({min_rt:.2f})   (rows highlighted in green show lowest Avg WT)"
            )
        )

        for (_t_lbl, b_lbl), (_name, desc, _col) in zip(self.tabs["cmp"]["note_labels"], comparison_notes(q)):
            b_lbl.configure(text=desc)


if __name__ == "__main__":
    SchedulerApp().mainloop()