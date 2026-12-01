#!/usr/bin/env python3
"""Выполняет TASKS.md по одной подтаске в отдельной сессии Codex CLI."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
from datetime import date
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
FILES = ("TASKS.md", "PROGRESS.md", "TASKS-archive.md", "PROGRESS-archive.md")
ROW = re.compile(r"^- \[([ x>!])\] (B\d+\.\d+)  (.+)$", re.M)
EPIC = re.compile(r"^### (B\d+)\. .+$", re.M)


def atomic(path, text):
    tmp = path.with_name(path.name + ".tmp-plan")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def snapshot():
    return {name: (ROOT / name).read_text(encoding="utf-8") for name in FILES}


def recover(journal):
    if journal.exists():
        for name, (old, new) in json.loads(journal.read_text()).items():
            path = ROOT / name
            current = path.read_text()
            if current == new:
                continue
            if current != old:
                raise ValueError(f"Параллельное изменение {name}. Журнал: {journal}")
            atomic(path, new)
        journal.unlink()


def save(before, after, journal):
    if snapshot() != before:
        raise ValueError("Файлы плана изменились во время работы. Сверьте их с журналом.")
    changes = {n: (before[n], after[n]) for n in FILES if before[n] != after[n]}
    atomic(journal, json.dumps(changes, ensure_ascii=False))
    recover(journal)


def section(doc, name):
    match = re.search(r"^## " + re.escape(name) + r"\n(.*?)(?=^## |\Z)", doc, re.M | re.S)
    if not match:
        raise ValueError(f"Отсутствует раздел {name}")
    return match


def body(doc, name):
    return section(doc, name)[1].strip().removesuffix("---").rstrip()


def replace_body(doc, name, content):
    start, end = section(doc, name).span(1)
    separator = "\n---\n\n" if end < len(doc) else ""
    return doc[:start] + "\n" + content.strip() + "\n" + separator + doc[end:]


def next_step(doc):
    backlog = re.findall(r"^- \[([ x>!])\] (B\d+)  ", body(doc, "Backlog"), re.M)
    if not backlog:
        raise ValueError("Backlog пуст")
    active = body(doc, "Active")
    pending = [key for status, key in backlog if status != "x"]
    if not pending:
        if active:
            raise ValueError("Backlog закрыт, но Active непуст")
        return None, None
    epic = pending[0]
    if EPIC.findall(active) != [epic]:
        raise ValueError(f"В Active ожидался один эпик {epic}")
    rows = list(ROW.finditer(active))
    if not rows or any(not row[2].startswith(epic + ".") for row in rows):
        raise ValueError(f"Некорректные подтаски {epic}")
    nonclosed = [row for row in rows if row[1] != "x"]
    return epic, next((r for r in nonclosed if r[1] in "!>"), next(iter(nonclosed), None))


def mark(doc, task, state, note=""):
    active = body(doc, "Active")
    pattern = r"^- \[[ x>!]\] (" + re.escape(task) + r"  .+)(?:\n +(?:Сделано|Дальше):[^\n]*)*"
    active, count = re.subn(pattern, lambda m: f"- [{state}] {m[1]}" + note, active, flags=re.M)
    if count != 1:
        raise ValueError(f"Ожидалась одна строка {task}")
    return replace_body(doc, "Active", active)


def fact(files, epic, text):
    progress = files["PROGRESS.md"]
    files["PROGRESS.md"] = replace_body(progress, epic, body(progress, epic) + "\n" + str(date.today()) + "  " + text)


def advance(files, epic):
    plan = files["TASKS.md"]
    files["TASKS-archive.md"] = files["TASKS-archive.md"].rstrip() + "\n\n" + body(plan, "Active") + "\n"
    backlog = re.sub(r"^- \[[ >]\] " + epic + "  ", "- [x] " + epic + "  ", body(plan, "Backlog"), count=1, flags=re.M)
    plan = replace_body(plan, "Backlog", backlog)
    remaining = re.search(r"^- \[ \] (B\d+)  ", backlog, re.M)
    active = ""
    if remaining:
        new = remaining[1]
        prepared = body(plan, "Подготовленные эпики")
        block = re.search(r"^### " + new + r"\. .*?(?=^### B\d+\. |\Z)", prepared, re.M | re.S)
        if not block:
            raise ValueError(f"Отсутствует подготовленный эпик {new}")
        active = block[0].strip()
        plan = replace_body(plan, "Подготовленные эпики", prepared[:block.start()] + prepared[block.end():])
        progress = files["PROGRESS.md"]
        for old in re.findall(r"^## (B\d+)$", progress, re.M):
            if old != epic:
                match = section(progress, old)
                files["PROGRESS-archive.md"] += f"\n## {old}\n\n{body(progress, old)}\n"
                progress = progress[:match.start()] + progress[match.end():]
        index = section(progress, "Доработки").start()
        files["PROGRESS.md"] = progress[:index] + f"## {new}\n\n---\n\n" + progress[index:]
    files["TASKS.md"] = replace_body(plan, "Active", active)


def run(args, log, env, timeout, prompt=""):
    with log.open("w") as out:
        proc = subprocess.Popen(args, cwd=ROOT, env=env, stdin=subprocess.PIPE,
                                stdout=out, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        try:
            proc.communicate(prompt, timeout=timeout)
        except (KeyboardInterrupt, subprocess.TimeoutExpired) as exc:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            if isinstance(exc, KeyboardInterrupt):
                raise
            out.write("\nИстёк тайм-аут.\n")
            return 124
        return proc.returncode


def do_task(files, epic, row, journal, opts):
    state, task, description = row.groups()
    check = re.search(r'Проверка: `([^`]+)`\.$', description)
    if not check:
        raise ValueError(f"Не найдена команда проверки {task}")
    if state == "!" and not opts.retry_blocked:
        raise ValueError(f"{task} заблокирована. После устранения причины используйте --retry-blocked.")
    directory = journal.parent / task
    directory.mkdir(exist_ok=True)
    env = os.environ.copy()
    checkpoint = body(files["TASKS.md"], "Active")[row.end():].split("\n- [", 1)[0].strip()
    next_note = "Проверить текущие файлы и завершить критерий подтаски."
    if task == "B5.2":
        project_file = directory / "compose-project"
        if not project_file.exists():
            atomic(project_file, "credits-accept-" + uuid4().hex[:12])
        env["ACCEPT_PROJECT"] = project_file.read_text().strip()
        next_note += " ACCEPT_PROJECT=" + env["ACCEPT_PROJECT"]
    note = f"\n        Сделано: журнал работы в {directory}.\n        Дальше: {next_note}"
    current = files.copy()
    current["TASKS.md"] = mark(files["TASKS.md"], task, ">", note)
    save(files, current, journal)

    feedback = checkpoint
    previous_log = directory / "last-failure"
    if previous_log.exists():
        feedback += "\n" + previous_log.read_text()
    schema = directory / "schema.json"
    schema.write_text(json.dumps({"type":"object", "properties":{
        "status":{"type":"string","enum":["ready","blocked"]}, "report":{"type":"string"}},
        "required":["status","report"], "additionalProperties":False}))
    for attempt in range(2):
        prefix = directory / str(time.time_ns())
        answer = prefix.with_suffix(".json")
        worker_log = prefix.with_suffix(".codex.log")
        cmd = ["codex", "-a", "never", "exec", "-s", "workspace-write", "--output-schema", str(schema),
               "-o", str(answer)]
        if opts.model:
            cmd.extend(["--model", opts.model])
        prompt = f"""Выполни только {task} из Active файла TASKS.md в текущем проекте.
{description}
Прочитай AGENTS.md, относящиеся решения и контекст задачи в TASKS.md и PROGRESS.md.
Учитывай уже сделанные изменения после прерывания. Создай требуемые артефакты и тесты.
Статусы, прогресс и архивы записывает внешний скрипт. Не редактируй их или сам скрипт.
Итоговую команду проверки запустит скрипт на хосте. В B5.2 именно он поднимает чистый проект.
Для B5.2 имя чистого проекта: {env.get("ACCEPT_PROJECT", "")}.
Верни ready с кратким результатом и путями либо blocked с причиной, если нужно решение пользователя.
Контекст возобновления и предыдущей проверки: {feedback[-5000:]}
"""
        print(f"{task}: сессия {attempt + 1}, {worker_log}", flush=True)
        code = run(cmd + ["-"], worker_log, env, opts.timeout, prompt)
        if snapshot() != current:
            raise ValueError(f"План изменился в процессе {task}. Проверьте {worker_log}")
        explicit_block = False
        if code or not answer.exists():
            feedback = f"Codex завершился с кодом {code}, см. {worker_log}"
        else:
            result = json.loads(answer.read_text())
            report = " ".join(result["report"].split())
            if result["status"] == "ready":
                log = prefix.with_suffix(".check.log")
                print(f"{task}: проверка, {log}", flush=True)
                verify = check[1]
                if epic in {"B2", "B3", "B4"} and verify.startswith("docker compose run "):
                    verify = "docker compose up -d --wait db && " + verify
                code = run(["bash", "-c", verify], log, env, opts.timeout)
                if code == 0:
                    updated = current.copy()
                    evidence = f"{task} {report} Проверка: `{verify}` (код 0)."
                    if task == "B5.2":
                        evidence += f" Compose-проект: {env['ACCEPT_PROJECT']}."
                    fact(updated, epic, evidence)
                    updated["TASKS.md"] = mark(current["TASKS.md"], task, "x")
                    save(current, updated, journal)
                    previous_log.unlink(missing_ok=True)
                    return
                with log.open("rb") as output:
                    output.seek(max(0, log.stat().st_size - 4000))
                    tail = output.read().decode(errors="replace")
                feedback = f"Проверка завершилась с кодом {code}. {log}\n{tail}"
            else:
                explicit_block = True
                feedback = report
        atomic(previous_log, feedback)
        if explicit_block:
            break
    updated = current.copy()
    reason = " ".join(feedback.split())[:400]
    updated["TASKS.md"] = mark(current["TASKS.md"], task, "!", f"\n        Сделано: {reason}\n        Дальше: {next_note} Подробности: {previous_log}")
    fact(updated, epic, f"{task} заблокирована. {reason} Журнал: {previous_log}")
    save(current, updated, journal)
    raise ValueError(f"{task}: {reason}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="показать следующий шаг без записи и запуска")
    parser.add_argument("--once", action="store_true", help="выполнить одну подтаску")
    parser.add_argument("--retry-blocked", action="store_true", help="повторить заблокированную подтаску")
    parser.add_argument("--model", help="модель для codex exec (по умолчанию из настроек CLI)")
    parser.add_argument("--timeout", type=int, default=3600, help="тайм-аут сессии или проверки в секундах")
    opts = parser.parse_args()
    if opts.timeout <= 0:
        parser.error("--timeout должен быть положительным")
    if opts.dry_run:
        epic, row = next_step((ROOT / "TASKS.md").read_text())
        print(row[0] if row else (f"Закрытие {epic}" if epic else "План завершён"))
        return
    if not shutil.which("codex"):
        raise ValueError("Не найден Codex CLI")
    git_path = subprocess.check_output(["git", "rev-parse", "--git-path", "plan-run"], cwd=ROOT, text=True)
    work = ROOT / git_path.strip()
    work.mkdir(exist_ok=True)
    journal = work / "pending.json"
    with (work / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Для этого проекта уже идёт прогон") from None
        recover(journal)
        ran = False
        while True:
            files = snapshot()
            epic, row = next_step(files["TASKS.md"])
            if not epic:
                print("План завершён.")
                return
            if row is None:
                updated = files.copy()
                advance(updated, epic)
                save(files, updated, journal)
            elif ran and opts.once:
                return
            else:
                do_task(files, epic, row, journal, opts)
                ran = True


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Прервано. Повторный запуск продолжит текущую подтаску.")
    except (OSError, ValueError, subprocess.CalledProcessError) as err:
        sys.exit(str(err))
