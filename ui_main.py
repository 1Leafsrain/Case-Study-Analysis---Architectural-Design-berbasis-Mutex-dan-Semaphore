"""
UI Utama — Simulasi Race Condition & Mutex (Sistem Penjualan Tiket Konser)
==========================================================================
Menggunakan tkinter + matplotlib untuk menampilkan:
  • Input konfigurasi (jumlah request, jumlah run)
  • Tombol: Run Tahap 1, Run Tahap 2, Run Semua, Clear
  • Kartu metrik hasil Tahap 1 & Tahap 2
  • Log output scrollable (stdout redirect, terminal-like)
  • Tabel perbandingan performa
  • Bar chart waktu eksekusi
"""

import sys
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Pastikan module tahap1 & tahap2 bisa diimport
sys.path.insert(0, os.path.dirname(__file__))
import tahap1_race_condition as t1
import tahap2_mutex_solution as t2


# ──────────────────────────────────────────────────────────────
# KONSTANTA TEMA
# ──────────────────────────────────────────────────────────────
BG_ROOT    = "#1a1a2e"   # biru gelap untuk window utama
BG_FRAME   = "#16213e"   # sedikit lebih terang
BG_CARD    = "#0f3460"   # kartu metrik
BG_LOG     = "#0d0d0d"   # log area
FG_LIGHT   = "#e0e0e0"
FG_TITLE   = "#e94560"
FG_ACCENT  = "#00d9ff"
FG_GREEN   = "#39ff14"
FG_RED     = "#ff4757"
FG_YELLOW  = "#ffa502"
FONT_TITLE = ("Segoe UI", 16, "bold")
FONT_HEAD  = ("Segoe UI", 10, "bold")
FONT_BODY  = ("Segoe UI", 10)
FONT_LOG   = ("Consolas", 9)
FONT_BIG   = ("Segoe UI", 22, "bold")


# ──────────────────────────────────────────────────────────────
# HELPER: Redirect stdout ke queue
# ──────────────────────────────────────────────────────────────
class TextRedirector:
    """Redirect sys.stdout ke queue; UI membaca queue via polling."""

    def __init__(self, log_queue: queue.Queue):
        self._queue = log_queue
        self._real  = sys.__stdout__   # tetap tulis ke terminal asli juga

    def write(self, text: str):
        self._queue.put(text)
        if self._real:
            self._real.write(text)

    def flush(self):
        if self._real:
            self._real.flush()


