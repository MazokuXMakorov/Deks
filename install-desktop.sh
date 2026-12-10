#!/usr/bin/env bash
set -euo pipefail
app_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
python3 - "$app_dir" <<'PY'
import os
from pathlib import Path
import sys
import tempfile

app = Path(sys.argv[1])
if "\n" in str(app) or "\r" in str(app):
    raise SystemExit("Move Deks to a folder whose name fits on one line.")
data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
folder = data / "applications"
folder.mkdir(parents=True, exist_ok=True)
entry = folder / "deks.desktop"

def desktop_string(value):
    return value.replace("\\", "\\\\")

def argument(value):
    value = value.replace("%", "%%")
    return '"' + "".join("\\" + char if char in '\\"$`' else char for char in value) + '"'

command = "bash " + argument(str(app / "start-companion.sh")) + " --chat"
text = (
    "[Desktop Entry]\nType=Application\nName=Deks\n"
    "Comment=Desktop companion with local and configurable chat\n"
    f"Exec={desktop_string(command)}\nIcon={desktop_string(str(app / 'icon.png'))}\n"
    "Terminal=false\nCategories=Utility;\nStartupNotify=true\n"
)
with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=folder, delete=False) as temp:
    temp.write(text)
    temp_path = Path(temp.name)
temp_path.chmod(0o644)
temp_path.replace(entry)
print(f"Installed {entry}. Open Deks from the application menu.")
PY
