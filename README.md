# schema-portability-gate

A CI gate for a whole folder of structured-output JSON Schemas.

If your app ships more than one LLM schema, checking them one file at a
time gets old fast. `schema-portability-gate` points at a directory,
checks every `*.json` schema in it against the providers you target
(OpenAI strict structured outputs, Anthropic, Gemini), and gives you one
aggregated report: which files have problems, on which providers, and
which keywords are causing them. It exits `0` when everything is
portable, `1` when problems are found, and `2` on setup errors, so it
drops straight into CI. It can also write a portable rewrite of every
schema into a separate directory, leaving your originals untouched.

## Built on

This is a dependent project, not a copy. All of the actual portability
analysis — the provider profiles, the schema analyzer, and the
portable-subset rewriter — comes from an open-source library by
**Sai Prasad Veluru ([@saiprasadveluru139](https://github.com/saiprasadveluru139))**,
and all credit for that work belongs to him:

- **[llm-schema-doctor](https://github.com/saiprasadveluru139/llm-schema-doctor)**
  ([PyPI](https://pypi.org/project/llm-schema-doctor/)) — a cross-provider
  portability linter for structured-output JSON Schemas: it shows which
  constraints OpenAI strict mode, Anthropic, and Gemini will reject,
  silently drop, or enforce, and can rewrite a schema to the portable
  subset shared by the providers you target. MIT licensed.

This project uses its `analyze_schema` API to check each schema and its
`rewrite_schema_to_portable_subset` API for the optional rewrites, and
adds the batch/CI layer around them: directory discovery, aggregation
across files and providers, text/JSON reports, and exit codes.

If this project is useful to you, please star and support the upstream
project first.

## Install

Requires Python 3.11+. `llm-schema-doctor` is published on PyPI, so
`pip` pulls it in automatically as a normal versioned dependency
declared in `pyproject.toml` (mirrored in `requirements.txt`):

```bash
git clone https://github.com/Jenny2991-ops/schema-portability-gate.git
cd schema-portability-gate
python -m venv .venv
source .venv/bin/activate
pip install .
```

## Usage

Check every schema in a directory against all three providers:

```bash
schema-portability-gate check schemas/
```

Pick providers, get JSON for CI tooling, and write portable rewrites:

```bash
schema-portability-gate check schemas/ --providers openai,anthropic
schema-portability-gate check schemas/ --format json
schema-portability-gate check schemas/ --rewrite-dir portable-schemas/
```

Try the built-in demo (two example schemas, one with length/numeric/
array bounds that are not portable, one clean):

```bash
schema-portability-gate demo
python examples/demo.py
```

Or from Python:

```python
from schema_portability_gate import check_directory, format_text_report

result = check_directory("schemas/", ["openai", "anthropic", "gemini"])
print(format_text_report(result))
print(result.counts_by_provider(), result.exit_code)
```

Exit codes: `0` no portability problems, `1` problems found, `2` setup
error (missing directory, invalid JSON, no providers).

## Development

```bash
pip install pytest
python -m pytest
```

## License

MIT. The upstream `llm-schema-doctor` library is MIT licensed by
Sai Prasad Veluru; none of its code is included in this repository.