# ──────────────────────────────────────────────────────────────
# WIDGET: Kartu Metrik satu tahap
# ──────────────────────────────────────────────────────────────
class MetricCard(ttk.LabelFrame):
    """Kartu berisi label-label metrik untuk satu tahap simulasi."""

    _METRICS_T1 = [
        ("elapsed",    "Waktu Eksekusi",   lambda v: f"{v:.4f} detik"),
        ("sisa_tiket", "Sisa Tiket",       lambda v: str(v)),
        ("terjual",    "Tiket Terjual",    lambda v: str(v)),
        ("over_sold",  "Over-sold",        lambda v: str(v)),
        ("anomali",    "Anomali Tercatat", lambda v: str(v)),
    ]
    _METRICS_T2 = [
        ("elapsed",    "Waktu Eksekusi",   lambda v: f"{v:.4f} detik"),
        ("sisa_tiket", "Sisa Tiket",       lambda v: str(v)),
        ("terjual",    "Tiket Terjual",    lambda v: str(v)),
        ("over_sold",  "Over-sold",        lambda v: str(v)),
        ("lock_acq",   "Lock Acquired",    lambda v: str(v)),
    ]

    def __init__(self, parent, title: str, tahap: int, **kw):
        super().__init__(parent, text=f"  {title}  ", **kw)
        self.configure(style="Card.TLabelframe")
        self._tahap   = tahap
        self._metrics = self._METRICS_T1 if tahap == 1 else self._METRICS_T2
        self._labels  = {}
        self._build()

    def _build(self):
        # Status badge di atas
        self._status_var = tk.StringVar(value="Belum dijalankan")
        self._status_lbl = tk.Label(
            self, textvariable=self._status_var,
            font=("Segoe UI", 9, "bold"), bg=BG_CARD, fg=FG_YELLOW,
            padx=6, pady=2
        )
        self._status_lbl.grid(row=0, column=0, columnspan=2, sticky="ew", padx=8, pady=(6, 4))

        ttk.Separator(self, orient="horizontal").grid(
            row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=2
        )

        for idx, (key, label, _) in enumerate(self._metrics, start=2):
            tk.Label(
                self, text=label + ":", font=FONT_BODY,
                bg=BG_CARD, fg=FG_LIGHT, anchor="w"
            ).grid(row=idx, column=0, sticky="w", padx=(12, 4), pady=2)

            var = tk.StringVar(value="—")
            lbl = tk.Label(
                self, textvariable=var, font=("Segoe UI", 10, "bold"),
                bg=BG_CARD, fg=FG_ACCENT, anchor="e"
            )
            lbl.grid(row=idx, column=1, sticky="e", padx=(4, 12), pady=2)
            self._labels[key] = (var, lbl)

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)

    def update(self, hasil: dict):
        """Update semua label berdasarkan dict hasil simulasi."""
        for key, _, formatter in self._metrics:
            val = hasil.get(key, "—")
            var, lbl = self._labels[key]
            if val == "—":
                var.set("—")
            else:
                var.set(formatter(val))

        konsisten = hasil.get("konsisten", False)
        if konsisten:
            self._status_var.set("✓  KONSISTEN — Data Valid")
            self._status_lbl.configure(fg=FG_GREEN)
        else:
            self._status_var.set("✗  INKONSISTEN — Race Condition!")
            self._status_lbl.configure(fg=FG_RED)

    def reset(self):
        for key in self._labels:
            var, lbl = self._labels[key]
            var.set("—")
            lbl.configure(fg=FG_ACCENT)
        self._status_var.set("Belum dijalankan")
        self._status_lbl.configure(fg=FG_YELLOW)


