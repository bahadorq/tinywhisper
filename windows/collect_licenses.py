"""Stage notices and record the Windows bundle before Inno Setup runs."""

import argparse
import hashlib
from importlib.metadata import distribution
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
STATIC = ("TinyASR", "Silero-VAD", "Whisper", "PortAudio", "Tcl", "Tk",
          "OpenSSL", "libffi", "zlib")


def copy(source: Path, target: Path):
    if not source.is_file() or not source.stat().st_size:
        raise FileNotFoundError(f"Missing or empty license input: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def collect_wheel(name: str, target: Path) -> str:
    package = distribution(name)
    found = False
    for item in package.files or ():
        if ".." in item.parts:
            continue
        if item.parts[0].endswith(".dist-info"):
            relative = Path(*item.parts[1:])
            if relative.parts[0] == "licenses":
                relative = relative.relative_to("licenses")
            elif not item.name.lower().startswith(("license", "copying", "notice")):
                continue
            copy(Path(item.locate()), target / relative)
            found = True
        elif name == "pystray" and item.parts[0] == "pystray" and item.suffix == ".py":
            copy(Path(item.locate()), target / "source" / item)
    if not found:
        raise FileNotFoundError(f"No license in {name} {package.version}")
    if name == "pystray":
        for required in ("COPYING", "COPYING.LGPL", "source/pystray/_win32.py"):
            if not (target / required).is_file():
                raise FileNotFoundError(target / required)
    return package.version


def collect_node(node: Path, target: Path) -> str:
    version = subprocess.check_output([str(node), "--version"], text=True).strip()
    for filename in ("LICENSE", "LICENSE.txt"):
        local = node.resolve().with_name(filename)
        if local.is_file() and local.read_bytes().startswith(b"Node.js is licensed"):
            copy(local, target)
            return version
    # Some hosted tool caches retain only the executable. Only accept the
    # reviewed text for this exact release if the local license is absent.
    if version != "v22.24.0":
        raise FileNotFoundError(f"Use the official Node.js {version} zip including LICENSE")
    with urlopen(f"https://raw.githubusercontent.com/nodejs/node/{version}/LICENSE", timeout=30) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != "c738ae413cf561f174e34f6961f8ca458aae2369a73640dda6234c629b98bcc4":
        raise ValueError("Unexpected Node.js license digest")
    target.write_bytes(data)
    return version


def collect(dist: Path, node: Path):
    licenses = dist / "licenses"
    for source in (HERE.parent / "LICENSE", HERE.parent / "NOTICE", HERE / "THIRD_PARTY.md"):
        copy(source, dist / source.name)
    for name in STATIC:
        copy(HERE / "licenses" / f"{name}.txt", licenses / f"{name}.txt")
    copy(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python.txt")
    versions = {"Python": platform.python_version(), "Node": collect_node(node, licenses / "Node.txt")}
    requirements = (HERE / "requirements.txt").read_text(encoding="utf-8").splitlines()
    packages = [line.split("==", 1)[0] for line in requirements if "==" in line]
    for name in [*packages, "PyInstaller"]:
        versions[name] = collect_wheel(name, licenses / name)

    files = {}
    inventory = licenses / "inventory.json"
    for path in sorted(dist.rglob("*")):
        if path.is_file() and path != inventory:
            with path.open("rb") as stream:
                files[path.relative_to(dist).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    models = json.loads((HERE.parent / "scripts/models.json").read_text(encoding="utf-8"))
    for asset, digest in models["assets"].items():
        if files.get("engine/assets/" + Path(asset).name) != digest:
            raise ValueError(f"Missing or changed TinyASR asset: {asset}")
    versions["TinyASR"] = models["revision"]
    inventory.write_text(json.dumps({"versions": versions, "sha256": files}, indent=2) + "\n",
                         encoding="utf-8")
    print(f"Recorded {len(files)} staged files in {inventory}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--node", type=Path, required=True)
    args = parser.parse_args()
    collect(args.dist, args.node)
