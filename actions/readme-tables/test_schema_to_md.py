import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("s2m", Path(__file__).with_name("schema_to_md.py"))
s2m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s2m)

SCHEMA = {
    "$defs": {
        "io": {"title": "Input/output", "required": ["input"], "properties": {
            "input": {"type": "string", "description": "Sample sheet | CSV"},
            "outdir": {"type": "string", "default": "results"}}},
        "misc": {"title": "Misc", "properties": {
            "debug": {"type": "boolean", "default": False},
            "secret_thing": {"type": "string", "hidden": True}}},
    },
    "allOf": [{"$ref": "#/$defs/misc"}, {"$ref": "#/$defs/io"}],
}


def test_groups_follow_allof_order():
    out = s2m.render(SCHEMA)
    assert out.index("### Misc") < out.index("### Input/output")


def test_row_content():
    out = s2m.render(SCHEMA)
    assert "| `--input` | string |  | yes | Sample sheet \\| CSV |" in out
    assert "| `--outdir` | string | `results` |  |  |" in out
    assert "| `--debug` | boolean | `false` |" in out
    assert "secret_thing" not in out


def test_definitions_key_supported():
    legacy = {"definitions": SCHEMA["$defs"], "allOf": [{"$ref": "#/definitions/io"}]}
    assert "### Input/output" in s2m.render(legacy)


def test_splice_idempotent():
    readme = "# X\n<!-- params:start -->\nold\n<!-- params:end -->\nafter\n"
    once = s2m.splice(readme, "NEW\n")
    assert once == "# X\n<!-- params:start -->\nNEW\n<!-- params:end -->\nafter\n"
    assert s2m.splice(once, "NEW\n") == once


def test_missing_markers():
    with pytest.raises(SystemExit):
        s2m.splice("# no markers\n", "x")


def test_check_mode(tmp_path):
    import json
    (tmp_path / "s.json").write_text(json.dumps(SCHEMA))
    readme = tmp_path / "README.md"
    readme.write_text("<!-- params:start -->\n<!-- params:end -->\n")
    args = ["--schema", str(tmp_path / "s.json"), "--readme", str(readme)]
    assert s2m.main(args + ["--check"]) == 1
    assert s2m.main(args) == 0
    assert s2m.main(args + ["--check"]) == 0


def _one_param(prop):
    return {"$defs": {"g": {"title": "G", "properties": {"p": prop}}},
            "allOf": [{"$ref": "#/$defs/g"}]}


def test_default_pipe_escaped():
    out = s2m.render(_one_param({"type": "string", "default": "a|b"}))
    assert "| `--p` | string | `a\\|b` |  |  |" in out


def test_default_empty_string():
    out = s2m.render(_one_param({"type": "string", "default": ""}))
    assert '| `--p` | string | `""` |  |  |' in out


def test_default_list_is_json():
    out = s2m.render(_one_param({"type": "array", "default": ["a", "b"]}))
    assert '| `--p` | array | `["a", "b"]` |  |  |' in out


def test_splice_end_before_start():
    readme = "<!-- params:end -->\nx\n<!-- params:start -->\n"
    with pytest.raises(SystemExit, match="START"):
        s2m.splice(readme, "x")


def test_splice_duplicate_start():
    readme = "<!-- params:start -->\n<!-- params:start -->\n<!-- params:end -->\n"
    with pytest.raises(SystemExit, match="exactly one"):
        s2m.splice(readme, "x")


def test_dangling_allof_ref_names_group():
    schema = {"$defs": {"io": {"title": "IO", "properties": {}}},
              "allOf": [{"$ref": "#/$defs/nope"}]}
    with pytest.raises(SystemExit, match="nope"):
        s2m.render(schema)


def test_unreferenced_group_rendered_after_allof_groups():
    schema = {
        "$defs": {
            "io": {"title": "Input/output", "properties": {"input": {"type": "string"}}},
            "misc": {"title": "Misc", "properties": {"debug": {"type": "boolean"}}},
            "extra": {"title": "Extra", "properties": {"x": {"type": "string"}}},
        },
        "allOf": [{"$ref": "#/$defs/misc"}, {"$ref": "#/$defs/io"}],
    }
    out = s2m.render(schema)
    assert "### Extra" in out
    assert out.index("### Input/output") < out.index("### Extra")