# ──────────────────────────────────────────────────────────────
# APLIKASI UTAMA
# ──────────────────────────────────────────────────────────────
class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("Simulasi Race Condition & Mutex — Sistem Tiket Konser")
        self.geometry("1280x800")
        self.minsize(1100, 700)
        self.configure(bg=BG_ROOT)

        # State
        self._running      = False
        self._log_queue    = queue.Queue()
        self._hasil_t1     = []   # list hasil setiap run Tahap 1
        self._hasil_t2     = []   # list hasil setiap run Tahap 2

        # Redirect stdout
        self._redirector = TextRedirector(self._log_queue)
        sys.stdout = self._redirector

        self._setup_styles()
        self._build_banner()
        self._build_config()
        self._build_main_pane()
        self._build_bottom_pane()
        self._build_statusbar()

        # Mulai polling log queue
        self._poll_log_queue()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Styles ──────────────────────────────────────────────
    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure(".",
            background=BG_ROOT, foreground=FG_LIGHT,
            font=FONT_BODY, borderwidth=0)
        style.configure("TFrame", background=BG_ROOT)
        style.configure("Inner.TFrame", background=BG_FRAME)

        style.configure("Card.TLabelframe",
            background=BG_CARD, foreground=FG_ACCENT,
            relief="flat", borderwidth=2,
            labelmargins=(8, 0))
        style.configure("Card.TLabelframe.Label",
            background=BG_CARD, foreground=FG_ACCENT,
            font=("Segoe UI", 11, "bold"))

        style.configure("TButton",
            background="#e94560", foreground="white",
            font=("Segoe UI", 10, "bold"),
            borderwidth=0, relief="flat", padding=(10, 6))
        style.map("TButton",
            background=[("active", "#c73652"), ("disabled", "#555555")],
            foreground=[("disabled", "#999999")])

        style.configure("Clear.TButton",
            background="#555577", foreground="white",
            font=("Segoe UI", 10, "bold"),
            borderwidth=0, relief="flat", padding=(10, 6))
        style.map("Clear.TButton",
            background=[("active", "#44446a"), ("disabled", "#333333")])

        style.configure("Treeview",
            background=BG_FRAME, foreground=FG_LIGHT,
            fieldbackground=BG_FRAME, font=FONT_BODY,
            rowheight=24)
        style.configure("Treeview.Heading",
            background="#0f3460", foreground=FG_ACCENT,
            font=FONT_HEAD, relief="flat")
        style.map("Treeview",
            background=[("selected", "#e94560")],
            foreground=[("selected", "white")])

        style.configure("TEntry",
            fieldbackground="#0f3460", foreground=FG_ACCENT,
            insertcolor=FG_ACCENT, font=FONT_BODY)
        style.configure("TLabel",
            background=BG_ROOT, foreground=FG_LIGHT, font=FONT_BODY)
        style.configure("Config.TLabel",
            background=BG_FRAME, foreground=FG_LIGHT, font=FONT_BODY)
        style.configure("TEntry", relief="flat")

    # ── Banner ──────────────────────────────────────────────
    def _build_banner(self):
        frame = tk.Frame(self, bg="#0f3460", pady=10)
        frame.pack(fill="x")

        tk.Label(
            frame,
            text="SIMULASI RACE CONDITION & MUTEX",
            font=("Segoe UI", 18, "bold"),
            bg="#0f3460", fg=FG_TITLE
        ).pack()
        tk.Label(
            frame,
            text="Sistem Penjualan Tiket Konser  ·  Python Threading  ·  Redis Distributed Lock Simulation",
            font=("Segoe UI", 10),
            bg="#0f3460", fg="#aaaacc"
        ).pack()

    # ── Config Bar ──────────────────────────────────────────
    def _build_config(self):
        outer = tk.Frame(self, bg=BG_FRAME, pady=8)
        outer.pack(fill="x", padx=10, pady=(6, 0))

        inner = tk.Frame(outer, bg=BG_FRAME)
        inner.pack()

        # --- Field: Jumlah Request ---
        tk.Label(inner, text="Jumlah Request:", bg=BG_FRAME, fg=FG_LIGHT,
                 font=FONT_BODY).grid(row=0, column=0, padx=(0, 6))
        self._var_req = tk.StringVar(value="500")
        tk.Entry(inner, textvariable=self._var_req, width=6,
                 bg="#0f3460", fg=FG_ACCENT, insertbackground=FG_ACCENT,
                 font=("Segoe UI", 11, "bold"), relief="flat",
                 justify="center").grid(row=0, column=1, padx=(0, 16))

        # --- Field: Jumlah Run ---
        tk.Label(inner, text="Jumlah Run:", bg=BG_FRAME, fg=FG_LIGHT,
                 font=FONT_BODY).grid(row=0, column=2, padx=(0, 6))
        self._var_run = tk.StringVar(value="3")
        tk.Entry(inner, textvariable=self._var_run, width=4,
                 bg="#0f3460", fg=FG_ACCENT, insertbackground=FG_ACCENT,
                 font=("Segoe UI", 11, "bold"), relief="flat",
                 justify="center").grid(row=0, column=3, padx=(0, 24))

        # --- Tombol ---
        self._btn_t1 = ttk.Button(inner, text="▶  Run Tahap 1",
                                   command=self._run_tahap1)
        self._btn_t1.grid(row=0, column=4, padx=4)

        self._btn_t2 = ttk.Button(inner, text="▶  Run Tahap 2",
                                   command=self._run_tahap2)
        self._btn_t2.grid(row=0, column=5, padx=4)

        self._btn_all = ttk.Button(inner, text="▶  Run Semua",
                                    command=self._run_all)
        self._btn_all.grid(row=0, column=6, padx=4)

        self._btn_clear = ttk.Button(inner, text="⟳  Clear",
                                      command=self._clear,
                                      style="Clear.TButton")
        self._btn_clear.grid(row=0, column=7, padx=(16, 0))

        self._buttons = [self._btn_t1, self._btn_t2, self._btn_all, self._btn_clear]

    # ── Main Pane (kiri: kartu, kanan: log) ─────────────────
    def _build_main_pane(self):
        pane = tk.PanedWindow(self, orient="horizontal",
                              bg=BG_ROOT, sashwidth=6,
                              sashpad=2, relief="flat")
        pane.pack(fill="both", expand=True, padx=10, pady=6)

        # ---- Kiri: dua kartu metrik ----
        left_frame = tk.Frame(pane, bg=BG_ROOT)
        pane.add(left_frame, minsize=320, width=380)

        self._card_t1 = MetricCard(
            left_frame,
            title="TAHAP 1 — Race Condition (Tanpa Lock)",
            tahap=1
        )
        self._card_t1.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        self._card_t2 = MetricCard(
            left_frame,
            title="TAHAP 2 — Mutex Solution (Redis Lock)",
            tahap=2
        )
        self._card_t2.pack(fill="both", expand=True, padx=4, pady=(4, 0))

        # ---- Kanan: log output ----
        right_frame = tk.Frame(pane, bg=BG_ROOT)
        pane.add(right_frame, minsize=400)

        tk.Label(
            right_frame, text="LOG OUTPUT",
            font=("Segoe UI", 9, "bold"),
            bg=BG_ROOT, fg=FG_ACCENT
        ).pack(anchor="w", padx=4)

        self._log = ScrolledText(
            right_frame,
            bg=BG_LOG, fg="#d4d4d4",
            font=FONT_LOG,
            insertbackground="#d4d4d4",
            wrap="none",
            state="disabled",
            relief="flat",
            borderwidth=0,
            padx=6, pady=6
        )
        self._log.pack(fill="both", expand=True, padx=4)

        # Colour tags
        self._log.tag_configure("anomali", foreground=FG_RED)
        self._log.tag_configure("ok",      foreground=FG_GREEN)
        self._log.tag_configure("title",   foreground=FG_ACCENT, font=("Consolas", 9, "bold"))
        self._log.tag_configure("warn",    foreground=FG_YELLOW)

    # ── Bottom Pane (kiri: tabel, kanan: chart) ─────────────
    def _build_bottom_pane(self):
        pane = tk.PanedWindow(self, orient="horizontal",
                              bg=BG_ROOT, sashwidth=6,
                              sashpad=2, relief="flat")
        pane.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        # ---- Kiri: tabel perbandingan ----
        left_frame = tk.Frame(pane, bg=BG_ROOT)
        pane.add(left_frame, minsize=320, width=420)

        tk.Label(
            left_frame, text="PERBANDINGAN PERFORMA",
            font=("Segoe UI", 9, "bold"),
            bg=BG_ROOT, fg=FG_ACCENT
        ).pack(anchor="w", padx=4)

        cols = ("Metrik", "Tanpa Lock (T1)", "Dengan Mutex (T2)")
        self._tree = ttk.Treeview(
            left_frame, columns=cols, show="headings",
            height=7, selectmode="browse"
        )
        for col in cols:
            self._tree.heading(col, text=col)
            self._tree.column(col, anchor="center",
                              width=130 if col != "Metrik" else 180,
                              minwidth=80)
        self._tree.pack(fill="both", expand=True, padx=4, pady=2)

        sb = ttk.Scrollbar(left_frame, orient="vertical",
                           command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)

        # ---- Kanan: bar chart ----
        right_frame = tk.Frame(pane, bg=BG_ROOT)
        pane.add(right_frame, minsize=350)

        tk.Label(
            right_frame, text="GRAFIK WAKTU EKSEKUSI",
            font=("Segoe UI", 9, "bold"),
            bg=BG_ROOT, fg=FG_ACCENT
        ).pack(anchor="w", padx=4)

        self._fig = Figure(figsize=(5, 3), dpi=90, facecolor=BG_FRAME)
        self._ax  = self._fig.add_subplot(111)
        self._ax.set_facecolor(BG_FRAME)
        self._ax.tick_params(colors=FG_LIGHT, labelsize=8)
        for spine in self._ax.spines.values():
            spine.set_edgecolor("#444466")
        self._ax.set_title("Waktu Eksekusi per Run", color=FG_LIGHT, fontsize=9)
        self._ax.set_ylabel("Detik", color=FG_LIGHT, fontsize=8)
        self._ax.text(0.5, 0.5, "Belum ada data",
                      transform=self._ax.transAxes,
                      ha="center", va="center",
                      color="#666688", fontsize=11)
        self._fig.tight_layout(pad=1.5)

        self._canvas = FigureCanvasTkAgg(self._fig, master=right_frame)
        self._canvas.draw()
        self._canvas.get_tk_widget().pack(fill="both", expand=True, padx=4)

    # ── Status Bar ──────────────────────────────────────────
    def _build_statusbar(self):
        self._status_var = tk.StringVar(value="Siap. Atur konfigurasi lalu tekan tombol Run.")
        bar = tk.Label(
            self, textvariable=self._status_var,
            bg="#0f3460", fg=FG_LIGHT,
            font=("Segoe UI", 9), anchor="w", padx=10, pady=4
        )
        bar.pack(fill="x", side="bottom")

    # ── Log Helpers ─────────────────────────────────────────
    def _poll_log_queue(self):
        """Cek queue log setiap 50ms dan tulis ke ScrolledText."""
        try:
            while True:
                text = self._log_queue.get_nowait()
                self._append_log(text)
        except queue.Empty:
            pass
        self.after(50, self._poll_log_queue)

    def _append_log(self, text: str):
        self._log.configure(state="normal")

        # Tentukan tag warna berdasarkan konten
        tag = None
        lower = text.lower()
        if "anomali" in lower or "✗" in text or "inkonsisten" in text.lower():
            tag = "anomali"
        elif "✓" in text or "konsisten ✓" in text.lower():
            tag = "ok"
        elif "tahap" in lower and ("─" in text or "=" in text):
            tag = "title"
        elif "warning" in lower or "timeout" in lower:
            tag = "warn"

        if tag:
            self._log.insert("end", text, tag)
        else:
            self._log.insert("end", text)

        self._log.configure(state="disabled")
        self._log.see("end")

    def _set_status(self, msg: str, color: str = FG_LIGHT):
        self._status_var.set(msg)

    def _set_buttons_state(self, state: str):
        for btn in self._buttons:
            btn.configure(state=state)

    # ── Parsing parameter input ──────────────────────────────
    def _get_params(self):
        try:
            req = int(self._var_req.get())
            run = int(self._var_run.get())
            if req < 1:
                req = 1
            if run < 1:
                run = 1
        except ValueError:
            req, run = 500, 3
        return req, run

    # ── Run Tahap 1 ─────────────────────────────────────────
    def _run_tahap1(self):
        if self._running:
            return
        req, run = self._get_params()
        self._running = True
        self._hasil_t1 = []
        self._set_buttons_state("disabled")
        self._set_status(f"▶  Menjalankan Tahap 1 ({run} run × {req} request)...")
        self._card_t1.reset()

        def worker():
            hasil_list = []
            for i in range(run):
                print(f"\n  [Run #{i+1}]")
                hasil = t1.jalankan_simulasi(req)
                hasil_list.append(hasil)
            self.after(0, lambda: self._on_done_t1(hasil_list))

        threading.Thread(target=worker, daemon=True).start()

    def _on_done_t1(self, hasil_list: list):
        self._hasil_t1 = hasil_list
        # Tampilkan hasil run terakhir di kartu
        last = hasil_list[-1]
        self._card_t1.update(last)
        konsisten = last.get("konsisten", False)
        status_txt = "✓  Tahap 1 selesai — Data Konsisten" if konsisten else "✗  Tahap 1 selesai — Race Condition Terdeteksi!"
        self._set_status(status_txt)
        self._running = False
        self._set_buttons_state("normal")

    # ── Run Tahap 2 ─────────────────────────────────────────
    def _run_tahap2(self):
        if self._running:
            return
        req, run = self._get_params()
        self._running = True
        self._hasil_t2 = []
        self._set_buttons_state("disabled")
        self._set_status(f"▶  Menjalankan Tahap 2 ({run} run × {req} request)...")
        self._card_t2.reset()

        def worker():
            hasil_list = []
            # Reset state modul
            t2.redis_lock = t2.RedisDistributedLockSimulator("tiket_konser_lock")
            for i in range(run):
                print(f"\n  [Run #{i+1}]")
                hasil = t2.jalankan_simulasi(req)
                hasil = dict(hasil)
                hasil["lock_acq"] = t2.redis_lock.stats["total_acquire"]
                hasil_list.append(hasil)
            self.after(0, lambda: self._on_done_t2(hasil_list))

        threading.Thread(target=worker, daemon=True).start()

    def _on_done_t2(self, hasil_list: list):
        self._hasil_t2 = hasil_list
        last = hasil_list[-1]
        self._card_t2.update(last)
        konsisten = last.get("konsisten", False)
        status_txt = "✓  Tahap 2 selesai — Data Valid (Mutex Bekerja!)" if konsisten else "✗  Tahap 2 selesai — Ada Masalah!"
        self._set_status(status_txt)
        self._running = False
        self._set_buttons_state("normal")

    # ── Run Semua ───────────────────────────────────────────
    def _run_all(self):
        if self._running:
            return
        req, run = self._get_params()
        self._running = True
        self._hasil_t1 = []
        self._hasil_t2 = []
        self._set_buttons_state("disabled")
        self._set_status(f"▶  Menjalankan semua tahap ({run} run × {req} request)...")
        self._card_t1.reset()
        self._card_t2.reset()
        self._clear_chart()
        self._clear_table()

        def worker():
            h_t1 = []
            print("\n" + "─"*60)
            print("  TAHAP 1: RACE CONDITION — Tanpa Locking")
            print("─"*60)
            for i in range(run):
                print(f"\n  [Run #{i+1}]")
                hasil = t1.jalankan_simulasi(req)
                h_t1.append(hasil)

            h_t2 = []
            t2.redis_lock = t2.RedisDistributedLockSimulator("tiket_konser_lock")
            print("\n" + "─"*60)
            print("  TAHAP 2 & 3: MUTEX SOLUTION — Dengan Redis Lock")
            print("─"*60)
            for i in range(run):
                print(f"\n  [Run #{i+1}]")
                hasil = t2.jalankan_simulasi(req)
                hasil = dict(hasil)
                hasil["lock_acq"] = t2.redis_lock.stats["total_acquire"]
                h_t2.append(hasil)

            self.after(0, lambda: self._on_done_all(h_t1, h_t2))

        threading.Thread(target=worker, daemon=True).start()

    def _on_done_all(self, h_t1: list, h_t2: list):
        self._hasil_t1 = h_t1
        self._hasil_t2 = h_t2
        self._card_t1.update(h_t1[-1])
        self._card_t2.update(h_t2[-1])
        self._update_table(h_t1, h_t2)
        self._update_chart(h_t1, h_t2)
        self._set_status("✓  Semua tahap selesai. Lihat tabel & grafik perbandingan di bawah.")
        self._running = False
        self._set_buttons_state("normal")

    # ── Tabel Perbandingan ───────────────────────────────────
    def _clear_table(self):
        for row in self._tree.get_children():
            self._tree.delete(row)

    def _update_table(self, h_t1: list, h_t2: list):
        self._clear_table()

        def avg(lst, key):
            vals = [r.get(key, 0) for r in lst]
            return sum(vals) / max(len(vals), 1)

        def fmt_time(v):
            return f"{v:.4f} s"

        konsisten_t1 = all(r.get("konsisten", False) for r in h_t1)
        konsisten_t2 = all(r.get("konsisten", False) for r in h_t2)

        rows = [
            ("Avg Waktu Eksekusi",
             fmt_time(avg(h_t1, "elapsed")),
             fmt_time(avg(h_t2, "elapsed"))),
            ("Sisa Tiket (akhir)",
             str(h_t1[-1].get("sisa_tiket", "—")),
             str(h_t2[-1].get("sisa_tiket", "—"))),
            ("Tiket Terjual",
             str(h_t1[-1].get("terjual", "—")),
             str(h_t2[-1].get("terjual", "—"))),
            ("Over-sold",
             str(avg(h_t1, "over_sold")),
             str(avg(h_t2, "over_sold"))),
            ("Anomali Tercatat",
             str(int(avg(h_t1, "anomali"))),
             "—"),
            ("Integritas Data",
             "✓ Konsisten" if konsisten_t1 else "✗ Race Condition",
             "✓ Konsisten" if konsisten_t2 else "✗ Bermasalah"),
        ]

        for row in rows:
            self._tree.insert("", "end", values=row)

    # ── Bar Chart ────────────────────────────────────────────
    def _clear_chart(self):
        self._ax.clear()
        self._ax.set_facecolor(BG_FRAME)
        self._ax.tick_params(colors=FG_LIGHT, labelsize=8)
        for spine in self._ax.spines.values():
            spine.set_edgecolor("#444466")
        self._ax.set_title("Waktu Eksekusi per Run", color=FG_LIGHT, fontsize=9)
        self._ax.set_ylabel("Detik", color=FG_LIGHT, fontsize=8)
        self._ax.text(0.5, 0.5, "Belum ada data",
                      transform=self._ax.transAxes,
                      ha="center", va="center",
                      color="#666688", fontsize=11)
        self._fig.tight_layout(pad=1.5)
        self._canvas.draw()

    def _update_chart(self, h_t1: list, h_t2: list):
        import numpy as np

        self._ax.clear()
        self._ax.set_facecolor(BG_FRAME)
        self._ax.tick_params(colors=FG_LIGHT, labelsize=8)
        for spine in self._ax.spines.values():
            spine.set_edgecolor("#444466")

        n    = max(len(h_t1), len(h_t2))
        x    = np.arange(n)
        w    = 0.35

        times_t1 = [r["elapsed"] for r in h_t1]
        times_t2 = [r["elapsed"] for r in h_t2]

        bars1 = self._ax.bar(x - w/2, times_t1, w,
                             label="Tanpa Lock (T1)",
                             color="#e94560", alpha=0.85, edgecolor="none")
        bars2 = self._ax.bar(x + w/2, times_t2, w,
                             label="Mutex (T2)",
                             color="#39ff14", alpha=0.75, edgecolor="none")

        # Label nilai di atas bar
        for bar in bars1:
            self._ax.text(bar.get_x() + bar.get_width()/2,
                          bar.get_height() + 0.002,
                          f"{bar.get_height():.3f}",
                          ha="center", va="bottom",
                          color="#e94560", fontsize=7)
        for bar in bars2:
            self._ax.text(bar.get_x() + bar.get_width()/2,
                          bar.get_height() + 0.002,
                          f"{bar.get_height():.3f}",
                          ha="center", va="bottom",
                          color="#39ff14", fontsize=7)

        self._ax.set_xticks(x)
        self._ax.set_xticklabels([f"Run {i+1}" for i in range(n)],
                                  color=FG_LIGHT, fontsize=8)
        self._ax.set_title("Waktu Eksekusi per Run", color=FG_LIGHT, fontsize=9)
        self._ax.set_ylabel("Detik", color=FG_LIGHT, fontsize=8)
        self._ax.legend(fontsize=8, facecolor=BG_FRAME,
                        labelcolor=FG_LIGHT, edgecolor="#444466")
        self._ax.set_ylim(bottom=0)
        self._fig.tight_layout(pad=1.5)
        self._canvas.draw()

    # ── Clear ────────────────────────────────────────────────
    def _clear(self):
        # Bersihkan log
        self._log.configure(state="normal")
        self._log.delete("1.0", "end")
        self._log.configure(state="disabled")

        # Reset kartu
        self._card_t1.reset()
        self._card_t2.reset()

        # Reset tabel & chart
        self._clear_table()
        self._clear_chart()

        # Reset state
        self._hasil_t1 = []
        self._hasil_t2 = []

        self._set_status("Siap. Atur konfigurasi lalu tekan tombol Run.")

    # ── Cleanup ──────────────────────────────────────────────
    def _on_close(self):
        sys.stdout = sys.__stdout__
        self.destroy()


# ──────────────────────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.mainloop()
