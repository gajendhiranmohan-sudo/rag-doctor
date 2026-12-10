"""ragdoctor: why your RAG is bad, and a gate that keeps it fixed."""

from importlib.metadata import PackageNotFoundError, version

from ragdoctor.models import (
    CaseResult,
    Chunk,
    Evidence,
    Failure,
    Fingerprint,
    GateResult,
    RunReport,
    TestCase,
    TestSet,
)
from ragdoctor.testset import TestSetError, load_testset, save_testset

try:
    __version__ = version("ragdoctor")
except PackageNotFoundError:  # running from a source tree without install
    __version__ = "0.0.0"

__all__ = [
    "CaseResult",
    "Chunk",
    "Evidence",
    "Failure",
    "Fingerprint",
    "GateResult",
    "RunReport",
    "TestCase",
    "TestSet",
    "TestSetError",
    "__version__",
    "load_testset",
    "save_testset",
]
