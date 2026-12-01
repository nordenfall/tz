#!/usr/bin/env python3
"""Сверяет индексы с содержимым. Ключ --hook включает протокол Stop.

Индексы помогают найти нужное решение или разбор грабли по теме. Сверяем
число строк индекса с числом записей, чтобы обнаружить пропуск.

Опечатку в строке индекса проверка не поймает, только пропуск.
"""
import json
import os
from pathlib import Path
import re
import sys

DECISIONS_FILE = "DECISIONS.md"
PROGRESS_FILE = "PROGRESS.md"
PROGRESS_ARCHIVE_FILE = "PROGRESS-archive.md"
INDEX_SECTION = "## Индекс"
PITFALLS_SECTION = "## Грабли"
PITFALLS_FULL_SECTION = "## Грабли — полные разборы"
DECISION_PREFIX = "D-"

# Тело решения — заголовок второго уровня с номером, строка индекса — тот же
# номер с начала строки. Обе формы заданы шапкой файла решений.
DECISION_BODY_RE = r"^## " + re.escape(DECISION_PREFIX) + r"\d+"
DECISION_INDEX_RE = r"^" + re.escape(DECISION_PREFIX) + r"\d+"
# Строка грабли начинается с даты в формате YYYY-MM-DD (шапка файла прогресса).
PITFALL_ROW_RE = r"^\d{4}-\d{2}-\d{2}"


def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read().split('\n')
    except OSError:
        return None


def decisions(root):
    L = read(os.path.join(root, DECISIONS_FILE))
    if L is None:
        return None
    bodies = sum(1 for l in L if re.match(DECISION_BODY_RE, l))
    rows = inside = 0
    for l in L:
        if l.startswith(INDEX_SECTION):
            inside = 1
            continue
        if inside and re.match(DECISION_BODY_RE, l):
            break
        if inside and re.match(DECISION_INDEX_RE, l):
            rows += 1
    return rows, bodies


def rakes(root):
    L = read(os.path.join(root, PROGRESS_FILE))
    A = read(os.path.join(root, PROGRESS_ARCHIVE_FILE))
    if L is None or A is None:
        return None
    rows = inside = 0
    for l in L:
        if l.startswith(PITFALLS_SECTION):
            inside = 1
            continue
        if inside and l.startswith('## '):
            break
        if inside and re.match(PITFALL_ROW_RE, l):
            rows += 1
    full = inside = 0
    for l in A:
        if l.startswith(PITFALLS_FULL_SECTION):
            inside = 1
            continue
        if inside and l.startswith('## '):
            break                     # секция кончилась, дальше чужие записи
        if inside and re.match(PITFALL_ROW_RE, l):
            full += 1
    return rows, full


def main():
    hook = sys.argv[1:] == ['--hook']
    if sys.argv[1:] and not hook:
        print(f'Использование: {sys.argv[0]} [--hook]', file=sys.stderr)
        return 2
    if hook:
        try:
            data = json.load(sys.stdin)
        except ValueError:
            return 0
        if not isinstance(data, dict) or data.get('stop_hook_active'):
            return 0
    root = Path(__file__).resolve().parents[1]

    bad = []
    for name in (DECISIONS_FILE, PROGRESS_FILE, PROGRESS_ARCHIVE_FILE):
        if not (root / name).is_file():
            bad.append(f'Отсутствует файл состояния: {name}')
    d = decisions(root)
    if d and d[0] != d[1]:
        bad.append(f"{DECISIONS_FILE}: в `{INDEX_SECTION}` {d[0]} строк, а решений в файле "
                   f"{d[1]}. Сверь индекс с телами решений.")
    r = rakes(root)
    if r and r[0] != r[1]:
        bad.append(f"Грабли: в `{PROGRESS_FILE}` {r[0]} строк индекса, полных разборов "
                   f"в `{PROGRESS_ARCHIVE_FILE}` {r[1]}. Сверь индекс с полными разборами.")
    if not bad:
        return 0

    reason = "Проверь файлы состояния.\n" + "\n".join(bad)
    if hook:
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
        return 0
    print(reason, file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
