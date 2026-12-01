"""Stage committed app sources and a relocatable Windows runtime, then archive them."""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import yaml
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZipFile

REPO = Path(__file__).resolve().parents[1]
FONT_BASE = "https://raw.githubusercontent.com/google/fonts/66a36c8c94b1a5d992ee4e7f392fccfe4945767c/ofl/notosansjp/"
FONT_FILES = {
    "NotoSansJP.ttf": ("NotoSansJP%5Bwght%5D.ttf", "c2f3b4d463500a2ddcd3849cded1fceeb9fd6d1c32e6cbecd568453ba50fc68f"),
    "OFL.txt": ("OFL.txt", "1c05c68c34f9708415aada51f17e1b0092d2cea709bf4a94cd38114f9e73d7d9"),
}
APP_FILES = [
    "LICENSE", "README.md", "config.yaml", "version", "configure.py", "main.py",
    "theme-editor.py", "weact_device_setting.py", "image_scaler_tool.py", "image_gif2png_scaler_tool.py",
    "System Monitor Configure.bat", "System Monitor Configure Debug.bat", "System Monitor Main.bat",
    "set_path.bat", "library", "res/configs", "res/icons", "res/backgrounds",
    "res/themes/NowPlayingLyrics", "res/language", "res/tk_themes", "res/fonts/roboto-mono",
    "packaging",
]


def build(work, output, source_archive):
    root = work / "WADFS-35"
    source = source_archive or work / "source.zip"
    if not source_archive:
        subprocess.run(["git", "-C", str(REPO), "archive", "--format=zip", "-o", str(source),
                        "HEAD", "--", *APP_FILES], check=True)
    with ZipFile(source) as archive:
        for name in archive.namelist():
            if name in APP_FILES or any(name.startswith(item + "/") for item in APP_FILES):
                archive.extract(name, root)
    if not (root / "configure.py").is_file():
        raise ValueError("Expected a git archive with configure.py at its root")
    font_dir = root / "res/fonts/NotoSansJP"
    font_dir.mkdir()
    for filename, (resource, digest) in FONT_FILES.items():
        with urlopen(FONT_BASE + resource, timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected font resource digest for {filename}")
        (font_dir / filename).write_bytes(data)
    for path in (root / "res").rglob("*.yaml"):
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"(?m)^([ \t]*FONT:[ \t]+)([^\s#]+)",
                      lambda m: m[0] if m[2].startswith(("roboto-mono/", "roboto-mono\\")) else
                      m[1] + "NotoSansJP/NotoSansJP.ttf", text)
        yaml.safe_load(text)
        path.write_text(text, encoding="utf-8")
    inventory = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}
    (root / "dependencies.json").write_text(json.dumps(inventory, sort_keys=True, indent=2), encoding="utf-8")
    runtime = work / "python"
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = work / "portable.zip"
    with ZipFile(tmp, "w", ZIP_DEFLATED, compresslevel=4) as archive:
        for path in root.rglob("*"):
            if path.is_file():
                archive.write(path, "WADFS-35/" + path.relative_to(root).as_posix())
        for path in runtime.rglob("*"):
            rel = path.relative_to(runtime)
            if rel.as_posix().startswith(("Lib/site-packages/future/backports/test/",
                                         "Lib/site-packages/numpy/random/tests/")):
                continue
            if (not path.is_file() or rel.parts[0].lower() == "scripts" or "__pycache__" in rel.parts
                    or path.suffix.lower() in {".pdb", ".pyc", ".pyo"}):
                continue
            archive.write(path, "WADFS-35/Python/" + rel.as_posix())
        for original, alias in (("python.exe", "WeActStudioSystemMonitor.exe"),
                                ("pythonw.exe", "WeActStudioSystemMonitor_w.exe")):
            archive.write(runtime / original, "WADFS-35/Python/" + alias)
    with ZipFile(tmp) as archive:
        if archive.testzip() is not None:
            raise ValueError("Archive CRC validation failed")
    staged_output = output.with_suffix(".building.zip")
    shutil.copyfile(tmp, staged_output)
    staged_output.replace(output)
    print(output)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
