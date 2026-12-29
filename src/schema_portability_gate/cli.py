"""Command line interface for schema-portability-gate."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from .core import DEFAULT_PROVIDERS, check_directory, format_text_report

DEMO_SCHEMAS: dict[str, dict] = {
    "order_summary.json": {
        "type": "object",
        "properties": {
            "summary": {"type": "string", "minLength": 10, "maxLength": 280},
            "score": {"type": "number", "minimum": 0, "maximum": 1},
            "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        },
        "required": ["summary"],
    },
    "clean_reply.json": {
        "type": "object",
        "properties": {
            "reply": {"type": "string"},
            "sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
        },
        "required": ["reply", "sentiment"],
        "additionalProperties": False,
    },
}


def _parse_providers(raw: str) -> list[str]:
    return [p.strip() for p in raw.split(",") if p.strip()]


def _run_check(directory: str, providers: list[str], fmt: str, rewrite_dir: str | None) -> int:
    try:
        result = check_directory(directory, providers, rewrite_dir=rewrite_dir)
    except (NotADirectoryError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if fmt == "json":
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(format_text_report(result))
    return result.exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="schema-portability-gate",
        description=(
            "Check a folder of structured-output JSON Schemas for "
            "cross-provider portability problems (built on llm-schema-doctor)."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    check = subparsers.add_parser("check", help="check every *.json schema in a directory")
    check.add_argument("directory", help="directory containing JSON Schema files")
    check.add_argument(
        "--providers",
        default=",".join(DEFAULT_PROVIDERS),
        help="comma-separated providers (default: openai,anthropic,gemini)",
    )
    check.add_argument("--format", choices=["text", "json"], default="text")
    check.add_argument(
        "--rewrite-dir",
        default=None,
        help="also write a portable rewrite of each schema into this directory",
    )

    demo = subparsers.add_parser(
        "demo", help="run the gate over two built-in example schemas"
    )
    demo.add_argument(
        "--providers",
        default=",".join(DEFAULT_PROVIDERS),
        help="comma-separated providers (default: openai,anthropic,gemini)",
    )
    demo.add_argument("--format", choices=["text", "json"], default="text")

    args = parser.parse_args(argv)
    providers = _parse_providers(args.providers)

    if args.command == "check":
        return _run_check(args.directory, providers, args.format, args.rewrite_dir)

    # demo
    with tempfile.TemporaryDirectory() as tmp:
        for name, schema in DEMO_SCHEMAS.items():
            Path(tmp, name).write_text(json.dumps(schema, indent=2), encoding="utf-8")
        return _run_check(tmp, providers, args.format, None)


if __name__ == "__main__":
    raise SystemExit(main())
