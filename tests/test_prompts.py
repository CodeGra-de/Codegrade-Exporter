import pytest

from codegrade_exporter import prompts
from codegrade_exporter.prompts import Choice, GoBack, select, select_many
from codegrade_exporter.terminal import parse_keys

CITIES = [Choice(i, name) for i, name in enumerate(["Amsterdam", "Delft", "New York", "Jakarta"])]


@pytest.fixture
def type_keys(monkeypatch):
    def install(text):
        keys = iter(parse_keys(text))

        class FakeReader:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def read(self):
                return next(keys)

        monkeypatch.setattr(prompts, "KeyReader", FakeReader)

    return install


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        ("\r", 0),
        ("\033[B\r", 1),
        ("\033[A\r", 3),
        ("new york\r", 2),
        ("jak\r", 3),
        ("del\t\r", 1),
        ("xyz\r\x15del\r", 1),
        ("delft\033\r", 0),
        ("new yo\x17\x17jak\r", 3),
    ],
)
def test_select(type_keys, keys, expected):
    type_keys(keys)
    assert select("City", CITIES) == expected


def test_select_starts_with_query(type_keys):
    type_keys("\r")
    assert select("City", CITIES, query="delf") == 1


def test_escape_on_empty_query_goes_back(type_keys):
    type_keys("x\033\033")
    with pytest.raises(GoBack):
        select("City", CITIES)


def test_select_many(type_keys):
    type_keys(" \033[B \r")
    assert select_many("Cities", CITIES) == [2, 3]


def test_select_many_needs_a_selection(type_keys):
    type_keys("a\r \r")
    assert select_many("Cities", CITIES) == [0]


def test_select_many_respects_defaults(type_keys):
    type_keys("\r")
    assert select_many("Cities", [Choice(1, "Delft"), Choice(2, "Leiden", selected=False)]) == [1]
