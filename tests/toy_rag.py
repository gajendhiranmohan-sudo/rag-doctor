"""A tiny BM25 RAG over the toy corpus, used as the retriever in tests.

Each document is split into paragraph chunks (``<doc_id>#<n>``). Results are
deterministic: ties keep corpus order.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from rank_bm25 import BM25Okapi

from ragdoctor import Chunk

FIXTURES = Path(__file__).parent / "fixtures"
TOY_CORPUS = FIXTURES / "toy_corpus"
TOY_TESTSET = FIXTURES / "toy_testset.jsonl"

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def load_corpus(corpus_dir: Path = TOY_CORPUS) -> dict[str, str]:
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(corpus_dir.glob("*.md"))}


def chunk_corpus(docs: dict[str, str]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for doc_id, text in docs.items():
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        paragraphs = [p for p in paragraphs if not p.startswith("#")]  # drop the title
        for i, para in enumerate(paragraphs):
            chunks.append(Chunk(text=para, id=f"{doc_id}#{i}", doc_id=doc_id))
    return chunks


class ToyRetriever:
    def __init__(self, corpus_dir: Path = TOY_CORPUS):
        self.docs = load_corpus(corpus_dir)
        self.chunks = chunk_corpus(self.docs)
        self._bm25 = BM25Okapi([tokenize(c.text) for c in self.chunks])

    def __call__(self, question: str, k: int = 50) -> list[Chunk]:
        scores = self._bm25.get_scores(tokenize(question))
        order = sorted(range(len(self.chunks)), key=lambda i: (-scores[i], i))[:k]
        return [self.chunks[i].model_copy(update={"score": float(scores[i])}) for i in order]

    def iter_chunks(self) -> Iterator[Chunk]:
        yield from self.chunks
