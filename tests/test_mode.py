from app import llm


def test_mode_follows_the_key(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert llm.mode() == "search"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert llm.mode() == "answer"
