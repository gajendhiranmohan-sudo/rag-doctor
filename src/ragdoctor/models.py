"""All pydantic models. Persisted models carry ``schema_version``.

The test set fields, failure label names and the ``Chunk`` shape are public
contracts: changing them needs a ``schema_version`` bump and a migration.
"""

from __future__ import annotations

from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ragdoctor.text import stable_id

TESTSET_SCHEMA_VERSION = 1
REPORT_SCHEMA_VERSION = 1

Source = Literal["synthetic", "human", "prod"]
Expected = Literal["answer", "none"]
Confidence = Literal["rule", "judge"]
FailureLabel = Literal[
    "retrieval_ranking",
    "retrieval_chunking",
    "retrieval_embedding",
    "gold_not_indexed",
    "context_ignored",
    "hallucination",
    "error",
    "unknown",
]
FAILURE_LABELS: tuple[str, ...] = FailureLabel.__args__  # type: ignore[attr-defined]


# --- Test sets ------------------------------------------------------------


class Evidence(BaseModel):
    """One gold passage. ``text`` is a verbatim span, so it survives re-chunking."""

    model_config = ConfigDict(extra="forbid")

    doc_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    chunk_id: str | None = None

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("evidence text must not be blank")
        return v


class TestCase(BaseModel):
    """One question with its gold evidence."""

    __test__: ClassVar[bool] = False  # not a pytest class
    model_config = ConfigDict(extra="forbid")

    id: str = ""
    question: str = Field(min_length=1)
    gold_answer: str | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    expected: Expected = "answer"
    source: Source = "synthetic"
    tags: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _fill_id_and_check_evidence(self) -> TestCase:
        if not self.id:
            self.id = stable_id(self.question)
        if self.expected == "answer" and not self.evidence:
            raise ValueError("a case with expected='answer' needs at least one evidence span")
        if self.expected == "none" and self.evidence:
            raise ValueError("a case with expected='none' must not have evidence")
        return self


class TestSet(BaseModel):
    __test__: ClassVar[bool] = False
    model_config = ConfigDict(extra="forbid")

    schema_version: int = TESTSET_SCHEMA_VERSION
    cases: list[TestCase] = Field(default_factory=list)

    def __len__(self) -> int:
        return len(self.cases)

    def by_id(self) -> dict[str, TestCase]:
        return {c.id: c for c in self.cases}


# --- Runs -----------------------------------------------------------------


class Chunk(BaseModel):
    """What the user's ``retrieve()`` returns. Plain dicts are coerced to this."""

    model_config = ConfigDict(extra="ignore")

    text: str
    id: str | None = None
    doc_id: str | None = None
    score: float | None = None


class CaseResult(BaseModel):
    case_id: str
    retrieved: list[Chunk] = Field(default_factory=list)  # top fetch_k, default 50
    gold_ranks: list[int | None] = Field(default_factory=list)  # 1-based; None = not found
    answer: str | None = None
    latency_ms: float = 0.0
    error: str | None = None


class Failure(BaseModel):
    case_id: str
    label: FailureLabel
    confidence: Confidence = "rule"
    evidence: dict[str, Any] = Field(default_factory=dict)  # e.g. {"gold_rank": 17, "k": 5}


class Fingerprint(BaseModel):
    testset_hash: str
    corpus_hash: str | None = None
    config_hash: str
    k_values: list[int]


class RunReport(BaseModel):
    schema_version: int = REPORT_SCHEMA_VERSION
    run_id: str
    created_at: str
    ragdoctor_version: str
    fingerprint: Fingerprint
    metrics: dict[str, float] = Field(default_factory=dict)  # "recall@5": 0.82
    per_case: list[CaseResult] = Field(default_factory=list)
    failures: list[Failure] = Field(default_factory=list)
    llm_cost_usd: float = 0.0


class GateResult(BaseModel):
    passed: bool
    regressions: dict[str, tuple[float, float]] = Field(default_factory=dict)  # (baseline, current)
    newly_failing: list[str] = Field(default_factory=list)
    newly_passing: list[str] = Field(default_factory=list)
