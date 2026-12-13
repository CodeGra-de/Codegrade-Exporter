from codegrade_exporter.terminal import parse_keys, style, truncate


def test_parse_keys():
    assert parse_keys("a b\r") == ["a", " ", "b", "enter"]
    assert parse_keys("\033[A\033OB\033[5~") == ["up", "down", "pageup"]
    assert parse_keys("\033") == ["escape"]
    assert parse_keys("\x17\x15\x7f\t") == ["delete-word", "clear", "backspace", "tab"]


def test_unknown_sequences_are_ignored():
    assert parse_keys("\033[1;5Cx\x01") == ["x"]


def test_truncate(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    assert truncate("short", 5) == "short"
    assert truncate("too long", 5) == "too …"
    assert truncate("東京大学", 5) == "東京…"


def test_truncate_ignores_escape_codes(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    text = style("short", "\033[1m")
    assert truncate(text, 5) == text
