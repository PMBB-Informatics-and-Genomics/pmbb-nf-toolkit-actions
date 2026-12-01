import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("scrub_check", Path(__file__).with_name("scrub_check.py"))
sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sc)


@pytest.mark.parametrize("line,rule", [
    ("process.queue = 'epistasis_normal'", "lsf-queue"),
    ("process.queue = 'epistasis_long'", "lsf-queue"),
    ("singularity.runOptions = '-B /project/,/static/'", "lpc-path"),
    ("bfile = '/static/PMBB/genotypes/chr1'", "lpc-path"),
    ("#! /appl/nextflow-23.04.1/bin/nextflow", "lpc-path"),
    ("'/appl/python-2.7.14/bin/python'", "lpc-path"),
    ("cd /project", "lpc-path"),
    ('"-B /project,/static"', "lpc-path"),
    ("out = '/home/jdoe/results'", "home-path"),
    ("host = 'login.pmacs.upenn.edu'", "lpc-host"),
    ("cohort = 'PMBB-Release-2024-3.0'", "pmbb-release"),
    ("id_col = 'PMBBID'", "pmbb-id"),
    ("sample PMBB1234567890", "pmbb-id"),
    ("token = 'secret_" + "a" * 30 + "'", "notion-token"),
])
def test_rule_hits(line, rule):
    assert [f.rule for f in sc.scan_text(line, "x")] == [rule]


@pytest.mark.parametrize("line", [
    "repo: pmbb-nf-toolkit-saige-family",
    "PMBB is the Penn Medicine BioBank",
    "workDir = '/home/runner/work/x'",
    "see https://github.com/project/foo",
    "relative/project/file.txt",
    "/projects/x",
    "/applications/x",
    "process.queue = 'epistasis_normal'  // scrub:allow",
])
def test_clean_lines(line):
    assert sc.scan_text(line, "x") == []


def test_binary_file_skipped(tmp_path):
    p = tmp_path / "a.bin"
    p.write_bytes(b"\0/project/x")
    assert sc.scan_file(p) == []


def test_main_exit_codes(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "good.config").write_text("process.cpus = 2\n")
    (tmp_path / "bad.config").write_text("x = 1\nprocess.queue = 'epistasis_long'\n")
    assert sc.main(["good.config"]) == 0
    assert sc.main(["bad.config"]) == 1
    assert "bad.config:2: [lsf-queue]" in capsys.readouterr().out


def test_scrubignore(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "notes.md").write_text("/project/foo\n")
    (tmp_path / ".scrubignore").write_text("# comment\ndocs/*\n")
    assert sc.main(["docs/notes.md"]) == 0
