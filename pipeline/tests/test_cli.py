import shutil

from conftest import SAMPLE

from himtrails_pipeline import cli


def test_dry_run_reports_without_touching_the_database(tmp_path, monkeypatch, capsys):
    shutil.copy(SAMPLE, tmp_path / "jakhu.json")
    monkeypatch.setattr(cli.db, "connect", lambda: 1 / 0)
    assert cli.main(["jakhu", "--dry-run", "--raw-dir", str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert "Segments:" in output
    assert "Dry run" in output


def test_download_failure_exits_with_an_error(tmp_path, monkeypatch, capsys):
    def fail(query):
        raise cli.osm.OverpassError("server busy")

    monkeypatch.setattr(cli.osm, "fetch", fail)
    assert cli.main(["jakhu", "--raw-dir", str(tmp_path)]) == 1
    assert "server busy" in capsys.readouterr().err
