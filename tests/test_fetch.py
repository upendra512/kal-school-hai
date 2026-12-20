"""Source integrity checks must not download, mutate, or trust changed files."""

import hashlib
import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fetch

PDF = b"%PDF-1.5\narchived synthetic bytes"


def doc(source="demo"):
    return {
        "id": source,
        "sha256": hashlib.sha256(PDF).hexdigest(),
        "url": "https://example.invalid/demo.pdf",
    }


def test_offline_verify_does_not_call_network_or_write(tmp_path, monkeypatch):
    path = tmp_path / "demo.pdf"
    path.write_bytes(PDF)
    before = path.stat().st_mtime_ns

    def impossible(*args, **kwargs):
        pytest.fail("Offline verification contacted the network")

    monkeypatch.setattr(fetch, "urlopen", impossible)
    assert fetch.verify_sources([doc()], tmp_path, verify_only=True) == [{
        "id": "demo", "sha256": doc()["sha256"],
    }]
    assert path.read_bytes() == PDF and path.stat().st_mtime_ns == before


@pytest.mark.parametrize("raw", [None, b"%PDF-changed", b"not PDF"])
def test_missing_or_changed_local_source_fails(tmp_path, raw):
    path = tmp_path / "demo.pdf"
    if raw is not None:
        path.write_bytes(raw)
    with pytest.raises(ValueError):
        fetch.verify_sources([doc()], tmp_path, verify_only=True)
    assert (path.read_bytes() if path.exists() else None) == raw


def test_bad_download_never_overwrites_good_local_source(tmp_path, monkeypatch):
    path = tmp_path / "demo.pdf"
    path.write_bytes(PDF)
    monkeypatch.setattr(fetch, "urlopen", lambda *a, **kw: io.BytesIO(b"%PDF-wrong"))
    with pytest.raises(ValueError):
        fetch.verify_sources([doc()], tmp_path)
    assert path.read_bytes() == PDF
    assert list(tmp_path.iterdir()) == [path]


def test_verified_download_can_be_offline_verified(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "urlopen", lambda *a, **kw: io.BytesIO(PDF))
    fetch.verify_sources([doc()], tmp_path)
    assert (tmp_path / "demo.pdf").read_bytes() == PDF
    assert len(fetch.verify_sources([doc()], tmp_path, verify_only=True)) == 1
    assert len(list(tmp_path.iterdir())) == 1


@pytest.mark.parametrize("manifest", [[doc("../outside")], [doc(), doc()]])
def test_manifest_paths_are_validated_before_fetch(tmp_path, monkeypatch, manifest):
    monkeypatch.setattr(fetch, "urlopen", lambda *a, **kw: pytest.fail("invalid manifest accessed network"))
    with pytest.raises(ValueError, match="Invalid or duplicate"):
        fetch.verify_sources(manifest, tmp_path)
