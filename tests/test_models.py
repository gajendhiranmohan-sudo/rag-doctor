import pytest
from pydantic import ValidationError

from ragdoctor import Chunk, Evidence, Failure, TestCase
from ragdoctor.models import FAILURE_LABELS
from ragdoctor.text import stable_id


def _case(**kw):
    kw.setdefault("question", "How much is a ride?")
    kw.setdefault("evidence", [Evidence(doc_id="pricing", text="A ride costs 2 euros.")])
    return TestCase(**kw)


def test_id_defaults_to_stable_hash_of_question():
    assert _case().id == stable_id("How much is a ride?")


def test_explicit_id_is_kept():
    assert _case(id="custom-1").id == "custom-1"


def test_answerable_case_needs_evidence():
    with pytest.raises(ValidationError, match="at least one evidence span"):
        TestCase(question="q?")


def test_unanswerable_case_has_no_evidence():
    assert TestCase(question="Who founded it?", expected="none").evidence == []
    with pytest.raises(ValidationError, match="must not have evidence"):
        _case(expected="none")


def test_unknown_fields_are_rejected_to_catch_typos():
    with pytest.raises(ValidationError):
        TestCase.model_validate(
            {"question": "q?", "evidnce": [{"doc_id": "d", "text": "t"}]}  # typo
        )


def test_blank_evidence_text_is_rejected():
    with pytest.raises(ValidationError):
        Evidence(doc_id="d", text="   ")


def test_source_is_restricted():
    with pytest.raises(ValidationError):
        _case(source="scraped")


def test_chunk_accepts_dicts_with_extra_keys():
    c = Chunk.model_validate({"text": "hi", "id": "c1", "score": 0.5, "metadata": {"page": 3}})
    assert (c.text, c.id, c.score, c.doc_id) == ("hi", "c1", 0.5, None)


def test_failure_labels_are_the_frozen_set():
    assert FAILURE_LABELS == (
        "retrieval_ranking",
        "retrieval_chunking",
        "retrieval_embedding",
        "gold_not_indexed",
        "context_ignored",
        "hallucination",
        "error",
        "unknown",
    )
    with pytest.raises(ValidationError):
        Failure(case_id="q", label="bad_vibes")  # type: ignore[arg-type]
