from __future__ import annotations

from pathlib import Path

import pytest

from ragdoctor import TestSet, load_testset
from tests.toy_rag import TOY_CORPUS, TOY_TESTSET, ToyRetriever


@pytest.fixture(scope="session")
def toy_corpus_dir() -> Path:
    return TOY_CORPUS


@pytest.fixture(scope="session")
def toy_testset_path() -> Path:
    return TOY_TESTSET


@pytest.fixture(scope="session")
def toy_testset() -> TestSet:
    return load_testset(TOY_TESTSET)


@pytest.fixture(scope="session")
def toy_retriever() -> ToyRetriever:
    return ToyRetriever()
