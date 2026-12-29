"""schema-portability-gate: a batch CI gate for JSON Schema portability.

Built on llm-schema-doctor by Sai Prasad Veluru
(https://github.com/saiprasadveluru139/llm-schema-doctor).
"""

from .core import (
    DEFAULT_PROVIDERS,
    FindingRecord,
    GateResult,
    check_directory,
    discover_schema_files,
    format_text_report,
)

__all__ = [
    "DEFAULT_PROVIDERS",
    "FindingRecord",
    "GateResult",
    "check_directory",
    "discover_schema_files",
    "format_text_report",
]

__version__ = "0.1.0"
