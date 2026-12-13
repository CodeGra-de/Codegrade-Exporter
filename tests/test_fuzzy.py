import pytest

from codegrade_exporter.fuzzy import fold, match_positions, search

NAMES = [
    ("Eindhoven University of Technology", "TU/e"),
    ("Leiden University",),
    ("Hogeschool Leiden",),
    ("Malmö University",),
    ("MIT",),
    ("Mitchell Community College",),
    ("Stanford University",),
    ("University of Michigan",),
    ("Universiteit van Amsterdam", "uva"),
]


def find(query):
    return [item[0] for item in search(query, NAMES, lambda item: item)]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("eindhoven", "Eindhoven University of Technology"),
        ("EUT", "Eindhoven University of Technology"),
        ("tu/e", "Eindhoven University of Technology"),
        ("malmo", "Malmö University"),
        ("mit", "MIT"),
        ("amsterdam univ", "Universiteit van Amsterdam"),
        ("uva", "Universiteit van Amsterdam"),
        ("stanfrod", "Stanford University"),
        ("mchgn", "University of Michigan"),
    ],
)
def test_best_match(query, expected):
    assert find(query)[0] == expected


def test_name_starting_with_query_ranks_first():
    assert find("leiden") == ["Leiden University", "Hogeschool Leiden"]


def test_blank_query_keeps_everything_in_order():
    assert find("  ") == [item[0] for item in NAMES]


def test_no_match():
    assert find("zzzz") == []


@pytest.mark.parametrize("text", ["Malmö", "Straße", "İstanbul", "ﬁne", "København", "東京"])
def test_fold_keeps_length(text):
    assert len(fold(text)) == len(text)


def test_match_positions_prefer_word_starts():
    assert match_positions("art", "Smart Arts") == {6, 7, 8}
