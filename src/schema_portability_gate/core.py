"""Batch portability checking for a folder of JSON Schemas.

The per-schema analysis is done by llm-schema-doctor
(https://github.com/saiprasadveluru139/llm-schema-doctor) by
Sai Prasad Veluru. This module adds the batch layer around it:
discovering schema files, aggregating findings across files and
providers, and optionally writing portable rewrites for every schema.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

DEFAULT_PROVIDERS = ("openai", "anthropic", "gemini")

# An analyzer takes (schema, provider_names) and returns a report object
# with a ``findings`` iterable. Each finding has ``provider_name``,
# ``severity``, ``schema_path`` and ``keyword_name`` attributes — that is
# the documented llm-schema-doctor report shape.
Analyzer = Callable[[dict[str, Any], Sequence[str]], Any]
Rewriter = Callable[[dict[str, Any], Sequence[str]], dict[str, Any]]


def _default_analyzer(schema: dict[str, Any], providers: Sequence[str]) -> Any:
    from llm_schema_doctor import analyze_schema

    return analyze_schema(schema, list(providers))


def _default_rewriter(schema: dict[str, Any], providers: Sequence[str]) -> dict[str, Any]:
    from llm_schema_doctor import rewrite_schema_to_portable_subset

    return rewrite_schema_to_portable_subset(schema, list(providers))


@dataclass(frozen=True)
class FindingRecord:
    file: str
    provider: str
    severity: str
    schema_path: str
    keyword: str

    def to_dict(self) -> dict[str, str]:
        return {
            "file": self.file,
            "provider": self.provider,
            "severity": self.severity,
            "schema_path": self.schema_path,
            "keyword": self.keyword,
        }


@dataclass
class GateResult:
    providers: list[str]
    files_checked: list[str] = field(default_factory=list)
    findings: list[FindingRecord] = field(default_factory=list)
    errors: list[dict[str, str]] = field(default_factory=list)
    rewrites_written: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.findings and not self.errors

    @property
    def exit_code(self) -> int:
        """0 = clean, 1 = portability problems, 2 = setup error."""
        if self.errors:
            return 2
        if self.findings:
            return 1
        return 0

    def counts_by_provider(self) -> dict[str, int]:
        return dict(sorted(Counter(f.provider for f in self.findings).items()))

    def counts_by_severity(self) -> dict[str, int]:
        return dict(sorted(Counter(f.severity for f in self.findings).items()))

    def counts_by_file(self) -> dict[str, int]:
        return dict(sorted(Counter(f.file for f in self.findings).items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "exit_code": self.exit_code,
            "providers": self.providers,
            "files_checked": self.files_checked,
            "finding_count": len(self.findings),
            "counts_by_provider": self.counts_by_provider(),
            "counts_by_severity": self.counts_by_severity(),
            "counts_by_file": self.counts_by_file(),
            "findings": [f.to_dict() for f in self.findings],
            "errors": self.errors,
            "rewrites_written": self.rewrites_written,
        }


def discover_schema_files(directory: str | Path) -> list[Path]:
    """All ``*.json`` files directly inside *directory*, sorted by name."""
    root = Path(directory)
    if not root.is_dir():
        raise NotADirectoryError(f"not a directory: {root}")
    return sorted(p for p in root.glob("*.json") if p.is_file())


def check_directory(
    directory: str | Path,
    providers: Iterable[str] = DEFAULT_PROVIDERS,
    *,
    rewrite_dir: str | Path | None = None,
    analyzer: Analyzer | None = None,
    rewriter: Rewriter | None = None,
) -> GateResult:
    """Check every JSON Schema in *directory* against *providers*.

    When *rewrite_dir* is given, a portable rewrite of each schema
    (produced by llm-schema-doctor) is written there under the same
    file name. The originals are never modified.
    """
    provider_list = [p.strip() for p in providers if p.strip()]
    if not provider_list:
        raise ValueError("at least one provider is required")

    analyze = analyzer or _default_analyzer
    rewrite = rewriter or _default_rewriter
    result = GateResult(providers=provider_list)

    rewrite_root = Path(rewrite_dir) if rewrite_dir is not None else None
    if rewrite_root is not None:
        rewrite_root.mkdir(parents=True, exist_ok=True)

    for path in discover_schema_files(directory):
        try:
            schema = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            result.errors.append({"file": path.name, "error": str(exc)})
            continue
        if not isinstance(schema, dict):
            result.errors.append(
                {"file": path.name, "error": "schema file must contain a JSON object"}
            )
            continue

        result.files_checked.append(path.name)
        report = analyze(schema, provider_list)
        for finding in report.findings:
            result.findings.append(
                FindingRecord(
                    file=path.name,
                    provider=str(finding.provider_name),
                    severity=str(finding.severity),
                    schema_path=str(finding.schema_path),
                    keyword=str(finding.keyword_name),
                )
            )

        if rewrite_root is not None:
            portable = rewrite(schema, provider_list)
            out_path = rewrite_root / path.name
            out_path.write_text(
                json.dumps(portable, indent=2) + "\n", encoding="utf-8"
            )
            result.rewrites_written.append(str(out_path))

    return result


def format_text_report(result: GateResult) -> str:
    lines: list[str] = []
    lines.append(
        f"Checked {len(result.files_checked)} schema file(s) "
        f"against: {', '.join(result.providers)}"
    )
    for error in result.errors:
        lines.append(f"ERROR {error['file']}: {error['error']}")

    if result.findings:
        lines.append(f"{len(result.findings)} portability problem(s) found:")
        for finding in result.findings:
            lines.append(
                f"  {finding.file} [{finding.provider}] {finding.severity} "
                f"{finding.schema_path} ({finding.keyword})"
            )
        by_provider = ", ".join(
            f"{name}: {count}" for name, count in result.counts_by_provider().items()
        )
        lines.append(f"By provider: {by_provider}")
    elif not result.errors:
        lines.append("No portability problems found. All schemas are portable.")

    if result.rewrites_written:
        lines.append(
            f"Wrote {len(result.rewrites_written)} portable rewrite(s): "
            + ", ".join(result.rewrites_written)
        )
    return "\n".join(lines)
