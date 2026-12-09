from types import SimpleNamespace as NS
from eka.citations import cite_label, extract, validate


def hit(file, loc): return NS(chunk={"file": file, "loc": loc})
HITS = [hit("pdf/leave_policy.pdf", "p.4"), hit("csv/faq.csv", "row 1")]


def test_label_uses_basename():
    assert cite_label("pdf/leave_policy.pdf", "p.4") == "[leave_policy.pdf, p.4]"


def test_extract_pdf_and_csv_citations():
    assert extract("A [leave_policy.pdf, p.4]. B [faq.csv, row 12].") == [("leave_policy.pdf", "p.4"), ("faq.csv", "row 12")]


def test_valid_citation_passes_and_coverage_full():
    v = validate("Leave needs 14 days notice. [leave_policy.pdf, p.4]", HITS)
    assert v.ok and v.valid == [("leave_policy.pdf", "p.4")] and v.coverage == 1.0


def test_invented_citation_is_stripped_and_not_ok():
    v = validate("Made up fact. [secret_plan.pdf, p.9]", HITS)
    assert not v.ok and v.invalid and "secret_plan" not in v.cleaned


def test_wrong_page_of_real_file_is_invalid():
    assert not validate("Fact. [leave_policy.pdf, p.2]", HITS).ok


def test_mixed_keeps_valid_drops_invalid_and_partial_coverage():
    v = validate("Fact one. [faq.csv, row 1] Fact two. [ghost.pdf, p.1] Fact three without source.", HITS)
    assert v.ok and v.invalid == [("ghost.pdf", "p.1")] and "ghost" not in v.cleaned and 0 < v.coverage < 1


def test_no_citation_at_all_is_not_ok():
    assert not validate("Plain answer.", HITS).ok
