import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("zr", Path(__file__).with_name("zenodo_release.py"))
zr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(zr)


@pytest.mark.parametrize("tag,expected", [
    ("v1.0.0", True), ("v2.0.0", True), ("v0.1.0", False), ("v0.0.0", False),
    ("v1.1.0", False), ("v1.0.1", False), ("1.0.0", True),
])
def test_is_major(tag, expected):
    assert zr.is_major(tag) is expected


def test_build_metadata_sets_version_and_type():
    md = zr.build_metadata({"title": "X", "creators": [{"name": "Doe, Jane"}]}, "1.0.0")
    assert md == {"metadata": {"title": "X", "creators": [{"name": "Doe, Jane"}],
                               "version": "1.0.0", "upload_type": "software"}}


def test_concept_id():
    assert zr.concept_id("display_name: X\nzenodo_concept_id: 123456\n") == "123456"
    assert zr.concept_id("display_name: X\nzenodo_concept_id: null\n") is None
    assert zr.concept_id("display_name: X\n") is None


def test_concept_id_tolerates_trailing_comment():
    assert zr.concept_id("zenodo_concept_id: 123456  # set by PR\n") == "123456"
    assert zr.concept_id('zenodo_concept_id: "123456"  # set by PR\n') == "123456"


def test_missing_token_exits_1(monkeypatch, capsys):
    monkeypatch.delenv("ZENODO_TOKEN", raising=False)
    assert zr.main(["--tag", "v1.0.0", "--repo", "o/n"]) == 1
    assert "ZENODO_TOKEN" in capsys.readouterr().err


def test_empty_token_exits_1(monkeypatch, capsys):
    monkeypatch.setenv("ZENODO_TOKEN", "")
    assert zr.main(["--tag", "v1.0.0", "--repo", "o/n"]) == 1
    assert "ZENODO_TOKEN" in capsys.readouterr().err


def test_http_error_prints_status_and_body(monkeypatch, capsys, tmp_path):
    import io
    import subprocess
    import urllib.error
    monkeypatch.setenv("ZENODO_TOKEN", "tok")
    monkeypatch.chdir(tmp_path)
    (tmp_path / "toolkit.yml").write_text("display_name: X\n")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: None)

    def boom(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b'{"message":"bad token"}'))

    monkeypatch.setattr(zr.urllib.request, "urlopen", boom)
    assert zr.main(["--tag", "v1.0.0", "--repo", "o/n"]) == 1
    err = capsys.readouterr().err
    assert "403" in err and "bad token" in err
