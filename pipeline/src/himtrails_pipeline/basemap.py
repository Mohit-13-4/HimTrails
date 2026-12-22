"""Cut a Himachal Pradesh basemap out of Protomaps' daily world map.

Uses Protomaps' `pmtiles` tool, which downloads only the parts of the 140 GB world file it needs.
"""

import argparse
import hashlib
import io
import platform
import stat
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import requests

from himtrails_pipeline.osm import USER_AGENT

BUILDS_URL = "https://build-metadata.protomaps.dev/builds.json"
BUILDS_BASE = "https://build.protomaps.com"

# The tool is pinned, and each download checked against its SHA-256, because we run it.
TOOL_VERSION = "1.31.2"
TOOL_RELEASES = f"https://github.com/protomaps/go-pmtiles/releases/download/v{TOOL_VERSION}"
TOOL_DOWNLOADS = {
    ("Windows", "x86_64"): (
        "go-pmtiles_1.31.2_Windows_x86_64.zip",
        "a658baa4d7e55020aef6ca17bd9ff9faa1582671266b36f58c52db0ac8e785a1",
    ),
    ("Windows", "arm64"): (
        "go-pmtiles_1.31.2_Windows_arm64.zip",
        "8780a17453c63af757917a694cbbb50b943db89cc3f1b07e6fd62c1ff8e6963b",
    ),
    ("Linux", "x86_64"): (
        "go-pmtiles_1.31.2_Linux_x86_64.tar.gz",
        "3ed7dbf4ec2e6dfe5e25b6f70d1ffc932729f93c86db353bf514dd71010a312f",
    ),
    ("Linux", "arm64"): (
        "go-pmtiles_1.31.2_Linux_arm64.tar.gz",
        "f8bd47e7ea866863489cad588fbaf2f31f42e5821f7a03f009b3769f05801cb1",
    ),
    ("Darwin", "x86_64"): (
        "go-pmtiles-1.31.2_Darwin_x86_64.zip",
        "1f0dc02eee6c58312dd6c509faee1b5c32f0596568af1bf51f1b034e7a88a65b",
    ),
    ("Darwin", "arm64"): (
        "go-pmtiles-1.31.2_Darwin_arm64.zip",
        "40528f7f616fcbf91207cd48c8fc023d213f6d86c0cbf1f748732803d1880f3d",
    ),
}
MACHINES = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}

# The state's bounds plus about 20 km on each side, for trails that cross the boundary
BBOX = (75.4, 30.2, 79.2, 33.4)  # west, south, east, north


def tool_download(system: str, machine: str) -> tuple[str, str]:
    """(file name, SHA-256) of the pmtiles release for this platform."""
    key = (system, MACHINES.get(machine.lower(), machine))
    if key not in TOOL_DOWNLOADS:
        raise ValueError(f"No pmtiles download for {system} {machine}; install it by hand")
    return TOOL_DOWNLOADS[key]


def install_tool(folder: Path, system: str | None = None, machine: str | None = None) -> Path:
    """Path to the pmtiles tool, downloading and checking it the first time."""
    system = system or platform.system()
    name = "pmtiles.exe" if system == "Windows" else "pmtiles"
    path = folder / f"pmtiles-{TOOL_VERSION}" / name
    if path.exists():
        return path

    file_name, expected = tool_download(system, machine or platform.machine())
    print(f"Downloading {file_name}")
    response = requests.get(
        f"{TOOL_RELEASES}/{file_name}", headers={"User-Agent": USER_AGENT}, timeout=120
    )
    response.raise_for_status()
    if hashlib.sha256(response.content).hexdigest() != expected:
        raise ValueError(f"{file_name} does not match its known checksum; not running it")

    if file_name.endswith(".zip"):
        binary = zipfile.ZipFile(io.BytesIO(response.content)).read(name)
    else:
        with tarfile.open(fileobj=io.BytesIO(response.content)) as archive:
            binary = archive.extractfile(name).read()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(binary)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def latest_build() -> str:
    """Name of the newest daily world map, such as 20261221.pmtiles."""
    response = requests.get(BUILDS_URL, headers={"User-Agent": USER_AGENT}, timeout=60)
    response.raise_for_status()
    return max(build["key"] for build in response.json())


def extract(tool: Path, build: str, output: Path, maxzoom: int) -> None:
    """Extract the area to `output`, replacing it only once the extract has succeeded."""
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f"{output.stem}.part.pmtiles")
    subprocess.run(
        [
            str(tool),
            "extract",
            f"{BUILDS_BASE}/{build}",
            str(partial),
            f"--bbox={','.join(map(str, BBOX))}",
            f"--maxzoom={maxzoom}",
        ],
        check=True,
    )
    partial.replace(output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="himtrails-basemap", description=__doc__)
    parser.add_argument("--build", help="world map to use, e.g. 20261221.pmtiles (default: newest)")
    parser.add_argument(
        "--maxzoom",
        type=int,
        default=14,
        choices=range(10, 16),
        metavar="10-15",
        help="most detailed zoom level (default 14, about 80 MB; 15 is about 140 MB)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("web/public/basemap/himachal.pmtiles"),
        help="where to write the basemap (default: web/public/basemap/himachal.pmtiles)",
    )
    parser.add_argument(
        "--tools-dir", type=Path, default=Path("data/raw/tools"), help="where to keep pmtiles"
    )
    args = parser.parse_args(argv)

    try:
        tool = install_tool(args.tools_dir)
        build = args.build or latest_build()
        print(f"Extracting Himachal Pradesh from Protomaps build {build}")
        extract(tool, build, args.output, args.maxzoom)
    except (requests.RequestException, subprocess.CalledProcessError, OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(f"Wrote {args.output} from Protomaps build {build}")
    return 0
