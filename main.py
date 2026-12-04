#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Converter JSON → TXT — редакция var11 «Portable GUI», релиз v1.1.1.

Что нового по сравнению с var8:
  * расширенный режим по галочке «Включать ссылки, размышления и частичные чтения»:
    в вывод добавляются READ_LINK (ссылка с заголовком), THINK (размышления)
    и PARTIAL_FILE_READ (файл прочитан частично); по умолчанию выключен —
    поведение как в var8;
  * CLI-флаг --include-extra и галочка в веб-версии;
  * всё остальное — как раньше: тёмный интерфейс, предпросмотр, журнал, портативность.

Запуск:
    * двойной клик по «Запуск.bat»  (рекомендуется)
    * или:  py -3 main.py
"""

import os
import sys
from datetime import datetime

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import converter_core as core  # noqa: E402

APP_TITLE = "Converter JSON → TXT"
APP_VERSION = "v1.1.1 · var11"
SETTINGS_PATH = os.path.join(APP_DIR, "settings.json")

# ── Палитра (тёмная, «инженерная») ───────────────────────────────────────────
C = {
    "bg": "#0b0c0e",
    "panel": "#101114",
    "card": "#141518",
    "elev": "#191a1d",
    "border": "#23252a",
    "text": "#f7f8f8",
    "text2": "#d0d6e0",
    "muted": "#8a8f98",
    "subtle": "#62666d",
    "accent": "#5e6ad2",
    "accent_hover": "#7170ff",
    "accent_soft": "#232538",
    "accent_text": "#ffffff",
    "success": "#2f9e44",
    "danger": "#e5484d",
    "warn": "#d4940e",
}
FONT = "Segoe UI"
MONO = "Consolas"

PREVIEW_LIMIT = 200000  # символов для предпросмотра


def fmt_size(n):
    if n < 1024:
        return "%d Б" % n
    if n < 1024 * 1024:
        return "%.1f КБ" % (n / 1024.0)
    return "%.1f МБ" % (n / (1024.0 * 1024.0))


class ConverterApp(tk.Tk):
    # ──────────────────────────────────────────────────────────────────────
    # Инициализация
    # ──────────────────────────────────────────────────────────────────────

    def __init__(self, smoke=False):
        tk.Tk.__init__(self)
        self.withdraw()  # показываем окно, когда всё собрано (без «мигания»)
        self.title("%s — %s" % (APP_TITLE, APP_VERSION))
        self.configure(bg=C["bg"])
        self.geometry("1060x700")
        self.minsize(960, 620)

        self._smoke = smoke
        self._result = None
        self._source_path = None
        self._output_path = None
        self._busy = False

        self._settings = self._load_settings()
        self._build_style()
        self._build_ui()
        self._apply_settings()

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Control-o>", lambda e: self.choose_file())
        self.bind("<Control-s>", lambda e: self.save_result())

        offscreen = os.environ.get("CONV5_OFFSCREEN")
        if offscreen:
            self.geometry("1060x700+-4000+-4000")
        if not smoke:
            self.deiconify()
        if smoke:
            self.after(700, self.destroy)

    # ──────────────────────────────────────────────────────────────────────
    # Настройки (портативные — рядом со скриптом)
    # ──────────────────────────────────────────────────────────────────────

    def _load_settings(self):
        defaults = {
            "authors": 1, "header": 1, "numbered": 0, "near": 1, "fmt": "txt",
            "lab_req": core.DEFAULT_REQUEST_LABEL,
            "lab_resp": core.DEFAULT_RESPONSE_LABEL,
            "last_dir": "",
        }
        try:
            import json
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                defaults.update({k: v for k, v in data.items() if k in defaults})
        except Exception:
            pass
        return defaults

    def _save_settings(self):
        try:
            import json
            data = dict(self._settings)
            data.update({
                "authors": int(self.var_authors.get()),
                "header": int(self.var_header.get()),
                "numbered": int(self.var_numbered.get()),
                "near": int(self.var_near.get()),
                "fmt": self.out_format,
                "lab_req": self.entry_req.get() or core.DEFAULT_REQUEST_LABEL,
                "lab_resp": self.entry_resp.get() or core.DEFAULT_RESPONSE_LABEL,
            })
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass  # портативность важнее: если не удалось — молча продолжаем

    def _apply_settings(self):
        s = self._settings
        self.var_authors.set(s["authors"])
        self.var_header.set(s["header"])
        self.var_numbered.set(s["numbered"])
        self.var_near.set(s["near"])
        self.entry_req.delete(0, "end"); self.entry_req.insert(0, s["lab_req"])
        self.entry_resp.delete(0, "end"); self.entry_resp.insert(0, s["lab_resp"])
        fmt = s.get("fmt", "txt")
        self.out_format = fmt if fmt in core.OUTPUT_FORMATS else "txt"
        self._render_formats()

    def set_format(self, fmt):
        if fmt not in core.OUTPUT_FORMATS:
            return
        self.out_format = fmt
        self._render_formats()
        self._refresh_preview_safe()

    def _render_formats(self):
        for fmt, btn in self.fmt_buttons.items():
            selected = (fmt == self.out_format)
            btn.config(bg=C["accent"] if selected else C["elev"],
                       fg=C["accent_text"] if selected else C["text2"],
                       activebackground=C["accent_hover"] if selected else C["panel"])
        try:
            self.chk_near.config(text="Сохранять рядом с исходным (…_clean.%s)" % self.out_format)
        except Exception:
            pass

    # ──────────────────────────────────────────────────────────────────────
    # Стили
    # ──────────────────────────────────────────────────────────────────────

    def _build_style(self):
        st = ttk.Style(self)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass

        st.configure(".", background=C["bg"], foreground=C["text"], font=(FONT, 10))

        # Вкладки
        st.configure("TNotebook", background=C["bg"], borderwidth=0, tabmargins=(0, 6, 0, 0))
        st.configure("TNotebook.Tab", background=C["panel"], foreground=C["muted"],
                     padding=(16, 8), borderwidth=0, font=(FONT, 10))
        st.map("TNotebook.Tab",
               background=[("selected", C["card"]), ("active", C["elev"])],
               foreground=[("selected", C["text"]), ("active", C["text2"])])

        # Чекбоксы: тёмный индикатор, в выбранном состоянии — accent с белой галочкой
        st.configure("TCheckbutton", background=C["card"], foreground=C["text2"],
                     focuscolor=C["card"], font=(FONT, 10))
        st.configure("TCheckbutton", indicatorbackground=C["panel"],
                     indicatorforeground=C["panel"],
                     upperbordercolor=C["border"], lowerbordercolor=C["border"])
        st.map("TCheckbutton",
               background=[("active", C["card"])],
               foreground=[("disabled", C["subtle"])],
               indicatorbackground=[("selected", C["accent"]), ("!selected", C["panel"]),
                                    ("disabled", C["panel"])],
               indicatorforeground=[("selected", C["accent_text"]), ("!selected", C["panel"]),
                                    ("disabled", C["subtle"])],
               upperbordercolor=[("selected", C["accent"]), ("!selected", C["border"])],
               lowerbordercolor=[("selected", C["accent"]), ("!selected", C["border"])])

        # Прогресс
        st.configure("Accent.Horizontal.TProgressbar",
                     troughcolor=C["panel"], background=C["accent"],
                     bordercolor=C["panel"], lightcolor=C["accent"],
                     darkcolor=C["accent"], thickness=6)

        # Скроллбары
        st.configure("Vertical.TScrollbar", background=C["elev"], troughcolor=C["bg"],
                     bordercolor=C["bg"], arrowcolor=C["muted"], gripcount=0)
        st.map("Vertical.TScrollbar",
               background=[("active", C["border"])])

    # ──────────────────────────────────────────────────────────────────────
    # Построение интерфейса
    # ──────────────────────────────────────────────────────────────────────

    def _card(self, parent, title):
        outer = tk.Frame(parent, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        tk.Label(outer, text=title, bg=C["card"], fg=C["muted"],
                 font=(FONT, 8, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        body = tk.Frame(outer, bg=C["card"])
        body.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        return outer, body

    def _accent_button(self, parent, text, command, width=None):
        btn = tk.Button(parent, text=text, command=command, bg=C["accent"], fg=C["accent_text"],
                        activebackground=C["accent_hover"], activeforeground=C["accent_text"],
                        relief="flat", bd=0, cursor="hand2", font=(FONT, 10, "bold"),
                        padx=14, pady=9, anchor="center")
        btn.bind("<Enter>", lambda e: btn.config(bg=C["accent_hover"]))
        btn.bind("<Leave>", lambda e: btn.config(bg=C["accent"]))
        if width:
            btn.config(width=width)
        return btn

    def _ghost_button(self, parent, text, command, width=None):
        btn = tk.Button(parent, text=text, command=command, bg=C["elev"], fg=C["text2"],
                        activebackground=C["panel"], activeforeground=C["text"],
                        relief="flat", bd=0, cursor="hand2", font=(FONT, 10),
                        padx=12, pady=7, anchor="center",
                        highlightbackground=C["border"], highlightthickness=1)
        btn.bind("<Enter>", lambda e: btn.config(bg=C["panel"]))
        btn.bind("<Leave>", lambda e: btn.config(bg=C["elev"]))
        if width:
            btn.config(width=width)
        return btn

    def _build_ui(self):
        # ── Шапка ──
        header = tk.Frame(self, bg=C["bg"])
        header.pack(fill="x", padx=20, pady=(16, 0))

        left = tk.Frame(header, bg=C["bg"])
        left.pack(side="left")

        logo_brand = tk.Frame(left, bg=C["bg"])
        logo_brand.pack(side="left", padx=(0, 12))
        _logo_path = os.path.join(APP_DIR, "logo.png")
        _logo_img = None
        try:
            _logo_img = tk.PhotoImage(file=_logo_path)
        except Exception:
            _logo_img = None
        if _logo_img is not None:
            _logo_photo = _logo_img.subsample(max(1, _logo_img.width() // 80),
                                              max(1, _logo_img.height() // 80))
            _logo_label = tk.Label(logo_brand, image=_logo_photo, bg=C["bg"])
            _logo_label.image = _logo_photo
            _logo_label.pack(side="left")
        else:
            _logo_canvas = tk.Canvas(logo_brand, width=44, height=44, bg=C["bg"],
                                     highlightthickness=0)
            _logo_canvas.create_oval(2, 2, 42, 42, outline=C["accent"], width=2)
            _logo_canvas.create_text(22, 22, text="AZ", fill=C["accent_text"],
                                     font=(FONT, 14, "bold"))
            _logo_canvas.pack(side="left")

        head_txt = tk.Frame(left, bg=C["bg"])
        head_txt.pack(side="left")
        tk.Label(head_txt, text="Archeon Zero", bg=C["bg"], fg=C["text"],
                 font=(FONT, 19, "bold")).pack(anchor="w")
        tk.Label(head_txt, text="Converter JSON → TXT — конвертер переписки",
                 bg=C["bg"], fg=C["muted"], font=(FONT, 10)).pack(anchor="w", pady=(4, 0))

        right = tk.Frame(header, bg=C["bg"])
        right.pack(side="right")
        about = tk.Label(right, text="?", bg=C["elev"], fg=C["muted"], font=(FONT, 10, "bold"),
                         padx=10, pady=2, cursor="hand2",
                         highlightbackground=C["border"], highlightthickness=1)
        about.pack(side="right", padx=(8, 0))
        about.bind("<Button-1>", lambda e: self.show_about())
        about.bind("<Enter>", lambda e: about.config(bg=C["border"]))
        about.bind("<Leave>", lambda e: about.config(bg=C["elev"]))
        tk.Label(right, text=APP_VERSION, bg=C["accent_soft"], fg="#c0c8ff",
                 font=(MONO, 9), padx=10, pady=3).pack(side="right")

        tk.Frame(self, bg=C["border"], height=1).pack(fill="x", padx=20, pady=(12, 0))

        # ── Тело: две колонки ──
        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=20, pady=14)
        body.grid_columnconfigure(0, minsize=370, weight=0)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left_col = tk.Frame(body, bg=C["bg"])
        left_col.grid(row=0, column=0, sticky="nsw", padx=(0, 14))
        right_col = tk.Frame(body, bg=C["bg"])
        right_col.grid(row=0, column=1, sticky="nsew")

        self._build_left(left_col)
        self._build_right(right_col)

        # ── Статус-бар ──
        status_bar = tk.Frame(self, bg=C["bg"])
        status_bar.pack(fill="x", padx=20, pady=(0, 12))
        self.status_label = tk.Label(status_bar, text="Выберите JSON-файл, чтобы начать.",
                                     bg=C["bg"], fg=C["muted"], font=(FONT, 9), anchor="w")
        self.status_label.pack(side="left")
        self.progress = ttk.Progressbar(status_bar, style="Accent.Horizontal.TProgressbar",
                                        length=160, mode="determinate", maximum=100)
        self.progress.pack(side="right")

    def _build_left(self, col):
        # ── Карточка 1: файл ──
        card, body = self._card(col, "1 · ИСХОДНЫЙ ФАЙЛ")
        card.pack(fill="x", pady=(0, 10))

        self.dropzone = tk.Label(
            body, text="Нажмите, чтобы выбрать JSON-файл\nс выгрузкой переписки",
            bg=C["panel"], fg=C["muted"], font=(FONT, 10), justify="center",
            cursor="hand2", padx=10, pady=16,
            highlightbackground=C["border"], highlightthickness=1)
        self.dropzone.pack(fill="x")
        self.dropzone.bind("<Button-1>", lambda e: self.choose_file())
        self.dropzone.bind("<Enter>", lambda e: self.dropzone.config(bg=C["elev"], fg=C["text2"]))
        self.dropzone.bind("<Leave>", lambda e: self.dropzone.config(bg=C["panel"], fg=C["muted"]))

        self.file_label = tk.Label(body, text="Файл не выбран", bg=C["card"], fg=C["subtle"],
                                   font=(FONT, 9), anchor="w", wraplength=330, justify="left")
        self.file_label.pack(fill="x", pady=(8, 0))

        row = tk.Frame(body, bg=C["card"])
        row.pack(fill="x", pady=(10, 0))
        self.btn_choose = self._accent_button(row, "Выбрать файл…", self.choose_file)
        self.btn_choose.pack(side="left", fill="x", expand=True)
        self.btn_clear = self._ghost_button(row, "Сбросить", self.reset_file)
        self.btn_clear.pack(side="left", padx=(8, 0))

        # ── Карточка 2: настройки ──
        card2, body2 = self._card(col, "2 · НАСТРОЙКИ")
        card2.pack(fill="x", pady=(0, 10))

        self.var_authors = tk.IntVar(value=1)
        self.var_header = tk.IntVar(value=1)
        self.var_numbered = tk.IntVar(value=0)
        self.var_extra = tk.IntVar(value=0)

        for var, text in (
            (self.var_authors, "Добавлять метки авторов перед сообщениями"),
            (self.var_header, "Заголовок с именем файла и датой"),
            (self.var_numbered, "Нумеровать сообщения"),
            (self.var_extra, "Включать ссылки, размышления и частичные чтения"),
        ):
            cb = ttk.Checkbutton(body2, text=text, variable=var,
                                 command=self._refresh_preview_safe)
            cb.pack(anchor="w", pady=1)

        labels_row = tk.Frame(body2, bg=C["card"])
        labels_row.pack(fill="x", pady=(8, 0))
        tk.Label(labels_row, text="Метка «ты»:", bg=C["card"], fg=C["muted"],
                 font=(FONT, 9)).grid(row=0, column=0, sticky="w")
        self.entry_req = tk.Entry(labels_row, width=10, bg=C["panel"], fg=C["text"],
                                  insertbackground=C["text"], relief="flat", bd=4,
                                  font=(FONT, 9), highlightbackground=C["border"],
                                  highlightcolor=C["accent"], highlightthickness=1)
        self.entry_req.grid(row=0, column=1, padx=(6, 14))
        tk.Label(labels_row, text="Метка «я»:", bg=C["card"], fg=C["muted"],
                 font=(FONT, 9)).grid(row=0, column=2, sticky="w")
        self.entry_resp = tk.Entry(labels_row, width=10, bg=C["panel"], fg=C["text"],
                                   insertbackground=C["text"], relief="flat", bd=4,
                                   font=(FONT, 9), highlightbackground=C["border"],
                                   highlightcolor=C["accent"], highlightthickness=1)
        self.entry_resp.grid(row=0, column=3, padx=(6, 0))
        self.entry_req.bind("<KeyRelease>", lambda e: self._refresh_preview_safe())
        self.entry_resp.bind("<KeyRelease>", lambda e: self._refresh_preview_safe())

        # ── Карточка 3: экспорт ──
        card3, body3 = self._card(col, "3 · ЭКСПОРТ")
        card3.pack(fill="x")

        self.var_near = tk.IntVar(value=1)

        fmt_row = tk.Frame(body3, bg=C["card"])
        fmt_row.pack(fill="x", pady=(0, 6))
        tk.Label(fmt_row, text="Формат:", bg=C["card"], fg=C["text2"],
                 font=(FONT, 10)).pack(side="left")
        self.fmt_buttons = {}
        for fmt in core.OUTPUT_FORMATS:
            btn = tk.Button(fmt_row, text=fmt.upper(), command=lambda f=fmt: self.set_format(f),
                            relief="flat", bd=0, cursor="hand2", font=(MONO, 9, "bold"),
                            padx=6, pady=6)
            btn.pack(side="left", fill="x", expand=True, padx=(8, 0))
            self.fmt_buttons[fmt] = btn

        self.chk_near = ttk.Checkbutton(body3, text="Сохранять рядом с исходным (…_clean.txt)",
                                        variable=self.var_near)
        self.chk_near.pack(anchor="w", pady=(0, 10))

        self.btn_save = self._accent_button(body3, "Обработать и сохранить", self.save_result)
        self.btn_save.pack(fill="x")
        self.btn_save.config(state="disabled")

        row3 = tk.Frame(body3, bg=C["card"])
        row3.pack(fill="x", pady=(8, 0))
        self.btn_open_folder = self._ghost_button(row3, "Открыть папку", self.open_folder)
        self.btn_open_folder.pack(side="left", fill="x", expand=True)
        self.btn_open_result = self._ghost_button(row3, "Открыть результат", self.open_result)
        self.btn_open_result.pack(side="left", padx=(8, 0), fill="x", expand=True)
        self.btn_open_result.config(state="disabled")

    def _build_right(self, col):
        # ── Плитки статистики ──
        stats = tk.Frame(col, bg=C["bg"])
        stats.pack(fill="x", pady=(0, 10))
        self.stat_values = {}
        specs = [("messages", "СООБЩЕНИЙ"), ("req", "ТЫ (REQUEST)"),
                 ("resp", "Я (RESPONSE)"), ("search", "ПОИСК (SEARCH)"),
                 ("file", "ФАЙЛЫ (FILE)"), ("errors", "ОШИБОК")]
        for i, (key, caption) in enumerate(specs):
            stats.grid_columnconfigure(i, weight=1)
            tile = tk.Frame(stats, bg=C["card"], highlightbackground=C["border"],
                            highlightthickness=1)
            tile.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))
            val = tk.Label(tile, text="—", bg=C["card"], fg=C["text"],
                           font=(MONO, 16, "bold"), anchor="w")
            val.pack(fill="x", padx=12, pady=(10, 0))
            tk.Label(tile, text=caption, bg=C["card"], fg=C["subtle"],
                     font=(FONT, 8), anchor="w").pack(fill="x", padx=12, pady=(0, 10))
            self.stat_values[key] = val

        # ── Предпросмотр / журнал ──
        self.notebook = ttk.Notebook(col)
        self.notebook.pack(fill="both", expand=True)

        preview_tab = tk.Frame(self.notebook, bg=C["card"])
        journal_tab = tk.Frame(self.notebook, bg=C["card"])
        self.notebook.add(preview_tab, text="Предпросмотр")
        self.notebook.add(journal_tab, text="Журнал")

        self.preview = tk.Text(preview_tab, bg="#0d0e11", fg=C["text2"],
                               insertbackground=C["text"], relief="flat", bd=0,
                               font=(MONO, 9), wrap="word", padx=12, pady=10,
                               state="disabled", highlightthickness=0)
        pv_scroll = ttk.Scrollbar(preview_tab, orient="vertical", command=self.preview.yview)
        self.preview.configure(yscrollcommand=pv_scroll.set)
        pv_scroll.pack(side="right", fill="y")
        self.preview.pack(fill="both", expand=True)

        self.journal = tk.Text(journal_tab, bg="#0d0e11", fg=C["muted"],
                               insertbackground=C["text"], relief="flat", bd=0,
                               font=(MONO, 9), wrap="word", padx=12, pady=10,
                               state="disabled", highlightthickness=0)
        jr_scroll = ttk.Scrollbar(journal_tab, orient="vertical", command=self.journal.yview)
        self.journal.configure(yscrollcommand=jr_scroll.set)
        jr_scroll.pack(side="right", fill="y")
        self.journal.pack(fill="both", expand=True)

        self._set_preview("Здесь появится результат.\n\nВыберите JSON-файл или нажмите на область вверху слева.")
        self._set_journal("Журнал обработки — здесь будут появляться шаги и предупреждения.")

    # ──────────────────────────────────────────────────────────────────────
    # Действия
    # ──────────────────────────────────────────────────────────────────────

    def _set_status(self, text, kind="idle"):
        colors = {"idle": C["muted"], "busy": C["text2"], "ok": C["success"], "err": C["danger"],
                  "warn": C["warn"]}
        self.status_label.config(text=text, fg=colors.get(kind, C["muted"]))

    def _set_progress(self, value):
        try:
            self.progress["value"] = value
        except tk.TclError:
            pass

    def _log(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.journal.config(state="normal")
        self.journal.insert("end", "[%s] %s\n" % (ts, msg))
        # ограничим журнал 500 строками
        try:
            line_count = int(self.journal.index("end-1c").split(".")[0])
            if line_count > 500:
                self.journal.delete("1.0", "%d.0" % (line_count - 500))
        except Exception:
            pass
        self.journal.see("end")
        self.journal.config(state="disabled")

    def _set_journal(self, text):
        self.journal.config(state="normal")
        self.journal.delete("1.0", "end")
        self.journal.insert("end", text + "\n")
        self.journal.config(state="disabled")

    def _set_preview(self, text):
        self.preview.config(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("end", text)
        self.preview.config(state="disabled")

    def choose_file(self):
        if self._busy:
            return
        init_dir = self._settings.get("last_dir") or os.path.expanduser("~")
        path = filedialog.askopenfilename(
            title="Выберите JSON-файл с перепиской",
            initialdir=init_dir,
            filetypes=[("JSON files", "*.json"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        self._settings["last_dir"] = os.path.dirname(path)
        self._source_path = path
        size = os.path.getsize(path)
        self.file_label.config(text="%s\n%s · %s" % (os.path.basename(path),
                                                     fmt_size(size), path),
                               fg=C["text2"])
        self.analyze_file()

    def reset_file(self):
        if self._busy:
            return
        self._source_path = None
        self._result = None
        self._output_path = None
        self.file_label.config(text="Файл не выбран", fg=C["subtle"])
        for key in self.stat_values:
            self.stat_values[key].config(text="—")
        self._set_preview("Здесь появится результат.\n\nВыберите JSON-файл или нажмите на область вверху слева.")
        self.btn_save.config(state="disabled")
        self.btn_open_result.config(state="disabled")
        self._set_status("Выберите JSON-файл, чтобы начать.", "idle")

    def analyze_file(self):
        if not self._source_path or self._busy:
            return
        self._busy = True
        self._set_status("Читаю и разбираю файл…", "busy")
        self._set_progress(20)
        self.update_idletasks()
        self._log("── Новый анализ: %s" % self._source_path)

        try:
            res = core.analyze(self._source_path, log=self._log,
                               include_extra=bool(self.var_extra.get()))
        except Exception as e:
            self._busy = False
            self._set_progress(0)
            self._set_status("Не удалось прочитать файл: %s" % e, "err")
            messagebox.showerror("Ошибка", "Не удалось прочитать файл.\n\n%s" % e)
            return

        self._result = res
        self._set_progress(80)

        self.stat_values["messages"].config(text=str(res.total))
        self.stat_values["req"].config(text=str(res.request_count))
        self.stat_values["resp"].config(text=str(res.response_count))
        self.stat_values["search"].config(text=str(res.search_count))
        self.stat_values["file"].config(text=str(res.file_count))
        self.stat_values["errors"].config(
            text=str(len(res.errors)),
            fg=C["danger"] if res.errors else C["text"])

        self._refresh_preview()
        self._set_progress(100)
        self._busy = False

        if not res.messages:
            self._set_status("Сообщений не найдено — возможно, у файла другая структура.", "warn")
            self.btn_save.config(state="disabled")
            return

        self._set_status(
            "Готово к экспорту: %d сообщений (ссылки: %d, файлы: %d, размышления: %d) · способ: %s · кодировка: %s"
            % (res.total, res.link_count, res.file_count, res.think_count, res.method_label(), res.encoding), "ok")
        self.btn_save.config(state="normal")
        self.after(900, lambda: self._set_progress(0))

    def _refresh_preview_safe(self):
        try:
            self._refresh_preview()
        except Exception:
            pass

    def _refresh_preview(self):
        if self._result is None or not self._result.messages:
            return
        text = core.format_any(
            self.out_format,
            self._result,
            os.path.basename(self._source_path or ""),
            include_header=bool(self.var_header.get()),
            include_authors=bool(self.var_authors.get()),
            numbering=bool(self.var_numbered.get()),
            request_label=self.entry_req.get() or core.DEFAULT_REQUEST_LABEL,
            response_label=self.entry_resp.get() or core.DEFAULT_RESPONSE_LABEL,
        )
        note = ""
        if len(text) > PREVIEW_LIMIT:
            text = text[:PREVIEW_LIMIT]
            note = "\n\n… предпросмотр обрезан — полный текст будет в сохранённом файле."
        self._set_preview(text + note)

    def save_result(self):
        if not self._result or not self._result.messages or self._busy:
            return
        src = self._source_path or ""
        if self.var_near.get():
            out = core.unique_path(core.default_output_path(src, self.out_format))
        else:
            out = filedialog.asksaveasfilename(
                title="Сохранить результат как…",
                initialdir=os.path.dirname(src) if src else self._settings.get("last_dir", ""),
                initialfile=os.path.splitext(os.path.basename(src))[0] + "_clean." + self.out_format,
                defaultextension="." + self.out_format,
                filetypes=[("%s files" % self.out_format.upper(), "*." + self.out_format),
                           ("Все файлы", "*.*")],
            )
            if not out:
                return
            out = core.unique_path(out)

        try:
            real_out = core.save_output(
                self._result, out,
                fmt=self.out_format,
                source_name=os.path.basename(src),
                include_header=bool(self.var_header.get()),
                include_authors=bool(self.var_authors.get()),
                numbering=bool(self.var_numbered.get()),
                request_label=self.entry_req.get() or core.DEFAULT_REQUEST_LABEL,
                response_label=self.entry_resp.get() or core.DEFAULT_RESPONSE_LABEL,
            )
        except Exception as e:
            self._set_status("Не удалось сохранить файл: %s" % e, "err")
            messagebox.showerror("Ошибка", "Не удалось сохранить файл.\n\n%s" % e)
            return

        self._output_path = real_out
        self._log("Сохранил результат: %s" % real_out)
        self.btn_open_result.config(state="normal")
        self._set_status("Сохранено: %s" % real_out, "ok")

        if self._result.errors:
            log_path = os.path.splitext(real_out)[0] + "_log.txt"
            try:
                with open(log_path, "w", encoding="utf-8") as f:
                    f.write("=== ЛОГ ОБРАБОТКИ ===\n")
                    f.write("Исходный файл: %s\n" % src)
                    f.write("Результат: %s\n" % real_out)
                    f.write("Время: %s\n" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    f.write("=" * 50 + "\n\n")
                    for err in self._result.errors:
                        f.write("• %s\n" % err)
                self._log("Журнал ошибок: %s" % log_path)
            except Exception:
                pass

        messagebox.showinfo(
            "Готово",
            "Сообщений сохранено: %d\nОшибок при обработке: %d\n\nФайл:\n%s"
            % (self._result.total, len(self._result.errors), real_out),
        )

    def open_folder(self):
        target = os.path.dirname(self._output_path) if self._output_path else (
            os.path.dirname(self._source_path) if self._source_path else APP_DIR)
        if hasattr(os, "startfile"):
            os.startfile(target)  # noqa
        else:
            messagebox.showinfo("Папка", target)

    def open_result(self):
        if self._output_path and os.path.exists(self._output_path) and hasattr(os, "startfile"):
            os.startfile(self._output_path)  # noqa

    def show_about(self):
        messagebox.showinfo(
            "О программе",
            "%s\n%s\n\nКонвертирует JSON-выгрузку переписки в текстовый файл.\n\n"
            "• Портативная: без venv и абсолютных путей — папку можно переносить\n"
            "• Настройки хранятся рядом (settings.json)\n"
            "• Разбирает и «битые» выгрузки (восстановление + резервный поиск)\n"
            "• Форматы на выходе: TXT, CSV, HTML, MD\n\n"
            "Папка: %s" % (APP_TITLE, APP_VERSION, APP_DIR),
        )

    def _on_close(self):
        self._save_settings()
        self.destroy()


def main(argv=None):
    argv = sys.argv if argv is None else argv
    smoke = "--smoke" in argv
    app = ConverterApp(smoke=smoke)
    app.mainloop()
    if smoke:
        print("SMOKE_OK")


if __name__ == "__main__":
    main()
