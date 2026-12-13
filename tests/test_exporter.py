import json
from types import SimpleNamespace as NS
from unittest.mock import create_autospec

import pytest
from codegrade._api.assignment import AssignmentService
from codegrade._api.auto_test import AutoTestService

from codegrade_exporter.exporter import (
    AssignmentExporter,
    NotAvailable,
    folder_name,
    safe_filename,
)


class Model(NS):
    def to_dict(self):
        return dict(vars(self))


@pytest.fixture
def client():
    # Autospec checks our calls against the real signatures of the CodeGrade library.
    client = NS(
        assignment=create_autospec(AssignmentService, instance=True),
        auto_test=create_autospec(AutoTestService, instance=True),
    )
    client.assignment.get.return_value = Model(id=7, auto_test_id=3, has_description=True)
    return client


@pytest.fixture
def exporter(client, tmp_path):
    return AssignmentExporter(client, 7, tmp_path)


def test_settings(exporter, tmp_path):
    exporter.export_settings()
    assert json.loads((tmp_path / "assignment.json").read_text())["id"] == 7


@pytest.mark.parametrize(
    ("content", "name"),
    [
        (b"# Hi", "description.md"),
        (b"<p>Hi</p>", "description.html"),
        (b"%PDF-1", "description.pdf"),
    ],
)
def test_description(client, exporter, tmp_path, content, name):
    client.assignment.get_description.return_value = content
    assert exporter.export_description() == [tmp_path / name]
    assert (tmp_path / name).read_bytes() == content


def test_rubric(client, exporter, tmp_path):
    client.assignment.get_rubric.return_value = iter([Model(header="Style")])
    exporter.export_rubric()
    assert json.loads((tmp_path / "rubric.json").read_text()) == [{"header": "Style"}]


def test_fixtures_with_the_same_name_are_both_kept(client, exporter, tmp_path):
    fixtures = [NS(id="1", name="test.py"), NS(id="2", name="test.py")]
    client.auto_test.get.return_value = NS(id=3, fixtures=fixtures)
    client.auto_test.get_fixture.side_effect = [b"one", b"two"]
    exporter.export_fixtures()
    assert (tmp_path / "fixtures/test.py").read_bytes() == b"one"
    assert (tmp_path / "fixtures/test (2).py").read_bytes() == b"two"


def test_template_keeps_directories(client, exporter, tmp_path):
    source = NS(name="src", entries=[NS(id="2", name="main.py")])
    root = NS(name="root", entries=[NS(id="1", name="README"), source])
    client.assignment.get_template.return_value = NS(files=root)
    client.assignment.get_template_file.side_effect = lambda **kw: kw["file_id"].encode()
    exporter.export_template()
    assert (tmp_path / "template/README").read_bytes() == b"1"
    assert (tmp_path / "template/src/main.py").read_bytes() == b"2"


def test_missing_parts(client, exporter):
    client.assignment.get.return_value = NS(auto_test_id=None, has_description=False)
    client.assignment.get_rubric.return_value = iter([])
    client.assignment.get_template.return_value = NS(files=None)
    for export in (
        exporter.export_description,
        exporter.export_rubric,
        exporter.export_auto_test,
        exporter.export_fixtures,
        exporter.export_template,
    ):
        with pytest.raises(NotAvailable):
            export()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("main.py", "main.py"),
        ("..", "unnamed"),
        ("../../etc/passwd", ".._.._etc_passwd"),
        ("a:b?.txt", "a_b_.txt"),
        ("CON.txt", "_CON.txt"),
        (".gitignore", ".gitignore"),
        ("", "unnamed"),
    ],
)
def test_safe_filename(name, expected):
    assert safe_filename(name) == expected


@pytest.mark.parametrize(
    ("name", "expected"), [("Week 1: Loops / Lists", "week-1-loops-lists-7"), ("???", "7")]
)
def test_folder_name(name, expected):
    assert folder_name(NS(id=7, name=name)) == expected
