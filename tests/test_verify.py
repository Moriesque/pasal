from app.llm import Draft, verify


def test_keeps_only_citations_that_were_sent():
    d = verify(Draft(True, [{"text": "Saldo maksimal Rp2.000.000.", "cites": [7, 99]}], ""), {7, 8})
    assert d.paragraphs == [{"text": "Saldo maksimal Rp2.000.000.", "cites": [7]}]
    assert d.dropped == [99]


def test_paragraph_without_a_valid_citation_is_dropped():
    d = verify(Draft(True, [{"text": "Klaim tanpa sumber.", "cites": [42]}, {"text": "Ada sumber.", "cites": [1]}], ""), {1})
    assert [p["text"] for p in d.paragraphs] == ["Ada sumber."]


def test_nothing_left_means_not_answerable():
    d = verify(Draft(True, [{"text": "Karangan.", "cites": [5]}], ""), {1, 2})
    assert d.answerable is False and d.paragraphs == []
    assert d.note


def test_model_saying_not_answerable_is_respected():
    d = verify(Draft(False, [{"text": "x", "cites": [1]}], "Tidak dibahas."), {1})
    assert d.answerable is False and d.paragraphs == [] and d.note == "Tidak dibahas."
