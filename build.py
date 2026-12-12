"""Сборка приложения «Легенды Пармы» для любой ОС одним скриптом.

Запуск из корня проекта:  python build.py
Результат в папке release/:
  Windows — release/legends_parma/ (папка с legends_parma.exe) и, если установлен Inno Setup,
            release/legends_parma_setup.exe;
  Linux   — release/legends-parma_<версия>_amd64.deb (нужен dpkg-deb);
  macOS и прочие — release/legends-parma_<версия>.zip (папка приложения).
Нужны Python 3.11–3.13 с requirements.txt и PyInstaller (pip install pyinstaller).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
BUILD = PROJECT / "build"
RELEASE = PROJECT / "release"
APP = "legends_parma"
PKG = "legends-parma"

def driver_binary_modules() -> list[str]:
    """Бинарные модули установленного драйвера БД (имена файлов верхнего уровня в его пакете).
    Приложение работает на чистом Python, поэтому такие модули в сборку не входят; список берётся из пакета."""
    import importlib.metadata as md
    try:
        files = md.files("mysql-connector-python") or []
    except md.PackageNotFoundError:
        return []
    names = []
    for f in files:
        path = str(f)
        if "/" not in path and path.endswith((".so", ".pyd")):
            names.append(path.split(".")[0])
    return names


# Что не нужно приложению (экономия размера); одинаково для всех ОС.
EXCLUDES = driver_binary_modules() + [
    "tkinter", "scipy", "pandas", "llvmlite", "jedi", "IPython",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtMultimedia", "PySide6.QtPdf",
    "PySide6.Qt3DCore", "PySide6.QtDataVisualization", "PySide6.QtNetworkAuth",
]


def app_version() -> str:
    text = (PROJECT / "config.py").read_text(encoding="utf-8")
    match = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', text, re.M)
    if not match:
        raise SystemExit("В config.py не найдена APP_VERSION")
    return match.group(1)


def run(args: list[str]) -> None:
    print("+", " ".join(str(a) for a in args), flush=True)
    subprocess.run([str(a) for a in args], check=True, cwd=PROJECT)


def pyinstaller() -> Path:
    shutil.rmtree(BUILD, ignore_errors=True)
    sep = os.pathsep  # ';' на Windows, ':' в остальных ОС — PyInstaller принимает оба формата
    args = [sys.executable, "-m", "PyInstaller", "--clean", "--noconfirm", "--onedir", "--name", APP,
            "--add-data", f"{PROJECT / '.env.example'}{sep}.",
            "--add-data", f"{PROJECT / 'icons'}{sep}icons",
            "--collect-submodules", "mysql.connector",   # чистый Python-драйвер (locales и т.п.)
            "--collect-submodules", "argon2",              # шифрование бэкапов (Argon2id)
            "--collect-binaries", "_argon2_cffi_bindings",  # нативная часть argon2-cffi (_ffi)
            "--distpath", str(BUILD / "dist"), "--workpath", str(BUILD / "work"),
            "--specpath", str(BUILD)]
    if sys.platform == "win32":
        args.append("--windowed")      # без консольного окна
    else:
        args.append("--strip")         # меньше размер на Linux и macOS
    for name in EXCLUDES:
        args += ["--exclude-module", name]
    ico = PROJECT / "icons" / "logo.ico"
    if sys.platform == "win32" and ico.is_file():
        args += ["--icon", str(ico)]
    args.append(str(PROJECT / "main.py"))
    run(args)
    app_dir = BUILD / "dist" / APP
    exe = app_dir / (APP + (".exe" if sys.platform == "win32" else ""))
    if not exe.is_file():
        raise SystemExit(f"PyInstaller не создал {exe}")
    # Переводы Qt нужны только для русского и английского интерфейса.
    for qm in app_dir.rglob("*.qm"):
        if qm.parent.name == "translations" and not (qm.name.endswith("_ru.qm") or qm.name.endswith("_en.qm")):
            qm.unlink()
    return app_dir


def package_windows(app_dir: Path, version: str) -> None:
    target = RELEASE / APP
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(app_dir, target, symlinks=True)  # симлинки Qt сохраняем, иначе библиотеки дублируются
    print(f"Папка приложения: {target}")
    iscc = shutil.which("ISCC") or next(
        (p for p in (r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe", r"C:\Program Files\Inno Setup 6\ISCC.exe")
         if Path(p).is_file()), None)
    if iscc:
        run([iscc, PROJECT / "installer" / "windows" / "legends_parma.iss"])
    else:
        print("Inno Setup (ISCC.exe) не найден: установщик не собран, папка release/legends_parma готова.")


def package_linux(app_dir: Path, version: str) -> None:
    if shutil.which("dpkg-deb") is None:
        raise SystemExit("Нужен dpkg-deb (пакет dpkg)")
    root = BUILD / "pkg"
    shutil.rmtree(root, ignore_errors=True)
    (root / "DEBIAN").mkdir(parents=True)
    opt = root / "opt" / PKG
    shutil.copytree(app_dir, opt, symlinks=True)  # симлинки Qt сохраняем, иначе библиотеки дублируются
    (root / "usr" / "bin").mkdir(parents=True)
    launcher = root / "usr" / "bin" / PKG
    launcher.write_text(f"#!/bin/sh\nexec /opt/{PKG}/{APP} \"$@\"\n", encoding="utf-8")
    launcher.chmod(0o755)
    apps = root / "usr" / "share" / "applications"
    apps.mkdir(parents=True)
    (apps / f"{PKG}.desktop").write_text(
        "[Desktop Entry]\nType=Application\nName=Легенды Пармы\nName[en]=Legends Parma\n"
        "Comment=Маршруты, туры и справочник объектов\nExec=" + PKG + f"\nIcon={PKG}\nTerminal=false\n"
        "Categories=Education;Office;\n", encoding="utf-8")
    pixmaps = root / "usr" / "share" / "pixmaps"
    pixmaps.mkdir(parents=True)
    shutil.copyfile(PROJECT / "icons" / "logo.png", pixmaps / f"{PKG}.png")
    (root / "DEBIAN" / "control").write_text(
        f"Package: {PKG}\nVersion: {version}\nSection: education\nPriority: optional\nArchitecture: amd64\n"
        "Maintainer: Легенды Пармы (локальная сборка)\n"
        "Depends: libgl1, libegl1, libxkbcommon0, libdbus-1-3, libfontconfig1, libxcb-cursor0\n"
        "Description: Настольное приложение «Легенды Пармы»\n"
        " Каталог маршрутов и туров с данными MySQL и локальным кешем внешних API.\n", encoding="utf-8")
    out = RELEASE / f"{PKG}_{version}_amd64.deb"
    run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", root, out])


def package_zip(app_dir: Path, version: str) -> None:
    base = RELEASE / f"{PKG}_{version}"
    shutil.make_archive(str(base), "zip", root_dir=app_dir.parent, base_dir=app_dir.name)
    print(f"Архив: {base}.zip")


def main() -> int:
    version = app_version()
    RELEASE.mkdir(exist_ok=True)
    app_dir = pyinstaller()
    if sys.platform == "win32":
        package_windows(app_dir, version)
    elif sys.platform.startswith("linux"):
        package_linux(app_dir, version)
    else:
        package_zip(app_dir, version)
    print("Готово.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
