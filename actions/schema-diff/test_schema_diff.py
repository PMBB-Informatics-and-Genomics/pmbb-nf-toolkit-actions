import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("sd", Path(__file__).with_name("schema_diff.py"))
sd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sd)


def s(props, required=()):
    return {"$defs": {"g": {"properties": props, "required": list(required)}}}


BASE = s({"a": {"type": "string"}, "b": {"type": "integer", "default": 1}})


def test_none():
    assert sd.classify(BASE, BASE)["level"] == "none"


def test_added_optional_is_feature():
    head = s({**BASE["$defs"]["g"]["properties"], "c": {"type": "boolean"}})
    r = sd.classify(BASE, head)
    assert r["level"] == "feature" and r["added"] == ["c"]


def test_removed_is_breaking():
    assert sd.classify(BASE, s({"a": {"type": "string"}}))["level"] == "breaking"


def test_type_change_is_breaking():
    head = s({"a": {"type": "string"}, "b": {"type": "string", "default": "1"}})
    assert sd.classify(BASE, head)["level"] == "breaking"


def test_new_required_is_breaking():
    head = s({**BASE["$defs"]["g"]["properties"], "c": {"type": "string"}}, required=["c"])
    assert sd.classify(BASE, head)["level"] == "breaking"


def test_default_change_needs_judgement():
    head = s({"a": {"type": "string"}, "b": {"type": "integer", "default": 2}})
    r = sd.classify(BASE, head)
    assert r["level"] == "none" and r["judgement"]


def test_cli_breaking_without_bang_fails(tmp_path):
    import json
    (tmp_path / "b.json").write_text(json.dumps(BASE))
    (tmp_path / "h.json").write_text(json.dumps(s({"a": {"type": "string"}})))
    labels = tmp_path / "labels.txt"
    args = [str(tmp_path / "b.json"), str(tmp_path / "h.json"), "--labels-out", str(labels)]
    assert sd.main(args + ["--title", "feat: drop b"]) == 1
    assert sd.main(args + ["--title", "feat!: drop b"]) == 0
    assert labels.read_text().split() == ["breaking"]
