"""The dashboard: every Application on record, and the records that cannot be read."""

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from conftest import Answer, WriteApplication, look


def test_an_application_written_by_hand_is_listed(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    write_application(
        "tuhh/2026-09-01-research-engineer-fluid-dynamics",
        """\
company: TUHH
role: Research Engineer, Fluid Dynamics
date: 2026-09-01
status: waiting
""",
    )

    page = look(dashboard, "/api/applications")

    assert page["applications"] == [
        {
            "folder": "tuhh/2026-09-01-research-engineer-fluid-dynamics",
            "company": "TUHH",
            "role": "Research Engineer, Fluid Dynamics",
            "date": "2026-09-01",
            "status": "waiting",
            "sent_on": None,
        }
    ]
    assert page["problems"] == []


def statuses(page: Answer) -> list[str]:
    return [each["status"] for each in page["applications"]]


def test_editing_the_file_by_hand_shows_on_reload(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    folder = "tuhh/2026-09-01-research-engineer-fluid-dynamics"
    record = "company: TUHH\nrole: Research Engineer\ndate: 2026-09-01\nstatus: {status}\n"
    write_application(folder, record.format(status="waiting"))
    assert statuses(look(dashboard, "/api/applications")) == ["waiting"]

    write_application(folder, record.format(status="interview"))

    assert statuses(look(dashboard, "/api/applications")) == ["interview"]


def test_an_empty_data_directory_renders_an_empty_dashboard(dashboard: TestClient) -> None:
    page = look(dashboard, "/api/applications")

    assert page["applications"] == []
    assert page["problems"] == []


def test_every_page_carries_todays_date(dashboard: TestClient) -> None:
    assert look(dashboard, "/api/shell")["today"] == "2026-09-18"


@pytest.mark.parametrize(
    ("record", "complaint"),
    [
        ("company: [unclosed\n", "application.yaml is not valid YAML"),
        ("just a sentence\n", "application.yaml is not a mapping of fields to values"),
        ("role: Engineer\ndate: 2026-09-01\nstatus: todo\n", "company is missing or is not text"),
        (
            "company: ACME\nrole: Engineer\ndate: next week\nstatus: todo\n",
            "date is missing or is not a date written as YYYY-MM-DD",
        ),
        (
            "company: ACME\nrole: Engineer\ndate: 2026-09-01\nstatus: sent\n",
            "status is 'sent', expected one of: todo, waiting, interview, closed",
        ),
    ],
)
def test_a_malformed_record_is_shown_as_a_problem_beside_the_healthy_ones(
    dashboard: TestClient, write_application: WriteApplication, record: str, complaint: str
) -> None:
    write_application(
        "tuhh/2026-09-01-research-engineer",
        "company: TUHH\nrole: Research Engineer\ndate: 2026-09-01\nstatus: todo\n",
    )
    write_application("acme/2026-09-02-engineer", record)

    page = look(dashboard, "/api/applications")

    assert [each["company"] for each in page["applications"]] == ["TUHH"]
    (problem,) = page["problems"]
    assert problem["name"] == "acme/2026-09-02-engineer"
    assert problem["reason"].startswith(complaint)


def test_a_folder_with_no_record_is_shown_as_a_problem(
    dashboard: TestClient, data_dir: Path
) -> None:
    (data_dir / "applications" / "acme" / "2026-09-02-engineer").mkdir(parents=True)

    assert look(dashboard, "/api/applications")["problems"] == [
        {
            "name": "acme/2026-09-02-engineer",
            "reason": "the folder has no application.yaml",
        }
    ]


def test_a_record_placed_at_the_wrong_depth_is_shown_as_a_problem(
    dashboard: TestClient, data_dir: Path
) -> None:
    misplaced = data_dir / "applications" / "acme" / "application.yaml"
    misplaced.parent.mkdir(parents=True)
    misplaced.write_text("company: ACME\nrole: Engineer\ndate: 2026-09-02\nstatus: todo\n")

    page = look(dashboard, "/api/applications")

    assert page["applications"] == []
    (problem,) = page["problems"]
    assert problem["name"] == "acme"
    assert "not inside a company folder and a dated-role folder" in problem["reason"]


def test_answers_go_out_compressed_to_a_browser_that_takes_it(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    """A phone on the move fetches a page a fifth of the size."""
    for day in range(1, 10):
        write_application(
            f"tuhh/2026-09-0{day}-research-engineer",
            f"company: TUHH\nrole: Research Engineer\ndate: 2026-09-0{day}\nstatus: todo\n",
        )

    answer = dashboard.get("/api/applications", headers={"Accept-Encoding": "gzip"})

    assert answer.status_code == 200
    assert answer.headers["content-encoding"] == "gzip"


def test_the_health_check_answers_without_reading_any_application(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    write_application("broken/2026-09-01-unreadable", "company: [unclosed\n")

    health = dashboard.get("/health")

    assert health.status_code == 200
    assert health.text == "ok"


def test_the_health_check_fails_when_the_data_directory_is_gone(
    dashboard: TestClient, data_dir: Path
) -> None:
    data_dir.rmdir()

    assert dashboard.get("/health").status_code == 503
