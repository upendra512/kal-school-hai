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


def test_reproducible_package_and_manifest(tmp_path):
    import os
    from deploy_release import verify_release

    deps = tmp_path / "deps"
    (deps / "cedarpy").mkdir(parents=True)
    binary = deps / "cedarpy/_internal.cpython-312-x86_64-linux-gnu.so"
    binary.write_bytes(b"synthetic")
    first, second = tmp_path / "first.zip", tmp_path / "second.zip"
    build(deps, first)
    os.utime(binary, (1700000000, 1700000000))
    build(deps, second)
    assert first.read_bytes() == second.read_bytes()
    with ZipFile(first) as package:
        verify_release(package, tmp_path)
        assert package.read("lambda.zip") == (tmp_path / "lambda.zip").read_bytes()


@pytest.mark.parametrize("fault", ["unlisted", "missing-pin", "duplicate-pin", "changed", "missing-member"])
def test_manifest_rejects_corruption_and_ambiguity(tmp_path, fault):
    from deploy_release import verify_release

    deps = tmp_path / "deps"
    (deps / "cedarpy").mkdir(parents=True)
    (deps / "cedarpy/_internal.cpython-312-x86_64-linux-gnu.so").write_bytes(b"synthetic")
    valid, invalid = tmp_path / "valid.zip", tmp_path / "invalid.zip"
    build(deps, valid)
    with ZipFile(valid) as source:
        parts = {name: source.read(name) for name in source.namelist()}
    if fault == "unlisted":
        parts["unexpected.py"] = b"unlisted"
    elif fault == "missing-pin":
        parts["SHA256SUMS"] = b"\n".join(parts["SHA256SUMS"].splitlines()[1:])
    elif fault == "duplicate-pin":
        parts["SHA256SUMS"] += parts["SHA256SUMS"].splitlines()[0] + b"\n"
    elif fault == "changed":
        parts["DEPLOY.md"] += b"changed"
    elif fault == "missing-member":
        parts.pop("tools/reviewer.py")
    with ZipFile(invalid, "w") as target:
        for name, body in parts.items():
            target.writestr(name, body)
    with ZipFile(invalid) as package, pytest.raises(ValueError):
        verify_release(package, tmp_path)
