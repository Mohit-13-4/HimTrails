import hashlib
import io
import tarfile
import zipfile

import pytest

from himtrails_pipeline import basemap


class FakeResponse:
    def __init__(self, content=b"", data=None):
        self.content = content
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def zipped(name, content):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, content)
    return buffer.getvalue()


def tarred(name, content):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        info = tarfile.TarInfo(name)
        info.size = len(content)
        archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("Windows", "AMD64", "go-pmtiles_1.31.2_Windows_x86_64.zip"),
        ("Linux", "aarch64", "go-pmtiles_1.31.2_Linux_arm64.tar.gz"),
        ("Darwin", "arm64", "go-pmtiles-1.31.2_Darwin_arm64.zip"),
    ],
)
def test_tool_download_for_each_platform(system, machine, expected):
    assert basemap.tool_download(system, machine)[0] == expected


def test_unsupported_platform():
    with pytest.raises(ValueError, match="install it by hand"):
        basemap.tool_download("FreeBSD", "riscv64")


@pytest.fixture
def release(monkeypatch):
    """Serve `archive` as the release file for (system, x86_64); returns the requested URLs."""

    def serve(system, archive, checksum=None):
        file_name, _ = basemap.TOOL_DOWNLOADS[system, "x86_64"]
        checksum = checksum or hashlib.sha256(archive).hexdigest()
        monkeypatch.setitem(basemap.TOOL_DOWNLOADS, (system, "x86_64"), (file_name, checksum))
        requested = []

        def get(url, **kwargs):
            requested.append(url)
            return FakeResponse(archive)

        monkeypatch.setattr(basemap.requests, "get", get)
        return requested

    return serve


def test_install_tool_from_zip_once(release, tmp_path):
    requested = release("Windows", zipped("pmtiles.exe", b"binary"))
    path = basemap.install_tool(tmp_path, "Windows", "AMD64")
    assert path == tmp_path / "pmtiles-1.31.2" / "pmtiles.exe"
    assert path.read_bytes() == b"binary"
    assert basemap.install_tool(tmp_path, "Windows", "AMD64") == path
    assert len(requested) == 1
    assert requested[0].endswith("/v1.31.2/go-pmtiles_1.31.2_Windows_x86_64.zip")


def test_install_tool_from_tar(release, tmp_path):
    release("Linux", tarred("pmtiles", b"linux binary"))
    path = basemap.install_tool(tmp_path, "Linux", "x86_64")
    assert path.name == "pmtiles"
    assert path.read_bytes() == b"linux binary"


def test_install_tool_refuses_a_changed_download(release, tmp_path):
    release("Windows", zipped("pmtiles.exe", b"tampered"), checksum="0" * 64)
    with pytest.raises(ValueError, match="checksum"):
        basemap.install_tool(tmp_path, "Windows", "AMD64")
    assert not list(tmp_path.rglob("pmtiles*.exe"))


def test_latest_build(monkeypatch):
    builds = [{"key": "20261220.pmtiles"}, {"key": "20261221.pmtiles"}, {"key": "20261219.pmtiles"}]
    monkeypatch.setattr(basemap.requests, "get", lambda url, **kwargs: FakeResponse(data=builds))
    assert basemap.latest_build() == "20261221.pmtiles"


def test_extract_replaces_output_only_on_success(monkeypatch, tmp_path):
    output = tmp_path / "public" / "himachal.pmtiles"
    calls = []

    def run(command, check):
        calls.append(command)
        (output.parent / "himachal.part.pmtiles").write_bytes(b"tiles")

    monkeypatch.setattr(basemap.subprocess, "run", run)
    basemap.extract(tmp_path / "pmtiles", "20261221.pmtiles", output, maxzoom=14)
    assert output.read_bytes() == b"tiles"
    command = calls[0]
    assert command[1:3] == ["extract", "https://build.protomaps.com/20261221.pmtiles"]
    assert "--bbox=75.4,30.2,79.2,33.4" in command
    assert "--maxzoom=14" in command
    assert not (output.parent / "himachal.part.pmtiles").exists()
