"""Test set JSONL load and save.

File format (schema_version 1)::

    {"schema_version": 1}
    {"id": "q_…", "question": "…", "evidence": [{"doc_id": "…", "text": "…"}], …}
    {"id": "q_…", "question": "…", …}

The first line is an optional header. Files without it are read as version 1,
so a hand-written JSONL of cases loads as is. ``save_testset`` always writes
the header, one case per line, UTF-8, LF line endings, fields in model order
and defaults omitted, so saving a loaded file reproduces it byte for byte.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from os import PathLike
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ragdoctor.models import TESTSET_SCHEMA_VERSION, TestCase, TestSet

SUPPORTED_SCHEMA_VERSIONS = frozenset({1})


class TestSetError(ValueError):
    """A test set file could not be read. The message names the file and line."""

    __test__ = False

    def __init__(self, path: Path | str, message: str, line: int | None = None):
        where = f"{path}:{line}" if line is not None else str(path)
        super().__init__(f"{where}: {message}")
        self.path = str(path)
        self.line = line


def _is_header(obj: dict[str, Any]) -> bool:
    return set(obj) == {"schema_version"}


def _format_validation_error(err: ValidationError) -> str:
    parts = []
    for e in err.errors():
        loc = ".".join(str(p) for p in e["loc"]) or "case"
        parts.append(f"{loc}: {e['msg']}")
    return "; ".join(parts)


def load_testset(path: str | PathLike[str]) -> TestSet:
    """Read a test set from JSONL.

    Blank lines are skipped and a UTF-8 BOM is tolerated. Any problem raises
    :class:`TestSetError` naming the file and line.
    """
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise TestSetError(p, "file not found") from None
    except UnicodeDecodeError as e:
        raise TestSetError(p, f"not valid UTF-8 ({e.reason})") from None

    schema_version = TESTSET_SCHEMA_VERSION
    cases: list[TestCase] = []
    seen: dict[str, int] = {}
    first_content_line = True

    # Split on "\n" only: str.splitlines() also breaks on U+0085, U+2028 and
    # friends, which are legal unescaped inside a JSON string.
    for lineno, line in enumerate(raw.split("\n"), start=1):
        line = line.removesuffix("\r")
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            raise TestSetError(p, f"invalid JSON ({e.msg})", lineno) from None
        if not isinstance(obj, dict):
            raise TestSetError(p, "each line must be a JSON object", lineno)

        if _is_header(obj):
            if not first_content_line:
                raise TestSetError(p, "the schema_version header must be the first line", lineno)
            schema_version = obj["schema_version"]
            if schema_version not in SUPPORTED_SCHEMA_VERSIONS:
                supported = ", ".join(str(v) for v in sorted(SUPPORTED_SCHEMA_VERSIONS))
                raise TestSetError(
                    p,
                    f"unsupported schema_version {schema_version!r} "
                    f"(this ragdoctor reads {supported}); upgrade ragdoctor",
                    lineno,
                )
            first_content_line = False
            continue
        first_content_line = False

        try:
            case = TestCase.model_validate(obj)
        except ValidationError as e:
            raise TestSetError(p, _format_validation_error(e), lineno) from None

        if case.id in seen:
            raise TestSetError(
                p, f"duplicate case id {case.id!r} (first on line {seen[case.id]})", lineno
            )
        seen[case.id] = lineno
        cases.append(case)

    return TestSet(schema_version=schema_version, cases=cases)


def dumps_case(case: TestCase) -> str:
    """One canonical JSONL line (no trailing newline)."""
    data = case.model_dump(mode="json", exclude_defaults=True)
    data = {"id": case.id, **data}  # id is computed, so always write it, and first
    return json.dumps(data, ensure_ascii=False)


def save_testset(testset: TestSet | Iterable[TestCase], path: str | PathLike[str]) -> Path:
    """Write a test set as canonical JSONL. Returns the path written."""
    ts = testset if isinstance(testset, TestSet) else TestSet(cases=list(testset))
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({"schema_version": ts.schema_version})]
    lines += [dumps_case(c) for c in ts.cases]
    with p.open("w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    return p
