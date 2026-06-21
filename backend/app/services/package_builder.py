import io
import json
import zipfile
from pathlib import Path


RUNTIME_ROOT = Path(__file__).resolve().parents[3] / "desktop_runtime"


def build_package(avatar, version):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("config.json", json.dumps(version.config, indent=2))
        archive.writestr("assets/README.txt", "Generated sprite sheets belong here. MVP runtime uses procedural pixel drawing.\n")
        for file_path in RUNTIME_ROOT.rglob("*"):
            if file_path.is_file() and "__pycache__" not in file_path.parts:
                archive.write(file_path, f"runtime/{file_path.relative_to(RUNTIME_ROOT).as_posix()}")
        archive.writestr(
            "launcher.py",
            "from runtime.companion import main\n\nif __name__ == '__main__':\n    main()\n",
        )
    buffer.seek(0)
    return buffer
