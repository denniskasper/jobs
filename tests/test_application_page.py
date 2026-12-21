"""The page of one Application: its Posting, and what the user writes down about this pursuit.

Every Application, Posting and address here is invented.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml
from starlette.testclient import TestClient

from conftest import Answer, RememberedCommits, WriteApplication, do, look, refused

FOLDER = "tuhh/2026-09-01-research-engineer"
PAGE = f"/api/applications/{FOLDER}"
RECORD = "company: TUHH\nrole: Research Engineer\ndate: 2026-09-01\nstatus: todo\n"


def test_every_application_row_names_the_folder_its_page_is_at(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_application(
        "nordwind-robotics/2026-09-10-simulation-engineer",
        "company: Nordwind Robotics\nrole: Simulation Engineer\ndate: 2026-09-10\n"
        "status: waiting\n",
    )

    rows = look(dashboard, "/api/applications")["applications"]

    opened = [look(dashboard, f"/api/applications/{row['folder']}") for row in rows]
    assert [(page["company"], page["role"]) for page in opened] == [
        ("Nordwind Robotics", "Simulation Engineer"),
        ("TUHH", "Research Engineer"),
    ]


@pytest.mark.parametrize(
    "folder",
    [
        "tuhh/2026-09-01-gone",
        "tuhh",
        "tuhh/2026-09-01-research-engineer/deeper",
        "../outside/x",
        "..%2Foutside/x",
        "tuhh/..%2F..%2Foutside%2Fx",
    ],
)
def test_a_folder_that_names_no_application_is_not_found(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication, folder: str
) -> None:
    write_application(FOLDER, RECORD)
    outside = data_dir / "outside" / "x" / "application.yaml"
    outside.parent.mkdir(parents=True)
    outside.write_text(RECORD.replace("TUHH", "Elsewhere"), encoding="utf-8")

    missing = dashboard.get(f"/api/applications/{folder}")

    assert missing.status_code == 404
    assert "Elsewhere" not in missing.text


def test_a_record_that_cannot_be_read_is_not_opened(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    write_application(FOLDER, "company: [unclosed\n")

    refusal = dashboard.get(PAGE)

    assert refusal.status_code == 422
    assert "not valid YAML" in refusal.json()["detail"]


def write_posting(data_dir: Path, text: str) -> Path:
    """Place the copy of a Posting in the Application folder, as the Pursue Gate does."""
    path = data_dir / "applications" / FOLDER / "posting.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def test_the_page_shows_what_was_kept_of_the_posting_as_text(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_posting(
        data_dir,
        """\
company: TUHH
role: Research Engineer
location: Hafenstadt
url: https://portal.example/jobs/posting/research-engineer
deadline: 2026-10-15
remuneration:
  currency: EUR
  low: '52000'
  high: '61000'
  per: YEAR
description: |-
  You build <b>test rigs</b> for towing tanks.

  You bring a degree in mechanical engineering.
raw:
  employmentType: Full time
