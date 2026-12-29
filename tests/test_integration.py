"""Integration tests against the real llm-schema-doctor from PyPI.

Skipped automatically when the upstream package is not installed.
"""

import json

import pytest

pytest.importorskip("llm_schema_doctor")

from schema_portability_gate import check_directory  # noqa: E402
from schema_portability_gate.cli import DEMO_SCHEMAS, main  # noqa: E402


@pytest.fixture()
def demo_dir(tmp_path):
    for name, schema in DEMO_SCHEMAS.items():
        (tmp_path / name).write_text(json.dumps(schema), encoding="utf-8")
    return tmp_path


def test_real_analyzer_flags_bounded_schema(demo_dir):
    result = check_directory(demo_dir, ["openai", "anthropic", "gemini"])
    assert result.files_checked == ["clean_reply.json", "order_summary.json"]
    # The bounded order_summary schema has known portability problems;
    # the clean schema should not be flagged.
    assert result.findings
    assert set(result.counts_by_file()) == {"order_summary.json"}
    assert result.exit_code == 1


def test_portable_rewrite_is_clean(demo_dir, tmp_path):
    rewrite_dir = tmp_path / "portable"
    check_directory(
        demo_dir, ["openai", "anthropic", "gemini"], rewrite_dir=rewrite_dir
    )
    second_pass = check_directory(rewrite_dir, ["openai", "anthropic", "gemini"])
    assert second_pass.ok
    assert second_pass.exit_code == 0


def test_demo_command_runs(capsys):
    exit_code = main(["demo"])
    out = capsys.readouterr().out
    assert "Checked 2 schema file(s)" in out
    assert exit_code == 1  # the demo's bounded schema has problems
