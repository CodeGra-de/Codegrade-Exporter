import io
import json
import zipfile
from datetime import datetime
from types import SimpleNamespace as NS
from typing import get_args, get_type_hints
from unittest.mock import create_autospec

import pytest
from codegrade._api.assignment import AssignmentService
from codegrade._api.auto_test import AutoTestService
from codegrade._api.file import FileService
from codegrade._api.submission import SubmissionService
from codegrade._api.user import UserService
from codegrade.models.group_user import GroupUser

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
        file=create_autospec(FileService, instance=True),
        submission=create_autospec(SubmissionService, instance=True),
        user=create_autospec(UserService, instance=True),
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


GROUP = get_args(get_type_hints(GroupUser)["type"])[0]


def submission(id, day, kind="normal"):
    return NS(id=id, created_at=datetime(2026, 3, day, 14, 5), user=NS(type=kind))


def zip_of(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.fixture
def submit(client):
    def install(*submissions, files=None):
        client.user.get.return_value = NS(id=42)
        client.assignment.get_submissions_by_user.return_value = iter(submissions)
        client.submission.get.side_effect = lambda submission_id, **_: NS(name=str(submission_id))
        client.file.download.side_effect = lambda filename: zip_of(
            files or {"src/main.py": filename}
        )

    return install


def exported(tmp_path):
    root = tmp_path / "submissions"
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def test_latest_submission(client, exporter, submit, tmp_path):
    submit(submission(1, 1), submission(3, 9), submission(2, 5))
    exporter.export_latest_submission()
    assert exported(tmp_path) == {"2026-03-09-1405-3/src/main.py"}
    assert client.assignment.get_submissions_by_user.call_args.kwargs["user_id"] == 42


def test_group_submission_counts_as_latest(exporter, submit, tmp_path):
    submit(submission(1, 9), submission(2, 5, GROUP))
    exporter.export_latest_submission()
    assert exported(tmp_path) == {"2026-03-05-1405-2/src/main.py"}


def test_older_submissions_leave_out_the_latest(exporter, submit, tmp_path):
    submit(submission(1, 1), submission(3, 9), submission(2, 5))
    exporter.export_older_submissions()
    assert exported(tmp_path) == {
        "2026-03-01-1405-1/src/main.py",
        "2026-03-05-1405-2/src/main.py",
    }


def test_submission_cannot_write_outside_its_folder(exporter, submit, tmp_path):
    submit(submission(1, 1), files={"../../../evil.py": "x", "/abs.py": "x", "empty/": ""})
    written = exporter.export_latest_submission()
    root = (tmp_path / "submissions").resolve()
    assert len(written) == 2
    assert all(path.resolve().is_relative_to(root) for path in written)


def test_no_submissions(exporter, submit):
    submit()
    for export in (exporter.export_latest_submission, exporter.export_older_submissions):
        with pytest.raises(NotAvailable):
            export()
