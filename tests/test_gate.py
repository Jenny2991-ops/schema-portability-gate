"""Unit tests for the batch layer, using a fake analyzer.

These exercise only this project's own code: discovery, aggregation,
exit codes, reporting, and rewrite writing. The real llm-schema-doctor
integration is covered in test_integration.py.
"""

import json
from types import SimpleNamespace

import pytest

from schema_portability_gate import check_directory, discover_schema_files
from schema_portability_gate.cli import main
from schema_portability_gate.core import format_text_report


def finding(provider, severity, path, keyword):
    return SimpleNamespace(
        provider_name=provider,
        severity=severity,
        schema_path=path,
        keyword_name=keyword,
    )


def fake_analyzer(schema, providers):
    """Flag any schema that has a minLength anywhere at the top level."""
    findings = []
    for name, prop in schema.get("properties", {}).items():
        if "minLength" in prop:
            for provider in providers:
                findings.append(
                    finding(provider, "rejected", f"$.properties.{name}", "minLength")
                )
    return SimpleNamespace(findings=findings)


def fake_rewriter(schema, providers):
    portable = json.loads(json.dumps(schema))
    for prop in portable.get("properties", {}).values():
        prop.pop("minLength", None)
    return portable


def write_schema(directory, name, schema):
    (directory / name).write_text(json.dumps(schema), encoding="utf-8")


@pytest.fixture()
def schema_dir(tmp_path):
    write_schema(
        tmp_path,
        "a.json",
        {"type": "object", "properties": {"summary": {"type": "string", "minLength": 10}}},
    )
    write_schema(
        tmp_path,
        "b.json",
        {"type": "object", "properties": {"reply": {"type": "string"}}},
    )
    (tmp_path / "notes.txt").write_text("not a schema", encoding="utf-8")
    return tmp_path


def test_discover_only_json_files(schema_dir):
    names = [p.name for p in discover_schema_files(schema_dir)]
    assert names == ["a.json", "b.json"]


def test_check_aggregates_findings_across_providers(schema_dir):
    result = check_directory(
        schema_dir, ["openai", "gemini"], analyzer=fake_analyzer
    )
    assert result.files_checked == ["a.json", "b.json"]
    assert len(result.findings) == 2
    assert result.counts_by_provider() == {"gemini": 1, "openai": 1}
    assert result.counts_by_file() == {"a.json": 2}
    assert result.exit_code == 1
    assert not result.ok


def test_clean_directory_exits_zero(tmp_path):
    write_schema(tmp_path, "ok.json", {"type": "object", "properties": {}})
    result = check_directory(tmp_path, ["openai"], analyzer=fake_analyzer)
    assert result.ok
    assert result.exit_code == 0
    assert "No portability problems" in format_text_report(result)


def test_invalid_json_is_a_setup_error(tmp_path):
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    result = check_directory(tmp_path, ["openai"], analyzer=fake_analyzer)
    assert result.exit_code == 2
    assert result.errors and result.errors[0]["file"] == "broken.json"


def test_rewrite_dir_writes_portable_copies(schema_dir, tmp_path):
    rewrite_dir = tmp_path / "portable"
    result = check_directory(
        schema_dir,
        ["openai"],
        rewrite_dir=rewrite_dir,
        analyzer=fake_analyzer,
        rewriter=fake_rewriter,
    )
    assert len(result.rewrites_written) == 2
    rewritten = json.loads((rewrite_dir / "a.json").read_text(encoding="utf-8"))
    assert "minLength" not in rewritten["properties"]["summary"]
    # Original is untouched.
    original = json.loads((schema_dir / "a.json").read_text(encoding="utf-8"))
    assert original["properties"]["summary"]["minLength"] == 10


def test_empty_provider_list_is_rejected(schema_dir):
    with pytest.raises(ValueError):
        check_directory(schema_dir, [], analyzer=fake_analyzer)


def test_cli_missing_directory_exits_two(tmp_path):
    assert main(["check", str(tmp_path / "nope")]) == 2
