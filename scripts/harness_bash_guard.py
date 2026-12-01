#!/usr/bin/env python3
"""Отказ на команды, вываливающие большой файл в контекст целиком.

Работает с Bash в Claude Code и Codex, включая команды вывода через
настроенную обёртку-прокси.
"""
import json, os, re, shlex, sys

LIMIT = 50 * 1024
DUMP = {'cat', 'less', 'more', 'bat'}
SKIP_EXT = {'.png', '.pdf', '.zip', '.whl'}
# Обёртка, переписывающая команды вывода (`<обёртка> <подкоманда> <файл>`).
# Прокси в проекте нет — оставить обе строки пустыми, ветка выключится.
PROXY_CMD = ""
PROXY_READ_SUBCOMMAND = ""
HEREDOC = re.compile(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?")


def strip_heredocs(cmd):
    """Тело heredoc — это данные, а не команды: `cat` внутри скрипта не считается."""
    out, lines, i = [], cmd.split('\n'), 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        m = HEREDOC.search(line)
        i += 1
        if m:
            delim = m.group(1)
            while i < len(lines) and lines[i].strip() != delim:
                i += 1
            i += 1
    return '\n'.join(out)


def statements(cmd):
    for part in re.split(r';|&&|\|\||\n', cmd):
        part = part.strip()
        if part:
            yield part


def offenders(stmt, cwd):
    # пайп означает потребителя, редирект — что вывод уходит в файл, не в контекст
    if '|' in stmt or '>' in stmt:
        return []
    try:
        tok = shlex.split(stmt)
    except ValueError:
        return []
    if not tok:
        return []
    name = os.path.basename(tok[0])
    args = tok[1:]
    if PROXY_CMD and name == PROXY_CMD and args[:1] == [PROXY_READ_SUBCOMMAND]:
        args = args[1:]
    elif name == 'tail' and not re.search(r'-n\s*\+', stmt):
        return []                      # tail без `-n +N` ограничен по умолчанию
    elif name == 'tail':
        pass
    elif name not in DUMP:
        return []
    bad = []
    for a in args:
        if a.startswith('-'):
            continue
        p = a if os.path.isabs(a) else os.path.join(cwd, a)
        if os.path.splitext(p)[1].lower() in SKIP_EXT:
            continue
        try:
            size = os.path.getsize(p)
        except OSError:
            continue
        if size > LIMIT:
            bad.append((a, size))
    return bad


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return
    if not isinstance(data, dict) or data.get('tool_name') != 'Bash':
        return
    tool_input = data.get('tool_input')
    if not isinstance(tool_input, dict) or not isinstance(tool_input.get('command'), str):
        return
    cmd = tool_input['command']
    cwd = data.get('cwd') or os.getcwd()
    if workdir := tool_input.get('workdir'):
        cwd = os.path.join(cwd, workdir)
    bad = []
    for stmt in statements(strip_heredocs(cmd)):
        bad += offenders(stmt, cwd)
    if not bad:
        return
    who = ', '.join(f'{n} — {s // 1024} KB' for n, s in bad)
    print(json.dumps({'hookSpecificOutput': {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': (
            f'Команда вываливает файл целиком: {who}. Он разбавит контекст на весь '
            'остаток сессии, и цена тут не в токенах, а в точности: нужный факт '
            'среди лишнего находится хуже. Возьми нужное место: grep по слову, '
            'затем sed -n "N,Mp", либо добавь пайп в head/tail. Оглавление — '
            'grep -n "^#" <путь>. Нужен весь файл в работу — перенаправь в файл, '
            'а не в контекст.')}},
        ensure_ascii=False))


main()
