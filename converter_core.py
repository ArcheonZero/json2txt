#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
converter_core.py — движок конвертации JSON-переписки в TXT (редакция var5).

Особенности:
  * только стандартная библиотека Python — никаких зависимостей и venv;
  * никаких абсолютных путей: всё работает относительно самого файла;
  * три режима разбора: чистый JSON -> JSON с восстановлением -> резервный поиск по тексту;
  * форматы вывода: TXT (по умолчанию), CSV (таблица сообщений), HTML (страница переписки), MD;
  * пригоден и как модуль (import converter_core), и как CLI.

CLI:
    py -3 converter_core.py "путь\\к\\файлу.json" [-o выход.txt]
        [--format txt|csv|html|md]
        [--no-authors] [--no-header] [--numbered] [--labels "ты|я"]
"""

import html
import json
import os
import re
import sys
from datetime import datetime

DEFAULT_REQUEST_LABEL = "(ты)"
DEFAULT_RESPONSE_LABEL = "(я)"
DEFAULT_SEARCH_LABEL = "(поиск)"
DEFAULT_FILE_LABEL = "(файл)"
DEFAULT_LINK_LABEL = "(ссылка)"
DEFAULT_THINK_LABEL = "(размышление)"
DEFAULT_PARTIAL_LABEL = "(файл прочитан частично)"
DEFAULT_OTHER_LABEL = "(фрагмент)"
UNKNOWN_LABEL = "Сообщение"


def _label_for(role, request_label, response_label, search_label, file_label,
               link_label, think_label, partial_label, other_label):
    return {
        "request": request_label,
        "response": response_label,
        "tool_search": search_label,
        "tool_file": file_label,
        "tool_link": link_label,
        "thinking": think_label,
        "tool_partial": partial_label,
        "tool_other": other_label,
    }.get(role, UNKNOWN_LABEL)

_METHOD_LABELS = {
    "json": "JSON",
    "recovered": "JSON (восстановлен)",
    "regex": "поиск по тексту (резерв)",
}


class ConversionResult(object):
    """Результат анализа одного файла."""

    def __init__(self):
        self.messages = []      # список dict: {"role": "request"|"response"|"unknown", "text": str}
        self.errors = []        # текстовые ошибки, собранные при обработке
        self.method = "json"    # json | recovered | regex
        self.encoding = "utf-8"
        self.source_size = 0
        self.request_count = 0
        self.response_count = 0
        self.search_count = 0
        self.file_count = 0
        self.link_count = 0
        self.think_count = 0
        self.partial_count = 0
        self.other_count = 0
        self.unknown_count = 0
        self.skipped_empty = 0
        self.include_extra = False

    @property
    def total(self):
        return len(self.messages)

    def method_label(self):
        return _METHOD_LABELS.get(self.method, self.method)


def _log(log, msg):
    if log:
        try:
            log(msg)
        except Exception:
            pass


_CLI_REPL = (
    ("✅ ", "[OK] "), ("✅", "[OK]"),
    ("❌ ", "[X] "), ("❌", "[X]"),
    ("⚠️ ", "[!] "), ("⚠️", "[!]"),
    ("📊 ", ""), ("📊", ""),
    ("📄 ", ""), ("🔧 ", ""),
)


def _plain(s):
    """Убирает emoji из строк — для консоли/перенаправленного вывода Windows."""
    for a, b in _CLI_REPL:
        s = s.replace(a, b)
    return s


# ──────────────────────────────────────────────────────────────────────────────
# Чтение файла
# ──────────────────────────────────────────────────────────────────────────────

def read_text(path, log=None):
    """Читает файл как UTF-8 (с BOM и без), при неудаче — cp1251."""
    with open(path, "rb") as f:
        raw = f.read()
    try:
        return raw.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        _log(log, "Файл не в UTF-8 — читаю в cp1251 (возможно, старая выгрузка).")
        return raw.decode("cp1251", errors="replace"), "cp1251"


# ──────────────────────────────────────────────────────────────────────────────
# Разбор JSON-структуры
# ──────────────────────────────────────────────────────────────────────────────

def _append_message(res, role, text):
    res.messages.append({"role": role, "text": text})
    if role == "request":
        res.request_count += 1
    elif role == "response":
        res.response_count += 1
    elif role == "tool_search":
        res.search_count += 1
    elif role == "tool_file":
        res.file_count += 1
    elif role == "tool_link":
        res.link_count += 1
    elif role == "thinking":
        res.think_count += 1
    elif role == "tool_partial":
        res.partial_count += 1
    elif role == "tool_other":
        res.other_count += 1
    else:
        res.unknown_count += 1


def _walk_for_fragments(obj, res, log, path="root", depth=0):
    """Рекурсивно ищет узлы с полем fragments и извлекает REQUEST/RESPONSE."""
    if depth > 300:
        return
    try:
        if isinstance(obj, dict):
            frags = obj.get("fragments")
            if isinstance(frags, list):
                for frag in frags:
                    if not isinstance(frag, dict):
                        continue
                    ftype = str(frag.get("type", "")).strip().upper()
                    if ftype in ("REQUEST", "RESPONSE"):
                        content = frag.get("content", "")
                        if isinstance(content, str) and content.strip():
                            _append_message(
                                res, "request" if ftype == "REQUEST" else "response", content
                            )
                        elif isinstance(content, str):
                            res.skipped_empty += 1
                    elif ftype == "SEARCH":
                        query = frag.get("query") or frag.get("search_query") or ""
                        results = frag.get("results")
                        blocks = []
                        if isinstance(query, str) and query.strip():
                            blocks.append("Запрос: " + query.strip())
                        if isinstance(results, list):
                            for r in results:
                                if not isinstance(r, dict):
                                    continue
                                title = r.get("title", "").strip()
                                url = r.get("url", "").strip()
                                if title or url:
                                    blocks.append("  • " + (title if title else url)
                                                  + ("\n    " + url if title and url else ""))
                        text = "\n".join(blocks).strip()
                        if text:
                            _append_message(res, "tool_search", text)
                        else:
                            res.skipped_empty += 1
                    elif ftype == "FILE":
                        files = frag.get("files")
                        names = []
                        if isinstance(files, list):
                            for fl in files:
                                if not isinstance(fl, dict):
                                    continue
                                fn = fl.get("file_name") or fl.get("name") or ""
                                sz = fl.get("file_size")
                                if isinstance(fn, str) and fn.strip():
                                    label = fn.strip()
                                    if isinstance(sz, (int, float)) and sz:
                                        label += " (%d байт)" % int(sz)
                                    names.append(label)
                        text = "\n".join(names).strip() if names else ""
                        if text:
                            _append_message(res, "tool_file", text)
                        else:
                            res.skipped_empty += 1
                    elif res.include_extra and ftype == "READ_LINK":
                        results = frag.get("results")
                        blocks = []
                        if isinstance(results, list):
                            for r in results:
                                if not isinstance(r, dict):
                                    continue
                                title = str(r.get("title") or "").strip()
                                url = str(r.get("url") or "").strip()
                                if title or url:
                                    line = "  • " + (title if title else url)
                                    if title and url:
                                        line += "\n    " + url
                                    blocks.append(line)
                        text = "\n".join(blocks).strip()
                        if text:
                            _append_message(res, "tool_link", text)
                        else:
                            res.skipped_empty += 1
                    elif res.include_extra and ftype == "THINK":
                        content = frag.get("content", "")
                        if isinstance(content, str) and content.strip():
                            _append_message(res, "thinking", content.strip())
                        else:
                            res.skipped_empty += 1
                    elif res.include_extra and ftype == "PARTIAL_FILE_READ":
                        ratio = frag.get("ratio")
                        if isinstance(ratio, (int, float)):
                            _append_message(res, "tool_partial", "Прочитано частично: %.1f%%" % float(ratio))
                        else:
                            res.skipped_empty += 1
                    elif res.include_extra and ftype not in ("REQUEST", "RESPONSE", "SEARCH", "FILE"):
                        content = frag.get("content", "")
                        if isinstance(content, str) and content.strip():
                            _append_message(res, "tool_other", "[%s]\n%s" % (ftype, content.strip()))
                        else:
                            res.skipped_empty += 1
            for key in obj.keys():
                _walk_for_fragments(obj[key], res, log, path + "." + str(key), depth + 1)
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                _walk_for_fragments(item, res, log, "%s[%d]" % (path, i), depth + 1)
    except Exception as e:  # защита от неожиданных структур
        err = "Ошибка при обработке %s: %s" % (path, e)
        res.errors.append(err)
        _log(log, err)


def _try_recover(text, res, log):
    """Пытается вытащить валидный JSON из обрезанного/замусоренного файла:
    пробуем отрезать хвост до ближайших позиций ']' и '}' (ограниченное число попыток)."""
    attempts = 0
    for ch in ("]", "}"):
        pos = text.rfind(ch)
        while pos != -1 and attempts < 60:
            attempts += 1
            try:
                data = json.loads(text[:pos + 1])
                cut = len(text) - (pos + 1)
                _log(log, "JSON восстановлен: отрезано %d символов хвоста." % cut)
                res.method = "recovered"
                return data
            except ValueError:
                pos = text.rfind(ch, 0, pos)
    _log(log, "Восстановить JSON обрезкой не удалось (%d попыток)." % attempts)
    return None


_RE_CONTENT = re.compile(r'"content"\s*:\s*"((?:[^"\\]|\\.)*)"')
_RE_CONTENT_SIMPLE = re.compile(r'"content"\s*:\s*"([^"]*)"')


def _decode_json_fragment(raw):
    """Разэкранирует содержимое JSON-строки (\n, \" и т.п.)."""
    try:
        return json.loads('"' + raw + '"')
    except Exception:
        return raw


def _extract_by_regex(text, res, log):
    """Резервный режим: ищем "content": "..." по всему тексту, даже если JSON битый."""
    matches = list(_RE_CONTENT.finditer(text))
    if not matches:
        _log(log, "Основной шаблон пуст — пробую упрощённый поиск content.")
        matches = list(_RE_CONTENT_SIMPLE.finditer(text))
    if not matches:
        return
    _log(log, "Резервный режим: найдено фрагментов content — %d." % len(matches))
    for m in matches:
        raw = m.group(1)
        if not raw.strip():
            res.skipped_empty += 1
            continue
        before = text[max(0, m.start() - 400):m.start()].upper()
        i_req = before.rfind("REQUEST")
        i_resp = before.rfind("RESPONSE")
        if i_req == -1 and i_resp == -1:
            role = "unknown"
        elif i_resp == -1 or (i_req != -1 and i_req > i_resp):
            role = "request"
        else:
            role = "response"
        _append_message(res, role, _decode_json_fragment(raw))


def analyze(path, log=None, include_extra=False):
    """Полный разбор файла. Возвращает ConversionResult.

    Исключения файловой системы (нет файла и т.п.) пробрасываются наружу.
    """
    res = ConversionResult()
    text, encoding = read_text(path, log)
    res.encoding = encoding
    res.source_size = len(text)

    data = None
    try:
        data = json.loads(text)
        _log(log, "✅ JSON успешно распарсен (строгий режим).")
    except ValueError as e:
        _log(log, "⚠️ Строгий разбор JSON не прошёл: %s" % str(e).split(",")[0])
        data = _try_recover(text, res, log)

    if data is not None:
        res.include_extra = bool(include_extra)
    _walk_for_fragments(data, res, log)

    if not res.messages:
        if data is not None:
            _log(log, "Структура без fragments — включаю резервный поиск по тексту.")
        _extract_by_regex(text, res, log)
        if res.messages:
            res.method = "regex"

    _log(
        log,
        "📊 Итого: %d сообщений (ты: %d, я: %d, поиск: %d, файлы: %d, ссылки: %d, размышления: %d, прочее: %d, пустых: %d)."
        % (res.total, res.request_count, res.response_count, res.search_count, res.file_count,
           res.link_count, res.think_count, res.other_count, res.skipped_empty),
    )
    return res


# ──────────────────────────────────────────────────────────────────────────────
# Формирование TXT
# ──────────────────────────────────────────────────────────────────────────────

def format_output(
    res,
    source_name,
    include_header=True,
    include_authors=True,
    numbering=False,
    request_label=DEFAULT_REQUEST_LABEL,
    response_label=DEFAULT_RESPONSE_LABEL,
    search_label=DEFAULT_SEARCH_LABEL,
    file_label=DEFAULT_FILE_LABEL,
    link_label=DEFAULT_LINK_LABEL,
    think_label=DEFAULT_THINK_LABEL,
    partial_label=DEFAULT_PARTIAL_LABEL,
    other_label=DEFAULT_OTHER_LABEL,
    when=None,
):
    """Собирает итоговый текст в том же духе, что и старые версии.

    when — необязательная строка даты (для тестов); по умолчанию «сейчас».
    """
    lines = []
    sep = "=" * 60

    if include_header:
        stamp = when or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines.append(sep)
        lines.append("Извлечение сообщений из: %s" % source_name)
        lines.append("Дата: %s" % stamp)
        lines.append(sep)
        lines.append("")

    for i, m in enumerate(res.messages, 1):
        role, text = m["role"], m["text"]
        if include_authors:
            if role == "request":
                label = request_label
            elif role == "response":
                label = response_label
            elif role == "tool_search":
                label = search_label
            elif role == "tool_file":
                label = file_label
            elif role == "tool_link":
                label = link_label
            elif role == "thinking":
                label = think_label
            elif role == "tool_partial":
                label = partial_label
            elif role == "tool_other":
                label = other_label
            else:
                label = UNKNOWN_LABEL
            if numbering:
                lines.append("=== %d. %s ===" % (i, label))
            else:
                lines.append("=== %s ===" % label)
        elif numbering:
            lines.append("=== %d ===" % i)
        lines.append(text)
        lines.append("")

    if res.errors:
        lines.append("")
        lines.append(sep)
        lines.append("⚠️ ОШИБКИ ПРИ ОБРАБОТКЕ")
        lines.append(sep)
        lines.append("")
        for err in res.errors:
            lines.append("• " + err)

    return "\n".join(lines).rstrip() + "\n"


# ──────────────────────────────────────────────────────────────────────────────
# Дополнительные форматы вывода (var6): CSV, MD, HTML
# ──────────────────────────────────────────────────────────────────────────────

OUTPUT_FORMATS = ("txt", "csv", "html", "md")


def _csv_escape(value, sep=";"):
    if any(ch in value for ch in (sep, '"', "\n", "\r")):
        return '"' + value.replace('"', '""') + '"'
    return value


def format_output_csv(res, include_authors=True,
                      request_label=DEFAULT_REQUEST_LABEL,
                      response_label=DEFAULT_RESPONSE_LABEL,
                      search_label=DEFAULT_SEARCH_LABEL,
                      file_label=DEFAULT_FILE_LABEL,
                      link_label=DEFAULT_LINK_LABEL,
                      think_label=DEFAULT_THINK_LABEL,
                      partial_label=DEFAULT_PARTIAL_LABEL,
                      other_label=DEFAULT_OTHER_LABEL):
    """Таблица сообщений: №;Автор;Текст. «;» и BOM — чтобы Excel открывал сразу."""
    rows = []
    rows.append("№;Автор;Текст" if include_authors else "№;Текст")
    for i, m in enumerate(res.messages, 1):
        if include_authors:
            label = _label_for(m["role"], request_label, response_label, search_label, file_label, link_label, think_label, partial_label, other_label)
            rows.append("%d;%s;%s" % (i, _csv_escape(label), _csv_escape(m["text"])))
        else:
            rows.append("%d;%s" % (i, _csv_escape(m["text"])))
    return "\n".join(rows) + "\n"


def format_output_md(res, source_name, include_header=True, include_authors=True,
                     numbering=False, request_label=DEFAULT_REQUEST_LABEL,
                     response_label=DEFAULT_RESPONSE_LABEL,
                     search_label=DEFAULT_SEARCH_LABEL,
                     file_label=DEFAULT_FILE_LABEL,
                     link_label=DEFAULT_LINK_LABEL,
                     think_label=DEFAULT_THINK_LABEL,
                     partial_label=DEFAULT_PARTIAL_LABEL,
                     other_label=DEFAULT_OTHER_LABEL, when=None):
    """Markdown-версия переписки (мостик к DOCX и вставкам на сайты)."""
    lines = []
    if include_header:
        stamp = when or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines.append("# Переписка")
        lines.append("")
        lines.append("_Извлечение сообщений из: %s · %s_" % (source_name, stamp))
        lines.append("")
    for i, m in enumerate(res.messages, 1):
        if include_authors:
            label = _label_for(m["role"], request_label, response_label, search_label, file_label, link_label, think_label, partial_label, other_label)
            head = ("=== %d. %s ===" % (i, label)) if numbering else ("=== %s ===" % label)
            lines.append("**%s**" % head)
        elif numbering:
            lines.append("**=== %d ===**" % i)
        lines.append("")
        lines.append(m["text"])
        lines.append("")
    if res.errors:
        lines.append("## Ошибки при обработке")
        lines.append("")
        for err in res.errors:
            lines.append("- " + err)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


_HTML_CSS = (
    "body{margin:0;background:#0b0c0e;color:#e8ecf3;"
    "font:15px/1.6 'Segoe UI',Arial,sans-serif}"
    ".wrap{max-width:780px;margin:0 auto;padding:28px 20px 60px}"
    "h1{font-size:22px;margin:0 0 4px}"
    ".meta{color:#8a8f98;font-size:13px;margin:0 0 22px}"
    ".msg{border:1px solid #23252a;border-radius:8px;padding:12px 14px;"
    "margin:0 0 10px;background:#111318}"
    ".lbl{font-family:Consolas,'Courier New',monospace;font-size:11px;"
    "letter-spacing:.08em;margin:0 0 6px}"
    ".req .lbl{color:#8f97e8}.resp .lbl{color:#7fc99a}.unk .lbl{color:#8a8f98}"
    ".txt{white-space:pre-wrap;overflow-wrap:anywhere}"
    "@media print{body{background:#fff;color:#111}.msg{border-color:#ddd;"
    "background:#fff}.lbl{color:#666}}"
)


def format_output_html(res, source_name, include_header=True, include_authors=True,
                       request_label=DEFAULT_REQUEST_LABEL,
                       response_label=DEFAULT_RESPONSE_LABEL,
                       search_label=DEFAULT_SEARCH_LABEL,
                       file_label=DEFAULT_FILE_LABEL,
                       link_label=DEFAULT_LINK_LABEL,
                       think_label=DEFAULT_THINK_LABEL,
                       partial_label=DEFAULT_PARTIAL_LABEL,
                       other_label=DEFAULT_OTHER_LABEL, when=None):
    """Самодостаточная HTML-страница переписки (её же можно печатать в PDF)."""
    esc = html.escape
    stamp = when or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = []
    parts.append("<!doctype html>")
    parts.append('<html lang="ru">')
    parts.append("<head>")
    parts.append('<meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append("<title>Переписка — %s</title>" % esc(source_name))
    parts.append("<style>%s</style>" % _HTML_CSS)
    parts.append("</head>")
    parts.append("<body>")
    parts.append('<div class="wrap">')
    if include_header:
        parts.append("<h1>Переписка</h1>")
        parts.append('<p class="meta">%s · сообщений: %d · %s</p>'
                     % (esc(source_name), res.total, esc(stamp)))
    for m in res.messages:
        cls = {"request": "req", "response": "resp", "tool_search": "srch",
               "tool_file": "file"}.get(m["role"], "unk")
        if include_authors:
            label = _label_for(m["role"], request_label, response_label, search_label, file_label, link_label, think_label, partial_label, other_label)
            parts.append('<article class="msg %s"><div class="lbl">%s</div>'
                         '<div class="txt">%s</div></article>'
                         % (cls, esc(label), esc(m["text"])))
        else:
            parts.append('<article class="msg %s"><div class="txt">%s</div></article>'
                         % (cls, esc(m["text"])))
    if res.errors:
        parts.append("<h2>Ошибки при обработке</h2>")
        parts.append("<ul>")
        for err in res.errors:
            parts.append("<li>%s</li>" % esc(err))
        parts.append("</ul>")
    parts.append("</div>")
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


def format_any(fmt, res, source_name, include_header=True, include_authors=True,
               numbering=False, request_label=DEFAULT_REQUEST_LABEL,
               response_label=DEFAULT_RESPONSE_LABEL,
               search_label=DEFAULT_SEARCH_LABEL,
               file_label=DEFAULT_FILE_LABEL,
               link_label=DEFAULT_LINK_LABEL,
               think_label=DEFAULT_THINK_LABEL,
               partial_label=DEFAULT_PARTIAL_LABEL,
               other_label=DEFAULT_OTHER_LABEL, when=None):
    """Единый вход для всех форматов вывода."""
    fmt = (fmt or "txt").lower()
    labels = dict(request_label=request_label, response_label=response_label,
                  search_label=search_label, file_label=file_label,
                  link_label=link_label, think_label=think_label,
                  partial_label=partial_label, other_label=other_label)
    if fmt == "csv":
        return format_output_csv(res, include_authors=include_authors, **labels)
    if fmt == "md":
        return format_output_md(res, source_name, include_header=include_header,
                                include_authors=include_authors, numbering=numbering,
                                when=when, **labels)
    if fmt == "html":
        return format_output_html(res, source_name, include_header=include_header,
                                  include_authors=include_authors, when=when, **labels)
    return format_output(res, source_name, include_header=include_header,
                         include_authors=include_authors, numbering=numbering,
                         when=when, **labels)


def unique_path(path):
    """Если файл существует — добавляет « (2)», « (3)» и т.д., чтобы не затирать."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    n = 2
    while True:
        cand = "%s (%d)%s" % (base, n, ext)
        if not os.path.exists(cand):
            return cand
        n += 1


def save_output(res, output_path, fmt="txt", **fmt_kwargs):
    """Сохраняет результат в выбранном формате. Возвращает фактический путь."""
    output_path = unique_path(output_path)
    text = format_any(fmt, res, os.path.basename(fmt_kwargs.pop("source_name", "")), **fmt_kwargs)
    encoding = "utf-8-sig" if fmt == "csv" else "utf-8"
    with open(output_path, "w", encoding=encoding) as f:
        f.write(text)
    return output_path


def default_output_path(input_path, fmt="txt"):
    """Куда сохранять по умолчанию: рядом с исходником, <имя>_clean.<ext>."""
    ext = fmt if fmt in OUTPUT_FORMATS else "txt"
    return os.path.splitext(os.path.abspath(input_path))[0] + "_clean." + ext


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────

def _run_cli(argv):
    import argparse

    parser = argparse.ArgumentParser(
        prog="converter_core.py",
        description="Конвертер JSON-выгрузки переписки в TXT (без интерфейса).",
    )
    parser.add_argument("input", help="путь к JSON-файлу")
    parser.add_argument(
        "-o", "--output",
        help="куда сохранить (по умолчанию рядом: <имя>_clean.<формат>)",
    )
    parser.add_argument(
        "--format", dest="fmt", default="txt", choices=list(OUTPUT_FORMATS),
        help="формат вывода: txt (по умолчанию), csv, html, md",
    )
    parser.add_argument("--no-authors", action="store_true", help="не добавлять метки авторов")
    parser.add_argument("--no-header", action="store_true", help="не добавлять заголовок с датой")
    parser.add_argument("--numbered", action="store_true", help="нумеровать сообщения")
    parser.add_argument("--include-extra", action="store_true",
                        help="включать ссылки, размышления и частичные чтения файлов")
    parser.add_argument(
        "--labels",
        help='метки авторов через вертикальную черту: "метка_ты|метка_я"',
    )
    args = parser.parse_args(argv)

    if not os.path.isfile(args.input):
        print("[X] Файл не найден: %s" % args.input)
        return 2

    req_label, resp_label = DEFAULT_REQUEST_LABEL, DEFAULT_RESPONSE_LABEL
    if args.labels and "|" in args.labels:
        parts = args.labels.split("|", 1)
        req_label, resp_label = parts[0], parts[1]

    try:
        res = analyze(args.input, log=lambda m: print("   " + _plain(m)),
                  include_extra=getattr(args, "include_extra", False))
    except Exception as e:
        print("[X] Не удалось прочитать файл: %s" % e)
        return 1

    if not res.messages:
        print("[!] Сообщений не найдено — возможно, файл имеет другую структуру.")
        return 1

    out = args.output or default_output_path(args.input, args.fmt)
    try:
        real_out = save_output(
            res, out,
            fmt=args.fmt,
            source_name=os.path.basename(args.input),
            include_header=not args.no_header,
            include_authors=not args.no_authors,
            numbering=args.numbered,
            request_label=req_label,
            response_label=resp_label,
        )
    except Exception as e:
        print("[X] Не удалось сохранить результат: %s" % e)
        return 1

    print("")
    print("[OK] Готово. Сообщений: %d (ты: %d, я: %d, ссылки: %d, файлы: %d, размышления: %d). Способ: %s. Формат: %s." % (
        res.total, res.request_count, res.response_count, res.link_count, res.file_count,
        res.think_count, res.method_label(), args.fmt.upper()))
    print("Результат: %s" % real_out)
    return 0


if __name__ == "__main__":
    sys.exit(_run_cli(sys.argv[1:]))
