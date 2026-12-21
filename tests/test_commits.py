"""Every mutation of the data is committed: what is committed, and what is not."""

from pathlib import Path

from starlette.testclient import TestClient

from conftest import Commit, RememberedCommits, WriteApplication, do, look, refused

FOLDER = "nordwind-robotics/2026-09-18-simulation-engineer"


def record_path(data_dir: Path, folder: str) -> Path:
    return data_dir / "applications" / folder / "application.yaml"


def test_creating_an_application_is_committed_naming_the_application(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    do(dashboard, "/api/applications", company="Nordwind Robotics", role="Simulation Engineer")

    assert committer.commits == [
        Commit(
            message=f"Create Application {FOLDER}",
            paths=[record_path(data_dir, FOLDER)],
        )
    ]


RECORD = """\
company: Nordwind Robotics
role: Simulation Engineer
date: 2026-09-18
status: todo
"""


def test_changing_a_status_is_committed_naming_the_application_and_the_change(
    dashboard: TestClient, write_application: WriteApplication, committer: RememberedCommits
) -> None:
    path = write_application(FOLDER, RECORD)

    do(dashboard, f"/api/applications/{FOLDER}/status", status="waiting")

    assert committer.commits == [
        Commit(message=f"Change Status of {FOLDER} from todo to waiting", paths=[path])
    ]


def test_a_status_change_that_changes_nothing_is_not_committed(
    dashboard: TestClient, write_application: WriteApplication, committer: RememberedCommits
) -> None:
    write_application(FOLDER, RECORD)

    do(dashboard, f"/api/applications/{FOLDER}/status", status="todo")

    assert committer.commits == []


def test_an_application_that_could_not_be_written_is_not_committed(
    dashboard: TestClient, committer: RememberedCommits
) -> None:
    refused(dashboard, "/api/applications", company="Nordwind", role="x" * 300)

    assert committer.commits == []


def test_a_refused_status_change_is_not_committed(
    dashboard: TestClient, write_application: WriteApplication, committer: RememberedCommits
) -> None:
    write_application(FOLDER, RECORD)

    refusal = dashboard.post(f"/api/applications/{FOLDER}/status", json={"status": "ghosted"})

    assert refusal.status_code == 422
    assert committer.commits == []


def test_commits_that_were_not_pushed_are_reported_on_every_page(
    dashboard: TestClient, committer: RememberedCommits
) -> None:
    committer.push_failure = "the data repository could not be reached"

    assert look(dashboard, "/api/shell")["not_pushed"] == "the data repository could not be reached"


def test_a_service_whose_commits_were_all_pushed_says_nothing_about_pushing(
    dashboard: TestClient,
) -> None:
    assert look(dashboard, "/api/shell")["not_pushed"] is None
