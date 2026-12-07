"""Запуск Datalyze desktop; --cli открывает прежнее консольное приложение."""

from pathlib import Path
import subprocess, sys


def main():
    if "--cli" in sys.argv:
        from legacy_cli import MainApplication

        MainApplication()
        return
    exe = Path(__file__).resolve().parent / "dist/win-unpacked/Datalyze.exe"
    if not exe.exists():
        raise SystemExit("Сначала выполните сборку по README.md.")
    subprocess.Popen([str(exe)], cwd=exe.parent)


if __name__ == "__main__":
    main()
