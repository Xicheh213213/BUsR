import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog
from datetime import datetime

from config import load_config
from logic import get_missing_items, run_restore


class RestoreWindow(tk.Toplevel):
    def __init__(self, master, sf):
        super().__init__(master)
        self._sf = sf
        self.title("BUsR — Восстановление")
        self.resizable(False, False)
        self.configure(bg="#1e1e2e")
        self.grab_set()

        self._backup_var = tk.StringVar()
        self._target_var = tk.StringVar()
        self._item_vars = {}
        self._restoring = False

        cfg = load_config()
        if cfg:
            self._target_var.set(cfg.get("source_directory", ""))

        self._build_ui()

    # ──────────────── SCALE HELPERS ──────────────────────────

    def _s(self, n):
        return max(1, int(round(n * self._sf)))

    def _sf_font(self, size):
        return max(6, int(round(size * self._sf)))

    def _small_btn(self, parent, text, cmd, color):
        return tk.Button(
            parent, text=text, command=cmd,
            bg="#313244", fg=color,
            font=("Segoe UI", self._sf_font(9)),
            relief="flat", padx=self._s(10), pady=self._s(5),
            cursor="hand2", activebackground="#45475a", activeforeground=color,
        )

    # ──────────────── UI BUILD ────────────────────────────────

    def _build_ui(self):
        PAD = self._s(20)
        W = self._s(600)

        header = tk.Frame(self, bg="#181825", pady=self._s(14))
        header.pack(fill="x")
        tk.Label(
            header, text="🔄  Восстановление",
            bg="#181825", fg="#cdd6f4",
            font=("Segoe UI", self._sf_font(13), "bold"), padx=PAD,
        ).pack(side="left")

        body = tk.Frame(self, bg="#1e1e2e", padx=PAD, pady=PAD)
        body.pack(fill="both", expand=True)

        self._path_row(body, "📂  Папка backup", self._backup_var, self._browse_backup)
        self._path_row(body, "📁  Восстановить в", self._target_var, self._browse_target)

        items_hdr = tk.Frame(body, bg="#1e1e2e")
        items_hdr.pack(fill="x", pady=(0, self._s(4)))
        tk.Label(
            items_hdr, text="ОТСУТСТВУЮЩИЕ ФАЙЛЫ",
            bg="#1e1e2e", fg="#6c7086",
            font=("Segoe UI", self._sf_font(8), "bold"),
        ).pack(side="left")

        list_frame = tk.Frame(body, bg="#11111b")
        list_frame.pack(fill="x", pady=(0, self._s(12)))

        self._canvas = tk.Canvas(list_frame, bg="#11111b", highlightthickness=0, height=self._s(130))
        items_sb = tk.Scrollbar(list_frame, orient="vertical", command=self._canvas.yview,
                                bg="#181825", troughcolor="#11111b")
        self._canvas.configure(yscrollcommand=items_sb.set)
        items_sb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)

        self._inner = tk.Frame(self._canvas, bg="#11111b")
        self._canvas_win = self._canvas.create_window((0, 0), window=self._inner, anchor="nw")
        self._inner.bind("<Configure>",
            lambda _: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>",
            lambda e: self._canvas.itemconfig(self._canvas_win, width=e.width))
        self._canvas.bind_all("<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        self._show_placeholder("Выберите папку backup…", "#6c7086")

        btn_bar = tk.Frame(body, bg="#1e1e2e")
        btn_bar.pack(fill="x", pady=(0, self._s(12)))

        self._restore_btn = tk.Button(
            btn_bar, text="🔄  Восстановить", command=self._start_restore,
            bg="#cba6f7", fg="#1e1e2e",
            font=("Segoe UI", self._sf_font(10), "bold"),
            relief="flat", padx=self._s(20), pady=self._s(8),
            cursor="hand2", activebackground="#b4a0e5", activeforeground="#1e1e2e",
        )
        self._restore_btn.pack(side="left")

        style = ttk.Style(self)
        style.configure(
            "Restore.Horizontal.TProgressbar",
            troughcolor="#313244", background="#89dceb",
            borderwidth=0, thickness=self._s(5),
        )
        self._progress = ttk.Progressbar(body, style="Restore.Horizontal.TProgressbar", mode="determinate")
        self._progress.pack(fill="x", pady=(0, self._s(12)))

        tk.Label(body, text="ЛОГ", bg="#1e1e2e", fg="#6c7086",
                 font=("Segoe UI", self._sf_font(8), "bold")
        ).pack(anchor="w", pady=(0, self._s(4)))

        log_frame = tk.Frame(body, bg="#11111b")
        log_frame.pack(fill="both", expand=True)

        self._log = tk.Text(
            log_frame, bg="#11111b", fg="#cdd6f4", insertbackground="#cdd6f4",
            relief="flat", font=("Consolas", self._sf_font(10)),
            highlightthickness=0, wrap="word", state="disabled",
            height=8, padx=self._s(10), pady=self._s(8),
            cursor="arrow", selectbackground="#313244",
        )
        log_sb = tk.Scrollbar(log_frame, command=self._log.yview, bg="#181825", troughcolor="#11111b")
        self._log.configure(yscrollcommand=log_sb.set)
        log_sb.pack(side="right", fill="y")
        self._log.pack(side="left", fill="both", expand=True)

        for tag, color in [("ok", "#a6e3a1"), ("err", "#f38ba8"),
                            ("info", "#89dceb"), ("dim", "#6c7086")]:
            self._log.tag_configure(tag, foreground=color)

        self.geometry(f"{W}x{self._s(600)}")

    def _path_row(self, parent, label_text, var, browse_cmd):
        tk.Label(parent, text=label_text, bg="#1e1e2e", fg="#a6adc8",
                 font=("Segoe UI", self._sf_font(9))
        ).pack(anchor="w", pady=(0, self._s(4)))
        row = tk.Frame(parent, bg="#1e1e2e")
        row.pack(fill="x", pady=(0, self._s(12)))
        tk.Entry(
            row, textvariable=var,
            bg="#313244", fg="#cdd6f4", insertbackground="#cdd6f4",
            relief="flat", font=("Consolas", self._sf_font(10)),
            highlightthickness=1, highlightbackground="#45475a", highlightcolor="#cba6f7",
        ).pack(side="left", fill="x", expand=True, ipady=self._s(7))
        self._small_btn(row, "📂 Обзор", browse_cmd, "#89b4fa").pack(
            side="left", padx=(self._s(6), 0)
        )

    def _show_placeholder(self, text, color):
        for w in self._inner.winfo_children():
            w.destroy()
        tk.Label(
            self._inner, text=text, bg="#11111b", fg=color,
            font=("Consolas", self._sf_font(9)), pady=self._s(8), padx=self._s(10),
        ).pack(anchor="w")

    # ──────────────── LOGIC ───────────────────────────────────

    def _browse_backup(self):
        d = filedialog.askdirectory(title="Выберите папку backup", parent=self)
        if d:
            self._backup_var.set(d)
            self._refresh_items()

    def _browse_target(self):
        d = filedialog.askdirectory(title="Выберите папку назначения", parent=self)
        if d:
            self._target_var.set(d)
            if self._backup_var.get():
                self._refresh_items()

    def _refresh_items(self):
        backup = self._backup_var.get().strip()
        target = self._target_var.get().strip()

        for w in self._inner.winfo_children():
            w.destroy()
        self._item_vars.clear()

        if not os.path.isdir(backup):
            self._show_placeholder("Папка backup не найдена", "#f38ba8")
            return
        if not target or not os.path.isdir(target):
            self._show_placeholder("Укажите папку назначения", "#fab387")
            return

        try:
            missing = get_missing_items(backup, target)
        except PermissionError:
            self._show_placeholder("Нет доступа к папке", "#f38ba8")
            return

        if not missing:
            self._show_placeholder("Все файлы уже существуют в папке назначения ✓", "#a6e3a1")
            return

        for name in missing:
            var = tk.BooleanVar(value=True)
            self._item_vars[name] = var
            ico = "📁" if os.path.isdir(os.path.join(backup, name)) else "📄"
            tk.Checkbutton(
                self._inner,
                text=f" {ico}  {name}",
                variable=var,
                bg="#11111b", fg="#cdd6f4",
                selectcolor="#313244",
                activebackground="#11111b", activeforeground="#cdd6f4",
                font=("Consolas", self._sf_font(9)),
                cursor="hand2", anchor="w",
            ).pack(fill="x", padx=self._s(6), pady=self._s(1))

    def _start_restore(self):
        if self._restoring:
            return
        backup = self._backup_var.get().strip()
        target = self._target_var.get().strip()
        selected = [name for name, var in self._item_vars.items() if var.get()]

        if not backup or not target or not selected:
            return

        self._restoring = True
        self._restore_btn.configure(state="disabled")

        def on_item(text, tag=""):
            self._log_line(text, tag)

        def on_progress(value, total):
            self.after(0, self._progress.configure, {"maximum": max(total, 1), "value": value})

        def on_done(copied, errors, elapsed):
            self._restoring = False
            self.after(0, self._restore_btn.configure, {"state": "normal"})
            self.after(0, self._refresh_items)

        threading.Thread(
            target=run_restore,
            args=(backup, target, selected, on_item, on_progress, on_done),
            daemon=True,
        ).start()

    def _log_line(self, text, tag=""):
        def _do():
            self._log.configure(state="normal")
            ts = datetime.now().strftime("%H:%M:%S")
            self._log.insert("end", f"[{ts}]  {text}\n", tag or "")
            self._log.see("end")
            self._log.configure(state="disabled")
        self.after(0, _do)
