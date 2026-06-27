import io
import json
import zipfile
from pathlib import Path


RUNTIME_ROOT = Path(__file__).resolve().parents[3] / "desktop_runtime"


def build_package(avatar, version, override_config=None):
    """Build the downloadable zip.

    override_config — if given, this dict is written to config.json instead
    of version.config.  Used by the download route to patch old DB records
    that were saved before the behavior/palette fix landed.
    """
    config_to_ship = override_config if override_config is not None else version.config

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("config.json", json.dumps(config_to_ship, indent=2))
        archive.writestr(
            "assets/README.txt",
            "Generated sprite sheets belong here. MVP runtime uses procedural pixel drawing.\n",
        )
        for file_path in RUNTIME_ROOT.rglob("*"):
            if file_path.is_file() and "__pycache__" not in file_path.parts:
                archive.write(file_path, f"runtime/{file_path.relative_to(RUNTIME_ROOT).as_posix()}")
        launcher_src = (
            "import sys, os\n"
            "ROOT = os.path.dirname(os.path.abspath(__file__))\n"
            "if ROOT not in sys.path:\n"
            "    sys.path.insert(0, ROOT)\n"
            "from runtime.companion import main\n"
            "if __name__ == '__main__':\n"
            "    main()\n"
        )
        archive.writestr("launcher.py", launcher_src)
    buffer.seek(0)
    return buffer
