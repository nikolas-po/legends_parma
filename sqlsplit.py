"""Разбор SQL-текста на отдельные инструкции (для миграций и восстановления дампов).

Поддерживает директиву DELIMITER, строки в кавычках, комментарии -- и /* */.
Исполняемые комментарии MySQL (/*!50003 ... */), которые пишут старые дампы mysqldump, при
executable_comments=True раскрываются в текст инструкции; без этого флага они считаются комментарием.
"""
from __future__ import annotations

import re

_VERSION_PREFIX_RE = re.compile(r"\s*\d{5,6}\s?")


def split_sql_statements(sql: str, executable_comments: bool = False) -> list[str]:
    statements: list[str] = []
    buf: list[str] = []
    delimiter = ";"
    i, n = 0, len(sql)

    while i < n:
        # Директива DELIMITER: только в начале инструкции.
        if (not "".join(buf).strip()) and re.match(r"DELIMITER\s", sql[i:i + 10], re.IGNORECASE):
            m = re.match(r"DELIMITER[ \t]+(\S+)[ \t]*(?:\r?\n|$)", sql[i:], re.IGNORECASE)
            if m:
                delimiter = m.group(1)
                buf = []
                i += m.end()
                continue

        ch = sql[i]

        # Строка в кавычках
        if ch in ("'", '"', "`"):
            j = i + 1
            while j < n:
                if sql[j] == "\\" and ch != "`":
                    j += 2
                    continue
                if sql[j] == ch:
                    if j + 1 < n and sql[j + 1] == ch:  # удвоенная кавычка
                        j += 2
                        continue
                    break
                j += 1
            buf.append(sql[i:j + 1])
            i = j + 1
            continue

        # Однострочный комментарий: "-- " или "--" в конце строки
        if sql.startswith("--", i) and (i + 2 >= n or sql[i + 2] in " \t\r\n"):
            j = sql.find("\n", i)
            i = n if j < 0 else j  # перевод строки обработается дальше
            continue

        # Исполняемый комментарий MySQL: /*!NNNNN текст */
        if executable_comments and sql.startswith("/*!", i):
            j = sql.find("*/", i + 3)
            end = n if j < 0 else j
            body = _VERSION_PREFIX_RE.sub("", sql[i + 3:end], count=1)
            buf.append(" " + body + " ")
            i = n if j < 0 else j + 2
            continue

        # Многострочный комментарий
        if sql.startswith("/*", i):
            j = sql.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue

        # Разделитель инструкции
        if sql.startswith(delimiter, i):
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
            i += len(delimiter)
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements
