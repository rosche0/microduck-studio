"""Apply Windows' high-performance GPU profile to this Studio installation."""

from pathlib import Path
import sys
import winreg


KEY = r"Software\Microsoft\DirectX\UserGpuPreferences"
ROOT = Path(__file__).resolve().parents[1]


def configured_executables() -> list[Path]:
    executables = set()
    for path in (Path(sys.executable), Path(sys._base_executable)):
        # A venv redirector and its host can have separate application profiles.
        for directory in (path.parent, path.resolve().parent):
            if directory.is_relative_to(ROOT):
                executables.update(directory / name for name in ("python.exe", "pythonw.exe"))
    return sorted(path for path in executables if path.is_file())


def main() -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
        for path in configured_executables():
            try:
                current, _ = winreg.QueryValueEx(key, str(path))
            except FileNotFoundError:
                current = ""
            options = [option for option in current.split(";")
                       if option and not option.lower().startswith("gpupreference=")]
            updated = ";".join(["GpuPreference=2", *options]) + ";"
            if updated != current:
                winreg.SetValueEx(key, str(path), 0, winreg.REG_SZ, updated)
                print(f"Prestazioni elevate: {path}")


if __name__ == "__main__":
    main()
