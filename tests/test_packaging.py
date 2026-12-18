import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

import app
import engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from offline import build as offline
from release import build


def test_portable_has_no_runtime_dependencies():
    page = offline()
    assert 'src="/' not in page and "window.ARCHIVE=" in page
    assert all(
        d["sha256"] in page for d in [*engine.DOCS.values(), *engine.CALENDARS.values()]
    )
    assert "session.rows.push" in page
    assert len(page.encode()) < 65536


def test_artifact_allowlist_and_secrets(tmp_path):
    deps = tmp_path / "deps"
    (deps / "cedarpy").mkdir(parents=True)
    (deps / "cedarpy/_internal.cpython-312-x86_64-linux-gnu.so").touch()
    out = tmp_path / "release.zip"
    build(deps, out)
    with ZipFile(out) as package:
        assert b"CodeUri: lambda.zip" in package.read("template.yaml")
        package.extract("lambda.zip", tmp_path)
    with ZipFile(tmp_path / "lambda.zip") as archive:
        assert "local.py" not in archive.namelist()
        for asset, _ in app.STATIC.values():
            assert (
                archive.read("web/" + asset)
                == (engine.BASE / "web" / asset).read_bytes()
            )
    (deps / "botocore").mkdir()
    (deps / "botocore/cacert.pem").write_text("-----BEGIN PRIVATE KEY-----")
    with pytest.raises(ValueError):
        build(deps, out)
