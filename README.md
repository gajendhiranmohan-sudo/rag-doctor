# ragdoctor

**Why your RAG is bad, and a gate that keeps it fixed.**

ragdoctor is a retrieval-first, LLM-optional CLI and Python library for RAG systems. It does two jobs with equal weight:

1. **Diagnosis.** Every failing question gets a root-cause label with evidence: was the gold text in the corpus, in any chunk, in the top 50 but not the top k?
2. **A CI regression gate.** A noise-aware check against a baseline committed to git, with fixed exit codes your pipeline can depend on.

Metrics, diagnosis and the gate run **with no API key**. LLM test generation and LLM judges install as an extra (`ragdoctor[llm]`).

> **Status: pre-alpha.** This README describes the v0.1 design. The interfaces below are the planned contract, and they may change before `0.1.0` is tagged. See the [roadmap](#roadmap).

---

## Contents

- [The problem](#the-problem)
- [Why ragdoctor](#why-ragdoctor)
- [Features](#features)
- [Install](#install)
- [Quickstart](#quickstart)
- [Python API](#python-api)
- [CLI](#cli)
- [Exit codes](#exit-codes)
- [Test set format](#test-set-format)
- [Failure classifier](#failure-classifier)
- [The gate](#the-gate)
- [Configuration](#configuration)
- [Plugins](#plugins)
- [How ragdoctor compares](#how-ragdoctor-compares)
- [Roadmap](#roadmap)
- [License](#license)

---

## The problem

Most RAG failures are retrieval failures, and most teams can't see them.

- **The score says *what*, never *why*.** An eval reports "recall@5 dropped 4%". It doesn't say whether the answer was never indexed, was split across two chunks, or was retrieved at rank 17 instead of rank 3. Each of those has a different fix, so the team guesses.
- **Test sets break when you re-chunk.** Gold answers are usually stored as chunk IDs. Change the chunk size, which is the most common RAG change, and every ID is invalid, so the test set gets thrown away right when it's needed most.
- **Evals need an API key and a budget.** Most RAG metrics ask an LLM to judge. That makes them slow, costly and non-deterministic, so they don't run on every pull request.
- **CI gates cry wolf.** With 50 test questions, one flipped question moves a metric by 2 points. A gate on a raw threshold fails on noise, and after the first false alarm someone turns it off.
- **Nobody notices the comparison is wrong.** A baseline built with a different embedding model, corpus or k gets compared anyway, and the result looks meaningful.

So retrieval quality degrades quietly between releases, and when someone does notice, nothing tells them where to look.

ragdoctor's answer: label every failing question with its root cause and the evidence for it, store gold as text spans that survive re-chunking, run with no LLM, and gate CI on changes that are statistically real.

## Why ragdoctor

"Recall dropped 4%" doesn't tell you what to fix. "These 3 questions newly fail, and here are the chunks they retrieved" does.

- **"Why" beats "what".** Every failure is labelled with the evidence that produced the label, so `ragdoctor explain <case_id>` can show its work.
- **Zero-key CI.** Metrics, gate and diagnosis are deterministic and run without an LLM: free, fast, and reproducible.
- **Test sets survive re-chunking.** Gold evidence is stored as **text spans**, not only chunk IDs. Re-chunking is the most common change to a RAG system, and it shouldn't invalidate your test set.
- **The baseline is a file in git.** It carries a fingerprint of your setup, so the pull request diff shows the change and a mismatched comparison is caught instead of passed silently.
- **It works with your current tools.** ragdoctor is the gate and diagnosis layer. It imports Ragas test sets and exports results to them, and it never asks you to drop your judge.

## Features

### In v0.1: "the gate"

| Feature | What it does |
| --- | --- |
| **Bring your own test set** | Load a JSONL of hand-written questions without the generator. This is the zero-LLM on-ramp. |
| **Synthetic test generation** (`[llm]`) | One chunk to one question, with a dedupe pass and a `--review` flag that prints samples. |
| **Test set review** | `ragdoctor testset review` lets you accept, reject or edit each question. You own the file. |
| **Two-callable integration** | Point ragdoctor at a `retrieve(q)` function and, optionally, an `answer(q, chunks)` function. Sync or async. |
| **Async + concurrency** | Calls your functions concurrently (default 8), with timeouts and per-case error capture. |
| **Re-chunk-proof matching** | Matches gold to retrieved chunks by ID when present, otherwise by normalized text overlap (configurable threshold). |
| **IR metrics** | Recall@k, MRR, nDCG (binary relevance) and hit rate, as pure functions checked against a reference IR library. |
| **Top-50 storage** | Keeps the top `fetch_k` (default 50) chunks per question, which feeds the classifier and the k-sweep. |
| **Rule-based failure classifier** | Labels each failure `retrieval_ranking`, `retrieval_chunking`, `retrieval_embedding`, `gold_not_indexed`, `context_ignored`, `hallucination` or `error`, with evidence. |
| **`explain`** | Shows why a single question failed: the rule that fired, gold rank, overlap scores. |
| **Per-question diff** | Lists the questions that newly fail and newly pass against the baseline, with their retrieved chunks. |
| **Noise-aware gate** | Gates on a bootstrap confidence interval and a maximum count of newly failing questions, not a raw metric delta. |
| **Run fingerprint** | Stores the test set hash, corpus hash, retriever config hash and k with every run, and refuses to compare mismatched runs. |
| **Git-committed baseline** | One small, pretty-printed JSON file (IDs, ranks and pass/fail, no chunk text) that diffs readably in a PR. |
| **Reports** | A rich terminal table and a single static HTML page: summary, diff, failure list. JSON output for tooling. |
| **Fixed exit codes** | `0`–`4`, documented and never changed, on Windows, macOS and Linux. |
| **`ragdoctor init`** | Scaffolds `ragdoctor.toml` and a `rag_adapter.py` stub. First run in under 5 minutes, no key. |
| **Copy-paste adapters** | Recipes for LangChain, LlamaIndex and a plain function, shipped as docs rather than dependencies. |
| **Plugin registries** | Add your own metric, classifier rule or (v0.2) judge with a decorator. |
| **LLM features** (`[llm]`) | Works with any LiteLLM model. Responses are cached, and a hard cost cap stops a run before it overspends. |

### Next: five features ranked by value per unit of effort

<a href="docs/images/features.svg"><img src="docs/images/features.svg" alt="Value versus effort chart. Do first, high value and low effort: 1, retriever A/B compare, and 2, GitHub Action with PR comment. Plan for, high value and medium effort: 4, production query import. Cheap adds: 3, k-sweep curve. Later: 5, corpus coverage audit." width="100%"></a>

1. **Retriever A/B compare** (`ragdoctor compare run_a run_b`). Answers the question users ask most, "is the new embedding model better?", by reusing the baseline diff. *v0.2*
2. **GitHub Action + PR comment.** Posts the metric table and the newly failing questions on the pull request, where adoption spreads. *v0.2*
3. **k-sweep curve.** Recall@1..50 from one run shows whether to raise k or fix ranking. It comes almost free from storing the top 50. *v0.2*
4. **Production query import.** Loads logged queries with no gold and either auto-labels gold with a judge or flags them for human labelling. Real questions, not only synthetic ones. *v1.0*
5. **Corpus coverage audit.** Lists documents no test question touches and near-duplicate chunks that split ranking. *v1.0*

Considered and left out for now: a pytest plugin (`Gate.check` already works inside pytest) and a hosted dashboard.

## Install

```bash
pip install ragdoctor            # core: metrics, diagnosis, gate. No API key.
pip install "ragdoctor[llm]"     # adds test generation and (v0.2) LLM judges
```

Python 3.10–3.13.

## Quickstart

```bash
ragdoctor init                   # writes ragdoctor.toml + rag_adapter.py
```

Fill in `rag_adapter.py` with your retriever:

```python
# rag_adapter.py
def retrieve(question: str) -> list[dict]:          # or list[rd.Chunk], or async def
    hits = my_vectorstore.search(question, k=50)
    return [{"text": h.text, "id": h.id, "score": h.score} for h in hits]

def answer(question: str, chunks) -> str:           # optional
    return my_llm_chain(question, chunks)
```

Then run it, save a baseline, and gate on it in CI:

```bash
ragdoctor run                    # evaluate, print the table, save the run
ragdoctor baseline save          # this run becomes tests/rag/baseline.json; commit it
ragdoctor check                  # run + gate; the exit code fails CI on a regression
```

Chunk IDs are optional. Text-overlap matching means you don't have to expose them.

## Python API

`evaluate()` is the whole public surface for v0.1.

```python
import ragdoctor as rd

testset = rd.load_testset("tests/rag/testset.jsonl")
report = rd.evaluate(testset, retrieve=retrieve, answer=answer, k=[1, 5, 10])

report.print()                         # rich table
report.to_html("rag_report.html")

gate = rd.Gate.from_baseline("tests/rag/baseline.json", max_drop={"recall@5": 0.02})
result = gate.check(report)
assert result.passed, result.summary()  # works inside pytest too
```

## CLI

| Command | What it does |
| --- | --- |
| `ragdoctor init` | Writes `ragdoctor.toml` and a `rag_adapter.py` stub |
| `ragdoctor testset generate docs/ -n 100 -o testset.jsonl` | Generates questions from your documents (needs `[llm]`) |
| `ragdoctor testset review testset.jsonl` | Accept, reject or edit each question |
| `ragdoctor run` | Evaluate, print the table, save the run |
| `ragdoctor run --html report.html --json run.json` | Also write the HTML and JSON reports |
| `ragdoctor baseline save` | Make the current run the baseline |
| `ragdoctor check` | Run and gate; sets the exit code for CI |
| `ragdoctor compare runs/a.json runs/b.json` | Per-question diff between two runs |
| `ragdoctor explain <case_id>` | Why this question failed, with evidence |

## Exit codes

Fixed, documented, and never changed: CI scripts depend on them.

| Code | Meaning |
| --- | --- |
| `0` | Pass |
| `1` | Regression against the baseline |
| `2` | Config or usage error |
| `3` | Your callable raised on more than N% of cases |
| `4` | Fingerprint mismatch with the baseline (override with `--allow-mismatch`) |

## Test set format

A test set is a JSONL file you own and can edit by hand. Gold evidence is a **verbatim text span** from a source document, with an optional chunk ID that is used first when your retriever returns IDs.

```json
{"id": "q_7f3a", "question": "How long are refunds available after purchase?", "gold_answer": "30 days", "evidence": [{"doc_id": "policies/refunds.md", "text": "Customers may request a full refund within 30 days of purchase.", "chunk_id": null}], "source": "human", "tags": ["billing"]}
```

| Field | Notes |
| --- | --- |
| `id` | Stable hash of the question text |
| `question` | The query sent to `retrieve()` |
| `gold_answer` | Optional; used by the answer checks |
| `evidence` | One or more spans; in v0.1 any span found counts as a hit, and "all spans found" is reported separately |
| `source` | `synthetic`, `human` or `prod`. Metrics are split by source so easy synthetic questions can't hide weak results |
| `tags`, `meta` | Free-form |

Every persisted file carries a `schema_version`.

**Matching rules.** Text is normalized (NFKC, casefold, collapsed whitespace) before every match. A retrieved chunk is a hit when it covers at least `text_match_threshold` (default 0.6) of the gold span. Spans shorter than about 30 characters need an exact normalized match, since fuzzy overlap gives false hits on short text. Duplicate chunks are deduped by normalized text before ranking. If the retriever returns fewer than k chunks, ragdoctor scores what it got and warns once.

## Failure classifier

<a href="docs/images/classifier.svg"><img src="docs/images/classifier.svg" alt="Decision tree. If the callable raised or timed out, the label is error. If gold is not in the top 50: with no corpus the label is retrieval_embedding with corpus_checked false; if no chunk contains the gold span, gold_not_indexed; if no chunk holds at least 60 percent of the span, retrieval_chunking; otherwise retrieval_embedding. If gold is in the top 50 but not the top k, retrieval_ranking. If gold is in the top k and the answer is not wrong, pass. If the answer is wrong and uses other chunks, context_ignored; otherwise hallucination." width="100%"></a>

Rules run in a fixed order and the first match wins. Inputs are the test case, the run result (top 50 chunks, ranks, answer), k, and optionally your corpus through an `iter_chunks()` callable for span lookup.

| Label | When | What to try |
| --- | --- | --- |
| `error` | Your callable raised or timed out | Fix the callable |
| `retrieval_ranking` | Gold ranked between k and 50 | A reranker, hybrid search, or a bigger k |
| `gold_not_indexed` | No chunk in the corpus contains the gold span | Stale test set, or an ingestion bug |
| `retrieval_chunking` | The span is split across chunks, none holding ≥ 60% of it | Chunk size, overlap, or splitter |
| `retrieval_embedding` | One chunk holds the span but wasn't retrieved | Embedding model, query rewriting |
| `context_ignored` | Gold retrieved, but the answer follows another chunk | Prompt, context order, distractors |
| `hallucination` | Gold retrieved, and the answer isn't supported by any chunk | Prompt, model, grounding |

Without a corpus, chunking and embedding problems can't be told apart, so the case is labelled `retrieval_embedding` with `{"corpus_checked": false}`.

The two answer checks are lexical in v0.1 (token-F1 below 0.3 against the gold answer) and carry `confidence: "rule"`. In v0.2 an LLM judge replaces them with `confidence: "judge"`. Unanswerable questions (`expected: none`) are skipped in v0.1; v0.2 scores refusals.

## The gate

A gate that cries wolf gets disabled after its first false alarm. With 50 questions, one flipped question moves recall@5 by 2 points, so ragdoctor doesn't gate on a raw delta.

- **Bootstrap confidence interval** on each gated metric, plus `max_newly_failing`, a cap on the number of questions that newly fail.
- **Per-question diff**: the gate reports which questions newly fail and newly pass, not just the numbers.
- **Fingerprints**: a baseline built with a different test set, corpus, retriever config or k is detected (exit code `4`), not silently compared.
- **Small-set warning** when the test set has fewer than 50 questions.

**Baseline storage.** The baseline is one pretty-printed JSON file committed to git. It holds the run report without retrieved chunk text (IDs, ranks and per-case pass/fail only), so it stays small and diffs cleanly. Full runs go to `.ragdoctor/runs/`, which is gitignored.

## Configuration

TOML, in `ragdoctor.toml` or under `[tool.ragdoctor]` in `pyproject.toml`.

```toml
[target]
retrieve = "rag_adapter:retrieve"
answer   = "rag_adapter:answer"     # optional
config   = { embedding = "text-embedding-3-small", chunk_size = 512 }  # hashed into the fingerprint

[testset]
path = "tests/rag/testset.jsonl"

[eval]
k = [1, 5, 10]
fetch_k = 50
concurrency = 8
match = "auto"                      # id | text | auto
text_match_threshold = 0.6

[gate]
baseline = "tests/rag/baseline.json"
max_drop = { "recall@5" = 0.02, "mrr" = 0.03 }
max_newly_failing = 2
use_bootstrap = true

[llm]
model = "openai/gpt-4o-mini"        # any LiteLLM model id
cache_dir = ".ragdoctor/cache"
max_cost_usd = 5.0
```

## Plugins

Plain registries with decorators. Entry-point discovery (the `ragdoctor.plugins` group) arrives in v0.2.

```python
@rd.metric("precision@k", per_k=True)
def precision_at_k(case: rd.CaseResult, k: int) -> float: ...

@rd.classifier(priority=50)          # rules run in priority order; first match wins
def stale_doc_rule(case, ctx) -> rd.Failure | None: ...

@rd.judge("faithfulness")            # v0.2: (question, answer, chunks) -> score 0..1 + reason
class MyJudge(rd.Judge): ...
```

## How ragdoctor compares

Overlap with existing tools is high on metrics and test generation. The gap ragdoctor fills is **retrieval-specific diagnosis plus a noise-aware, zero-LLM CI gate**.

| Tool | Strong at | Where ragdoctor differs |
| --- | --- | --- |
| Ragas | Synthetic test sets, LLM-judged faithfulness, context precision/recall | Its metrics mostly need an LLM; no baseline gate; no chunking-vs-ranking diagnosis |
| DeepEval | Pytest-style LLM tests, many judge metrics | Judge-centric, per-test thresholds; no baseline diff or retrieval root cause |
| TruLens | Tracing and feedback functions during development | Observability and dashboards, not a CI gate |
| promptfoo | Config-driven prompt and model comparisons, CI | Prompt-level, not retrieval-level; no chunk metrics or failure taxonomy |
| BEIR / ranx / pytrec_eval | Exact IR metrics | Libraries, not a workflow; ragdoctor uses them as references in its own tests |

This comparison reflects each tool as of mid-2026. Check their current docs before relying on it.

## Roadmap

<a href="docs/images/roadmap.svg"><img src="docs/images/roadmap.svg" alt="Timeline. v0.1, the gate, ships in week 1 with no LLM, with week 2 as a docs buffer. v0.2, the doctor, runs about weeks 3 to 6: judges, PR comment, compare, k-sweep. v1.0, stable, freezes formats and API once 3 or more teams use it." width="100%"></a>

**v0.1, "the gate"** (week 1, plus a buffer week for docs)
- `pip install ragdoctor`, `ragdoctor init`, then `check` works on the toy example in under 5 minutes, with no API key.
- Recall@k, MRR, nDCG and hit rate match a reference IR library on fixtures.
- Exit codes 0–4 work on Windows, macOS and Linux CI.
- The classifier emits every retrieval label with evidence, and `explain` works.
- Basic `testset generate` works behind `[llm]`.

**v0.2, "the doctor"** (around weeks 3–6)
- LLM judges for faithfulness and groundedness; judge-based `context_ignored` and `hallucination`.
- GitHub Action with a PR comment, `compare`, and the k-sweep curve.
- Entry-point plugins; Ragas test-set import and export.
- Richer HTML report (charts, filters); scored refusals for unanswerable questions.

**v1.0, "stable"** (when three or more outside teams use it in CI)
- Test set, baseline and config formats frozen, with migration tooling for older `schema_version`s.
- Public API frozen under semver; a docs site with three framework recipes.
- Production-query import and the corpus coverage audit.


## License

Apache-2.0.
