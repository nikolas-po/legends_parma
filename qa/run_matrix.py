"""Запуск матрицы вариантов: уровень изоляции × язык × уровень логов, несколько кругов.

Пример:  python qa/run_matrix.py --rounds 2 --out /var/tmp/qa
Каждый вариант идёт в отдельном процессе с собственными переменными окружения и базой legends_qa
(база пересоздаётся из database/schema.sql). Сводка выводится и пишется в <out>/summary.json.
Переменные для MySQL берутся из LP_QA_DB_* (по умолчанию root без пароля на 127.0.0.1:3306).
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISOLATION = ("READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE", "READ UNCOMMITTED")
LANGS = ("ru", "en")
LOGS = ("DEBUG", "INFO", "WARNING")


def variant_env(out: Path, iso: str, log: str) -> dict:
    env = dict(os.environ)
    env.update({
        "LP_DB_NAME": "legends_qa",
        "LP_DB_USER": os.getenv("LP_QA_DB_USER", "root"),
        "LP_DB_PASSWORD": os.getenv("LP_QA_DB_PASSWORD", ""),
        "LP_DB_HOST": os.getenv("LP_QA_DB_HOST", "127.0.0.1"),
        "LP_DB_PORT": os.getenv("LP_QA_DB_PORT", "3306"),
        "LP_ISOLATION_LEVEL": iso,
        "LP_LOG_LEVEL": log,
        "LP_SECRET_KEY_FILE": str(out / "secret.key"),
        "LP_BACKUP_VERIFY_USER": os.getenv("LP_QA_DB_USER", "root"),
        "LP_BACKUP_VERIFY_PASSWORD": os.getenv("LP_QA_DB_PASSWORD", ""),
        "QT_QPA_PLATFORM": "offscreen",
        # Изолируем настройки и кеш библиотек от домашнего каталога (там может лежать мусор от прошлых запусков).
        "XDG_CONFIG_HOME": str(out / "xdg-config"),
        "XDG_DATA_HOME": str(out / "xdg-data"),
        "MPLCONFIGDIR": str(out / "mpl"),
        "PYTHONUNBUFFERED": "1",
    })
    env["PATH"] = os.getenv("LP_QA_PATH", "/var/tmp/mysqlenv/bin:/usr/bin:/bin:/usr/local/bin")
    return env


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--first", type=int, default=1, help="номер первого круга (для пакетных запусков)")
    ap.add_argument("--out", default="/var/tmp/qa")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--iso", nargs="*", default=list(ISOLATION))
    ap.add_argument("--langs", nargs="*", default=list(LANGS))
    ap.add_argument("--logs", nargs="*", default=list(LOGS))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    for rnd in range(args.first, args.first + args.rounds):
        for iso, lang, log in itertools.product(args.iso, args.langs, args.logs):
            name = f"round{rnd}_{iso.replace(' ', '')}_{lang}_{log}"
            result_file = out / f"{name}.json"
            started = time.time()
            cmd = [sys.executable, str(ROOT / "qa" / "matrix.py"), "--out", str(result_file),
                   "--round", str(rnd), "--lang", lang]
            try:
                proc = subprocess.run(cmd, cwd=ROOT, env=variant_env(out, iso, log), capture_output=True,
                                      text=True, timeout=args.timeout)
                rc, tail = proc.returncode, (proc.stdout + proc.stderr)[-1500:]
            except subprocess.TimeoutExpired as exc:
                rc, tail = "TIMEOUT", str(exc)[-500:]
            failed = None
            if result_file.exists():
                data = json.loads(result_file.read_text(encoding="utf-8"))
                failed = data["failed"]
                total = data["total"]
            else:
                total = None
            entry = {"variant": name, "rc": rc, "total": total, "failed": failed,
                     "sec": round(time.time() - started, 1), "tail": tail if (rc != 0 or failed) else ""}
            summary.append(entry)
            print(f"{name}: rc={rc} checks={total} failed={failed} ({entry['sec']} c)", flush=True)
            if entry["tail"]:
                print(entry["tail"], flush=True)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [s for s in summary if s["rc"] != 0 or s["failed"]]
    print(f"ВСЕГО вариантов: {len(summary)}, с ошибками: {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
