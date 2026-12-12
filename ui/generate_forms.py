"""Генерация Python-модулей интерфейса из исходных файлов Qt Designer.

Источники (правятся только они):
    ui/windows/*.ui        → ui/<имя>_ui.py        (pyside6-uic)
    qrc/login_res.qrc      → login_res_rc.py       (pyside6-rcc)

Запуск из корня проекта:
    python ui/generate_forms.py            пересобрать все файлы
    python ui/generate_forms.py --check    ничего не менять; код выхода 1, если сгенерированные файлы не совпадают

Сгенерированные *_ui.py и login_res_rc.py не редактируются вручную: правки вносятся в .ui и .qrc.
"""
from __future__ import annotations

import argparse
import difflib
import glob
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UI_SOURCES = sorted((ROOT / "ui" / "windows").glob("*.ui"))
QRC_SOURCE = ROOT / "qrc" / "login_res.qrc"


def _find_tool(name: str) -> str:
    """Ищет инструмент PySide6 в PATH и рядом с интерпретатором (Windows: Scripts\\, Linux/macOS: bin/)."""
    found = shutil.which(name)
    if found:
        return found
    for folder in (Path(sys.executable).parent, Path(sys.executable).parent / "Scripts", Path(sys.prefix) / "bin"):
        for candidate in (folder / name, folder / f"{name}.exe"):
            if candidate.exists():
                return str(candidate)
    raise SystemExit(f"Не найден инструмент {name}. Установите PySide6 из requirements.txt.")


def _generate(target_dir: Path) -> dict[str, Path]:
    """Генерирует все файлы в target_dir. Возвращает словарь «имя файла → путь»."""
    uic = _find_tool("pyside6-uic")
    rcc = _find_tool("pyside6-rcc")
    outputs: dict[str, Path] = {}
    for source in UI_SOURCES:
        out = target_dir / f"{source.stem}_ui.py"
        subprocess.run([uic, str(source), "-o", str(out)], check=True)
        outputs[out.name] = out
    rc_out = target_dir / "login_res_rc.py"
    subprocess.run([rcc, "-g", "python", str(QRC_SOURCE), "-o", str(rc_out)], check=True,
                   cwd=str(QRC_SOURCE.parent))
    outputs[rc_out.name] = rc_out
    return outputs


def _destination(name: str) -> Path:
    return ROOT / name if name == "login_res_rc.py" else ROOT / "ui" / name


def build() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        generated = _generate(Path(tmp))
        for name, path in generated.items():
            shutil.copyfile(path, _destination(name))
        print(f"Сгенерировано файлов: {len(generated)}")
    return 0


def check() -> int:
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        generated = _generate(Path(tmp))
        for name, path in generated.items():
            dest = _destination(name)
            if not dest.exists():
                problems.append(f"нет файла {dest.relative_to(ROOT)}")
                continue
            if dest.read_bytes() != path.read_bytes():
                diff = difflib.unified_diff(
                    dest.read_text(encoding="utf-8", errors="replace").splitlines(),
                    path.read_text(encoding="utf-8", errors="replace").splitlines(),
                    lineterm="", n=0,
                )
                preview = "\n".join(list(diff)[:6])
                problems.append(f"не совпадает {dest.relative_to(ROOT)}:\n{preview}")
    known = set(generated)
    for stale in glob.glob(str(ROOT / "ui" / "*_ui.py")):
        if os.path.basename(stale) not in known:
            problems.append(f"лишний файл без .ui-источника: {os.path.relpath(stale, ROOT)}")
    if problems:
        print("\n".join(problems))
        print("Запустите: python ui/generate_forms.py")
        return 1
    print(f"Все {len(generated)} сгенерированных файлов совпадают с исходниками.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="только проверить, ничего не меняя")
    args = parser.parse_args()
    return check() if args.check else build()


if __name__ == "__main__":
    sys.exit(main())
