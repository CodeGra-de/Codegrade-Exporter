from types import SimpleNamespace as NS

import pytest
from codegrade.errors import ApiResponseError

from codegrade_exporter import cli
from codegrade_exporter.exporter import NotAvailable, Part

COURSE = NS(id=5, name="Programming")
WEEKS = [NS(id=1, name="Loops"), NS(id=2, name="Loops"), NS(id=3, name="Lists")]


def api_error(status):
    return ApiResponseError(response=NS(status_code=status, json=dict))


def write_settings(exporter):
    return [exporter._write(exporter._directory / "assignment.json", b"{}")]


def part_failing_for(assignment_id, exc):
    def export(exporter):
        if exporter._id == assignment_id:
            raise exc
        return []

    return Part("Rubric", "", export)


def export(tmp_path, *parts):
    parts = [Part("Settings", "", write_settings), *parts]
    return cli.export_course(None, COURSE, WEEKS, parts, tmp_path)


def test_every_assignment_gets_its_own_folder(tmp_path):
    assert export(tmp_path)
    files = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.json")}
    assert files == {
        f"codegrade-export-programming-5/{name}/assignment.json"
        for name in ("loops-1", "loops-2", "lists-3")
    }


def test_a_failure_does_not_stop_the_rest(tmp_path, capsys):
    assert not export(tmp_path, part_failing_for(1, api_error(500)))
    assert len(list(tmp_path.rglob("*.json"))) == 3
    assert "1 assignment could not be exported completely" in capsys.readouterr().out


@pytest.mark.parametrize("exc", [NotAvailable("no rubric"), api_error(404)])
def test_missing_parts_are_not_failures(tmp_path, exc):
    assert export(tmp_path, part_failing_for(1, exc))


def test_expired_session_stops_the_export(tmp_path):
    with pytest.raises(ApiResponseError):
        export(tmp_path, part_failing_for(2, api_error(401)))
    assert len(list(tmp_path.rglob("*.json"))) == 2


def test_whole_course_is_offered_first(monkeypatch):
    offered = []
    monkeypatch.setattr(
        cli, "select", lambda _, choices: offered.extend(choices) or choices[0].value
    )
    client = NS(course=NS(get_assignments=lambda **_: iter(WEEKS)))
    assert cli.choose_assignments(client, COURSE) == WEEKS
    assert [c.label for c in offered] == ["Whole course", "Loops", "Loops", "Lists"]
