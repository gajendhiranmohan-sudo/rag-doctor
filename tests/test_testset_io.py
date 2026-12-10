from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from ragdoctor import Evidence, TestCase, TestSet, TestSetError, load_testset, save_testset

GOOD = '{"question": "How much is a ride?", "evidence": [{"doc_id": "p", "text": "2 euros."}]}'


def write(tmp_path: Path, text: str, name: str = "t.jsonl", encoding: str = "utf-8") -> Path:
    p = tmp_path / name
    p.write_bytes(text.encode(encoding))
    return p


# --- round trips --------------------------------------------------------


def test_toy_testset_round_trips_byte_for_byte(toy_testset_path: Path, tmp_path: Path):
    out = save_testset(load_testset(toy_testset_path), tmp_path / "copy.jsonl")
    assert out.read_bytes() == toy_testset_path.read_bytes()


def test_saved_file_is_lf_utf8_with_header(tmp_path: Path):
    ts = TestSet(cases=[TestCase(question="Où est la gare ?", expected="none")])
    raw = save_testset(ts, tmp_path / "t.jsonl").read_bytes()
    assert b"\r\n" not in raw
    assert raw.startswith(b'{"schema_version": 1}\n')
    assert "Où est la gare ?".encode() in raw  # not \u-escaped, stays hand-editable


def test_save_accepts_an_iterable_of_cases(tmp_path: Path):
    cases = [TestCase(question="Who?", expected="none")]
    assert len(load_testset(save_testset(cases, tmp_path / "t.jsonl"))) == 1


_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",)), min_size=1, max_size=40
).filter(lambda s: s.strip())


@settings(max_examples=50, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(
    questions=st.lists(_text, min_size=1, max_size=5, unique_by=lambda s: s),
    span=_text,
    tags=st.lists(st.text(max_size=8), max_size=3),
)
def test_any_valid_testset_round_trips(tmp_path: Path, questions, span, tags):
    cases = [
        TestCase(id=f"c{i}", question=q, evidence=[Evidence(doc_id="d", text=span)], tags=tags)
        for i, q in enumerate(questions)
    ]
    p = save_testset(TestSet(cases=cases), tmp_path / "h.jsonl")
    assert load_testset(p).cases == cases
    assert save_testset(load_testset(p), tmp_path / "h2.jsonl").read_bytes() == p.read_bytes()


# --- tolerant reading ---------------------------------------------------


def test_line_separator_characters_inside_strings(tmp_path: Path):
    # U+2028 and U+0085 are valid raw inside JSON strings; they must not split lines.
    case = TestCase(
        question="Line\u2028sep\u0085?", evidence=[Evidence(doc_id="d", text="a\u2028b")]
    )
    p = save_testset([case], tmp_path / "t.jsonl")
    assert load_testset(p).cases == [case]


def test_header_is_optional(tmp_path: Path):
    ts = load_testset(write(tmp_path, GOOD + "\n"))
    assert ts.schema_version == 1
    assert len(ts) == 1


def test_bom_blank_lines_and_crlf_are_tolerated(tmp_path: Path):
    p = write(tmp_path, '{"schema_version": 1}\r\n\r\n' + GOOD + "\r\n\r\n", encoding="utf-8-sig")
    assert len(load_testset(p)) == 1


def test_empty_file_is_an_empty_testset(tmp_path: Path):
    assert len(load_testset(write(tmp_path, ""))) == 0


# --- errors name the file and line -------------------------------------


def test_invalid_json_reports_line(tmp_path: Path):
    p = write(tmp_path, GOOD + "\n{not json}\n")
    with pytest.raises(TestSetError, match=r"t\.jsonl:2: invalid JSON") as exc:
        load_testset(p)
    assert exc.value.line == 2


def test_validation_error_reports_line_and_field(tmp_path: Path):
    p = write(tmp_path, '{"schema_version": 1}\n{"question": "q?", "source": "web"}\n')
    with pytest.raises(TestSetError, match=r":2: .*source"):
        load_testset(p)


def test_non_object_line(tmp_path: Path):
    with pytest.raises(TestSetError, match=":1: each line must be a JSON object"):
        load_testset(write(tmp_path, "[1, 2]\n"))


def test_unknown_schema_version_is_rejected(tmp_path: Path):
    with pytest.raises(TestSetError, match=r"unsupported schema_version 2.*upgrade ragdoctor"):
        load_testset(write(tmp_path, '{"schema_version": 2}\n' + GOOD + "\n"))


def test_header_must_come_first(tmp_path: Path):
    with pytest.raises(TestSetError, match=":2: the schema_version header must be the first"):
        load_testset(write(tmp_path, GOOD + '\n{"schema_version": 1}\n'))


def test_duplicate_ids_are_rejected(tmp_path: Path):
    with pytest.raises(TestSetError, match=r":2: duplicate case id .*first on line 1"):
        load_testset(write(tmp_path, GOOD + "\n" + GOOD + "\n"))


def test_missing_file(tmp_path: Path):
    with pytest.raises(TestSetError, match="file not found"):
        load_testset(tmp_path / "nope.jsonl")


def test_not_utf8(tmp_path: Path):
    p = tmp_path / "latin1.jsonl"
    p.write_bytes('{"question": "café?"}'.encode("latin-1"))
    with pytest.raises(TestSetError, match="not valid UTF-8"):
        load_testset(p)
