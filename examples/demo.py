"""Demo: gate a small folder of schemas and write portable rewrites.

Run after installing the project:

    python examples/demo.py
"""

import json
import tempfile
from pathlib import Path

from schema_portability_gate import check_directory, format_text_report
from schema_portability_gate.cli import DEMO_SCHEMAS


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        schema_dir = Path(tmp) / "schemas"
        schema_dir.mkdir()
        for name, schema in DEMO_SCHEMAS.items():
            (schema_dir / name).write_text(json.dumps(schema, indent=2), encoding="utf-8")

        result = check_directory(
            schema_dir,
            ["openai", "anthropic", "gemini"],
            rewrite_dir=Path(tmp) / "portable",
        )
        print(format_text_report(result))
        print(f"\nexit code: {result.exit_code} (1 = problems found, as expected here)")


if __name__ == "__main__":
    main()