""",
    )

    page = look(dashboard, PAGE)

    assert page["posting"] == {
        "company": "TUHH",
        "role": "Research Engineer",
        "location": "Hafenstadt",
        "url": "https://portal.example/jobs/posting/research-engineer",
        "deadline": "2026-10-15",
        "pay": "EUR 52000 to 61000 per year",
        "identifier": None,
        "posted": None,
        "description": "You build <b>test rigs</b> for towing tanks.\n\n"
        "You bring a degree in mechanical engineering.",
        "brought_in_by_hand": None,
    }
    assert page["posting_problem"] is None
    assert page["takes_text"] is False


def test_an_application_without_a_posting_says_so(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)

    page = look(dashboard, PAGE)

    assert page["posting"] is None
    assert page["posting_problem"] is None
    assert page["takes_text"] is False


def test_a_posting_that_cannot_be_read_says_why_and_the_page_still_opens(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    write_posting(data_dir, "company: TUHH\nrole: [unclosed\n")

    page = look(dashboard, PAGE)

    assert page["posting"] is None
    assert "posting.yaml is not valid YAML" in page["posting_problem"]
    assert page["company"] == "TUHH"


def read_record(data_dir: Path) -> dict[str, Any]:
    path = data_dir / "applications" / FOLDER / "application.yaml"
    record = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    return record


def save(dashboard: TestClient, **written: str) -> Answer:
    """Save what was written down, which has to be done, and give back the page as it stands."""
    saved = dashboard.post(PAGE, json=written)
    assert saved.status_code == 200, saved.text
    page: Answer = saved.json()
    return page


def test_notes_are_saved_and_there_when_the_page_is_opened_again(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    assert look(dashboard, PAGE)["notes"] == ""

    saved = save(dashboard, notes="Mention the towing tank.\r\n\r\nAsk about remote days.")

    kept = "Mention the towing tank.\n\nAsk about remote days."
    assert saved["notes"] == kept
    assert look(dashboard, PAGE)["notes"] == kept
    assert read_record(data_dir)["notes"] == kept


def test_the_employers_address_is_saved_with_its_line_breaks(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    path = write_application(FOLDER, RECORD)
    typed = (
        "TUHH, Institut für Beispielwesen\r\nz. Hd. Frau Dr. Erika Musterfrau\r\n\r\n"
        "Am Beispielkai 7\r\n21073 Hafenstadt"
    )

    save(dashboard, address=typed)

    kept = (
        "TUHH, Institut für Beispielwesen\nz. Hd. Frau Dr. Erika Musterfrau\n\n"
        "Am Beispielkai 7\n21073 Hafenstadt"
    )
    assert read_record(data_dir)["address"] == kept
    assert look(dashboard, PAGE)["address"] == kept
    # Line for line in the file too, for whoever edits it by hand.
    assert "  Am Beispielkai 7\n  21073 Hafenstadt\n" in path.read_text(encoding="utf-8")


def test_saving_commits_the_application_record_and_only_that(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    path = write_application(FOLDER, RECORD)
    write_posting(data_dir, "company: TUHH\nrole: Research Engineer\n")

    save(dashboard, notes="Mention the towing tank.")
    save(dashboard, address="Am Beispielkai 7")

    assert [commit.paths for commit in committer.commits] == [[path], [path]]
    assert [commit.message for commit in committer.commits] == [
        f"Change Notes of {FOLDER}",
        f"Change address of {FOLDER}",
    ]


def test_saving_one_field_leaves_the_other_and_the_rest_of_the_record(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD + "salary: 62000\nnotes: Mention the towing tank.\n")

    save(dashboard, address="Am Beispielkai 7")

    record = read_record(data_dir)
    assert record["notes"] == "Mention the towing tank."
    assert record["address"] == "Am Beispielkai 7"
    assert record["salary"] == 62000
    assert record["company"] == "TUHH"


def test_saving_what_is_already_there_writes_and_commits_nothing(
    dashboard: TestClient, write_application: WriteApplication, committer: RememberedCommits
) -> None:
    written = RECORD + "notes: Mention the towing tank.\n"
    path = write_application(FOLDER, written)

    saved = save(dashboard, notes="Mention the towing tank.", address="")

    assert saved["notes"] == "Mention the towing tank."
    assert saved["address"] == ""
    assert path.read_text(encoding="utf-8") == written
    assert committer.commits == []


def test_emptying_a_field_takes_it_out_of_the_record(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD + "notes: Mention the towing tank.\n")

    save(dashboard, notes="  \r\n")

    assert "notes" not in read_record(data_dir)
    assert look(dashboard, PAGE)["notes"] == ""


def test_a_record_without_the_two_fields_is_listed_and_shown_as_before(
    dashboard: TestClient, write_application: WriteApplication, committer: RememberedCommits
) -> None:
    path = write_application(FOLDER, RECORD)

    listed = look(dashboard, "/api/applications")
    opened = look(dashboard, PAGE)

    assert [row["company"] for row in listed["applications"]] == ["TUHH"]
    assert listed["problems"] == []
    assert opened["notes"] == ""
    assert opened["address"] == ""
    assert path.read_text(encoding="utf-8") == RECORD
    assert committer.commits == []


def test_what_was_written_down_outlives_a_change_of_status(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)
    save(dashboard, address="Am Beispielkai 7\n21073 Hafenstadt")

    do(dashboard, f"/api/applications/{FOLDER}/status", status="waiting")

    assert read_record(data_dir)["address"] == "Am Beispielkai 7\n21073 Hafenstadt"
    # Notes and the address are not the Letter: they stay editable in any Status.
    save(dashboard, notes="Sent on Friday.")
    assert read_record(data_dir)["notes"] == "Sent on Friday."


def test_saving_to_a_folder_that_names_no_application_is_not_found(
    dashboard: TestClient, data_dir: Path, write_application: WriteApplication
) -> None:
    write_application(FOLDER, RECORD)

    why = refused(dashboard, "/api/applications/tuhh/2026-09-01-gone", 404, notes="Anything.")

    assert why == "There is no Application at tuhh/2026-09-01-gone."
    assert not (data_dir / "applications" / "tuhh" / "2026-09-01-gone").exists()


def test_a_record_that_needs_fixing_by_hand_is_not_rewritten_by_saving(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    written = RECORD + "notes:\n  - a list\n"
    path = write_application(FOLDER, written)

    why = refused(dashboard, PAGE, notes="Mention the towing tank.")

    assert why == f"{FOLDER} was left as it is, fix it by hand first: notes is not text."
    assert path.read_text(encoding="utf-8") == written


def test_a_save_that_could_not_be_committed_says_so_and_keeps_what_was_written(
    dashboard: TestClient,
    data_dir: Path,
    write_application: WriteApplication,
    committer: RememberedCommits,
) -> None:
    write_application(FOLDER, RECORD)
    committer.commit_failure = "the disk is full"

    why = refused(dashboard, PAGE, 500, notes="Mention the towing tank.")

    assert why.startswith(f"{FOLDER} was written but could not be committed: the disk is full.")
    assert look(dashboard, PAGE)["notes"] == "Mention the towing tank."
    assert read_record(data_dir)["notes"] == "Mention the towing tank."


def test_what_was_written_down_stays_line_for_line_in_the_file_through_later_writes(
    dashboard: TestClient, write_application: WriteApplication
) -> None:
    path = write_application(FOLDER, RECORD)
    save(dashboard, address="Am Beispielkai 7\n21073 Hafenstadt")

    save(dashboard, notes="Mention the towing tank.")
    do(dashboard, f"/api/applications/{FOLDER}/status", status="waiting")

    written = path.read_text(encoding="utf-8")
    assert "address: |-\n  Am Beispielkai 7\n  21073 Hafenstadt\n" in written
    assert "notes: Mention the towing tank.\n" in written
