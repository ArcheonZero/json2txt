# json2txt — конвертер выгрузок переписки

Превращает JSON-выгрузку чата в читаемый текст: **TXT, CSV, HTML или MD** — на выбор.
Портативно, без зависимостей, с браузерной версией.

**Скачать:** [последний релиз](https://github.com/ArcheonZero/json2txt/releases/latest) ·
**Веб-версия:** [конвертер на archeonzero.ru](https://archeonzero.ru/projects/tools/json2txt/converter.html) ·
**Все релизы:** [releases](https://github.com/ArcheonZero/json2txt/releases)

[![Release](https://img.shields.io/badge/release-v1.1.1-blue.svg)](https://github.com/ArcheonZero/json2txt/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white)
![No dependencies](https://img.shields.io/badge/dependencies-none-success)

---

## Зачем

Когда понадобилось вытащить свою переписку из выгрузки, я два дня ходил по ссылкам
и проверял «конвертеры». 90% оказались пустышками: не работают, требуют установить
лишний софт или просто не делают обещанного. В итоге сел и написал свой — на Python,
без зависимостей, который делает одну вещь и делает её сразу.

## Что умеет

- **Четыре формата вывода:** TXT (по умолчанию), CSV, HTML, MD — с предпросмотром
  до сохранения.
- **Три режима разбора цепочкой:** строгий JSON → восстановление обрезанного файла →
  резервный разбор регулярками. Способ виден в журнале.
- **Метки авторов:** `=== (ты) ===` (REQUEST), `=== (я) ===` (RESPONSE),
  `=== (поиск) ===` (SEARCH), `=== (файл) ===` (FILE). Поиск и вложения не теряются.
- **Расширенный режим по галочке:** «Включать ссылки, размышления и частичные чтения»
  добавляет `=== (ссылка) ===` (READ_LINK — заголовок и URL того, что читал агент),
  `=== (размышление) ===` (THINK) и `=== (файл прочитан частично) ===`
  (PARTIAL_FILE_READ). По умолчанию выключен — поведение как раньше.
- **CSV для Excel:** UTF-8 с BOM, разделитель `;`, многострочные сообщения
  экранируются по правилам CSV.
- **HTML-страница переписки:** один файл, тёмная тема, удобно читать и печатать в PDF.
- **Защита от перезаписи:** вместо затирания — `имя (2).txt`, `имя (3).txt`.
- **Настройки рядом:** `settings.json` в папке программы, переезжает вместе с ней.
- **Командная строка:** тот же движок без окна, для автоматизаций.
- **Веб-версия:** один самодостаточный `web/index.html`, всё считается в браузере,
  файлы никуда не отправляются.

## Быстрый старт

1. Двойной клик по **`Запуск.bat`**.
2. **«Выбрать файл…»** → укажите JSON-выгрузку.
3. В карточке «Экспорт» выберите формат: **TXT / CSV / HTML / MD**; при необходимости
   включите «Включать ссылки, размышления и частичные чтения».
4. **«Обработать и сохранить»** — рядом с исходником появится `<имя>_clean.<формат>`.

Быстрый вариант без окна: перетащите JSON на **`Конвертировать-файл.bat`** — рядом
появится TXT.

## Форматы вывода

| Формат | Что получается | Для чего |
|---|---|---|
| **TXT** | блоки `=== (ты) ===` / `=== (я) ===` | чтение, печать, архив |
| **CSV** | таблица «№;Автор;Текст» (UTF-8 с BOM, `;`) | Excel, поиск, анализ |
| **HTML** | самодостаточная страница переписки | читать в браузере, отправить, напечатать в PDF |
| **MD** | markdown с метками авторов | вставка на сайты, мостик к DOCX |

**Почему не DOCX и не «нативный» PDF?** Задачи не смешиваем: превращение текстов
в документы — работа соседнего инструмента DocConverter. Связка `JSON → TXT → DOCX`,
а PDF — печатью из браузера (из HTML-версии удобнее всего).

## Веб-версия

`web/index.html` — полностью самодостаточная страница: интерфейс и движок внутри,
без сборки и сервера. Открывается двойным кликом; на сайт кладётся файлом или
вставляется через `<iframe>`. Есть кнопка «Загрузить пример» и галочка расширенного режима; настройки запоминаются
в браузере.

## Командная строка

```bat
py -3 converter_core.py "путь\к\файлу.json" [ключи]
    --format csv        формат вывода: txt (по умолчанию), csv, html, md
    -o out.csv          куда сохранить (по умолчанию рядом: <имя>_clean.<формат>)
    --no-authors        без меток авторов
    --no-header         без заголовка с датой
    --numbered          нумеровать сообщения
    --include-extra     ссылки, размышления и частичные чтения файлов
    --labels "(ты)|(я)" свои метки авторов
```

Проверка на примерах:

```bat
py -3 converter_core.py "example\example_chat.json"
py -3 converter_core.py "example\example_chat.json" --format csv
py -3 converter_core.py "example\example_chat.json" --format html
```

## Портативность

Старые редакции несли с собой `venv` и папки `.idea` с абсолютными путями: после
переноса они ломались. Здесь этого нет:

- приложение не использует venv вообще — только стандартную библиотеку Python;
- все пути вычисляются от самого файла, батники используют `%~dp0`;
- настройки лежат в `settings.json` рядом и переезжают вместе с папкой.

Перенесите папку куда угодно — двойной клик по `Запуск.bat` продолжит работать.

## Структура

```
main.py                     приложение с графическим интерфейсом
converter_core.py           движок: разбор + форматы + командная строка
Запуск.bat                  запуск приложения
Конвертировать-файл.bat     перетащить JSON → TXT рядом
example/                    примеры: обычный и повреждённый файл
web/index.html              браузерная версия
```

`settings.json` появится сам при первом запуске и в репозиторий не входит.

## Проверено

- Автотесты движка: **15/15** (обычный, битый и обрезанный файл, форматы, перезапись, CLI).
- Тесты форматов вывода: **31/31** (CSV, MD, HTML, диспетчер, BOM, пути).
- Сверка Python ↔ веб: **4/4** — результат совпадает символ в символ.
- Реальная выгрузка: раньше терялось 74 фрагмента из 1078, теперь сохраняются все.

## История версий

| Редакция | Что изменилось |
|---|---|
| `Py` | первый разбор `fragments`, метки авторов, восстановление обрезанного JSON |
| `Py_clean` | разбор «по тексту» регулярками — спасал сильно битые файлы |
| `PyLight` | минималистичный разбор без авторов |
| `PyLight2` | авторы + восстановление JSON, но с привязками к venv и `.idea` |
| `var5` | портативная редакция: без venv, тёмный интерфейс, три режима разбора |
| `var6` | форматы вывода: CSV, HTML, MD |
| `var7` | исправлена потеря фрагментов SEARCH и FILE |
| `var8` | веб-версия приведена к паритету с var7: SEARCH/FILE, метки, счётчики |
| `var9` | ссылки, размышления и частичные чтения файлов попадают в вывод |
| `var10` | расширенный режим по галочке: по умолчанию — как var8, с галочкой — всё |

Публичные релизы: **v1.0.0** — редакция `var8`, **v1.1.0** — редакция `var10`, **v1.1.1** — редакция `var11`.

## Лицензия

MIT — см. [LICENSE](LICENSE).

<details>
<summary>English version</summary>

Converts a JSON chat export into readable text: **TXT, CSV, HTML or MD** — your choice.
Portable, dependency-free, with a browser version.

**Download:** [latest release](https://github.com/ArcheonZero/json2txt/releases/latest) ·
**Web version:** [converter on archeonzero.ru](https://archeonzero.ru/projects/tools/json2txt/converter.html) ·
**All releases:** [releases](https://github.com/ArcheonZero/json2txt/releases)

---

## Why

When I needed to pull my own chat history out of an export, I spent two days following
links and trying "converters". 90% turned out to be dummies: they don't work, require
extra software, or simply don't do what they promise. So I wrote my own — in Python,
with no dependencies, doing one thing and doing it right away.

## Features

- **Four output formats:** TXT (default), CSV, HTML, MD — with a preview before saving.
- **Three parsing modes in a chain:** strict JSON → recovery of a truncated file →
  fallback regex parsing. The method used is shown in the log.
- **Author labels:** `=== (you) ===` (REQUEST), `=== (me) ===` (RESPONSE),
  `=== (search) ===` (SEARCH), `=== (file) ===` (FILE). Search results and attachments
  are not lost.
- **Optional extended mode:** the "Include links, reasoning and partial file reads"
  checkbox adds `=== (link) ===` (READ_LINK — title and URL of what the agent read),
  `=== (reasoning) ===` (THINK) and `=== (file partially read) ===` (PARTIAL_FILE_READ).
  Off by default — the previous behaviour is unchanged.
- **CSV for Excel:** UTF-8 with BOM, `;` delimiter, multi-line messages escaped
  according to CSV rules.
- **HTML chat page:** a single file, dark theme, easy to read and print to PDF.
- **Overwrite protection:** instead of clobbering, it creates `name (2).txt`, `name (3).txt`.
- **Settings next to the app:** `settings.json` travels with the folder.
- **Command line:** the same engine without the window, for automation.
- **Web version:** a single self-contained `web/index.html`, everything runs in the
  browser, files are never uploaded.

## Quick start

1. Double-click **`Запуск.bat`** (launch).
2. **"Select file…"** → pick your JSON export.
3. In the "Export" card choose the format: **TXT / CSV / HTML / MD**; tick
   "Include links, reasoning and partial file reads" if you need them.
4. **"Process and save"** — `<name>_clean.<format>` appears next to the source file.

No-window option: drag the JSON onto **`Конвертировать-файл.bat`** (convert file) —
a TXT appears next to it.

## Output formats

| Format | What you get | Use it for |
|---|---|---|
| **TXT** | `=== (you) ===` / `=== (me) ===` blocks | reading, printing, archiving |
| **CSV** | table "№;Author;Text" (UTF-8 with BOM, `;`) | Excel, search, analysis |
| **HTML** | self-contained chat page | read in a browser, send, print to PDF |
| **MD** | markdown with author labels | pasting into websites, a bridge to DOCX |

**Why not DOCX or "native" PDF?** We don't mix tasks: turning text into documents is
the job of the neighbouring DocConverter tool. The chain is `JSON → TXT → DOCX`, and
PDF is produced by printing from the browser (the HTML version is the handiest).

## Web version

`web/index.html` is a fully self-contained page: UI and engine inside, no build step,
no server. Open it by double-click; for a website, drop the file in place or embed it
with `<iframe>`. There is a "Load example" button and an extended-mode checkbox; settings are remembered
in the browser.

## Command line

```bat
py -3 converter_core.py "path\to\file.json" [options]
    --format csv        output format: txt (default), csv, html, md
    -o out.csv          where to save (default: <name>_clean.<format> next to source)
    --no-authors        no author labels
    --no-header         no date header
    --numbered          number messages
    --include-extra     links, reasoning and partial file reads
    --labels "(you)|(me)" custom author labels
```

Check it on the bundled examples:

```bat
py -3 converter_core.py "example\example_chat.json"
py -3 converter_core.py "example\example_chat.json" --format csv
py -3 converter_core.py "example\example_chat.json" --format html
```

## Portability

The old editions carried a `venv` and `.idea` folders with absolute paths: after a
move they broke. This one has none of that:

- no virtualenv at all — only the Python standard library;
- every path is derived from the script file, batch files use `%~dp0`;
- settings live in `settings.json` next to the app and move with it.

Move the folder anywhere — double-clicking `Запуск.bat` keeps working.

## Structure

```
main.py                     GUI application
converter_core.py           engine: parsing + output formats + command line
Запуск.bat                  launch the app
Конвертировать-файл.bat     drag a JSON file → TXT next to it
example/                    sample files: normal and broken
web/index.html              browser version
```

`settings.json` is created on first run and is not committed.

## Tested

- Engine unit tests: **15/15** (normal, broken and truncated files, formats, overwrite, CLI).
- Output format tests: **31/31** (CSV, MD, HTML, dispatcher, BOM, paths).
- Python ↔ web parity: **4/4** — byte-for-byte identical output.
- Real export: previously 74 of 1078 fragments were lost, now all are kept.

## Version history

| Edition | What changed |
|---|---|
| `Py` | first `fragments` parser, author labels, truncated-JSON recovery |
| `Py_clean` | regex text parsing — rescued badly broken files |
| `PyLight` | minimal parser without author labels |
| `PyLight2` | authors + JSON recovery, but tied to `venv` and `.idea` |
| `var5` | portable edition: no venv, dark UI, three parsing modes |
| `var6` | output formats: CSV, HTML, MD |
| `var7` | fixed loss of SEARCH and FILE fragments |
| `var8` | web version brought to parity with var7: SEARCH/FILE, labels, counters |
| `var9` | links, reasoning and partial file reads are exported |
| `var10` | extended mode behind a checkbox: default as var8, ticked — everything |

Public releases: **v1.0.0** — revision `var8`, **v1.1.0** — revision `var10`, **v1.1.1** — revision `var11`.

## License

MIT — see [LICENSE](LICENSE).

</details>
