from app import llm


def test_mode_follows_the_key(monkeypatch):
    monkeypatch.delenv("AI_API_KEY", raising=False)
    assert llm.mode() == "search"
    monkeypatch.setenv("AI_API_KEY", "sk-test")
    assert llm.mode() == "answer"
