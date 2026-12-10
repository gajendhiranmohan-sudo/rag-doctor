"""Guards for the toy corpus and test set that every later test builds on."""

from ragdoctor import Chunk, TestSet
from ragdoctor.text import normalize
from tests.toy_rag import ToyRetriever


def test_corpus_and_testset_sizes(toy_retriever: ToyRetriever, toy_testset: TestSet):
    assert len(toy_retriever.docs) == 20
    assert len(toy_testset) == 30
    assert {c.source for c in toy_testset.cases} == {"human"}


def test_gold_spans_are_verbatim_in_their_documents(
    toy_retriever: ToyRetriever, toy_testset: TestSet
):
    for case in toy_testset.cases:
        if "trap:not-indexed" in case.tags:
            assert all(e.doc_id not in toy_retriever.docs for e in case.evidence)
            continue
        for e in case.evidence:
            assert normalize(e.text) in normalize(toy_retriever.docs[e.doc_id]), case.question


def test_split_span_trap_is_not_inside_any_single_chunk(
    toy_retriever: ToyRetriever, toy_testset: TestSet
):
    (case,) = [c for c in toy_testset.cases if "trap:split-span" in c.tags]
    span = normalize(case.evidence[0].text)
    assert not any(span in normalize(c.text) for c in toy_retriever.chunks)


def test_retriever_returns_scored_chunks_in_order(toy_retriever: ToyRetriever):
    hits = toy_retriever("How do I report broken brakes?", k=5)
    assert len(hits) == 5
    assert all(isinstance(h, Chunk) and h.id and h.doc_id for h in hits)
    scores = [h.score or 0.0 for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert hits[0].id == "damage#0"


def test_toy_rankings_include_hits_and_misses(toy_retriever: ToyRetriever, toy_testset: TestSet):
    """Later metric and classifier tests need both easy hits and ranking failures."""
    ranks = []
    for case in toy_testset.cases:
        if case.expected == "none" or "trap" in case.tags:
            continue
        span = normalize(case.evidence[0].text)
        hits = toy_retriever(case.question)
        ranks.append(next(i for i, h in enumerate(hits, 1) if span in normalize(h.text)))
    assert sum(r == 1 for r in ranks) >= 10
    assert sum(r > 5 for r in ranks) >= 3


def test_retriever_is_deterministic_and_caps_at_corpus_size(toy_retriever: ToyRetriever):
    q = "Is there a student discount?"
    assert toy_retriever(q) == toy_retriever(q)
    assert len(toy_retriever(q, k=500)) == len(toy_retriever.chunks)


def test_retriever_does_not_mutate_its_chunks(toy_retriever: ToyRetriever):
    toy_retriever("refund")
    assert all(c.score is None for c in toy_retriever.chunks)
