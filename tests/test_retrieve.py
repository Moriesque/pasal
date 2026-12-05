from app.retrieve import DEFINITION, expand


def test_everyday_words_are_expanded_to_regulation_terms():
    assert "pendanaan bersama" in expand("Berapa bunga pinjol?")
    assert "uang elektronik" in expand("Saldo e-wallet maksimal")


def test_definition_questions_are_detected():
    assert DEFINITION.search("Apa itu agregasi jasa keuangan?")
    assert not DEFINITION.search("Berapa modal disetor pinjol?")
