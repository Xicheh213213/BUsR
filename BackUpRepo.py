import os
import sys
import ctypes
import threading
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from config import load_config, save_config
from icon import apply_icon
from logic import load_directory, run_copy
from restore_ui import RestoreWindow

# Включаем per-monitor DPI awareness до создания окна
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BUsR.App")
    except Exception:
        pass


class App(tk.Tk):
    def __init__(self):
        super().__init__()

        self._sf = self.winfo_fpixels("1i") / 96.0

        self.title("BUsR")
        self.resizable(False, False)
        self.configure(bg="#1e1e2e")

        apply_icon(self)

        self._copying = False
        self._copied = 0
        self._errors = 0
        self._total = 0

        self._build_ui()
        self._load_saved_config()

    # ──────────────────────── SCALE HELPER ────────────────────

    def _s(self, n):
        return max(1, int(round(n * self._sf)))

    def _sf_font(self, size):
        return max(6, int(round(size * self._sf)))

    # ──────────────────────── UI BUILD ────────────────────────

    def _build_ui(self):
        PAD = self._s(20)
        W   = self._s(680)

        # ── Header ──────────────────────────────────────────
        header = tk.Frame(self, bg="#181825", pady=self._s(16))
        header.pack(fill="x")

        tk.Label(
            header,
            text="📋  BUsR",
            bg="#181825",
            fg="#cdd6f4",
            font=("Segoe UI", self._sf_font(14), "bold"),
            padx=PAD,
        ).pack(side="left")

        self._status_lbl = tk.Label(
            header,
            text="● Ожидание",
            bg="#181825",
            fg="#6c7086",
            font=("Segoe UI", self._sf_font(10)),
            padx=PAD,
        )
        self._status_lbl.pack(side="right")

        # ── Body ─────────────────────────────────────────────
        body = tk.Frame(self, bg="#1e1e2e", padx=PAD, pady=PAD)
        body.pack(fill="both", expand=True)

        # saved config banner
        self._cfg_frame = tk.Frame(body, bg="#313244", pady=self._s(10), padx=self._s(14))
        self._cfg_frame.pack(fill="x", pady=(0, self._s(14)))
        tk.Label(
            self._cfg_frame,
            text="💾  Найдена сохранённая конфигурация",
            bg="#313244",
            fg="#cba6f7",
            font=("Segoe UI", self._sf_font(10), "bold"),
        ).pack(side="left")
        self._cfg_src_lbl = tk.Label(
            self._cfg_frame, bg="#313244", fg="#a6adc8",
            font=("Consolas", self._sf_font(9))
        )
        btn_row = tk.Frame(self._cfg_frame, bg="#313244")
        btn_row.pack(side="right")
        self._btn_use_cfg = self._small_btn(btn_row, "✔ Ок", self._use_config, "#a6e3a1")
        self._btn_use_cfg.pack(side="left", padx=(0, self._s(4)))
        self._small_btn(btn_row, "✕", lambda: self._cfg_frame.pack_forget(), "#f38ba8").pack(side="left")
        self._cfg_frame.pack_forget()

        # source
        self._make_path_row(body, "📂  Исходная папка", "source", self._browse_source)

        # item selection panel
        sel_header = tk.Frame(body, bg="#1e1e2e")
        sel_header.pack(fill="x", pady=(0, self._s(4)))
        tk.Label(
            sel_header, text="СОДЕРЖИМОЕ ПАПКИ", bg="#1e1e2e", fg="#6c7086",
            font=("Segoe UI", self._sf_font(8), "bold")
        ).pack(side="left")
        self._sel_all_btn = self._small_btn(sel_header, "Выбрать все", self._select_all, "#a6e3a1")
        self._sel_all_btn.pack(side="right", padx=(self._s(4), 0))
        self._desel_all_btn = self._small_btn(sel_header, "Снять все", self._deselect_all, "#f38ba8")
        self._desel_all_btn.pack(side="right")

        list_frame = tk.Frame(body, bg="#11111b", bd=0)
        list_frame.pack(fill="x", pady=(0, self._s(12)))

        self._items_canvas = tk.Canvas(
            list_frame, bg="#11111b", highlightthickness=0, height=self._s(140)
        )
        items_sb = tk.Scrollbar(
            list_frame, orient="vertical", command=self._items_canvas.yview,
            bg="#181825", troughcolor="#11111b"
        )
        self._items_canvas.configure(yscrollcommand=items_sb.set)
        items_sb.pack(side="right", fill="y")
        self._items_canvas.pack(side="left", fill="both", expand=True)

        self._items_inner = tk.Frame(self._items_canvas, bg="#11111b")
        self._items_canvas_win = self._items_canvas.create_window(
            (0, 0), window=self._items_inner, anchor="nw"
        )
        self._items_inner.bind(
            "<Configure>",
            lambda _: self._items_canvas.configure(scrollregion=self._items_canvas.bbox("all"))
        )
        self._items_canvas.bind(
            "<Configure>",
            lambda e: self._items_canvas.itemconfig(self._items_canvas_win, width=e.width)
        )
        self._items_canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        self._item_vars = {}
        tk.Label(
            self._items_inner, text="Выберите исходную папку…",
            bg="#11111b", fg="#6c7086",
            font=("Consolas", self._sf_font(9)),
            pady=self._s(8), padx=self._s(10)
        ).pack(anchor="w")

        # dest
        self._make_path_row(body, "📁  Папка назначения", "dest", self._browse_dest)

        # options row
        opt = tk.Frame(body, bg="#1e1e2e")
        opt.pack(fill="x", pady=(self._s(4), self._s(14)))

        self._save_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            opt,
            text="Сохранить пути в copy_config.json",
            variable=self._save_var,
            bg="#1e1e2e",
            fg="#a6adc8",
            selectcolor="#313244",
            activebackground="#1e1e2e",
            activeforeground="#cdd6f4",
            font=("Segoe UI", self._sf_font(9)),
            cursor="hand2",
        ).pack(side="left")

        # progress bar
        style = ttk.Style(self)
        style.theme_use("default")
        style.configure(
            "App.Horizontal.TProgressbar",
            troughcolor="#313244",
            background="#cba6f7",
            borderwidth=0,
            thickness=self._s(6),
        )
        self._progress = ttk.Progressbar(
            body, style="App.Horizontal.TProgressbar", mode="determinate"
        )
        self._progress.pack(fill="x", pady=(0, self._s(14)))

        # action buttons
        btn_bar = tk.Frame(body, bg="#1e1e2e")
        btn_bar.pack(fill="x", pady=(0, self._s(14)))

        self._run_btn = tk.Button(
            btn_bar,
            text="▶  Скопировать",
            command=self._start_copy,
            bg="#cba6f7",
            fg="#1e1e2e",
            font=("Segoe UI", self._sf_font(10), "bold"),
            relief="flat",
            padx=self._s(20),
            pady=self._s(8),
            cursor="hand2",
            activebackground="#b4a0e5",
            activeforeground="#1e1e2e",
        )
        self._run_btn.pack(side="left")

        self._small_btn(btn_bar, "🔄  Восстановить", self._open_restore, "#89dceb").pack(
            side="left", padx=(self._s(8), 0)
        )
        self._small_btn(btn_bar, "🗑  Очистить лог", self._clear_log, "#6c7086").pack(
            side="left", padx=self._s(8)
        )

        # log
        tk.Label(
            body, text="ЛОГ", bg="#1e1e2e", fg="#6c7086",
            font=("Segoe UI", self._sf_font(8), "bold")
        ).pack(anchor="w", pady=(0, self._s(4)))

        log_frame = tk.Frame(body, bg="#11111b", bd=0)
        log_frame.pack(fill="both", expand=True)

        self._log = tk.Text(
            log_frame,
            bg="#11111b",
            fg="#cdd6f4",
            insertbackground="#cdd6f4",
            relief="flat",
            font=("Consolas", self._sf_font(10)),
            highlightthickness=0,
            wrap="word",
            state="disabled",
            height=12,
            width=W // self._s(8),
            padx=self._s(10),
            pady=self._s(8),
            cursor="arrow",
            selectbackground="#313244",
        )
        sb = tk.Scrollbar(log_frame, command=self._log.yview, bg="#181825", troughcolor="#11111b")
        self._log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._log.pack(side="left", fill="both", expand=True)

        self._log.tag_configure("ok",   foreground="#a6e3a1")
        self._log.tag_configure("err",  foreground="#f38ba8")
        self._log.tag_configure("info", foreground="#89dceb")
        self._log.tag_configure("warn", foreground="#fab387")
        self._log.tag_configure("dim",  foreground="#6c7086")

        # stats bar
        stats_frame = tk.Frame(self, bg="#181825", pady=self._s(10))
        stats_frame.pack(fill="x")
        self._stat_copied = self._stat_cell(stats_frame, "0", "Скопировано")
        self._stat_errors = self._stat_cell(stats_frame, "0", "Ошибок")
        self._stat_time   = self._stat_cell(stats_frame, "—", "Время")

        self.geometry(f"{W}x{self._s(760)}")

    def _make_path_row(self, parent, label_text, attr, browse_cmd):
        tk.Label(
            parent, text=label_text, bg="#1e1e2e", fg="#a6adc8",
            font=("Segoe UI", self._sf_font(9))
        ).pack(anchor="w", pady=(0, self._s(4)))

        row = tk.Frame(parent, bg="#1e1e2e")
        row.pack(fill="x", pady=(0, self._s(12)))

        var = tk.StringVar()
        setattr(self, f"_{attr}_var", var)

        tk.Entry(
            row,
            textvariable=var,
            bg="#313244",
            fg="#cdd6f4",
            insertbackground="#cdd6f4",
            relief="flat",
            font=("Consolas", self._sf_font(10)),
            highlightthickness=1,
            highlightbackground="#45475a",
            highlightcolor="#cba6f7",
        ).pack(side="left", fill="x", expand=True, ipady=self._s(7))

        self._small_btn(row, "📂 Обзор", browse_cmd, "#89b4fa").pack(
            side="left", padx=(self._s(6), 0)
        )

    def _small_btn(self, parent, text, cmd, color):
        return tk.Button(
            parent,
            text=text,
            command=cmd,
            bg="#313244",
            fg=color,
            font=("Segoe UI", self._sf_font(9)),
            relief="flat",
            padx=self._s(10),
            pady=self._s(5),
            cursor="hand2",
            activebackground="#45475a",
            activeforeground=color,
        )

    def _stat_cell(self, parent, val, lbl):
        cell = tk.Frame(parent, bg="#181825", padx=self._s(30))
        cell.pack(side="left", expand=True)
        v_lbl = tk.Label(
            cell, text=val, bg="#181825", fg="#cdd6f4",
            font=("Segoe UI", self._sf_font(16), "bold")
        )
        v_lbl.pack()
        tk.Label(
            cell, text=lbl, bg="#181825", fg="#6c7086",
            font=("Segoe UI", self._sf_font(8))
        ).pack()
        return v_lbl

    # ──────────────────────── LOGIC ───────────────────────────

    def _load_saved_config(self):
        cfg = load_config()
        if not cfg:
            return
        src = cfg.get("source_directory", "")
        dst = cfg.get("destination_base_directory", "")
        if not src or not dst:
            return
        self._saved_cfg = cfg
        self._source_var.set(src)
        self._dest_var.set(dst)
        self._load_items(src)
        self._cfg_src_lbl.configure(
            text=f"  {src}  →  {dst}  ({cfg.get('last_updated','')})"
        )
        self._cfg_src_lbl.pack(side="left")
        self._cfg_frame.pack(fill="x", pady=(0, self._s(14)))

    def _use_config(self):
        self._cfg_frame.pack_forget()

    def _open_restore(self):
        RestoreWindow(self, self._sf)

    def _browse_source(self):
        d = filedialog.askdirectory(title="Выберите исходную папку")
        if d:
            self._source_var.set(d)
            self._load_items(d)

    def _load_items(self, src):
        for w in self._items_inner.winfo_children():
            w.destroy()
        self._item_vars.clear()

        if not src or not os.path.isdir(src):
            tk.Label(
                self._items_inner, text="Выберите исходную папку…",
                bg="#11111b", fg="#6c7086",
                font=("Consolas", self._sf_font(9)),
                pady=self._s(8), padx=self._s(10)
            ).pack(anchor="w")
            return

        try:
            entries = load_directory(src)
        except PermissionError:
            tk.Label(
                self._items_inner, text="Нет доступа к папке",
                bg="#11111b", fg="#f38ba8",
                font=("Consolas", self._sf_font(9)),
                pady=self._s(8), padx=self._s(10)
            ).pack(anchor="w")
            return

        if not entries:
            tk.Label(
                self._items_inner, text="Папка пуста",
                bg="#11111b", fg="#6c7086",
                font=("Consolas", self._sf_font(9)),
                pady=self._s(8), padx=self._s(10)
            ).pack(anchor="w")
            return

        for name in entries:
            var = tk.BooleanVar(value=True)
            self._item_vars[name] = var
            ico = "📁" if os.path.isdir(os.path.join(src, name)) else "📄"
            tk.Checkbutton(
                self._items_inner,
                text=f" {ico}  {name}",
                variable=var,
                bg="#11111b",
                fg="#cdd6f4",
                selectcolor="#313244",
                activebackground="#11111b",
                activeforeground="#cdd6f4",
                font=("Consolas", self._sf_font(9)),
                cursor="hand2",
                anchor="w",
            ).pack(fill="x", padx=self._s(6), pady=self._s(1))

    def _select_all(self):
        for var in self._item_vars.values():
            var.set(True)

    def _deselect_all(self):
        for var in self._item_vars.values():
            var.set(False)

    def _on_mousewheel(self, event):
        self._items_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _browse_dest(self):
        d = filedialog.askdirectory(title="Выберите папку назначения")
        if d:
            self._dest_var.set(d)

    def _start_copy(self):
        if self._copying:
            return
        src = self._source_var.get().strip()
        dst = self._dest_var.get().strip()
        if not src or not dst:
            messagebox.showwarning("Внимание", "Укажите оба пути перед копированием.")
            return
        if not os.path.isdir(src):
            messagebox.showerror("Ошибка", f"Исходная папка не найдена:\n{src}")
            return

        if not os.path.exists(dst):
            if messagebox.askyesno("Создать папку?", f"Папка не существует:\n{dst}\n\nСоздать?"):
                os.makedirs(dst, exist_ok=True)
            else:
                return

        selected = [name for name, var in self._item_vars.items() if var.get()]
        if self._item_vars and not selected:
            messagebox.showwarning("Внимание", "Не выбрано ни одного элемента для копирования.")
            return

        threading.Thread(target=self._run_copy, args=(src, dst, selected), daemon=True).start()

    def _run_copy(self, src, dst, selected):
        self._copying = True
        self.after(0, self._set_status, "run")
        self._clear_log()

        def on_item(text, tag=""):
            self._log_line(text, tag)

        def on_progress(value, total):
            self.after(0, self._progress.configure, {"maximum": max(total, 1), "value": value})

        def on_done(copied, errors, elapsed):
            if self._save_var.get():
                try:
                    save_config(src, dst)
                    self._log_line("💾 Конфигурация сохранена в copy_config.json", "info")
                except Exception as e:
                    self._log_line(f"⚠️  Не удалось сохранить конфигурацию: {e}", "warn")
            self.after(0, self._stat_copied.configure, {"text": str(copied)})
            self.after(0, self._stat_errors.configure, {"text": str(errors)})
            self.after(0, self._stat_time.configure,   {"text": f"{elapsed:.1f}s"})
            self.after(0, self._set_status, "done" if errors == 0 else "err")
            self._copying = False

        run_copy(src, dst, selected, on_item, on_progress, on_done)

    def _set_status(self, state):
        mapping = {
            "idle": ("● Ожидание",     "#6c7086"),
            "run":  ("◌ Выполняется…", "#89dceb"),
            "done": ("✔ Готово",       "#a6e3a1"),
            "err":  ("✖ Ошибки",       "#f38ba8"),
        }
        text, color = mapping.get(state, mapping["idle"])
        self._status_lbl.configure(text=text, fg=color)

    def _log_line(self, text, tag=""):
        def _do():
            self._log.configure(state="normal")
            ts = datetime.now().strftime("%H:%M:%S")
            self._log.insert("end", f"[{ts}]  {text}\n", tag or "")
            self._log.see("end")
            self._log.configure(state="disabled")
        self.after(0, _do)

    def _clear_log(self):
        def _do():
            self._log.configure(state="normal")
            self._log.delete("1.0", "end")
            self._log.configure(state="disabled")
            self._progress.configure(value=0)
            self._set_status("idle")
        self.after(0, _do)


if __name__ == "__main__":
    app = App()
    app.mainloop()
