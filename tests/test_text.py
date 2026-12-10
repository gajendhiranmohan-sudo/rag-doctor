from ragdoctor.text import normalize, stable_id


def test_normalize_unicode_case_and_whitespace():
    # NFKC folds the "ﬁ" ligature and full-width digits; casefold handles ß.
    assert (
        normalize("  The \ufb01rst\tRIDE\n costs \uff12 euros  ") == "the first ride costs 2 euros"
    )
    assert normalize("Straße") == normalize("STRASSE")


def test_normalize_is_idempotent():
    s = "\uff21  b\u00a0C"
    assert normalize(normalize(s)) == normalize(s)


def test_stable_id_ignores_formatting_but_not_wording():
    assert stable_id("How much is a ride?") == stable_id("  how much is a  RIDE? ")
    assert stable_id("How much is a ride?") != stable_id("How much is a bike?")
    assert stable_id("x").startswith("q_")
    assert len(stable_id("x")) == 2 + 12
